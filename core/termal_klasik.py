"""
termal_klasik.py – Klasik görüntü işleme ile termal hotspot tespiti
==================================================================
Derin Öğrenme ve Görüntü İşleme ile Endüstriyel Ekipmanlarda Termal Hotspot Tespiti

Adımlar (model yok):
  1. Palet tersine çevirme : renkli termal görüntü -> göreli sıcaklık haritası t ∈ [0, 1]
  2. Gürültü giderme       : Gaussian + Bilateral (kenar koruyan) filtre
  3. Eşikleme              : max(Otsu, ortalama + k·std)
  4. Morfoloji + kontur    : açma/kapama, cv2.findContours
  5. ΔT analizi            : sıcak bölge – çevresi (halka) ve benzer bileşenlere göre
  6. Şiddet                : skala (Tmin/Tmax) biliniyorsa °C'ye çevirip NETA MTS sınıfı

Ayrıca: YOLO kutusu içinde ΔT (hibrit), değerlendirme metrikleri (AP50, isabet).
Hem Colab notebook'ları hem de Streamlit paneli bu dosyayı kullanır.
"""
import numpy as np
import cv2

# ---------------------------------------------------------------- 1. PALETLER
def _ironbow():
    # FLIR Ironbow'a yakın: siyah -> lacivert -> mor -> kırmızı -> turuncu -> sarı -> beyaz
    duraklar = [(0.00, (0, 0, 0)), (0.15, (30, 0, 110)), (0.35, (140, 0, 160)),
                (0.55, (220, 40, 70)), (0.72, (250, 120, 0)), (0.88, (255, 210, 30)),
                (1.00, (255, 255, 255))]
    x = np.linspace(0, 1, 256)
    rgb = np.zeros((256, 3), np.float32)
    for c in range(3):
        rgb[:, c] = np.interp(x, [d[0] for d in duraklar], [d[1][c] for d in duraklar])
    return rgb


def _cv_palet(kod):
    lut = cv2.applyColorMap(np.arange(256, dtype=np.uint8).reshape(-1, 1), kod)
    return lut[:, 0, ::-1].astype(np.float32)          # BGR -> RGB


PALETLER = {
    'ironbow': _ironbow(),
    'inferno': _cv_palet(cv2.COLORMAP_INFERNO),
    'jet':     _cv_palet(cv2.COLORMAP_JET),
    'rainbow': _cv_palet(cv2.COLORMAP_RAINBOW)[::-1].copy(),   # OpenCV'de ters: soğuk=mor, sıcak=kırmızı olacak şekilde çevrildi
    'turbo':   _cv_palet(cv2.COLORMAP_TURBO),
    'hot':     _cv_palet(cv2.COLORMAP_HOT),
    'gri':     np.repeat(np.arange(256, dtype=np.float32)[:, None], 3, 1),
}

_Q = 5                                   # renk başına 5 bit -> 32^3 = 32.768 hücrelik tablo
_TABLO = {}


def _tablo(ad):
    """Her RGB hücresi için en yakın palet indeksi ve uzaklığı (önceden hesaplanır)."""
    if ad not in _TABLO:
        s = 1 << _Q
        izgara = (np.stack(np.meshgrid(np.arange(s), np.arange(s), np.arange(s), indexing='ij'), -1)
                  .reshape(-1, 3).astype(np.float32) + 0.5) * (256 / s)
        p = PALETLER[ad]
        d = (izgara ** 2).sum(1)[:, None] + (p ** 2).sum(1)[None, :] - 2 * izgara @ p.T
        idx = d.argmin(1)
        _TABLO[ad] = (idx.astype(np.uint8), np.sqrt(np.maximum(d[np.arange(len(idx)), idx], 0)).astype(np.float32))
    return _TABLO[ad]


def _hucre(rgb):
    q = (rgb >> (8 - _Q)).astype(np.int32)
    return (q[..., 0] << (2 * _Q)) | (q[..., 1] << _Q) | q[..., 2]


def palet_bul(bgr, ornek=4000):
    """Görüntünün hangi palette olduğunu en küçük ortalama renk uzaklığıyla bulur."""
    rgb = bgr[..., ::-1]
    h = _hucre(rgb).ravel()
    if len(h) > ornek:
        h = h[np.random.default_rng(0).choice(len(h), ornek, replace=False)]
    skor = {ad: float(_tablo(ad)[1][h].mean()) for ad in PALETLER}
    return min(skor, key=skor.get), skor


def sicaklik_haritasi(bgr, palet=None, uyum_esik=40.0):
    """Renkli termal görüntü -> göreli sıcaklık t ∈ [0,1] (0 = sahnenin en soğuğu, 1 = en sıcağı).
    Paletle uyuşmayan pikseller (yazı, arayüz, MSX kenar çizgisi) 'uyum' maskesinde False olur."""
    if palet is None:
        palet, _ = palet_bul(bgr)
    idx, uzak = _tablo(palet)
    h = _hucre(bgr[..., ::-1])
    t = idx[h].astype(np.float32) / 255.0
    uyum = uzak[h] <= uyum_esik
    return t, palet, uyum


def sicaklik_c(t, t_min_c, t_max_c):
    """Göreli sıcaklığı kamera skalasının (min/max °C) yardımıyla °C'ye çevirir (doğrusal kabul)."""
    return t_min_c + np.asarray(t) * (t_max_c - t_min_c)


# ---------------------------------------------------------------- 2. ÖN İŞLEME
def on_isle(t, gauss=5, bil_d=7, bil_sigma_renk=0.08, bil_sigma_uzay=5):
    """Gaussian (gürültü) + Bilateral (kenar koruyan yumuşatma)."""
    t = cv2.GaussianBlur(t.astype(np.float32), (gauss, gauss), 0)
    return cv2.bilateralFilter(t, bil_d, bil_sigma_renk, bil_sigma_uzay)


# ---------------------------------------------------------------- 3-5. TESPİT
def _halka(maske_bilesen, maske_sicak, r):
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    return (cv2.dilate(maske_bilesen, k) > 0) & (maske_sicak == 0)


def kutu_dT(t, kutu, pay=0.5):
    """Bir kutunun (x1,y1,x2,y2) içindeki en yüksek göreli sıcaklık ile çevresindeki halkanın medyanı.
    Hibrit yöntemde YOLO kutularına uygulanır. Dönüş: (t_max, t_cevre, dT)."""
    H, W = t.shape
    x1, y1, x2, y2 = [int(round(v)) for v in kutu]
    x1, y1, x2, y2 = max(0, x1), max(0, y1), min(W, x2), min(H, y2)
    if x2 <= x1 or y2 <= y1:
        return 0.0, 0.0, 0.0
    ic = t[y1:y2, x1:x2]
    t_max = float(np.percentile(ic, 99))
    px, py = int((x2 - x1) * pay) + 2, int((y2 - y1) * pay) + 2
    X1, Y1, X2, Y2 = max(0, x1 - px), max(0, y1 - py), min(W, x2 + px), min(H, y2 + py)
    dis = t[Y1:Y2, X1:X2].copy()
    m = np.ones_like(dis, bool)
    m[y1 - Y1:y2 - Y1, x1 - X1:x2 - X1] = False
    t_cevre = float(np.median(dis[m])) if m.sum() > 10 else float(np.median(t))
    return t_max, t_cevre, t_max - t_cevre


def klasik_tespit(bgr, k=1.5, dt_min=0.10, benzer_filtre=False, keskin_max=0.40,
                  min_alan=0.0005, max_alan=0.30, palet=None, hata_ayikla=False):
    """Klasik hotspot tespiti. Dönüş: [dict(kutu, skor, t_max, t_cevre, dT, dT_benzer)], (isteğe bağlı) ara görüntüler.
    k            : eşik = max(Otsu, ortalama + k·std)
    dt_min       : sıcak bölge ile çevresi arasındaki en küçük göreli fark
    benzer_filtre: True ise, benzer bir bileşenden daha soğuk olan bölgeler atılır (faz karşılaştırması)
    keskin_max   : kenarı bu değerden keskin bölgeler yazı/arayüz kabul edilip atılır (ısı bulanık yayılır)"""
    H, W = bgr.shape[:2]
    t, palet, uyum = sicaklik_haritasi(bgr, palet)
    tf = on_isle(t)
    gecerli = tf[uyum] if uyum.sum() > 0.2 * H * W else tf.ravel()

    otsu, _ = cv2.threshold((tf * 255).astype(np.uint8), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    esik = max(otsu / 255.0, float(gecerli.mean() + k * gecerli.std()))
    maske = ((tf >= esik) & uyum).astype(np.uint8)
    maske = cv2.morphologyEx(maske, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))     # ince yazı/çizgi gider
    maske = cv2.morphologyEx(maske, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))    # parçalı bölge birleşir

    # benzer bileşenler için daha düşük (sadece Otsu) eşikle "nesne" maskesi
    nesne = ((tf >= otsu / 255.0) & uyum).astype(np.uint8)
    nesne = cv2.morphologyEx(nesne, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n_say, n_etiket, n_stat, n_mer = cv2.connectedComponentsWithStats(nesne)
    n_max = np.zeros(n_say, np.float32)
    np.maximum.at(n_max, n_etiket.ravel(), tf.ravel())
    n_alan = n_stat[:, cv2.CC_STAT_AREA]

    # keskinlik: komşu pikseller arası en büyük fark (yazı/arayüz keskin, ısı yayılımı yumuşak)
    gx = np.zeros_like(t); gy = np.zeros_like(t)
    gx[:, :-1] = np.abs(np.diff(t, axis=1)); gy[:-1, :] = np.abs(np.diff(t, axis=0))
    grad = np.maximum(gx, gy)

    konturlar, _ = cv2.findContours(maske, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    sonuc = []
    for c in konturlar:
        alan = cv2.contourArea(c)
        if alan < min_alan * H * W or alan > max_alan * H * W:
            continue
        x, y, w, h = cv2.boundingRect(c)
        kenar = x <= 2 or y <= 2 or x + w >= W - 2 or y + h >= H - 2
        if kenar and max(w / h, h / w) > 4:          # renk skalası çubuğu / kenar şeridi
            continue
        bm = np.zeros((H, W), np.uint8)
        cv2.drawContours(bm, [c], -1, 1, -1)
        bant = cv2.dilate(bm, np.ones((5, 5), np.uint8)) > 0
        if np.percentile(grad[bant], 90) > keskin_max:
            continue
        t_max = float(tf[bm > 0].max())
        halka = _halka(bm, maske, max(4, int(0.5 * np.sqrt(alan))))
        t_cevre = float(np.median(tf[halka])) if halka.sum() > 10 else float(np.median(tf))
        dT = t_max - t_cevre
        if dT < dt_min:
            continue
        # benzer bileşen (faz) karşılaştırması: benzer boyut + benzer yükseklikteki diğer nesneler
        cy = y + h / 2
        kendi = set(np.unique(n_etiket[bm > 0])) - {0}
        sec = (n_alan >= 0.3 * alan) & (n_alan <= 3 * alan) & (np.abs(n_mer[:, 1] - cy) <= 0.15 * H)
        sec[0] = False
        sec[list(kendi)] = False
        komsu = n_max[sec].tolist()
        dT_benzer = t_max - float(np.median(komsu)) if komsu else None
        if benzer_filtre and dT_benzer is not None and dT_benzer < 0:
            continue
        sonuc.append(dict(kutu=[x, y, x + w, y + h], skor=dT, t_max=t_max, t_cevre=t_cevre,
                          dT=dT, dT_benzer=dT_benzer))
    sonuc.sort(key=lambda d: -d['skor'])
    if hata_ayikla:
        return sonuc, dict(t=t, tf=tf, maske=maske, palet=palet, esik=esik, uyum=uyum)
    return sonuc


# ---------------------------------------------------------------- 6. ŞİDDET (NETA MTS)
def neta_sinif(dT_c, referans='benzer'):
    """NETA MTS sıcaklık farkı kriterleri.
    referans='benzer': benzer bileşenler arası ΔT  (1–3 / 4–15 / >15 °C)
    referans='ortam' : ortam sıcaklığına göre ΔT   (1–10 / 11–20 / 21–40 / >40 °C)"""
    if dT_c is None:
        return 'Bilinmiyor', '-'
    if referans == 'benzer':
        if dT_c < 1:   return 'Normal', 'İşlem gerekmez'
        if dT_c <= 3:  return 'Olası arıza', 'Daha fazla inceleme önerilir'
        if dT_c <= 15: return 'Muhtemel arıza', 'Bakım planlanmalı'
        return 'Ciddi arıza', 'Derhal onarım'
    if dT_c < 1:   return 'Normal', 'İşlem gerekmez'
    if dT_c <= 10: return 'Olası arıza', 'Daha fazla inceleme önerilir'
    if dT_c <= 20: return 'Muhtemel arıza', 'Uygun zamanda onarım'
    if dT_c <= 40: return 'Arıza', 'En kısa sürede onarım'
    return 'Ciddi arıza', 'Derhal onarım'


# ---------------------------------------------------------------- DEĞERLENDİRME
def yolo_etiket_oku(etiket_yolu, W, H):
    kutular = []
    try:
        for s in open(etiket_yolu).read().splitlines():
            v = s.split()
            if len(v) >= 5:
                _, cx, cy, bw, bh = map(float, v[:5])
                kutular.append([(cx - bw / 2) * W, (cy - bh / 2) * H, (cx + bw / 2) * W, (cy + bh / 2) * H])
    except FileNotFoundError:
        pass
    return np.array(kutular, np.float32).reshape(-1, 4)


def iou(a, b):
    a, b = np.asarray(a, np.float32).reshape(-1, 4), np.asarray(b, np.float32).reshape(-1, 4)
    x1 = np.maximum(a[:, None, 0], b[None, :, 0]); y1 = np.maximum(a[:, None, 1], b[None, :, 1])
    x2 = np.minimum(a[:, None, 2], b[None, :, 2]); y2 = np.minimum(a[:, None, 3], b[None, :, 3])
    ara = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    alan = lambda k: (k[:, 2] - k[:, 0]) * (k[:, 3] - k[:, 1])
    return ara / np.maximum(alan(a)[:, None] + alan(b)[None, :] - ara, 1e-9)


def ap50(kayit, esik_iou=0.5):
    """kayit = [(gt Nx4, tahmin Mx4, skor M), ...] -> AP@IoU0.5 (tüm noktalı enterpolasyon).
    Klasik, YOLO ve hibrit yöntem aynı fonksiyonla ölçülür (adil karşılaştırma)."""
    skorlar, dogru, top_gt = [], [], 0
    for gt, pr, cf in kayit:
        top_gt += len(gt)
        if len(pr) == 0:
            continue
        o = np.argsort(-cf); pr, cf = pr[o], cf[o]
        I = iou(pr, gt) if len(gt) else np.zeros((len(pr), 0))
        kullanildi = np.zeros(len(gt), bool)
        for j in range(len(pr)):
            ok = False
            if len(gt):
                aday = np.where(~kullanildi & (I[j] >= esik_iou))[0]
                if len(aday):
                    kullanildi[aday[np.argmax(I[j, aday])]] = True
                    ok = True
            skorlar.append(cf[j]); dogru.append(ok)
    if not skorlar or top_gt == 0:
        return 0.0
    o = np.argsort(-np.array(skorlar)); d = np.array(dogru)[o]
    tp, fp = np.cumsum(d), np.cumsum(~d)
    rec, prec = tp / top_gt, tp / np.maximum(tp + fp, 1)
    mrec = np.concatenate([[0], rec, [1]]); mpre = np.concatenate([[1], prec, [0]])
    mpre = np.flip(np.maximum.accumulate(np.flip(mpre)))
    i = np.where(mrec[1:] != mrec[:-1])[0]
    return float(np.sum((mrec[i + 1] - mrec[i]) * mpre[i + 1]))


def _icinde(m, k):
    return k[0] <= m[0] <= k[2] and k[1] <= m[1] <= k[3]


def _isabet(g, p):
    gm = ((g[0] + g[2]) / 2, (g[1] + g[3]) / 2); pm = ((p[0] + p[2]) / 2, (p[1] + p[3]) / 2)
    return _icinde(pm, g) or _icinde(gm, p)


def isabet_metrik(kayit, esik=0.0):
    """Sıcak nokta bulundu mu? İsabet = tahmin merkezi etiket kutusunda VEYA etiket merkezi tahmin kutusunda."""
    top_gt = bul_gt = top_tah = dog_tah = dog_gor = 0
    for gt, pr, cf in kayit:
        pr = pr[cf >= esik]
        M = np.array([[_isabet(g, p) for p in pr] for g in gt], bool).reshape(len(gt), len(pr))
        top_gt += len(gt); bul_gt += int(M.any(1).sum())
        top_tah += len(pr); dog_tah += int(M.any(0).sum())
        dog_gor += int((len(gt) > 0) == (len(pr) > 0))
    R, P = bul_gt / max(top_gt, 1), dog_tah / max(top_tah, 1)
    return dict(esik=round(float(esik), 3), isabet_recall=R, isabet_precision=P,
                F1=2 * P * R / max(P + R, 1e-9), goruntu_dogruluk=dog_gor / max(len(kayit), 1))
