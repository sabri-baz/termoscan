import os
import shutil
import tempfile

import altair as alt
import cv2
import numpy as np
import pandas as pd
import streamlit as st

from core import analiz as an
from core import arayuz as ui
from core.ayarlar import VARSAYILAN_GUVEN, VARSAYILAN_DT_MIN


def goster():
    ui.sayfa_basligi("Video analizi", "Termal video kayıtlarında kare kare hotspot tespiti ve ΔT'nin zaman içindeki değişimi")
    model = an.hotspot_modeli()
    if model is None:
        st.error("`models/model.pt` dosyasını yerleştirin.", title="Hotspot modeli bulunamadı", icon=":material/error:")
        return

    with ui.kart("girdi"):
        v = st.file_uploader("Termal video yükleyin", type=['mp4', 'avi', 'mov', 'mkv'])
        c1, c2, c3, c4 = st.columns(4)
        adim = c1.number_input("Her kaç karede bir analiz", 1, 30, 10,
                               help="Küçük değer daha ayrıntılı ama daha yavaştır. Ara karelerde kutular yumuşak geçişle taşınır.")
        sure = c2.number_input("En fazla süre (sn)", 5, 600, 60)
        conf = c3.slider("Güven eşiği", 0.05, 0.9, VARSAYILAN_GUVEN, 0.05)
        dT_min = c4.slider("ΔT eşiği", 0.0, 0.3, VARSAYILAN_DT_MIN, 0.01)
        baslat = st.button("Videoyu analiz et", type="primary", icon=":material/play_arrow:", disabled=v is None)
    if v is None:
        ui.bos_durum("Bir termal video yükleyin", "MP4, AVI, MOV veya MKV · ara karelerde kutular yumuşak geçişle taşınır", "video_file")
        return
    if baslat:
        st.session_state["video_sonuc"] = _analiz(v, model, adim, sure, conf, dT_min)
    # Sonuç oturumda tutulur; indirme düğmesine basınca sayfa yenilense de kaybolmaz
    sonuc = st.session_state.get("video_sonuc")
    if sonuc and sonuc["dosya"] == v.file_id:
        _sonuc(sonuc)


def _bulgular(tablo):
    """Analiz tablosundan [(kutu, göreli ΔT, şiddet), ...]."""
    if tablo.empty:
        return []
    return [(np.array(k, float), float(dt), sd) for k, dt, sd in zip(tablo['kutu'], tablo['göreli ΔT'], tablo['şiddet'])]


def _esle(eski, yeni):
    """İki analizdeki aynı sıcak noktaları merkez uzaklığı ve boyuta göre eşler → [(eski no, yeni no), ...]."""
    aday = []
    for a, (k1, _, _) in enumerate(eski):
        for b, (k2, _, _) in enumerate(yeni):
            b1, b2 = k1[2:] - k1[:2], k2[2:] - k2[:2]
            uzak = np.linalg.norm((k1[:2] + k1[2:] - k2[:2] - k2[2:]) / 2) / max(b1.max(), b2.max(), 1)
            oran = max(b1.prod(), 1) / max(b2.prod(), 1)
            if uzak < 1 and 1 / 3 < oran < 3:
                aday.append((uzak, a, b))
    cift, ea, eb = [], set(), set()
    for _, a, b in sorted(aday):
        if a not in ea and b not in eb:
            cift.append((a, b)); ea.add(a); eb.add(b)
    return cift


def _ara_kare(kare, eski, yeni, cift, o):
    """İki analiz arasındaki kareyi çizer: eşleşen kutular kayar, eşleşmeyenler yakın olduğu analizde görünür. o: 0–1."""
    ciz = [(eski[a][0] * (1 - o) + yeni[b][0] * o, eski[a][1] * (1 - o) + yeni[b][1] * o, (eski[a] if o < .5 else yeni[b])[2])
           for a, b in cift]
    tekler = [(k, eski) for k in range(len(eski)) if k not in {a for a, _ in cift}] if o < .5 else \
             [(k, yeni) for k in range(len(yeni)) if k not in {b for _, b in cift}]
    ciz += [liste[k] for k, liste in tekler]
    return an.kutulari_ciz(kare, ciz)


def _analiz(v, model, adim, sure, conf, dT_min):
    """Videoyu işler; zaman tablosu, en yüksek ΔT'li kare ve işlenmiş videoyu döndürür."""
    ayar = dict(conf=conf, dT_min=dT_min, imgsz=640, skala=False, tmin=0, tmax=1, referans='ortam')
    gecici = tempfile.mkdtemp()
    giris = os.path.join(gecici, 'giris' + os.path.splitext(v.name)[1])
    with open(giris, 'wb') as f:
        f.write(v.getvalue())
    cap = cv2.VideoCapture(giris)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    toplam = int(min(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 1e9, fps * sure))
    W, H = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    olcek = min(1.0, 960 / max(W, H, 1))                      # büyük video küçültülür: daha hızlı, dosya daha küçük
    W, H = max(2, int(W * olcek) // 2 * 2), max(2, int(H * olcek) // 2 * 2)
    cikis = os.path.join(gecici, 'sonuc.mp4')
    yazici, oynar = cv2.VideoWriter(cikis, cv2.VideoWriter_fourcc(*'avc1'), fps, (W, H)), True
    if not yazici.isOpened():                                 # mp4v tarayıcıda oynamaz, yalnızca indirilir
        yazici, oynar = cv2.VideoWriter(cikis, cv2.VideoWriter_fourcc(*'mp4v'), fps, (W, H)), False

    alan, ilerleme = st.empty(), st.progress(0.0, text="Analiz ediliyor…")
    zaman, bekleyen, onceki, i = [], [], [], 0
    zirve, zirve_dt = None, -1.0
    while i < toplam:
        ok, kare = cap.read()
        if not ok:
            break
        if kare.shape[1::-1] != (W, H):
            kare = cv2.resize(kare, (W, H), interpolation=cv2.INTER_AREA)
        if i % adim == 0:
            s = an.hotspot_analiz(kare, model, ayar)
            tablo, simdi = s['tablo'], _bulgular(s['tablo'])
            cift = _esle(onceki, simdi)
            for n, b in enumerate(bekleyen, 1):
                yazici.write(_ara_kare(b, onceki, simdi, cift, n / adim))
            yazici.write(an.kutulari_ciz(kare, simdi))
            bekleyen, onceki = [], simdi
            dt = 0.0 if tablo.empty else float(tablo['göreli ΔT'].max())
            if dt > zirve_dt:
                zirve, zirve_dt = s['isaretli'], dt
            if len(zaman) % 3 == 0:                            # önizleme her analizde değil, işlem hızlı kalsın diye
                alan.image(an.rgb(s['isaretli']), caption=f"{i / fps:.1f}. saniye", width=480, output_format="JPEG",
                           alt="İşlenen video karesi")
            zaman.append({'saniye': round(i / fps, 2), 'hotspot': len(tablo), 'en yüksek ΔT': dt})
            ilerleme.progress(min(1.0, (i + 1) / max(toplam, 1)), text=f"Kare {i + 1} / {toplam}")
        else:
            bekleyen.append(kare)
        i += 1
    for b in bekleyen:                                         # son analizden sonraki kareler
        yazici.write(an.kutulari_ciz(b, onceki))
    cap.release()
    yazici.release()
    ilerleme.empty()
    alan.empty()
    with open(cikis, 'rb') as f:
        video = f.read()
    shutil.rmtree(gecici, ignore_errors=True)
    return dict(dosya=v.file_id, ad=v.name, adim=adim, zaman=pd.DataFrame(zaman), zirve=zirve, video=video, oynar=oynar)


def _sonuc(s):
    z, adim = s["zaman"], s["adim"]
    if z.empty:
        st.error("Videodan kare okunamadı.", icon=":material/error:")
        return
    ui.kpi([("Analiz edilen kare", len(z), f"her {adim} karede bir", "movie", "blue"),
            ("Hotspot görülen kare", int((z.hotspot > 0).sum()), f"%{(z.hotspot > 0).mean() * 100:.0f}", "local_fire_department", "orange"),
            ("En yüksek göreli ΔT", f"{z['en yüksek ΔT'].max():.2f}".replace('.', ','),
             f"videonun {z.loc[z['en yüksek ΔT'].idxmax(), 'saniye']:.1f} saniyesinde".replace('.', ','), "device_thermostat", "red")])
    if s.get("oynar"):
        with ui.kart("video"):
            st.subheader("İşlenmiş video", anchor=False)
            st.video(s["video"])
    sol, sag = st.columns([1, 1.4], gap="medium")
    with sol, ui.kart("zirve", height="stretch"):
        st.subheader("En sıcak an", anchor=False)
        st.image(an.rgb(s["zirve"]), width='stretch', alt="ΔT'nin en yüksek olduğu video karesi")
    with sag, ui.kart("zaman", height="stretch"):
        st.subheader("Zaman içinde en yüksek göreli ΔT", anchor=False)
        z = z.assign(egilim=z['en yüksek ΔT'].rolling(5, center=True, min_periods=1).median())
        x = alt.X('saniye:Q', title='Süre (sn)')
        noktalar = alt.Chart(z).mark_circle(color='#94A3B8', size=28, opacity=0.6).encode(
            x=x, y=alt.Y('en yüksek ΔT:Q', title='Göreli ΔT', scale=alt.Scale(domain=[0, 1])),
            tooltip=['saniye', 'hotspot', alt.Tooltip('en yüksek ΔT:Q', format='.2f')])
        cizgi = alt.Chart(z).mark_line(color='#C2410C', strokeWidth=2.5).encode(x=x, y='egilim:Q')
        st.altair_chart((noktalar + cizgi).properties(height=300), width='stretch')
        st.caption("Noktalar tek tek kareler (0 = hotspot bulunmadı), çizgi 5 karelik hareketli medyandır. Kamera renk skalasını "
                   "sürekli ayarladığı için kareler arası değerler kesin karşılaştırma değildir.")
    with st.container(horizontal=True):
        st.download_button("İşlenmiş videoyu indir (MP4)", s["video"], "termal_video_sonuc.mp4", "video/mp4",
                           icon=":material/download:")
        st.download_button("Tabloyu indir (CSV)", s["zaman"].to_csv(index=False).encode('utf-8-sig'),
                           "video_zaman_tablosu.csv", "text/csv", icon=":material/table_view:")
