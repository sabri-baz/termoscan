"""Model yükleme ve analiz fonksiyonları (YOLO + klasik görüntü işleme + NETA)."""
import time

import cv2
import numpy as np
import pandas as pd
import streamlit as st

from core import termal_klasik as tk
from core.ayarlar import HOTSPOT_MODEL, SIDDET_SIRA, SIDDET_RENK_HEX, model_yolu


# ------------------------------------------------------------------ modeller
@st.cache_resource(show_spinner="Model yükleniyor…")
def _yukle(yol):
    from ultralytics import YOLO
    return YOLO(yol)


def _guvenli_yukle(yol):
    """Model dosyasını yükler; paketler kurulu değilse veya dosya bozuksa sayfayı açıklayıcı bir mesajla durdurur."""
    if not yol:
        return None
    try:
        return _yukle(str(yol))
    except ModuleNotFoundError as e:
        st.error(f"Gerekli Python paketi kurulu değil: **{e.name}**.  \n"
                 "VS Code'da *Terminal → Run Task… → 1) Kurulum* görevini çalıştırın (ya da `baslat.bat`), "
                 "sonra paneli yeniden başlatın.")
        st.stop()
    except Exception as e:  # bozuk/uyumsuz model dosyası
        st.error(f"Model yüklenemedi (`{yol.name}`): {e}")
        st.stop()


def hotspot_modeli():
    return _guvenli_yukle(model_yolu(HOTSPOT_MODEL))


def model_durumu():
    durum = {"Hotspot tespiti (YOLO11)": model_yolu(HOTSPOT_MODEL) is not None}
    return durum


# ------------------------------------------------------------------ yardımcılar
def _hex_bgr(h):
    h = h.lstrip('#')
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return (b, g, r)


def goreli_siddet(dT):
    if dT >= 0.40:
        return 'Yüksek (göreli)', 'Öncelikli kontrol'
    if dT >= 0.20:
        return 'Orta (göreli)', 'Kontrol planlanmalı'
    return 'Düşük (göreli)', 'İzlemeye devam'


def en_ciddi(tablo):
    if tablo is None or tablo.empty:
        return 'Bulgu yok'
    return max(tablo['şiddet'], key=lambda s: SIDDET_SIRA.index(s) if s in SIDDET_SIRA else -1)


def _etiket_ciz(img, x1, y1, metin, renk):
    olcek = max(0.45, min(img.shape[:2]) / 900)
    (tw, th), _ = cv2.getTextSize(metin, cv2.FONT_HERSHEY_SIMPLEX, olcek, 1)
    y0 = max(th + 6, y1)
    cv2.rectangle(img, (x1, y0 - th - 6), (x1 + tw + 6, y0), renk, -1)
    cv2.putText(img, metin, (x1 + 3, y0 - 4), cv2.FONT_HERSHEY_SIMPLEX, olcek, (0, 0, 0), 1, cv2.LINE_AA)


def rgb(bgr):
    return np.ascontiguousarray(bgr[..., ::-1])


def sicaklik_renkli(tf):
    """Göreli sıcaklık haritasını tek tip bir palette (inferno) gösterir."""
    return rgb(cv2.applyColorMap((np.clip(tf, 0, 1) * 255).astype(np.uint8), cv2.COLORMAP_INFERNO))


def goruntu_oku(yuklenen):
    return cv2.imdecode(np.frombuffer(yuklenen.getvalue(), np.uint8), cv2.IMREAD_COLOR)


def png_bayt(bgr):
    return cv2.imencode('.png', bgr)[1].tobytes()


# ------------------------------------------------------------------ hotspot analizi
def hotspot_analiz(bgr, model, ayar):
    """YOLO tespiti + kutu içi ΔT doğrulaması (hibrit) + şiddet derecelendirme.
    ayar: dict(conf, dT_min, imgsz, skala, tmin, tmax, referans)
    Dönüş: dict(isaretli, tablo, tf, palet, ms)"""
    t0 = time.time()
    t, palet, _ = tk.sicaklik_haritasi(bgr)
    tf = tk.on_isle(t)
    r = model.predict(bgr, conf=ayar['conf'], imgsz=ayar['imgsz'], verbose=False)[0]
    kutular, guven = r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy()
    satir, cizim = [], bgr.copy()
    kal = max(2, int(round(min(bgr.shape[:2]) / 250)))
    for k, c in sorted(zip(kutular, guven), key=lambda x: -x[1]):
        t_max, t_cevre, dT = tk.kutu_dT(tf, k)
        if dT < ayar['dT_min']:
            continue
        kayit = {'#': len(satir) + 1, 'güven': round(float(c), 2), 'göreli ΔT': round(float(dT), 3)}
        if ayar['skala']:
            aralik = ayar['tmax'] - ayar['tmin']
            dT_c = dT * aralik
            kayit['en yüksek °C'] = round(float(tk.sicaklik_c(t_max, ayar['tmin'], ayar['tmax'])), 1)
            kayit['çevre °C'] = round(float(tk.sicaklik_c(t_cevre, ayar['tmin'], ayar['tmax'])), 1)
            kayit['ΔT °C'] = round(float(dT_c), 1)
            siddet, oneri = tk.neta_sinif(dT_c, ayar['referans'])
            etiket = f"#{kayit['#']}  dT {dT_c:.1f}C"
        else:
            siddet, oneri = goreli_siddet(dT)
            etiket = f"#{kayit['#']}  dT {dT:.2f}"
        kayit['şiddet'], kayit['öneri'] = siddet, oneri
        kayit['kutu'] = [int(v) for v in k]
        satir.append(kayit)
        renk = _hex_bgr(SIDDET_RENK_HEX.get(siddet, '#FFFFFF'))
        x1, y1, x2, y2 = kayit['kutu']
        cv2.rectangle(cizim, (x1, y1), (x2, y2), renk, kal)
        _etiket_ciz(cizim, x1, y1, etiket, renk)
    return dict(isaretli=cizim, tablo=pd.DataFrame(satir), tf=tf, palet=palet, ms=(time.time() - t0) * 1000)


def kutulari_ciz(bgr, bulgular):
    """Video kareleri için kutu ve ΔT çizer. bulgular: [(kutu, göreli ΔT, şiddet), ...]"""
    cizim = bgr.copy()
    kal = max(2, int(round(min(bgr.shape[:2]) / 250)))
    for kutu, dT, siddet in bulgular:
        x1, y1, x2, y2 = (int(round(v)) for v in kutu)
        renk = _hex_bgr(SIDDET_RENK_HEX.get(siddet, '#FFFFFF'))
        cv2.rectangle(cizim, (x1, y1), (x2, y2), renk, kal)
        _etiket_ciz(cizim, x1, y1, f"dT {dT:.2f}", renk)
    return cizim


def klasik_analiz(bgr, k=2.0, dt_min=0.20):
    """Klasik görüntü işleme (model yok) – VAL'de seçilen ayarlar: k=2,0, dt_min=0,20."""
    sonuc, ara = tk.klasik_tespit(bgr, k=k, dt_min=dt_min, hata_ayikla=True)
    c = bgr.copy()
    for d in sonuc:
        x1, y1, x2, y2 = d['kutu']
        cv2.rectangle(c, (x1, y1), (x2, y2), (255, 200, 0), 2)
        _etiket_ciz(c, x1, y1, f"dT {d['dT']:.2f}", (255, 200, 0))
    return c, sonuc, ara
