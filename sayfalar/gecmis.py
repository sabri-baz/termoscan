from datetime import date, timedelta

import pandas as pd
import streamlit as st

from core import arayuz as ui
from core import ozet
from core import rapor
from core import veritabani as db
from core.ayarlar import KOK, SIDDET_SIRA


def _ozet(iid, detay, hs):
    """İsteğe bağlı yapay zekâ özeti; anahtar yoksa hiçbir şey göstermez."""
    if not ozet.anahtar() or hs.empty:
        return None
    ozetler = st.session_state.setdefault("ozetler", {})
    with ui.kart("ozet"):
        st.subheader("Yapay zekâ özeti", anchor=False)
        if st.button("Özet oluştur", icon=":material/auto_awesome:", key=f"ozet_{iid}"):
            try:
                with st.spinner("EVREN özeti yazıyor…"):
                    ozetler[iid] = ozet.ozetle(detay, hs)
            except ozet.OzetHatasi as e:
                st.warning(f"{e} Rapor özetsiz de indirilebilir.", icon=":material/cloud_off:")
        if iid in ozetler:
            metin, yabanci = ozetler[iid]
            st.markdown(metin.replace("$", "\\$"))
            if yabanci:
                st.warning("Özette bulgularda olmayan sayı var: " + ", ".join(f"{y:g}" for y in yabanci)
                           + ". Özet rapora eklenmedi.", icon=":material/warning:")
                return None
            st.caption("Metni dil modeli yazdı; tespit, ΔT ve şiddet kararı sisteme aittir. EVREN'e yalnızca bulgu tablosu gönderilir.")
            return metin
        st.caption("EVREN'e yalnızca bulgu tablosu gönderilir; görüntü, ekipman adı ve konum gönderilmez.")
    return None


def _incelemeler():
    c1, c2, c3 = ui.kart("filtre").columns([1.2, 1.5, 1.6])
    aralik = c1.date_input("Tarih aralığı", value=(date.today() - timedelta(days=365), date.today()), format="DD.MM.YYYY")
    arama = c2.text_input("Ekipman / konum / not ara", placeholder="ör. Pano P-12")
    siddetler = c3.multiselect("Genel durum", ['Bulgu yok'] + SIDDET_SIRA, placeholder="Tümü")
    bas, bit = (aralik if isinstance(aralik, (tuple, list)) and len(aralik) == 2 else (None, None))
    inc = db.incelemeler(bas, bit, arama.strip() or None, siddetler or None)
    if inc.empty:
        ui.bos_durum("Filtreye uyan inceleme yok", "Filtreleri değiştirin ya da Termal analiz sayfasından kayıt ekleyin.", "search_off")
        return

    goster = inc[['id', 'tarih', 'ekipman', 'konum', 'hotspot_sayisi', 'en_yuksek_dt', 'dt_birim', 'en_ciddi', 'palet']]
    st.dataframe(goster.rename(columns={
        'id': 'No', 'tarih': 'Tarih', 'ekipman': 'Ekipman', 'konum': 'Konum', 'hotspot_sayisi': 'Hotspot',
        'en_yuksek_dt': 'En yüksek ΔT', 'dt_birim': 'Birim', 'en_ciddi': 'Genel durum', 'palet': 'Palet'}),
        hide_index=True, width='stretch',
        column_config={'En yüksek ΔT': st.column_config.NumberColumn(format="%.2f")})
    with st.container(horizontal=True, horizontal_alignment="right"):
        st.download_button("Tümünü dışa aktar (CSV)", inc.to_csv(index=False).encode('utf-8-sig'),
                           "inceleme_gecmisi.csv", "text/csv", icon=":material/download:")

    st.subheader("İnceleme detayı")
    iid = st.selectbox("Kayıt seçin", inc['id'].tolist(),
                       format_func=lambda i: f"#{i} · {inc.loc[inc.id == i, 'ekipman'].iat[0]} · "
                                             f"{inc.loc[inc.id == i, 'tarih'].iat[0][:16]}")
    detay, hs = db.inceleme_detay(iid)
    if not detay:
        return
    ui.kpi([("Ekipman", detay['ekipman'] or '—', detay.get('konum') or '—', "precision_manufacturing", "blue"),
            ("Hotspot", detay['hotspot_sayisi'], f"palet: {detay.get('palet')}", "local_fire_department", "orange"),
            ("Genel durum", detay['en_ciddi'], detay['tarih'][:16], "health_and_safety",
             ui.SIDDET_RENK.get(detay['en_ciddi'], "gray"))])
    if detay.get('notlar'):
        st.caption(f"Not: {detay['notlar']}")
    g1, g2 = st.columns(2)
    for kolon, anahtar, baslik in [(g1, 'orijinal_yol', 'Orijinal'), (g2, 'isaretli_yol', 'Tespit sonucu')]:
        yol = KOK / detay[anahtar] if detay.get(anahtar) else None
        if yol and yol.exists():
            kolon.image(str(yol), caption=baslik, width='stretch', alt=f"{baslik} görüntü")
    if not hs.empty:
        st.dataframe(hs[['sira', 'guven', 'goreli_dt', 'dt_c', 'tmax_c', 'tcevre_c', 'siddet', 'oneri']].rename(columns={
            'sira': '#', 'guven': 'Güven', 'goreli_dt': 'Göreli ΔT', 'dt_c': 'ΔT (°C)', 'tmax_c': 'En yüksek (°C)',
            'tcevre_c': 'Çevre (°C)', 'siddet': 'Şiddet', 'oneri': 'Öneri'}).dropna(axis=1, how='all')
            .style.map(ui.siddet_stili, subset=['Şiddet']), hide_index=True, width='stretch', column_config={
                k: st.column_config.NumberColumn(format=f) for k, f in [
                    ('Güven', "%.2f"), ('Göreli ΔT', "%.2f"), ('ΔT (°C)', "%.1f"), ('En yüksek (°C)', "%.1f"),
                    ('Çevre (°C)', "%.1f")]})
    metin = _ozet(iid, detay, hs)
    st.download_button("Raporu indir", rapor.inceleme_raporu(detay, hs, metin), f"inceleme_raporu_{iid}.html", "text/html",
                       type="primary", icon=":material/description:", key=f"rapor_{iid}",
                       help="Tarayıcıda açılır; Ctrl+P ile PDF olarak kaydedilebilir.")
    with st.popover("Bu kaydı sil", icon=":material/delete:"):
        st.write(f"#{iid} numaralı inceleme ve görüntüleri silinecek.")
        if st.button("Evet, sil", type="primary", key=f"sil_{iid}"):
            db.inceleme_sil(iid)
            st.toast(f"İnceleme #{iid} silindi", icon=":material/delete:")
            st.rerun()


def goster():
    ui.sayfa_basligi("İnceleme geçmişi", "Veritabanına kaydedilen termal incelemeler")
    _incelemeler()
