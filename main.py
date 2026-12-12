"""Radyolink Kapsama Analizi - masaustu uygulamasi (Windows .exe icin PyInstaller).

Harita: tkintermapview (OSM / Esri uydu / Google Map Tiles API)
Yukseklik: Google Elevation API, OpenTopoData (SRTM/ASTER/EU-DEM) veya yerel SRTM .hgt
Urun parametreleri: radyolink_urunler.db (SQLite, tablo `urunler`)
"""
from __future__ import annotations

import os
import threading
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, ttk

import tkintermapview
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from core import settings as cfg
from core.coverage import run_coverage
from core.db import INFO_FIELDS, load_products
from core.elevation import make_provider
from core.kml import coverage_kml, link_kml
from core.rf import RadioParams, analyze_profile, link_budget
from core.tiles import tile_url

APP_TITLE = "Radyolink Kapsama Analizi v0.1"


class SettingsDialog(tk.Toplevel):
    SOURCES = [("OpenTopoData - SRTM 30 m (ucretsiz)", "opentopodata:srtm30m"),
               ("OpenTopoData - SRTM 90 m", "opentopodata:srtm90m"),
               ("OpenTopoData - ASTER 30 m", "opentopodata:aster30m"),
               ("OpenTopoData - EU-DEM 25 m (Avrupa)", "opentopodata:eudem25m"),
               ("Google Elevation API (anahtar gerekir)", "google"),
               ("Yerel SRTM .hgt klasoru (cevrimdisi)", "local_hgt")]
    MAPS = [("OpenStreetMap", "osm"), ("Esri Uydu", "esri_satellite"),
            ("Google Uydu (Map Tiles API)", "google_satellite"),
            ("Google Yol (Map Tiles API)", "google_roadmap"),
            ("Google Arazi (Map Tiles API)", "google_terrain")]

    def __init__(self, app):
        super().__init__(app.root)
        self.app = app
        self.title("Ayarlar")
        self.transient(app.root)
        self.grab_set()
        s = app.settings
        f = ttk.Frame(self, padding=10)
        f.pack(fill="both", expand=True)

        ttk.Label(f, text="Google API anahtari:").grid(row=0, column=0, sticky="w")
        self.key = tk.StringVar(value=s.get("google_api_key", ""))
        ttk.Entry(f, textvariable=self.key, width=50, show="*").grid(row=0, column=1, sticky="we")

        ttk.Label(f, text="Yukseklik kaynagi:").grid(row=1, column=0, sticky="w")
        self.src = ttk.Combobox(f, state="readonly", width=48, values=[a for a, _ in self.SOURCES])
        self.src.current([b for _, b in self.SOURCES].index(s.get("elevation_source")) if s.get("elevation_source") in [b for _, b in self.SOURCES] else 0)
        self.src.grid(row=1, column=1, sticky="we")

        ttk.Label(f, text="OpenTopoData adresi:").grid(row=2, column=0, sticky="w")
        self.otd = tk.StringVar(value=s.get("opentopodata_url"))
        ttk.Entry(f, textvariable=self.otd, width=50).grid(row=2, column=1, sticky="we")

        ttk.Label(f, text="Yerel DEM klasoru:").grid(row=3, column=0, sticky="w")
        self.dem = tk.StringVar(value=s.get("local_dem_folder", ""))
        r = ttk.Frame(f)
        r.grid(row=3, column=1, sticky="we")
        ttk.Entry(r, textvariable=self.dem, width=42).pack(side="left", fill="x", expand=True)
        ttk.Button(r, text="...", width=3, command=lambda: self.dem.set(filedialog.askdirectory() or self.dem.get())).pack(side="left")

        ttk.Label(f, text="Altlik harita:").grid(row=4, column=0, sticky="w")
        self.map = ttk.Combobox(f, state="readonly", width=48, values=[a for a, _ in self.MAPS])
        keys = [b for _, b in self.MAPS]
        self.map.current(keys.index(s.get("basemap")) if s.get("basemap") in keys else 0)
        self.map.grid(row=4, column=1, sticky="we")

        ttk.Label(f, text="Urun veritabani:").grid(row=5, column=0, sticky="w")
        self.db = tk.StringVar(value=s.get("db_path", ""))
        r2 = ttk.Frame(f)
        r2.grid(row=5, column=1, sticky="we")
        ttk.Entry(r2, textvariable=self.db, width=42).pack(side="left", fill="x", expand=True)
        ttk.Button(r2, text="...", width=3, command=lambda: self.db.set(
            filedialog.askopenfilename(filetypes=[("SQLite", "*.db *.sqlite")]) or self.db.get())).pack(side="left")

        note = ("Google sartlari: Google karolari yalnizca resmi Map Tiles API ile, ekranda atifla gosterilir. "
                "Google Elevation verisi Google haritasi disinda gosterilmemeli ve kalici saklanmamalidir; "
                "bu yuzden onbellek yalnizca bellekte tutulur. Kisitsiz/cevrimdisi kullanim icin SRTM secin. "
                "Anahtar yalnizca bu bilgisayarda %APPDATA%\\RadyolinkKapsama\\settings.json icinde saklanir.")
        ttk.Label(f, text=note, wraplength=480, foreground="#555").grid(row=6, column=0, columnspan=2, pady=8, sticky="w")
        b = ttk.Frame(f)
        b.grid(row=7, column=0, columnspan=2, sticky="e")
        ttk.Button(b, text="Kaydet", command=self.ok).pack(side="left", padx=4)
        ttk.Button(b, text="Iptal", command=self.destroy).pack(side="left")

    def ok(self):
        s = self.app.settings
        s["google_api_key"] = self.key.get().strip()
        s["elevation_source"] = self.SOURCES[self.src.current()][1]
        s["opentopodata_url"] = self.otd.get().strip()
        s["local_dem_folder"] = self.dem.get().strip()
        s["basemap"] = self.MAPS[self.map.current()][1]
        s["db_path"] = self.db.get().strip()
        cfg.save(s)
        self.destroy()
        self.app.apply_basemap()
        self.app.reload_products()


class App:
    PARAMS = [  # (etiket, alan, varsayilan)
        ("Frekans (GHz)", "f_ghz", 5.0), ("Tx gucu (dBm)", "ptx_dbm", 25.0),
        ("Tx anten (dBi)", "gtx_dbi", 23.0), ("Rx anten (dBi)", "grx_dbi", 23.0),
        ("Rx hassasiyet (dBm)", "sens_dbm", -80.0), ("Ek kayip (dB)", "misc_loss_db", 2.0),
        ("Gerekli fade marji (dB)", "req_fade_margin_db", 20.0),
        ("Tx anten yuk. AGL (m)", "h_tx_agl", 20.0), ("Rx anten yuk. AGL (m)", "h_rx_agl", 10.0),
        ("k faktoru", "k_factor", 1.333), ("Engel/bitki ortusu (m)", "clutter_m", 0.0),
    ]

    def __init__(self, root):
        self.root = root
        self.settings = cfg.load()
        self.products = []
        self.coverage = None
        self.last_link = None
        self._cancel = False
        root.title(APP_TITLE)
        root.geometry("1400x860")
        self._build_ui()
        self.apply_basemap()
        self.reload_products()

    # ------------------------------------------------------------ arayuz
    def _build_ui(self):
        menu = tk.Menu(self.root)
        fm = tk.Menu(menu, tearoff=0)
        fm.add_command(label="Ayarlar...", command=lambda: SettingsDialog(self))
        fm.add_command(label="Link KML disa aktar...", command=self.export_link_kml)
        fm.add_command(label="Kapsama KML disa aktar...", command=self.export_cov_kml)
        fm.add_separator()
        fm.add_command(label="Cikis", command=self.root.destroy)
        menu.add_cascade(label="Dosya", menu=fm)
        self.root.config(menu=menu)

        pw = ttk.PanedWindow(self.root, orient="horizontal")
        pw.pack(fill="both", expand=True)
        left = ttk.Frame(pw, padding=6, width=360)
        right = ttk.Frame(pw)
        pw.add(left, weight=0)
        pw.add(right, weight=1)

        # urun secimi
        g = ttk.LabelFrame(left, text="Urun (veritabani)", padding=4)
        g.pack(fill="x")
        self.cls = ttk.Combobox(g, state="readonly", values=["Tumu", "350M", "2.5G"], width=8)
        self.cls.current(0)
        self.cls.bind("<<ComboboxSelected>>", lambda e: self.reload_products())
        self.cls.grid(row=0, column=0, sticky="w")
        ttk.Button(g, text="Bilgi", command=self.show_product_info).grid(row=0, column=1, sticky="e")
        self.prod = ttk.Combobox(g, state="readonly", width=48)
        self.prod.bind("<<ComboboxSelected>>", lambda e: self.apply_product())
        self.prod.grid(row=1, column=0, columnspan=2, sticky="we", pady=2)

        # parametreler
        g = ttk.LabelFrame(left, text="Radyo parametreleri", padding=4)
        g.pack(fill="x", pady=4)
        self.vars = {}
        for i, (lab, key, dv) in enumerate(self.PARAMS):
            ttk.Label(g, text=lab).grid(row=i, column=0, sticky="w")
            v = tk.StringVar(value=str(dv))
            ttk.Entry(g, textvariable=v, width=12).grid(row=i, column=1, sticky="e")
            self.vars[key] = v

        # koordinatlar
        g = ttk.LabelFrame(left, text="Koordinatlar (WGS84, ondalik derece)", padding=4)
        g.pack(fill="x", pady=4)
        self.tx_lat, self.tx_lon = tk.StringVar(value="39.9334"), tk.StringVar(value="32.8597")
        self.rx_lat, self.rx_lon = tk.StringVar(value="40.0500"), tk.StringVar(value="32.6000")
        for i, (lab, a, b) in enumerate([("Verici", self.tx_lat, self.tx_lon), ("Alici", self.rx_lat, self.rx_lon)]):
            ttk.Label(g, text=lab).grid(row=i, column=0, sticky="w")
            ttk.Entry(g, textvariable=a, width=11).grid(row=i, column=1)
            ttk.Entry(g, textvariable=b, width=11).grid(row=i, column=2)
        ttk.Label(g, text="Haritada sag tik ile de secilebilir.", foreground="#666").grid(row=2, column=0, columnspan=3, sticky="w")

        # analiz
        g = ttk.LabelFrame(left, text="Analiz", padding=4)
        g.pack(fill="x", pady=4)
        ttk.Button(g, text="Link analizi (profil + LOS + Fresnel)", command=self.run_link).grid(row=0, column=0, columnspan=4, sticky="we")
        ttk.Label(g, text="Yaricap km").grid(row=1, column=0, sticky="w")
        self.radius = tk.StringVar(value="20")
        ttk.Entry(g, textvariable=self.radius, width=6).grid(row=1, column=1)
        ttk.Label(g, text="Azimut").grid(row=1, column=2, sticky="w")
        self.naz = tk.StringVar(value="72")
        ttk.Entry(g, textvariable=self.naz, width=6).grid(row=1, column=3)
        ttk.Label(g, text="Ornek/radyal").grid(row=2, column=0, sticky="w")
        self.nsamp = tk.StringVar(value="100")
        ttk.Entry(g, textvariable=self.nsamp, width=6).grid(row=2, column=1)
        ttk.Button(g, text="Kapsama analizi", command=self.run_cov).grid(row=3, column=0, columnspan=2, sticky="we")
        ttk.Button(g, text="Durdur", command=self.cancel).grid(row=3, column=2, columnspan=2, sticky="we")
        self.prog = ttk.Progressbar(g, maximum=1.0)
        self.prog.grid(row=4, column=0, columnspan=4, sticky="we", pady=2)

        self.out = tk.Text(left, height=14, width=46, wrap="word", font=("Consolas", 9))
        self.out.pack(fill="both", expand=True)

        # sag: harita + profil
        nb = ttk.Notebook(right)
        nb.pack(fill="both", expand=True)
        self.nb = nb
        mf = ttk.Frame(nb)
        nb.add(mf, text="Harita")
        self.map = tkintermapview.TkinterMapView(mf, corner_radius=0)
        self.map.pack(fill="both", expand=True)
        self.attrib = ttk.Label(mf, text="", foreground="#333")
        self.attrib.pack(anchor="e")
        self.map.set_position(*self.settings["map_center"])
        self.map.set_zoom(self.settings["map_zoom"])
        self.map.add_right_click_menu_command("Verici buraya", lambda c: self._set_pt(c, True), pass_coords=True)
        self.map.add_right_click_menu_command("Alici buraya", lambda c: self._set_pt(c, False), pass_coords=True)

        pf = ttk.Frame(nb)
        nb.add(pf, text="Arazi profili")
        self.fig = Figure(figsize=(8, 4), dpi=100)
        self.ax = self.fig.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.fig, master=pf)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)

    def log(self, text, clear=False):
        if clear:
            self.out.delete("1.0", "end")
        self.out.insert("end", text + "\n")
        self.out.see("end")

    def apply_basemap(self):
        def work():
            try:
                url, mz, att = tile_url(self.settings.get("basemap", "osm"), self.settings.get("google_api_key", ""))
            except Exception as e:  # noqa: BLE001
                self.root.after(0, lambda: messagebox.showwarning("Harita", f"{e}\nOpenStreetMap kullaniliyor."))
                url, mz, att = tile_url("osm")
            self.root.after(0, lambda: (self.map.set_tile_server(url, max_zoom=mz), self.attrib.config(text=att)))
        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------------ urunler
    def reload_products(self):
        path = self.settings.get("db_path")
        if not path or not os.path.exists(path):
            self.log("Urun veritabani bulunamadi. Dosya > Ayarlar ile radyolink_urunler.db secin.")
            self.products = []
            self.prod.config(values=[])
            return
        flt = None if self.cls.get() == "Tumu" else self.cls.get()
        try:
            self.products = load_products(path, flt)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("Veritabani", str(e))
            return
        self.prod.config(values=[p.label for p in self.products])
        self.log(f"{len(self.products)} urun yuklendi: {path}")

    def current_product(self):
        i = self.prod.current()
        return self.products[i] if 0 <= i < len(self.products) else None

    def apply_product(self):
        p = self.current_product()
        if not p:
            return
        upd = {"f_ghz": p.f_ghz, "ptx_dbm": p.ptx_dbm, "gtx_dbi": p.gain_dbi,
               "grx_dbi": p.gain_dbi, "sens_dbm": p.sens_dbm}
        missing = []
        for k, v in upd.items():
            if v is None:
                missing.append(k)
            else:
                self.vars[k].set(f"{v:g}")
        self.log(f"Secildi: {p.label}", clear=True)
        if p.range_km:
            self.log(f"Uretici menzili: {p.range_km:g} km (kapsama yaricapi buna gore ayarlandi)")
            self.radius.set(f"{min(p.range_km, 100):g}")
        if missing:
            self.log("Kaynakta olmayan alanlar (elle girin): " + ", ".join(missing))
        self.log("Not: DB metin alanlarindan ilk/ortalama deger alinir; kullanacaginiz kanal/modulasyona gore duzeltin.")

    def show_product_info(self):
        p = self.current_product()
        if not p:
            return
        w = tk.Toplevel(self.root)
        w.title(p.label)
        t = tk.Text(w, wrap="word", width=90, height=30)
        t.pack(fill="both", expand=True)
        for lab, col in INFO_FIELDS:
            v = p.raw.get(col)
            t.insert("end", f"{lab}: {v if v not in (None, '') else '(kaynakta yok)'}\n")
        t.config(state="disabled")

    # ------------------------------------------------------------ yardimcilar
    def params(self) -> RadioParams:
        kw = {k: float(v.get().replace(",", ".")) for k, v in self.vars.items()}
        return RadioParams(**kw)

    def _set_pt(self, coords, tx):
        lat, lon = coords
        (self.tx_lat if tx else self.rx_lat).set(f"{lat:.6f}")
        (self.tx_lon if tx else self.rx_lon).set(f"{lon:.6f}")
        self._draw_points()

    def _coords(self):
        return (float(self.tx_lat.get()), float(self.tx_lon.get()),
                float(self.rx_lat.get()), float(self.rx_lon.get()))

    def _draw_points(self):
        self.map.delete_all_marker()
        try:
            a, b, c, d = self._coords()
        except ValueError:
            return
        self.map.set_marker(a, b, text="Verici")
        self.map.set_marker(c, d, text="Alici")

    def cancel(self):
        self._cancel = True

    def _bg(self, fn):
        def wrap():
            try:
                fn()
            except Exception as e:  # noqa: BLE001
                self.root.after(0, lambda: messagebox.showerror("Hata", str(e)))
        threading.Thread(target=wrap, daemon=True).start()

    # ------------------------------------------------------------ link analizi
    def run_link(self):
        try:
            p = self.params()
            la1, lo1, la2, lo2 = self._coords()
            prov = make_provider(self.settings)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("Girdi", str(e))
            return
        self._draw_points()
        self.log(f"Yukseklik profili aliniyor ({prov.name})...", clear=True)

        def work():
            _, dist, elev = prov.profile(la1, lo1, la2, lo2, 256)
            pr = analyze_profile(dist, elev, p.h_tx_agl, p.h_rx_agl, p.f_ghz, p.k_factor, p.clutter_m)
            lb = link_budget(p, pr.total_m, pr.diffraction_db)
            self.root.after(0, lambda: self._show_link(p, pr, lb, (la1, lo1), (la2, lo2), prov.name))
        self._bg(work)

    def _show_link(self, p, pr, lb, tx, rx, src):
        col = {"IYI": "green", "MARJINAL": "orange"}.get(lb.status, "red")
        self.map.delete_all_path()
        self.map.set_path([tx, rx], color=col, width=3)
        self.last_link = (tx, rx, p, lb)
        cap = self.current_product()
        txt = (f"Kaynak: {src}\n"
               f"Mesafe: {lb.distance_m / 1000:.2f} km\n"
               f"Gorus hatti (LOS): {'ACIK' if pr.los_clear else 'KAPALI'}\n"
               f"Min F1 acikligi: %{pr.clearance_ratio * 100:.0f} (kriter >= %60) "
               f"@ {pr.dist_m[pr.worst_index] / 1000:.2f} km\n"
               f"FSPL: {lb.fspl_db:.1f} dB | Kirinim: {lb.diffraction_db:.1f} dB | Ek: {p.misc_loss_db:.1f} dB\n"
               f"EIRP: {lb.eirp_dbm:.1f} dBm\nRSL: {lb.rsl_dbm:.1f} dBm (hassasiyet {p.sens_dbm:g} dBm)\n"
               f"Fade marji: {lb.fade_margin_db:.1f} dB (gerekli {p.req_fade_margin_db:g})\n"
               f"SONUC: {lb.status}")
        if cap:
            txt += f"\nUrun: {cap.label}\nGecikme: {cap.raw.get('gecikme') or '(kaynakta yok)'}"
        self.log(txt)
        self._plot(pr, p)

    def _plot(self, pr, p):
        ax = self.ax
        ax.clear()
        d = pr.dist_m / 1000
        ax.fill_between(d, pr.eff_terrain_m.min() - 20, pr.eff_terrain_m, color="#a0805a", alpha=0.8, label="Arazi (+egrilik)")
        ax.plot(d, pr.los_m, "b-", lw=1.2, label="Gorus hatti")
        ax.plot(d, pr.los_m - pr.f1_m, "g--", lw=0.8, label="1. Fresnel")
        ax.plot(d, pr.los_m + pr.f1_m, "g--", lw=0.8)
        ax.plot(d, pr.los_m - 0.6 * pr.f1_m, "r:", lw=0.8, label="%60 F1")
        ax.plot(d[pr.worst_index], pr.eff_terrain_m[pr.worst_index], "rx", ms=10)
        ax.set_xlabel("Mesafe (km)")
        ax.set_ylabel("Yukseklik (m)")
        ax.set_title(f"Arazi profili  f={p.f_ghz:g} GHz  k={p.k_factor:.2f}")
        ax.grid(alpha=0.3)
        ax.legend(loc="best", fontsize=8)
        self.fig.tight_layout()
        self.canvas.draw()

    # ------------------------------------------------------------ kapsama
    def run_cov(self):
        try:
            p = self.params()
            la, lo = float(self.tx_lat.get()), float(self.tx_lon.get())
            r, naz, ns = float(self.radius.get()), int(self.naz.get()), int(self.nsamp.get())
            prov = make_provider(self.settings)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("Girdi", str(e))
            return
        self._cancel = False
        self.log(f"Kapsama: {naz} radyal x {ns} ornek, {r:g} km ({prov.name})...", clear=True)
        if prov.name.startswith("OpenTopoData") and naz * ns > 3000:
            self.log("Uyari: genel OpenTopoData sunucusu 1 istek/sn ve gunluk 1000 istek sinirlidir.")

        def work():
            cov = run_coverage(prov, la, lo, p, r, naz, ns,
                               progress=lambda f: self.root.after(0, lambda: self.prog.config(value=f)),
                               cancel=lambda: self._cancel)
            self.root.after(0, lambda: self._show_cov(cov, p))
        self._bg(work)

    def _show_cov(self, cov, p):
        self.coverage = (cov, p)
        self.map.delete_all_polygon()
        self.map.delete_all_path()
        marg = cov.boundary(0.0)
        good = cov.boundary(p.req_fade_margin_db)
        self.map.set_polygon(marg, outline_color="orange", fill_color=None, border_width=2, name="marjinal")
        self.map.set_polygon(good, outline_color="green", fill_color=None, border_width=3, name="iyi")
        self._draw_points()
        import numpy as np
        m = cov.margin_db
        valid = ~np.isnan(m)
        n = valid.sum()
        self.log(f"Tamamlandi. Hucre: {n}\n"
                 f"  Iyi (>= {p.req_fade_margin_db:g} dB): %{100 * (m[valid] >= p.req_fade_margin_db).mean():.0f}\n"
                 f"  Marjinal (0..{p.req_fade_margin_db:g}): %{100 * ((m[valid] >= 0) & (m[valid] < p.req_fade_margin_db)).mean():.0f}\n"
                 f"  Kapsama yok: %{100 * (m[valid] < 0).mean():.0f}\n"
                 "Haritada yesil = vericiden kesintisiz iyi bolge sinir, turuncu = marjinal sinir.\n"
                 "Tum hucreler icin Dosya > Kapsama KML ile Google Earth'te acin.")

    # ------------------------------------------------------------ KML
    def _save_kml(self, text, name):
        path = filedialog.asksaveasfilename(defaultextension=".kml", initialfile=name,
                                            filetypes=[("KML", "*.kml")])
        if not path:
            return
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        if messagebox.askyesno("KML", "Kaydedildi. Google Earth ile acilsin mi?"):
            try:
                os.startfile(path)  # type: ignore[attr-defined]  (Windows)
            except AttributeError:
                webbrowser.open(path)

    def export_link_kml(self):
        if not self.last_link:
            messagebox.showinfo("KML", "Once link analizi yapin.")
            return
        tx, rx, p, lb = self.last_link
        desc = f"Mesafe {lb.distance_m / 1000:.2f} km, RSL {lb.rsl_dbm:.1f} dBm, fade marji {lb.fade_margin_db:.1f} dB"
        self._save_kml(link_kml(tx, rx, p.h_tx_agl, p.h_rx_agl, lb.status, desc), "radyolink_link.kml")

    def export_cov_kml(self):
        if not self.coverage:
            messagebox.showinfo("KML", "Once kapsama analizi yapin.")
            return
        cov, p = self.coverage
        self._save_kml(coverage_kml(cov, p.req_fade_margin_db), "radyolink_kapsama.kml")


def main():
    root = tk.Tk()
    try:
        ttk.Style().theme_use("vista")
    except tk.TclError:
        pass
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
