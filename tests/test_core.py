import math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.rf import fspl_db, fresnel_radius_m, knife_edge_loss_db, analyze_profile, RadioParams, link_budget, haversine_m, destination
from core.db import load_products, parse_freq_ghz, parse_sensitivity, first_number
from core.coverage import run_coverage
from core.kml import coverage_kml
from core.elevation import ElevationProvider

DB = os.path.join(os.path.dirname(__file__), "..", "data", "radyolink_urunler.db")

def test_fspl():
    assert abs(fspl_db(10000, 5.0) - 126.43) < 0.05   # 92.45+13.98+20

def test_fresnel_mid():
    # 10 km, 5 GHz, orta nokta: 17.32*sqrt(25/(5*10)) = 12.25 m
    assert abs(float(fresnel_radius_m(5000, 5000, 5.0)) - 12.25) < 0.1

def test_knife_edge():
    assert knife_edge_loss_db(-1) == 0
    assert abs(knife_edge_loss_db(0) - 6.0) < 0.1

def test_geo():
    la, lo = destination(39.0, 32.0, 90, 10000)
    assert abs(haversine_m(39, 32, la, lo) - 10000) < 1

def test_flat_profile_clear():
    d = np.linspace(0, 10000, 101); e = np.zeros_like(d)
    pr = analyze_profile(d, e, 30, 30, 5.0)
    assert pr.los_clear and pr.fresnel60_clear and pr.diffraction_db < 1

def test_hill_blocks():
    d = np.linspace(0, 10000, 101); e = np.zeros_like(d); e[50] = 80
    pr = analyze_profile(d, e, 20, 20, 5.0)
    assert not pr.los_clear and pr.diffraction_db > 15

def test_budget():
    p = RadioParams(f_ghz=5, ptx_dbm=25, gtx_dbi=23, grx_dbi=23, sens_dbm=-80, misc_loss_db=2, req_fade_margin_db=20)
    lb = link_budget(p, 10000, 0)
    assert abs(lb.rsl_dbm - (71 - 126.43 - 2)) < 0.05 and lb.status == "GOOD"

def test_parse():
    assert abs(parse_freq_ghz("4.4–5.875 GHz (NATO)") - 5.1375) < 1e-6
    assert parse_sensitivity("-98 … -67 dBm") == -98
    assert first_number("22 (OU), 37 (RP)") == 22

def test_db():
    ps = load_products(DB)
    assert len(ps) >= 10
    assert len(load_products(DB, "350M")) >= 1 and len(load_products(DB, "2.5G")) >= 1
    for p in ps:
        print(p.label, p.f_ghz, p.ptx_dbm, p.gain_dbi, p.sens_dbm, p.range_km)

class Synth(ElevationProvider):
    name = "sentetik"
    def points(self, pts):
        # vericinin 5 km dogusunda 300 m sirt
        out = []
        for la, lo in pts:
            x = haversine_m(39, 32, 39, lo) * (1 if lo > 32 else -1)
            out.append(300.0 if 5000 < x < 5600 else 0.0)
        return out

def test_coverage():
    p = RadioParams()
    cov = run_coverage(Synth(), 39.0, 32.0, p, radius_km=15, n_az=8, n_samples=40)
    east = list(cov.azimuths).index(90.0)
    north = 0
    assert cov.margin_db[east, -1] < cov.margin_db[north, -1] - 20
    b = cov.boundary(p.req_fade_margin_db)
    assert len(b) == 8
    k = coverage_kml(cov, 20)
    assert k.count("<Polygon>") == 8 * 39

def test_parse_more():
    from core.db import parse_gain_dbi, parse_range_km
    assert parse_freq_ghz("7/8, 13/15, 23, 38 GHz") == 7
    assert parse_freq_ghz("NATO Band III+ / IV") == 4.7
    assert parse_freq_ghz("C-bant") is None
    assert parse_gain_dbi("0.5/1/2 ft (2 ft ≈ 50 dBi, satıcı listesi)") == 50
    assert parse_gain_dbi("60/90/120/180 cm parabol (kazanç belirtilmemiş)") is None
    assert parse_range_km("2.7 (küçük anten) – 3.7 (2 ft) @%99.95") == 3.7

def test_antenna_agl():
    import pytest
    from core.rf import antenna_agl
    assert antenna_agl(20, "agl", 900) == 20
    assert antenna_agl(20, None, 900) == 20
    assert antenna_agl(925, "amsl", 900) == 25
    with pytest.raises(ValueError):
        antenna_agl(850, "amsl", 900)
    with pytest.raises(ValueError):
        antenna_agl(-1, "agl", 900)

def test_group_helpers():
    from core.group import azimuth_spread_deg, cochannel_groups
    assert azimuth_spread_deg([350, 10]) == 20
    assert azimuth_spread_deg([0, 90, 180]) == 180
    assert azimuth_spread_deg([42]) == 0
    assert cochannel_groups([("A", 4.7), ("B", 5.2), ("C", 4.7)]) == [["A", "C"]]
    assert cochannel_groups([("A", 4.7), ("B", 4.72)]) == []

def test_multipoint_products():
    mp = {p.model.split()[0]: p for p in load_products(DB) if p.multipoint}
    assert "GRX-8000" in mp and mp["GRX-8000"].raw["cok_nokta_maks"] == 6
    assert sum(p.model.startswith("ORION") for p in mp.values()) >= 1
    assert not any("EtherHaul" in p.model for p in mp.values())
