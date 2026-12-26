"""Yukseklik (DEM) saglayicilari.

- GoogleElevationProvider : Google Maps Elevation API (API anahtari gerekir, ucretli/kotali).
- OpenTopoDataProvider    : api.opentopodata.org (SRTM 30 m, ASTER, EU-DEM...). Ucretsiz, 1 istek/sn.
- LocalHGTProvider        : Bilgisayardaki SRTM .hgt dosyalari (tamamen cevrimdisi).

Not: Google Maps Platform sartlari Elevation API verisinin Google haritasi disinda
gosterilmesini ve kalici onbellege alinmasini kisitlar. Bu nedenle Google yukseklik
verisi yalnizca bellek ici onbellekte tutulur. Kisitsiz kullanim icin SRTM/Copernicus secin.
"""
from __future__ import annotations

import math
import os
import time

import numpy as np
import requests

from .rf import path_points

UA = {"User-Agent": "RadyolinkKapsama/0.1"}


class ElevationError(RuntimeError):
    pass


class ElevationProvider:
    name = "base"

    def __init__(self):
        self._cache = {}

    def profile(self, lat1, lon1, lat2, lon2, n):
        """(nokta listesi, mesafe dizisi [m], yukseklik dizisi [m]) dondurur."""
        key = (round(lat1, 6), round(lon1, 6), round(lat2, 6), round(lon2, 6), n)
        if key in self._cache:
            return self._cache[key]
        pts, dist = path_points(lat1, lon1, lat2, lon2, n)
        elev = np.asarray(self.points(pts), dtype=float)
        res = (pts, dist, elev)
        self._cache[key] = res
        return res

    def points(self, pts):
        raise NotImplementedError


class GoogleElevationProvider(ElevationProvider):
    name = "Google Elevation API"
    URL = "https://maps.googleapis.com/maps/api/elevation/json"
    MAX_PER_REQ = 256  # URL uzunlugu icin guvenli sinir (API 512'ye izin verir)

    def __init__(self, api_key: str):
        super().__init__()
        if not api_key:
            raise ElevationError("No Google API key entered in Settings.")
        self.key = api_key

    def profile(self, lat1, lon1, lat2, lon2, n):
        # Google 'path' + 'samples' ile tek istekte esit aralikli profil verir
        n = min(n, 512)
        key = (round(lat1, 6), round(lon1, 6), round(lat2, 6), round(lon2, 6), n)
        if key in self._cache:
            return self._cache[key]
        r = requests.get(self.URL, params={
            "path": f"{lat1},{lon1}|{lat2},{lon2}", "samples": n, "key": self.key},
            headers=UA, timeout=30)
        data = r.json()
        if data.get("status") != "OK":
            raise ElevationError(f"Google Elevation: {data.get('status')} {data.get('error_message', '')}")
        pts = [(p["location"]["lat"], p["location"]["lng"]) for p in data["results"]]
        elev = np.array([p["elevation"] for p in data["results"]], dtype=float)
        _, dist = path_points(lat1, lon1, lat2, lon2, len(pts))
        res = (pts, dist, elev)
        self._cache[key] = res
        return res

    def points(self, pts):
        out = []
        for i in range(0, len(pts), self.MAX_PER_REQ):
            chunk = pts[i:i + self.MAX_PER_REQ]
            loc = "|".join(f"{a:.6f},{b:.6f}" for a, b in chunk)
            r = requests.get(self.URL, params={"locations": loc, "key": self.key},
                             headers=UA, timeout=30)
            data = r.json()
            if data.get("status") != "OK":
                raise ElevationError(f"Google Elevation: {data.get('status')}")
            out += [p["elevation"] for p in data["results"]]
        return out


class OpenTopoDataProvider(ElevationProvider):
    """Acik veri. dataset: srtm30m, srtm90m, aster30m, eudem25m, mapzen."""
    MAX_PER_REQ = 100

    def __init__(self, dataset="srtm30m", base_url="https://api.opentopodata.org/v1"):
        super().__init__()
        self.dataset = dataset
        self.base = base_url.rstrip("/")
        self.name = f"OpenTopoData ({dataset})"
        self._last = 0.0

    def points(self, pts):
        out = []
        for i in range(0, len(pts), self.MAX_PER_REQ):
            wait = 1.05 - (time.time() - self._last)  # genel sunucu: 1 istek/sn
            if wait > 0:
                time.sleep(wait)
            chunk = pts[i:i + self.MAX_PER_REQ]
            loc = "|".join(f"{a:.6f},{b:.6f}" for a, b in chunk)
            r = requests.get(f"{self.base}/{self.dataset}", params={"locations": loc},
                             headers=UA, timeout=30)
            self._last = time.time()
            data = r.json()
            if data.get("status") != "OK":
                raise ElevationError(f"OpenTopoData: {data.get('error', data.get('status'))}")
            out += [p["elevation"] if p["elevation"] is not None else 0.0
                    for p in data["results"]]
        return out


class LocalHGTProvider(ElevationProvider):
    """SRTM .hgt karolari (N39E032.hgt gibi), 1" (3601x3601) veya 3" (1201x1201)."""
    name = "Local SRTM .hgt"

    def __init__(self, folder: str):
        super().__init__()
        if not folder or not os.path.isdir(folder):
            raise ElevationError("Local elevation folder not found.")
        self.folder = folder
        self._tiles = {}

    def _tile(self, lat_i, lon_i):
        k = (lat_i, lon_i)
        if k not in self._tiles:
            ns = "N" if lat_i >= 0 else "S"
            ew = "E" if lon_i >= 0 else "W"
            fname = f"{ns}{abs(lat_i):02d}{ew}{abs(lon_i):03d}.hgt"
            path = os.path.join(self.folder, fname)
            if not os.path.exists(path):
                raise ElevationError(f"Elevation tile missing: {fname}")
            size = os.path.getsize(path)
            n = int(round(math.sqrt(size / 2)))
            self._tiles[k] = np.memmap(path, dtype=">i2", mode="r", shape=(n, n))
        return self._tiles[k]

    def elevation(self, lat, lon):
        lat_i, lon_i = math.floor(lat), math.floor(lon)
        t = self._tile(lat_i, lon_i)
        n = t.shape[0] - 1
        y = (lat_i + 1 - lat) * n
        x = (lon - lon_i) * n
        y0, x0 = min(int(y), n - 1), min(int(x), n - 1)
        fy, fx = y - y0, x - x0
        q = t[y0:y0 + 2, x0:x0 + 2].astype(float)
        q[q == -32768] = 0.0
        return (q[0, 0] * (1 - fx) * (1 - fy) + q[0, 1] * fx * (1 - fy)
                + q[1, 0] * (1 - fx) * fy + q[1, 1] * fx * fy)

    def points(self, pts):
        return [self.elevation(a, b) for a, b in pts]


def make_provider(settings: dict) -> ElevationProvider:
    src = settings.get("elevation_source", "opentopodata:srtm30m")
    if src == "google":
        return GoogleElevationProvider(settings.get("google_api_key", ""))
    if src == "local_hgt":
        return LocalHGTProvider(settings.get("local_dem_folder", ""))
    if src.startswith("opentopodata:"):
        return OpenTopoDataProvider(src.split(":", 1)[1],
                                    settings.get("opentopodata_url", "https://api.opentopodata.org/v1"))
    raise ElevationError(f"Unknown elevation source: {src}")
