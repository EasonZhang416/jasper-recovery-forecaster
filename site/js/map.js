// MapLibre map. The burned cells sit on a regular 100 m grid (UTM zone 11N), so each layer is
// drawn as one small image (one pixel per cell) and placed on the map by its four corners.
// That is far lighter for phones than tens of thousands of polygons.
/* global maplibregl */
const EOX = "https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless-2023_3857/default/g/{z}/{y}/{x}.jpg";
const EOX_ATTR = '<a href="https://s2maps.eu" target="_blank" rel="noopener">Sentinel-2 cloudless 2023</a> by EOX IT Services GmbH (contains modified Copernicus Sentinel data 2023)';

// The map library is about 1 MB, so it loads after the page text has painted.
let libPromise = null;
export function lib() {
  if (window.maplibregl) return Promise.resolve();
  if (!libPromise) libPromise = new Promise((resolve, reject) => {
    const s = document.createElement("script");
    s.src = "vendor/maplibre-gl.js"; s.async = true;
    s.onload = () => resolve(); s.onerror = () => reject(new Error("Map library failed to load"));
    document.head.appendChild(s);
  });
  return libPromise;
}

export async function createMap(container, { hillshade, bounds, interactive = true }) {
  await lib();
  const style = {
    version: 8,
    sources: {
      sat: { type: "raster", tiles: [EOX], tileSize: 256, maxzoom: 15, attribution: EOX_ATTR },
    },
    layers: [
      { id: "bg", type: "background", paint: { "background-color": "#20242a" } },
      { id: "sat", type: "raster", source: "sat" },
    ],
  };
  const map = new maplibregl.Map({
    container, style, bounds, fitBoundsOptions: { padding: 24 }, attributionControl: { compact: true },
    interactive, dragRotate: false, pitchWithRotate: false, maxZoom: 16, minZoom: 8, fadeDuration: 0, pixelRatio: Math.min(window.devicePixelRatio || 1, 2), antialias: false,
  });
  if (interactive) map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "bottom-right");
  map.touchZoomRotate?.disableRotation();
  map._hillshade = hillshade;
  return map;
}

// Grid helper: lookup from (col,row) to cell index, and an RGBA buffer to paint into
export function makeGrid(grid, col, row) {
  const lut = new Int32Array(grid.cols * grid.rows).fill(-1);
  for (let i = 0; i < col.length; i++) lut[row[i] * grid.cols + col[i]] = i;
  const canvas = document.createElement("canvas");
  canvas.width = grid.cols; canvas.height = grid.rows;
  return { ...grid, col, row, lut, canvas, ctx: canvas.getContext("2d") };
}

export function addCells(map, id, G) {
  map.addSource(id, { type: "image", url: blankPng(), coordinates: G.corners });
  map.addLayer({ id: `${id}-img`, type: "raster", source: id, paint: { "raster-resampling": "nearest", "raster-opacity": 0.9, "raster-fade-duration": 0 } });
  map.addSource(`${id}-sel`, { type: "geojson", data: { type: "FeatureCollection", features: [] } });
  map.addLayer({ id: `${id}-sel-halo`, type: "line", source: `${id}-sel`, paint: { "line-color": "#000", "line-width": 5, "line-opacity": 0.6 } });
  map.addLayer({ id: `${id}-sel`, type: "line", source: `${id}-sel`, paint: { "line-color": "#fff", "line-width": 2.5 } });
}

// colourFn(v) -> [r,g,b] or null for no colour
export function setValues(map, id, G, values, colourFn) {
  const img = G.ctx.createImageData(G.cols, G.rows);
  const px = img.data;
  for (let i = 0; i < values.length; i++) {
    const c = colourFn(values[i]);
    if (!c) continue;
    const k = 4 * (G.row[i] * G.cols + G.col[i]);
    px[k] = c[0]; px[k + 1] = c[1]; px[k + 2] = c[2]; px[k + 3] = 255;
  }
  G.ctx.putImageData(img, 0, 0);
  map.getSource(id).updateImage({ url: G.canvas.toDataURL("image/png"), coordinates: G.corners });
}

export function select(map, id, lon, lat) {
  const src = map.getSource(`${id}-sel`); if (!src) return;
  if (lon === undefined) { src.setData({ type: "FeatureCollection", features: [] }); return; }
  const dLat = 50 / 111320, dLon = 50 / (111320 * Math.cos(lat * Math.PI / 180));
  src.setData({ type: "Feature", properties: {}, geometry: { type: "Polygon", coordinates: [[[lon - dLon, lat - dLat], [lon + dLon, lat - dLat], [lon + dLon, lat + dLat], [lon - dLon, lat + dLat], [lon - dLon, lat - dLat]]] } });
}

// Which cell is under a clicked point? Convert to UTM 11N and look up the grid.
export function cellAt(G, lng, lat) {
  const [x, y] = utm11(lng, lat);
  const c = Math.floor((x - G.x0) / G.cell), r = Math.floor((G.y0 - y) / G.cell);
  if (c < 0 || r < 0 || c >= G.cols || r >= G.rows) return -1;
  return G.lut[r * G.cols + c];
}

export function addPerimeter(map, id, gj, colour = "#ffffff") {
  map.addSource(id, { type: "geojson", data: gj });
  map.addLayer({ id: `${id}-halo`, type: "line", source: id, paint: { "line-color": "#000000", "line-width": 3.5, "line-opacity": 0.5 } });
  map.addLayer({ id: `${id}-line`, type: "line", source: id, paint: { "line-color": colour, "line-width": 1.6, "line-dasharray": [3, 2] } });
}

export function setBasemap(map, which) {
  // The terrain image (about 0.9 MB) is fetched only the first time someone picks it.
  if (which === "terrain" && !map.getSource("terrain")) {
    const h = map._hillshade;
    map.addSource("terrain", { type: "image", url: "data/" + h.file, coordinates: h.corners });
    map.addLayer({ id: "terrain", type: "raster", source: "terrain", paint: { "raster-fade-duration": 0 } }, "sat");
    map.moveLayer("sat", "terrain");
  }
  if (!map.getLayer("terrain")) { map.setLayoutProperty("sat", "visibility", "visible"); return; }
  map.setLayoutProperty("sat", "visibility", which === "satellite" ? "visible" : "none");
  map.setLayoutProperty("terrain", "visibility", which === "terrain" ? "visible" : "none");
}

export function boundsOf(lon, lat) {
  let a = 180, b = 90, c = -180, d = -90;
  for (let i = 0; i < lon.length; i++) { a = Math.min(a, lon[i]); c = Math.max(c, lon[i]); b = Math.min(b, lat[i]); d = Math.max(d, lat[i]); }
  return [[a, b], [c, d]];
}

function blankPng() {
  const c = document.createElement("canvas"); c.width = 1; c.height = 1; return c.toDataURL("image/png");
}

// WGS84 -> UTM zone 11N (standard transverse Mercator series, sub-metre over this area)
export function utm11(lon, lat) {
  const a = 6378137, f = 1 / 298.257223563, k0 = 0.9996, e2 = f * (2 - f), ep2 = e2 / (1 - e2);
  const lon0 = -117 * Math.PI / 180, phi = lat * Math.PI / 180, lam = lon * Math.PI / 180;
  const N = a / Math.sqrt(1 - e2 * Math.sin(phi) ** 2), T = Math.tan(phi) ** 2, Cc = ep2 * Math.cos(phi) ** 2;
  const A = Math.cos(phi) * (lam - lon0);
  const e4 = e2 * e2, e6 = e4 * e2;
  const M = a * ((1 - e2 / 4 - 3 * e4 / 64 - 5 * e6 / 256) * phi - (3 * e2 / 8 + 3 * e4 / 32 + 45 * e6 / 1024) * Math.sin(2 * phi)
    + (15 * e4 / 256 + 45 * e6 / 1024) * Math.sin(4 * phi) - (35 * e6 / 3072) * Math.sin(6 * phi));
  const x = k0 * N * (A + (1 - T + Cc) * A ** 3 / 6 + (5 - 18 * T + T * T + 72 * Cc - 58 * ep2) * A ** 5 / 120) + 500000;
  const y = k0 * (M + N * Math.tan(phi) * (A * A / 2 + (5 - T + 9 * Cc + 4 * Cc * Cc) * A ** 4 / 24 + (61 - 58 * T + T * T + 600 * Cc - 330 * ep2) * A ** 6 / 720));
  return [x, y];
}
