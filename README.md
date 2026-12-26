# Radio Link Coverage Analysis (Radyolink Kapsama, Windows desktop, v0.6)

Calculates the **terrain profile, line of sight (LOS), 1st Fresnel zone, diffraction loss and link budget** of a
radio link from the transmitter/receiver coordinates, and produces a **coverage map** around the transmitter. The map
uses **satellite imagery** only, switches between **3D and 2D**, and shows **transmitter and receiver symbols**.
One project can hold **many links**, each with different **products** and product **options** (band, power/modulation
variant, user-defined configuration). Results can be exported as KML for Google Earth.

The interface is in English. Code comments and internal field names are in Turkish.

## Design summary

| Layer | Choice | Why |
|---|---|---|
| Language / packaging | Python 3.12 + PyInstaller `--onefile` | Single `.exe`, readable code |
| Window | pywebview (Edge WebView2 on Windows) | Modern web map in a desktop window |
| Map | **CesiumJS** (embedded in the exe, Apache-2.0) | 3D globe + 2D map, terrain, 3D Tiles |
| Satellite imagery | **Google satellite (Map Tiles API)** or Esri World Imagery | Satellite only; Google through the official API |
| Map terrain (3D) | **Google Photorealistic 3D Tiles** (Google Earth data), Cesium World Terrain, **local SRTM .hgt** (offline) | Terrain relief and elevation at the cursor |
| Analysis elevation | Google Elevation API, OpenTopoData (SRTM/ASTER/EU-DEM), local SRTM `.hgt` | Profile and coverage calculation |
| Elevation layer | Contour lines, height colours, or both; relief ×2 | Elevation on the map |
| Product data | SQLite `urunler` + user options (`%APPDATA%\RadyolinkKapsama\kullanici.db`) | The product DB stays read-only |

### Interface
- **Links** list: "+ New link" → choose the **link type** and antenna height in the bar above the map, then click the map.
  Add as many links as you like; symbols can be dragged. Once a link has been analysed, it recalculates by itself when a position,
  height, product or parameter changes.
  - **Point to point**: transmitter, then receiver.
  - **Many transmitters → one receiver** (point-to-multipoint, PMP): the shared receiver (base) first, then the transmitters one by one;
    Esc finishes. "+ Transmitter" in the list adds more later. Each transmitter gets its own link analysis. Receiver position, receiver
    height, product, Rx antenna and Rx sensitivity are shared; frequency, Tx power and Tx antenna are per transmitter. The group table
    lists distance, bearing from the base, margin and status, and warns about shared frequencies, angular spread and the product's PMP
    support. Interference between transmitters is not calculated.
- **Antenna height**: set in the positions section, or in the box that opens when you click a symbol on the map (−/+, slider).
  Choose "above ground" (AGL) or "above sea level" (AMSL, "ASL" on the map); switching converts the value with the DEM elevation.
  For coverage, an AMSL receiver height is converted to its height above ground at the receiver's position and used in every cell.
- **Product 1–4**: compare up to 4 products on the same link. Each is calculated separately with the same terrain profile; the table shows
  RSL, sensitivity, fade margin and status. The selected product sets the map colour, profile, coverage and KML line. A product with
  missing data shows "incomplete" and does not block the others. ⁂ marks products whose manufacturer source states PMP support.
- **Rx sensitivity** is negative dBm; a positive entry is changed to negative with a warning, and values above -30 dBm give a warning.
- **Product**: class filter (All / 350M / 2.5G), product, **option**. Options are extracted from the DB text automatically
  (e.g. L3Harris: 47x/50x band × OU/RP power; Siklu: 71-76/81-86 GHz × BPSK/128QAM power-sensitivity pairs).
  "+" adds a user option, "✎" edits or copies one. Fields missing from the source are requested with a red border.
- **Drawings (obstacles)**: draw vegetation or buildings as a free polygon, square, rectangle or hexagon, each with an average height.
  Line colour/width, fill on/off, fill colour/opacity, raising to its height in 3D and "use in analysis" can be set. Drawings are added
  to the profile points as obstacle height in link and coverage analysis (knife-edge diffraction), shown green/grey in the profile and exported to KML.
- **Top bar**: 3D/2D, elevation layer, contour interval, relief ×2, analyse all, open/save project (JSON), KML, settings.
- **Bottom panel**: terrain profile (terrain with curvature, LOS, 1st Fresnel, 60% F1, most critical point) and link budget.
- **Status bar**: coordinates and map elevation at the cursor; elevation of the clicked point from the analysis DEM.
- The project is saved to `%APPDATA%\RadyolinkKapsama\autosave.json` on every change and restored at start.

### Calculation method (`core/rf.py`)
- Free-space loss, ITU-R P.525: `FSPL = 92.45 + 20log f[GHz] + 20log d[km]`
- Earth curvature, effective radius k factor (default 4/3): `h = d1·d2 / (2·k·R)`
- 1st Fresnel radius, ITU-R P.530 criterion: at least 60% F1 clearance at the obstacle
- Diffraction: ITU-R P.526 knife edge `J(v)`, Deygout multiple obstacles (link: 2 levels, coverage: 1 level)
- Link budget: `RSL = Ptx + Gtx + Grx − FSPL − diffraction − extra loss`; `fade margin = RSL − sensitivity`
- Status: GOOD (margin ≥ required), MARGINAL (0 … required), NO LINK (< 0)
- Coverage (`core/coverage.py`): N azimuths × M sample radial profiles; the margin is calculated as if a receiver stood at each point.
  Cells are coloured green / yellow / red on the map and exported to Google Earth with KML.

Not available yet (next steps): automatic availability (99.99x%) with rain attenuation ITU-R P.838/P.530,
gas attenuation P.676, interference between transmitters (C/I), multi-relay/chain analysis, capacity-modulation mapping
(ACM table), raster heat map layer.

### Fields read from the database (`core/db.py`)
Technical fields in the DB are text, so numeric defaults are extracted from them; every value can be corrected in the interface:
`frekans_bandi` → centre of the first band (GHz), `cikis_gucu_dbm` → first number, `anten_kazanci_dbi` → dBi value
(empty if only a diameter is given), `alici_hassasiyeti` → labelled values, or the weakest end if there is only a range, `menzil_km` → coverage radius, `topoloji` / `cok_nokta_maks` → multipoint (PMP) support.
`radyo_modlari` table (PTP 850E, PTP 700, WTM 4200, EtherHaul 8010FX, RL542A): Tx power, Rx sensitivity and capacity per channel and
modulation, from the same manufacturer row. Choosing a channel/modulation in the interface fills these in together; choosing a product
selects the mode with the strongest link budget that meets the class target (350 / 2500 Mbps). The full table is in the product details (i).
Values missing from the source stay empty and are never made up; the program says which fields must be entered by hand.

The DB text is in Turkish. `core/texts_en.py` translates it for display; parsing uses the original text. Text without a translation is
shown as it is, and `tests/test_texts.py` reports missing translations in the bundled DB.

## Google terms of use (important)
- Google tiles come **only from the Map Tiles API** (`tile.googleapis.com`, session token).
  Unofficial addresses such as `mt0.google.com` break the terms and are not used. Attribution is shown on screen.
- **Elevation API** data must not be shown outside a Google map or cached permanently.
  The program keeps it in memory only. If you use Google elevation, choose Google for the base map too.
- Both APIs are paid and have quotas. Billing must be enabled in Google Cloud; restrict the key to the
  *Elevation API* and *Map Tiles API*, and by IP/application.
- For unrestricted or offline use (e.g. in the military field), **SRTM / Copernicus** is recommended:
  run OpenTopoData on your own server, or read `.hgt` tiles from a local folder.
  The public `api.opentopodata.org` server is limited to 1 request/s and 1000 requests a day.
- The OpenStreetMap tile server is not meant for heavy use; use your own tile server inside an organisation.

The API key is never embedded in the code. Enter it in **Settings**; it is stored in `%APPDATA%\RadyolinkKapsama\settings.json`.

## 3D setup with Google Earth data
1. Open a project in Google Cloud Console and enable billing.
2. Enable the **Map Tiles API** (satellite 2D tiles and Photorealistic 3D Tiles) and, if needed, the **Elevation API**.
3. Create an API key and restrict it to these two APIs.
4. In Settings: enter the key, *Satellite imagery = Google satellite*, *Map terrain = Google Photorealistic 3D*.

The contour/colour layer works on globe terrain. It does not show on the Google 3D model; switch to 2D for that, or choose
*Cesium World Terrain* / *Local SRTM* terrain. Fully offline use: put SRTM `.hgt` tiles (e.g. N39E032.hgt) in a folder and choose
*Local SRTM* for both map terrain and analysis (satellite imagery still needs internet).

## Usage
1. Settings: imagery source, map terrain, analysis elevation source, keys, product DB path.
2. "+ New link" → choose the link type, then click the transmitter and receiver points on the map.
3. Choose 1–4 products and their options; enter missing (red) parameters.
4. **Link analysis** or **Analyse all**. Line colour: green good, yellow marginal, red no link.
5. **Coverage analysis**: radius, directions, samples per direction. Cells are coloured on the map.
6. Export all links and coverage with **Google Earth (KML)**.

## Development and building the exe
```bat
:: Windows, with Python 3.12 (python.org) installed
git clone <repo>  (or unpack the zip)
cd radyolink-kapsama
build_exe.bat           :: runs the tests, produces dist\RadyolinkKapsama.exe
```
Run directly: `pip install -r requirements.txt`, `python tools/fetch_cesium.py`, `python main.py`
(`python main.py --browser` opens the interface in the default browser).
Tests: `pip install -r requirements-dev.txt`, then `python -m pytest -q tests`.

On GitHub, `.github/workflows/build-exe.yml` builds the exe on Windows on every push to `main`
(Actions > latest run > Artifacts > RadyolinkKapsama-exe).

`radyolink_urunler.db` is embedded in the exe. If you put a newer DB in the same folder as the exe, that one is used.

## File structure
```
main.py              Launcher (pywebview window, --browser, --selftest)
api.py               Interface ↔ calculation API (links, coverage, options, settings, KML, project)
server.py            Local HTTP server (web/ + /api/*), 127.0.0.1 only
web/index.html, app.js, app.css   Cesium map interface
web/cesium/          CesiumJS (downloaded by tools/fetch_cesium.py, not in the repo)
core/rf.py           Geometry, FSPL, Fresnel, curvature, diffraction, link budget
core/elevation.py    Google / OpenTopoData / local HGT elevation providers
core/group.py        Many transmitters → one receiver: angular spread, shared frequency check
core/coverage.py     Radial coverage calculation
core/db.py           Product DB reader and text→number parsing
core/options.py      Product options (automatic from the DB + user)
core/texts_en.py     English display text for the Turkish product DB
core/obstacles.py    Drawn obstacles (vegetation/building), adding height to profile points
core/tiles.py        Satellite tile sources (Google Map Tiles API session)
core/kml.py          Google Earth KML
core/settings.py     Settings (%APPDATA%)
tests/               Calculation, DB, option, API and text tests
```
