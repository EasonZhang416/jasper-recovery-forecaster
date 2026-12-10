// Export check (round 3, WP1): node tests/site/exports.test.mjs [site/data]
// Builds the CSV and GeoJSON downloads with the site's own code for several settings, parses
// both, and fails unless they carry the same selected IDs, order and metadata, every required
// field is present, and the edge cases (ties, too few eligible candidates) are reported.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import * as X from "../../site/js/exports.js";

const DIR = process.argv[2] || "site/data";
const man = JSON.parse(readFileSync(join(DIR, "manifest.json"), "utf8"));
const R = JSON.parse(readFileSync(join(DIR, "report.json"), "utf8"));
const TYPES = { int16: Int16Array, int32: Int32Array, uint8: Uint8Array, float32: Float32Array };
function pack(name) {
  const e = man.files.find(f => f.file === `${name}.bin`);
  const b = readFileSync(join(DIR, e.file)); const buf = b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength);
  const out = {};
  for (const a of e.arrays) {
    const raw = new TYPES[a.dtype](buf, a.offset, a.length), v = new Float64Array(a.length);
    for (let i = 0; i < a.length; i++) v[i] = a.nodata !== null && raw[i] === a.nodata ? NaN : raw[i] * a.scale;
    out[a.key] = v;
  }
  return out;
}
const core = pack("core"), P = pack("priority");
let fail = 0;
const must = (ok, msg) => { if (!ok) { fail++; console.error("FAIL", msg); } };

function parseCsv(t) {
  const [head, ...lines] = t.trim().split("\n");
  const cols = head.split(",");
  return lines.map(l => { const v = l.match(/("([^"]|"")*"|[^,]*)(,|$)/g).map(x => x.replace(/,$/, "").replace(/^"|"$/g, "").replace(/""/g, '"')); return Object.fromEntries(cols.map((c, i) => [c, v[i]])); });
}

const cases = [
  { weights: { risk: 1, seed: 1, access: 1 }, spread: true, requested: 500 },
  { weights: { risk: 1, seed: 0, access: 0 }, spread: false, requested: 500 },
  { weights: { risk: 0, seed: 0, access: 1 }, spread: false, requested: 500 },   // many ties at 1 (clipped access)
  { weights: { risk: 1, seed: 1, access: 1 }, spread: true, requested: 100000 }, // more than the eligible squares
];
for (const c of cases) {
  const sc = X.weightedScores(P, c.weights);
  const idx = X.topIndices(sc, c.requested, { riskS: P.risk_s, core, spread: c.spread, minCells: R.priority.min_separation_m / R.grid.cell });
  const csv = X.buildExport("csv", { idx, sc, P, core, R, weights: c.weights, spread: c.spread, requested: c.requested });
  const gj = X.buildExport("geojson", { idx, sc, P, core, R, weights: c.weights, spread: c.spread, requested: c.requested });
  const rows = parseCsv(csv.text), fc = JSON.parse(gj.text);
  const tag = JSON.stringify(c);
  must(rows.length === idx.length && fc.features.length === idx.length, `${tag}: row counts`);
  must(rows.every((r, k) => r.stable_id === fc.features[k].properties.stable_id && +r.cell_id === fc.features[k].properties.cell_id), `${tag}: same IDs in the same order`);
  must(new Set(rows.map(r => r.stable_id)).size === rows.length, `${tag}: stable IDs unique`);
  must(JSON.stringify(csv.meta) === JSON.stringify(fc.metadata), `${tag}: same metadata`);
  for (const k of ["release", "data_version", "model", "status", "crs", "axis_order", "weights", "requested", "selected", "min_separation_m", "eligible_cells", "tied_at_last_score", "insufficient_candidates"])
    must(k in fc.metadata, `${tag}: metadata has ${k}`);
  for (const k of X.CSV_COLUMNS) must(k in rows[0], `${tag}: CSV has ${k}`);
  must(rows.every(r => r.release === R.release.id && r.data_version === R.release.data_version), `${tag}: release on every row`);
  must(fc.features.every((f, k) => f.geometry.coordinates[0] === +rows[k].lon && f.geometry.coordinates[1] === +rows[k].lat && f.geometry.coordinates[0] < 0), `${tag}: GeoJSON is [lon, lat]`);
  must(fc.metadata.selected === idx.length && fc.metadata.requested === c.requested, `${tag}: requested/selected`);
  if (c.requested > fc.metadata.eligible_cells) must(fc.metadata.insufficient_candidates === true, `${tag}: insufficient candidates flagged`);
  if (c.weights.risk === 0 && c.weights.seed === 0) must(fc.metadata.tied_at_last_score > 1, `${tag}: ties reported`);
  console.log(`ok ${tag}: ${idx.length} selected, ${fc.metadata.tied_at_last_score} tied at last score`);
}
const zero = X.weightedScores(P, { risk: 0, seed: 0, access: 0 });
must(Array.from(zero).every(v => Number.isNaN(v)), "all-zero weights give no scores");
console.log(fail ? `${fail} export checks failed` : "export checks passed");
process.exit(fail ? 1 : 0);
