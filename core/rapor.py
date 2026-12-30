"""Kayıtlı bir incelemeden tek dosyalık, yazdırılabilir HTML rapor üretir (görüntüler dosyaya gömülüdür)."""
import base64
from html import escape

import pandas as pd

from core.ayarlar import KOK, PROJE_ADI, SIDDET_RENK_HEX

STIL = """body{font:14px/1.5 'Segoe UI',Arial,sans-serif;color:#1E293B;max-width:900px;margin:32px auto;padding:0 24px}
h1{font-size:24px;margin:0}h2{font-size:17px;margin:28px 0 8px}.alt{color:#64748B;margin:4px 0 20px}
table{border-collapse:collapse;width:100%}th,td{border:1px solid #DFE5EC;padding:7px 9px;text-align:left}
th{background:#F1F4F8}.bilgi th{width:28%}.gor{display:flex;gap:16px}.gor figure{flex:1;margin:0}
.gor img{width:100%;border:1px solid #DFE5EC}figcaption{color:#64748B;font-size:13px}
.not{color:#64748B;font-size:12.5px;margin-top:24px}@media print{body{margin:0 auto}tr,figure{break-inside:avoid}}"""


def _sayi(v, hane):
    return "—" if v is None or pd.isna(v) else f"{float(v):.{hane}f}".replace(".", ",")


def _gorsel(goreli_yol, baslik):
    yol = KOK / str(goreli_yol).replace("\\", "/") if goreli_yol else None
    if yol is None or not yol.exists():
        return ""
    b64 = base64.b64encode(yol.read_bytes()).decode()
    return (f'<figure><img src="data:image/jpeg;base64,{b64}" alt="{escape(baslik)}">'
            f'<figcaption>{escape(baslik)}</figcaption></figure>')


def inceleme_raporu(detay, hs, ozet=None):
    """detay, hs: core.veritabani.inceleme_detay çıktısı. Dönüş: UTF-8 HTML (bytes)."""
    celsius = detay.get("dt_birim") == "°C"
    birim = " °C" if celsius else " (göreli)"
    en_yuksek = _sayi(detay.get("en_yuksek_dt"), 1 if celsius else 2)
    bilgiler = [
        ("Ekipman", detay.get("ekipman")), ("Konum", detay.get("konum")), ("Tarih", detay["tarih"][:16]),
        ("Genel durum", detay.get("en_ciddi")), ("Hotspot sayısı", detay.get("hotspot_sayisi")),
        ("En yüksek ΔT", en_yuksek + (birim if en_yuksek != "—" else "")), ("Not", detay.get("notlar")),
        ("Kaynak dosya", detay.get("kaynak_dosya")),
    ]
    bilgi = "".join(f"<tr><th>{a}</th><td>{escape(str(v)) if v not in (None, '') else '—'}</td></tr>" for a, v in bilgiler)

    if hs.empty:
        bulgular = "<p>Bu incelemede hotspot bulunmadı.</p>"
    else:
        satirlar = ""
        for _, r in hs.iterrows():
            renk = SIDDET_RENK_HEX.get(r["siddet"], "#1E293B")
            satirlar += (f"<tr><td>{int(r['sira'])}</td><td>{_sayi(r['guven'], 2)}</td><td>{_sayi(r['goreli_dt'], 2)}</td>"
                         + (f"<td>{_sayi(r['dt_c'], 1)}</td>" if celsius else "")
                         + f'<td style="border-left:5px solid {renk}"><b>{escape(str(r["siddet"]))}</b></td>'
                         + f"<td>{escape(str(r['oneri']))}</td></tr>")
        bulgular = ("<table><tr><th>#</th><th>Güven</th><th>Göreli ΔT</th>" + ("<th>ΔT (°C)</th>" if celsius else "")
                    + f"<th>Şiddet</th><th>Öneri</th></tr>{satirlar}</table>")

    aciklama = ("°C değerleri kamera skalasından kestirilmiştir, radyometrik ölçüm değildir." if celsius else
                "ΔT görelidir (0–1); kamera skalası girilmediği için °C hesaplanmamıştır.")
    ozet_html = (f'<h2>Özet</h2><p>{escape(ozet)}</p><p class="not">Bu özet, aşağıdaki bulgulardan bir dil modeliyle '
                 "yazılmıştır; tespit ve şiddet kararı sisteme aittir.</p>") if ozet else ""
    return f"""<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><title>İnceleme raporu #{detay['id']}</title>
<style>{STIL}</style></head><body><h1>Termal inceleme raporu #{detay['id']}</h1>
<p class="alt">TermoScan · {escape(PROJE_ADI)}</p><table class="bilgi">{bilgi}</table>{ozet_html}
<h2>Görüntüler</h2><div class="gor">{_gorsel(detay.get('orijinal_yol'), 'Orijinal')}{_gorsel(detay.get('isaretli_yol'), 'Tespit sonucu')}</div>
<h2>Bulgular</h2>{bulgular}
<p class="not">{aciklama} Sonuçlar karar desteği içindir; müdahaleden önce yetkili personel tarafından doğrulanmalıdır.</p>
</body></html>""".encode("utf-8")
