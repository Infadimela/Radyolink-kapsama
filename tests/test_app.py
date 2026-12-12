import math, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["APPDATA"] = tempfile.mkdtemp()
from core.options import labeled_values, parse_bands, auto_options
from core.db import load_products
from core.elevation import ElevationProvider
from api import Api

DB = os.path.join(os.path.dirname(__file__), "..", "data", "radyolink_urunler.db")


def test_labeled_values():
    assert labeled_values("22 (OU), 37 (RP, entegre PA)") == [(22.0, "OU"), (37.0, "RP, entegre PA")]
    assert labeled_values("-75 dBm (BPSK), -50 dBm (128QAM)") == [(-75.0, "BPSK"), (-50.0, "128QAM")]
    assert labeled_values("20 maks (512QAM'da 14)") == []


def test_bands():
    b = [f for f, _ in parse_bands("71–76 / 81–86 GHz; MB: 11/13/15/18/23 GHz")]
    assert b == [73.5, 83.5, 11, 13, 15, 18, 23]
    assert [f for f, _ in parse_bands("4.4–5.0 GHz (47x); 4.4–5.875 GHz (50x)")] == [4.7, 5.1375]
    assert parse_bands("C-bant") == []


def test_auto_options_pairs_power_and_sensitivity():
    p = [x for x in load_products(DB) if "EtherHaul" in x.model][0]
    opts = auto_options(p)
    bpsk = [o for o in opts if o["ad"].endswith("BPSK")][0]
    qam = [o for o in opts if o["ad"].endswith("128QAM")][0]
    assert (bpsk["ptx_dbm"], bpsk["sens_dbm"]) == (18.0, -75.0)
    assert (qam["ptx_dbm"], qam["sens_dbm"]) == (14.0, -50.0)


class Flat(ElevationProvider):
    name = "duz"
    def points(self, pts):
        return [100.0] * len(pts)


def _link():
    return {"id": "a", "ad": "A", "tx": {"lat": 39.9, "lon": 32.8}, "rx": {"lat": 39.95, "lon": 32.85},
            "params": {"f_ghz": 5, "ptx_dbm": 25, "gtx_dbi": 23, "grx_dbi": 23, "sens_dbm": -80, "misc_loss_db": 2,
                       "req_fade_margin_db": 20, "h_tx_agl": 20, "h_rx_agl": 10, "k_factor": 1.333, "clutter_m": 0}}


def test_api_flow():
    api = Api({"db_path": os.path.abspath(DB)})
    api._provider = Flat()
    assert len(api.products()) >= 10
    pid = api.products()[0]["id"]
    assert api.options(pid)
    oid = api.save_option({"urun_id": pid, "ad": "x", "f_ghz": "5.8", "sens_dbm": "-85"})
    assert any(o["id"] == oid and o["f_ghz"] == 5.8 for o in api.options(pid))
    api.delete_option(oid)
    r = api.analyze(_link())
    assert r["status"] == "IYI" and r["los_clear"] and 6 < r["distance_km"] < 8
    c = api.coverage(_link(), 5, 8, 10)
    assert len(c["cells"]) == 8 * 9 and c["stats"]["good"] > 50
    k = api.kml_text()
    assert "<LineString>" in k and "<Polygon>" in k
    bad = _link(); bad["params"]["sens_dbm"] = ""
    try:
        api.analyze(bad); assert False
    except ValueError as e:
        assert "sens_dbm" in str(e)


def test_obstacles_inside_and_max():
    from core.obstacles import Obstacles
    sq = [[32.0, 39.0], [32.1, 39.0], [32.1, 39.1], [32.0, 39.1]]
    inner = [[32.04, 39.04], [32.06, 39.04], [32.06, 39.06], [32.04, 39.06]]
    ob = Obstacles([{"tip": "bitki", "coords": sq, "yukseklik": 15},
                    {"tip": "bina", "coords": inner, "yukseklik": 30},
                    {"tip": "bina", "coords": sq, "yukseklik": 50, "analiz": False}])
    h, t = ob.heights([(39.05, 32.05), (39.02, 32.02), (39.5, 32.5)])
    assert list(h) == [30, 15, 0] and list(t) == [2, 1, 0]


def test_building_blocks_link():
    api = Api({"db_path": os.path.abspath(DB)})
    api._provider = Flat()
    link = _link()
    free = api.analyze(link)
    # hattin ortasina 80 m bina
    mlat, mlon = 39.925, 32.825
    d = 0.003
    bld = [{"tip": "bina", "coords": [[mlon - d, mlat - d], [mlon + d, mlat - d], [mlon + d, mlat + d], [mlon - d, mlat + d]],
            "yukseklik": 80, "dolgu": True, "cizgi_renk": "#ff0000", "dolgu_renk": "#888888"}]
    blk = api.analyze(link, bld)
    assert blk["obstacle_points"] > 0 and not blk["los_clear"]
    assert blk["diffraction_db"] > free["diffraction_db"] + 10
    c = api.coverage(link, 5, 8, 10, bld)
    assert len(c["cells"]) == 72
    assert "<name>Engeller</name>" in api.kml_text(bld)
