// Eight-visit demonstration (round 3, WP5). EXPLORATORY: a demonstration on a development fire
// with public historical data, not a blinded test. The page loads only the issue-time file
// (eight_visits_issue.json: patches, no outcomes) until the visitor locks their picks; the
// outcome file is fetched only after the lock and its hash is shown.
import * as D from "./data.js";
import * as K from "./charts.js";

const $ = s => document.querySelector(s);
let revision = 0;
let I = null, picks = [], lock = null, reveal = null, busy = false;

async function sha256(text) {
  const b = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return Array.from(new Uint8Array(b), x => x.toString(16).padStart(2, "0")).join("");
}

function tooClose(i) {
  const p = I.patches[i];
  return picks.find(j => Math.hypot(I.patches[j].visit_x - p.visit_x, I.patches[j].visit_y - p.visit_y) < I.protocol.min_spacing_m);
}

function mapSvg() {
  const P = I.patches, xs = P.flatMap(p => p.ring.map(c => c[0])), ys = P.flatMap(p => p.ring.map(c => c[1]));
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  const W = 640, H = Math.round(W * (y1 - y0) / (x1 - x0) * 1.66);
  const sx = x => 10 + (x - x0) / (x1 - x0) * (W - 20), sy = y => H - 10 - (y - y0) / (y1 - y0) * (H - 20);
  const out = P.map((p, i) => {
    const r = reveal?.patches[p.patch_id];
    const fill = picks.includes(i) ? "var(--accent)" : r ? (r.unverified ? "var(--line)" : r.useful ? "var(--pos)" : "var(--axis-strong)") : "var(--axis-strong)";
    const polygons = p.geometry?.type === "MultiPolygon" ? p.geometry.coordinates : [p.geometry?.coordinates || [p.ring]];
    const path = polygons.flatMap(poly => poly.map(ring => "M" + ring.map(c => `${sx(c[0]).toFixed(1)},${sy(c[1]).toFixed(1)}`).join("L") + "Z")).join("");
    return `<path d="${path}" fill-rule="evenodd" fill="${fill}" fill-opacity="${picks.includes(i) ? 0.95 : 0.55}" stroke="var(--ink)" stroke-width="${picks.includes(i) ? 1.5 : 0.3}"><title>${p.label}</title></path>`;
  }).join("");
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Map of ${P.length} apparently green patches in the 2022 Chetamon burn; your picks are highlighted. North is up. The list below has the same patches.">${out}
  <text x="${W - 12}" y="20" text-anchor="end">N ↑</text><line x1="12" x2="${12 + (W - 20) * 1000 / ((x1 - x0) * 111320 * Math.cos(53.1 * Math.PI / 180))}" y1="${H - 4}" y2="${H - 4}" stroke="var(--ink)" stroke-width="2"/><text x="14" y="${H - 8}">1 km</text></svg>`;
}

function list() {
  return `<table class="scores"><caption class="small" style="text-align:left">Patches as known on ${I.issue_date}: area, greenness for their burn severity, and distance to a road or trail. ${I.patches_outside_road_coverage} patches lie north of the road map's edge, so their distance to mapped access is an upper bound for the complete network (marked *).</caption>
  <thead><tr><th>Pick</th><th>Patch</th><th>Area (ha)</th><th>Mean percentile among early-green cells of the same severity</th><th>Road or trail (m)</th>${reveal ? "<th>Outcome (proxy)</th>" : ""}</tr></thead><tbody>
  ${I.patches.map((p, i) => {
    const r = reveal?.patches[p.patch_id];
    return `<tr><td><input type="checkbox" data-i="${i}" aria-label="Pick ${p.label}" ${picks.includes(i) ? "checked" : ""} ${lock ? "disabled" : ""}></td><td>${p.label}</td><td>${p.area_ha}</td><td>${Math.round(p.early_signal_pct * 100)}</td><td>${Math.round(p.road_m)}${p.road_covered ? "" : "*"}</td>${reveal ? `<td>${r.unverified ? "unverified" : r.useful ? "useful visit" : "not useful"} (${r.deficit_cells}/${r.verified_cells})</td>` : ""}</tr>`;
  }).join("")}</tbody></table>`;
}

function results() {
  const S = reveal.selectors, names = { judge: "You", proposed: "Proposed rule (risk + access)", risk_only: "Heat, seed-distance and severity rule", severity_only: "Burn severity only" };
  const rate = (n, d) => d ? `${n} of ${d}` : "none selected";
  const rows = Object.entries(names).filter(([k]) => S[k]).map(([k, n]) => [n, `${S[k].selected} of ${S[k].requested}`, S[k].hits, S[k].misses, S[k].unverified,
    S[k].requested - S[k].selected, rate(S[k].hits, S[k].requested), rate(S[k].hits, S[k].selected), `${S[k].travel_tour_km.toFixed(1)} km`]);
  for (const [k, n] of [["random_access", "Random, matched to the proposed rule's access (1,000 draws)"], ["random_stratified", "Random by severity (1,000 draws)"]]) {
    const r = reveal.random[k]; rows.push([n, "8", `${r.hits_mean.toFixed(2)} on average (95% of draws ${r.hits_quantiles["0.025"]} to ${r.hits_quantiles["0.975"]})`, "", "", "", "", "", `${r.travel_tour_km_mean.toFixed(1)} km`]);
  }
  const C = reveal.constrained, ch = C?.hits;
  const dist = reveal.random.random_access.hits_distribution;
  return `<h2>How many useful visits did eight buy?</h2>
  <p>A visit is "useful" when most of the patch's checked squares were in the worst quarter of greenness deficit for their burn severity in 2026, four summers after the fire (a satellite proxy, not a field measurement). ${reveal.patches_summary.useful} of ${reveal.patches_summary.count} patches qualify.</p>
  ${K.table(["Selector", "Visits", "Useful", "Not useful", "Unverified", "Not used", "Useful per requested visit", "Useful per selected visit", "Travel (route proxy)"], rows).outerHTML}
  <p class="small">"Useful per requested visit" counts unused picks as visits that found nothing; "useful per selected visit" divides by the picks actually made. Unverified picks are never counted as useful.</p>
  ${ch ? `<p>With the same ${C.constraints.budget} visits, ${C.constraints.min_spacing_m} m spacing and an average of at most ${C.constraints.max_mean_road_m} m to a mapped road or trail, burn severity alone finds ${ch.severity}, the proposed rule ${ch.proposed}, and random picks ${ch.random_constrained.toFixed(2)} on average. Knowing the answers in advance, the best possible set under those limits finds ${ch.feasible_oracle} (an after-the-fact ceiling, not something a crew could have done, and not a field result).</p>` : ""}
  <p class="small">Lock code ${lock.hash.slice(0, 16)}…, made before the outcomes were loaded. Outcome file SHA-256 ${reveal.outcome_sha256.slice(0, 16)}….</p>
  <div id="v-dist"></div>
  <p>${reveal.reading}</p>
  <p class="small">${reveal.examples_text}</p>`;
}

function render() {
  const body = $("#visits-body");
  if (!I) return;
  body.innerHTML = `<h1>What could a crew learn from eight visits?</h1>
  <div class="note" role="note"><strong>Exploratory demonstration.</strong> This uses the 2022 Chetamon fire, which already shaped the project, and public historical data, so the outcomes can be looked up: it is a demonstration, not a blinded test. The team has not yet approved the survey question, the patch rule or a test fire.</div>
  <p class="lede">It is ${I.issue_date}, one summer after the fire. These ${I.patches.length} patches looked green for how hard they burned. Which ones will still lag behind unburned forest four summers after the fire? Pick up to eight, at least ${I.protocol.min_spacing_m} m apart, then lock them before you see what happened.</p>
  <div id="v-map">${mapSvg()}</div>
  <p role="status" id="v-status" class="small">${lock ? `Locked: ${picks.length} picks${picks.length < 8 ? ` (${8 - picks.length} left unused)` : ""}.` : `${picks.length} of 8 picked.`}</p>
  <div class="btns"><button type="button" class="btn primary" id="v-lock" ${lock || !picks.length ? "disabled" : ""}>Lock my picks</button>
  <button type="button" class="btn" id="v-reveal" ${lock && !reveal ? "" : "disabled"}>Reveal what happened</button>
  <button type="button" class="btn" id="v-reset">Start again</button>
  <button type="button" class="btn" id="v-dl">Download patches (GeoJSON)</button></div>
  ${reveal ? results() : ""}
  <h2>The patches</h2>${list()}`;
  body.querySelectorAll("input[data-i]").forEach(c => c.onchange = e => {
    revision++;
    const i = +e.target.dataset.i;
    if (e.target.checked) {
      const near = tooClose(i);
      if (picks.length >= 8) { e.target.checked = false; $("#v-status").textContent = "You already have eight picks."; return; }
      if (near !== undefined) { e.target.checked = false; $("#v-status").textContent = `Too close to ${I.patches[near].label} (less than ${I.protocol.min_spacing_m} m).`; return; }
      picks.push(i);
    } else picks = picks.filter(j => j !== i);
    const y = window.scrollY; render(); window.scrollTo(0, y); $(`input[data-i="${i}"]`)?.focus();
  });
  $("#v-lock").onclick = async () => {
    const ids = picks.map(i => I.patches[i].patch_id).sort();
    const ticket = ++revision;
    const hash = await sha256(JSON.stringify({ picks: ids, seal: I.seal }));
    if (ticket !== revision) return;
    lock = { ids, hash };
    render(); $("#v-reveal")?.focus();
  };
  $("#v-reveal").onclick = async () => {
    const ticket = revision;
    if (busy) return; busy = true; $("#v-status").textContent = "Loading outcomes…";
    try {
      const next = await D.verifiedVisit("eight_visits_reveal.json");
      if (ticket !== revision) return;
      if (next.seal !== I.seal) throw new Error("Issue and outcome versions differ");
      reveal = { ...next, selectors: { ...next.selectors } };
      const P = reveal.patches, mine = lock.ids;
      const hits = mine.filter(p => P[p].useful).length, unv = mine.filter(p => P[p].unverified).length;
      reveal.selectors.judge = { selected: mine.length, requested: 8, verified: mine.length - unv, hits, unverified: unv, misses: mine.length - hits - unv,
        abstentions: 8 - mine.length, yield_per_requested: hits / 8, precision_selected: mine.length ? hits / mine.length : null,
        precision_verified: mine.length - unv ? hits / (mine.length - unv) : null,
        travel_tour_km: tour(mine.map(p => I.patches.find(q => q.patch_id === p))) };
      render();
      const d = reveal.random.random_access.hits_distribution;
      $("#v-dist").appendChild(K.figure({ title: "Useful visits found by 1,000 random picks matched on access", chart: K.bars(Object.entries(d).map(([k, v]) => ({ label: `${k} useful`, v: v / 1000 })), { max: 1, digits: 2, valueLabel: "share of random draws" }),
        source: "Random picks obey the same budget, spacing and candidate patches as every other selector; seeds are saved in the run manifest." }));
      $("#v-dist").closest("main")?.querySelector("h2")?.focus?.();
    } catch (e) { if (ticket !== revision) return; $("#v-status").textContent = "The outcomes could not be loaded. Try again."; }
    busy = false;
  };
  $("#v-reset").onclick = () => { revision++; busy = false; picks = []; lock = null; reveal = null; render(); };
  $("#v-dl").onclick = () => {
    const fc = { type: "FeatureCollection", name: "chetamon22_green_patches_issue_" + I.issue_date,
      metadata: { status: I.status, why: I.why, issue_date: I.issue_date, fire: I.fire, seal: I.seal, crs: "EPSG:4326", axis_order: "[longitude, latitude]",
        visit_point_crs: "EPSG:32611 (UTM 11N, metres)", protocol: I.protocol, outcomes: "not included (issue-time file)",
        export_version: 2, export_changes: "Version 2 (Round 4): full Polygon/MultiPolygon geometry including holes (version 1 had only the outer ring of the largest part); road_distance_is_upper_bound replaces road_distance_is_lower_bound (same values, corrected direction: the road map is incomplete north of 53.1 N, so the mapped distance can only overstate the true distance)." },
      features: I.patches.map(p => ({ type: "Feature", properties: { patch_id: p.patch_id, label: p.label, area_ha: p.area_ha, early_signal_pct: p.early_signal_pct,
        road_m: p.road_m, road_distance_is_upper_bound: !p.road_covered, visit_x: p.visit_x, visit_y: p.visit_y, picked: picks.includes(I.patches.indexOf(p)) },
        geometry: p.geometry ?? { type: "Polygon", coordinates: [p.ring] } })) };
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify(fc)], { type: "application/geo+json" }));
    a.download = `chetamon22-patches-${I.issue_date}.geojson`; document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
}

function tour(ps) {
  if (ps.length < 2) return 0;
  const left = ps.slice(); let cur = left.reduce((a, b) => (b.visit_x < a.visit_x ? b : a)); left.splice(left.indexOf(cur), 1); let d = 0;
  while (left.length) { const n = left.reduce((a, b) => Math.hypot(b.visit_x - cur.visit_x, b.visit_y - cur.visit_y) < Math.hypot(a.visit_x - cur.visit_x, a.visit_y - cur.visit_y) ? b : a); d += Math.hypot(n.visit_x - cur.visit_x, n.visit_y - cur.visit_y); cur = n; left.splice(left.indexOf(n), 1); }
  return d / 1000;
}

export async function show() {
  const body = $("#visits-body");
  if (!I) {
    body.innerHTML = `<p role="status">Loading the patches…</p>`;
    try { I = await D.verifiedVisit("eight_visits_issue.json"); } catch (e) { body.innerHTML = `<p role="alert">The patches could not be loaded. Reload the page to try again.</p>`; return; }
  }
  render();
}
