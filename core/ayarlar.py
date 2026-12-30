"""Proje genelinde kullanılan yollar ve sabitler."""
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
MODEL_KLASORU = KOK / "models"
ORNEK_KLASORU = KOK / "ornekler"
SONUC_KLASORU = KOK / "sonuclar"
VERI_KLASORU = KOK / "data"
KAYIT_KLASORU = VERI_KLASORU / "kayitlar"
VERITABANI = VERI_KLASORU / "termal.db"

UYGULAMA_ADI = "TermoScan"
UYGULAMA_ALT = "Endüstriyel Termal Hotspot Tespit ve Analiz Sistemi"
PROJE_ADI = "Derin Öğrenme ve Görüntü İşleme ile Endüstriyel Ekipmanlarda Termal Hotspot Tespiti"

# Hotspot modeli (models/ klasöründe aranır)
HOTSPOT_MODEL = "model.pt"

# Doğrulama setinde seçilen varsayılan ayarlar (05 defteri)
VARSAYILAN_GUVEN = 0.15
VARSAYILAN_DT_MIN = 0.08

SIDDET_SIRA = ["Normal", "Düşük (göreli)", "Olası arıza", "Orta (göreli)", "Muhtemel arıza",
               "Arıza", "Yüksek (göreli)", "Ciddi arıza"]
KRITIK_SIDDETLER = {"Arıza", "Ciddi arıza", "Yüksek (göreli)"}
SIDDET_RENK_HEX = {
    "Normal": "#2F9E44", "Düşük (göreli)": "#F2B705", "Olası arıza": "#F2B705",
    "Orta (göreli)": "#F08C00", "Muhtemel arıza": "#F08C00",
    "Arıza": "#E8590C", "Yüksek (göreli)": "#D9480F", "Ciddi arıza": "#C92A2A",
}


def model_yolu(dosya_adi):
    """Modeli önce models/, sonra proje kökünde arar."""
    for aday in (MODEL_KLASORU / dosya_adi, KOK / dosya_adi):
        if aday.exists():
            return aday
    return None
