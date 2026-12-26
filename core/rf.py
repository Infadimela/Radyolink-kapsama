"""Radyo frekans hesaplari: geometri, FSPL, Fresnel, dunya egriligi, kirinim, link butcesi.

Birimler: mesafe metre (aksi belirtilmedikce), frekans GHz, guc dBm, kazanc dBi/dB.
Kaynaklar: ITU-R P.525 (serbest uzay), ITU-R P.526 (bicak sirti kirinimi, Deygout),
ITU-R P.530 (Fresnel acikligi kriteri).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

EARTH_R = 6371008.8  # m
C = 299792458.0


# ---------------------------------------------------------------- geometri
def haversine_m(lat1, lon1, lat2, lon2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_R * math.asin(min(1.0, math.sqrt(a)))


def bearing_deg(lat1, lon1, lat2, lon2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def destination(lat, lon, az_deg, dist_m):
    """Baslangic noktasindan azimut/mesafe ile varis noktasi (buyuk daire)."""
    d = dist_m / EARTH_R
    a = math.radians(az_deg)
    p1, l1 = math.radians(lat), math.radians(lon)
    p2 = math.asin(math.sin(p1) * math.cos(d) + math.cos(p1) * math.sin(d) * math.cos(a))
    l2 = l1 + math.atan2(math.sin(a) * math.sin(d) * math.cos(p1),
                         math.cos(d) - math.sin(p1) * math.sin(p2))
    return math.degrees(p2), (math.degrees(l2) + 540) % 360 - 180


def path_points(lat1, lon1, lat2, lon2, n):
    """Iki nokta arasinda n esit aralikli nokta (uclar dahil)."""
    total = haversine_m(lat1, lon1, lat2, lon2)
    az = bearing_deg(lat1, lon1, lat2, lon2)
    pts = [destination(lat1, lon1, az, total * i / (n - 1)) for i in range(n)]
    pts[0], pts[-1] = (lat1, lon1), (lat2, lon2)
    return pts, np.linspace(0.0, total, n)


# ---------------------------------------------------------------- yayilim
def wavelength_m(f_ghz: float) -> float:
    return C / (f_ghz * 1e9)


def fspl_db(d_m: float, f_ghz: float) -> float:
    """Serbest uzay kaybi (ITU-R P.525): 92.45 + 20log f[GHz] + 20log d[km]."""
    d_km = max(d_m, 1.0) / 1000.0
    return 92.45 + 20 * math.log10(f_ghz) + 20 * math.log10(d_km)


def fresnel_radius_m(d1_m, d2_m, f_ghz, n=1):
    """n. Fresnel bolgesi yaricapi (m). Dizi de kabul eder."""
    d1 = np.asarray(d1_m, dtype=float)
    d2 = np.asarray(d2_m, dtype=float)
    lam = wavelength_m(f_ghz)
    with np.errstate(invalid="ignore", divide="ignore"):
        r = np.sqrt(n * lam * d1 * d2 / np.maximum(d1 + d2, 1e-9))
    return np.nan_to_num(r)


def earth_bulge_m(d1_m, d2_m, k=4 / 3):
    """Etkin dunya yaricapi (k faktoru) ile egrilik yukseltisi (m)."""
    return np.asarray(d1_m) * np.asarray(d2_m) / (2 * k * EARTH_R)


def knife_edge_loss_db(v: float) -> float:
    """ITU-R P.526 tek bicak sirti yaklasimi J(v)."""
    if v <= -0.78:
        return 0.0
    return 6.9 + 20 * math.log10(math.sqrt((v - 0.1) ** 2 + 1) + v - 0.1)


def _v_param(h, d1, d2, lam):
    return h * math.sqrt(2.0 / lam * (1.0 / d1 + 1.0 / d2))


def _max_v(dist, eff_terrain, i0, i1, h0, h1, lam):
    """i0..i1 arasindaki (uclar haric) en buyuk v ve indeksi."""
    if i1 - i0 < 2:
        return None, -1e9
    d0, dn = dist[i0], dist[i1]
    span = dn - d0
    best_i, best_v = None, -1e9
    for i in range(i0 + 1, i1):
        d1 = dist[i] - d0
        d2 = dn - dist[i]
        if d1 <= 0 or d2 <= 0:
            continue
        los = h0 + (h1 - h0) * d1 / span
        v = _v_param(eff_terrain[i] - los, d1, d2, lam)
        if v > best_v:
            best_i, best_v = i, v
    return best_i, best_v


def deygout_loss_db(dist, eff_terrain, h_tx_abs, h_rx_abs, f_ghz, depth=2):
    """Deygout coklu bicak sirti kirinim kaybi (ITU-R P.526 sec. 4.5.1 benzeri)."""
    lam = wavelength_m(f_ghz)

    def rec(i0, i1, h0, h1, lvl):
        i, v = _max_v(dist, eff_terrain, i0, i1, h0, h1, lam)
        if i is None or v <= -0.78:
            return 0.0
        loss = knife_edge_loss_db(v)
        if lvl < depth:
            hp = eff_terrain[i]
            loss += rec(i0, i, h0, hp, lvl + 1)
            loss += rec(i, i1, hp, h1, lvl + 1)
        return loss

    return rec(0, len(dist) - 1, h_tx_abs, h_rx_abs, 1)


def antenna_agl(height_m, ref, ground_m):
    """Anten yuksekligini zemin ustune (AGL) cevirir. ref: 'agl' veya 'amsl' (deniz seviyesi ustu)."""
    h = float(height_m)
    if ref != "amsl":
        if h < 0:
            raise ValueError("Antenna height cannot be negative.")
        return h
    agl = h - float(ground_m)
    if agl < 0:
        raise ValueError(f"Antenna is below ground: {h:g} m (above sea level), ground is at {float(ground_m):.1f} m.")
    return agl


# ---------------------------------------------------------------- profil analizi
@dataclass
class ProfileResult:
    dist_m: np.ndarray
    terrain_m: np.ndarray
    eff_terrain_m: np.ndarray       # dunya egriligi eklenmis arazi
    los_m: np.ndarray               # gorus hatti yuksekligi
    f1_m: np.ndarray                # 1. Fresnel yaricapi
    clearance_ratio: float          # min (aciklik / F1); >=0.6 iyi
    worst_index: int
    los_clear: bool                 # arazi LOS cizgisinin altinda mi
    fresnel60_clear: bool           # %60 F1 acik mi
    diffraction_db: float
    total_m: float = 0.0
    notes: list = field(default_factory=list)


def analyze_profile(dist_m, terrain_m, h_tx_agl, h_rx_agl, f_ghz, k=4 / 3,
                    clutter_m=0.0, deygout_depth=2) -> ProfileResult:
    dist = np.asarray(dist_m, dtype=float)
    terr = np.asarray(terrain_m, dtype=float) + clutter_m
    total = dist[-1]
    d1 = dist
    d2 = total - dist
    eff = terr + earth_bulge_m(d1, d2, k)
    # uc noktalarda anten yuksekligi zemin + AGL (clutter'siz)
    h0 = float(terrain_m[0]) + h_tx_agl
    h1 = float(terrain_m[-1]) + h_rx_agl
    eff[0], eff[-1] = float(terrain_m[0]), float(terrain_m[-1])
    los = h0 + (h1 - h0) * dist / max(total, 1e-9)
    f1 = fresnel_radius_m(d1, d2, f_ghz)
    inner = slice(1, len(dist) - 1) if len(dist) > 2 else slice(0, 0)
    clearance = los - eff
    if len(dist) > 2:
        ratio = np.where(f1[inner] > 0, clearance[inner] / f1[inner], np.inf)
        wi = int(np.argmin(ratio)) + 1
        cr = float(ratio[wi - 1])
        los_clear = bool(np.all(clearance[inner] > 0))
    else:
        wi, cr, los_clear = 0, float("inf"), True
    diff = deygout_loss_db(dist, eff, h0, h1, f_ghz, deygout_depth)
    return ProfileResult(dist, np.asarray(terrain_m, float), eff, los, f1, cr, wi,
                         los_clear, cr >= 0.6, diff, total)


# ---------------------------------------------------------------- link butcesi
@dataclass
class RadioParams:
    f_ghz: float = 5.0
    ptx_dbm: float = 25.0
    gtx_dbi: float = 23.0
    grx_dbi: float = 23.0
    sens_dbm: float = -80.0
    misc_loss_db: float = 2.0       # kablo, konektor, radome, yagmur/gaz (kullanici)
    req_fade_margin_db: float = 20.0
    h_tx_agl: float = 20.0
    h_rx_agl: float = 10.0
    k_factor: float = 4 / 3
    clutter_m: float = 0.0


@dataclass
class LinkBudget:
    distance_m: float
    fspl_db: float
    diffraction_db: float
    eirp_dbm: float
    rsl_dbm: float
    fade_margin_db: float
    status: str


def link_budget(p: RadioParams, distance_m: float, diffraction_db: float) -> LinkBudget:
    fs = fspl_db(distance_m, p.f_ghz)
    eirp = p.ptx_dbm + p.gtx_dbi
    rsl = eirp + p.grx_dbi - fs - diffraction_db - p.misc_loss_db
    fm = rsl - p.sens_dbm
    if fm >= p.req_fade_margin_db:
        st = "GOOD"
    elif fm >= 0:
        st = "MARGINAL"
    else:
        st = "NO LINK"
    return LinkBudget(distance_m, fs, diffraction_db, eirp, rsl, fm, st)
