"""İsteğe bağlı yapay zekâ özeti (EVREN LLM API, OpenAI uyumlu).

Tespit, ΔT ve şiddet kararını sistem verir; dil modeli yalnızca bu bulguları düz metne çevirir. Görüntü, ekipman adı,
konum ve notlar gönderilmez. Anahtar evren_anahtar.txt dosyasından okunur; dosya boşsa özellik panelde görünmez.
"""
import json
import re
import urllib.error
import urllib.request

import pandas as pd

from core.ayarlar import KOK

ADRES = "https://evren-llmapi.ssyz.org.tr/v1"
MODEL = "deepseek-v4.1-flash"
ANAHTAR_DOSYASI = KOK / "evren_anahtar.txt"
YONERGE = ("Sen termal inceleme raporu yazan bir asistansın. Yalnızca verilen bulguları kullan. Verilmeyen sayı, sıcaklık, "
           "arıza nedeni veya ekipman adı ekleme. Göreli ΔT'yi °C gibi yazma. Türkçe, sade, en fazla 5 cümlelik tek paragraf "
           "yaz: genel durum, en ciddi bulgu, öncelik sırası. Liste, başlık ve biçimlendirme kullanma.")


class OzetHatasi(Exception):
    """Kullanıcıya gösterilecek, anahtarı içermeyen hata iletisi."""


def anahtar():
    try:
        satirlar = ANAHTAR_DOSYASI.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError):
        return None
    return next((s.strip() for s in satirlar if s.strip() and not s.strip().startswith("#")), None)


def _bulgular(detay, hs):
    celsius = detay.get("dt_birim") == "°C"
    satirlar = [f"Genel durum: {detay['en_ciddi']}. Hotspot sayısı: {detay['hotspot_sayisi']}. "
                + ("ΔT °C cinsinden, kamera skalasından kestirilmiştir." if celsius else "ΔT görelidir (0–1), °C değildir.")]
    for _, r in hs.iterrows():
        dt = f"{r['dt_c']:.1f} °C" if celsius and not pd.isna(r['dt_c']) else f"{r['goreli_dt']:.2f} (göreli)"
        satirlar.append(f"Hotspot {int(r['sira'])}: ΔT {dt}, şiddet {r['siddet']}, öneri {r['oneri']}")
    return "\n".join(satirlar)


def _sayilar(metin):
    return {float(s.replace(",", ".")) for s in re.findall(r"\d+(?:[.,]\d+)?", metin)}


def ozetle(detay, hs, sure=60):
    """Dönüş: (özet metni, bulgularda bulunmayan sayılar)."""
    veri = _bulgular(detay, hs)
    govde = {"model": MODEL, "temperature": 0.2, "max_tokens": 3000,
             "messages": [{"role": "system", "content": YONERGE}, {"role": "user", "content": veri}]}
    istek = urllib.request.Request(ADRES + "/chat/completions", json.dumps(govde).encode("utf-8"), {
        "Authorization": f"Bearer {anahtar()}", "Content-Type": "application/json", "User-Agent": "TermoScan"})
    try:
        with urllib.request.urlopen(istek, timeout=sure) as y:
            metin = json.load(y)["choices"][0]["message"].get("content") or ""
    except urllib.error.HTTPError as e:
        ayrinti = e.read(2000).decode("utf-8", "ignore")
        if "terms_not_accepted" in ayrinti:
            raise OzetHatasi("EVREN kullanım şartları henüz onaylanmamış. EVREN hesabınızdan onaylayıp yeniden deneyin.") from None
        ileti = {401: "Anahtar geçersiz veya süresi dolmuş.", 403: "Bu anahtarın sohbet izni yok.",
                 404: f"Model bulunamadı ({MODEL}).", 429: "Kullanım sınırına ulaşıldı, biraz sonra deneyin."}
        raise OzetHatasi(ileti.get(e.code, f"EVREN hata verdi (kod {e.code}).")) from None
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        raise OzetHatasi("EVREN'e ulaşılamadı. İnternet bağlantısını kontrol edin.") from None
    metin = re.sub(r"<think>.*?</think>", "", metin, flags=re.S).strip()
    if not metin:
        raise OzetHatasi("EVREN boş yanıt verdi, yeniden deneyin.")
    return metin, sorted(_sayilar(metin) - _sayilar(veri))
