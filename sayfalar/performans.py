import altair as alt
import pandas as pd
import streamlit as st

from core import arayuz as ui
from core.ayarlar import SONUC_KLASORU

# Tezdeki nihai sonuçlar (Colab defterleri 04, 05, 09, 10)
YOLO_DENEY = pd.DataFrame([
    ("v1", "5 kaynak karma (2.430 görüntü)", "YOLO11s / 640", 0.490, 0.472),
    ("v3", "Tek kaynak – iman (1.462 görüntü)", "YOLO11s / 640", 0.680, 0.634),
], columns=["Deney", "Veri", "Model", "VAL mAP@0.5", "TEST mAP@0.5"])

KARSILASTIRMA = pd.DataFrame([
    ("Klasik görüntü işleme", 0.046, 0.722, 0.438, 0.545, 181),
    ("YOLO11s", 0.641, 0.914, 0.792, 0.849, 12),
    ("Hibrit (YOLO + ΔT)", 0.641, 0.914, 0.792, 0.849, 42),
], columns=["Yöntem", "AP50", "İsabet recall", "İsabet precision", "İsabet F1", "ms / görüntü"])

# Yeni fotoğraflar ve etiket etkisi (10 defteri)
GENELLEME = pd.DataFrame([
    ("Ortak fotoğraflar", "iman", 259, 0.733, 0.933),
    ("Aynı fotoğraflar, aynı tahminler", "elecfault", 259, 0.185, 0.946),
    ("Yeni fotoğraflar, aynı kamera serileri", "elecfault", 57, 0.342, 0.942),
    ("Yeni fotoğraflar, diğer kameralar", "elecfault", 139, 0.066, 0.500),
], columns=["Fotoğraflar", "Etiketi çizen", "Görüntü", "AP50", "İsabet recall"])


def goster():
    ui.sayfa_basligi("Model performansı", "Test setlerinde ölçülen sonuçlar · parametreler doğrulama setinde seçildi")
    ui.kpi([("Hotspot TEST mAP@0.5", "0,634", "YOLO11s, 139 test görüntüsü", "target", "orange"),
            ("Sıcak nokta bulma", "%91,4", "isabet recall, F1 0,849", "local_fire_department", "red"),
            ("Klasik yöntem F1", "0,545", "aynı test seti", "compare_arrows", "gray"),
            ("Diğer kameralarda bulma", "%50", "benzer kameralarda %94", "photo_camera", "blue")])

    s1, s2, s3, s4 = ui.kart("sonuclar").tabs(["Yöntem karşılaştırması", "YOLO deneyleri", "Genelleme", "Sonuç dosyaları"])
    with s1:
        uzun = KARSILASTIRMA.melt(id_vars="Yöntem", value_vars=["AP50", "İsabet recall", "İsabet precision", "İsabet F1"],
                                  var_name="Ölçüt", value_name="Değer")
        st.altair_chart(alt.Chart(uzun).mark_bar(cornerRadiusEnd=3).encode(
            x=alt.X('Ölçüt:N', title=None, sort=["AP50", "İsabet recall", "İsabet precision", "İsabet F1"],
                    axis=alt.Axis(labelAngle=0, labelFontSize=12)),
            xOffset=alt.XOffset('Yöntem:N', sort=list(KARSILASTIRMA['Yöntem'])),
            y=alt.Y('Değer:Q', title=None, scale=alt.Scale(domain=[0, 1])),
            color=alt.Color('Yöntem:N', scale=alt.Scale(domain=list(KARSILASTIRMA['Yöntem']),
                                                         range=['#94A3B8', '#C2410C', '#2563EB']),
                            legend=alt.Legend(orient='top', title=None)),
            tooltip=['Yöntem', 'Ölçüt', alt.Tooltip('Değer:Q', format='.3f')]).properties(height=320),
            width='stretch')
        st.dataframe(KARSILASTIRMA, hide_index=True, width='stretch')
        st.caption("İsabet: tahmin merkezi etiket kutusunda veya etiket merkezi tahmin kutusunda. AP50 tüm yöntemler için "
                   "aynı fonksiyonla hesaplandı. Hibrit doğrulama doğruluğu değiştirmedi; katkısı ΔT ve şiddet bilgisidir.")
    with s2:
        st.dataframe(YOLO_DENEY, hide_index=True, width='stretch')
        st.markdown("""
- Karma veride düşük başarının nedeni kaynaklar arası **etiketleme tarzı farkı**: aynı modelle kaynak bazlı VAL mAP@0.5
  iman 0,610, flir 0,274, elecfault 0,228.
- Tek kaynakla (iman) aynı model ve ayarlarda VAL mAP@0.5 **0,610 → 0,680**.
- iman içindeki görüntülerin ~%26'sı ayna/döndürme kopyasıydı; 1.078 özgün görüntü, bölmeler arası sızıntı giderildi.
- Genelleme: hiç görülmemiş kaynaklarda mAP@0.5 belirgin düşüyor (tez, bölüm 3.4); farklı kamera ve etiketleme tarzına aktarım sınırlı.""")
    with s3:
        st.dataframe(GENELLEME, hide_index=True, width='stretch',
                     column_config={c: st.column_config.NumberColumn(format="%.3f") for c in ["AP50", "İsabet recall"]})
        st.caption("İlk iki satırda fotoğraf ve tahmin aynıdır; fark yalnızca etiketten gelir. Diğer kameralarda model sıcak "
                   "noktaların yarısını kaçırır, bu yüzden yeni bir tesiste kullanmadan önce yeniden eğitilmelidir.")
    with s4:
        csvler = sorted(SONUC_KLASORU.glob("*.csv"))
        pngler = sorted(SONUC_KLASORU.glob("*.png"))
        if not csvler and not pngler:
            ui.bos_durum("sonuclar/ klasörü boş", "Drive'daki termal_proje/sonuclar dosyalarını buraya kopyalayabilirsiniz.", "folder_open")
        for p in csvler:
            with st.expander(p.stem.replace('_', ' '), icon=":material/table_chart:"):
                st.dataframe(pd.read_csv(p), hide_index=True, width='stretch')
        for p in pngler:
            with st.expander(p.stem.replace('_', ' '), icon=":material/image:"):
                st.image(str(p), width='stretch', alt=p.stem.replace('_', ' '))
