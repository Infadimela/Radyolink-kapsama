"""Kullanici ayarlari: %APPDATA%\\RadyolinkKapsama\\settings.json

API anahtari koda gomulmez; ayarlar ekranindan girilir ve yalnizca bu kullanici
klasorunde saklanir. Anahtari Google Cloud Console'da HTTP/IP ve API kisitlamasiyla
(yalnizca Elevation + Map Tiles) sinirlamaniz onerilir.
"""
from __future__ import annotations

import json
import os
import sys

DEFAULTS = {
    "google_api_key": "",
    "elevation_source": "opentopodata:srtm30m",  # google | opentopodata:<dataset> | local_hgt
    "opentopodata_url": "https://api.opentopodata.org/v1",
    "local_dem_folder": "",
    "imagery": "esri",  # esri | google  (yalnizca uydu goruntusu)
    "terrain": "none",  # none | google3d | ion | local
    "ion_token": "",
    "db_path": "",
    "map_center": [39.92, 32.85],
}


def app_dir():
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    d = os.path.join(base, "RadyolinkKapsama")
    os.makedirs(d, exist_ok=True)
    return d


def resource_path(rel):
    """PyInstaller tek-exe icinde paketlenmis dosyalarin yolu."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base, rel)


def default_db_path():
    exe_dir = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
    for cand in (os.path.join(exe_dir, "radyolink_urunler.db"),
                 os.path.join(app_dir(), "radyolink_urunler.db"),
                 resource_path(os.path.join("data", "radyolink_urunler.db"))):
        if os.path.exists(cand):
            return cand
    return ""


def load():
    s = dict(DEFAULTS)
    path = os.path.join(app_dir(), "settings.json")
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                s.update(json.load(f))
        except (OSError, ValueError):
            pass
    if not s.get("db_path") or not os.path.exists(s["db_path"]):
        s["db_path"] = default_db_path()
    return s


def save(s):
    with open(os.path.join(app_dir(), "settings.json"), "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=2)
