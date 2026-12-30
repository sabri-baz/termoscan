"""
TermoScan – Endüstriyel Termal Hotspot Tespit ve Analiz Sistemi
Derin Öğrenme ve Görüntü İşleme ile Endüstriyel Ekipmanlarda Termal Hotspot Tespiti (Bitirme Projesi)

Çalıştırma:
    Çift tık : baslat.bat
    VS Code  : F5  ("TermoScan – Streamlit" yapılandırması)
    Terminal : .venv/Scripts/python.exe -m streamlit run app.py
"""
import streamlit as st

st.set_page_config(page_title="TermoScan", page_icon=":material/local_fire_department:",
                   layout="wide", initial_sidebar_state="auto")

from core import arayuz as ui                                    # noqa: E402
from core import analiz as an                                    # noqa: E402
from core import veritabani as db                                # noqa: E402
from sayfalar import genel_bakis, termal_analiz, video_analizi, gecmis, performans, yontem  # noqa: E402

db.baglan()   # veritabanı yoksa oluşturur
ui.tema()
ui.logo()

termal = st.Page(termal_analiz.goster, title="Termal analiz", icon=":material/thermostat:", url_path="termal-analiz")
video = st.Page(video_analizi.goster, title="Video analizi", icon=":material/movie:", url_path="video-analizi")
st.session_state["analiz_sayfalari"] = {"termal": termal, "video": video}   # genel bakış kısayolları

sayfa = st.navigation({
    "": [st.Page(genel_bakis.goster, title="Genel bakış", icon=":material/dashboard:", default=True)],
    "Analiz": [termal, video],
    "Kayıtlar": [st.Page(gecmis.goster, title="İnceleme geçmişi", icon=":material/history:", url_path="gecmis")],
    "Proje": [
        st.Page(performans.goster, title="Model performansı", icon=":material/bar_chart:", url_path="performans"),
        st.Page(yontem.goster, title="Yöntem ve hakkında", icon=":material/info:", url_path="yontem"),
    ],
})

with st.sidebar:
    ui.model_ozeti(an.model_durumu())

sayfa.run()
