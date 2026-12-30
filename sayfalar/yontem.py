import streamlit as st

from core import arayuz as ui
from core.ayarlar import PROJE_ADI

BOLUMLER = {
    "İşlem hattı": """
1. **Palet tersine çevirme** – Görüntünün renk paleti (Ironbow, Jet, Rainbow, Turbo, Inferno, Hot, gri) en küçük renk
   uzaklığıyla otomatik bulunur; her piksel paletteki konumuna göre 0–1 arası göreli sıcaklığa çevrilir. Paletle uyuşmayan
   pikseller (yazı, arayüz) maskelenir.
2. **Gürültü giderme** – Gaussian (5×5) ve bilateral (kenar koruyan) filtre.
3. **Derin öğrenme ile tespit** – YOLO11s; temizlenmiş, kopyalardan arındırılmış ve sızıntısız bölünmüş açık veriyle eğitildi.
4. **Hibrit doğrulama** – Her kutunun içindeki en yüksek değer ile çevresindeki halkanın medyanı arasındaki fark (ΔT)
   hesaplanır; eşiğin altındaki kutular elenir.
5. **Şiddet** – Kamera skalası girilirse ΔT °C'ye çevrilir ve NETA MTS kriterine göre sınıflanır; girilmezse göreli
   derecelendirme yapılır.
6. **Klasik yöntem (karşılaştırma)** – max(Otsu, ortalama + k·std) eşiği → açma/kapama → `cv2.findContours` →
   yazı/skala çubuğu filtresi → ΔT ve benzer bileşen (faz) karşılaştırması.
""",
    "Şiddet kriterleri": """
NETA MTS standardına göre ΔT aralıkları:

| Referans | Olası arıza | Muhtemel arıza | Arıza | Ciddi arıza |
|---|---|---|---|---|
| Benzer bileşen | 1–3 °C | 4–15 °C | – | > 15 °C |
| Ortam | 1–10 °C | 11–20 °C | 21–40 °C | > 40 °C |
""",
    "Veri setleri": """
| Görev | Veri | Görüntü |
|---|---|---|
| Hotspot tespiti | Roboflow Universe açık setleri (iman, elecfault, ThermalHotspotDetection, azazd, rzjxt) | 4.084 → 1.462 (ana model) |
""",
    "Sorunlar ve çözümler": """
| Sorun | Çözüm | Etkisi |
|---|---|---|
| Beş farklı kaynaktan karışık hotspot verisi | Tek kaynağa (iman) geçildi | TEST mAP@0.5 0,472 → 0,634 |
| Görüntülerin ~%26'sı aynı karenin ayna / döndürme kopyası | Kopyalar bulunup aynı bölmeye kondu | Test sonucunun sızıntıyla şişmesi önlendi |
| Renk tonu değiştiren veri artırma sıcaklık bilgisini bozuyordu | `hsv_h=0` ile kapatıldı | Renk–sıcaklık ilişkisi korundu |
""",
    "Sınırlılıklar": """
- Açık veriler renk paletli olduğundan sıcaklıklar skaladan **kestirilir**; emisivite ve yansıma kamera ayarlarına gömülüdür.
- Hotspot modeli tek kaynakla eğitildi; benzer kameralarda sıcak noktaların %94'ünü, diğer kameralarda %50'sini bulur (tez, bölüm 3.4).
- Veri pano ağırlıklıdır; motor ve trafoda tespit başarısı ayrıca ölçülmemiştir.
""",
}


def goster():
    ui.sayfa_basligi("Yöntem ve hakkında", PROJE_ADI)
    with ui.kart("yontem"):
        for sekme, metin in zip(st.tabs(list(BOLUMLER)), BOLUMLER.values()):
            sekme.markdown(metin)
    st.caption("Python · Ultralytics YOLO11 · OpenCV · NumPy · pandas · Streamlit · Altair · SQLite")
