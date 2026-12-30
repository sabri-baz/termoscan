"""SQLite tabanlı inceleme geçmişi.

Tablolar
--------
incelemeler       : her termal görüntü analizi (ekipman, konum, ayarlar, özet sonuç, görüntü yolları)
hotspotlar        : bir incelemede bulunan her sıcak bölge (ΔT, şiddet, kutu)
"""
import sqlite3
from datetime import datetime

import cv2
import pandas as pd

from core.ayarlar import VERITABANI, KAYIT_KLASORU, KRITIK_SIDDETLER

SEMA = """
CREATE TABLE IF NOT EXISTS incelemeler (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    tarih           TEXT    NOT NULL,
    ekipman         TEXT    NOT NULL,
    konum           TEXT,
    notlar          TEXT,
    kaynak_dosya    TEXT,
    palet           TEXT,
    skala_min       REAL,
    skala_max       REAL,
    guven_esigi     REAL,
    dt_esigi        REAL,
    hotspot_sayisi  INTEGER NOT NULL DEFAULT 0,
    en_yuksek_dt    REAL,
    dt_birim        TEXT,
    en_ciddi        TEXT,
    sure_ms         REAL,
    orijinal_yol    TEXT,
    isaretli_yol    TEXT
);
CREATE TABLE IF NOT EXISTS hotspotlar (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    inceleme_id  INTEGER NOT NULL REFERENCES incelemeler(id) ON DELETE CASCADE,
    sira         INTEGER,
    guven        REAL,
    goreli_dt    REAL,
    dt_c         REAL,
    tmax_c       REAL,
    tcevre_c     REAL,
    siddet       TEXT,
    oneri        TEXT,
    x1 INTEGER, y1 INTEGER, x2 INTEGER, y2 INTEGER
);
CREATE INDEX IF NOT EXISTS ix_hotspot_inceleme ON hotspotlar(inceleme_id);
CREATE INDEX IF NOT EXISTS ix_inceleme_tarih ON incelemeler(tarih);
"""


def baglan():
    VERITABANI.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(VERITABANI)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(SEMA)
    return con


def _zaman():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _kaydet_goruntu(bgr, ad):
    KAYIT_KLASORU.mkdir(parents=True, exist_ok=True)
    yol = KAYIT_KLASORU / ad
    cv2.imwrite(str(yol), bgr, [cv2.IMWRITE_JPEG_QUALITY, 92])
    return str(yol.relative_to(VERITABANI.parent.parent))


# ------------------------------------------------------------------ incelemeler
def inceleme_ekle(bilgi, tablo, orijinal_bgr, isaretli_bgr):
    """bilgi: dict(ekipman, konum, notlar, kaynak_dosya, palet, skala_min, skala_max, guven_esigi, dt_esigi, sure_ms)
    tablo: analiz tablosu (core.analiz.hotspot_analiz çıktısı). Dönüş: yeni kayıt id'si."""
    skala = 'ΔT °C' in tablo.columns
    en_yuksek = None if tablo.empty else float(tablo['ΔT °C' if skala else 'göreli ΔT'].max())
    from core.analiz import en_ciddi
    with baglan() as con:
        cur = con.execute(
            """INSERT INTO incelemeler (tarih, ekipman, konum, notlar, kaynak_dosya, palet, skala_min, skala_max,
                   guven_esigi, dt_esigi, hotspot_sayisi, en_yuksek_dt, dt_birim, en_ciddi, sure_ms)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (_zaman(), bilgi.get('ekipman') or 'Adsız ekipman', bilgi.get('konum'), bilgi.get('notlar'),
             bilgi.get('kaynak_dosya'), bilgi.get('palet'), bilgi.get('skala_min'), bilgi.get('skala_max'),
             bilgi.get('guven_esigi'), bilgi.get('dt_esigi'), len(tablo), en_yuksek,
             '°C' if skala else 'göreli', en_ciddi(tablo), bilgi.get('sure_ms')))
        iid = cur.lastrowid
        o = _kaydet_goruntu(orijinal_bgr, f"{iid:05d}_orijinal.jpg")
        i = _kaydet_goruntu(isaretli_bgr, f"{iid:05d}_isaretli.jpg")
        con.execute("UPDATE incelemeler SET orijinal_yol=?, isaretli_yol=? WHERE id=?", (o, i, iid))
        for _, r in tablo.iterrows():
            x1, y1, x2, y2 = r['kutu']
            con.execute(
                """INSERT INTO hotspotlar (inceleme_id, sira, guven, goreli_dt, dt_c, tmax_c, tcevre_c, siddet, oneri,
                       x1, y1, x2, y2) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (iid, int(r['#']), float(r['güven']), float(r['göreli ΔT']), r.get('ΔT °C'), r.get('en yüksek °C'),
                 r.get('çevre °C'), r['şiddet'], r['öneri'], x1, y1, x2, y2))
    return iid


def incelemeler(baslangic=None, bitis=None, arama=None, siddetler=None):
    sorgu, p = "SELECT * FROM incelemeler WHERE 1=1", []
    if baslangic:
        sorgu += " AND tarih >= ?"; p.append(f"{baslangic} 00:00:00")
    if bitis:
        sorgu += " AND tarih <= ?"; p.append(f"{bitis} 23:59:59")
    if arama:
        sorgu += " AND (ekipman LIKE ? OR konum LIKE ? OR notlar LIKE ?)"; p += [f"%{arama}%"] * 3
    if siddetler:
        sorgu += f" AND en_ciddi IN ({','.join('?' * len(siddetler))})"; p += list(siddetler)
    with baglan() as con:
        return pd.read_sql_query(sorgu + " ORDER BY tarih DESC, id DESC", con, params=p)


def inceleme_detay(iid):
    with baglan() as con:
        satir = con.execute("SELECT * FROM incelemeler WHERE id=?", (iid,)).fetchone()
        hs = pd.read_sql_query("SELECT * FROM hotspotlar WHERE inceleme_id=? ORDER BY sira", con, params=[iid])
    return (dict(satir) if satir else None), hs


def inceleme_sil(iid):
    detay, _ = inceleme_detay(iid)
    with baglan() as con:
        con.execute("DELETE FROM incelemeler WHERE id=?", (iid,))
    if detay:
        for k in ('orijinal_yol', 'isaretli_yol'):
            if detay.get(k):
                (VERITABANI.parent.parent / detay[k]).unlink(missing_ok=True)


def tum_hotspotlar():
    with baglan() as con:
        return pd.read_sql_query(
            """SELECT h.*, i.tarih, i.ekipman, i.konum FROM hotspotlar h
               JOIN incelemeler i ON i.id = h.inceleme_id ORDER BY i.tarih DESC""", con)


# ------------------------------------------------------------------ özet
def ozet():
    with baglan() as con:
        a = con.execute("SELECT COUNT(*), COALESCE(SUM(hotspot_sayisi),0), MAX(tarih), COUNT(DISTINCT ekipman) "
                        "FROM incelemeler").fetchone()
        kritik = con.execute(
            f"SELECT COUNT(*) FROM hotspotlar WHERE siddet IN ({','.join('?' * len(KRITIK_SIDDETLER))})",
            tuple(KRITIK_SIDDETLER)).fetchone()[0]
    return dict(inceleme=a[0], hotspot=a[1], son_tarih=a[2], ekipman=a[3], kritik=kritik)
