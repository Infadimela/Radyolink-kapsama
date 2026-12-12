"""Kapsama analizi: vericiden N azimut yonunde radyal profiller.

Her radyal icin bir yukseklik profili cekilir. Radyal uzerindeki her ornek nokta,
o noktada duran bir alici (h_rx_agl) varsayilarak analiz edilir:
RSL = EIRP + Grx - FSPL - kirinim - ek kayip ; fade marjini = RSL - hassasiyet.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .rf import RadioParams, analyze_profile, destination, fspl_db


@dataclass
class CoverageResult:
    tx: tuple
    radius_m: float
    azimuths: np.ndarray            # derece
    ranges_m: np.ndarray            # ornek mesafeleri (0 haric)
    margin_db: np.ndarray           # [az, range] fade marjini
    rsl_dbm: np.ndarray
    los: np.ndarray                 # [az, range] bool

    def boundary(self, threshold_db):
        """Her azimut icin vericiden kesintisiz olarak esigi saglayan en uzak mesafe."""
        out = []
        for i, az in enumerate(self.azimuths):
            ok = self.margin_db[i] >= threshold_db
            if ok.all():
                r = self.ranges_m[-1]
            else:
                bad = int(np.argmin(ok))
                r = self.ranges_m[bad - 1] if bad > 0 else 0.0
            out.append(destination(self.tx[0], self.tx[1], az, r))
        return out


def run_coverage(provider, tx_lat, tx_lon, p: RadioParams, radius_km=20.0,
                 n_az=72, n_samples=120, progress=None, cancel=None, deygout_depth=1,
                 obstacles=None):
    radius = radius_km * 1000.0
    azs = np.arange(n_az) * 360.0 / n_az
    margin = np.full((n_az, n_samples - 1), np.nan)
    rsl = np.full_like(margin, np.nan)
    los = np.zeros(margin.shape, bool)
    ranges = None
    for ai, az in enumerate(azs):
        if cancel and cancel():
            break
        end = destination(tx_lat, tx_lon, az, radius)
        pts, dist, elev = provider.profile(tx_lat, tx_lon, end[0], end[1], n_samples)
        ranges = dist[1:]
        clutter = p.clutter_m + (obstacles.heights(pts)[0] if obstacles else 0.0)
        for j in range(1, len(dist)):
            cl = clutter[:j + 1] if np.ndim(clutter) else clutter
            pr = analyze_profile(dist[:j + 1], elev[:j + 1], p.h_tx_agl, p.h_rx_agl,
                                 p.f_ghz, p.k_factor, cl, deygout_depth)
            r = (p.ptx_dbm + p.gtx_dbi + p.grx_dbi - fspl_db(dist[j], p.f_ghz)
                 - pr.diffraction_db - p.misc_loss_db)
            rsl[ai, j - 1] = r
            margin[ai, j - 1] = r - p.sens_dbm
            los[ai, j - 1] = pr.los_clear
        if progress:
            progress((ai + 1) / n_az)
    if ranges is None:
        ranges = np.linspace(radius / (n_samples - 1), radius, n_samples - 1)
    return CoverageResult((tx_lat, tx_lon), radius, azs, ranges, margin, rsl, los)
