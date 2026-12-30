import altair as alt
import pandas as pd
import streamlit as st

from core import arayuz as ui
from core import veritabani as db
from core.ayarlar import SIDDET_RENK_HEX, SIDDET_SIRA, KRITIK_SIDDETLER


KISAYOLLAR = [
    ("termal", "thermostat", "Termal analiz", "Tek bir termal görüntüde sıcak noktaları bulur ve şiddetini derecelendirir."),
    ("video", "movie", "Video analizi", "Termal videoyu kare kare inceler, ΔT'nin zamanla değişimini çizer."),
]


def _kisayollar():
    st.subheader("Analize başlayın", anchor=False)
    for kolon, (anahtar, ikon, baslik, aciklama) in zip(st.columns(2), KISAYOLLAR):
        with kolon, ui.kart(f"kisayol_{anahtar}", height="stretch"):
            st.markdown(f"### :orange[:material/{ikon}:] {baslik}")
            st.caption(aciklama)
            st.space("stretch")
            if st.button(f"{baslik} sayfasını aç", key=f"ac_{anahtar}", width="stretch",
                         type="primary" if anahtar == "termal" else "secondary"):
                st.switch_page(st.session_state["analiz_sayfalari"][anahtar])


def goster():
    ui.sayfa_basligi("Genel bakış", "Kayıtlı termal incelemelerin ve bulguların özeti")
    o = db.ozet()
    ui.kpi([
        ("Toplam inceleme", o['inceleme'], f"{o['ekipman']} farklı ekipman", "fact_check", "blue"),
        ("Tespit edilen hotspot", o['hotspot'], "tüm incelemelerde", "local_fire_department", "orange"),
        ("Kritik bulgu", o['kritik'], "arıza, ciddi arıza, yüksek", "warning", "red"),
    ])

    inc = db.incelemeler()
    if inc.empty:
        _kisayollar()
        st.caption("Kaydettiğiniz incelemelerin grafikleri ve listesi bu sayfada görünecek.")
        return

    hs = db.tum_hotspotlar()
    sol, sag = st.columns([1.1, 1])
    with sol, ui.kart("siddet", height="stretch"):
        st.subheader("Bulguların şiddet dağılımı", anchor=False)
        if hs.empty:
            st.caption("Kayıtlı incelemelerde hotspot bulunmadı.")
        else:
            d = hs['siddet'].value_counts().rename_axis('şiddet').reset_index(name='adet')
            sira = [s for s in SIDDET_SIRA if s in set(d['şiddet'])]
            grafik = alt.Chart(d).mark_bar(cornerRadiusEnd=4, size=26).encode(
                y=alt.Y('şiddet:N', sort=sira, title=None, axis=alt.Axis(labelLimit=200)),
                x=alt.X('adet:Q', title='Hotspot sayısı', axis=alt.Axis(tickMinStep=1, format='d')),
                color=alt.Color('şiddet:N', scale=alt.Scale(domain=sira, range=[SIDDET_RENK_HEX[s] for s in sira]),
                                legend=None),
                tooltip=['şiddet', 'adet']).properties(height=260)
            st.altair_chart(grafik, width='stretch')
    with sag, ui.kart("gunluk", height="stretch"):
        st.subheader("Günlük inceleme sayısı", anchor=False)
        g = (inc.assign(gun=pd.to_datetime(inc['tarih']).dt.strftime('%d.%m.%Y'))
             .groupby('gun', sort=False).size().reset_index(name='inceleme').iloc[::-1].tail(30))
        grafik = alt.Chart(g).mark_bar(color='#2563EB', cornerRadiusEnd=3, size=28).encode(
            x=alt.X('gun:O', title=None, sort=None, axis=alt.Axis(labelAngle=0)),
            y=alt.Y('inceleme:Q', title='İnceleme', axis=alt.Axis(tickMinStep=1, format='d')),
            tooltip=['gun', 'inceleme']).properties(height=260)
        st.altair_chart(grafik, width='stretch')

    st.subheader("Son incelemeler")
    son = inc.head(10).copy()
    son['ΔT'] = [None if pd.isna(dt) else (f"{dt:.1f} °C" if birim == '°C' else f"{dt:.2f}")
                 for dt, birim in zip(son['en_yuksek_dt'], son['dt_birim'])]
    son['tarih'] = son['tarih'].str[:16]
    tablo = son[['id', 'tarih', 'ekipman', 'konum', 'hotspot_sayisi', 'ΔT', 'en_ciddi']].rename(columns={
        'id': 'No', 'tarih': 'Tarih', 'ekipman': 'Ekipman', 'konum': 'Konum', 'hotspot_sayisi': 'Hotspot',
        'ΔT': 'En yüksek ΔT', 'en_ciddi': 'Durum'})
    st.dataframe(tablo.style.map(ui.siddet_stili, subset=['Durum']), hide_index=True, width='stretch',
                 column_config={'No': st.column_config.NumberColumn(format="#%d", width="small")})

    kritik = hs[hs['siddet'].isin(KRITIK_SIDDETLER)]
    if not kritik.empty:
        st.subheader("Öncelikli müdahale gerektiren bulgular")
        st.dataframe(kritik[['tarih', 'ekipman', 'konum', 'sira', 'dt_c', 'goreli_dt', 'siddet', 'oneri']].rename(columns={
            'tarih': 'Tarih', 'ekipman': 'Ekipman', 'konum': 'Konum', 'sira': 'Hotspot', 'dt_c': 'ΔT (°C)',
            'goreli_dt': 'Göreli ΔT', 'siddet': 'Şiddet', 'oneri': 'Öneri'}).dropna(axis=1, how='all')
            .style.map(ui.siddet_stili, subset=['Şiddet']), hide_index=True, width='stretch', column_config={
                'ΔT (°C)': st.column_config.NumberColumn(format="%.1f"),
                'Göreli ΔT': st.column_config.NumberColumn(format="%.2f")})

    _kisayollar()
