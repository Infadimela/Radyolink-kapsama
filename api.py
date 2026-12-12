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
from core.kml import coverage_kml_multi, links_kml, shapes_folder
from core.obstacles import Obstacles
from core.options import UserOptions, auto_options
from core.rf import RadioParams, analyze_profile, destination, link_budget
from core.tiles import imagery_config

VERSION = "0.3.0"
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

    def _params(self, link):
        p = link.get("params", {})
        kw = {}
        missing = []
        for k in PARAM_KEYS:
            v = p.get(k)
            if v in (None, ""):
                missing.append(k)
                continue
            kw[k] = float(str(v).replace(",", "."))
        if missing:
            raise ValueError("Eksik parametre: " + ", ".join(missing))
        return RadioParams(**kw)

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
                 "kapasite_mbps": p.capacity_mbps, "menzil_km": p.range_km}
                for p in load_products(path, flt)]

    def _product(self, pid):
        for p in load_products(self._settings["db_path"]):
            if p.id == int(pid):
                return p
        raise ValueError(f"Urun bulunamadi: {pid}")

    def product_info(self, pid):
        p = self._product(pid)
        return {"label": p.label,
                "fields": [[lab, p.raw.get(col) if p.raw.get(col) not in (None, "") else "(kaynakta yok)"]
                           for lab, col in INFO_FIELDS]}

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
        p = self._params(link)
        tx, rx = link["tx"], link["rx"]
        prov = self.provider()
        pts, dist, elev = prov.profile(float(tx["lat"]), float(tx["lon"]), float(rx["lat"]), float(rx["lon"]), 256)
        oh, ot = Obstacles(shapes).heights(pts)
        pr = analyze_profile(dist, elev, p.h_tx_agl, p.h_rx_agl, p.f_ghz, p.k_factor, p.clutter_m + oh)
        lb = link_budget(p, pr.total_m, pr.diffraction_db)
        res = {
            "id": link.get("id"), "ad": link.get("ad", ""), "source": prov.name,
            "distance_km": pr.total_m / 1000, "los_clear": pr.los_clear,
            "fresnel60_clear": pr.fresnel60_clear,
            "clearance_pct": _num(pr.clearance_ratio * 100),
            "worst_km": float(pr.dist_m[pr.worst_index] / 1000),
            "fspl_db": lb.fspl_db, "diffraction_db": lb.diffraction_db, "misc_db": p.misc_loss_db,
            "eirp_dbm": lb.eirp_dbm, "rsl_dbm": lb.rsl_dbm, "sens_dbm": p.sens_dbm,
            "fade_margin_db": lb.fade_margin_db, "req_fm_db": p.req_fade_margin_db, "status": lb.status,
            "tx_ground": float(elev[0]), "rx_ground": float(elev[-1]),
            "tx_abs": float(elev[0]) + p.h_tx_agl, "rx_abs": float(elev[-1]) + p.h_rx_agl,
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
        self._results[link.get("id")] = (link, res)
        return res

    # ------------------------------------------------------------ kapsama
    def progress(self):
        return dict(self._progress)

    def cancel(self):
        self._cancel = True
        return True

    def coverage(self, link, radius_km, n_az, n_samples, shapes=None):
        p = self._params(link)
        tx = link["tx"]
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
    def kml_text(self, shapes=None):
        links = list(self._results.values())
        covs = list(self._coverage.values())
        if not links and not covs and not shapes:
            raise ValueError("Once en az bir link, kapsama analizi veya cizim yapin.")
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
        r = self._window.create_file_dialog(webview.OPEN_DIALOG, file_types=("Radyolink proje (*.json)",))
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
