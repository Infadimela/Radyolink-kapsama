"""Google Earth icin KML disa aktarma (link hatti + kapsama hucreleri)."""
from __future__ import annotations

from xml.sax.saxutils import escape

import numpy as np

from .rf import destination

# KML renk bicimi aabbggrr
COL_GOOD = "7f00c000"
COL_MARG = "7f00d0ff"
COL_BAD = "7f0000ff"


def _cls(m, req):
    if np.isnan(m):
        return None
    if m >= req:
        return "good"
    if m >= 0:
        return "marg"
    return "bad"


def _header(name):
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>'
        f"<name>{escape(name)}</name>"
        f'<Style id="good"><LineStyle><color>ff00c000</color><width>3</width></LineStyle><PolyStyle><color>{COL_GOOD}</color><outline>0</outline></PolyStyle></Style>'
        f'<Style id="marg"><LineStyle><color>ff00d0ff</color><width>3</width></LineStyle><PolyStyle><color>{COL_MARG}</color><outline>0</outline></PolyStyle></Style>'
        f'<Style id="bad"><LineStyle><color>ff0000ff</color><width>3</width></LineStyle><PolyStyle><color>{COL_BAD}</color><outline>0</outline></PolyStyle></Style>'
    )


def link_kml(tx, rx, h_tx, h_rx, status, desc, name="Radyolink"):
    st = {"IYI": "good", "MARJINAL": "marg"}.get(status, "bad")
    return (_header(name)
            + f"<Placemark><name>Verici</name><Point><coordinates>{tx[1]},{tx[0]},{h_tx}</coordinates></Point></Placemark>"
            + f"<Placemark><name>Alici</name><Point><coordinates>{rx[1]},{rx[0]},{h_rx}</coordinates></Point></Placemark>"
            + f"<Placemark><name>Link ({status})</name><description>{escape(desc)}</description>"
            + f"<styleUrl>#{st}</styleUrl><LineString><altitudeMode>relativeToGround</altitudeMode>"
            + f"<coordinates>{tx[1]},{tx[0]},{h_tx} {rx[1]},{rx[0]},{h_rx}</coordinates></LineString></Placemark>"
            + "</Document></kml>")


def coverage_kml(cov, req_fm, name="Kapsama"):
    parts = [_header(name),
             f"<Placemark><name>Verici</name><Point><coordinates>{cov.tx[1]},{cov.tx[0]},0</coordinates></Point></Placemark>"]
    n_az = len(cov.azimuths)
    half = 180.0 / n_az
    r_edges = np.concatenate([[0.0], (cov.ranges_m[:-1] + cov.ranges_m[1:]) / 2, [cov.ranges_m[-1]]])
    for i, az in enumerate(cov.azimuths):
        for j in range(len(cov.ranges_m)):
            c = _cls(cov.margin_db[i, j], req_fm)
            if c is None:
                continue
            r0, r1 = r_edges[j], r_edges[j + 1]
            ring = [destination(cov.tx[0], cov.tx[1], az - half, r0),
                    destination(cov.tx[0], cov.tx[1], az - half, r1),
                    destination(cov.tx[0], cov.tx[1], az + half, r1),
                    destination(cov.tx[0], cov.tx[1], az + half, r0)]
            ring.append(ring[0])
            coords = " ".join(f"{lo:.6f},{la:.6f},0" for la, lo in ring)
            parts.append(
                f"<Placemark><styleUrl>#{c}</styleUrl><description>az {az:.1f} deg, "
                f"{cov.ranges_m[j] / 1000:.2f} km, marj {cov.margin_db[i, j]:.1f} dB</description>"
                f"<Polygon><tessellate>1</tessellate><outerBoundaryIs><LinearRing><coordinates>{coords}"
                f"</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark>")
    parts.append("</Document></kml>")
    return "".join(parts)
