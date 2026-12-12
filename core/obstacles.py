"""Kullanicinin haritada cizdigi engeller (bitki ortusu, bina).

Her sekil bir cokgendir ([[lon, lat], ...]) ve ortalama bir yukseklige (m) sahiptir.
Profil uzerindeki bir nokta bir veya birden cok sekil icindeyse, o noktaya en yuksek
engel yuksekligi araziye eklenir (bicak sirti kirinimina girer).
"""
from __future__ import annotations

import numpy as np

TYPES = {"bitki": 1, "bina": 2}


class Obstacles:
    def __init__(self, shapes=None):
        self.items = []
        for s in shapes or []:
            if s.get("analiz") is False:
                continue
            coords = s.get("coords") or []
            h = s.get("yukseklik")
            try:
                h = float(h)
            except (TypeError, ValueError):
                continue
            if len(coords) < 3 or h <= 0:
                continue
            poly = np.asarray(coords, dtype=float)  # (n, 2) lon, lat
            bbox = (poly[:, 0].min(), poly[:, 1].min(), poly[:, 0].max(), poly[:, 1].max())
            self.items.append((poly, bbox, h, TYPES.get(s.get("tip"), 1)))

    def __bool__(self):
        return bool(self.items)

    @staticmethod
    def _inside(poly, lon, lat):
        """Isin atma; lon/lat dizileri icin vektorel."""
        x, y = poly[:, 0], poly[:, 1]
        xj, yj = np.roll(x, 1), np.roll(y, 1)
        inside = np.zeros(lon.shape, bool)
        for i in range(len(x)):
            cond = (y[i] > lat) != (yj[i] > lat)
            with np.errstate(divide="ignore", invalid="ignore"):
                xint = (xj[i] - x[i]) * (lat - y[i]) / (yj[i] - y[i]) + x[i]
            inside ^= cond & (lon < xint)
        return inside

    def heights(self, pts):
        """pts: [(lat, lon), ...] -> (yukseklik dizisi, tur dizisi 0/1/2)."""
        n = len(pts)
        h = np.zeros(n)
        t = np.zeros(n, dtype=int)
        if not self.items or n == 0:
            return h, t
        a = np.asarray(pts, dtype=float)
        lat, lon = a[:, 0], a[:, 1]
        for poly, (x0, y0, x1, y1), hh, typ in self.items:
            m = (lon >= x0) & (lon <= x1) & (lat >= y0) & (lat <= y1)
            if not m.any():
                continue
            ins = np.zeros(n, bool)
            ins[m] = self._inside(poly, lon[m], lat[m])
            upd = ins & (hh > h)
            h[upd] = hh
            t[upd] = typ
        return h, t
