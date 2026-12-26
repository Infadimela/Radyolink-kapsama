"""Urun secenekleri (konfigurasyonlar).

Her urun icin birden cok secenek olur:
- Mod tablosu olan urunlerde (DB `radyo_modlari`) her bant x kanal x modulasyon bir secenektir;
  Tx gucu, Rx hassasiyeti ve kapasite ureticinin ayni satirindan birlikte gelir.
- Diger urunlerde otomatik secenekler: urun DB'sindeki metin alanlarindan (frekans bantlari x guc/modulasyon
  varyantlari) cikarilir. Kaynakta olmayan deger bos (None) kalir, uydurulmaz.
- Kullanici secenekleri: %APPDATA%\\RadyolinkKapsama\\kullanici.db icindeki `secenekler`
  tablosunda saklanir (urun DB'si salt okunur kalir).
"""
from __future__ import annotations

import os
import re
import sqlite3

from .db import Product, _nums, first_number, is_range, parse_gain_dbi, parse_sensitivity
from .texts_en import tr

OPTION_FIELDS = ["ad", "f_ghz", "ptx_dbm", "gtx_dbi", "grx_dbi", "sens_dbm",
                 "kapasite_mbps", "kanal_mhz", "notlar"]
_NUM = r"[-+]?\d+(?:[.,]\d+)?"
MAX_AUTO = 16


def _f(x):
    return float(str(x).replace(",", "."))


def labeled_values(text):
    """'22 (OU), 37 (RP, entegre PA)' -> [(22.0, 'OU'), (37.0, 'RP, entegre PA')]."""
    if not text:
        return []
    t = str(text).replace("−", "-").replace("–", "-")
    return [(_f(v), lab.strip()) for v, lab in
            re.findall(r"(" + _NUM + r")\s*(?:dBm|dBi)?\s*\(([^)]*)\)", t)]


def _key(label):
    m = re.match(r"[\w+]+", label or "", re.U)
    return m.group(0).lower() if m else ""


def parse_bands(text):
    """Frekans alanindan bant merkezleri (GHz) ve etiketleri."""
    if not text:
        return []
    out = []
    for seg in str(text).replace("–", "-").replace("−", "-").split(";"):
        lab = " ".join(tr(x) for x in re.findall(r"\(([^)]*)\)", seg))
        s = re.sub(r"\([^)]*\)", "", seg)
        unit = re.search(r"(GHz|MHz)", s, re.I)
        if not unit:
            continue
        div = 1000.0 if unit.group(1).lower() == "mhz" else 1.0
        s = re.sub(r"^[^\d]*:", "", s.strip())  # 'MB: 11/13' -> '11/13'
        for piece in s.split(","):
            ranges = re.findall(r"(\d+(?:[.,]\d+)?)\s*-\s*(\d+(?:[.,]\d+)?)", piece)
            if ranges:
                for a, b in ranges:
                    out.append(((_f(a) + _f(b)) / 2 / div, f"{a}-{b} {unit.group(1)}" + (f" ({lab})" if lab else "")))
            else:
                for n in re.findall(r"\d+(?:[.,]\d+)?", piece):
                    out.append((_f(n) / div, f"{n} {unit.group(1)}" + (f" ({lab})" if lab else "")))
    if not out and re.search(r"NATO", str(text), re.I) and re.search(r"\bIV\b", str(text)):
        out.append((4.7, "NATO Band IV 4.4-5.0 GHz"))
    seen, uniq = set(), []
    for f, lab in out:
        if round(f, 4) not in seen:
            seen.add(round(f, 4))
            uniq.append((round(f, 4), lab))
    return uniq


CLASS_TARGET_MBPS = {"350M": 350, "2.5G": 2500}


def mode_options(p: Product):
    """`radyo_modlari` satirlarindan secenekler. `varsayilan`: sinif hedefini karsilayan modlardan
    link butcesi (Tx - hassasiyet) en guclu olan; hicbiri karsilamiyorsa en yuksek kapasiteli."""
    bands = parse_bands(p.raw.get("frekans_bandi")) or [(None, "frequency not in source")]
    gain = parse_gain_dbi(p.raw.get("anten_kazanci_dbi"))
    opts = []
    for m in p.modes:
        for f, band in ([(m["f_ghz"], m["bant"])] if m["bant"] else bands):
            kanal, lo, hi = m["kanal_mhz"], m["kapasite_min_mbps"], m["kapasite_max_mbps"]
            name = " / ".join(x for x in (tr(band), f"{kanal:g} MHz" if kanal else "", tr(m["modulasyon"])) if x)
            notes = [f"capacity {lo:g}-{hi:g} Mbps"] if lo != hi else []
            opts.append({
                "id": f"mod-{p.id}-{f}-{kanal}-{m['modulasyon']}", "kaynak": "DB", "urun_id": p.id, "ad": name,
                "bant": tr(band), "modulasyon": tr(m["modulasyon"]), "varsayilan": False,
                "f_ghz": f, "ptx_dbm": m["ptx_dbm"], "gtx_dbi": gain, "grx_dbi": gain, "sens_dbm": m["sens_dbm"],
                "kapasite_mbps": lo, "kanal_mhz": kanal, "notlar": "; ".join(notes + [tr(m["kosul"]) or ""]).strip("; "),
            })
    target = CLASS_TARGET_MBPS.get(p.sinif)
    usable = [o for o in opts if o["ptx_dbm"] is not None and o["kapasite_mbps"] is not None]
    fits = [o for o in usable if target and o["kapasite_mbps"] >= target]
    if fits:
        best = max(fits, key=lambda o: o["ptx_dbm"] - o["sens_dbm"])
    else:
        best = max(usable, key=lambda o: o["kapasite_mbps"], default=opts[0])
    best["varsayilan"] = True
    return opts


def auto_options(p: Product):
    if p.modes:
        return mode_options(p)
    raw = p.raw
    # Moda baglanmamis araliktan (or. '-98 ... -67') en zayif uc alinir: her modda guvenli taraf
    s_text = raw.get("alici_hassasiyeti")
    plain_s = max(x for x in _nums(s_text) if x < 0) if is_range(s_text) else parse_sensitivity(s_text)
    range_note = f"Rx sensitivity is only a range in the source ({tr(s_text)}); the weakest end is used. " if is_range(s_text) else ""
    pw = labeled_values(raw.get("cikis_gucu_dbm"))
    sn = [(v, lab) for v, lab in labeled_values(raw.get("alici_hassasiyeti")) if v < 0]
    variants = []  # (etiket, ptx, sens)
    if pw:
        sdict = {_key(lab): v for v, lab in sn}
        default_s = plain_s if not sn else None
        for v, lab in pw:
            variants.append((lab, v, sdict.get(_key(lab), default_s)))
        for v, lab in sn:  # yalnizca hassasiyette olan etiketler
            if _key(lab) not in {_key(x) for _, x in pw}:
                variants.append((lab, None, v))
    elif sn:
        for v, lab in sn:
            variants.append((lab, first_number(raw.get("cikis_gucu_dbm")), v))
    else:
        variants.append(("", first_number(raw.get("cikis_gucu_dbm")),
                         plain_s))
    bands = parse_bands(raw.get("frekans_bandi")) or [(None, "frequency not in source")]
    gain = parse_gain_dbi(raw.get("anten_kazanci_dbi"))
    opts = []
    for f, flab in bands:
        for lab, ptx, sens in variants:
            if len(opts) >= MAX_AUTO:
                break
            # Varyant etiketi veri hizi ise (or. "100 Mbps") kapasite urunun tamami degil o hizdir
            rate = re.fullmatch(r"(\d+(?:[.,]\d+)?)\s*Mbps", lab)
            name = flab + (f" / {tr(lab)}" if lab else "")
            opts.append({
                "id": f"db-{p.id}-{len(opts)}", "kaynak": "DB", "urun_id": p.id, "ad": name,
                "f_ghz": f, "ptx_dbm": ptx, "gtx_dbi": gain, "grx_dbi": gain, "sens_dbm": sens,
                # Etiket modulasyon ise ('QPSK') urunun en yuksek kapasitesi o moda ait degildir
                "kapasite_mbps": _f(rate.group(1)) if rate else None if re.search(r"QAM|PSK", lab) else p.capacity_mbps,
                "kanal_mhz": None,
                "notlar": range_note + "Automatic from the product DB. Empty fields are not in the source; enter them by hand.",
            })
    return opts


def normalize_sens(v):
    """Alici hassasiyeti (dBm) negatiftir; +80 gibi isaretsiz girilen deger -80 kabul edilir."""
    return -v if v is not None and v > 0 else v


class UserOptions:
    def __init__(self, path):
        self.path = path
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with self._con() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS secenekler (
                id INTEGER PRIMARY KEY AUTOINCREMENT, urun_id INTEGER, ad TEXT,
                f_ghz REAL, ptx_dbm REAL, gtx_dbi REAL, grx_dbi REAL, sens_dbm REAL,
                kapasite_mbps REAL, kanal_mhz REAL, notlar TEXT)""")

    def _con(self):
        c = sqlite3.connect(self.path)
        c.row_factory = sqlite3.Row
        return c

    def list(self, urun_id):
        with self._con() as c:
            rows = c.execute("SELECT * FROM secenekler WHERE urun_id=? ORDER BY id", (urun_id,)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["id"] = f"u-{d['id']}"
            d["kaynak"] = "Kullanici"
            out.append(d)
        return out

    def save(self, opt):
        vals = {k: opt.get(k) for k in OPTION_FIELDS}
        for k in OPTION_FIELDS[1:-1]:
            v = vals[k]
            vals[k] = None if v in (None, "") else float(str(v).replace(",", "."))
        vals["sens_dbm"] = normalize_sens(vals["sens_dbm"])
        oid = str(opt.get("id") or "")
        with self._con() as c:
            if oid.startswith("u-"):
                n = int(oid[2:])
                c.execute(f"UPDATE secenekler SET {', '.join(k + '=?' for k in OPTION_FIELDS)} WHERE id=?",
                          [vals[k] for k in OPTION_FIELDS] + [n])
            else:
                cur = c.execute(f"INSERT INTO secenekler (urun_id, {', '.join(OPTION_FIELDS)}) VALUES (?{', ?' * len(OPTION_FIELDS)})",
                                [int(opt["urun_id"])] + [vals[k] for k in OPTION_FIELDS])
                n = cur.lastrowid
        return f"u-{n}"

    def delete(self, oid):
        if str(oid).startswith("u-"):
            with self._con() as c:
                c.execute("DELETE FROM secenekler WHERE id=?", (int(str(oid)[2:]),))
