"""Arayuz (web/) ile Python hesap cekirdegi arasindaki API.

Masaustu modunda pywebview `window.pywebview.api.<metot>()` ile, tarayici/gelistirme
modunda server.py uzerinden `POST /api/<metot>` ile cagrilir. Tum donusler JSON uyumludur.
"""
from __future__ import annotations

import json
import math
import os
import threading

import numpy as np

from core import settings as cfg
from core.coverage import run_coverage
from core.db import INFO_FIELDS, load_products
from core.elevation import ElevationError, LocalHGTProvider, make_provider
from core.group import azimuth_spread_deg, cochannel_groups
from core.kml import coverage_kml_multi, links_kml, shapes_folder
from core.obstacles import Obstacles
from core.options import UserOptions, auto_options
from core.rf import RadioParams, analyze_profile, antenna_agl, bearing_deg, destination, link_budget
from core.texts_en import tr
from core.tiles import imagery_config

VERSION = "0.6.0"
PARAM_KEYS = list(RadioParams().__dict__.keys())


def _num(x):
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return None
    return float(x)


class Api:
    def __init__(self, settings_override=None):
        self._settings = cfg.load()
        if settings_override:
            self._settings.update(settings_override)
        self._user_opts = UserOptions(os.path.join(cfg.app_dir(), "kullanici.db"))
        self._provider = None
        self._hgt = None
        self._progress = {"value": 0.0, "running": False}
        self._cancel = False
        self._results = {}   # link_id -> son link analizi
        self._coverage = {}  # link_id -> (CoverageResult, gerekli marj, ad)
        self._window = None   # pywebview penceresi (masaustu)
        self._lock = threading.Lock()

    # ------------------------------------------------------------ yardimci
    def provider(self):
        if self._provider is None:
            self._provider = make_provider(self._settings)
        return self._provider

    @staticmethod
    def _slots(link):
        """Linkte karsilastirilan urunler; eski (tek urunlu) proje bicimi de desteklenir."""
        return link.get("urunler") or [None]

    @staticmethod
    def _slot_empty(slot):
        return not slot.get("urun_id") and all(v in (None, "") for v in (slot.get("params") or {}).values())

    def _params(self, link, slot=None):
        p = {**link.get("params", {}), **((slot or {}).get("params") or {})}
        kw = {}
        missing = []
        for k in PARAM_KEYS:
            v = p.get(k)
            if v in (None, ""):
                missing.append(k)
                continue
            kw[k] = float(str(v).replace(",", "."))
        if missing:
            raise ValueError("Missing parameter: " + ", ".join(missing))
        if kw["sens_dbm"] >= 0:
            raise ValueError(f"Rx sensitivity must be negative (for example -80 dBm), entered: {kw['sens_dbm']:g}")
        return RadioParams(**kw)

    def _active_slot(self, link):
        slots = self._slots(link)
        i = int(link.get("aktif") or 0)
        return slots[i] if 0 <= i < len(slots) else slots[0]

    # ------------------------------------------------------------ baslangic / ayarlar
    def init(self):
        s = self._settings
        return {
            "version": VERSION,
            "settings": self.get_settings(),
            "map": self.map_config(),
            "desktop": self._window is not None,
            "autosave": self._read_autosave(),
            "db_ok": bool(s.get("db_path")) and os.path.exists(s.get("db_path", "")),
        }

    def map_config(self):
        s = self._settings
        img = imagery_config(s.get("imagery", "esri"), s.get("google_api_key", ""))
        return {"imagery": img, "terrain": s.get("terrain", "none"),
                "google_key": s.get("google_api_key", "") if s.get("terrain") == "google3d" else "",
                "ion_token": s.get("ion_token", "") if s.get("terrain") == "ion" else "",
                "center": s.get("map_center", [39.92, 32.85])}

    def get_settings(self):
        return dict(self._settings)

    def save_settings(self, new):
        allowed = set(cfg.DEFAULTS.keys())
        for k, v in (new or {}).items():
            if k in allowed:
                self._settings[k] = v
        cfg.save(self._settings)
        self._provider = None
        self._hgt = None
        return True

    def pick_folder(self):
        if not self._window:
            return None
        import webview
        r = self._window.create_file_dialog(webview.FOLDER_DIALOG)
        return r[0] if r else None

    def pick_db(self):
        if not self._window:
            return None
        import webview
        r = self._window.create_file_dialog(webview.OPEN_DIALOG, file_types=("SQLite (*.db;*.sqlite)",))
        return r[0] if r else None

    # ------------------------------------------------------------ urunler / secenekler
    def products(self, sinif=None):
        path = self._settings.get("db_path")
        if not path or not os.path.exists(path):
            return []
        flt = sinif if sinif in ("350M", "2.5G") else None
        return [{"id": p.id, "label": p.label, "sinif": p.sinif, "uretici": p.uretici, "model": p.model,
                 "kapasite_mbps": p.capacity_mbps, "menzil_km": p.range_km,
                 "cok_nokta": p.multipoint, "cok_nokta_maks": p.raw.get("cok_nokta_maks")}
                for p in load_products(path, flt)]

    def _product(self, pid):
        for p in load_products(self._settings["db_path"]):
            if p.id == int(pid):
                return p
        raise ValueError(f"Product not found: {pid}")

    def product_info(self, pid):
        p = self._product(pid)
        return {"label": p.label,
                "fields": [[lab, tr(p.raw.get(col)) if p.raw.get(col) not in (None, "") else "(not in source)"]
                           for lab, col in INFO_FIELDS],
                "modlar": [[tr(m["bant"]), m["kanal_mhz"], tr(m["modulasyon"]), m["ptx_dbm"], m["sens_dbm"],
                            m["kapasite_min_mbps"], m["kapasite_max_mbps"]] for m in p.modes],
                "mod_kaynak": sorted({m["kaynak_url"] for m in p.modes}),
                "mod_kosul": sorted({tr(m["kosul"]) for m in p.modes if m["kosul"]})}

    def options(self, pid):
        p = self._product(pid)
        return auto_options(p) + self._user_opts.list(p.id)

    def save_option(self, opt):
        return self._user_opts.save(opt)

    def delete_option(self, oid):
        self._user_opts.delete(oid)
        return True

    # ------------------------------------------------------------ yukseklik
    def elevation(self, lat, lon):
        prov = self.provider()
        try:
            h = float(prov.points([(float(lat), float(lon))])[0])
        except ElevationError as e:
            return {"error": str(e), "source": prov.name}
        return {"elevation": h, "source": prov.name}

    def terrain_tile(self, west, south, east, north, w, h):
        """Haritanin 3D arazisi icin yerel SRTM'den yukseklik izgarasi (kuzeyden guneye satirlar)."""
        if self._hgt is None:
            self._hgt = LocalHGTProvider(self._settings.get("local_dem_folder", ""))
        out = []
        for i in range(int(h)):
            lat = north - (north - south) * i / (h - 1)
            for j in range(int(w)):
                lon = west + (east - west) * j / (w - 1)
                try:
                    out.append(round(float(self._hgt.elevation(lat, lon)), 1))
                except ElevationError:
                    out.append(0.0)
        return out

    # ------------------------------------------------------------ link analizi
    def analyze(self, link, shapes=None):
        """Linkin tum urunlerini ayni arazi profiliyle hesaplar.

        Donus: secili (aktif) urunun sonucu + `urunler`: urun basina sonuc, {"error"} veya
        bos bolme icin None. Secili urun hesaplanamazsa hesaplanabilen ilk urun one alinir.
        """
        tx, rx = link["tx"], link["rx"]
        prov = self.provider()
        pts, dist, elev = prov.profile(float(tx["lat"]), float(tx["lon"]), float(rx["lat"]), float(rx["lon"]), 256)
        oh, ot = Obstacles(shapes).heights(pts)
        out, first_error = [], None
        for slot in self._slots(link):
            if slot is not None and self._slot_empty(slot):
                out.append(None)
                continue
            try:
                r = self._analyze_one(link, self._params(link, slot), prov.name, dist, elev, oh, ot)
            except ValueError as e:
                first_error = first_error or e
                r = {"error": str(e)}
            if slot and slot.get("urun_id"):
                r["urun"] = self._product_label(slot["urun_id"])
            out.append(r)
        ok = [i for i, r in enumerate(out) if r and "error" not in r]
        if not ok:
            raise first_error or ValueError("Choose at least one product or enter the radio parameters first.")
        act = int(link.get("aktif") or 0)
        act = act if act in ok else ok[0]
        res = {**out[act], "aktif": act, "urunler": out}
        self._results[link.get("id")] = (link, res)
        return res

    def _product_label(self, pid):
        try:
            return self._product(pid).label
        except (ValueError, OSError):
            return f"Product {pid}"

    def _analyze_one(self, link, p, source, dist, elev, oh, ot):
        h_tx = antenna_agl(p.h_tx_agl, link.get("h_tx_ref"), elev[0])
        h_rx = antenna_agl(p.h_rx_agl, link.get("h_rx_ref"), elev[-1])
        tx, rx = link["tx"], link["rx"]
        pr = analyze_profile(dist, elev, h_tx, h_rx, p.f_ghz, p.k_factor, p.clutter_m + oh)
        lb = link_budget(p, pr.total_m, pr.diffraction_db)
        return {
            "id": link.get("id"), "ad": link.get("ad", ""), "source": source,
            "distance_km": pr.total_m / 1000, "los_clear": pr.los_clear,
            "az_tx_rx": bearing_deg(float(tx["lat"]), float(tx["lon"]), float(rx["lat"]), float(rx["lon"])),
            "az_rx_tx": bearing_deg(float(rx["lat"]), float(rx["lon"]), float(tx["lat"]), float(tx["lon"])),
            "fresnel60_clear": pr.fresnel60_clear,
            "clearance_pct": _num(pr.clearance_ratio * 100),
            "worst_km": float(pr.dist_m[pr.worst_index] / 1000),
            "fspl_db": lb.fspl_db, "diffraction_db": lb.diffraction_db, "misc_db": p.misc_loss_db,
            "eirp_dbm": lb.eirp_dbm, "rsl_dbm": lb.rsl_dbm, "sens_dbm": p.sens_dbm,
            "fade_margin_db": lb.fade_margin_db, "req_fm_db": p.req_fade_margin_db, "status": lb.status,
            "tx_ground": float(elev[0]), "rx_ground": float(elev[-1]),
            "h_tx_agl": h_tx, "h_rx_agl": h_rx,
            "tx_abs": float(elev[0]) + h_tx, "rx_abs": float(elev[-1]) + h_rx,
            "profile": {
                "d_km": [round(x / 1000, 4) for x in pr.dist_m.tolist()],
                "terrain": [round(x, 1) for x in pr.terrain_m.tolist()],
                "eff": [round(x, 1) for x in pr.eff_terrain_m.tolist()],
                "los": [round(x, 1) for x in pr.los_m.tolist()],
                "f1": [round(x, 2) for x in pr.f1_m.tolist()],
                "worst_index": pr.worst_index,
                "obst": [round(x, 1) for x in oh.tolist()],
                "obst_type": ot.tolist(),
            },
            "obstacle_points": int((ot > 0).sum()),
            "f_ghz": p.f_ghz, "k": p.k_factor,
        }

    def group_summary(self, members):
        """Tek aliciya bagli vericilerin ozeti. members: [{"id", "ad", "aktif"}]; analiz edilmeyenler atlanir."""
        rows = []
        for m in members:
            hit = self._results.get(m["id"])
            slots = hit[1]["urunler"] if hit else []
            i = int(m.get("aktif") or 0)
            r = slots[i] if i < len(slots) else None
            if r and "error" not in r:
                rows.append((m.get("ad", ""), r))
        return {"n": len(rows), "spread_deg": azimuth_spread_deg([r["az_rx_tx"] for _, r in rows]),
                "cochannel": cochannel_groups([(ad, r["f_ghz"]) for ad, r in rows])}

    # ------------------------------------------------------------ kapsama
    def progress(self):
        return dict(self._progress)

    def cancel(self):
        self._cancel = True
        return True

    def coverage(self, link, radius_km, n_az, n_samples, shapes=None):
        """Vericiden kapsama; haritada secili (aktif) urunle hesaplanir."""
        p = self._params(link, self._active_slot(link))
        tx = link["tx"]
        # Deniz seviyesi ustu girilen yukseklikler, konulduklari noktanin zeminine gore cevrilir
        for end, key, ref in ((tx, "h_tx_agl", "h_tx_ref"), (link.get("rx"), "h_rx_agl", "h_rx_ref")):
            ground = 0.0
            if link.get(ref) == "amsl":
                if not end:
                    raise ValueError("The receiver height is set above sea level; place the receiver first.")
                ground = float(self.provider().points([(float(end["lat"]), float(end["lon"]))])[0])
            setattr(p, key, antenna_agl(getattr(p, key), link.get(ref), ground))
        self._cancel = False
        self._progress = {"value": 0.0, "running": True}
        try:
            cov = run_coverage(self.provider(), float(tx["lat"]), float(tx["lon"]), p, float(radius_km),
                               int(n_az), int(n_samples),
                               progress=lambda f: self._progress.update(value=f),
                               cancel=lambda: self._cancel, obstacles=Obstacles(shapes))
        finally:
            self._progress["running"] = False
        self._coverage[link.get("id")] = (cov, p.req_fade_margin_db, link.get("ad", ""))
        n_az_ = len(cov.azimuths)
        half = 180.0 / n_az_
        r = cov.ranges_m
        edges = np.concatenate([[0.0], (r[:-1] + r[1:]) / 2, [r[-1]]])
        cells = []
        for i, az in enumerate(cov.azimuths):
            for j in range(len(r)):
                m = cov.margin_db[i, j]
                if np.isnan(m):
                    continue
                c = 2 if m >= p.req_fade_margin_db else (1 if m >= 0 else 0)
                ring = [destination(cov.tx[0], cov.tx[1], az - half, edges[j]),
                        destination(cov.tx[0], cov.tx[1], az - half, edges[j + 1]),
                        destination(cov.tx[0], cov.tx[1], az + half, edges[j + 1]),
                        destination(cov.tx[0], cov.tx[1], az + half, edges[j])]
                cells.append([c, [round(v, 6) for pt in ring for v in (pt[1], pt[0])]])
        valid = ~np.isnan(cov.margin_db)
        m = cov.margin_db[valid]
        return {"id": link.get("id"), "cells": cells,
                "stats": {"n": int(valid.sum()),
                          "good": float((m >= p.req_fade_margin_db).mean() * 100) if m.size else 0,
                          "marg": float(((m >= 0) & (m < p.req_fade_margin_db)).mean() * 100) if m.size else 0,
                          "bad": float((m < 0).mean() * 100) if m.size else 0},
                "cancelled": bool(self._cancel)}

    def clear_coverage(self, link_id):
        self._coverage.pop(link_id, None)
        return True

    # ------------------------------------------------------------ disa aktarma / proje
    def kml_text(self, shapes=None, link_ids=None, active=None):
        """link_ids: projedeki linkler (silinenler disarida kalir); active: {link_id: urun sirasi}."""
        def keep(d):
            return [(i, v) for i, v in d.items() if link_ids is None or i in link_ids]
        links = []
        for lid, (link, res) in keep(self._results):
            r = (res["urunler"] + [None] * 4)[int((active or {}).get(lid, res["aktif"]))]
            links.append((link, {**res, **r} if r and "error" not in r else res))
        covs = [v for _, v in keep(self._coverage)]
        if not links and not covs and not shapes:
            raise ValueError("Run at least one link or coverage analysis, or add a drawing first.")
        return coverage_kml_multi(links, covs, extra=shapes_folder(shapes or []))

    def save_text_file(self, name, text, kind="KML"):
        """Masaustu: kaydet penceresi. Tarayici modunda None doner (JS indirir)."""
        if not self._window:
            return None
        import webview
        ext = os.path.splitext(name)[1].lstrip(".")
        r = self._window.create_file_dialog(webview.SAVE_DIALOG, save_filename=name,
                                           file_types=(f"{kind} (*.{ext})",))
        if not r:
            return ""
        path = r if isinstance(r, str) else r[0]
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        if ext == "kml" and os.name == "nt":
            os.startfile(path)  # Google Earth ile acilir (kuruluysa)
        return path

    def open_text_file(self):
        if not self._window:
            return None
        import webview
        r = self._window.create_file_dialog(webview.OPEN_DIALOG, file_types=("Radio link project (*.json)",))
        if not r:
            return None
        with open(r[0], encoding="utf-8") as f:
            return f.read()

    def autosave(self, project):
        with open(os.path.join(cfg.app_dir(), "autosave.json"), "w", encoding="utf-8") as f:
            json.dump(project, f, ensure_ascii=False)
        return True

    def _read_autosave(self):
        path = os.path.join(cfg.app_dir(), "autosave.json")
        if os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as f:
                    return json.load(f)
            except (OSError, ValueError):
                return None
        return None
