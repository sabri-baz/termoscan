"""Ortak arayüz bileşenleri: kart, sayfa başlığı, KPI kartları, boş durum, örnek galerisi.

Renkler ve yazı tipi .streamlit/config.toml dosyasındadır. Buradaki kısa CSS yalnızca
açık gri sayfa zemini ile beyaz kartları sağlar.
"""
import streamlit as st

from core.ayarlar import KOK, SIDDET_RENK_HEX

LOGO = KOK / "assets" / "logo.svg"
LOGO_IKON = KOK / "assets" / "logo_ikon.svg"

CSS = """<style>
.stMain, .stAppHeader { background: #F4F6F9; }
[class*="st-key-kart_"], .stExpander details { background: #FFFFFF; }
[class*="st-key-kart_"] { box-shadow: 0 1px 3px rgba(15, 23, 42, .06); }
</style>"""

# Şiddet → Streamlit renk adı
SIDDET_RENK = {
    "Normal": "green", "Bulgu yok": "green",
    "Düşük (göreli)": "yellow", "Olası arıza": "yellow",
    "Orta (göreli)": "orange", "Muhtemel arıza": "orange",
    "Arıza": "red", "Yüksek (göreli)": "red", "Ciddi arıza": "red",
}


def tema():
    st.html(CSS)


def logo():
    st.logo(str(LOGO), icon_image=str(LOGO_IKON), size="large")


def kart(ad, **ayar):
    """Beyaz zeminli kart. ad, sayfa içinde benzersiz olmalıdır."""
    return st.container(border=True, key=f"kart_{ad}", **ayar)


def model_ozeti(durum):
    """Kenar çubuğunda tek satırlık model durumu; eksik model varsa adını yazar."""
    eksik = [ad for ad, var in durum.items() if not var]
    if not eksik:
        st.caption(f":green[:material/check_circle:] {len(durum)} model kullanıma hazır")
    else:
        st.caption(f":orange[:material/warning:] {len(eksik)} model eksik: {', '.join(eksik)}")


def sayfa_basligi(baslik, aciklama=""):
    with st.container(gap="xsmall"):
        st.title(baslik, anchor=False)
        if aciklama:
            st.caption(aciklama)


def kpi(kartlar):
    """kartlar: [(etiket, değer, alt metin, ikon, renk), ...] – eşit yükseklikte kartlar."""
    for kolon, (etiket, deger, alt, ikon, renk) in zip(st.columns(len(kartlar)), kartlar):
        with kolon, kart(f"kpi_{etiket}", height="stretch", gap="xsmall"):
            st.metric(f":{renk}[:material/{ikon}:] {etiket}", deger)
            st.caption(str(alt))


def siddet_stili(deger):
    """Tablolarda şiddet sütununun yazı rengi (pandas Styler)."""
    renk = SIDDET_RENK_HEX.get(deger)
    return f"color: {renk}; font-weight: 600" if renk else "color: #64748B"


def bos_durum(mesaj, ipucu="", ikon="thermostat"):
    with kart(f"bos_{mesaj}", horizontal_alignment="center", gap="xsmall"):
        st.space("small")
        st.markdown(f"## :gray[:material/{ikon}:]", text_alignment="center")
        st.markdown(f"**{mesaj}**", text_alignment="center")
        if ipucu:
            st.caption(ipucu, text_alignment="center")
        st.space("small")


def _ornek_sec(anahtar, ad):
    st.session_state[anahtar] = ad


def ornek_galerisi(klasor, adlar, anahtar, etiket, adet=6):
    """Küçük resimler; düğmeye basınca `anahtar` seçim kutusunda o örnek seçilir."""
    adim = max(1, len(adlar) // adet)
    with kart(f"galeri_{anahtar}"):
        st.subheader("Örnek bir görüntüyle deneyin", anchor=False)
        st.caption("Bir örneğe tıklayın ya da soldan kendi termal görüntünüzü yükleyin.")
        kolonlar = st.columns(3)
        for i, ad in enumerate(adlar[::adim][:adet]):
            with kolonlar[i % 3]:
                st.image(str(klasor / ad), width="stretch", alt=etiket(ad))
                st.button(etiket(ad), key=f"{anahtar}_{ad}", width="stretch",
                          on_click=_ornek_sec, args=(anahtar, ad))
