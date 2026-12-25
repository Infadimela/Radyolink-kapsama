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


def test_rate_labelled_variants():
    p = [x for x in load_products(DB) if "GRX-8000" in x.model][0]
    got = {(o["sens_dbm"], o["kapasite_mbps"], o["ptx_dbm"], o["gtx_dbi"]) for o in auto_options(p)}
    assert got == {(-102, 0.05, 35, 27), (-68, 100, 35, 27)}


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
    assert r["status"] == "GOOD" and r["los_clear"] and 6 < r["distance_km"] < 8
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
    assert "<name>Obstacles</name>" in api.kml_text(bld)


RADIO = ("f_ghz", "ptx_dbm", "gtx_dbi", "grx_dbi", "sens_dbm")


def _api():
    api = Api({"db_path": os.path.abspath(DB)})
    api._provider = Flat()  # zemin 100 m
    return api


def _multi_link(**over):
    """4 bolmeli link: iyi urun, zayif urun, eksik urun, bos."""
    link = _link()
    base = {k: link["params"].pop(k) for k in RADIO}
    link["urunler"] = [{"urun_id": 13, "params": dict(base)},
                       {"urun_id": 1, "params": {**base, "ptx_dbm": -30}},
                       {"urun_id": 2, "params": {**base, "gtx_dbi": ""}},
                       {"urun_id": None, "params": {k: "" for k in RADIO}}]
    link["aktif"] = 0
    link.update(over)
    return link


def test_compare_products():
    api = _api()
    r = api.analyze(_multi_link())
    a, b, c, d = r["urunler"]
    assert a["status"] == "GOOD" and b["status"] == "NO LINK" and "GRX-8000" in a["urun"]
    assert abs(a["fade_margin_db"] - b["fade_margin_db"] - 55) < 1e-6
    assert "gtx_dbi" in c["error"] and d is None
    assert r["aktif"] == 0 and r["fade_margin_db"] == a["fade_margin_db"]
    # secili urun eksikse hesaplanabilen ilk urun one alinir
    assert api.analyze(_multi_link(aktif=2))["aktif"] == 0
    # kapsama secili urunu kullanir
    good = api.coverage(_multi_link(), 5, 8, 10)["stats"]["good"]
    assert good > 50 > api.coverage(_multi_link(aktif=1), 5, 8, 10)["stats"]["good"]


def test_kml_follows_project():
    api = _api()
    api.analyze(_multi_link())
    assert "(GOOD)</name>" in api.kml_text(None, ["a"], {"a": 0})
    k = api.kml_text(None, ["a"], {"a": 1})
    assert "(NO LINK)</name>" in k and "GRX-8000" in k
    import pytest
    with pytest.raises(ValueError):
        api.kml_text(None, [])  # silinen link aktarilmaz


def test_antenna_heights_amsl():
    api = _api()
    agl = api.analyze(_link())
    amsl = _link()
    amsl["params"].update(h_tx_agl=120, h_rx_agl=110)
    amsl.update(h_tx_ref="amsl", h_rx_ref="amsl")
    r = api.analyze(amsl)
    assert (r["tx_abs"], r["rx_abs"]) == (agl["tx_abs"], agl["rx_abs"]) == (120, 110)
    assert r["h_tx_agl"] == 20 and r["rsl_dbm"] == agl["rsl_dbm"]
    assert api.coverage(amsl, 5, 8, 10)["stats"] == api.coverage(_link(), 5, 8, 10)["stats"]
    amsl["params"]["h_tx_agl"] = 50
    try:
        api.analyze(amsl); assert False
    except ValueError as e:
        assert "below ground" in str(e)


def test_positive_sensitivity_rejected():
    api = _api()
    bad = _link(); bad["params"]["sens_dbm"] = "+15"
    try:
        api.analyze(bad); assert False
    except ValueError as e:
        assert "negative" in str(e)
    oid = api.save_option({"urun_id": 1, "ad": "x", "sens_dbm": "85"})
    assert [o["sens_dbm"] for o in api.options(1) if o["id"] == oid] == [-85]


def test_group_summary():
    api = _api()
    rx = {"lat": 39.9, "lon": 32.8}
    for i, (la, lo) in enumerate([(39.95, 32.8), (39.9, 32.86), (39.85, 32.8)]):
        l = _multi_link(id=f"g{i}", grup="G", tx={"lat": la, "lon": lo}, rx=rx)
        l["urunler"][0]["params"]["f_ghz"] = 4.7 if i < 2 else 5.2
        assert api.analyze(l)["status"] == "GOOD"
    s = api.group_summary([{"id": f"g{i}", "ad": f"V{i}", "aktif": 0} for i in range(3)] + [{"id": "yok"}])
    assert s["n"] == 3 and abs(s["spread_deg"] - 180) < 1 and s["cochannel"] == [["V0", "V1"]]


def _product(name):
    return [x for x in load_products(DB) if name in x.model][0]


def test_mode_table_options():
    opts = auto_options(_product("PTP 850E"))
    row = {(o["kanal_mhz"], o["modulasyon"]): o for o in opts if o["f_ghz"] == 73.5}
    # Tx gucu ve hassasiyet ureticinin ayni satirindan
    assert (row[2000, "4QAM"]["ptx_dbm"], row[2000, "4QAM"]["sens_dbm"]) == (20, -64.9)
    assert (row[2000, "128QAM"]["ptx_dbm"], row[2000, "128QAM"]["sens_dbm"]) == (15, -48.0)
    assert (2000, "256QAM") not in row  # kaynakta yok
    assert {o["f_ghz"] for o in opts} == {73.5, 83.5}
    assert len({o["id"] for o in opts}) == len(opts)
    d = [o for o in opts if o["varsayilan"]]
    assert len(d) == 1 and (d[0]["kanal_mhz"], d[0]["modulasyon"]) == (2000, "4QAM") and d[0]["kapasite_mbps"] >= 2500


def test_mode_defaults_and_bands():
    d = [o for o in auto_options(_product("PTP 700")) if o["varsayilan"]][0]
    assert d["kapasite_mbps"] == 380.6 and d["sens_dbm"] == -61.3
    w = auto_options(_product("WTM 4200"))
    o = [x for x in w if (x["bant"], x["kanal_mhz"], x["modulasyon"]) == ("7 GHz", 56, "4096QAM")][0]
    assert (o["f_ghz"], o["ptx_dbm"], o["sens_dbm"]) == (7, 25, -54)
    k = auto_options(_product("RL542A"))
    assert all(x["ptx_dbm"] is None for x in k) and [x["sens_dbm"] for x in k] == [-86, -76]


def test_modulation_label_does_not_claim_max_capacity():
    assert {o["kapasite_mbps"] for o in auto_options(_product("WTM 4800")) if "QPSK" in o["ad"]} == {None}
    eh = {o["modulasyon"]: o["kapasite_mbps"] for o in auto_options(_product("EtherHaul"))}
    assert eh == {"BPSK": None, "128QAM": 10000}


def test_unlabelled_range_uses_weakest():
    assert {o["sens_dbm"] for o in auto_options(_product("RF-7800W"))} == {-67}


def test_radwin_2000e():
    p = _product("RADWIN 2000 E")
    opts = auto_options(p)
    assert [o["f_ghz"] for o in opts] == [5.45, 5.65, 6.5]
    assert all((o["ptx_dbm"], o["gtx_dbi"], o["sens_dbm"]) == (26, 24, None) for o in opts)
    assert not p.multipoint and p.range_km == 120


def test_product_info_modes_and_old_db(tmp_path):
    import shutil, sqlite3
    assert len(_api().product_info(_product("PTP 850E").id)["modlar"]) == 59
    old = tmp_path / "old.db"
    shutil.copy(DB, old)
    con = sqlite3.connect(old); con.execute("DROP TABLE radyo_modlari"); con.commit(); con.close()
    assert all(p.modes == [] and auto_options(p) for p in load_products(str(old)))
