/* Radyolink Kapsama - harita arayuzu (CesiumJS). Hesaplar Python tarafinda (api.py). */
"use strict";

const $ = (id) => document.getElementById(id);
const C = Cesium;

// ------------------------------------------------------------------ API koprusu
async function call(name, ...args) {
  const r = await fetch("/api/" + name, { method: "POST", body: JSON.stringify(args) });
  const j = await r.json();
  if (j.error) throw new Error(j.error);
  return j.result;
}

// ------------------------------------------------------------------ durum
const PARAMS = [
  ["f_ghz", "Frequency (GHz)", ""], ["ptx_dbm", "Tx power (dBm)", ""],
  ["gtx_dbi", "Tx antenna (dBi)", ""], ["grx_dbi", "Rx antenna (dBi)", ""],
  ["sens_dbm", "Rx sensitivity (dBm)", ""], ["misc_loss_db", "Extra loss (dB)", 2],
  ["req_fade_margin_db", "Required fade margin (dB)", 20], ["k_factor", "k factor", 1.333],
  ["clutter_m", "Obstacles/vegetation (m)", 0],
];
const PRODUCT_KEYS = ["f_ghz", "ptx_dbm", "gtx_dbi", "grx_dbi", "sens_dbm"];
const N_SLOTS = 4;               // bir linkte karsilastirilabilen urun sayisi
const HUB_KEYS = ["grx_dbi", "sens_dbm"]; // grupta bazin (ortak alicinin) degerleri
const H_DEFAULT = { tx: 20, rx: 10 };
const OPTION_FIELDS = [
  ["ad", "Option name"], ["f_ghz", "Frequency (GHz)"], ["ptx_dbm", "Tx power (dBm)"],
  ["gtx_dbi", "Tx antenna (dBi)"], ["grx_dbi", "Rx antenna (dBi)"], ["sens_dbm", "Rx sensitivity (dBm)"],
  ["kapasite_mbps", "Capacity (Mbps)"], ["kanal_mhz", "Channel width (MHz)"], ["notlar", "Notes"],
];
const PALETTE = ["#ffcc00", "#00e5ff", "#ff6ec7", "#7cff4f", "#ff8c1a", "#b388ff", "#ffffff", "#4fc3f7"];
const STATUS_COLOR = { GOOD: "#16c60c", MARGINAL: "#ffb900", "NO LINK": "#e81123" };

const S = {
  cfg: null, viewer: null, tileset: null, products: [], opts: {}, project: { version: 2, links: [], gruplar: [], shapes: [] },
  sel: null, place: null, drag: null, justDragged: false, ents: {}, cov: {}, results: {},
  draw: null, shapeSel: null, shapeEnts: {}, auto: new Set(), seq: {}, ant: null,
};
const SHAPE_DEFAULTS = {
  bitki: { cizgi_renk: "#2e7d32", dolgu_renk: "#4caf50", dolgu_opak: 0.35, yukselt: false },
  bina: { cizgi_renk: "#ff5252", dolgu_renk: "#9e9e9e", dolgu_opak: 0.6, yukselt: true },
};
const SHAPE_NAMES = { serbest: "free shape", kare: "square", dikdortgen: "rectangle", altigen: "hexagon" };

function setMsg(t, err) { const m = $("stMsg"); m.textContent = t || ""; m.style.color = err ? "#ff6b6b" : ""; }
function fail(e) { console.error(e); setMsg("Error: " + (e.message || e), true); }
function uid() { return "L" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6); }
function num(v) { if (v === null || v === undefined || v === "") return null; const n = parseFloat(String(v).replace(",", ".")); return isNaN(n) ? null : n; }
function byId(id) { return S.project.links.find((l) => l.id === id) || null; }
function groupOf(link) { return link?.grup ? S.project.gruplar.find((g) => g.id === link.grup) : null; }
function members(gid) { return S.project.links.filter((l) => l.grup === gid); }
// Alici (baz) grupta ortaktir: alicidaki degisiklik tum uyeleri etkiler
function affected(link, which) { return which === "rx" && link.grup ? members(link.grup) : [link]; }
function slotOf(link) { return link.urunler[link.aktif]; }
function activeRes(link) { const u = S.results[link.id]?.urunler[link.aktif]; return u && !u.error ? u : null; }
function hText(link, which) { const v = link.params[`h_${which}_agl`]; return `${v === "" || v == null ? "?" : v} m${link[`h_${which}_ref`] === "amsl" ? " ASL" : ""}`; }
function cur() { return S.project.links.find((l) => l.id === S.sel) || null; }
function esc(s) { return String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])); }

let _saveT = null;
function autosave() { clearTimeout(_saveT); _saveT = setTimeout(() => call("autosave", S.project).catch(() => {}), 800); }

// ------------------------------------------------------------------ semboller
function symbolSvg(kind, color) {
  const o = "#111";
  const body = kind === "tx"
    // Verici: kule + yayilan dalgalar
    ? `<path d="M24 14 L16 44 H20 L24 30 L28 44 H32 Z" fill="${color}" stroke="${o}" stroke-width="1.5"/>
       <circle cx="24" cy="12" r="4" fill="${color}" stroke="${o}" stroke-width="1.5"/>
       <path d="M15 4 A12 12 0 0 0 15 20 M33 4 A12 12 0 0 1 33 20" fill="none" stroke="${color}" stroke-width="3"/>
       <path d="M15 4 A12 12 0 0 0 15 20 M33 4 A12 12 0 0 1 33 20" fill="none" stroke="${o}" stroke-width="1" opacity=".6"/>
       <path d="M9 0 A19 19 0 0 0 9 24 M39 0 A19 19 0 0 1 39 24" fill="none" stroke="${color}" stroke-width="2.5"/>`
    // Alici: parabol anten + ayak
    : `<path d="M10 8 Q24 34 38 8 Z" fill="${color}" stroke="${o}" stroke-width="1.5"/>
       <line x1="24" y1="21" x2="24" y2="8" stroke="${o}" stroke-width="2"/>
       <circle cx="24" cy="7" r="2.5" fill="${o}"/>
       <path d="M24 21 L24 36 M17 44 L24 34 L31 44" fill="none" stroke="${o}" stroke-width="4"/>
       <path d="M24 21 L24 36 M17 44 L24 34 L31 44" fill="none" stroke="${color}" stroke-width="2"/>`;
  return "data:image/svg+xml;charset=utf-8," + encodeURIComponent(
    `<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48">${body}</svg>`);
}

// ------------------------------------------------------------------ harita
async function initMap() {
  const m = S.cfg.map;
  C.Ion.defaultAccessToken = m.ion_token || "";
  const opts = { url: m.imagery.url, maximumLevel: m.imagery.maxZoom, credit: m.imagery.credit };
  if (m.imagery.discard) {
    // "Map data not yet available" karolarini at; harita bir ust seviyeyi buyutup gosterir
    opts.tileDiscardPolicy = new C.DiscardMissingTileImagePolicy({
      missingImageUrl: m.imagery.discard,
      pixelsToCheck: [new C.Cartesian2(0, 0), new C.Cartesian2(120, 140), new C.Cartesian2(130, 160),
                      new C.Cartesian2(200, 50), new C.Cartesian2(200, 200)],
      disableCheckIfAllPixelsAreTransparent: true,
    });
  }
  const imagery = new C.UrlTemplateImageryProvider(opts);
  const v = new C.Viewer("map", {
    baseLayer: new C.ImageryLayer(imagery), baseLayerPicker: false, geocoder: false, homeButton: false,
    sceneModePicker: false, timeline: false, animation: false, navigationHelpButton: false,
    fullscreenButton: false, infoBox: false, selectionIndicator: false,
    terrainProvider: new C.EllipsoidTerrainProvider(),
  });
  S.viewer = v;
  const scene = v.scene;
  v.cesiumWidget.screenSpaceEventHandler.removeInputAction(C.ScreenSpaceEventType.LEFT_DOUBLE_CLICK);
  scene.globe.depthTestAgainstTerrain = false;
  scene.globe.showGroundAtmosphere = true;
  if (m.imagery.warning) setMsg(m.imagery.warning, true);

  try {
    if (m.terrain === "ion" && m.ion_token) {
      scene.setTerrain(new C.Terrain(C.CesiumTerrainProvider.fromIonAssetId(1, { requestVertexNormals: true })));
    } else if (m.terrain === "local") {
      const ts = new C.GeographicTilingScheme();
      const W = 33;
      v.terrainProvider = new C.CustomHeightmapTerrainProvider({
        width: W, height: W, tilingScheme: ts,
        callback: (x, y, level) => {
          if (level < 6) return new Float32Array(W * W);
          const r = ts.tileXYToRectangle(x, y, level);
          const d = C.Math.toDegrees;
          return call("terrain_tile", d(r.west), d(r.south), d(r.east), d(r.north), W, W)
            .then((a) => new Float32Array(a)).catch(() => new Float32Array(W * W));
        },
      });
    } else if (m.terrain === "google3d" && m.google_key) {
      C.GoogleMaps.defaultApiKey = m.google_key;
      S.tileset = await C.createGooglePhotorealistic3DTileset({ key: m.google_key, onlyUsingWithGoogleGeocoder: true });
      scene.primitives.add(S.tileset);
      scene.globe.show = false;
    } else if (m.terrain !== "none") {
      setMsg("The key/token for the selected map terrain is missing; using a flat globe.", true);
    }
  } catch (e) { fail(e); }

  v.camera.setView({ destination: C.Cartesian3.fromDegrees(m.center[1], m.center[0] - 0.9, 90000),
                     orientation: { heading: 0, pitch: C.Math.toRadians(-45), roll: 0 } });
  scene.morphComplete.addEventListener(onMorph);
  bindMapEvents();
}

function hasTerrain() { return S.cfg.map.terrain !== "none"; }

function pickGround(pos) {
  const scene = S.viewer.scene;
  if (S.tileset && S.tileset.show && scene.mode === C.SceneMode.SCENE3D && scene.pickPositionSupported) {
    const c = scene.pickPosition(pos);
    if (c) return c;
  }
  const ray = S.viewer.camera.getPickRay(pos);
  let c = ray && scene.globe.show ? scene.globe.pick(ray, scene) : undefined;
  if (!c) c = S.viewer.camera.pickEllipsoid(pos, scene.globe.ellipsoid);
  return c;
}

function bindMapEvents() {
  const v = S.viewer, scene = v.scene;
  const h = new C.ScreenSpaceEventHandler(scene.canvas);
  let pending = null;
  h.setInputAction((e) => {
    S.justDragged = false;
    if (S.place || S.draw) return; // yerlestirirken mevcut sembol suruklenmez
    const p = scene.pick(e.position);
    if (p && p.id && p.id._rl) {
      S.drag = { ...p.id._rl, moved: false };
      scene.screenSpaceCameraController.enableInputs = false;
      const link = byId(S.drag.id), c = cur();
      // Ortak aliciya tiklaninca gruptaki secili verici secili kalir
      if (!(S.drag.which === "rx" && link.grup && c?.grup === link.grup)) selectLink(link.id);
      openAnt(cur() && affected(link, S.drag.which).includes(cur()) ? S.sel : link.id, S.drag.which);
    }
  }, C.ScreenSpaceEventType.LEFT_DOWN);
  h.setInputAction(() => { if (S.draw && S.draw.shape === "serbest") finishDraw(true); }, C.ScreenSpaceEventType.LEFT_DOUBLE_CLICK);
  h.setInputAction((e) => {
    pending = e.endPosition;
    if (S.draw) {
      const c = pickGround(e.endPosition);
      if (c) { const g = C.Cartographic.fromCartesian(c); S.draw.hover = [C.Math.toDegrees(g.longitude), C.Math.toDegrees(g.latitude)]; }
    }
    if (S.drag) {
      const c = pickGround(e.endPosition);
      if (c) {
        const g = C.Cartographic.fromCartesian(c);
        const link = byId(S.drag.id);
        S.drag.moved = true;
        if (link) setPoint(link, S.drag.which, { lat: C.Math.toDegrees(g.latitude), lon: C.Math.toDegrees(g.longitude) });
      }
    }
  }, C.ScreenSpaceEventType.MOUSE_MOVE);
  h.setInputAction(() => {
    if (S.drag) {
      const { id, which, moved } = S.drag;
      S.drag = null; S.justDragged = true;
      scene.screenSpaceCameraController.enableInputs = true;
      const link = byId(id);
      if (!link || !moved) return;
      autosave();
      affected(link, which).forEach(drawLink);
      fillAnt();
      requeue(affected(link, which), 0);
    }
  }, C.ScreenSpaceEventType.LEFT_UP);
  h.setInputAction((e) => {
    if (S.justDragged) { S.justDragged = false; return; }
    const c = pickGround(e.position);
    if (!c) return;
    const g = C.Cartographic.fromCartesian(c);
    const lat = C.Math.toDegrees(g.latitude), lon = C.Math.toDegrees(g.longitude);
    if (S.place) { placeAt(lat, lon); return; }
    if (S.draw) { drawClick(lat, lon); return; }
    const pk = scene.pick(e.position);
    const shp = pk && pk.id && pk.id._shape;
    if (shp) { showTab("draw"); selectShape(shp); }
    $("stDem").textContent = "Looking up elevation…";
    call("elevation", lat, lon).then((r) => {
      $("stDem").textContent = r.error ? "Elevation: " + r.error
        : `Clicked point ${lat.toFixed(5)}, ${lon.toFixed(5)} · ground elevation ${r.elevation.toFixed(1)} m (${r.source})`;
    }).catch(fail);
  }, C.ScreenSpaceEventType.LEFT_CLICK);

  // imlec okumasi (kare basina bir kez)
  scene.postRender.addEventListener(() => {
    if (!pending) return;
    const pos = pending; pending = null;
    const c = pickGround(pos);
    if (!c) { $("stCursor").textContent = "Cursor: -"; return; }
    const g = C.Cartographic.fromCartesian(c);
    let hTxt = "no map terrain";
    if (hasTerrain()) {
      const hh = S.tileset && S.tileset.show ? g.height : scene.globe.getHeight(g);
      if (hh !== undefined) hTxt = `map elevation ${(hh / (scene.verticalExaggeration || 1)).toFixed(0)} m`;
    }
    $("stCursor").textContent = `Cursor: ${C.Math.toDegrees(g.latitude).toFixed(5)}, ${C.Math.toDegrees(g.longitude).toFixed(5)} · ${hTxt}`;
  });
}

function viewCenter() {
  const v = S.viewer, cv = v.scene.canvas;
  const c = pickGround(new C.Cartesian2(cv.clientWidth / 2, cv.clientHeight / 2));
  const h = Math.min(Math.max(v.camera.positionCartographic.height, 2000), 3e6);
  if (!c) return null;
  const g = C.Cartographic.fromCartesian(c);
  return { lon: C.Math.toDegrees(g.longitude), lat: C.Math.toDegrees(g.latitude), h };
}
function setMode(mode) {
  const scene = S.viewer.scene;
  S.morphCenter = viewCenter();
  document.querySelectorAll("#modeSeg button").forEach((b) => b.classList.toggle("on", b.dataset.mode === mode));
  if (mode === "2d") { if (S.tileset) { S.tileset.show = false; scene.globe.show = true; } scene.morphTo2D(1.0); }
  else scene.morphTo3D(1.0);
}
function onMorph() {
  const is3d = S.viewer.scene.mode === C.SceneMode.SCENE3D;
  if (S.tileset) { S.tileset.show = is3d; S.viewer.scene.globe.show = !is3d; }
  S.project.shapes.forEach(drawShape);
  const c = S.morphCenter;
  if (c) {
    S.viewer.camera.setView(is3d
      ? { destination: C.Cartesian3.fromDegrees(c.lon, c.lat - c.h / 111000 * 0.8, c.h * 0.8),
          orientation: { heading: 0, pitch: C.Math.toRadians(-50), roll: 0 } }
      : { destination: C.Cartesian3.fromDegrees(c.lon, c.lat, c.h * 1.3) });
  }
}

function rampCanvas() {
  const cv = document.createElement("canvas"); cv.width = 256; cv.height = 1;
  const ctx = cv.getContext("2d");
  const g = ctx.createLinearGradient(0, 0, 256, 0);
  [[0, "rgba(0,110,40,0.55)"], [0.25, "rgba(120,190,60,0.55)"], [0.5, "rgba(240,220,80,0.55)"],
   [0.75, "rgba(170,100,40,0.55)"], [1, "rgba(255,255,255,0.6)"]].forEach(([s, c]) => g.addColorStop(s, c));
  ctx.fillStyle = g; ctx.fillRect(0, 0, 256, 1);
  return cv;
}
function applyElevLayer() {
  const g = S.viewer.scene.globe;
  const mode = $("elevLayer").value;
  const step = Math.max(5, num($("contourStep").value) || 50);
  if (mode !== "none" && !hasTerrain()) setMsg("For the contour/colour layer, choose a source in Settings > Map terrain (currently a flat globe).", true);
  if (mode !== "none" && S.tileset && S.tileset.show) setMsg("The contour/colour layer does not show on the Google 3D model; switch to 2D.", true);
  const [lo, hi] = elevRange();
  if (mode === "none") { g.material = undefined; return; }
  if (mode === "contour") {
    const m = C.Material.fromType("ElevationContour");
    m.uniforms.width = 1.5; m.uniforms.spacing = step; m.uniforms.color = C.Color.YELLOW.withAlpha(0.85);
    g.material = m;
  } else if (mode === "ramp") {
    const m = C.Material.fromType("ElevationRamp");
    m.uniforms.image = rampCanvas(); m.uniforms.minimumHeight = lo; m.uniforms.maximumHeight = hi;
    g.material = m;
  } else {
    const m = new C.Material({
      fabric: {
        type: "ElevationColorContour",
        materials: { contourMaterial: { type: "ElevationContour" }, elevationRampMaterial: { type: "ElevationRamp" } },
        components: {
          diffuse: "contourMaterial.alpha == 0.0 ? elevationRampMaterial.diffuse : contourMaterial.diffuse",
          alpha: "max(contourMaterial.alpha, elevationRampMaterial.alpha)",
        },
      },
      translucent: true,
    });
    const cm = m.materials.contourMaterial.uniforms, rm = m.materials.elevationRampMaterial.uniforms;
    cm.width = 1.5; cm.spacing = step; cm.color = C.Color.YELLOW.withAlpha(0.85);
    rm.image = rampCanvas(); rm.minimumHeight = lo; rm.maximumHeight = hi;
    g.material = m;
  }
}
function elevRange() {
  const all = Object.values(S.results).flatMap((r) => r.profile.terrain);
  if (!all.length) return [0, 3000];
  const lo = Math.min(...all), hi = Math.max(...all);
  return [Math.max(0, lo - 200), hi + 300];
}

// ------------------------------------------------------------------ link cizimi
function drawLink(link) {
  const v = S.viewer;
  const E = S.ents[link.id] || (S.ents[link.id] = {});
  const color = C.Color.fromCssColorString(link.renk || "#ffcc00");
  for (const which of ["tx", "rx"]) {
    const grp = which === "rx" ? groupOf(link) : null;
    // Grubun ortak alicisi yalnizca ilk uye tarafindan cizilir
    const p = grp && members(grp.id)[0] !== link ? null : link[which];
    const renk = grp ? "#ffffff" : link.renk;
    if (!p) { if (E[which]) { v.entities.remove(E[which]); E[which] = null; } continue; }
    const pos = C.Cartesian3.fromDegrees(p.lon, p.lat);
    const text = `${grp ? grp.ad : link.ad || "Link"} · ${which === "tx" ? "Transmitter" : grp ? "Shared receiver" : "Receiver"} (${hText(link, which)})`.replace(/^((?:Transmitter|Verici) \d+) · Transmitter/, "$1");
    if (!E[which]) {
      E[which] = v.entities.add({
        position: pos,
        billboard: { image: symbolSvg(which, renk), width: 40, height: 40, verticalOrigin: C.VerticalOrigin.BOTTOM,
                     heightReference: C.HeightReference.CLAMP_TO_GROUND, disableDepthTestDistance: Number.POSITIVE_INFINITY },
        label: { text, font: "13px Segoe UI, sans-serif", fillColor: C.Color.WHITE, outlineColor: C.Color.BLACK, outlineWidth: 3,
                 style: C.LabelStyle.FILL_AND_OUTLINE, verticalOrigin: C.VerticalOrigin.TOP, pixelOffset: new C.Cartesian2(0, 4),
                 heightReference: C.HeightReference.CLAMP_TO_GROUND, disableDepthTestDistance: Number.POSITIVE_INFINITY },
      });
      E[which]._rl = { id: link.id, which };
    } else {
      E[which].position = pos;
      E[which].billboard.image = symbolSvg(which, renk);
      E[which].label.text = text;
    }
  }
  // hat
  for (const k of ["line", "mastTx", "mastRx"]) if (E[k]) { v.entities.remove(E[k]); E[k] = null; }
  if (link.tx && link.rx) {
    const res = activeRes(link);
    const lc = res ? C.Color.fromCssColorString(STATUS_COLOR[res.status]) : color;
    const useAbs = res && hasTerrain() && !S.drag;
    const positions = useAbs
      ? [C.Cartesian3.fromDegrees(link.tx.lon, link.tx.lat, res.tx_abs), C.Cartesian3.fromDegrees(link.rx.lon, link.rx.lat, res.rx_abs)]
      : C.Cartesian3.fromDegreesArray([link.tx.lon, link.tx.lat, link.rx.lon, link.rx.lat]);
    E.line = v.entities.add({
      polyline: { positions, width: 3, clampToGround: !useAbs, arcType: useAbs ? C.ArcType.NONE : C.ArcType.GEODESIC,
                  material: res ? lc : new C.PolylineDashMaterialProperty({ color: lc, dashLength: 14 }) },
    });
  }
  const mr = activeRes(link);
  if (mr && hasTerrain() && !S.drag && link.tx && link.rx) {
    // Anten diregi: zeminden anten yuksekligine
    for (const [k, p, g, h] of [["mastTx", link.tx, mr.tx_ground, mr.tx_abs], ["mastRx", link.rx, mr.rx_ground, mr.rx_abs]]) {
      E[k] = v.entities.add({ polyline: { positions: [C.Cartesian3.fromDegrees(p.lon, p.lat, g), C.Cartesian3.fromDegrees(p.lon, p.lat, h)],
                                          width: 4, arcType: C.ArcType.NONE, material: C.Color.WHITE } });
    }
  }
  v.scene.requestRender();
}
function removeLinkEntities(id) {
  const E = S.ents[id]; if (!E) return;
  ["tx", "rx", "line", "mastTx", "mastRx"].forEach((k) => E[k] && S.viewer.entities.remove(E[k]));
  delete S.ents[id];
  clearCoverage(id);
}
function flyTo(link) {
  const pts = (link.grup ? members(link.grup) : [link]).flatMap((l) => [l.tx, l.rx]).filter(Boolean);
  if (!pts.length) return;
  if (pts.length === 1) { S.viewer.camera.flyTo({ destination: C.Cartesian3.fromDegrees(pts[0].lon, pts[0].lat, 15000) }); return; }
  const pad = 0.02, lon = pts.map((p) => p.lon), lat = pts.map((p) => p.lat);
  S.viewer.camera.flyTo({ destination: C.Rectangle.fromDegrees(Math.min(...lon) - pad, Math.min(...lat) - pad, Math.max(...lon) + pad, Math.max(...lat) + pad) });
}

// ------------------------------------------------------------------ kapsama
function clearCoverage(id) {
  if (S.cov[id]) { S.viewer.scene.groundPrimitives.remove(S.cov[id]); delete S.cov[id]; }
}
function drawCoverage(id, cells) {
  clearCoverage(id);
  if (!cells.length) return;
  const cols = ["#e81123", "#ffb900", "#16c60c"].map((c) => C.ColorGeometryInstanceAttribute.fromColor(C.Color.fromCssColorString(c).withAlpha(0.42)));
  const inst = cells.map(([k, flat]) => new C.GeometryInstance({
    geometry: new C.PolygonGeometry({ polygonHierarchy: new C.PolygonHierarchy(C.Cartesian3.fromDegreesArray(flat)) }),
    attributes: { color: cols[k] },
  }));
  const prim = new C.GroundPrimitive({
    geometryInstances: inst, classificationType: C.ClassificationType.BOTH,
    appearance: new C.PerInstanceColorAppearance({ flat: true, translucent: true }),
  });
  S.cov[id] = S.viewer.scene.groundPrimitives.add(prim);
}
async function runCoverage() {
  const link = cur(); if (!link) return;
  if (!link.tx) return setMsg("Place the transmitter first.", true);
  link.cov = { r: $("covR").value, az: $("covAz").value, n: $("covN").value };
  $("btnCov").disabled = true;
  setMsg("Calculating coverage…");
  const timer = setInterval(() => call("progress").then((p) => { $("covProg").value = p.value; }).catch(() => {}), 600);
  try {
    const r = await call("coverage", link, num(link.cov.r), parseInt(link.cov.az, 10), parseInt(link.cov.n, 10), S.project.shapes);
    drawCoverage(link.id, r.cells);
    const s = r.stats;
    setMsg(`${link.ad}: coverage ${r.cancelled ? "(stopped) " : ""}good ${s.good.toFixed(0)}%, marginal ${s.marg.toFixed(0)}%, none ${s.bad.toFixed(0)}%`);
    $("covProg").value = 1;
  } catch (e) { fail(e); } finally { clearInterval(timer); $("btnCov").disabled = false; autosave(); }
}

// ------------------------------------------------------------------ analiz
async function analyze(link) {
  if (!link.tx || !link.rx) { setMsg("Place the transmitter and the receiver.", true); return null; }
  setMsg(`${link.ad}: getting the terrain profile…`);
  S.auto.add(link.id); // bundan sonraki degisikliklerde otomatik yenilenir
  const seq = (S.seq[link.id] = (S.seq[link.id] || 0) + 1);
  const stale = () => S.seq[link.id] !== seq || byId(link.id) !== link;
  try {
    const res = await call("analyze", link, S.project.shapes);
    if (stale()) return null; // bu arada daha yeni bir analiz baslatildi
    S.results[link.id] = res;
    refreshResult(link);
    const a = activeRes(link);
    setMsg(a ? `${link.ad}: ${a.status}, fade margin ${a.fade_margin_db.toFixed(1)} dB` : `${link.ad}: the selected product could not be calculated`, !a);
    if ($("elevLayer").value !== "none") applyElevLayer();
    autosave();
    return res;
  } catch (e) {
    if (stale()) return null;
    delete S.results[link.id]; // eski sonuc artik gecerli degil
    refreshResult(link);
    fail(e);
    return null;
  }
}
async function analyzeAll() {
  for (const l of [...S.project.links]) if (l.tx && l.rx) await analyze(l);
}
function refreshResult(link) {
  drawLink(link); renderList();
  const c = cur();
  if (c && (c === link || (c.grup && c.grup === link.grup))) { showResult(c); renderSlotBadges(c); fillAnt(); }
}
// Daha once analiz edilmis linkleri degisiklikten sonra yeniden hesapla
let _reqT = null;
const _reqSet = new Set();
function requeue(links, delay = 500) {
  links.forEach((l) => S.auto.has(l.id) && _reqSet.add(l.id));
  clearTimeout(_reqT);
  _reqT = setTimeout(async () => {
    const ids = [..._reqSet]; _reqSet.clear();
    for (const id of ids) { const l = byId(id); if (l?.tx && l?.rx) await analyze(l); }
  }, delay);
}

function badge(st) { return st ? `<span class="badge ${st.replace(" ", "-")}">${st}</span>` : ""; }
function prodLabel(pid) { return S.products.find((p) => p.id === pid)?.label || ""; }
function shortLabel(pid) { return prodLabel(pid).replace(/^\[[^\]]*\]\s*/, ""); }
function compareTable(link, all) {
  const ok = all.urunler.filter((u) => u && !u.error);
  const best = ok.length > 1 ? Math.max(...ok.map((u) => u.fade_margin_db)) : null;
  const rows = all.urunler.map((u, i) => {
    if (!u) return "";
    const s = link.urunler[i], opt = (S.opts[s.urun_id] || []).find((o) => o.id === s.secenek_id);
    const name = `${i + 1}. ${esc(shortLabel(s.urun_id) || "Entered by hand")}<br><small class="note">${esc(opt ? opt.ad : "")}</small>`;
    const cells = u.error ? `<td class="l warn" colspan="6">${esc(u.error)}</td>`
      : `<td>${u.f_ghz}</td><td>${opt?.kapasite_mbps ?? "-"}</td><td>${u.rsl_dbm.toFixed(1)}</td><td>${u.sens_dbm}</td>
         <td>${u.fade_margin_db === best ? "★ " : ""}${u.fade_margin_db.toFixed(1)}</td><td>${badge(u.status)}</td>`;
    return `<tr class="pick ${i === link.aktif ? "on" : ""}" data-slot="${i}"><td class="l">${name}</td>${cells}</tr>`;
  }).join("");
  return `<div class="cap">Product comparison · ${esc(link.ad)} (★ highest margin; click a row to show that product on the map)</div>
    <table><tr><th class="l">Product</th><th>GHz</th><th>Mbps</th><th>RSL</th><th>Sens.</th><th>Margin dB</th><th>Status</th></tr>${rows}</table>`;
}
function groupTable(link) {
  const g = groupOf(link);
  const rows = members(g.id).map((l) => {
    const u = activeRes(l);
    return `<tr class="pick ${l === link ? "on" : ""}" data-link="${l.id}"><td class="l">${esc(l.ad)}</td>` + (u
      ? `<td>${u.distance_km.toFixed(2)}</td><td>${u.az_rx_tx.toFixed(0)}°</td><td>${u.rsl_dbm.toFixed(1)}</td><td>${u.fade_margin_db.toFixed(1)}</td><td>${badge(u.status)}</td></tr>`
      : `<td class="l note" colspan="5">no result</td></tr>`);
  }).join("");
  return `<div class="cap">${esc(g.ad)}: ${members(g.id).length} transmitter${members(g.id).length === 1 ? "" : "s"} → one receiver · Product ${link.aktif + 1}: ${esc(shortLabel(slotOf(link).urun_id) || "-")}</div>
    <table><tr><th class="l">Transmitter</th><th>km</th><th>Bearing from base</th><th>RSL</th><th>Margin dB</th><th>Status</th></tr>${rows}</table><div id="grpNotes" class="cap"></div>`;
}
async function fillGroupNotes(link) {
  const ms = members(link.grup), notes = [];
  const p = S.products.find((x) => x.id === slotOf(link).urun_id);
  if (p && !p.cok_nokta) notes.push("This product's source does not state multipoint (PMP) support.");
  if (p?.cok_nokta_maks && ms.length > p.cok_nokta_maks) notes.push(`This product supports at most ${p.cok_nokta_maks} stations per base; the group has ${ms.length} transmitters.`);
  try {
    const s = await call("group_summary", ms.map((l) => ({ id: l.id, ad: l.ad, aktif: l.aktif })));
    if (cur() !== link || !$("grpNotes")) return;
    if (s.n > 1) notes.push(`The transmitters are spread over ${s.spread_deg.toFixed(0)}° as seen from the base; the Rx antenna must cover that angle (or use one antenna per direction).`);
    s.cochannel.forEach((c) => notes.push(`Same frequency: ${c.join(", ")}. Interference between them is not calculated; TDMA or separate channels are needed.`));
  } catch (e) { fail(e); return; }
  $("grpNotes").innerHTML = notes.map((n) => `⚠ ${esc(n)}`).join("<br>");
}
function showResult(link) {
  const box = $("result"), all = S.results[link.id];
  let html = link.grup ? groupTable(link) : "";
  if (!all) html += `<div class="cap">${esc(link.ad)} has not been analysed yet. Click "Link analysis".</div>`;
  else html += compareTable(link, all);
  const res = activeRes(link);
  if (all && !res) html += `<div class="cap warn">The selected product could not be calculated; the profile belongs to product ${all.aktif + 1}.</div>`;
  if (res) {
    html += `<pre>${esc(`${link.ad}  →  ${res.status}
Elevation source: ${res.source}
Distance: ${res.distance_km.toFixed(2)} km · bearing Tx→Rx ${res.az_tx_rx.toFixed(1)}°
Line of sight (LOS): ${res.los_clear ? "CLEAR" : "BLOCKED"}
Min F1 clearance: ${res.clearance_pct === null ? "-" : res.clearance_pct.toFixed(0) + "%"} (criterion ≥ 60%) @ ${res.worst_km.toFixed(2)} km
FSPL ${res.fspl_db.toFixed(1)} dB · diffraction ${res.diffraction_db.toFixed(1)} dB · extra ${res.misc_db.toFixed(1)} dB
EIRP ${res.eirp_dbm.toFixed(1)} dBm
RSL ${res.rsl_dbm.toFixed(1)} dBm (sensitivity ${res.sens_dbm} dBm)
Fade margin ${res.fade_margin_db.toFixed(1)} dB (required ${res.req_fm_db})
Tx: ground ${res.tx_ground.toFixed(0)} m + antenna ${res.h_tx_agl.toFixed(1)} m = ${res.tx_abs.toFixed(0)} m
Rx: ground ${res.rx_ground.toFixed(0)} m + antenna ${res.h_rx_agl.toFixed(1)} m = ${res.rx_abs.toFixed(0)} m
Profile points on obstacles (drawings): ${res.obstacle_points}`)}</pre>`;
  }
  box.innerHTML = html;
  box.querySelectorAll("tr[data-slot]").forEach((tr) => (tr.onclick = () => setActiveSlot(link, +tr.dataset.slot)));
  box.querySelectorAll("tr[data-link]").forEach((tr) => (tr.onclick = () => selectLink(tr.dataset.link)));
  if (link.grup) fillGroupNotes(link);
  drawProfile(res || all || null);
}

function drawProfile(res) {
  const svg = $("profile");
  const W = svg.clientWidth || 800, H = svg.clientHeight || 230;
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  if (!res) { svg.innerHTML = `<text x="20" y="30" fill="#888">The terrain profile will appear here</text>`; return; }
  const P = res.profile, n = P.d_km.length;
  const up = P.los.map((v, i) => v + P.f1[i]), lo = P.los.map((v, i) => v - P.f1[i]), l60 = P.los.map((v, i) => v - 0.6 * P.f1[i]);
  const ymin = Math.min(...P.eff, ...lo) - 15, ymax = Math.max(...P.eff, ...up) + 15;
  const ml = 52, mr = 12, mt = 22, mb = 30;
  const xs = (d) => ml + (d / P.d_km[n - 1]) * (W - ml - mr);
  const ys = (y) => mt + (1 - (y - ymin) / (ymax - ymin)) * (H - mt - mb);
  const path = (arr) => arr.map((y, i) => `${i ? "L" : "M"}${xs(P.d_km[i]).toFixed(1)},${ys(y).toFixed(1)}`).join("");
  let g = "";
  for (let k = 0; k <= 5; k++) {
    const yv = ymin + (ymax - ymin) * k / 5, xv = P.d_km[n - 1] * k / 5;
    g += `<line x1="${ml}" x2="${W - mr}" y1="${ys(yv)}" y2="${ys(yv)}" stroke="#333"/><text x="${ml - 5}" y="${ys(yv) + 4}" fill="#9aa" font-size="11" text-anchor="end">${yv.toFixed(0)}</text>`;
    g += `<text x="${xs(xv)}" y="${H - 10}" fill="#9aa" font-size="11" text-anchor="middle">${xv.toFixed(1)}</text>`;
  }
  const ob = P.obst || P.eff.map(() => 0), ot = P.obst_type || P.eff.map(() => 0);
  const ground = P.eff.map((v, i) => v - ob[i]);
  const terr = path(ground) + `L${xs(P.d_km[n - 1])},${ys(ymin)}L${xs(0)},${ys(ymin)}Z`;
  let bars = "";
  const half = P.d_km[n - 1] / (n - 1) / 2;
  for (let i = 0; i < n; i++) {
    if (!ob[i]) continue;
    const x0 = xs(Math.max(0, P.d_km[i] - half)), x1 = xs(Math.min(P.d_km[n - 1], P.d_km[i] + half));
    bars += `<rect x="${x0.toFixed(1)}" width="${Math.max(1, x1 - x0).toFixed(1)}" y="${ys(P.eff[i]).toFixed(1)}" height="${(ys(ground[i]) - ys(P.eff[i])).toFixed(1)}" fill="${ot[i] === 2 ? "#9e9e9e" : "#2e9e3a"}"/>`;
  }
  const wi = P.worst_index;
  svg.innerHTML = `${g}
    <path d="${terr}" fill="#8a6a45" opacity=".9"/>${bars}
    <path d="${path(up)}" stroke="#2ecc71" fill="none" stroke-dasharray="6 4"/>
    <path d="${path(lo)}" stroke="#2ecc71" fill="none" stroke-dasharray="6 4"/>
    <path d="${path(l60)}" stroke="#e74c3c" fill="none" stroke-dasharray="2 3"/>
    <path d="${path(P.los)}" stroke="${STATUS_COLOR[res.status]}" stroke-width="2" fill="none"/>
    <circle cx="${xs(P.d_km[wi])}" cy="${ys(P.eff[wi])}" r="5" fill="none" stroke="#ff4040" stroke-width="2"/>
    <text x="${ml}" y="14" fill="#ddd" font-size="12">Profile · ${res.f_ghz} GHz · k=${(+res.k).toFixed(2)}</text>
    <text x="${W - mr}" y="${H - 10}" fill="#9aa" font-size="11" text-anchor="end">km</text>
    <text x="6" y="${mt + 4}" fill="#9aa" font-size="11">m</text>
    <text x="${W - mr}" y="14" fill="#9aa" font-size="11" text-anchor="end">— LOS  - - 1st Fresnel  ··· 60% F1  ○ critical point  <tspan fill="#2e9e3a">■</tspan> vegetation  <tspan fill="#9e9e9e">■</tspan> building</text>`;
}

// ------------------------------------------------------------------ liste / editor
function renderList() {
  const ul = $("linkList");
  ul.innerHTML = "";
  const item = (l) => {
    const li = document.createElement("li");
    li.className = (l.id === S.sel ? "sel " : "") + (l.grup ? "sub" : "");
    const names = l.urunler.map((s) => prodLabel(s.urun_id)).filter(Boolean);
    const sub = prodLabel(slotOf(l).urun_id) || names[0] || "no product selected";
    li.innerHTML = `<span class="dot" style="background:${esc(l.renk)}"></span><span class="nm" title="${esc(names.join("\n"))}">${esc(l.ad)}<br><small class="note">${esc(sub)}${names.length > 1 ? ` (+${names.length - 1} more)` : ""}</small></span>${badge(activeRes(l)?.status)}`;
    li.onclick = () => selectLink(l.id);
    ul.appendChild(li);
  };
  S.project.links.filter((l) => !l.grup).forEach(item);
  for (const g of S.project.gruplar) {
    const ms = members(g.id);
    const li = document.createElement("li");
    li.className = "grp";
    li.innerHTML = `<span class="nm"><b>${esc(g.ad)}</b> <small class="note">${ms.length} transmitter${ms.length === 1 ? "" : "s"} → one receiver</small></span><button title="Add a transmitter to this receiver">+ Transmitter</button>`;
    li.querySelector("button").onclick = () => addTx(g.id);
    ul.appendChild(li);
    ms.forEach(item);
  }
}

function buildParamGrid() {
  for (const [k, lab] of PARAMS) {
    const l = document.createElement("label"); l.textContent = lab;
    const i = document.createElement("input"); i.id = "p_" + k;
    const own = PRODUCT_KEYS.includes(k);
    i.oninput = () => {
      const link = cur(); if (!link) return;
      const targets = link.grup && HUB_KEYS.includes(k) ? members(link.grup) : [link];
      targets.forEach((t) => { (own ? t.urunler[link.aktif].params : t.params)[k] = i.value; });
      i.classList.toggle("miss", i.value === "");
      if (k === "sens_dbm") sensHint();
      requeue(targets); autosave();
    };
    if (k === "sens_dbm") i.onchange = () => {
      const v = num(i.value);
      if (v > 0) { i.value = -v; i.oninput(); setMsg(`Rx sensitivity must be negative: used -${v} dBm instead of +${v}.`, true); }
    };
    $(own ? "paramGrid" : "commonGrid").append(l, i);
  }
}
function sensHint() {
  const v = num($("p_sens_dbm").value);
  $("sensNote").textContent = v === null ? "" : v > 0 ? "Sensitivity is a negative value (e.g. -80); it is changed to negative when you leave the field."
    : v > -30 ? `An Rx sensitivity of ${v} dBm is unusual; radio links are normally between -50 and -100 dBm.` : "";
}
function fillParams(link) {
  for (const [k] of PARAMS) {
    const i = $("p_" + k);
    const v = (PRODUCT_KEYS.includes(k) ? slotOf(link).params : link.params)[k];
    i.value = v === null || v === undefined ? "" : v;
    i.classList.toggle("miss", i.value === "");
  }
  $("slotParamTitle").textContent = `Radio parameters – Product ${link.aktif + 1}`;
  sensHint();
}
function fillCoords(link) {
  for (const w of ["tx", "rx"]) {
    $(w + "Lat").value = link[w] ? link[w].lat.toFixed(6) : ""; $(w + "Lon").value = link[w] ? link[w].lon.toFixed(6) : "";
    $(w + "H").value = link.params[`h_${w}_agl`] ?? ""; $(w + "Ref").value = link[`h_${w}_ref`];
  }
}

// ---- konum ve anten yuksekligi (grupta alici ortak)
function setPoint(link, which, p) {
  const ls = affected(link, which);
  ls.forEach((l) => { l[which] = { ...p }; });
  ls.forEach(drawLink);
  if (cur() && ls.includes(cur())) fillCoords(cur());
}
function setHeight(link, which, value) {
  const ls = affected(link, which);
  ls.forEach((l) => { l.params[`h_${which}_agl`] = value; drawLink(l); });
  heightChanged(ls);
}
function heightChanged(ls) {
  if (cur() && ls.includes(cur())) fillCoords(cur());
  fillAnt(); requeue(ls); autosave();
}
async function setHeightRef(link, which, ref) {
  const key = `h_${which}_agl`, rk = `h_${which}_ref`;
  if (link[rk] === ref) return;
  try {
    if (!link[which]) throw new Error("Place the position first; the ground elevation is needed for the conversion.");
    // Referans degisince anten ayni yerde kalsin: deger zemin yuksekligiyle cevrilir
    const r = await call("elevation", link[which].lat, link[which].lon);
    if (r.error) throw new Error("Could not get the ground elevation: " + r.error);
    const h = num(link.params[key]) ?? H_DEFAULT[which];
    const v = Math.round((ref === "amsl" ? h + r.elevation : Math.max(0, h - r.elevation)) * 10) / 10;
    const ls = affected(link, which);
    ls.forEach((l) => { l[rk] = ref; l.params[key] = v; drawLink(l); });
    heightChanged(ls);
  } catch (e) { fail(e); if (cur()) fillCoords(cur()); fillAnt(); }
}
function openAnt(id, which) { S.ant = { id, which }; $("antBox").classList.remove("hidden"); fillAnt(); }
function closeAnt() { S.ant = null; $("antBox").classList.add("hidden"); }
function fillAnt() {
  if (!S.ant) return;
  const link = byId(S.ant.id), w = S.ant.which;
  if (!link || !link[w]) return closeAnt();
  const g = w === "rx" ? groupOf(link) : null, amsl = link[`h_${w}_ref`] === "amsl", v = link.params[`h_${w}_agl`];
  $("antTitle").textContent = `${g ? g.ad : link.ad} · ${w === "tx" ? "Transmitter" : g ? "Shared receiver" : "Receiver"}`;
  if (document.activeElement !== $("antH")) $("antH").value = v ?? "";
  $("antRef").value = amsl ? "amsl" : "agl";
  $("antRange").classList.toggle("hidden", amsl);
  $("antRange").value = num(v) ?? 0;
  const r = activeRes(link);
  $("antInfo").textContent = r ? `Ground ${r[w + "_ground"].toFixed(0)} m · above ground ${r[`h_${w}_agl`].toFixed(1)} m · above sea level ${r[w + "_abs"].toFixed(0)} m`
    : "The ground elevation appears after a link analysis.";
}

async function selectLink(id) {
  S.sel = id;
  const link = cur();
  $("editor").classList.toggle("hidden", !link);
  renderList();
  if (S.ant && (!link || !affected(byId(S.ant.id) || {}, S.ant.which).includes(link))) closeAnt();
  if (!link) { $("result").textContent = 'Select a link and click "Link analysis".'; drawProfile(null); return; }
  const g = groupOf(link);
  $("grpBox").classList.toggle("hidden", !g);
  if (g) $("grpName").value = g.ad;
  $("lnName").value = link.ad; $("lnColor").value = link.renk;
  $("symTx").innerHTML = `<img src="${symbolSvg("tx", link.renk)}">`;
  $("symRx").innerHTML = `<img src="${symbolSvg("rx", g ? "#ffffff" : link.renk)}">`;
  fillParams(link); fillCoords(link);
  $("covR").value = link.cov?.r ?? 20; $("covAz").value = link.cov?.az ?? 72; $("covN").value = link.cov?.n ?? 100;
  await renderSlots(link);
  if (cur() === link) showResult(link);
}

// ---- urun bolmeleri
async function loadOptions(pid, force) {
  if (!S.opts[pid] || force) S.opts[pid] = await call("options", pid);
  return S.opts[pid];
}
async function classProducts(sinif) {
  S.byClass = S.byClass || {};
  return S.byClass[sinif || ""] || (S.byClass[sinif || ""] = await call("products", sinif || null));
}
async function renderSlots(link) {
  const lists = [];
  for (const s of link.urunler) {
    lists.push(await classProducts(s.sinif));
    if (s.urun_id) await loadOptions(s.urun_id);
  }
  if (cur() !== link) return; // bu arada baska link secildi
  const box = $("slots");
  box.innerHTML = link.urunler.map((s, i) => {
    let list = lists[i];
    if (s.urun_id && !list.some((p) => p.id === s.urun_id)) list = [...S.products.filter((p) => p.id === s.urun_id), ...list];
    if (link.grup) list = [...list.filter((p) => p.cok_nokta), ...list.filter((p) => !p.cok_nokta)];
    const opts = S.opts[s.urun_id] || [];
    const o = opts.find((x) => x.id === s.secenek_id);
    const miss = o ? PRODUCT_KEYS.filter((k) => o[k] === null || o[k] === undefined).map((k) => PARAMS.find((p) => p[0] === k)[1]) : [];
    const sel = (a, b) => (a === b ? " selected" : "");
    return `<div class="slot ${i === link.aktif ? "on" : ""}" data-i="${i}">
      <div class="hd"><input type="radio" name="slotSel" ${i === link.aktif ? "checked" : ""} title="Use this product on the map and for coverage"><b>Product ${i + 1}</b>
        ${i === link.aktif ? '<small class="note">shown on the map</small>' : ""}<span class="spacer"></span><span class="res"></span>${s.urun_id ? '<button class="clr" title="Clear this slot">×</button>' : ""}</div>
      <div class="row"><select class="cls" title="Capacity class">${["", "350M", "2.5G"].map((c) => `<option value="${c}"${sel(c, s.sinif || "")}>${c || "All"}</option>`).join("")}</select>
        <select class="prd grow"><option value="">— choose a product —</option>${list.map((p) => `<option value="${p.id}"${sel(p.id, s.urun_id)}>${p.cok_nokta ? "⁂ " : ""}${esc(p.label)}</option>`).join("")}</select>
        ${s.urun_id ? '<button class="inf" title="Product details">i</button>' : ""}</div>
      ${s.urun_id ? `<div class="row"><select class="opt grow">${o ? "" : '<option value="" selected disabled>— choose an option —</option>'}${optionChoices(opts, o).map((x) => `<option value="${esc(x.id)}"${sel(x.id, s.secenek_id)}>${x.kaynak === "DB" ? "" : "★ "}${esc(x.modulasyon ? x.bant : x.ad)}</option>`).join("")}</select>
        <button class="onew" title="New option">+</button><button class="oedit" title="Edit / copy option">✎</button></div>` : ""}
      ${o?.modulasyon ? modeRow(opts, o) : ""}
      ${s.urun_id && !o ? '<div class="note warn">The options of this product were updated; choose again above to fill in Tx power and Rx sensitivity.</div>' : ""}
      ${o ? `<div class="note">${o.kaynak === "DB" ? "Source: product DB" : "User option"}${o.kapasite_mbps ? ` · ${o.kapasite_mbps} Mbps` : ""}${miss.length ? ` · Not in source, enter by hand: ${esc(miss.join(", "))}` : ""}${miss.includes("Rx sensitivity (dBm)") && o.kaynak === "DB" ? " (not in public manufacturer documents; ask the manufacturer)" : ""}${o.notlar && (o.kaynak !== "DB" || o.modulasyon || o.notlar.startsWith("Rx sensitivity")) ? ` · ${esc(o.notlar)}` : ""}</div>` : ""}
    </div>`;
  }).join("") + `<div class="note">⁂ the manufacturer's source states multipoint (PMP) support</div>`;
  box.querySelectorAll(".slot").forEach((el) => {
    const i = +el.dataset.i, on = (q, ev, fn) => { const e = el.querySelector(q); if (e) e[ev] = (x) => { x.stopPropagation(); Promise.resolve(fn(e)).catch(fail); }; };
    on(".hd", "onclick", () => setActiveSlot(link, i));
    on(".clr", "onclick", () => setProduct(link, i, null));
    on(".cls", "onchange", (e) => { groupLinks(link).forEach((l) => { l.urunler[i].sinif = e.value; }); autosave(); return renderSlots(link); });
    on(".prd", "onchange", (e) => setProduct(link, i, e.value ? parseInt(e.value, 10) : null));
    on(".opt", "onchange", (e) => { applyOption(link, i, S.opts[link.urunler[i].urun_id].find((o) => o.id === e.value)); return activate(link, i); });
    const pickMode = (want) => {
      const s = link.urunler[i], opts = S.opts[s.urun_id];
      applyOption(link, i, matchMode(opts, { ...opts.find((o) => o.id === s.secenek_id), ...want }));
      return activate(link, i);
    };
    on(".mkan", "onchange", (e) => pickMode({ kanal_mhz: num(e.value) }));
    on(".mmod", "onchange", (e) => pickMode({ modulasyon: e.value }));
    on(".inf", "onclick", () => showInfo(link.urunler[i].urun_id));
    on(".onew", "onclick", async () => { await activate(link, i); openOptionDialog(true); });
    on(".oedit", "onclick", async () => { await activate(link, i); openOptionDialog(false); });
  });
  renderSlotBadges(link);
}
// Mod tablosu olan urunlerde bant + kanal + modulasyon ayri listelerdir; Tx gucu ve hassasiyet ayni satirdan gelir
function matchMode(opts, w) {
  const band = opts.filter((o) => o.modulasyon && o.bant === w.bant);
  return band.find((o) => o.kanal_mhz === w.kanal_mhz && o.modulasyon === w.modulasyon)
    || band.filter((o) => o.kanal_mhz === w.kanal_mhz).pop() || band[0];
}
// Bant listesi: her bant icin, secili kanal/modulasyonu koruyan tek secenek
function optionChoices(opts, cur) {
  const w = cur?.modulasyon ? cur : opts.find((o) => o.varsayilan) || {};
  const seen = new Set();
  return opts.flatMap((o) => {
    if (!o.modulasyon) return [o];
    if (seen.has(o.bant)) return [];
    seen.add(o.bant);
    return [matchMode(opts, { ...w, bant: o.bant })];
  });
}
function modeRow(opts, o) {
  const band = opts.filter((x) => x.modulasyon && x.bant === o.bant);
  const kan = [...new Set(band.map((x) => x.kanal_mhz))];
  const mods = band.filter((x) => x.kanal_mhz === o.kanal_mhz);
  return `<div class="row">${kan[0] === null ? "" : `<select class="mkan" title="Channel width">${kan.map((k) => `<option value="${k}"${k === o.kanal_mhz ? " selected" : ""}>${k} MHz</option>`).join("")}</select>`}
    <select class="mmod grow" title="Modulation: fills in Tx power and Rx sensitivity together">${mods.map((x) => `<option value="${esc(x.modulasyon)}"${x === o ? " selected" : ""}>${esc(x.modulasyon)} · ${x.sens_dbm} dBm${x.kapasite_mbps ? ` · ${x.kapasite_mbps} Mbps` : ""}</option>`).join("")}</select></div>`;
}
function renderSlotBadges(link) {
  const rs = S.results[link.id]?.urunler || [];
  document.querySelectorAll("#slots .slot").forEach((el) => {
    const u = rs[+el.dataset.i];
    el.querySelector(".res").innerHTML = !u ? "" : u.error ? `<span class="warn" title="${esc(u.error)}">incomplete</span>` : `${u.fade_margin_db.toFixed(1)} dB ${badge(u.status)}`;
  });
}
function groupLinks(link) { return link.grup ? members(link.grup) : [link]; }
// Bolmeyi one al: parametre formu, harita rengi ve kapsama bu urunu kullanir
async function activate(link, i) {
  groupLinks(link).forEach((l) => { l.aktif = i; drawLink(l); });
  fillParams(link); renderList(); autosave();
  await renderSlots(link);
}
async function setActiveSlot(link, i) { await activate(link, i); if (cur() === link) { showResult(link); fillAnt(); } }
async function setProduct(link, i, pid) {
  const opts = pid ? await loadOptions(pid) : [];
  groupLinks(link).forEach((l) => { l.urunler[i].urun_id = pid; });
  applyOption(link, i, opts.find((o) => o.varsayilan) || opts[0]);
  const p = S.products.find((x) => x.id === pid);
  if (p?.menzil_km) { link.cov = { az: 72, n: 100, ...link.cov, r: Math.min(p.menzil_km, 100) }; $("covR").value = link.cov.r; }
  await activate(link, i);
}
function applyOption(link, i, opt) {
  const ls = groupLinks(link);
  ls.forEach((l) => {
    const s = l.urunler[i];
    s.secenek_id = opt ? opt.id : null;
    for (const k of PRODUCT_KEYS) s.params[k] = opt?.[k] ?? "";
  });
  if (i === link.aktif) fillParams(link);
  requeue(ls); autosave();
}

// ---- link / grup olusturma
function emptySlot() { return { sinif: "", urun_id: null, secenek_id: null, params: Object.fromEntries(PRODUCT_KEYS.map((k) => [k, ""])) }; }
function makeLink(ad) {
  const n = S.project.links.length;
  return { id: uid(), ad, renk: PALETTE[n % PALETTE.length], grup: null, aktif: 0, urunler: Array.from({ length: N_SLOTS }, emptySlot),
           params: { ...Object.fromEntries(PARAMS.filter(([k]) => !PRODUCT_KEYS.includes(k)).map(([k, , d]) => [k, d])), h_tx_agl: H_DEFAULT.tx, h_rx_agl: H_DEFAULT.rx },
           h_tx_ref: "agl", h_rx_ref: "agl", tx: null, rx: null };
}
function freeName(prefix, list) { let n = 1; while (list.some((x) => x.ad === `${prefix} ${n}`)) n++; return `${prefix} ${n}`; }
function newLink(type = "ptp") {
  if (S.place) endPlace();
  let link;
  if (type === "ptmp") {
    const g = { id: uid(), ad: freeName("Base", S.project.gruplar) };
    S.project.gruplar.push(g);
    link = makeLink("Transmitter 1"); link.grup = g.id;
  } else link = makeLink(freeName("Link", S.project.links));
  S.project.links.push(link);
  selectLink(link.id).catch(fail);
  startPlace(link, type === "ptmp" ? "rx" : "tx", type);
  autosave();
}
function addTx(gid) {
  if (S.place) endPlace();
  const ms = members(gid), last = ms[ms.length - 1];
  const link = { ...JSON.parse(JSON.stringify(last)), id: uid(), ad: freeName("Transmitter", ms),
                 renk: PALETTE[S.project.links.length % PALETTE.length], tx: null };
  if (link.h_tx_ref === "amsl") { link.h_tx_ref = "agl"; link.params.h_tx_agl = H_DEFAULT.tx; } // baska noktanin mutlak yuksekligi tasinmaz
  S.project.links.push(link);
  selectLink(link.id).catch(fail);
  startPlace(link, link.rx ? "tx" : "rx");
  autosave();
}
function dropLink(link) {
  removeLinkEntities(link.id);
  delete S.results[link.id]; S.auto.delete(link.id);
  call("clear_coverage", link.id).catch(() => {});
  S.project.links = S.project.links.filter((l) => l !== link);
  if (link.grup) {
    const rest = members(link.grup);
    if (!rest.length) S.project.gruplar = S.project.gruplar.filter((g) => g.id !== link.grup);
    rest.forEach(drawLink); // ortak aliciyi yeni ilk uye cizer
  }
  if (S.sel === link.id) selectLink((link.grup && members(link.grup)[0]?.id) || S.project.links[0]?.id || null).catch(fail);
  else renderList();
  autosave();
}
function deleteLink() {
  const link = cur(); if (!link) return;
  if (!confirm(`Delete "${link.ad}"?`)) return;
  if (S.place?.id === link.id) endPlace();
  if (byId(link.id)) dropLink(link);
}

// type: yeni eklenen link icin tur secimi haritada gosterilir (henuz nokta konmadiysa)
function startPlace(link, which, type = null) {
  if (S.draw) cancelDraw();
  S.place = { id: link.id, which, type };
  const g = groupOf(link);
  $("placeText").textContent = which === "tx" ? `${link.ad}: click the TRANSMITTER position` : `${g ? g.ad : link.ad}: click the ${g ? "SHARED RECEIVER (base)" : "RECEIVER"} position`;
  $("typeSeg").classList.toggle("hidden", !type);
  document.querySelectorAll("#typeSeg button").forEach((b) => b.classList.toggle("on", b.dataset.type === type));
  const agl = link[`h_${which}_ref`] !== "amsl";
  $("placeHWrap").classList.toggle("hidden", !agl);
  $("placeH").value = link.params[`h_${which}_agl`];
  $("placeHint").classList.remove("hidden");
  S.viewer.canvas.style.cursor = "crosshair";
}
function endPlace() {
  const link = S.place && byId(S.place.id);
  S.place = null; $("placeHint").classList.add("hidden"); S.viewer.canvas.style.cursor = "";
  // Grupta yerlestirilmeden birakilan fazladan verici silinir
  if (link?.grup && !link.tx && members(link.grup).length > 1) dropLink(link);
}
function switchType(type) {
  const link = S.place && byId(S.place.id);
  if (!link || S.place.type === type) return;
  S.place = null;
  dropLink(link);
  newLink(type);
}
function placeAt(lat, lon) {
  const link = byId(S.place.id), which = S.place.which;
  if (!link) return endPlace();
  setPoint(link, which, { lat, lon });
  afterPlaced(link, which);
}
// Nokta konduktan sonra eksik noktaya, grupta ise siradaki vericiye gecer
function afterPlaced(link, which) {
  const inGroupFlow = link.grup && which === "tx" && S.place?.id === link.id && !S.place.single;
  S.place = null; endPlace(); autosave();
  requeue(affected(link, which), 0);
  if (!link.tx) startPlace(link, "tx");
  else if (!link.rx) startPlace(link, "rx");
  else if (inGroupFlow) addTx(link.grup);
  else openAnt(link.id, which);
}

// ------------------------------------------------------------------ secenek / bilgi diyaloglari
let optEditing = null;
function openOptionDialog(copy) {
  const link = cur(), s = link && slotOf(link);
  if (!s?.urun_id) return setMsg("Choose a product first.", true);
  const base = (S.opts[s.urun_id] || []).find((o) => o.id === s.secenek_id) || {};
  const isUser = base.kaynak === "Kullanici" && !copy;
  optEditing = { ...base, urun_id: s.urun_id, id: isUser ? base.id : null };
  if (!isUser) optEditing.ad = (base.ad ? base.ad + " (copy)" : "New option");
  // Formdaki mevcut parametreleri de al (kullanici duzenlemis olabilir)
  for (const k of PRODUCT_KEYS) if (s.params[k] !== "" && s.params[k] !== undefined) optEditing[k] = s.params[k];
  $("optTitle").textContent = isUser ? "Edit option" : "New option (user)";
  $("optDelete").classList.toggle("hidden", !isUser);
  $("optGrid").innerHTML = OPTION_FIELDS.map(([k, lab]) =>
    `<label>${lab}</label><input id="o_${k}" value="${esc(optEditing[k] ?? "")}">`).join("");
  $("dlgOption").showModal();
}
async function saveOption() {
  const link = cur(), i = link.aktif;
  const o = { ...optEditing };
  for (const [k] of OPTION_FIELDS) o[k] = $("o_" + k).value;
  try {
    const id = await call("save_option", o);
    const opts = await loadOptions(o.urun_id, true);
    applyOption(link, i, opts.find((x) => x.id === id));
    await renderSlots(link);
  } catch (e) { fail(e); }
}
async function deleteOption() {
  const link = cur(), i = link.aktif;
  if (!optEditing?.id || !confirm("Delete this option?")) return;
  await call("delete_option", optEditing.id);
  $("dlgOption").close();
  const opts = await loadOptions(optEditing.urun_id, true);
  applyOption(link, i, opts.find((o) => o.varsayilan) || opts[0]); await renderSlots(link);
}
async function showInfo(pid) {
  const info = await call("product_info", pid);
  $("infoTitle").textContent = info.label;
  $("infoTable").innerHTML = info.fields.map(([k, v]) => `<tr><td>${esc(k)}</td><td>${esc(v)}</td></tr>`).join("");
  const cell = (v) => `<td>${v === null ? "-" : esc(v)}</td>`;
  $("infoModes").innerHTML = info.modlar.length ? `<h4>Tx power and Rx sensitivity by modulation</h4>
    <table><tr>${["Band", "Channel (MHz)", "Modulation", "Tx (dBm)", "Rx sensitivity (dBm)", "Min capacity (Mbps)", "Max capacity (Mbps)"].map((h) => `<th>${h}</th>`).join("")}</tr>
    ${info.modlar.map((r) => `<tr>${[r[0] ?? "all bands", ...r.slice(1)].map(cell).join("")}</tr>`).join("")}</table>
    <div class="note">${info.mod_kosul.map(esc).join("<br>")}<br>Source: ${info.mod_kaynak.map(esc).join(" ; ")}</div>` : "";
  $("dlgInfo").showModal();
  $("dlgInfo").scrollTop = 0; // odak Kapat dugmesine gidince tablo sona kaymasin
}

// ------------------------------------------------------------------ ayarlar / proje
function openSettings() {
  const s = S.cfg.settings;
  $("sKey").value = s.google_api_key || ""; $("sImagery").value = s.imagery || "esri";
  $("sTerrain").value = s.terrain || "none"; $("sIon").value = s.ion_token || "";
  $("sElev").value = s.elevation_source; $("sOtd").value = s.opentopodata_url || "";
  $("sDem").value = s.local_dem_folder || ""; $("sDb").value = s.db_path || "";
  $("dlgSettings").showModal();
}
async function saveSettings() {
  const s = { google_api_key: $("sKey").value.trim(), imagery: $("sImagery").value, terrain: $("sTerrain").value,
              ion_token: $("sIon").value.trim(), elevation_source: $("sElev").value, opentopodata_url: $("sOtd").value.trim(),
              local_dem_folder: $("sDem").value.trim(), db_path: $("sDb").value.trim() };
  await call("save_settings", s);
  await call("autosave", S.project);
  location.reload();
}
async function saveText(name, text, kind, mime) {
  const p = await call("save_text_file", name, text, kind);
  if (p === null) { // tarayici modu: indir
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], { type: mime }));
    a.download = name; a.click();
    setMsg(name + " downloaded.");
  } else if (p) setMsg("Saved: " + p);
}
async function openProject() {
  let text = S.cfg.desktop ? await call("open_text_file") : await new Promise((res) => {
    const i = document.createElement("input"); i.type = "file"; i.accept = ".json";
    i.onchange = () => i.files[0] ? i.files[0].text().then(res) : res(null); i.click();
  });
  if (!text) return;
  try { loadProject(JSON.parse(text)); autosave(); } catch (e) { fail(e); }
}
// v3 ve oncesi projelerde linkin tek urunu vardi; ilk urun bolmesine tasinir
function migrateLink(old) {
  const { sinif, urun_id, secenek_id, status, ...l } = old;
  if (!l.urunler) {
    const s = { ...emptySlot(), sinif: sinif || "", urun_id: urun_id ?? null, secenek_id: secenek_id ?? null };
    l.params = { ...l.params };
    for (const k of PRODUCT_KEYS) { s.params[k] = l.params[k] ?? ""; delete l.params[k]; }
    l.urunler = [s];
  }
  while (l.urunler.length < N_SLOTS) l.urunler.push(emptySlot());
  for (const s of l.urunler) { const v = num(s.params.sens_dbm); if (v > 0) s.params.sens_dbm = -v; }
  return { grup: null, aktif: 0, h_tx_ref: "agl", h_rx_ref: "agl", ...l };
}
function loadProject(p) {
  Object.keys(S.ents).forEach(removeLinkEntities);
  Object.keys(S.shapeEnts).forEach(removeShapeEntities);
  if (S.place) { S.place = null; endPlace(); }
  closeAnt();
  S.results = {}; S.auto.clear();
  const links = ((p && p.links) || []).map(migrateLink);
  const gruplar = (p && p.gruplar) || [];
  for (const l of links) if (l.grup && !gruplar.some((g) => g.id === l.grup)) gruplar.push({ id: l.grup, ad: "Base" });
  S.project = { version: 4, links, gruplar: gruplar.filter((g) => links.some((l) => l.grup === g.id)), shapes: (p && p.shapes) || [] };
  for (const l of links) drawLink(l);
  for (const sh of S.project.shapes) drawShape(sh);
  S.shapeSel = null; renderShapes();
  S.sel = S.project.links[0]?.id || null;
  renderList(); selectLink(S.sel);
}

// ------------------------------------------------------------------ olaylar
function bindUi() {
  buildParamGrid();
  document.querySelectorAll("#modeSeg button").forEach((b) => (b.onclick = () => setMode(b.dataset.mode)));
  $("elevLayer").onchange = applyElevLayer; $("contourStep").onchange = applyElevLayer;
  $("exaggerate").onchange = () => { S.viewer.scene.verticalExaggeration = $("exaggerate").checked ? 2 : 1; };
  $("btnNewLink").onclick = () => newLink("ptp");
  document.querySelectorAll("#typeSeg button").forEach((b) => (b.onclick = () => switchType(b.dataset.type)));
  $("placeEnd").onclick = () => { if (S.draw) cancelDraw(); else endPlace(); };
  $("placeH").oninput = () => { const l = S.place && byId(S.place.id); if (l) setHeight(l, S.place.which, $("placeH").value); };
  $("btnAddTx").onclick = () => cur()?.grup && addTx(cur().grup);
  $("grpName").oninput = () => { const g = groupOf(cur()); if (!g) return; g.ad = $("grpName").value; members(g.id).forEach(drawLink); renderList(); fillAnt(); autosave(); };
  for (const w of ["tx", "rx"]) {
    $(w + "H").onchange = () => cur() && setHeight(cur(), w, $(w + "H").value);
    $(w + "Ref").onchange = () => cur() && setHeightRef(cur(), w, $(w + "Ref").value);
  }
  const antSet = (v) => { const l = S.ant && byId(S.ant.id); if (l) setHeight(l, S.ant.which, v); };
  const antStep = (d) => { $("antH").value = Math.round(((num($("antH").value) ?? 0) + d) * 10) / 10; if (num($("antH").value) < 0) $("antH").value = 0; antSet($("antH").value); };
  $("antH").oninput = () => antSet($("antH").value);
  $("antUp").onclick = () => antStep(1); $("antDn").onclick = () => antStep(-1);
  $("antRange").oninput = () => { $("antH").value = $("antRange").value; antSet($("antRange").value); };
  $("antRef").onchange = () => { const l = S.ant && byId(S.ant.id); if (l) setHeightRef(l, S.ant.which, $("antRef").value); };
  $("antClose").onclick = closeAnt;
  $("btnDelLink").onclick = deleteLink;
  $("btnAnalyze").onclick = () => cur() && analyze(cur());
  $("btnAnalyzeAll").onclick = analyzeAll;
  $("btnFly").onclick = () => cur() && flyTo(cur());
  for (const w of ["tx", "rx"]) $(w === "tx" ? "btnPlaceTx" : "btnPlaceRx").onclick = () => {
    const l = cur(); if (!l) return;
    if (S.place && S.place.id !== l.id) endPlace();
    startPlace(l, w); S.place.single = !!l[w]; // var olan noktayi tasirken yeni verici akisi baslatilmaz
  };
  $("btnCov").onclick = runCoverage;
  $("btnCovStop").onclick = () => call("cancel");
  $("btnCovClear").onclick = () => { const l = cur(); if (l) { clearCoverage(l.id); call("clear_coverage", l.id); } };
  $("lnName").oninput = () => { const l = cur(); if (!l) return; l.ad = $("lnName").value; drawLink(l); renderList(); autosave(); };
  $("lnColor").oninput = () => { const l = cur(); if (!l) return; l.renk = $("lnColor").value; drawLink(l); renderList(); selectLink(l.id); autosave(); };
  $("optSave").onclick = (e) => { saveOption(); };
  $("optDelete").onclick = deleteOption;
  for (const w of ["tx", "rx"]) {
    $(w + "Lat").onchange = $(w + "Lon").onchange = () => {
      const l = cur(), lat = num($(w + "Lat").value), lon = num($(w + "Lon").value);
      if (!l || lat === null || lon === null) return; // iki deger de girilince yerlestirilir
      if (Math.abs(lat) > 90 || Math.abs(lon) > 180) return setMsg("Invalid coordinates.", true);
      const placing = S.place?.id === l.id && S.place.which === w;
      setPoint(l, w, { lat, lon });
      if (placing) { S.place.single = true; afterPlaced(l, w); } else { requeue(affected(l, w), 0); autosave(); }
    };
  }
  $("btnSettings").onclick = openSettings;
  $("sSave").onclick = (e) => { e.preventDefault(); saveSettings().catch(fail); };
  $("sDemPick").onclick = async () => { const p = await call("pick_folder"); if (p) $("sDem").value = p; };
  $("sDbPick").onclick = async () => { const p = await call("pick_db"); if (p) $("sDb").value = p; };
  $("btnSave").onclick = () => saveText("radio_link_project.json", JSON.stringify(S.project, null, 1), "Project", "application/json").catch(fail);
  $("btnOpen").onclick = () => openProject().catch(fail);
  $("btnKml").onclick = async () => { try { await saveText("radio_links.kml", await call("kml_text", S.project.shapes, S.project.links.map((l) => l.id), Object.fromEntries(S.project.links.map((l) => [l.id, l.aktif]))), "KML", "application/vnd.google-earth.kml+xml"); } catch (e) { fail(e); } };
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") { if (S.place) endPlace(); if (S.draw) cancelDraw(); }
    if (e.target.tagName === "INPUT" || e.target.tagName === "SELECT") return;
    if (S.draw && S.draw.shape === "serbest") {
      if (e.key === "Enter") finishDraw(false);
      if (e.key === "Backspace") { S.draw.pts.pop(); e.preventDefault(); }
    }
  });
  bindDrawUi();
  window.addEventListener("resize", () => { const l = cur(); if (l) drawProfile(activeRes(l) || S.results[l.id] || null); });
}

// ------------------------------------------------------------------ cizimler (engeller)
function showTab(tab) {
  document.querySelectorAll("#sideTabs button").forEach((b) => b.classList.toggle("on", b.dataset.tab === tab));
  $("tabLinks").classList.toggle("hidden", tab !== "links");
  $("tabDraw").classList.toggle("hidden", tab !== "draw");
}

// Yerel duzlem (metre) <-> enlem/boylam
function toXY(o, p) { return [(p[0] - o[0]) * Math.cos(o[1] * Math.PI / 180) * 111320, (p[1] - o[1]) * 110540]; }
function fromXY(o, x, y) { return [o[0] + x / (Math.cos(o[1] * Math.PI / 180) * 111320), o[1] + y / 110540]; }

function shapeCoords(shape, pts, hover) {
  if (!pts.length) return [];
  const a = pts[0], b = pts[1] || hover;
  if (shape === "serbest") return hover ? [...pts, hover] : [...pts];
  if (!b) return [a];
  if (shape === "dikdortgen") return [a, [b[0], a[1]], b, [a[0], b[1]]];
  const [dx, dy] = toXY(a, b);
  if (shape === "kare") {
    const s = Math.max(Math.abs(dx), Math.abs(dy));
    return [[-s, -s], [s, -s], [s, s], [-s, s]].map(([x, y]) => fromXY(a, x, y));
  }
  // altigen: merkez a, ilk kose b
  const r = Math.hypot(dx, dy), t0 = Math.atan2(dy, dx);
  return [0, 1, 2, 3, 4, 5].map((k) => fromXY(a, r * Math.cos(t0 + k * Math.PI / 3), r * Math.sin(t0 + k * Math.PI / 3)));
}

function startDraw(shape) {
  cancelDraw();
  if (S.place) endPlace();
  S.draw = { shape, pts: [], hover: null };
  document.querySelectorAll("#drawTools button").forEach((b) => b.classList.toggle("on", b.dataset.shape === shape));
  $("typeSeg").classList.add("hidden"); $("placeHWrap").classList.add("hidden");
  $("placeText").textContent = `Drawing ${$("dType").value === "bina" ? "building" : "vegetation"} (${SHAPE_NAMES[shape]}): click the map`;
  $("placeHint").classList.remove("hidden");
  S.viewer.canvas.style.cursor = "crosshair";
  const ring = () => {
    const c = shapeCoords(S.draw?.shape, S.draw?.pts || [], S.draw?.hover);
    if (c.length < 2) return [];
    return C.Cartesian3.fromDegreesArray([...c, c[0]].flat());
  };
  S.draw.preview = S.viewer.entities.add({
    polyline: { positions: new C.CallbackProperty(ring, false), width: 2, clampToGround: true,
                material: new C.PolylineDashMaterialProperty({ color: C.Color.WHITE, dashLength: 10 }) },
  });
}
function cancelDraw() {
  if (!S.draw) return;
  if (S.draw.preview) S.viewer.entities.remove(S.draw.preview);
  S.draw = null;
  document.querySelectorAll("#drawTools button").forEach((b) => b.classList.remove("on"));
  $("placeHint").classList.add("hidden");
  S.viewer.canvas.style.cursor = "";
}
function drawClick(lat, lon) {
  const d = S.draw, p = [lon, lat];
  if (d.shape === "serbest") { d.pts.push(p); return; }
  d.pts.push(p);
  if (d.pts.length >= 2) finishDraw(false);
}
function finishDraw(fromDbl) {
  const d = S.draw; if (!d) return;
  if (d.shape === "serbest" && fromDbl && d.pts.length > 1) {
    // cift tiklama iki tek tiklama da uretir: son tekrarlanan noktayi at
    const [a, b] = d.pts.slice(-2);
    if (Math.abs(a[0] - b[0]) < 1e-6 && Math.abs(a[1] - b[1]) < 1e-6) d.pts.pop();
  }
  const coords = shapeCoords(d.shape, d.pts, null);
  cancelDraw();
  if (coords.length < 3) { setMsg("A drawing needs at least 3 corners.", true); return; }
  const tip = $("dType").value;
  const n = S.project.shapes.filter((x) => x.tip === tip).length + 1;
  const sh = { id: uid(), ad: `${tip === "bina" ? "Building" : "Vegetation"} ${n}`, tip, sekil: d.shape, coords,
               yukseklik: num($("dH").value) ?? 10, cizgi_kalinlik: 3, dolgu: true, analiz: true, ...SHAPE_DEFAULTS[tip] };
  S.project.shapes.push(sh);
  drawShape(sh); renderShapes(); selectShape(sh.id);
  shapesChanged();
}

function removeShapeEntities(id) {
  (S.shapeEnts[id] || []).forEach((e) => S.viewer.entities.remove(e));
  delete S.shapeEnts[id];
}
function drawShape(sh) {
  removeShapeEntities(sh.id);
  const v = S.viewer, ents = [];
  const hier = new C.PolygonHierarchy(C.Cartesian3.fromDegreesArray(sh.coords.flat()));
  const fill = C.Color.fromCssColorString(sh.dolgu_renk || "#888").withAlpha(+sh.dolgu_opak || 0.4);
  const line = C.Color.fromCssColorString(sh.cizgi_renk || "#fff");
  const sel = sh.id === S.shapeSel;
  const extrude = sh.yukselt && v.scene.mode === C.SceneMode.SCENE3D && num(sh.yukseklik) > 0;
  const poly = extrude
    ? { hierarchy: hier, height: 0, heightReference: C.HeightReference.CLAMP_TO_GROUND,
        extrudedHeight: num(sh.yukseklik), extrudedHeightReference: C.HeightReference.RELATIVE_TO_GROUND,
        material: sh.dolgu ? fill : C.Color.TRANSPARENT, outline: true, outlineColor: line }
    : { hierarchy: hier, material: sh.dolgu ? fill : C.Color.WHITE.withAlpha(0.01), classificationType: C.ClassificationType.BOTH };
  ents.push(v.entities.add({ polygon: poly }));
  ents.push(v.entities.add({
    polyline: { positions: C.Cartesian3.fromDegreesArray([...sh.coords, sh.coords[0]].flat()), clampToGround: true,
                width: (+sh.cizgi_kalinlik || 2) + (sel ? 2 : 0), material: sel ? C.Color.WHITE : line },
  }));
  const cx = sh.coords.reduce((s, p) => s + p[0], 0) / sh.coords.length, cy = sh.coords.reduce((s, p) => s + p[1], 0) / sh.coords.length;
  ents.push(v.entities.add({
    position: C.Cartesian3.fromDegrees(cx, cy),
    label: { text: `${sh.ad} · ${sh.yukseklik} m`, font: "12px Segoe UI, sans-serif", fillColor: C.Color.WHITE,
             outlineColor: C.Color.BLACK, outlineWidth: 3, style: C.LabelStyle.FILL_AND_OUTLINE,
             heightReference: C.HeightReference.CLAMP_TO_GROUND, disableDepthTestDistance: Number.POSITIVE_INFINITY,
             distanceDisplayCondition: new C.DistanceDisplayCondition(0, 25000) },
  }));
  ents.forEach((e) => (e._shape = sh.id));
  S.shapeEnts[sh.id] = ents;
}

function renderShapes() {
  const ul = $("shapeList");
  ul.innerHTML = S.project.shapes.length ? "" : `<li class="note">No drawings yet.</li>`;
  for (const sh of S.project.shapes) {
    const li = document.createElement("li");
    if (sh.id === S.shapeSel) li.className = "sel";
    li.innerHTML = `<span class="sw" style="border-color:${esc(sh.cizgi_renk)};background:${sh.dolgu ? esc(sh.dolgu_renk) : "transparent"}"></span>
      <span class="grow">${esc(sh.ad)} <small class="note">${sh.tip === "bina" ? "building" : "vegetation"} · ${esc(SHAPE_NAMES[sh.sekil] || "")} · ${esc(sh.yukseklik)} m${sh.analiz === false ? " · not in analysis" : ""}</small></span>`;
    li.onclick = () => selectShape(sh.id);
    ul.appendChild(li);
  }
}
const SH_FIELDS = ["ad", "tip", "yukseklik", "cizgi_renk", "cizgi_kalinlik", "dolgu", "dolgu_renk", "dolgu_opak", "yukselt", "analiz"];
function selectShape(id) {
  const prev = S.shapeSel;
  S.shapeSel = id;
  const sh = S.project.shapes.find((x) => x.id === id);
  [prev, id].forEach((x) => { const o = S.project.shapes.find((y) => y.id === x); if (o) drawShape(o); });
  renderShapes();
  $("shapeEd").classList.toggle("hidden", !sh);
  if (!sh) return;
  for (const k of SH_FIELDS) {
    const el = $("sh_" + k);
    if (el.type === "checkbox") el.checked = sh[k] !== false && !!(sh[k] ?? true);
    else el.value = sh[k] ?? "";
  }
  $("sh_yukselt").checked = !!sh.yukselt;
  $("sh_kal_v").textContent = sh.cizgi_kalinlik; $("sh_op_v").textContent = (+sh.dolgu_opak).toFixed(2);
}
let _shT = null;
function shapesChanged() {
  autosave();
  clearTimeout(_shT);
  _shT = setTimeout(() => { requeue(S.project.links, 0); }, 900);
}
function bindDrawUi() {
  document.querySelectorAll("#sideTabs button").forEach((b) => (b.onclick = () => showTab(b.dataset.tab)));
  document.querySelectorAll("#drawTools button").forEach((b) => (b.onclick = () => startDraw(b.dataset.shape)));
  $("dType").onchange = () => { $("dH").value = $("dType").value === "bina" ? 15 : 10; };
  for (const k of SH_FIELDS) {
    const el = $("sh_" + k);
    const ev = el.type === "checkbox" || el.tagName === "SELECT" ? "change" : "input";
    el.addEventListener(ev, () => {
      const sh = S.project.shapes.find((x) => x.id === S.shapeSel); if (!sh) return;
      let val = el.type === "checkbox" ? el.checked : el.value;
      if (["yukseklik", "cizgi_kalinlik", "dolgu_opak"].includes(k)) val = num(val) ?? 0;
      sh[k] = val;
      if (k === "tip") Object.assign(sh, SHAPE_DEFAULTS[val]), selectShape(sh.id);
      $("sh_kal_v").textContent = sh.cizgi_kalinlik; $("sh_op_v").textContent = (+sh.dolgu_opak).toFixed(2);
      drawShape(sh); renderShapes();
      if (["yukseklik", "tip", "analiz"].includes(k)) shapesChanged(); else autosave();
    });
  }
  $("shDel").onclick = () => {
    const sh = S.project.shapes.find((x) => x.id === S.shapeSel); if (!sh || !confirm(`Delete "${sh.ad}"?`)) return;
    removeShapeEntities(sh.id);
    S.project.shapes = S.project.shapes.filter((x) => x.id !== sh.id);
    S.shapeSel = null; $("shapeEd").classList.add("hidden"); renderShapes(); shapesChanged();
  };
  $("shFly").onclick = () => {
    const sh = S.project.shapes.find((x) => x.id === S.shapeSel); if (!sh) return;
    const xs = sh.coords.map((p) => p[0]), ys = sh.coords.map((p) => p[1]), pad = 0.003;
    S.viewer.camera.flyTo({ destination: C.Rectangle.fromDegrees(Math.min(...xs) - pad, Math.min(...ys) - pad, Math.max(...xs) + pad, Math.max(...ys) + pad) });
  };
}

// ------------------------------------------------------------------ baslat
(async function start() {
  try {
    S.cfg = await call("init");
    document.title = `Radio Link Coverage Analysis v${S.cfg.version}`;
    S.products = await call("products", null);
    if (!S.cfg.db_ok) setMsg("Product database not found: choose it in Settings.", true);
    bindUi();
    await initMap();
    loadProject(S.cfg.autosave || { links: [] });
    if (!S.project.links.length) setMsg('To start, add a link with "+ New link".');
    drawProfile(null);
    window.__ready = true;
  } catch (e) { fail(e); }
})();
