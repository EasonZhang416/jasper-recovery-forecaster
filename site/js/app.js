import * as D from "./data.js";
import * as M from "./map.js";
import * as K from "./charts.js";
import { VIRIDIS, CIVIDIS, DIVERGING, gradientCss, rampFn, catFn } from "./colour.js";
import { GLOSSARY, TOUR } from "./text.js";

const $ = s => document.querySelector(s);
const pct = v => `${Math.round(v * 100)}%`;
const f2 = v => Number.isFinite(v) ? v.toFixed(2) : "–";
const SEV_WORDS = ["unburned", "low", "moderate", "high", "extreme"];
const YEARS = [2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026];
const FC_YEARS = [2027, 2028, 2029, 2030];
const SUMMERS = { observed: "As it happened", dry: "Dry summer", average: "Average summer", wet: "Wet summer" };

const state = {
  view: "map", layer: "greenness", year: 2026, gapYear: 2026, fcYear: 2030, fcQ: "q50",
  summer: "observed", observed: false, basemap: "satellite", cell: null,
  weights: { risk: 1, seed: 1, access: 1 },
};

let R, core, mapMain, mapRep, G, GR;
const g = (key) => `<button class="term" data-term="${key}">${GLOSSARY[key][0].replace(/ \(.*\)/, "").toLowerCase()}</button>`;
const term = (key, text) => `<button class="term" data-term="${key}">${text}</button>`;

/* ---------- routing and state from the URL ---------- */
function readHash() {
  const [path, q] = location.hash.replace(/^#\/?/, "").split("?");
  state.view = ["map", "replant", "methods", "about"].includes(path) ? path : "map";
  const p = new URLSearchParams(q || "");
  for (const k of ["layer", "summer", "fcQ", "basemap", "tab"]) if (p.has(k)) state[k] = p.get(k);
  for (const k of ["year", "gapYear", "fcYear", "cell"]) if (p.has(k)) state[k] = +p.get(k);
  if (p.has("observed")) state.observed = p.get("observed") === "1";
  if (p.has("theme")) setTheme(p.get("theme"), false);
  if (p.has("panel")) state.panelOpen = p.get("panel") === "open";
  if (p.has("tour")) state.tourStep = +p.get("tour");
}

function showView() {
  document.querySelectorAll(".view").forEach(v => v.classList.toggle("active", v.id === `view-${state.view}`));
  document.querySelectorAll(".nav a[data-view]").forEach(a => a.toggleAttribute("aria-current", a.dataset.view === state.view));
  if (state.view === "map") { initMain(); mapMain?.resize(); }
  if (state.view === "replant") { initReplant(); mapRep?.resize(); }
  if (state.view === "methods") renderMethods();
  if (state.view === "about") renderAbout();
  $("#nav").classList.remove("open");
}

/* ---------- theme ---------- */
function setTheme(t, save = true) {
  document.documentElement.dataset.theme = t;
  if (save) try { localStorage.setItem("theme", t); } catch (e) { /* private mode */ }
  updateThemeBtn();
}
function currentTheme() {
  return document.documentElement.dataset.theme || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
}
function updateThemeBtn() {
  const dark = currentTheme() === "dark";
  $("#theme-btn").setAttribute("aria-label", dark ? "Switch to light mode" : "Switch to dark mode");
  $("#theme-btn").innerHTML = dark
    ? '<svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="5" fill="currentColor"/><path d="M12 1v3M12 20v3M1 12h3M20 12h3M4.2 4.2l2.1 2.1M17.7 17.7l2.1 2.1M4.2 19.8l2.1-2.1M17.7 6.3l2.1-2.1" stroke="currentColor" stroke-width="2"/></svg>'
    : '<svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" fill="currentColor"/></svg>';
}

/* ---------- map layers ---------- */
async function layerValues() {
  const s = state;
  if (s.layer === "greenness") {
    if (s.year === 2026) return core.ndvi_2026;
    return (await D.pack("recovery"))[`ndvi_${s.year}`];
  }
  if (s.layer === "gap") return s.gapYear === 2026 ? core.gap_adj_2026 : (await D.pack("recovery"))[`gap_adj_${s.gapYear}`];
  if (s.layer === "risk") {
    const r = await D.pack("risk");
    if (s.observed) return r.label;
    if (s.summer === "observed") return r.p_main;
    const d = (await D.pack("scenarios"))[`dprob_${s.summer}_0`];
    return r.p_main.map((v, i) => Math.min(1, Math.max(0, v + d[i])));
  }
  if (s.layer === "forecast") {
    const f = (await D.pack("forecast"))[`${s.fcQ}_${s.fcYear}`];
    if (s.summer === "observed") return f;
    const d = (await D.pack("scenarios"))[`dndvi_${s.summer}_0`];
    return f.map((v, i) => v + (Number.isFinite(d[i]) ? d[i] : 0));
  }
}

function layerStyle() {
  const s = state;
  if (s.layer === "greenness" || s.layer === "forecast")
    return { fn: rampFn(VIRIDIS, 0, 0.9), ramp: VIRIDIS, lo: "0 bare", hi: "0.9 thick forest", mid: "0.45" };
  if (s.layer === "gap")
    return { fn: rampFn(CIVIDIS, 0, 0.6), ramp: CIVIDIS, lo: "0 caught up", hi: "0.6 far behind", mid: "0.3" };
  if (s.layer === "risk" && s.observed)
    return { fn: catFn({ 1: CIVIDIS[9], 0: CIVIDIS[1] }), cats: [[CIVIDIS[9], "Slow to recover by 2026"], [CIVIDIS[1], "Recovering at a normal pace"]] };
  return { fn: rampFn(CIVIDIS, 0, 1), ramp: CIVIDIS, lo: "0%", hi: "100%", mid: "50%" };
}

function legendHtml() {
  const s = state, st = layerStyle();
  let t, sub;
  if (s.layer === "greenness") { t = `Greenness, late summer ${s.year}`; sub = `Late-summer ${g("ndvi")} measured by the Sentinel-2 satellites, ${s.year < 2024 ? "before the fire" : s.year === 2024 ? "a few weeks after the fire" : s.year === 2025 ? "one summer after the fire" : "two summers after the fire"}.`; }
  if (s.layer === "gap") { t = `How far behind unburned forest, ${s.gapYear}`; sub = `Drop in greenness since 2023, after removing the year's weather using ${term("control", "unburned forest")}.`; }
  if (s.layer === "risk") {
    t = s.observed ? "What actually happened by 2026" : "Chance of being slow to recover";
    sub = s.observed ? `${term("slow", "Slow to recover")} = bottom 25% of recovery among spots that burned as hard.`
      : `${term("slow", "Slow")} = bottom 25% within its burn severity. Spots above ${pct(R.classifier.main.cutoff)} are flagged (the top 25%). Uses fall 2024 information plus how dry summer 2025 was.${s.summer !== "observed" ? ` Scenario: <strong>${SUMMERS[s.summer]}</strong>.` : ""}`;
  }
  if (s.layer === "forecast") {
    t = `Forecast greenness, summer ${s.fcYear}`;
    sub = `${{ q50: "Middle estimate", q10: "Low end of the likely range", q90: "High end of the likely range" }[s.fcQ]}. Based on three summers since the fire.${s.summer !== "observed" ? ` Scenario: <strong>${SUMMERS[s.summer]}</strong>.` : ""}`;
  }
  const body = st.cats
    ? `<div class="cats">${st.cats.map(([c, l]) => `<div class="cat"><span class="sw" style="background:${c}"></span>${l}</div>`).join("")}</div>`
    : `<div class="ramp" style="background:${gradientCss(st.ramp)}"></div><div class="scale"><span>${st.lo}</span><span>${st.mid}</span><span>${st.hi}</span></div>`;
  return `<div class="t">${t}</div><div class="s">${sub}</div>${body}<div class="s" style="margin:6px 0 0">The dashed line marks the edge of the fire, and each square is 100 m across.</div>`;
}

async function redraw() {
  if (previewOn && !isDefaultView()) { $("#map-preview").hidden = true; startMain(); }
  if (!mapMain?.getSource("cells")) { if (previewOn) { $("#legend").innerHTML = legendHtml(); renderPanel(); } return; }
  const vals = await layerValues();
  M.setValues(mapMain, "cells", G, vals, layerStyle().fn);
  $("#legend").innerHTML = legendHtml();
  if (Number.isFinite(state.cell)) M.select(mapMain, "cells", core.lon[state.cell], core.lat[state.cell]); else M.select(mapMain, "cells");
  renderPanel();
}

/* ---------- main map ---------- */
let mainStarted = false;
// On phones the map library and satellite tiles are heavy, so the default view first shows a
// still picture of the same map and loads the live map on the first touch or control change.
function isDefaultView() {
  const s = state;
  return s.layer === "greenness" && +s.year === 2026 && s.basemap === "satellite" && !Number.isFinite(s.cell) && !s.observed && s.summer === "observed";
}
let previewOn = false;
async function initMain() {
  if (mainStarted) return; mainStarted = true;
  renderPanel(); $("#legend").innerHTML = legendHtml();
  if (innerWidth <= 760 && isDefaultView() && !location.hash.includes("live")) {
    previewOn = true;
    const pv = $("#map-preview"); pv.hidden = false; $("#map-loading").hidden = true;
    const go = () => startMain();
    pv.addEventListener("click", go, { once: true });
    pv.addEventListener("touchstart", go, { once: true, passive: true });
    pv.addEventListener("wheel", go, { once: true, passive: true });
    document.body.dataset.ready = "1";
    return;
  }
  await startMain();
}
let mainLive = false;
async function startMain() {
  if (mainLive) return; mainLive = true;
  if (previewOn) $("#map-loading").hidden = false;
  const per = await D.json("perimeter_jasper.geojson");
  mapMain = await M.createMap("map", { hillshade: R.hillshade, bounds: M.boundsOf(core.lon, core.lat) });
  G = M.makeGrid(R.grid, core.col, core.row);
  mapMain.on("load", async () => {
    M.addCells(mapMain, "cells", G);
    M.addPerimeter(mapMain, "perim", per);
    M.setBasemap(mapMain, state.basemap);
    $("#map-loading").remove();
    if (previewOn) { $("#map-preview").remove(); previewOn = false; }
    if (Number.isFinite(state.cell)) mapMain.jumpTo({ center: [core.lon[state.cell], core.lat[state.cell]], zoom: 13.5 });
    await redraw();
    document.body.dataset.ready = "1";
  });
  mapMain.on("click", e => { const i = M.cellAt(G, e.lngLat.lng, e.lngLat.lat); if (i >= 0) selectCell(i, false); });
  mapMain.on("mousemove", e => { mapMain.getCanvas().style.cursor = M.cellAt(G, e.lngLat.lng, e.lngLat.lat) >= 0 ? "pointer" : ""; });
}

function seg(name, options, current) {
  return `<div class="seg" role="group" aria-label="${name}">${options.map(([v, l]) => `<button data-${name}="${v}" aria-pressed="${String(v) === String(current)}">${l}</button>`).join("")}</div>`;
}

function controlsHtml() {
  const s = state;
  let c = `<h2>How is the forest growing back?</h2>
  <p class="lede">The July 2024 fire burned ${Math.round(R.cells.total / 100).toLocaleString()} km² of the forest we follow here, split into ${R.cells.total.toLocaleString()} squares. Typical ${g("ndvi")} fell from ${f2(R.forecast.observed_median["2023"])} to ${f2(R.forecast.observed_median["2024"])}. By 2026 it had climbed back to ${f2(R.forecast.observed_median["2026"])}, about halfway to where it started.</p>
  <div class="field"><span class="label" id="lbl-layer">Show on the map</span>
  ${seg("layer", [["greenness", "Greenness"], ["gap", "Still behind"], ["risk", "Slow-recovery risk"], ["forecast", "Forecast"]], s.layer).replace('class="seg"', 'class="seg seg-2"')}</div>`;
  if (s.layer === "greenness") c += `<div class="field"><label for="year">Year: <strong>${s.year}</strong></label>
    <input id="year" type="range" min="2019" max="2026" step="1" value="${s.year}"><div class="ticks">${YEARS.map(y => `<span>${y === 2024 ? "fire" : String(y).slice(2)}</span>`).join("")}</div></div>`;
  if (s.layer === "gap") c += `<div class="field"><span class="label">Year</span>${seg("gapYear", [[2024, "2024"], [2025, "2025"], [2026, "2026"]], s.gapYear)}</div>`;
  if (s.layer === "risk") c += `<div class="field"><label class="switch"><input type="checkbox" id="observed" ${s.observed ? "checked" : ""}> Show what actually happened by 2026</label></div>`;
  if (s.layer === "forecast") c += `<div class="field"><label for="fcYear">Forecast for summer <strong>${s.fcYear}</strong></label>
    <input id="fcYear" type="range" min="2027" max="2030" step="1" value="${s.fcYear}"><div class="ticks">${FC_YEARS.map(y => `<span>${y}</span>`).join("")}</div></div>
    <div class="field"><span class="label">Show</span>${seg("fcQ", [["q10", "Low end"], ["q50", "Middle"], ["q90", "High end"]], s.fcQ)}</div>
    <p class="small">The forecast rests on only three summers since this fire, plus four from the 2022 Chetamon fire nearby. Treat the ${g("band")} as the answer, not the middle number.</p>`;
  if ((s.layer === "risk" && !s.observed) || s.layer === "forecast") c += `<div class="field"><label for="summer">What if summer 2025 had been…</label>
    <select id="summer">${Object.entries(SUMMERS).map(([k, l]) => `<option value="${k}" ${k === s.summer ? "selected" : ""}>${l}</option>`).join("")}</select></div>
    ${s.summer !== "observed" ? `<div class="note" role="note"><strong>Use with care.</strong> Summer 2025 was dry everywhere in the park, so the model never saw a normal or wet first summer. This scenario asks it to guess beyond what it learned.</div>` : ""}`;
  return c;
}

async function renderPanel() {
  const body = $("#panel-body");
  let html = controlsHtml();
  if (state.cell === null || !Number.isFinite(state.cell)) {
    html += `<div class="card" style="margin-top:18px"><strong>Tap a square</strong> on the map to see its numbers, why the model rated it the way it did, and its forecast.
    <div class="btns" style="margin-bottom:0"><button class="btn" id="pick-high">Show the highest-risk square</button><button class="btn" id="pick-low">Show a fast-recovering square</button></div></div>`;
    body.innerHTML = html; bindControls();
    const pick = async (hi) => {
      const r = await D.pack("risk"); let best = -1, bv = hi ? -1 : 2;
      for (let i = 0; i < r.p_main.length; i++) { const v = r.p_main[i]; if (Number.isFinite(v) && (hi ? v > bv : v < bv)) { bv = v; best = i; } }
      selectCell(best, true);
    };
    $("#pick-high").onclick = () => pick(true); $("#pick-low").onclick = () => pick(false);
    return;
  }
  body.innerHTML = html + `<div id="cell-detail"><p class="small">Loading…</p></div>`;
  bindControls();
  $("#cell-detail").replaceWith(await cellDetail(state.cell));
  bindTerms();
}

async function cellDetail(i) {
  const [rec, risk, ex, fcp, pr] = await Promise.all([D.pack("recovery"), D.pack("risk"), D.pack("explain"), D.pack("forecast"), D.pack("priority")]);
  const wrap = document.createElement("div");
  wrap.id = "cell-detail";
  const sev = SEV_WORDS[core.severity[i]];
  const p = risk.p_main[i], flagged = p >= R.classifier.main.cutoff;
  wrap.innerHTML = `<hr style="border:0;border-top:1px solid var(--line);margin:20px 0 14px">
  <div class="cell-head"><div><h2>This square</h2><p class="small" style="margin:0">${core.lat[i].toFixed(4)}° N, ${Math.abs(core.lon[i]).toFixed(4)}° W · ${sev} ${g("dnbr")}</p></div>
  <button class="icon-btn" id="close-cell" aria-label="Close this square's details"><svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="M2 2l10 10M12 2 2 12" stroke="currentColor" stroke-width="2"/></svg></button></div>
  <div class="row small" style="margin-top:8px" role="group" aria-label="Move to a neighbouring square">Next square:
    <button class="icon-btn" data-move="0,1">North</button><button class="icon-btn" data-move="0,-1">South</button>
    <button class="icon-btn" data-move="-1,0">West</button><button class="icon-btn" data-move="1,0">East</button></div>
  ${Number.isFinite(p) ? `<p style="margin:12px 0 4px"><span class="risk-chip">${pct(p)} chance of being slow</span> ${flagged ? "<strong>Flagged</strong> (top 25%)" : "Not flagged"}</p>
  <p class="small" style="margin:0">What actually happened: ${risk.label[i] === 1 ? "<strong>slow to recover</strong>" : "recovering at a normal pace"} by 2026.</p>` : `<p class="small">No risk rating: this square counts as unburned.</p>`}
  <dl class="kv">
    <dt>Greenness before the fire (2023)</dt><dd>${f2(rec.ndvi_2023[i])}</dd>
    <dt>Just after (2024)</dt><dd>${f2(rec.ndvi_2024[i])}</dd>
    <dt>Summer 2026</dt><dd>${f2(rec.ndvi_2026[i])}</dd>
    <dt>Greenness still behind unburned forest</dt><dd>${f2(rec.gap_adj_2026[i])}</dd>
    <dt>${GLOSSARY.ratio[0].replace(/ \(.*\)/, "")}, 2026</dt><dd>${f2(risk.ratio_obs[i])}</dd>
    <dt>Distance to surviving trees</dt><dd>${Math.round(pr.seed_dist_m[i])} m</dd>
    <dt>Distance to a road or trail</dt><dd>${Math.round(pr.road_dist_m[i])} m</dd>
  </dl>`;
  if (Number.isFinite(p)) {
    const base = R.shap.fold_base[risk.fold[i]];
    const items = R.shap.top_features.map(f => ({ f, label: R.shap.labels[f], v: ex[`shap_${f}`][i], x: ex[`value_${f}`][i] }))
      .sort((a, b) => Math.abs(b.v) - Math.abs(a.v));
    const up = items.filter(d => d.v > 0.005).slice(0, 2), down = items.filter(d => d.v < -0.005).slice(0, 2);
    const words = (d) => `${d.label.toLowerCase()} (${fmtVal(d.f, d.x)})`;
    const sentence = `${up.length ? `${cap(up.map(words).join(" and "))} raised the risk` : "Nothing raised the risk much"}${down.length ? `; ${down.map(words).join(" and ")} lowered it` : ""}.`;
    const h = document.createElement("div");
    h.innerHTML = `<h3>Why this rating?</h3><p style="margin:0 0 6px">${sentence}</p>
    <p class="small">Bars show how each of the model's eight strongest factors moved this square's risk away from the average square (${pct(base)}). ${g("shap")}</p>`;
    h.appendChild(K.figure({ title: `Factors moved the risk from ${pct(base)} to ${pct(p)}`, chart: K.contributions(items, base, p),
      source: "Source: gradient boosting model, spatial cross-validation; TreeSHAP." }));
    wrap.appendChild(h);
  }
  const obs = YEARS.map(y => rec[`ndvi_${y}`][i]);
  const q = k => FC_YEARS.map(y => fcp[`${k}_${y}`][i]);
  const fcDiv = document.createElement("div");
  const q50 = q("q50"), q10 = q("q10"), q90 = q("q90");
  fcDiv.innerHTML = `<h3>Forecast to 2030</h3>`;
  fcDiv.appendChild(K.figure({
    title: `Greenness may reach ${f2(q50[3])} by 2030 (likely ${f2(q10[3])} to ${f2(q90[3])}), against ${f2(obs[4])} before the fire`,
    chart: K.trajectory({ years: YEARS, obs, fcYears: FC_YEARS, q10, q50, q90, pre: obs[4] }),
    source: "Measured: Sentinel-2, late summer. Forecast: quantile random forest, 10th to 90th percentile.",
    table: K.table(["Year", "Measured", "Forecast (likely range)"], [...YEARS.map((y, k) => [y, f2(obs[k]), ""]), ...FC_YEARS.map((y, k) => [y, "", `${f2(q50[k])} (${f2(q10[k])} to ${f2(q90[k])})`])]),
  }));
  fcDiv.insertAdjacentHTML("beforeend", `<p class="small">Based on three summers since the fire. In tests, about 8 in 10 real values one year ahead fell inside the range.</p>`);
  wrap.appendChild(fcDiv);
  setTimeout(() => {
    $("#close-cell")?.addEventListener("click", () => { state.cell = null; redraw(); });
    document.querySelectorAll("[data-move]").forEach(b => b.onclick = () => {
      const [dx, dy] = b.dataset.move.split(",").map(Number); const n = neighbour(i, dx, dy);
      if (n >= 0) selectCell(n, true, `[data-move="${b.dataset.move}"]`);
    });
  });
  return wrap;
}
function neighbour(i, dx, dy) {
  const kx = 111320 * Math.cos(core.lat[i] * Math.PI / 180), ky = 111320;
  let best = -1, bd = 1e9;
  for (let j = 0; j < core.lon.length; j++) {
    if (j === i) continue;
    const ex = (core.lon[j] - core.lon[i]) * kx, ey = (core.lat[j] - core.lat[i]) * ky;
    const along = ex * dx + ey * dy, side = Math.abs(ex * dy - ey * dx);
    if (along < 50 || side > along) continue;
    const d = along + 2 * side;
    if (d < bd) { bd = d; best = j; }
  }
  return bd < 400 ? best : -1;
}
async function selectCell(i, fly, refocus) {
  state.cell = i; openPanel(true);
  if (fly) mapMain.easeTo({ center: [core.lon[i], core.lat[i]], zoom: Math.max(mapMain.getZoom(), 13.5) });
  await redraw();
  if (refocus) document.querySelector(refocus)?.focus();
  else document.querySelector("#cell-detail h2")?.setAttribute("tabindex", "-1"), document.querySelector("#cell-detail h2")?.focus();
}
const cap = s => s.charAt(0).toUpperCase() + s.slice(1);
function fmtVal(f, x) {
  const u = R.shap.units[f];
  if (u === "m") return `${Math.round(x)} m`;
  if (u === "%") return `${Math.round(x)}%`;
  if (u.startsWith("share")) return `${Math.round(x * 100)}%`;
  if (u.startsWith("mm")) return `${Math.round(x)} mm`;
  if (u === "years") return `${Math.round(x)} years`;
  if (u.startsWith("dNBR")) return `${Math.round(x)}`;
  return x.toFixed(2);
}

function bindControls() {
  const p = $("#panel-body");
  p.querySelectorAll("[data-layer]").forEach(b => b.onclick = () => { state.layer = b.dataset.layer; redraw(); });
  p.querySelectorAll("[data-gapYear]").forEach(b => b.onclick = () => { state.gapYear = +b.dataset.gapyear; redraw(); });
  p.querySelectorAll("[data-fcQ]").forEach(b => b.onclick = () => { state.fcQ = b.dataset.fcq; redraw(); });
  $("#year")?.addEventListener("input", e => { state.year = +e.target.value; redraw(); });
  $("#fcYear")?.addEventListener("input", e => { state.fcYear = +e.target.value; redraw(); });
  $("#observed")?.addEventListener("change", e => { state.observed = e.target.checked; redraw(); });
  $("#summer")?.addEventListener("change", e => { state.summer = e.target.value; redraw(); });
  bindTerms();
}

function openPanel(open) {
  const panel = $("#panel"); panel.classList.toggle("collapsed", !open);
  $("#handle").setAttribute("aria-expanded", String(open));
}

/* ---------- replanting ---------- */
let repStarted = false, priority;
async function initReplant() {
  renderReplantPanel();
  if (repStarted) return; repStarted = true;
  priority = await D.pack("priority");
  const per = await D.json("perimeter_jasper.geojson");
  mapRep = await M.createMap("map-replant", { hillshade: R.hillshade, bounds: M.boundsOf(core.lon, core.lat) });
  GR = M.makeGrid(R.grid, core.col, core.row);
  mapRep.on("load", () => {
    M.addCells(mapRep, "rep", GR); M.addPerimeter(mapRep, "perim", per);
    drawReplant(); document.body.dataset.ready = "1";
  });
}
function scores() {
  const w = state.weights, sum = w.risk + w.seed + w.access || 1;
  const n = priority.risk_s.length, out = new Float32Array(n);
  for (let i = 0; i < n; i++) out[i] = (w.risk * priority.risk_s[i] + w.seed * priority.seed_s[i] + w.access * priority.access_s[i]) / sum;
  return out;
}
function drawReplant() {
  if (!mapRep?.getSource("rep")) return;
  const sc = scores();
  M.setValues(mapRep, "rep", GR, sc, rampFn(VIRIDIS, 0, 1));
  $("#legend-replant").innerHTML = `<div class="t">Replanting priority</div><div class="s">Your weights: slow risk ${state.weights.risk}, distance to surviving trees ${state.weights.seed}, closeness to a road or trail ${state.weights.access}.</div>
  <div class="ramp" style="background:${gradientCss(VIRIDIS)}"></div><div class="scale"><span>0 lower</span><span>0.5</span><span>1 higher</span></div>`;
  renderRankList(sc);
}
function renderReplantPanel() {
  const w = state.weights;
  const slider = (k, l, help) => `<div class="field"><label for="w-${k}">${l}: <strong>${w[k]}</strong></label><input id="w-${k}" type="range" min="0" max="3" step="1" value="${w[k]}"><div class="ticks"><span>ignore</span><span>1</span><span>2</span><span>3</span></div><p class="small" style="margin:2px 0 0">${help}</p></div>`;
  $("#replant-body").innerHTML = `<h2>Where would replanting help most?</h2>
  <p class="lede">Three things matter, and you choose how much each counts. Each is scaled from 0 to 1 across the burn.</p>
  ${slider("risk", "Chance of slow recovery", "From the model on the map page.")}
  ${slider("seed", "Far from surviving trees", "Fewer seeds blow in from far away, so natural regrowth tends to be slower.")}
  ${slider("access", "Close to a road or trail", "Planting crews can reach these spots more easily; roads and trails come from Natural Resources Canada's 2018 map.")}
  <div class="btns"><button class="btn primary" id="dl-csv">Download top 500 (CSV)</button><button class="btn" id="dl-geojson">Download top 500 (GeoJSON)</button></div>
  <p class="small">Files list the weights you chose. The ranking is a starting point for a field visit, not a planting plan.</p>
  <h3>Top 25 squares</h3><ol class="rank" id="rank"></ol>`;
  ["risk", "seed", "access"].forEach(k => $(`#w-${k}`).addEventListener("input", e => { state.weights[k] = +e.target.value; renderReplantPanel(); drawReplant(); }));
  $("#dl-csv").onclick = () => exportTop("csv");
  $("#dl-geojson").onclick = () => exportTop("geojson");
  if (priority) renderRankList(scores());
}
function topIdx(sc, n) {
  return Array.from(sc.keys()).filter(i => Number.isFinite(sc[i])).sort((a, b) => sc[b] - sc[a]).slice(0, n);
}
function renderRankList(sc) {
  const ol = $("#rank"); if (!ol) return;
  ol.innerHTML = topIdx(sc, 25).map((i, k) => `<li tabindex="0" data-i="${i}"><span class="n">${k + 1}</span><span>${core.lat[i].toFixed(4)}° N, ${Math.abs(core.lon[i]).toFixed(4)}° W<br><span class="small">${Math.round(priority.seed_dist_m[i])} m to trees · ${Math.round(priority.road_dist_m[i])} m to road or trail</span></span><span class="score">${sc[i].toFixed(2)}</span></li>`).join("");
  ol.querySelectorAll("li").forEach(li => {
    const go = () => { const i = +li.dataset.i; mapRep.flyTo({ center: [core.lon[i], core.lat[i]], zoom: 14.5 }); M.select(mapRep, "rep", core.lon[i], core.lat[i]); };
    li.onclick = go; li.onkeydown = e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); } };
  });
}
function exportTop(kind) {
  const sc = scores(), idx = topIdx(sc, 500), w = state.weights;
  const head = `weights: risk=${w.risk}, seed_distance=${w.seed}, access=${w.access}; source: Jasper Recovery Forecaster`;
  let blob;
  if (kind === "csv") {
    const rows = idx.map((i, k) => [k + 1, core.lat[i].toFixed(6), core.lon[i].toFixed(6), sc[i].toFixed(4), priority.risk_s[i].toFixed(4), priority.seed_s[i].toFixed(4), priority.access_s[i].toFixed(4), Math.round(priority.seed_dist_m[i]), Math.round(priority.road_dist_m[i])].join(","));
    blob = new Blob([`# ${head}\nrank,lat,lon,score,risk_scaled,seed_scaled,access_scaled,seed_distance_m,road_trail_distance_m\n${rows.join("\n")}\n`], { type: "text/csv" });
  } else {
    const fcOut = { type: "FeatureCollection", weights: w, note: head, features: idx.map((i, k) => ({ type: "Feature", geometry: { type: "Point", coordinates: [+core.lon[i].toFixed(6), +core.lat[i].toFixed(6)] },
      properties: { rank: k + 1, score: +sc[i].toFixed(4), risk_scaled: +priority.risk_s[i].toFixed(4), seed_scaled: +priority.seed_s[i].toFixed(4), access_scaled: +priority.access_s[i].toFixed(4), seed_distance_m: Math.round(priority.seed_dist_m[i]), road_trail_distance_m: Math.round(priority.road_dist_m[i]) } })) };
    blob = new Blob([JSON.stringify(fcOut)], { type: "application/geo+json" });
  }
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = `jasper_replanting_top500.${kind}`; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}

/* ---------- methods ---------- */
let methodsDone = false;
function renderMethods() {
  const tab = state.tab || "report";
  const c = R.classifier, rg = R.regressor, bt = R.forecast.backtest_jasper, bc = R.forecast.backtest_chetamon, tr = R.transfer;
  const body = $("#methods-body");
  body.innerHTML = `<h1>How the model works, and how well</h1>
  <div class="tabs" role="tablist">
    <button role="tab" data-tab="report" aria-selected="${tab === "report"}">Report card</button>
    <button role="tab" data-tab="transfer" aria-selected="${tab === "transfer"}">Another fire</button>
    <button role="tab" data-tab="more" aria-selected="${tab === "more"}">Extra tests</button>
  </div><div id="tabpanel" role="tabpanel"></div>`;
  body.querySelectorAll("[data-tab]").forEach(b => b.onclick = () => { state.tab = b.dataset.tab; renderMethods(); });
  const P = $("#tabpanel");
  if (tab === "report") {
    P.innerHTML = `<p class="summary">The model picks out slow-recovering forest well: tested on parts of the burn it never saw, it ranked a slow square above a normal one ${pct(c.main.auc)} of the time. It explains about ${pct(rg.main.r2)} of the differences in how much each square has recovered. It was trained on this one fire, and on another fire nearby it did little better than chance, so it describes Jasper 2024 rather than fires in general. The warning uses fall 2024 information plus how dry summer 2025 was; without that summer's weather its AUC is ${R.fall_2024_only.auc.toFixed(3)}.</p>
    <div class="stat-row">
      <div class="card stat"><div class="label">Ranks slow squares correctly (${term("auc", "AUC")})</div><div class="big-num">${c.main.auc.toFixed(3)}</div><div class="small">logistic regression ${c.lr.auc.toFixed(3)}</div></div>
      <div class="card stat"><div class="label">Recovery explained (${term("r2", "R²")})</div><div class="big-num">${rg.main.r2.toFixed(2)}</div><div class="small">linear regression ${rg.linear.r2.toFixed(2)}</div></div>
      <div class="card stat"><div class="label">Forecast error, one year ahead</div><div class="big-num">${bt.model.mae.toFixed(3)}</div><div class="small">"no change" guess ${bt.persistence.mae.toFixed(3)} (NDVI)</div></div>
    </div>
    <h2>Scores on parts of the map the model never saw</h2>
    <p>All scores use ${term("blockcv", "spatial block cross-validation")}: ${R.cells.blocks} blocks about 2 km across, 10 folds. The cutoff flags the top 25% of squares, the same share as the label, at a probability of ${pct(c.main.cutoff)}.</p>
    <div id="score-tables"></div>
    <div class="grid-2"><div id="cal"></div><div id="conf"></div></div>
    <h2>What mattered most</h2><div id="imp"></div>
    <h2>How good is the forecast?</h2><div id="fcbt"></div>
    <h2>What the model can't tell you</h2>
    <ul>
      <li>Why a square is slow. The factors show what the model leaned on, not what caused the slow recovery.</li>
      <li>Whether it works on other fires. On the 2022 Chetamon fire it was close to a coin flip (see "Another fire").</li>
      <li>What happens after 2030, or after an unusual summer. The forecast rests on three summers here and four at Chetamon.</li>
      <li>Which plants are growing back. Greenness from space can't tell young pine from grass or shrubs.</li>
      <li>Exact spots on the ground. Each square is 100 m across, and roads and trails come from a 2018 map.</li>
      <li>The model's strongest factor, the burn index before the fire, is also part of how the recovery ratio is calculated. Some of its skill comes from that arithmetic.</li>
    </ul>`;
    const tblC = K.table(["Slow to recover (bottom 25%)", "AUC", "Precision", "Recall", "Brier score"],
      [["Gradient boosting (main)", c.main, 1], ["Random forest", c.rf], ["Logistic regression", c.lr]].map(([n, m]) => [n, m.auc.toFixed(3), m.precision.toFixed(2), m.recall.toFixed(2), m.brier.toFixed(3)]));
    tblC.rows[1].classList.add("best");
    const tblR = K.table(["Recovery ratio", "R²", "RMSE"],
      [["Gradient boosting (main)", rg.main], ["Random forest", rg.rf], ["Linear regression", rg.linear], ["Guess the average", rg.mean]].map(([n, m]) => [n, m.r2.toFixed(3), m.rmse.toFixed(3)]));
    tblR.rows[1].classList.add("best");
    $("#score-tables").append(tblC, document.createElement("br"), tblR);
    $("#score-tables").insertAdjacentHTML("beforeend", `<p class="small">The main model beats every comparison model on every score. AUC across the 10 folds ranged from ${c.main.fold_auc.min.toFixed(2)} to ${c.main.fold_auc.max.toFixed(2)}. Using the bottom 20% or 33% instead gives AUC ${R.classifier.sensitivity.lagging_q20.main_auc.toFixed(3)} and ${R.classifier.sensitivity.lagging_q33.main_auc.toFixed(3)}.</p>`);
    $("#cal").appendChild(K.figure({ title: "Predicted chances match what happened", chart: K.calibration(c.main.calibration, "gradient boosting model"),
      source: "Each dot is a tenth of the squares, grouped by predicted chance. Dashed line: perfect match.",
      table: K.table(["Predicted", "Actually slow", "Squares"], c.main.calibration.map(p => [pct(p.pred), pct(p.obs), p.n.toLocaleString()])) }));
    const cm = c.main.confusion;
    $("#conf").innerHTML = `<figure><figcaption>${Math.round(100 * cm.tp / (cm.tp + cm.fn))}% of slow squares were flagged</figcaption>
      <table class="scores" aria-label="Confusion matrix"><thead><tr><th></th><th>Flagged</th><th>Not flagged</th></tr></thead><tbody>
      <tr><td>Actually slow</td><td>${cm.tp.toLocaleString()}</td><td>${cm.fn.toLocaleString()}</td></tr>
      <tr><td>Actually normal</td><td>${cm.fp.toLocaleString()}</td><td>${cm.tn.toLocaleString()}</td></tr></tbody></table>
      <p class="chart-src">Counts of squares at the ${pct(c.main.cutoff)} cutoff, spatial cross-validation.</p></figure>`;
    $("#imp").appendChild(K.figure({ title: `${R.importance[0].label} and ${R.importance[1].label.toLowerCase()} shaped the risk most`,
      chart: K.bars(R.importance.slice(0, 12).map(r => ({ label: r.label, v: r.mean_abs_shap * 100 })), { digits: 1, unit: " pts", valueLabel: "average effect on risk (percentage points)" }),
      source: "Mean absolute TreeSHAP value across all squares, gradient boosting model. 12 of 43 factors shown." }));
    $("#fcbt").appendChild(K.figure({ title: "The forecast beat simple guesses one and two years ahead",
      chart: K.bars([
        { label: "Model, 1 year ahead (Jasper 2026)", v: bt.model.mae },
        { label: "No change, 1 year ahead", v: bt.persistence.mae, colour: "var(--axis)" },
        { label: "Fitted curve, 1 year ahead", v: bt.log_curve.mae, colour: "var(--axis)" },
        { label: "Model, 2 years ahead (Chetamon)", v: bc["2026"].model.mae },
        { label: "No change, 2 years ahead", v: bc["2026"].persistence.mae, colour: "var(--axis)" },
      ], { digits: 3, valueLabel: "average error in greenness (NDVI)" }),
      source: "Jasper: 2026 predicted from 2025, spatial cross-validation. Chetamon: 2025 and 2026 predicted from 2024 by a model that never saw Chetamon after 2024." }));
    $("#fcbt").insertAdjacentHTML("beforeend", `<p>The likely range held ${pct(bt.model.coverage_10_90)} of real values one year ahead and ${pct(bc["2026"].model.coverage_10_90)} two years ahead, close to the 80% it aims for. Typical forecast greenness for 2030 is ${f2(R.forecast.median_by_year["2030"])}, against ${f2(R.forecast.observed_median["2023"])} before the fire.</p>`);
  }
  if (tab === "transfer") {
    const a = tr.class_main.jasper_cv.auc, b = tr.class_main.chetamon.auc;
    P.innerHTML = `<p class="summary">Trained on the 2024 Jasper fire and tested on the 2022 Chetamon fire, the model's skill dropped from ${a.toFixed(2)} to ${b.toFixed(2)} on the ${term("auc", "AUC")} scale, where 0.5 is a coin flip. In plain terms: what it learned here mostly doesn't carry over, even to a fire 6 km away in the same park.</p>
    <div class="grid-2"><div id="tr-bars"></div><div><h3 style="margin-top:14px">Where it went wrong at Chetamon</h3><div class="mini-map" id="map-chet"></div><div class="legend" id="legend-chet" style="position:static;width:auto;box-shadow:none;margin-top:8px"></div></div></div>
    <h2>Why the drop matters</h2>
    <p>Chetamon burned in September and October 2022, so its severity was measured the next summer, and its "two summers later" is 2024. Both fires are in the same park, so this tests a new fire, not a new region. The models here use only what is known right after a fire (${tr.features.length} factors), because Chetamon has no matching climate years. A manager using this on a new fire would need local data first.</p>`;
    $("#tr-bars").appendChild(K.figure({ title: "Skill fell close to chance on the second fire",
      chart: K.bars([
        { label: "Gradient boosting, Jasper", v: a }, { label: "Gradient boosting, Chetamon", v: b, colour: "var(--pos)" },
        { label: "Random forest, Jasper", v: tr.class_rf.jasper_cv.auc }, { label: "Random forest, Chetamon", v: tr.class_rf.chetamon.auc, colour: "var(--pos)" },
        { label: "Logistic, Jasper", v: tr.class_lr.jasper_cv.auc }, { label: "Logistic, Chetamon", v: tr.class_lr.chetamon.auc, colour: "var(--pos)" },
      ], { max: 1, digits: 2, valueLabel: "AUC (0.5 = coin flip)" }),
      source: `Jasper: spatial cross-validation. Chetamon: trained on all of Jasper, ${tr.n_chetamon.toLocaleString()} squares tested. Recovery ratio R² on Chetamon: ${tr.reg_main.chetamon.r2.toFixed(1)}.` }));
    initChetamon();
  }
  if (tab === "more") {
    const o = R.one_summer_comparison;
    const seed = R.scenarios.cases.filter(s => s.climate === "observed");
    P.innerHTML = `<h2>One summer of regrowth images makes the warning much sharper, but later</h2>
    <p>Adding the summer 2025 greenness and burn index raises the scores to AUC ${o.auc.toFixed(3)} and R² ${o.r2.toFixed(2)}. That model can only warn a year after the fire, and much of its skill comes from regrowth it can already see. The main model on this site uses no images after fall 2024. It does use how dry summer 2025 was, so its warning comes after the first summer, not the day the fire ends.</p>
    <h2>Without the first summer's weather, the warning is almost as good</h2>
    <p>Using only what was known in fall 2024, with no summer 2025 weather at all, the scores are AUC ${R.fall_2024_only.auc.toFixed(3)} and R² ${R.fall_2024_only.r2.toFixed(2)}, against ${c.main.auc.toFixed(3)} and ${rg.main.r2.toFixed(2)} for the main model. That is the score for a warning issued in the fall of the fire year.</p>
    <h2>Moving surviving trees closer gives a result we don't trust</h2>
    <p>In the model, shrinking the distance to surviving trees slightly <em>raises</em> the chance of slow recovery, which is the opposite of what foresters expect. Squares far from surviving trees sit in the middle of the hardest-burned patches, where the burn index fell the most, so the recovery ratio can climb faster there. We think this reflects how the ratio is calculated, not how seeds spread, so this control is kept off the main map.</p>
    <div id="seed-bars"></div>
    <h2>The summer what-if goes beyond the data</h2>
    <p>From 2000 to 2025, summer moisture across the area swung from ${Math.round(Math.min(...Object.values(R.scenarios.climate.anomaly_by_year_mm)))} to +${Math.round(Math.max(...Object.values(R.scenarios.climate.anomaly_by_year_mm)))} mm against normal. The model only saw the small differences between places within one dry summer, 2025. The dry, average and wet cases (${Math.round(R.scenarios.climate.dry_mm)}, 0 and +${Math.round(R.scenarios.climate.wet_mm)} mm) are guesses outside that range.</p>`;
    $("#seed-bars").appendChild(K.figure({ title: "Closer trees raised predicted risk, which points the wrong way",
      chart: K.divergingBars(seed.filter(s => s.seed_shift_m !== 0).map(s => ({ label: `Trees ${Math.abs(s.seed_shift_m)} m ${s.seed_shift_m < 0 ? "closer" : "farther"}`, v: s.mean_risk_change * 100 })), { digits: 1, unit: " pts", valueLabel: "average change in chance of slow recovery (percentage points)" }),
      source: "Every square's distance to surviving trees shifted by the same amount; gradient boosting model trained on all squares.",
      table: K.table(["Shift", "Average change (points)"], seed.map(s => [`${s.seed_shift_m} m`, (s.mean_risk_change * 100).toFixed(2)])) }));
  }
  bindTerms();
}

let chetMap;
async function initChetamon() {
  const [ch, per] = await Promise.all([D.pack("chetamon"), D.json("perimeter_chetamon.geojson")]);
  if (chetMap) chetMap.remove();
  chetMap = await M.createMap("map-chet", { hillshade: R.hillshade, bounds: M.boundsOf(ch.lon, ch.lat) });
  const GC = M.makeGrid(R.grid_chetamon, ch.col, ch.row);
  chetMap.on("load", () => {
    M.addCells(chetMap, "chet", GC); M.addPerimeter(chetMap, "cp", per);
    M.setValues(chetMap, "chet", GC, ch.ratio_err, rampFn(DIVERGING, -0.6, 0.6));
    document.body.dataset.ready = "1";
  });
  $("#legend-chet").innerHTML = `<div class="t">Predicted minus actual recovery ratio</div><div class="s">Red: the model expected more recovery than happened. Blue: less.</div>
  <div class="ramp" style="background:${gradientCss(DIVERGING)}"></div><div class="scale"><span>−0.6 too low</span><span>0</span><span>+0.6 too high</span></div>`;
}

/* ---------- about ---------- */
function renderAbout() {
  $("#about-body").innerHTML = `<h1>About this project</h1>
  <p class="summary">A student project for the STEM Fellowship National High School Big Data &amp; AI Challenge, 2026–27. It uses only open satellite, forest and climate data.</p>
  <h2>What we asked</h2>
  <p>Main question: after the 2024 Jasper wildfire, does forest grow back more slowly on hotter, drier ground, and can a computer model using only what was known in fall 2024 pick out the patches that would still be behind in 2026?</p>
  <ol>
    <li>How did ${g("ndvi")} and the ${g("nbr")} change from 2023 to 2026 at each level of burn severity?</li>
    <li>Do sunnier, hotter slopes recover more slowly when the fire and the forest before it were the same?</li>
    <li>Did dry summers in 2025 and 2026 slow recovery beyond what the land itself explains?</li>
    <li>Can a model flag the slow patches using what was known in fall 2024 plus how dry the first summer was? (This site's map answers this one.)</li>
    <li>Do plant sightings shared by the public on iNaturalist agree with the satellite picture?</li>
  </ol>
  <h2>Who made it</h2>
  <p>Eason Zhang and teammates, as an entry in the 2026–27 STEM Fellowship challenge. The full team credit will appear here once it is confirmed.</p>
  <h2>Data and licences</h2>
  <ul>
    <li>Sentinel-2 satellite images, European Space Agency Copernicus programme (free and open).</li>
    <li>Fire perimeters: Canadian National Burned Area Composite, Natural Resources Canada (Open Government Licence – Canada).</li>
    <li>Forest before the fire: SCANFI 2020, Canadian Forest Service (Open Government Licence – Canada).</li>
    <li>Elevation and terrain map: Copernicus DEM GLO-30.</li>
    <li>Climate: Daymet (NASA ORNL DAAC) and ERA5-Land (Copernicus Climate Change Service).</li>
    <li>Roads and trails: CanVec 1:50,000, Natural Resources Canada, 2018 edition (Open Government Licence – Canada).</li>
    <li>Satellite background map: Sentinel-2 cloudless 2023 by EOX IT Services GmbH (CC BY-NC-SA 4.0).</li>
    <li>Map software: MapLibre GL JS (BSD licence).</li>
  </ul>
  <h2>Method in brief</h2>
  <p>The burned forest is split into ${R.cells.total.toLocaleString()} squares of 100 m. For each, we measured greenness and a burn index every late summer from 2019 to 2026. A gradient boosting model learns which squares end up slow to recover. It uses what was known in fall 2024 (burn severity, terrain, the forest before the fire) plus how dry summer 2025 was in each spot. A second model forecasts greenness a year at a time to 2030. Every number on this site is rebuilt by one script in the project's code repository.</p>
  <p><a href="https://github.com/EasonZhang416/jasper-recovery-forecaster">Code and data on GitHub</a> · Manuscript: [link when published]</p>
  <p class="small">This site uses no cookies, analytics or tracking. Your theme choice is saved only in your own browser.</p>`;
}

/* ---------- glossary popover ---------- */
function bindTerms() {
  document.querySelectorAll(".term").forEach(b => {
    if (b.dataset.bound) return; b.dataset.bound = "1";
    b.setAttribute("aria-haspopup", "dialog");
    b.addEventListener("click", e => {
      e.stopPropagation();
      const [t, d] = GLOSSARY[b.dataset.term]; const pop = $("#pop");
      pop.innerHTML = `<strong>${t}</strong>${d}`; pop.hidden = false;
      const r = b.getBoundingClientRect();
      pop.style.left = `${Math.max(8, Math.min(innerWidth - 316, r.left))}px`;
      pop.style.top = `${r.bottom + 6 + 200 > innerHeight ? Math.max(8, r.top - pop.offsetHeight - 6) : r.bottom + 6}px`;
      pop.setAttribute("aria-label", t);
    });
  });
}
document.addEventListener("click", () => { $("#pop").hidden = true; });
document.addEventListener("keydown", e => { if (e.key === "Escape") { $("#pop").hidden = true; } });

/* ---------- tour ---------- */
let tourIdx = 0;
function showTour(i) {
  tourIdx = i; const [t, x] = TOUR[i];
  $("#tour").hidden = false;
  $("#tour-step").textContent = `Step ${i + 1} of ${TOUR.length}`;
  $("#tour-title").textContent = t; $("#tour-text").textContent = x;
  $("#tour-back").disabled = i === 0;
  $("#tour-next").textContent = i === TOUR.length - 1 ? "Start exploring" : "Next";
  $("#tour-next").focus();
}
function endTour() { $("#tour").hidden = true; try { localStorage.setItem("tourDone", "1"); } catch (e) { /* ignore */ } }
$("#tour-next").onclick = () => tourIdx < TOUR.length - 1 ? showTour(tourIdx + 1) : endTour();
$("#tour-back").onclick = () => tourIdx > 0 && showTour(tourIdx - 1);
$("#tour-skip").onclick = endTour;
$("#tour").addEventListener("keydown", e => { if (e.key === "Escape") endTour(); });
$("#tour-link").onclick = e => { e.preventDefault(); showTour(0); };

/* ---------- start ---------- */
$("#theme-btn").onclick = () => { setTheme(currentTheme() === "dark" ? "light" : "dark"); if (state.view === "methods") renderMethods(); };
$("#menu-btn").onclick = () => { const n = $("#nav"); n.classList.toggle("open"); $("#menu-btn").setAttribute("aria-expanded", n.classList.contains("open")); };
$("#handle").onclick = () => openPanel($("#panel").classList.contains("collapsed"));
document.querySelector("#panel-replant .handle").onclick = () => { const p = $("#panel-replant"); p.classList.toggle("collapsed"); };
document.querySelectorAll("[data-basemap]").forEach(b => b.onclick = () => {
  state.basemap = b.dataset.basemap; document.querySelectorAll("[data-basemap]").forEach(x => x.setAttribute("aria-pressed", String(x === b)));
  M.setBasemap(mapMain, state.basemap);
});
window.addEventListener("hashchange", () => { readHash(); showView(); redraw(); });

(async function start() {
  readHash(); updateThemeBtn();
  [R, core] = await Promise.all([D.report(), D.pack("core")]);
  M.lib().catch(() => {}); // start fetching the map library once the data is in
  document.querySelectorAll("[data-basemap]").forEach(x => x.setAttribute("aria-pressed", String(x.dataset.basemap === state.basemap)));
  showView();
  if (state.panelOpen || innerWidth > 760) openPanel(true);
  if (state.view === "replant" && (state.panelOpen || innerWidth > 760)) $("#panel-replant").classList.remove("collapsed");
  if (Number.isFinite(state.tourStep)) showTour(state.tourStep);
  else { let done = false; try { done = localStorage.getItem("tourDone") === "1"; } catch (e) { /* ignore */ } if (!done && !location.hash.includes("notour")) showTour(0); }
  if (state.view !== "map" && state.view !== "replant") document.body.dataset.ready = "1";
})();
