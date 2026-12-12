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
  ["f_ghz", "Frekans (GHz)", ""], ["ptx_dbm", "Tx gücü (dBm)", ""],
  ["gtx_dbi", "Tx anten (dBi)", ""], ["grx_dbi", "Rx anten (dBi)", ""],
  ["sens_dbm", "Rx hassasiyet (dBm)", ""], ["misc_loss_db", "Ek kayıp (dB)", 2],
  ["req_fade_margin_db", "Gerekli fade marjı (dB)", 20], ["h_tx_agl", "Tx anten yük. AGL (m)", 20],
  ["h_rx_agl", "Rx anten yük. AGL (m)", 10], ["k_factor", "k faktörü", 1.333],
  ["clutter_m", "Engel/bitki örtüsü (m)", 0],
];
const PRODUCT_KEYS = ["f_ghz", "ptx_dbm", "gtx_dbi", "grx_dbi", "sens_dbm"];
const OPTION_FIELDS = [
  ["ad", "Seçenek adı"], ["f_ghz", "Frekans (GHz)"], ["ptx_dbm", "Tx gücü (dBm)"],
  ["gtx_dbi", "Tx anten (dBi)"], ["grx_dbi", "Rx anten (dBi)"], ["sens_dbm", "Rx hassasiyet (dBm)"],
  ["kapasite_mbps", "Kapasite (Mbps)"], ["kanal_mhz", "Kanal genişliği (MHz)"], ["notlar", "Notlar"],
];
const PALETTE = ["#ffcc00", "#00e5ff", "#ff6ec7", "#7cff4f", "#ff8c1a", "#b388ff", "#ffffff", "#4fc3f7"];
const STATUS_COLOR = { IYI: "#16c60c", MARJINAL: "#ffb900", YOK: "#e81123" };

const S = {
  cfg: null, viewer: null, tileset: null, products: [], opts: {}, project: { version: 2, links: [] },
  sel: null, place: null, drag: null, justDragged: false, ents: {}, cov: {}, results: {},
  draw: null, shapeSel: null, shapeEnts: {},
};
const SHAPE_DEFAULTS = {
  bitki: { cizgi_renk: "#2e7d32", dolgu_renk: "#4caf50", dolgu_opak: 0.35, yukselt: false },
  bina: { cizgi_renk: "#ff5252", dolgu_renk: "#9e9e9e", dolgu_opak: 0.6, yukselt: true },
};
const SHAPE_NAMES = { serbest: "Serbest", kare: "Kare", dikdortgen: "Dikdörtgen", altigen: "Altıgen" };

function setMsg(t, err) { const m = $("stMsg"); m.textContent = t || ""; m.style.color = err ? "#ff6b6b" : ""; }
function fail(e) { console.error(e); setMsg("Hata: " + (e.message || e), true); }
function uid() { return "L" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6); }
function num(v) { if (v === null || v === undefined || v === "") return null; const n = parseFloat(String(v).replace(",", ".")); return isNaN(n) ? null : n; }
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
      setMsg("Seçilen harita arazisi için anahtar/token eksik; düz küre kullanılıyor.", true);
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
    const p = scene.pick(e.position);
    if (p && p.id && p.id._rl) {
      S.drag = p.id._rl;
      scene.screenSpaceCameraController.enableInputs = false;
      selectLink(S.drag.id);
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
        const link = S.project.links.find((l) => l.id === S.drag.id);
        if (link) { link[S.drag.which] = { lat: C.Math.toDegrees(g.latitude), lon: C.Math.toDegrees(g.longitude) }; drawLink(link); fillCoords(link); }
      }
    }
  }, C.ScreenSpaceEventType.MOUSE_MOVE);
  h.setInputAction(() => {
    if (S.drag) {
      const id = S.drag.id;
      S.drag = null; S.justDragged = true;
      scene.screenSpaceCameraController.enableInputs = true;
      const link = S.project.links.find((l) => l.id === id);
      autosave();
      if (link && S.results[id]) analyze(link);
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
    $("stDem").textContent = "DEM sorgulanıyor…";
    call("elevation", lat, lon).then((r) => {
      $("stDem").textContent = r.error ? "DEM: " + r.error
        : `Tıklanan nokta ${lat.toFixed(5)}, ${lon.toFixed(5)} · DEM yüksekliği ${r.elevation.toFixed(1)} m (${r.source})`;
    }).catch(fail);
  }, C.ScreenSpaceEventType.LEFT_CLICK);

  // imlec okumasi (kare basina bir kez)
  scene.postRender.addEventListener(() => {
    if (!pending) return;
    const pos = pending; pending = null;
    const c = pickGround(pos);
    if (!c) { $("stCursor").textContent = "İmleç: -"; return; }
    const g = C.Cartographic.fromCartesian(c);
    let hTxt = "harita arazisi yok";
    if (hasTerrain()) {
      const hh = S.tileset && S.tileset.show ? g.height : scene.globe.getHeight(g);
      if (hh !== undefined) hTxt = `harita yüksekliği ${(hh / (scene.verticalExaggeration || 1)).toFixed(0)} m`;
    }
    $("stCursor").textContent = `İmleç: ${C.Math.toDegrees(g.latitude).toFixed(5)}, ${C.Math.toDegrees(g.longitude).toFixed(5)} · ${hTxt}`;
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
  if (mode !== "none" && !hasTerrain()) setMsg("Kontur/renk katmanı için Ayarlar > Harita arazisi seçin (şu an düz küre).", true);
  if (mode !== "none" && S.tileset && S.tileset.show) setMsg("Kontur/renk katmanı Google 3D modelinde görünmez; 2D moda geçin.", true);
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
    const p = link[which];
    if (!p) { if (E[which]) { v.entities.remove(E[which]); E[which] = null; } continue; }
    const pos = C.Cartesian3.fromDegrees(p.lon, p.lat);
    const text = `${link.ad || "Link"} · ${which === "tx" ? "Verici" : "Alıcı"}`;
    if (!E[which]) {
      E[which] = v.entities.add({
        position: pos,
        billboard: { image: symbolSvg(which, link.renk), width: 40, height: 40, verticalOrigin: C.VerticalOrigin.BOTTOM,
                     heightReference: C.HeightReference.CLAMP_TO_GROUND, disableDepthTestDistance: Number.POSITIVE_INFINITY },
        label: { text, font: "13px Segoe UI, sans-serif", fillColor: C.Color.WHITE, outlineColor: C.Color.BLACK, outlineWidth: 3,
                 style: C.LabelStyle.FILL_AND_OUTLINE, verticalOrigin: C.VerticalOrigin.TOP, pixelOffset: new C.Cartesian2(0, 4),
                 heightReference: C.HeightReference.CLAMP_TO_GROUND, disableDepthTestDistance: Number.POSITIVE_INFINITY },
      });
      E[which]._rl = { id: link.id, which };
    } else {
      E[which].position = pos;
      E[which].billboard.image = symbolSvg(which, link.renk);
      E[which].label.text = text;
    }
  }
  // hat
  if (E.line) { v.entities.remove(E.line); E.line = null; }
  if (link.tx && link.rx) {
    const res = S.results[link.id];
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
  S.viewer.scene.requestRender();
}
function removeLinkEntities(id) {
  const E = S.ents[id]; if (!E) return;
  ["tx", "rx", "line"].forEach((k) => E[k] && S.viewer.entities.remove(E[k]));
  delete S.ents[id];
  clearCoverage(id);
}
function flyTo(link) {
  const pts = [link.tx, link.rx].filter(Boolean);
  if (!pts.length) return;
  if (pts.length === 1) { S.viewer.camera.flyTo({ destination: C.Cartesian3.fromDegrees(pts[0].lon, pts[0].lat, 15000) }); return; }
  const pad = 0.02;
  const r = C.Rectangle.fromDegrees(Math.min(pts[0].lon, pts[1].lon) - pad, Math.min(pts[0].lat, pts[1].lat) - pad,
                                    Math.max(pts[0].lon, pts[1].lon) + pad, Math.max(pts[0].lat, pts[1].lat) + pad);
  S.viewer.camera.flyTo({ destination: r });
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
  if (!link.tx) return setMsg("Önce vericiyi yerleştirin.", true);
  link.cov = { r: $("covR").value, az: $("covAz").value, n: $("covN").value };
  $("btnCov").disabled = true;
  setMsg("Kapsama hesaplanıyor…");
  const timer = setInterval(() => call("progress").then((p) => { $("covProg").value = p.value; }).catch(() => {}), 600);
  try {
    const r = await call("coverage", link, num(link.cov.r), parseInt(link.cov.az, 10), parseInt(link.cov.n, 10), S.project.shapes);
    drawCoverage(link.id, r.cells);
    const s = r.stats;
    setMsg(`${link.ad}: kapsama ${r.cancelled ? "(durduruldu) " : ""}iyi %${s.good.toFixed(0)}, marjinal %${s.marg.toFixed(0)}, yok %${s.bad.toFixed(0)}`);
    $("covProg").value = 1;
  } catch (e) { fail(e); } finally { clearInterval(timer); $("btnCov").disabled = false; autosave(); }
}

// ------------------------------------------------------------------ analiz
async function analyze(link) {
  if (!link.tx || !link.rx) { setMsg("Verici ve alıcıyı yerleştirin.", true); return null; }
  setMsg(`${link.ad}: profil alınıyor…`);
  try {
    const res = await call("analyze", link, S.project.shapes);
    S.results[link.id] = res;
    link.status = res.status;
    drawLink(link);
    renderList();
    if (S.sel === link.id) showResult(link);
    setMsg(`${link.ad}: ${res.status}, fade marjı ${res.fade_margin_db.toFixed(1)} dB`);
    if ($("elevLayer").value !== "none") applyElevLayer();
    autosave();
    return res;
  } catch (e) { fail(e); return null; }
}
async function analyzeAll() {
  for (const l of S.project.links) if (l.tx && l.rx) await analyze(l);
}

function showResult(link) {
  const res = S.results[link.id];
  if (!res) { $("result").textContent = 'Bu link henüz analiz edilmedi.'; drawProfile(null); return; }
  const opt = (S.opts[link.urun_id] || []).find((o) => o.id === link.secenek_id);
  const prod = S.products.find((p) => p.id === link.urun_id);
  $("result").textContent =
`${link.ad}  →  ${res.status}
Ürün: ${prod ? prod.label : "-"}
Seçenek: ${opt ? opt.ad : "-"}
Kapasite (maks): ${opt && opt.kapasite_mbps ? opt.kapasite_mbps + " Mbps" : "(kaynakta yok)"}
Yükseklik kaynağı: ${res.source}
Mesafe: ${res.distance_km.toFixed(2)} km
Görüş hattı (LOS): ${res.los_clear ? "AÇIK" : "KAPALI"}
Min F1 açıklığı: %${res.clearance_pct === null ? "-" : res.clearance_pct.toFixed(0)} (kriter ≥ %60) @ ${res.worst_km.toFixed(2)} km
FSPL ${res.fspl_db.toFixed(1)} dB · kırınım ${res.diffraction_db.toFixed(1)} dB · ek ${res.misc_db.toFixed(1)} dB
EIRP ${res.eirp_dbm.toFixed(1)} dBm
RSL ${res.rsl_dbm.toFixed(1)} dBm (hassasiyet ${res.sens_dbm} dBm)
Fade marjı ${res.fade_margin_db.toFixed(1)} dB (gerekli ${res.req_fm_db})
Zemin: Tx ${res.tx_ground.toFixed(0)} m, Rx ${res.rx_ground.toFixed(0)} m
Engel (çizim) üzerindeki profil noktası: ${res.obstacle_points}`;
  drawProfile(res);
}

function drawProfile(res) {
  const svg = $("profile");
  const W = svg.clientWidth || 800, H = svg.clientHeight || 230;
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  if (!res) { svg.innerHTML = `<text x="20" y="30" fill="#888">Arazi profili burada görünecek</text>`; return; }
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
    <text x="${ml}" y="14" fill="#ddd" font-size="12">Arazi profili · f=${res.f_ghz} GHz · k=${(+res.k).toFixed(2)}</text>
    <text x="${W - mr}" y="${H - 10}" fill="#9aa" font-size="11" text-anchor="end">km</text>
    <text x="6" y="${mt + 4}" fill="#9aa" font-size="11">m</text>
    <text x="${W - mr}" y="14" fill="#9aa" font-size="11" text-anchor="end">— LOS  - - 1. Fresnel  ··· %60 F1  ○ en kritik nokta  <tspan fill="#2e9e3a">■</tspan> bitki  <tspan fill="#9e9e9e">■</tspan> bina</text>`;
}

// ------------------------------------------------------------------ liste / editor
function renderList() {
  const ul = $("linkList");
  ul.innerHTML = "";
  for (const l of S.project.links) {
    const li = document.createElement("li");
    if (l.id === S.sel) li.className = "sel";
    const prod = S.products.find((p) => p.id === l.urun_id);
    li.innerHTML = `<span class="dot" style="background:${esc(l.renk)}"></span><span class="nm" title="${esc(prod ? prod.label : "")}">${esc(l.ad)}<br><small class="note">${esc(prod ? prod.label : "ürün seçilmedi")}</small></span>${l.status ? `<span class="badge ${l.status}">${l.status}</span>` : ""}`;
    li.onclick = () => selectLink(l.id);
    ul.appendChild(li);
  }
}

function buildParamGrid() {
  const g = $("paramGrid");
  g.innerHTML = "";
  for (const [k, lab] of PARAMS) {
    const l = document.createElement("label"); l.textContent = lab;
    const i = document.createElement("input"); i.id = "p_" + k;
    i.oninput = () => { const link = cur(); if (!link) return; link.params[k] = i.value; i.classList.toggle("miss", i.value === ""); autosave(); };
    g.append(l, i);
  }
}
function fillParams(link) {
  for (const [k] of PARAMS) {
    const i = $("p_" + k);
    const v = link.params[k];
    i.value = v === null || v === undefined ? "" : v;
    i.classList.toggle("miss", i.value === "");
  }
}
function fillCoords(link) {
  $("txLat").value = link.tx ? link.tx.lat.toFixed(6) : ""; $("txLon").value = link.tx ? link.tx.lon.toFixed(6) : "";
  $("rxLat").value = link.rx ? link.rx.lat.toFixed(6) : ""; $("rxLon").value = link.rx ? link.rx.lon.toFixed(6) : "";
}

async function selectLink(id) {
  S.sel = id;
  const link = cur();
  $("editor").classList.toggle("hidden", !link);
  renderList();
  if (!link) return;
  $("lnName").value = link.ad; $("lnColor").value = link.renk;
  $("lnClass").value = link.sinif || "";
  $("symTx").innerHTML = `<img src="${symbolSvg("tx", link.renk)}">`;
  $("symRx").innerHTML = `<img src="${symbolSvg("rx", link.renk)}">`;
  await fillProducts(link);
  fillParams(link); fillCoords(link);
  $("covR").value = link.cov?.r ?? 20; $("covAz").value = link.cov?.az ?? 72; $("covN").value = link.cov?.n ?? 100;
  showResult(link);
}

async function fillProducts(link) {
  const list = await call("products", link.sinif || null);
  const sel = $("lnProduct");
  sel.innerHTML = `<option value="">— ürün seçin —</option>` + list.map((p) => `<option value="${p.id}">${esc(p.label)}</option>`).join("");
  sel.value = link.urun_id ?? "";
  await fillOptions(link);
}
async function loadOptions(pid, force) {
  if (!S.opts[pid] || force) S.opts[pid] = await call("options", pid);
  return S.opts[pid];
}
async function fillOptions(link) {
  const sel = $("lnOption");
  if (!link.urun_id) { sel.innerHTML = ""; $("optNote").textContent = ""; return; }
  const opts = await loadOptions(link.urun_id);
  sel.innerHTML = opts.map((o) => `<option value="${o.id}">${o.kaynak === "DB" ? "" : "★ "}${esc(o.ad)}</option>`).join("");
  sel.value = link.secenek_id || "";
  showOptNote(link);
}
function showOptNote(link) {
  const o = (S.opts[link.urun_id] || []).find((x) => x.id === link.secenek_id);
  if (!o) { $("optNote").textContent = ""; return; }
  const miss = PRODUCT_KEYS.filter((k) => o[k] === null || o[k] === undefined);
  $("optNote").textContent = `${o.kaynak === "DB" ? "Kaynak: ürün DB" : "Kullanıcı seçeneği"}` +
    (o.kapasite_mbps ? ` · kapasite ${o.kapasite_mbps} Mbps` : "") +
    (miss.length ? ` · Kaynakta yok, elle girin: ${miss.join(", ")}` : "") + (o.notlar && o.kaynak !== "DB" ? ` · ${o.notlar}` : "");
}
function applyOption(link, opt) {
  link.secenek_id = opt ? opt.id : null;
  if (opt) for (const k of PRODUCT_KEYS) link.params[k] = opt[k] === null || opt[k] === undefined ? "" : opt[k];
  fillParams(link); showOptNote(link); autosave();
}

function newLink() {
  const n = S.project.links.length;
  const link = { id: uid(), ad: `Link ${n + 1}`, renk: PALETTE[n % PALETTE.length], sinif: "", urun_id: null, secenek_id: null,
                 params: Object.fromEntries(PARAMS.map(([k, , d]) => [k, d])), tx: null, rx: null, status: null };
  S.project.links.push(link);
  selectLink(link.id);
  startPlace(link, "tx");
  autosave();
}
function deleteLink() {
  const link = cur(); if (!link) return;
  if (!confirm(`"${link.ad}" silinsin mi?`)) return;
  removeLinkEntities(link.id);
  delete S.results[link.id];
  call("clear_coverage", link.id).catch(() => {});
  S.project.links = S.project.links.filter((l) => l.id !== link.id);
  S.sel = S.project.links[0]?.id || null;
  selectLink(S.sel); autosave();
}

function startPlace(link, which) {
  if (S.draw) cancelDraw();
  S.place = { id: link.id, which };
  $("placeHint").textContent = `${link.ad}: ${which === "tx" ? "VERİCİ" : "ALICI"} konumu için haritaya tıklayın (Esc: iptal)`;
  $("placeHint").classList.remove("hidden");
  S.viewer.canvas.style.cursor = "crosshair";
}
function endPlace() { S.place = null; $("placeHint").classList.add("hidden"); S.viewer.canvas.style.cursor = ""; }
function placeAt(lat, lon) {
  const { id, which } = S.place;
  const link = S.project.links.find((l) => l.id === id);
  endPlace();
  if (!link) return;
  link[which] = { lat, lon };
  drawLink(link); fillCoords(link); autosave();
  if (which === "tx" && !link.rx) startPlace(link, "rx");
  else if (S.results[link.id]) analyze(link);
}

// ------------------------------------------------------------------ secenek / bilgi diyaloglari
let optEditing = null;
function openOptionDialog(copy) {
  const link = cur(); if (!link || !link.urun_id) return setMsg("Önce ürün seçin.", true);
  const base = (S.opts[link.urun_id] || []).find((o) => o.id === link.secenek_id) || {};
  const isUser = base.kaynak === "Kullanici" && !copy;
  optEditing = { ...base, urun_id: link.urun_id, id: isUser ? base.id : null };
  if (!isUser) optEditing.ad = (base.ad ? base.ad + " (kopya)" : "Yeni seçenek");
  // Formdaki mevcut parametreleri de al (kullanici duzenlemis olabilir)
  for (const k of PRODUCT_KEYS) if (link.params[k] !== "" && link.params[k] !== undefined) optEditing[k] = link.params[k];
  $("optTitle").textContent = isUser ? "Seçeneği düzenle" : "Yeni seçenek (kullanıcı)";
  $("optDelete").classList.toggle("hidden", !isUser);
  $("optGrid").innerHTML = OPTION_FIELDS.map(([k, lab]) =>
    `<label>${lab}</label><input id="o_${k}" value="${esc(optEditing[k] ?? "")}">`).join("");
  $("dlgOption").showModal();
}
async function saveOption() {
  const link = cur();
  const o = { ...optEditing };
  for (const [k] of OPTION_FIELDS) o[k] = $("o_" + k).value;
  try {
    const id = await call("save_option", o);
    const opts = await loadOptions(link.urun_id, true);
    await fillOptions(link);
    $("lnOption").value = id;
    applyOption(link, opts.find((x) => x.id === id));
  } catch (e) { fail(e); }
}
async function deleteOption() {
  const link = cur();
  if (!optEditing?.id || !confirm("Seçenek silinsin mi?")) return;
  await call("delete_option", optEditing.id);
  $("dlgOption").close();
  const opts = await loadOptions(link.urun_id, true);
  applyOption(link, opts[0]); await fillOptions(link);
}
async function showInfo() {
  const link = cur(); if (!link?.urun_id) return;
  const info = await call("product_info", link.urun_id);
  $("infoTitle").textContent = info.label;
  $("infoTable").innerHTML = info.fields.map(([k, v]) => `<tr><td>${esc(k)}</td><td>${esc(v)}</td></tr>`).join("");
  $("dlgInfo").showModal();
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
    setMsg(name + " indirildi.");
  } else if (p) setMsg("Kaydedildi: " + p);
}
async function openProject() {
  let text = S.cfg.desktop ? await call("open_text_file") : await new Promise((res) => {
    const i = document.createElement("input"); i.type = "file"; i.accept = ".json";
    i.onchange = () => i.files[0] ? i.files[0].text().then(res) : res(null); i.click();
  });
  if (!text) return;
  try { loadProject(JSON.parse(text)); autosave(); } catch (e) { fail(e); }
}
function loadProject(p) {
  Object.keys(S.ents).forEach(removeLinkEntities);
  Object.keys(S.shapeEnts).forEach(removeShapeEntities);
  S.results = {};
  S.project = { version: 3, links: (p && p.links) || [], shapes: (p && p.shapes) || [] };
  for (const l of S.project.links) { l.status = null; drawLink(l); }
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
  $("btnNewLink").onclick = newLink;
  $("btnDelLink").onclick = deleteLink;
  $("btnAnalyze").onclick = () => cur() && analyze(cur());
  $("btnAnalyzeAll").onclick = analyzeAll;
  $("btnFly").onclick = () => cur() && flyTo(cur());
  $("btnPlaceTx").onclick = () => cur() && startPlace(cur(), "tx");
  $("btnPlaceRx").onclick = () => cur() && startPlace(cur(), "rx");
  $("btnCov").onclick = runCoverage;
  $("btnCovStop").onclick = () => call("cancel");
  $("btnCovClear").onclick = () => { const l = cur(); if (l) { clearCoverage(l.id); call("clear_coverage", l.id); } };
  $("lnName").oninput = () => { const l = cur(); if (!l) return; l.ad = $("lnName").value; drawLink(l); renderList(); autosave(); };
  $("lnColor").oninput = () => { const l = cur(); if (!l) return; l.renk = $("lnColor").value; drawLink(l); renderList(); selectLink(l.id); autosave(); };
  $("lnClass").onchange = async () => { const l = cur(); if (!l) return; l.sinif = $("lnClass").value; await fillProducts(l); autosave(); };
  $("lnProduct").onchange = async () => {
    const l = cur(); if (!l) return;
    l.urun_id = $("lnProduct").value ? parseInt($("lnProduct").value, 10) : null;
    l.secenek_id = null;
    if (l.urun_id) {
      const opts = await loadOptions(l.urun_id);
      applyOption(l, opts[0]);
      const p = (await call("products", null)).find((x) => x.id === l.urun_id);
      if (p && p.menzil_km) $("covR").value = Math.min(p.menzil_km, 100);
    }
    await fillOptions(l); renderList(); autosave();
  };
  $("lnOption").onchange = () => { const l = cur(); if (!l) return; applyOption(l, (S.opts[l.urun_id] || []).find((o) => o.id === $("lnOption").value)); };
  $("btnOptNew").onclick = () => openOptionDialog(true);
  $("btnOptEdit").onclick = () => openOptionDialog(false);
  $("optSave").onclick = (e) => { saveOption(); };
  $("optDelete").onclick = deleteOption;
  $("btnInfo").onclick = showInfo;
  for (const [id, which, f] of [["txLat", "tx", "lat"], ["txLon", "tx", "lon"], ["rxLat", "rx", "lat"], ["rxLon", "rx", "lon"]]) {
    $(id).onchange = () => {
      const l = cur(); if (!l) return;
      const v = num($(id).value); if (v === null) return;
      l[which] = { lat: l[which]?.lat ?? 0, lon: l[which]?.lon ?? 0, ...(l[which] || {}), [f]: v };
      drawLink(l); autosave();
    };
  }
  $("btnSettings").onclick = openSettings;
  $("sSave").onclick = (e) => { e.preventDefault(); saveSettings().catch(fail); };
  $("sDemPick").onclick = async () => { const p = await call("pick_folder"); if (p) $("sDem").value = p; };
  $("sDbPick").onclick = async () => { const p = await call("pick_db"); if (p) $("sDb").value = p; };
  $("btnSave").onclick = () => saveText("radyolink_proje.json", JSON.stringify(S.project, null, 1), "Proje", "application/json").catch(fail);
  $("btnOpen").onclick = () => openProject().catch(fail);
  $("btnKml").onclick = async () => { try { await saveText("radyolink.kml", await call("kml_text", S.project.shapes), "KML", "application/vnd.google-earth.kml+xml"); } catch (e) { fail(e); } };
  document.addEventListener("keydown", (e) => {
    if (e.target.tagName === "INPUT" || e.target.tagName === "SELECT") return;
    if (e.key === "Escape") { if (S.place) endPlace(); if (S.draw) cancelDraw(); }
    if (S.draw && S.draw.shape === "serbest") {
      if (e.key === "Enter") finishDraw(false);
      if (e.key === "Backspace") { S.draw.pts.pop(); e.preventDefault(); }
    }
  });
  bindDrawUi();
  window.addEventListener("resize", () => { const l = cur(); if (l) drawProfile(S.results[l.id] || null); });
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
  $("placeHint").textContent = `${SHAPE_NAMES[shape]} ${$("dType").value === "bina" ? "bina" : "bitki örtüsü"} çizimi: haritaya tıklayın (Esc: iptal)`;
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
  if (coords.length < 3) { setMsg("Çizim için en az 3 köşe gerekli.", true); return; }
  const tip = $("dType").value;
  const n = S.project.shapes.filter((x) => x.tip === tip).length + 1;
  const sh = { id: uid(), ad: `${tip === "bina" ? "Bina" : "Bitki"} ${n}`, tip, sekil: d.shape, coords,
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
  ul.innerHTML = S.project.shapes.length ? "" : `<li class="note">Henüz çizim yok.</li>`;
  for (const sh of S.project.shapes) {
    const li = document.createElement("li");
    if (sh.id === S.shapeSel) li.className = "sel";
    li.innerHTML = `<span class="sw" style="border-color:${esc(sh.cizgi_renk)};background:${sh.dolgu ? esc(sh.dolgu_renk) : "transparent"}"></span>
      <span class="grow">${esc(sh.ad)} <small class="note">${sh.tip === "bina" ? "bina" : "bitki"} · ${esc(SHAPE_NAMES[sh.sekil] || "")} · ${esc(sh.yukseklik)} m${sh.analiz === false ? " · analiz dışı" : ""}</small></span>`;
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
  _shT = setTimeout(() => { for (const l of S.project.links) if (S.results[l.id]) analyze(l); }, 900);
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
    const sh = S.project.shapes.find((x) => x.id === S.shapeSel); if (!sh || !confirm(`"${sh.ad}" silinsin mi?`)) return;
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
    document.title = `Radyolink Kapsama Analizi v${S.cfg.version}`;
    S.products = await call("products", null);
    if (!S.cfg.db_ok) setMsg("Ürün veritabanı bulunamadı: Ayarlar'dan seçin.", true);
    bindUi();
    await initMap();
    loadProject(S.cfg.autosave || { links: [] });
    if (!S.project.links.length) setMsg('Başlamak için "+ Yeni link" ile bir link ekleyin.');
    drawProfile(null);
    window.__ready = true;
  } catch (e) { fail(e); }
})();
