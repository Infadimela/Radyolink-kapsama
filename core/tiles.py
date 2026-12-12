"""Harita karo (raster) kaynaklari.

Google karolari YALNIZCA resmi Map Tiles API ile alinir (oturum belirteci + API anahtari).
mt0.google.com gibi resmi olmayan adresler Google sartlarina aykiridir ve kullanilmaz.
Map Tiles API: https://developers.google.com/maps/documentation/tile/2d-tiles-overview
"""
from __future__ import annotations

import requests

OSM = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
ESRI_SAT = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"

GOOGLE_TYPES = {"google_satellite": "satellite", "google_roadmap": "roadmap", "google_terrain": "terrain"}


def google_session(api_key, map_type="satellite", language="tr-TR", region="TR"):
    body = {"mapType": map_type, "language": language, "region": region}
    if map_type == "terrain":
        body["layerTypes"] = ["layerRoadmap"]
    r = requests.post("https://tile.googleapis.com/v1/createSession",
                      params={"key": api_key}, json=body, timeout=20)
    r.raise_for_status()
    return r.json()["session"]


def tile_url(basemap, api_key=""):
    """(url_sablonu, max_zoom, atif_metni) dondurur."""
    if basemap in GOOGLE_TYPES:
        if not api_key:
            raise ValueError("Google haritasi icin ayarlardan API anahtari girin.")
        sess = google_session(api_key, GOOGLE_TYPES[basemap])
        url = f"https://tile.googleapis.com/v1/2dtiles/{{z}}/{{x}}/{{y}}?session={sess}&key={api_key}"
        return url, 22, "Harita verileri ©Google"
    if basemap == "esri_satellite":
        return ESRI_SAT, 19, "Imagery ©Esri, Maxar, Earthstar Geographics"
    return OSM, 19, "© OpenStreetMap katkicilari"
