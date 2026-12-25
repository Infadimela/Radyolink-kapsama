"""Radyolink urun veritabani (SQLite, tablo `urunler`) okuyucu.

Veritabanindaki teknik alanlar metin (ornek: '22 (OU), 37 (RP, entegre PA)',
'4.4–5.875 GHz'). Burada hesap icin sayisal 'varsayilan' degerler cikarilir;
kullanici arayuzde her degeri duzeltebilir. Kaynakta olmayan alan None kalir.
"""
from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass, field

from .texts_en import tr

_NUM = r"[-+]?\d+(?:[.,]\d+)?"


def _nums(text):
    if text is None:
        return []
    if isinstance(text, (int, float)):
        return [float(text)]
    t = str(text).replace("−", "-").replace("–", "-").replace("…", " ")
    return [float(x.replace(",", ".")) for x in re.findall(_NUM, t)]


def first_number(text):
    n = _nums(text)
    return n[0] if n else None


def max_number(text):
    n = _nums(text)
    return max(n) if n else None


def parse_freq_ghz(text):
    """Ilk bant/araligin ortasi (GHz). '4.4–5.875 GHz' -> 5.1375, '7/8, 13/15 GHz' -> 7.
    Sayi yoksa yalnizca 'NATO Band IV' (4.4–5.0 GHz) taninir; digerleri None (elle girilir)."""
    if not text:
        return None
    t = str(text).replace("–", "-").replace("−", "-")
    unit = re.search(r"(GHz|MHz)", t, re.I)
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:-\s*(\d+(?:[.,]\d+)?))?", t)
    if not m or not unit:
        return 4.7 if re.search(r"NATO", t, re.I) and re.search(r"\bIV\b", t) else None
    a = float(m.group(1).replace(",", "."))
    b = float(m.group(2).replace(",", ".")) if m.group(2) else a
    f = (a + b) / 2
    return f / 1000 if unit.group(1).lower() == "mhz" else f


def parse_gain_dbi(text):
    """'23 (entegre)' -> 23; '... 2 ft ≈ 50 dBi' -> 50; yalnizca cap verilmisse (cm/ft) None."""
    if not text:
        return None
    t = str(text)
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*dBi", t)
    if m:
        return float(m.group(1).replace(",", "."))
    if re.search(r"\b(cm|ft)\b", t):
        return None
    return first_number(t)


def parse_range_km(text):
    """'2.7 – 3.7 @%99.95' -> 3.7 (kullanilabilirlik kismi atilir)."""
    if not text:
        return None
    return max_number(re.split(r"[@%]", str(text))[0])


def parse_sensitivity(text):
    """En hassas (en dusuk) dBm degeri; '-98 … -67 dBm' -> -98."""
    n = [x for x in _nums(text) if x < 0]
    return min(n) if n else None


def is_range(text):
    """'-98 … -67 dBm' gibi, moda baglanmamis aralik mi (etiketli degerler aralik sayilmaz)."""
    return bool(text) and "(" not in str(text) and len([x for x in _nums(text) if x < 0]) > 1


@dataclass
class Product:
    id: int
    sinif: str
    uretici: str
    model: str
    raw: dict
    f_ghz: float | None
    ptx_dbm: float | None
    gain_dbi: float | None
    sens_dbm: float | None
    range_km: float | None
    capacity_mbps: float | None
    modes: list = field(default_factory=list)  # `radyo_modlari` satirlari (uretici sirasiyla)

    @property
    def multipoint(self):
        """Uretici kaynaginda cok nokta destegi yaziyor mu (DB `topoloji` alani)."""
        return "çok nokta" in str(self.raw.get("topoloji") or "").lower()

    @property
    def label(self):
        return f"[{tr(self.sinif)}] {self.uretici} {self.model}"


def load_products(db_path: str, sinif_filter: str | None = None) -> list[Product]:
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        q = "SELECT * FROM urunler"
        args = ()
        if sinif_filter == "350M":
            q = "SELECT * FROM v_350m"
        elif sinif_filter == "2.5G":
            q = "SELECT * FROM v_2500m"
        rows = [dict(r) for r in con.execute(q, args)]
        modes = {}
        # Kullanici ayarlardan eski bir DB secmis olabilir; tablo yoksa mod listesi bos kalir
        if con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='radyo_modlari'").fetchone():
            for m in con.execute("SELECT * FROM radyo_modlari ORDER BY id"):
                modes.setdefault(m["urun_id"], []).append(dict(m))
    finally:
        con.close()
    out = []
    for r in rows:
        out.append(Product(
            id=r.get("id"), sinif=r.get("sinif") or "", uretici=tr(r.get("uretici")) or "",
            model=tr(r.get("model")) or "", raw=r,
            f_ghz=parse_freq_ghz(r.get("frekans_bandi")),
            ptx_dbm=first_number(r.get("cikis_gucu_dbm")),
            gain_dbi=parse_gain_dbi(r.get("anten_kazanci_dbi")),
            sens_dbm=parse_sensitivity(r.get("alici_hassasiyeti")),
            range_km=parse_range_km(r.get("menzil_km")),
            capacity_mbps=r.get("kapasite_max_mbps"),
            modes=modes.get(r.get("id"), []),
        ))
    return out


# Arayuzde gosterilecek alanlar (etiket, sutun)
INFO_FIELDS = [
    ("Capacity (Mbps)", "kapasite_max_mbps"), ("Capacity note", "kapasite_notu"),
    ("Meets 350M one way", "tek_yon_350_uygun"), ("Meets 2.5G one way", "tek_yon_2500_uygun"),
    ("Topology", "topoloji"), ("Multipoint (max stations)", "cok_nokta_maks"),
    ("Frequency", "frekans_bandi"), ("Duplex", "dupleks"), ("Channel", "kanal_genisligi"),
    ("Modulation", "modulasyon"), ("Latency", "gecikme"),
    ("Availability/BER", "kullanilabilirlik_ber"), ("Output power (dBm)", "cikis_gucu_dbm"),
    ("Antenna gain (dBi)", "anten_kazanci_dbi"), ("Receiver sensitivity", "alici_hassasiyeti"),
    ("System gain (dB)", "sistem_kazanci_db"), ("Range (km)", "menzil_km"),
    ("Encryption", "sifreleme"), ("FIPS", "fips"), ("Environmental", "cevresel_sertifika"),
    ("ECCM/anti-jam", "eccm_antijam"), ("Assessment", "degerlendirme"),
    ("Source", "kaynak_url"),
]
