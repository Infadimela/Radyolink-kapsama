"""Google Earth icin KML disa aktarma (coklu link hatti + kapsama hucreleri)."""
from __future__ import annotations

from xml.sax.saxutils import escape

import numpy as np

from .rf import destination

STYLE_OF = {"GOOD": "good", "MARGINAL": "marg"}


def _header(name):
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>'
        f"<name>{escape(name)}</name>"
        '<Style id="good"><LineStyle><color>ff00c000</color><width>3</width></LineStyle><PolyStyle><color>7f00c000</color><outline>0</outline></PolyStyle></Style>'
        '<Style id="marg"><LineStyle><color>ff00d0ff</color><width>3</width></LineStyle><PolyStyle><color>7f00d0ff</color><outline>0</outline></PolyStyle></Style>'
        '<Style id="bad"><LineStyle><color>ff0000ff</color><width>3</width></LineStyle><PolyStyle><color>7f0000ff</color><outline>0</outline></PolyStyle></Style>'
    )


def _link_folder(res, link):
    tx, rx = link["tx"], link["rx"]
    st = STYLE_OF.get(res["status"], "bad")
    desc = (f"Distance {res['distance_km']:.2f} km, RSL {res['rsl_dbm']:.1f} dBm, "
            f"fade margin {res['fade_margin_db']:.1f} dB, LOS {'clear' if res['los_clear'] else 'blocked'}")
    for i, u in enumerate(res.get("urunler") or []):
        if u:
            nm = u.get("urun") or f"Product {i + 1}"
            desc += f"\n{i + 1}. {nm}: " + (u["error"] if "error" in u else
                                          f"margin {u['fade_margin_db']:.1f} dB ({u['status']})")
    name = escape(res.get("ad") or "Link")
    return (f"<Folder><name>{name}</name>"
            f"<Placemark><name>{name} - Transmitter</name><Point><coordinates>{tx['lon']},{tx['lat']},0</coordinates></Point></Placemark>"
            f"<Placemark><name>{name} - Receiver</name><Point><coordinates>{rx['lon']},{rx['lat']},0</coordinates></Point></Placemark>"
            f"<Placemark><name>{name} ({res['status']})</name><description>{escape(desc)}</description>"
            f"<styleUrl>#{st}</styleUrl><LineString><altitudeMode>absolute</altitudeMode>"
            f"<coordinates>{tx['lon']},{tx['lat']},{res['tx_abs']:.1f} {rx['lon']},{rx['lat']},{res['rx_abs']:.1f}</coordinates>"
            f"</LineString></Placemark></Folder>")


def links_kml(results, name="Radio links"):
    """results: [(link_dict, analiz_sonucu)] veya analiz sonuclari (link 'link' anahtarinda)."""
    parts = [_header(name)]
    for item in results:
        link, res = item if isinstance(item, tuple) else (item["_link"], item)
        parts.append(_link_folder(res, link))
    parts.append("</Document></kml>")
    return "".join(parts)


def _coverage_folder(cov, req_fm, name):
    parts = [f"<Folder><name>{escape(name)} - coverage</name>"]
    n_az = len(cov.azimuths)
    half = 180.0 / n_az
    r = cov.ranges_m
    edges = np.concatenate([[0.0], (r[:-1] + r[1:]) / 2, [r[-1]]])
    for i, az in enumerate(cov.azimuths):
        for j in range(len(r)):
            m = cov.margin_db[i, j]
            if np.isnan(m):
                continue
            c = "good" if m >= req_fm else ("marg" if m >= 0 else "bad")
            ring = [destination(cov.tx[0], cov.tx[1], az - half, edges[j]),
                    destination(cov.tx[0], cov.tx[1], az - half, edges[j + 1]),
                    destination(cov.tx[0], cov.tx[1], az + half, edges[j + 1]),
                    destination(cov.tx[0], cov.tx[1], az + half, edges[j])]
            ring.append(ring[0])
            coords = " ".join(f"{lo:.6f},{la:.6f},0" for la, lo in ring)
            parts.append(
                f"<Placemark><styleUrl>#{c}</styleUrl><description>az {az:.1f} deg, "
                f"{r[j] / 1000:.2f} km, margin {m:.1f} dB</description>"
                f"<Polygon><tessellate>1</tessellate><outerBoundaryIs><LinearRing><coordinates>{coords}"
                f"</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark>")
    parts.append("</Folder>")
    return "".join(parts)


def coverage_kml(cov, req_fm, name="Coverage"):
    return _header(name) + _coverage_folder(cov, req_fm, name) + "</Document></kml>"


def _kml_color(css, alpha=1.0):
    """'#rrggbb' -> KML 'aabbggrr'."""
    c = (css or "#ffffff").lstrip("#")
    if len(c) != 6:
        c = "ffffff"
    a = max(0, min(255, int(round(float(alpha) * 255))))
    return f"{a:02x}{c[4:6]}{c[2:4]}{c[0:2]}"


def shapes_folder(shapes):
    """Cizilen engeller (bitki ortusu / bina) icin KML klasoru."""
    if not shapes:
        return ""
    parts = ["<Folder><name>Obstacles</name>"]
    for s in shapes:
        coords = s.get("coords") or []
        if len(coords) < 3:
            continue
        h = float(s.get("yukseklik") or 0)
        ring = coords + [coords[0]]
        cs = " ".join(f"{lo:.7f},{la:.7f},{h:.1f}" for lo, la in ring)
        fill = 1 if s.get("dolgu", True) else 0
        tip = "Building" if s.get("tip") == "bina" else "Vegetation"
        parts.append(
            f"<Placemark><name>{escape(s.get('ad') or tip)}</name>"
            f"<description>{tip}, average height {h:g} m</description>"
            f"<Style><LineStyle><color>{_kml_color(s.get('cizgi_renk'))}</color><width>{float(s.get('cizgi_kalinlik') or 2):g}</width></LineStyle>"
            f"<PolyStyle><color>{_kml_color(s.get('dolgu_renk'), s.get('dolgu_opak', 0.4))}</color><fill>{fill}</fill><outline>1</outline></PolyStyle></Style>"
            f"<Polygon><extrude>1</extrude><altitudeMode>relativeToGround</altitudeMode>"
            f"<outerBoundaryIs><LinearRing><coordinates>{cs}</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark>")
    parts.append("</Folder>")
    return "".join(parts)


def coverage_kml_multi(link_results, covs, name="Radio link analysis", extra=""):
    parts = [_header(name), extra]
    for item in link_results:
        link, res = item if isinstance(item, tuple) else (item["_link"], item)
        parts.append(_link_folder(res, link))
    for cov, req, nm in covs:
        parts.append(_coverage_folder(cov, req, nm or "Link"))
    parts.append("</Document></kml>")
    return "".join(parts)
