// MapLibre map with the burned cells drawn as 100 m squares built in the browser.
/* global maplibregl */
const EOX = "https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless-2023_3857/default/g/{z}/{y}/{x}.jpg";
const EOX_ATTR = '<a href="https://s2maps.eu" target="_blank" rel="noopener">Sentinel-2 cloudless 2023</a> by EOX IT Services GmbH (contains modified Copernicus Sentinel data 2023)';
const HALF = 50; // half a cell, metres

export function cellPolygons(lon, lat) {
  const feats = new Array(lon.length);
  for (let i = 0; i < lon.length; i++) {
    const dLat = HALF / 111320, dLon = HALF / (111320 * Math.cos(lat[i] * Math.PI / 180));
    const x0 = lon[i] - dLon, x1 = lon[i] + dLon, y0 = lat[i] - dLat, y1 = lat[i] + dLat;
    feats[i] = { type: "Feature", id: i, properties: { v: null },
      geometry: { type: "Polygon", coordinates: [[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]] } };
  }
  return { type: "FeatureCollection", features: feats };
}

export function createMap(container, { hillshade, bounds, interactive = true }) {
  const style = {
    version: 8,
    sources: {
      sat: { type: "raster", tiles: [EOX], tileSize: 256, maxzoom: 15, attribution: EOX_ATTR },
      terrain: { type: "image", url: "data/" + hillshade.file, coordinates: hillshade.corners },
    },
    layers: [
      { id: "bg", type: "background", paint: { "background-color": "#20242a" } },
      { id: "sat", type: "raster", source: "sat", paint: { "raster-opacity": 1 } },
      { id: "terrain", type: "raster", source: "terrain", layout: { visibility: "none" }, paint: { "raster-opacity": 1, "raster-fade-duration": 0 } },
    ],
  };
  const map = new maplibregl.Map({
    container, style, bounds, fitBoundsOptions: { padding: 24 }, attributionControl: { compact: true },
    interactive, dragRotate: false, pitchWithRotate: false, maxZoom: 16, minZoom: 8,
  });
  if (interactive) map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "bottom-right");
  map.touchZoomRotate?.disableRotation();
  return map;
}

export function addCells(map, id, fc, { outline = true } = {}) {
  map.addSource(id, { type: "geojson", data: fc, promoteId: undefined });
  map.addLayer({ id: `${id}-fill`, type: "fill", source: id, filter: ["!=", ["get", "v"], null],
    paint: { "fill-color": "#888", "fill-opacity": 0.85 } });
  if (outline) {
    map.addLayer({ id: `${id}-sel`, type: "line", source: id, filter: ["==", ["id"], -1],
      paint: { "line-color": "#ffffff", "line-width": 3 } });
  }
}

export function addPerimeter(map, id, gj, colour = "#ffffff") {
  map.addSource(id, { type: "geojson", data: gj });
  map.addLayer({ id: `${id}-halo`, type: "line", source: id, paint: { "line-color": "#000000", "line-width": 3.5, "line-opacity": 0.5 } });
  map.addLayer({ id: `${id}-line`, type: "line", source: id, paint: { "line-color": colour, "line-width": 1.6, "line-dasharray": [3, 2] } });
}

export function setValues(map, id, fc, values, colourExpr) {
  const f = fc.features;
  for (let i = 0; i < f.length; i++) {
    const v = values[i];
    f[i].properties.v = Number.isFinite(v) ? Math.round(v * 10000) / 10000 : null;
  }
  map.getSource(id).setData(fc);
  map.setPaintProperty(`${id}-fill`, "fill-color", colourExpr);
}

export function select(map, id, idx) {
  map.setFilter(`${id}-sel`, ["==", ["id"], idx ?? -1]);
}

export function setBasemap(map, which) {
  map.setLayoutProperty("sat", "visibility", which === "satellite" ? "visible" : "none");
  map.setLayoutProperty("terrain", "visibility", which === "terrain" ? "visible" : "none");
}

export function rampExpr(stops) {
  return ["interpolate", ["linear"], ["get", "v"], ...stops];
}

export function boundsOf(lon, lat) {
  let a = 180, b = 90, c = -180, d = -90;
  for (let i = 0; i < lon.length; i++) { a = Math.min(a, lon[i]); c = Math.max(c, lon[i]); b = Math.min(b, lat[i]); d = Math.max(d, lat[i]); }
  return [[a, b], [c, d]];
}
