"""Uydu goruntusu karo kaynaklari (harita yalnizca uydu goruntusu kullanir).

Google karolari YALNIZCA resmi Map Tiles API ile alinir (oturum belirteci + API anahtari).
mt0.google.com gibi resmi olmayan adresler Google sartlarina aykiridir ve kullanilmaz.
https://developers.google.com/maps/documentation/tile/2d-tiles-overview
"""
from __future__ import annotations

import requests

ESRI_SAT = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
# Esri, verinin olmadigi yakinlastirmalarda "Map data not yet available" karosu dondurur.
# Bu karoyla ayni olan karolar atilir ve harita bir ust seviyedeki goruntuyu buyutup gosterir.
ESRI_MISSING = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/19/0/0"


def google_session(api_key, map_type="satellite", language="en-US", region="TR"):
    r = requests.post("https://tile.googleapis.com/v1/createSession", params={"key": api_key},
                      json={"mapType": map_type, "language": language, "region": region}, timeout=20)
    r.raise_for_status()
    return r.json()["session"]


def imagery_config(source, api_key=""):
    """Haritanin kullanacagi uydu karo sablonu. Hata olursa Esri'ye duser."""
    if source == "google":
        if not api_key:
            return {"url": ESRI_SAT, "maxZoom": 19, "credit": "Esri, Maxar, Earthstar Geographics", "discard": ESRI_MISSING,
                    "warning": "Enter an API key in Settings to use Google satellite; using Esri satellite instead."}
        try:
            sess = google_session(api_key)
        except Exception as e:  # noqa: BLE001
            return {"url": ESRI_SAT, "maxZoom": 19, "credit": "Esri, Maxar, Earthstar Geographics", "discard": ESRI_MISSING,
                    "warning": f"Could not open a Google Map Tiles session ({e}); using Esri satellite instead."}
        return {"url": f"https://tile.googleapis.com/v1/2dtiles/{{z}}/{{x}}/{{y}}?session={sess}&key={api_key}",
                "maxZoom": 22, "credit": "Google"}
    return {"url": ESRI_SAT, "maxZoom": 19, "credit": "Esri, Maxar, Earthstar Geographics", "discard": ESRI_MISSING}
