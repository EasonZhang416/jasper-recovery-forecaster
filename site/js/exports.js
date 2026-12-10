// Field-visit downloads (round 3, WP1). Pure functions so tests can build, parse and compare
// both files without a browser (tests/site/exports.test.mjs). CSV and GeoJSON carry the same
// selected IDs and the same metadata.

export const CSV_COLUMNS = ["rank", "cell_id", "stable_id", "cell_index", "lat", "lon", "score", "risk_scaled", "seed_scaled", "access_scaled",
  "seed_distance_m", "road_trail_distance_m", "weight_risk", "weight_seed", "weight_access", "min_separation_m", "requested", "selected",
  "tied_at_last_score", "eligible_cells", "release", "data_version", "model", "status", "crs", "axis_order"];

export function stableId(cellId, x, y) {
  return `jasper24-c${cellId}-E${(x / 1000).toFixed(1)}N${(y / 1000).toFixed(1)}`;
}

export function exportMeta({ R, weights, spread, requested, selected, eligible, ties }) {
  return {
    release: R.release.id, data_version: R.release.data_version,
    model: "RETRO-J24 gradient boosting (cross-validated probability), with distance to surviving trees and to roads or trails",
    status: "retrospective: built after the fire from inputs published up to 2026; not an issue-date forecast",
    crs: "EPSG:4326 (WGS 84)", axis_order: "CSV: lat, lon columns; GeoJSON: [longitude, latitude] (RFC 7946)",
    cell_id: "package cell_id of the 100 m UTM 11N square (stable across releases); stable_id adds the square centre in km (UTM 11N)",
    eligible: R.priority.eligible, eligible_cells: eligible,
    weights: { risk: weights.risk, seed_distance: weights.seed, access: weights.access },
    components: "each component scaled 0 to 1 across eligible squares; score = weighted mean",
    requested, selected, insufficient_candidates: selected < requested,
    min_separation_m: spread ? R.priority.min_separation_m : 0,
    ties: "broken by risk, then by square index", tied_at_last_score: ties,
    all_zero_weights: "downloads are disabled when every weight is zero",
    access_is: R.priority.access_is,
  };
}

function rowValues(i, k, sc, P, core, meta, cid, sid) {
  return {
    rank: k + 1, cell_id: cid, stable_id: sid, cell_index: i, lat: +core.lat[i].toFixed(6), lon: +core.lon[i].toFixed(6),
    score: +sc[i].toFixed(4), risk_scaled: +P.risk_s[i].toFixed(4), seed_scaled: +P.seed_s[i].toFixed(4), access_scaled: +P.access_s[i].toFixed(4),
    seed_distance_m: Math.round(P.seed_dist_m[i]), road_trail_distance_m: Math.round(P.road_dist_m[i]),
    weight_risk: meta.weights.risk, weight_seed: meta.weights.seed_distance, weight_access: meta.weights.access,
    min_separation_m: meta.min_separation_m, requested: meta.requested, selected: meta.selected, tied_at_last_score: meta.tied_at_last_score,
    eligible_cells: meta.eligible_cells, release: meta.release, data_version: meta.data_version, model: "RETRO-J24",
    status: "retrospective", crs: "EPSG:4326", axis_order: "lat,lon",
  };
}

// idx: selected square indices in rank order; sc: scores; P: priority pack; core: core pack (+ x/y for stable IDs)
export function buildExport(kind, { idx, sc, P, core, R, weights, spread, requested }) {
  const finite = Array.from(sc).filter(Number.isFinite);
  const last = idx.length ? sc[idx[idx.length - 1]] : NaN;
  const ties = Number.isFinite(last) ? finite.filter(v => Math.abs(v - last) < 5e-5).length : 0;
  const meta = exportMeta({ R, weights, spread, requested, selected: idx.length, eligible: finite.length, ties });
  const cid = i => (P.cell_id ? Math.round(P.cell_id[i]) : "");
  const grid = R.grid, sid = i => P.cell_id ? stableId(Math.round(P.cell_id[i]), grid.x0 + grid.cell * (core.col[i] + 0.5), grid.y0 - grid.cell * (core.row[i] + 0.5)) : "";
  const rows = idx.map((i, k) => rowValues(i, k, sc, P, core, meta, cid(i), sid(i)));
  if (kind === "csv") {
    const esc = v => (typeof v === "string" && /[",\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v);
    return { meta, text: `${CSV_COLUMNS.join(",")}\n${rows.map(r => CSV_COLUMNS.map(c => esc(r[c])).join(",")).join("\n")}\n`, type: "text/csv" };
  }
  const fc = { type: "FeatureCollection", metadata: meta,
    features: rows.map(r => ({ type: "Feature", id: r.stable_id, geometry: { type: "Point", coordinates: [r.lon, r.lat] }, properties: r })) };
  return { meta, text: JSON.stringify(fc), type: "application/geo+json" };
}

// Highest score first; ties broken by risk, then by square index; optional minimum spacing (in cells).
export function topIndices(sc, n, { riskS, core, spread, minCells }) {
  const idx = Array.from(sc.keys()).filter(i => Number.isFinite(sc[i]));
  idx.sort((a, b) => (sc[b] - sc[a]) || (riskS[b] - riskS[a]) || (a - b));
  if (!spread) return idx.slice(0, n);
  const out = [];
  for (const i of idx) {
    if (out.every(j => Math.hypot(core.col[i] - core.col[j], core.row[i] - core.row[j]) >= minCells)) out.push(i);
    if (out.length === n) break;
  }
  return out;
}

export function weightedScores(P, w) {
  const n = P.risk_s.length, out = new Float32Array(n).fill(NaN), sum = w.risk + w.seed + w.access;
  if (!sum) return out;
  for (let i = 0; i < n; i++) out[i] = (w.risk * P.risk_s[i] + w.seed * P.seed_s[i] + w.access * P.access_s[i]) / sum;
  return out;
}
