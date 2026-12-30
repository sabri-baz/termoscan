import hashlib

import cv2
import streamlit as st

from core import analiz as an
from core import arayuz as ui
from core import veritabani as db
from core.ayarlar import ORNEK_KLASORU, VARSAYILAN_GUVEN, VARSAYILAN_DT_MIN, KRITIK_SIDDETLER

KLASOR = ORNEK_KLASORU / "hotspot"


def _ornekler():
    return sorted(p.name for p in KLASOR.glob("*.*") if p.name != ".gitkeep")


def _girdi(ornekler, ad):
    """Sol panel: görüntü seçimi ve analiz ayarları."""
    with ui.kart("girdi"):
        st.subheader("Görüntü", anchor=False)
        yuklenen = st.file_uploader("Termal görüntü yükleyin", type=['jpg', 'jpeg', 'png', 'bmp'])
        secim = st.selectbox("veya örnek seçin", ['—'] + ornekler, format_func=lambda n: ad.get(n, n),
                             key="termal_ornek", disabled=yuklenen is not None)
    with st.expander("Kamera skalası (°C)", icon=":material/thermostat:"):
        skala = st.toggle("ΔT'yi °C olarak hesapla", value=False,
                          help="Görüntünün kenarındaki renk çubuğunun alt ve üst değerlerini girin.")
        k1, k2 = st.columns(2)
        tmin = k1.number_input("Alt (°C)", value=25.0, step=0.5, disabled=not skala)
        tmax = k2.number_input("Üst (°C)", value=60.0, step=0.5, disabled=not skala)
        ref = st.selectbox("NETA referansı", ["Çevreye / ortama göre", "Benzer bileşene göre"], disabled=not skala)
    with st.expander("Gelişmiş ayarlar", icon=":material/tune:"):
        conf = st.slider("YOLO güven eşiği", 0.05, 0.90, VARSAYILAN_GUVEN, 0.05,
                         help="Doğrulama setinde en iyi F1 değeri 0,15'te elde edildi.")
        dT_min = st.slider("ΔT doğrulama eşiği (göreli)", 0.0, 0.30, VARSAYILAN_DT_MIN, 0.01,
                           help="Kutu içi ile çevresi arasındaki göreli fark bu değerden küçükse kutu elenir.")
        imgsz = st.segmented_control("Model giriş boyutu", [640, 960], default=640, required=True)
        klasik = st.toggle("Klasik yöntemle karşılaştır", value=True)
    if skala and tmax <= tmin:
        st.warning("Skala üst değeri alt değerden büyük olmalı; °C hesabı kapatıldı.", icon=":material/warning:")
        skala = False
    ayar = dict(conf=conf, dT_min=dT_min, imgsz=imgsz, skala=skala, tmin=tmin, tmax=tmax,
                referans='ortam' if ref.startswith('Çevre') else 'benzer')
    return yuklenen, secim, ayar, klasik


def _goruntuler(bgr, s, tablo, klasik):
    with ui.kart("goruntu"):
        sekmeler = st.tabs(["Tespit sonucu", "Orijinal", "Sıcaklık haritası"] + (["Klasik yöntem"] if klasik else []))
        with sekmeler[0]:
            st.image(an.rgb(s['isaretli']), width='stretch', alt=f"Tespit sonucu: {len(tablo)} hotspot işaretli")
        with sekmeler[1]:
            st.image(an.rgb(bgr), width='stretch', alt="Orijinal termal görüntü")
        with sekmeler[2]:
            st.image(an.sicaklik_renkli(s['tf']), width='stretch', alt="Göreli sıcaklık haritası")
            with st.expander("Nasıl hesaplanır?", icon=":material/help:"):
                st.markdown(
                    "Görüntünün renk paleti (Ironbow, Jet, Rainbow, Turbo, Inferno, gri) otomatik bulunur ve her piksel "
                    "paletteki konumuna göre 0 (en soğuk) – 1 (en sıcak) arasında göreli sıcaklığa çevrilir. Gaussian ve "
                    "bilateral filtre gürültüyü azaltır. Her tespit kutusunun içindeki en yüksek değer ile çevresindeki "
                    "halkanın medyanı arasındaki fark ΔT'dir. Skala girildiğinde ΔT, (üst − alt) ile çarpılarak °C'ye "
                    "çevrilir.")
        if klasik:
            with sekmeler[3]:
                kc, ks, ara = an.klasik_analiz(bgr)
                c1, c2 = st.columns(2)
                c1.image(an.rgb(kc), caption=f"Klasik görüntü işleme: {len(ks)} bölge", width='stretch',
                         alt=f"Klasik yöntemle {len(ks)} bölge işaretli")
                c2.image((ara['maske'] * 255).astype('uint8'), caption=f"Eşik maskesi (eşik = {ara['esik']:.2f})",
                         width='stretch', alt="Eşikleme maskesi")
                st.caption("Klasik yöntem model kullanmaz: palet → göreli sıcaklık → Gaussian + bilateral → "
                           "max(Otsu, ortalama + 2·std) eşiği → morfoloji → kontur → ΔT ≥ 0,20.")


def _bulgular(tablo, isaretli):
    with ui.kart("bulgular"):
        st.subheader("Bulgular", anchor=False)
        disa = tablo if tablo.empty else tablo.drop(columns=['kutu'])
        if tablo.empty:
            st.success("Bu ayarlarla hotspot bulunmadı.", icon=":material/check_circle:")
        else:
            g = disa.copy()
            g.insert(len(g.columns) - 2, 'durum', g.pop('şiddet'))
            st.dataframe(g.style.map(ui.siddet_stili, subset=['durum']), hide_index=True, width='stretch',
                         column_config={
                             '#': st.column_config.NumberColumn(width=40),
                             'güven': st.column_config.ProgressColumn('Güven', min_value=0, max_value=1, format="%.2f"),
                             'göreli ΔT': st.column_config.NumberColumn('Göreli ΔT', format="%.2f"),
                             'durum': 'Durum', 'öneri': 'Öneri'})
        with st.container(horizontal=True):
            st.download_button("Görüntüyü indir", an.png_bayt(isaretli), "termal_sonuc.png", "image/png",
                               icon=":material/download:")
            st.download_button("Tabloyu indir (CSV)", disa.to_csv(index=False).encode('utf-8-sig'),
                               "termal_bulgular.csv", "text/csv", icon=":material/table_view:")


def _kaydet(bgr, s, tablo, ayar, kaynak):
    anahtar = hashlib.md5(bgr.tobytes()[:200000] + repr(sorted(ayar.items())).encode()).hexdigest()
    kayitli = st.session_state.setdefault('kaydedilen', {})
    with ui.kart("kaydet"):
        st.subheader("Kaydet", anchor=False)
        if anahtar in kayitli:
            st.success(f"İnceleme #{kayitli[anahtar]} olarak kaydedildi.", icon=":material/check_circle:")
            return
        k1, k2 = st.columns(2)
        ekipman = k1.text_input("Ekipman adı", placeholder="ör. Ana dağıtım panosu")
        konum = k2.text_input("Konum / hat", placeholder="ör. Bina B, Pano P-12")
        notlar = st.text_input("Not", placeholder="İsteğe bağlı")
        if st.button("İncelemeyi kaydet", type="primary", icon=":material/save:"):
            skala = ayar['skala']
            iid = db.inceleme_ekle(dict(ekipman=ekipman.strip(), konum=konum.strip(), notlar=notlar.strip(),
                                        kaynak_dosya=kaynak, palet=s['palet'], skala_min=ayar['tmin'] if skala else None,
                                        skala_max=ayar['tmax'] if skala else None, guven_esigi=ayar['conf'],
                                        dt_esigi=ayar['dT_min'], sure_ms=s['ms']), tablo, bgr, s['isaretli'])
            kayitli[anahtar] = iid
            st.toast(f"İnceleme #{iid} kaydedildi", icon=":material/check_circle:")
            st.rerun()


def goster():
    ui.sayfa_basligi("Termal analiz",
                     "Sıcak bölgeleri bulur, çevresine göre ΔT hesaplar ve NETA MTS'e göre derecelendirir")
    model = an.hotspot_modeli()
    if model is None:
        st.error("`models/model.pt` dosyasını yerleştirin (README → Kurulum).", title="Hotspot modeli bulunamadı",
                 icon=":material/error:")
        return

    ornekler = _ornekler()
    ad = {n: f"Örnek {i}" for i, n in enumerate(ornekler, 1)}
    ad |= {n: f"Hotspotsuz örnek {i}" for i, n in enumerate((o for o in ornekler if o.startswith("saglam")), 1)}
    sol, sag = st.columns([1, 2.4], gap="medium")
    with sol:
        yuklenen, secim, ayar, klasik = _girdi(ornekler, ad)

    with sag:
        if yuklenen is not None:
            bgr, kaynak = an.goruntu_oku(yuklenen), yuklenen.name
        elif secim != '—':
            bgr, kaynak = cv2.imread(str(KLASOR / secim)), secim
        else:
            ui.ornek_galerisi(KLASOR, ornekler[:6], "termal_ornek", ad.get)
            return
        if bgr is None:
            st.error("Görüntü okunamadı.", icon=":material/error:")
            return

        s = an.hotspot_analiz(bgr, model, ayar)
        tablo, skala = s['tablo'], ayar['skala']
        kritik = 0 if tablo.empty else int(tablo['şiddet'].isin(KRITIK_SIDDETLER).sum())
        if tablo.empty:
            en_yuksek = '—'
        else:
            en_yuksek = f"{tablo['ΔT °C'].max():.1f} °C" if skala else f"{tablo['göreli ΔT'].max():.2f}"
        durum = an.en_ciddi(tablo)
        ui.kpi([
            ("Genel durum", durum, f"{kritik} kritik bulgu", "health_and_safety", ui.SIDDET_RENK.get(durum, "gray")),
            ("Hotspot", len(tablo), f"palet: {s['palet']}, süre: {s['ms']:.0f} ms", "local_fire_department", "orange"),
            ("En yüksek ΔT", en_yuksek.replace('.', ','),
             "skaladan kestirim, ölçüm değil" if skala else "göreli, 0–1 arası", "device_thermostat", "red"),
        ])
        _goruntuler(bgr, s, tablo, klasik)
        _bulgular(tablo, s['isaretli'])
        _kaydet(bgr, s, tablo, ayar, kaynak)
