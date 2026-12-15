import * as D from "./data.js";
import * as M from "./map.js";
import * as K from "./charts.js";
import * as X from "./exports.js";
import * as V from "./visits.js";
import { VIRIDIS, CIVIDIS, DIVERGING, gradientCss, rampFn, catFn } from "./colour.js";
import { GLOSSARY, TOUR } from "./text.js";

const $ = s => document.querySelector(s);
const pct = K.pctTxt;
const pctN = v => `${Math.round(v * 100)}%`;
const f2 = v => Number.isFinite(v) ? v.toFixed(2) : "–";
const f3 = v => Number.isFinite(v) ? v.toFixed(3) : "–";
const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const SEV_WORDS = ["unburned", "low", "moderate", "high", "extreme"];
const YEARS = [2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026];
const FC_YEARS = [2027, 2028, 2029, 2030];
const SUMMERS = { observed: "As it happened", drier: "A bit drier", wetter: "A bit wetter" };
const VIEWS = ["map", "replant", "visits", "methods", "about"];
const ALLOWED = {
  layer: ["greenness", "gap", "risk", "forecast"], summer: Object.keys(SUMMERS), fcQ: ["q10", "q50", "q90"],
  basemap: ["satellite", "terrain"], tab: ["report", "checks", "transfer", "more"],
};
const RANGES = { year: [2019, 2026], gapYear: [2024, 2026], fcYear: [2027, 2030] };
const DEFAULTS = { layer: "greenness", year: 2026, gapYear: 2026, fcYear: 2030, fcQ: "q50", summer: "observed", basemap: "satellite", tab: "report" };

const state = {
  view: "map", ...DEFAULTS, observed: false, cell: null,
  weights: { risk: 1, seed: 1, access: 1 }, spread: true,
};

let R, core, mapMain, mapRep, G, GR, mapReady = null;
const g = (key) => `<button type="button" class="term" data-term="${key}" aria-expanded="false" aria-controls="pop">${GLOSSARY[key][0].replace(/ \(.*\)/, "").toLowerCase()}</button>`;
const term = (key, text) => `<button type="button" class="term" data-term="${key}" aria-expanded="false" aria-controls="pop">${text}</button>`;

/* ---------- routing, and state kept in the address so a view can be shared ---------- */
function readHash() {
  const [path, q] = location.hash.replace(/^#\/?/, "").split("?");
  state.view = VIEWS.includes(path) ? path : "map";
  const p = new URLSearchParams(q || "");
  for (const k of Object.keys(ALLOWED)) state[k] = p.has(k) && ALLOWED[k].includes(p.get(k)) ? p.get(k) : DEFAULTS[k];
  for (const [k, [lo, hi]] of Object.entries(RANGES)) {
    const v = p.has(k) ? Math.round(+p.get(k)) : NaN;
    state[k] = Number.isFinite(v) && v >= lo && v <= hi ? v : DEFAULTS[k];
  }
  const c = p.has("cell") ? Math.round(+p.get("cell")) : NaN;
  state.cell = Number.isFinite(c) && c >= 0 ? c : null; // checked against the data in start()
  state.observed = p.get("observed") === "1";
  if (p.has("theme") && ["light", "dark"].includes(p.get("theme"))) setTheme(p.get("theme"), false);
  if (p.has("panel")) state.panelOpen = p.get("panel") === "open";
  const t = p.has("tour") ? Math.round(+p.get("tour")) : NaN;
  state.tourStep = Number.isFinite(t) && t >= 0 && t < TOUR.length ? t : undefined;
}

let writing = false;
function writeHash() {
  const s = state, p = new URLSearchParams();
  if (s.view === "map") {
    for (const k of ["layer", "fcQ", "basemap"]) if (s[k] !== DEFAULTS[k]) p.set(k, s[k]);
    if (s.layer === "risk" && s.summer !== DEFAULTS.summer) p.set("summer", s.summer); // what-ifs exist only on the risk layer
    for (const k of ["year", "gapYear", "fcYear"]) if (s[k] !== DEFAULTS[k]) p.set(k, s[k]);
    if (s.observed) p.set("observed", "1");
    if (Number.isFinite(s.cell)) p.set("cell", s.cell);
  }
  if (s.view === "methods" && s.tab !== DEFAULTS.tab) p.set("tab", s.tab);
  if (location.hash.includes("notour")) p.set("notour", "");
  const h = `#/${s.view}${p.toString() ? "?" + p.toString().replace(/=(&|$)/g, "$1") : ""}`;
  if (h !== location.hash) { writing = true; history.replaceState(null, "", h); writing = false; }
}

function showView() {
  document.querySelectorAll(".view").forEach(v => v.classList.toggle("active", v.id === `view-${state.view}`));
  document.querySelectorAll(".nav a[data-view]").forEach(a => a.toggleAttribute("aria-current", a.dataset.view === state.view));
  if (state.view === "map") { initMain(); mapMain?.resize(); }
  if (state.view === "replant") { initReplant(); mapRep?.resize(); }
  if (state.view === "visits") V.show();
  if (state.view === "methods") renderMethods();
  if (state.view === "about") renderAbout();
  closeMenu();
}

/* ---------- keep keyboard focus where it was when part of the page is rebuilt ---------- */
function focusKey(el) {
  if (!el || el === document.body) return null;
  if (el.id) return `#${CSS.escape(el.id)}`;
  for (const a of el.attributes) if (a.name.startsWith("data-") && a.name !== "data-bound") return `[${a.name}="${CSS.escape(a.value)}"]`;
  return null;
}
async function keepFocus(fn) {
  const key = focusKey(document.activeElement);
  await fn();
  if (key) document.querySelector(key)?.focus({ preventScroll: true });
}

/* ---------- errors ---------- */
function showError(msg) {
  const b = $("#error");
  b.querySelector("p").textContent = msg;
  b.hidden = false;
}
D.onError(e => showError(`Some of the map's data didn't load (${e.message}). Check your connection and try again.`));
$("#error-retry").onclick = () => location.reload();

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

/* ---------- one source for risk numbers: map, card, flag, picker and legend all use these ----------
   A what-if is active only on the risk layer with "what actually happened" off. Everywhere else the
   card, flag and explanation show the as-it-happened (baseline) risk, so they always agree. */
const activeSummer = () => (state.layer === "risk" && !state.observed) ? state.summer : "observed";
const scenarioCase = () => R.scenarios.cases.find(c => c.id === `${activeSummer()}_0`);
async function riskValues() {
  const summer = activeSummer();
  const r = await D.pack("risk");
  if (summer === "observed") return r.p_main;
  const d = (await D.pack("scenarios"))[`dprob_${summer}_0`];
  // Baseline and what-if come from the same cross-validation model, so the sum is already a probability.
  return r.p_main.map((v, i) => Math.min(1, Math.max(0, v + d[i])));
}
const isFlagged = p => Number.isFinite(p) && p >= R.classifier.main.cutoff;

/* ---------- map layers ---------- */
async function layerValues() {
  const s = state;
  if (s.layer === "greenness") {
    if (s.year === 2026) return core.ndvi_2026;
    return (await D.pack("recovery"))[`ndvi_${s.year}`];
  }
  if (s.layer === "gap") return s.gapYear === 2026 ? core.gap_adj_2026 : (await D.pack("recovery"))[`gap_adj_${s.gapYear}`];
  if (s.layer === "risk") return s.observed ? (await D.pack("risk")).label : riskValues();
  if (s.layer === "forecast") return (await D.pack("forecast"))[`${s.fcQ}_${s.fcYear}`];
}

function layerStyle() {
  const s = state;
  if (s.layer === "greenness" || s.layer === "forecast")
    return { fn: rampFn(VIRIDIS, 0, 0.9), ramp: VIRIDIS, lo: "0 NDVI (bare)", hi: "0.9 NDVI (very green)", mid: "0.45" };
  if (s.layer === "gap")
    return { fn: rampFn(CIVIDIS, 0, 0.6), ramp: CIVIDIS, lo: "0 caught up", hi: "0.6 far behind", mid: "0.3" };
  if (s.layer === "risk" && s.observed)
    return { fn: catFn({ 1: CIVIDIS[9], 0: CIVIDIS[1] }), cats: [[CIVIDIS[9], "Slow to recover by 2026"], [CIVIDIS[1], "Recovering at a normal pace"]] };
  return { fn: rampFn(CIVIDIS, 0, 1), ramp: CIVIDIS, lo: "0%", hi: "100%", mid: "50%" };
}

function legendHtml() {
  const s = state, st = layerStyle();
  let t, sub, flag = "";
  if (s.layer === "greenness") { t = `Greenness, late summer ${s.year}`; sub = `Late-summer ${g("ndvi")} measured by the Sentinel-2 satellites, ${s.year < 2024 ? "before the fire" : s.year === 2024 ? "a few weeks after the fire" : s.year === 2025 ? "one summer after the fire" : "two summers after the fire"}.`; }
  if (s.layer === "gap") { t = `How far behind unburned forest, ${s.gapYear}`; sub = `Drop in greenness since 2023, minus the change in matched ${term("control", "unburned forest")} over the same years.`; }
  if (s.layer === "risk") {
    t = s.observed ? "What actually happened by 2026" : "Chance of being slow to recover";
    const share = activeSummer() === "observed" ? R.classifier.main.flagged_share : scenarioCase().flagged_share;
    sub = s.observed ? `${term("slow", "Slow to recover")} = bottom 25% of recovery among spots that burned as hard.`
      : `${term("slow", "Slow")} = bottom 25% within its burn severity. Squares at ${pctN(R.classifier.main.cutoff)} or more are flagged.`;
    if (!s.observed) flag = `<div class="s scen">${pctN(share)} of squares flagged${activeSummer() !== "observed" ? `. What-if: <strong>${SUMMERS[s.summer]}</strong> summer 2025, model sensitivity only` : ""}.</div>`;
  }
  if (s.layer === "forecast") {
    t = `Forecast greenness, summer ${s.fcYear}`;
    const sup = R.forecast.horizon_support?.[String(s.fcYear)];
    sub = `${{ q50: "Middle estimate", q10: "Low end of the likely range", q90: "High end of the likely range" }[s.fcQ]}. Not measured: a forecast.${sup && !sup.tested_by.length ? " An extrapolation: no past test reaches this far at this stage of recovery." : ""}`;
  }
  const body = st.cats
    ? `<div class="cats">${st.cats.map(([c, l]) => `<div class="cat"><span class="sw" style="background:${c}"></span>${l}</div>`).join("")}</div>`
    : `<div class="ramp" style="background:${gradientCss(st.ramp)}"></div><div class="scale"><span>${st.lo}</span><span>${st.mid}</span><span>${st.hi}</span></div>`;
  return `<div class="t">${t}</div><div class="s">${sub}</div>${flag}${body}<div class="s" style="margin:6px 0 0">The dashed line marks the edge of the fire, and each square is 100 m across.</div>`;
}

let drawSeq = 0;
async function redrawMap() {
  writeHash();
  $("#legend").innerHTML = legendHtml(); bindTerms();
  if (!mapMain?.getSource("cells")) return;
  const seq = ++drawSeq, layer = state.layer;
  const vals = await layerValues();
  if (seq !== drawSeq || layer !== state.layer) return; // a newer request has started
  M.setValues(mapMain, "cells", G, vals, layerStyle().fn);
  M.select(mapMain, "cells", G, Number.isFinite(state.cell) ? state.cell : -1);
}
async function redraw() {
  if (previewOn && !isDefaultView()) { $("#map-preview").hidden = true; startMain(); }
  await keepFocus(async () => { await redrawMap(); await renderPanel(); });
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
function showPreview() {
  const pv = $("#map-preview"), img = pv.querySelector("img");
  if (!img.src) img.src = img.dataset.src;
  pv.hidden = false;
}
async function initMain() {
  if (mainStarted) return; mainStarted = true;
  await renderPanel(); $("#legend").innerHTML = legendHtml(); bindTerms();
  if (innerWidth <= 760 && isDefaultView() && !location.hash.includes("live")) {
    previewOn = true;
    showPreview(); $("#map-loading").hidden = true;
    const pv = $("#map-preview");
    const go = () => startMain();
    pv.addEventListener("click", go, { once: true });
    pv.addEventListener("touchstart", go, { once: true, passive: true });
    pv.addEventListener("wheel", go, { once: true, passive: true });
    document.body.dataset.ready = "1";
    return;
  }
  await startMain();
}
function webglOk() {
  try { const c = document.createElement("canvas"); return !!(c.getContext("webgl2") || c.getContext("webgl")); } catch (e) { return false; }
}
function noLiveMap(why) {
  $("#map-loading").hidden = true;
  showPreview(); $("#map-preview").disabled = true;
  $("#map-preview .map-preview-cta").textContent = why;
  document.body.dataset.ready = "1";
}
// Resolves once the live map can draw cells (or right away if it never will).
function startMain() {
  if (mapReady) return mapReady;
  mapReady = (async () => {
    if (!webglOk()) { noLiveMap("This browser can't show the live map (WebGL is off). The panel still works."); return false; }
    if (previewOn) $("#map-loading").hidden = false;
    try {
      const per = await D.json("perimeter_jasper.geojson");
      mapMain = await M.createMap("map", { hillshade: R.hillshade, bounds: M.boundsOf(core.lon, core.lat) });
    } catch (e) {
      noLiveMap("The live map couldn't load. The panel still works.");
      showError(`The map couldn't load (${e.message}).`);
      return false;
    }
    let readyForTerrain = false, failedTiles = 0, onReady;
    const styleReady = new Promise(resolve => { onReady = resolve; });
    mapMain.once("load", onReady);
    mapMain.once("style.load", onReady);
    if (mapMain.getLayer("sat")) onReady();
    const fallBack = () => {
      if (failedTiles < 2 || state.basemap !== "satellite" || !readyForTerrain) return;
      state.basemap = "terrain";
      M.setBasemap(mapMain, state.basemap);
      document.querySelectorAll("[data-basemap]").forEach(x => x.setAttribute("aria-pressed", String(x.dataset.basemap === state.basemap)));
      $("#tile-message").hidden = false;
      writeHash();
    };
    mapMain.on("error", e => {
      if (e.sourceId === "sat" || String(e.error?.message).includes("tiles.maps.eox.at")) {
        failedTiles++;
        if (mapMain.getLayer("sat")) onReady();
        fallBack();
      } else console.error(e.error || e);
    });
    G = M.makeGrid(R.grid, core.col, core.row);
    await styleReady;
    M.addCells(mapMain, "cells", G);
    M.addPerimeter(mapMain, "perim", await D.json("perimeter_jasper.geojson"));
    M.setBasemap(mapMain, state.basemap);
    readyForTerrain = true; fallBack();
    $("#map-loading")?.remove();
    if (previewOn) { $("#map-preview").remove(); previewOn = false; }
    if (Number.isFinite(state.cell)) mapMain.jumpTo({ center: [core.lon[state.cell], core.lat[state.cell]], zoom: 13.5 });
    mapMain.on("click", e => { const i = M.cellAt(G, e.lngLat.lng, e.lngLat.lat); if (i >= 0) selectCell(i, false); });
    mapMain.on("mousemove", e => { mapMain.getCanvas().style.cursor = M.cellAt(G, e.lngLat.lng, e.lngLat.lat) >= 0 ? "pointer" : ""; });
    await redrawMap();
    document.body.dataset.ready = "1";
    return true;
  })();
  return mapReady;
}

function seg(name, options, current, label) {
  return `<div class="seg" role="group" aria-label="${label}">${options.map(([v, l]) => `<button type="button" data-${name.toLowerCase()}="${v}" aria-pressed="${String(v) === String(current)}">${l}</button>`).join("")}</div>`;
}

function controlsHtml() {
  const s = state;
  let c = `<h1 class="h2">How is the forest growing back?</h1>
  <p class="lede">The July 2024 fire burned ${Math.round(R.cells.total / 100).toLocaleString()} km² of the forest we follow here, split into ${R.cells.total.toLocaleString()} squares. Typical ${g("ndvi")} fell from ${f2(R.forecast.observed_median["2023"])} to ${f2(R.forecast.observed_median["2024"])}. By 2026 it had climbed back to ${f2(R.forecast.observed_median["2026"])}, about halfway to where it started.</p>
  <div class="field"><span class="label" id="lbl-layer">Show on the map</span>
  ${seg("layer", [["greenness", "Greenness"], ["gap", "Still behind"], ["risk", "Slow-recovery risk"], ["forecast", "Forecast"]], s.layer, "Show on the map").replace('class="seg"', 'class="seg seg-2"')}</div>`;
  if (s.layer === "greenness") c += `<div class="field"><label for="year">Year: <strong id="year-val">${s.year}</strong></label>
    <input id="year" type="range" min="2019" max="2026" step="1" value="${s.year}" aria-valuetext="${s.year}"><div class="ticks" aria-hidden="true">${YEARS.map(y => `<span>${y === 2024 ? "fire" : String(y).slice(2)}</span>`).join("")}</div></div>`;
  if (s.layer === "gap") c += `<div class="field"><span class="label">Year</span>${seg("gapYear", [[2024, "2024"], [2025, "2025"], [2026, "2026"]], s.gapYear, "Year")}</div>`;
  if (s.layer === "risk") c += `<div class="field"><label class="switch"><input type="checkbox" id="observed" ${s.observed ? "checked" : ""}> Show what actually happened by 2026</label></div>
    <p class="small">This map is rebuilt after the fact: some of the model's inputs were published after the fire, so it shows what this fire can teach, not a warning that existed in fall 2024. ${term("retro", "Why?")}</p>`;
  if (s.layer === "forecast") c += `<div class="field"><label for="fcYear">Forecast for summer <strong id="fcYear-val">${s.fcYear}</strong></label>
    <input id="fcYear" type="range" min="2027" max="2030" step="1" value="${s.fcYear}" aria-valuetext="${s.fcYear}"><div class="ticks" aria-hidden="true">${FC_YEARS.map(y => `<span>${y}</span>`).join("")}</div></div>
    <div class="field"><span class="label">Show</span>${seg("fcQ", [["q10", "Low end"], ["q50", "Middle"], ["q90", "High end"]], s.fcQ, "Show")}</div>
    <p class="small">${fcCoverageText()} Treat the ${g("band")} as the answer, not the middle number.</p>`;
  if (s.layer === "risk" && !s.observed) c += `<div class="field"><label for="summer">What if summer 2025 had been…</label>
    <select id="summer">${Object.entries(SUMMERS).map(([k, l]) => `<option value="${k}" ${k === s.summer ? "selected" : ""}>${l}</option>`).join("")}</select></div>
    ${s.summer !== "observed" ? `<div class="note" role="note"><strong>Model sensitivity, not a climate forecast.</strong> Each square's summer 2025 moisture is moved ${R.scenarios.moisture.applied_shift_mm.toFixed(1)} mm ${s.summer === "drier" ? "drier" : "wetter"} (one standard deviation, ${R.scenarios.moisture.requested_shift_mm.toFixed(2)} mm, rounded to 0.1 mm), then held inside the range seen by the model that scores it. The model learned this factor from differences between places in one summer (it tracks elevation closely), so this shows how much the map leans on it, not what a different summer would have done.</div>` : ""}`;
  return c;
}

function fcCoverageText() {
  const cv = R.forecast.coverage_by_horizon, words = { 1: "one year", 2: "two years", 3: "three years" };
  const parts = Object.keys(cv).sort().map(h => `${cv[h].min === cv[h].max ? pctN(cv[h].min) : `${pctN(cv[h].min)} to ${pctN(cv[h].max)}`} ${words[h] || `${h} years`} ahead`);
  const untested = Object.entries(R.forecast.horizon_support || {}).filter(([, v]) => !v.tested_by.length).map(([y]) => y);
  return `In backtests trained only on recovery observed before each test's start date, the likely range held ${parts.join(", ")} of real values, not a steady 80%. (Those backtests still use the 2026 fire outline and later image rules to choose squares, so they are replays, not forecasts issued at the time.)${untested.length ? ` ${untested.join(" and ")} are extrapolations: no past test covers that stage of recovery.` : ""}`;
}

async function renderPanel() {
  const body = $("#panel-body");
  const html = controlsHtml();
  if (!Number.isFinite(state.cell)) {
    body.innerHTML = html + `<div class="card" style="margin-top:18px"><strong>Tap a square</strong> on the map to see its numbers, why the model rated it the way it did, and its forecast.
    <div class="btns" style="margin-bottom:0"><button type="button" class="btn" id="pick-high">Show the highest-risk square</button><button type="button" class="btn" id="pick-low">Show the lowest-risk square</button></div></div>`;
    bindControls();
    const pick = async (hi) => {
      const v = await riskValues(); let best = -1, bv = hi ? -1 : 2;
      for (let i = 0; i < v.length; i++) { const x = v[i]; if (Number.isFinite(x) && (hi ? x > bv : x < bv)) { bv = x; best = i; } }
      selectCell(best, true);
    };
    $("#pick-high").onclick = () => pick(true); $("#pick-low").onclick = () => pick(false);
    return;
  }
  body.innerHTML = html + `<div id="cell-detail"><p class="small" role="status">Loading this square…</p></div>`;
  bindControls();
  await refreshCell();
}
let cellSeq = 0;
async function refreshCell() {
  const old = $("#cell-detail"); if (!old || !Number.isFinite(state.cell)) return;
  const seq = ++cellSeq;
  try {
    const fresh = await cellDetail(state.cell);
    if (seq !== cellSeq) return; // a newer selection or layer change is rendering
    fresh.dataset.state = `${state.cell}|${state.layer}|${activeSummer()}`;
    $("#cell-detail")?.replaceWith(fresh);
  } catch (e) {
    $("#cell-detail").innerHTML = `<p class="small" role="alert">This square's details didn't load. <button type="button" class="btn" id="cell-retry">Try again</button></p>`;
    $("#cell-retry").onclick = () => redraw();
  }
  bindTerms();
}

async function cellDetail(i) {
  const [rec, risk, ex, fcp, pr] = await Promise.all([D.pack("recovery"), D.pack("risk"), D.pack("explain"), D.pack("forecast"), D.pack("priority")]);
  const vals = await riskValues();
  const wrap = document.createElement("div");
  wrap.id = "cell-detail";
  const sev = SEV_WORDS[core.severity[i]];
  const summer = activeSummer(), p0 = risk.p_main[i], p = vals[i], flagged = isFlagged(p), scen = summer !== "observed";
  const outside = scen ? (await D.pack("scenarios"))[`outside_local_${summer}`]?.[i] === 1 : false;
  wrap.innerHTML = `<hr style="border:0;border-top:1px solid var(--line);margin:20px 0 14px">
  <div class="cell-head"><div><h2 tabindex="-1" id="cell-title">This square</h2><p class="small" style="margin:0">${core.lat[i].toFixed(4)}° N, ${Math.abs(core.lon[i]).toFixed(4)}° W · ${sev} ${g("dnbr")}</p></div>
  <button type="button" class="icon-btn" id="close-cell" aria-label="Close this square's details"><svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="M2 2l10 10M12 2 2 12" stroke="currentColor" stroke-width="2"/></svg></button></div>
  <div class="row small" style="margin-top:8px" role="group" aria-label="Move to a neighbouring square">Next square:
    <button type="button" class="icon-btn" data-move="0,1">North</button><button type="button" class="icon-btn" data-move="0,-1">South</button>
    <button type="button" class="icon-btn" data-move="-1,0">West</button><button type="button" class="icon-btn" data-move="1,0">East</button></div>
  ${Number.isFinite(p) ? `<p style="margin:12px 0 4px"><span class="risk-chip">${pct(p)} chance of being slow</span> ${flagged ? "<strong>Flagged</strong>" : "Not flagged"}${scen ? ` <span class="small" id="scen-qual">(${SUMMERS[summer].toLowerCase()} what-if; as it happened: ${pct(p0)})</span>` : ""}</p>
  ${outside ? `<p class="small note" role="note">This square's what-if moisture is outside the range its model's training squares showed at this elevation, so the model is guessing beyond its local experience.</p>` : ""}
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
  if (Number.isFinite(p0)) {
    const base = ex.base[i];
    const items = R.shap.top_features.map(f => ({ f, label: R.shap.labels[f], v: ex[`shap_${f}`][i], x: ex[`value_${f}`][i] }))
      .sort((a, b) => Math.abs(b.v) - Math.abs(a.v));
    const up = items.filter(d => d.v > 0.005).slice(0, 2), down = items.filter(d => d.v < -0.005).slice(0, 2);
    const words = (d) => `${d.label.toLowerCase()} (${fmtVal(d.f, d.x)})`;
    const sentence = `${up.length ? `${cap(up.map(words).join(" and "))} raised the risk` : "None of the eight strongest factors raised the risk much"}${down.length ? `; ${down.map(words).join(" and ")} lowered it` : ""}.`;
    const nOther = R.importance.length - items.length;
    const bars = [...items, { f: "other", label: `All other ${nOther} factors`, v: ex.shap_other[i], other: true }];
    const h = document.createElement("div");
    h.innerHTML = `<h3>Why this rating?</h3><p style="margin:0 0 6px">${sentence}</p>
    <p class="small">The bars start from the model's starting point (${pct(base)}, the risk at its average score, which is lower than the average square's risk of ${pctN(R.shap.mean_predicted_risk)}) and add up to this square's ${pct(p0)}${scen ? " as it happened" : ""}. The last bar sums the other ${nOther} factors. ${g("shap")}</p>
    ${scen ? `<p class="small note" role="note" id="shap-baseline-note">This explanation is for the as-it-happened rating (${pct(p0)}). The ${SUMMERS[summer].toLowerCase()} what-if (${pct(p)}) has no explanation of its own.</p>` : ""}`;
    h.appendChild(K.figure({ title: `Factors moved the risk from ${pct(base)} to ${pct(p0)}${scen ? " (as it happened)" : ""}`, chart: K.contributions(bars, base, p0),
      source: "Source: gradient boosting model, spatial cross-validation; TreeSHAP, rescaled from log-odds to percentage points (approximate)." }));
    wrap.appendChild(h);
  }
  const obs = YEARS.map(y => rec[`ndvi_${y}`][i]);
  const q = k => FC_YEARS.map(y => fcp[`${k}_${y}`][i]);
  const fcDiv = document.createElement("div");
  const q50 = q("q50"), q10 = q("q10"), q90 = q("q90");
  fcDiv.innerHTML = `<h3>Forecast to 2030</h3>`;
  if (Number.isFinite(q50[3])) {
    fcDiv.appendChild(K.figure({
      title: `Greenness may reach ${f2(q50[3])} by 2030 (likely ${f2(q10[3])} to ${f2(q90[3])}), against ${f2(obs[4])} before the fire`,
      chart: K.trajectory({ years: YEARS, obs, fcYears: FC_YEARS, q10, q50, q90, pre: obs[4], segs: R.forecast.segments }),
      source: "Measured: Sentinel-2, late summer (solid). Forecast: quantile random forest, 10th to 90th percentile for this square, each year on its own (dashed). Shaded years are extrapolations.",
      table: K.table(["Year", "Measured", "Forecast (likely range)", "What tests this year"], [...YEARS.map((y, k) => [y, f2(obs[k]), "", "measured"]), ...FC_YEARS.map((y, k) => [y, "", `${f2(q50[k])} (${f2(q10[k])} to ${f2(q90[k])})`, (R.forecast.segments || []).find(g => g.year === y) ? K.segWords(R.forecast.segments.find(g => g.year === y)) : ""])]),
    }));
    fcDiv.insertAdjacentHTML("beforeend", `<p class="small">${fcCoverageText()}</p>`);
  } else fcDiv.insertAdjacentHTML("beforeend", `<p class="small">No forecast: this square counts as unburned.</p>`);
  wrap.appendChild(fcDiv);
  wrap.querySelector("#close-cell").addEventListener("click", () => { state.cell = null; redraw().then(() => $("#pick-high")?.focus()); });
  wrap.querySelectorAll("[data-move]").forEach(b => b.onclick = () => {
    const [dx, dy] = b.dataset.move.split(",").map(Number); const n = neighbour(i, dx, dy);
    if (n >= 0) selectCell(n, true, `[data-move="${b.dataset.move}"]`);
  });
  return wrap;
}
function neighbour(i, dx, dy) {
  // Cells sit on a regular grid, so the neighbour is one column or row over.
  const c = core.col[i] + dx, r = core.row[i] - dy;
  for (let j = 0; j < core.col.length; j++) if (core.col[j] === c && core.row[j] === r) return j;
  return -1;
}
async function selectCell(i, fly, refocus) {
  if (!(i >= 0)) return;
  state.cell = i; openPanel(true);
  if (fly) {
    const ok = await startMain();
    if (ok) mapMain.easeTo({ center: [core.lon[i], core.lat[i]], zoom: Math.max(mapMain.getZoom(), 13.5) });
  }
  await redrawMap();
  await renderPanel();
  if (refocus) document.querySelector(refocus)?.focus();
  else $("#cell-title")?.focus();
}
const cap = s => s.charAt(0).toUpperCase() + s.slice(1);
function fmtVal(f, x) {
  if (!Number.isFinite(x)) return "missing";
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
  // Leaving the risk layer ends any what-if, so coming back starts from what actually happened.
  p.querySelectorAll("[data-layer]").forEach(b => b.onclick = () => { state.layer = b.dataset.layer; if (state.layer !== "risk") state.summer = "observed"; redraw(); });
  p.querySelectorAll("[data-gapyear]").forEach(b => b.onclick = () => { state.gapYear = +b.dataset.gapyear; redraw(); });
  p.querySelectorAll("[data-fcq]").forEach(b => b.onclick = () => { state.fcQ = b.dataset.fcq; redraw(); });
  // Sliders update in place, so dragging and arrow keys keep working
  const slider = (id, key) => $(`#${id}`)?.addEventListener("input", e => {
    state[key] = +e.target.value; $(`#${id}-val`).textContent = state[key]; e.target.setAttribute("aria-valuetext", state[key]);
    if (previewOn && !isDefaultView()) { $("#map-preview").hidden = true; startMain(); }
    redrawMap();
  });
  slider("year", "year"); slider("fcYear", "fcYear");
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
  if (!priority) { try { priority = await D.pack("priority"); } catch (e) { /* error banner shown */ } }
  renderReplantPanel();
  if (repStarted) return; repStarted = true;
  if (!webglOk()) { $("#map-replant").innerHTML = `<p class="nomap">This browser can't show the live map (WebGL is off). The ranked list and downloads still work.</p>`; document.body.dataset.ready = "1"; return; }
  try {
    const per = await D.json("perimeter_jasper.geojson");
    mapRep = await M.createMap("map-replant", { hillshade: R.hillshade, bounds: M.boundsOf(core.lon, core.lat) });
    GR = M.makeGrid(R.grid, core.col, core.row);
    mapRep.on("load", () => {
      M.addCells(mapRep, "rep", GR); M.addPerimeter(mapRep, "perim", per);
      drawReplant(); document.body.dataset.ready = "1";
    });
  } catch (e) {
    $("#map-replant").innerHTML = `<p class="nomap">The live map couldn't load. The ranked list and downloads still work.</p>`;
    document.body.dataset.ready = "1";
  }
}
const weightSum = () => state.weights.risk + state.weights.seed + state.weights.access;
function scores() {
  const w = state.weights, sum = weightSum();
  const n = priority.risk_s.length, out = new Float32Array(n).fill(NaN);
  if (!sum) return out;
  for (let i = 0; i < n; i++) out[i] = (w.risk * priority.risk_s[i] + w.seed * priority.seed_s[i] + w.access * priority.access_s[i]) / sum;
  return out;
}
function drawReplant() {
  if (!priority) return;
  const sc = scores();
  if (mapRep?.getSource("rep")) M.setValues(mapRep, "rep", GR, sc, rampFn(VIRIDIS, 0, 1));
  $("#legend-replant").innerHTML = `<div class="t">Field-visit ranking</div><div class="s">${weightSum() ? `Your weights: slow risk ${state.weights.risk}, distance to surviving trees ${state.weights.seed}, closeness to a road or trail ${state.weights.access}.` : "Choose at least one weight to rank squares."}</div>
  <div class="ramp" style="background:${gradientCss(VIRIDIS)}"></div><div class="scale"><span>0 lower</span><span>0.5</span><span>1 higher</span></div>`;
  renderRankList(sc);
}
function renderReplantPanel() {
  const w = state.weights;
  const slider = (k, l, help) => `<div class="field"><label for="w-${k}">${l}: <strong id="w-${k}-val">${w[k]}</strong></label><input id="w-${k}" type="range" min="0" max="3" step="1" value="${w[k]}" aria-describedby="w-${k}-help"><div class="ticks" aria-hidden="true"><span>ignore</span><span>1</span><span>2</span><span>3</span></div><p class="small" id="w-${k}-help" style="margin:2px 0 0">${help}</p></div>`;
  $("#replant-body").innerHTML = `<h1 class="h2">Where would a field visit help most?</h1>
  <p class="lede">Three things matter, and you choose how much each counts. Each is scaled from 0 to 1 across the burn.</p>
  ${slider("risk", "Chance of slow recovery", "From the model on the map page.")}
  ${slider("seed", "Far from surviving trees", "Fewer seeds blow in from far away, so natural regrowth tends to be slower.")}
  ${slider("access", "Close to a road or trail", "A travel proxy: straight-line distance to the nearest road or trail on Natural Resources Canada's 2018 map, not travel time or permission to enter.")}
  <div class="field"><label class="switch"><input type="checkbox" id="spread" ${state.spread ? "checked" : ""}> Keep picks at least ${R.priority.min_separation_m} m apart</label></div>
  <div class="btns"><button type="button" class="btn primary" id="dl-csv">Download top 500 (CSV)</button><button type="button" class="btn" id="dl-geojson">Download top 500 (GeoJSON)</button></div>
  <p class="small" id="dl-note">Files list the weights you chose, the spacing, how many squares were requested and selected, ties at the last score, the release, data version, model and the stable square ID, and give coordinates in WGS 84. The ranking is a starting point for a field visit, not a planting plan, and it comes from a retrospective model (built after the fire). Ties are broken by risk, then by square number.</p>
  <h2 class="h3">Top 25 squares</h2><p class="small" id="tie-note" role="status"></p><ol class="rank" id="rank"></ol>`;
  ["risk", "seed", "access"].forEach(k => $(`#w-${k}`).addEventListener("input", e => {
    state.weights[k] = +e.target.value; $(`#w-${k}-val`).textContent = state.weights[k]; updateDownloads(); drawReplant();
  }));
  $("#spread").addEventListener("change", e => { state.spread = e.target.checked; drawReplant(); });
  $("#dl-csv").onclick = () => exportTop("csv");
  $("#dl-geojson").onclick = () => exportTop("geojson");
  updateDownloads();
  if (priority) drawReplant();
}
function updateDownloads() {
  const off = !weightSum() || !priority;
  $("#dl-csv").disabled = off; $("#dl-geojson").disabled = off;
}
// Highest score first; ties broken by risk, then by square number. Optionally keep picks apart.
function topIdx(sc, n) {
  return X.topIndices(sc, n, { riskS: priority.risk_s, core, spread: state.spread, minCells: R.priority.min_separation_m / R.grid.cell });
}
function renderRankList(sc) {
  const ol = $("#rank"); if (!ol) return;
  if (!weightSum()) { ol.innerHTML = ""; $("#tie-note").textContent = "All weights are set to ignore, so there is nothing to rank."; return; }
  const top = topIdx(sc, 25);
  const last = sc[top[top.length - 1]];
  let ties = 0; for (let i = 0; i < sc.length; i++) if (Math.abs(sc[i] - last) < 5e-5) ties++;
  $("#tie-note").textContent = ties > 1 ? `${ties.toLocaleString()} squares share the last listed score (${last.toFixed(2)}); the list shows those with the highest risk first.` : "";
  ol.innerHTML = top.map((i, k) => `<li><button type="button" class="rank-btn" data-i="${i}"><span class="n">${k + 1}</span><span>${core.lat[i].toFixed(4)}° N, ${Math.abs(core.lon[i]).toFixed(4)}° W<br><span class="small">${Math.round(priority.seed_dist_m[i])} m to trees · ${Math.round(priority.road_dist_m[i])} m to road or trail</span></span><span class="score">${sc[i].toFixed(2)}</span></button></li>`).join("");
  ol.querySelectorAll(".rank-btn").forEach(b => b.onclick = () => {
    const i = +b.dataset.i;
    if (mapRep?.getSource("rep")) { mapRep.flyTo({ center: [core.lon[i], core.lat[i]], zoom: 14.5 }); M.select(mapRep, "rep", GR, i); }
  });
}
function exportTop(kind) {
  if (!weightSum()) return;
  const REQ = 500, sc = scores(), idx = topIdx(sc, REQ);
  const out = X.buildExport(kind, { idx, sc, P: priority, core, R, weights: state.weights, spread: state.spread, requested: REQ });
  const blob = new Blob([out.text], { type: out.type });
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = `jasper_field_visits_top${REQ}.${kind}`; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}

/* ---------- methods ---------- */
const ci = (x, d = 3) => x ? ` (95% interval ${x.lo.toFixed(d)} to ${x.hi.toFixed(d)})` : "";
function renderMethods() {
  const tab = state.tab;
  const c = R.classifier, rg = R.regressor, tr = R.transfer, B = R.benchmarks.rows, sp = R.spatial;
  const body = $("#methods-body");
  const tabs = [["report", "Report card"], ["checks", "How much is real?"], ["transfer", "Another fire"], ["more", "Extra tests"]];
  body.innerHTML = `<h1>How the model works, and how well</h1>
  <div class="tabs" role="tablist" aria-label="Methods sections">${tabs.map(([k, l]) => `<button type="button" role="tab" id="tab-${k}" aria-controls="tabpanel" aria-selected="${tab === k}" tabindex="${tab === k ? 0 : -1}" data-tab="${k}">${l}</button>`).join("")}</div>
  <div id="tabpanel" role="tabpanel" aria-labelledby="tab-${tab}" tabindex="0"></div>`;
  const tabBtns = [...body.querySelectorAll("[role=tab]")];
  const go = (k, focus) => { state.tab = k; writeHash(); renderMethods(); if (focus) $(`#tab-${k}`).focus(); };
  tabBtns.forEach((b, j) => {
    b.onclick = () => go(b.dataset.tab, true);
    b.onkeydown = e => {
      const n = { ArrowRight: j + 1, ArrowLeft: j - 1, Home: 0, End: tabBtns.length - 1 }[e.key];
      if (n === undefined) return; e.preventDefault(); go(tabBtns[(n + tabBtns.length) % tabBtns.length].dataset.tab, true);
    };
  });
  const P = $("#tabpanel");
  const bt1 = R.forecast.backtests.find(b => b.fire === "jasper" && b.origin === "fall 2025")["2026"];
  if (tab === "report") {
    const asof = R.as_of_fall_2024, arith = B.find(b => b.id === "arithmetic"), buf = sp.buffered.at(-1);
    P.innerHTML = `<p class="summary">This is a reconstruction of one fire, built after the fact. Tested on parts of the burn it never saw, the model ranked a slow square above a normal one ${pctN(c.main.auc)} of the time (AUC ${c.main.auc.toFixed(3)}${ci(c.intervals.auc)}). Part of that comes from arithmetic: a rule with no model scores ${arith.auc.toFixed(2)}, and keeping training squares at least ${(buf.buffer_m / 1000).toLocaleString()} km from test squares lowers the score to ${buf.auc.toFixed(2)}. Limited to input types that were public by fall 2024, but scored on today's burn outline and square rule, it scores ${asof.auc.toFixed(3)}, so this is still not a dated replay. On a second fire it does clearly worse (AUC ${tr.class_main.chetamon.auc.toFixed(2)}), so it describes Jasper 2024 rather than fires in general.</p>
    <div class="stat-row">
      <div class="card stat"><div class="label">Ranks slow squares correctly (${term("auc", "AUC")})</div><div class="big-num">${c.main.auc.toFixed(3)}</div><div class="small">95% interval ${c.intervals.auc.lo.toFixed(3)}–${c.intervals.auc.hi.toFixed(3)}; logistic regression ${c.lr.auc.toFixed(3)}</div></div>
      <div class="card stat"><div class="label">Recovery explained (${term("r2", "R²")})</div><div class="big-num">${rg.main.r2.toFixed(2)}</div><div class="small">95% interval ${rg.intervals.r2.lo.toFixed(2)}–${rg.intervals.r2.hi.toFixed(2)}; linear regression ${rg.linear.r2.toFixed(2)}</div></div>
      <div class="card stat"><div class="label">Forecast error, one year ahead</div><div class="big-num">${bt1.model.mae.toFixed(3)}</div><div class="small">"no change" guess ${bt1.persistence.mae.toFixed(3)} (NDVI)</div></div>
    </div>
    <h2>Scores on parts of the map the model never saw</h2>
    <p>All scores use ${term("blockcv", "spatial block cross-validation")}: ${R.cells.blocks} blocks about 2 km across, 10 folds. The cutoff flags the top 25% of squares, the same share as the label, at a probability of ${pctN(c.main.cutoff)}. Intervals come from resampling whole blocks 1,000 times.</p>
    <div id="score-tables"></div>
    <div class="grid-2"><div id="cal"></div><div id="conf"></div></div>
    <h2>What mattered most</h2><div id="imp"></div>
    <h2>Do north-facing slopes recover faster?</h2>
    <p>Explore the same slopes through two satellites. Give each area equal weight and see what changes.
    <a href="Slope-Lab.html">Open the experimental slope comparison</a> (2 MB, opens on demand).</p>
    <h2>How good is the forecast?</h2><div id="fcbt"></div>
    <h2>What the model can't tell you</h2>
    <ul>
      <li>Why a square is slow. The factors show what the model leaned on, not what caused the slow recovery.</li>
      <li>Whether it works on other fires. On the 2022 Chetamon fire its AUC fell to ${tr.class_main.chetamon.auc.toFixed(2)} (see "Another fire").</li>
      <li>What happens after 2028. Jasper's 2029 and 2030 values are extrapolations; no past test reaches that stage of recovery.</li>
      <li>Which plants are growing back. Greenness from space can't tell young pine from grass or shrubs.</li>
      <li>Exact spots on the ground. Each square is 100 m across, and roads and trails come from a 2018 map.</li>
    </ul>`;
    const tblC = K.table(["Slow to recover (bottom 25%)", "AUC", "Precision", "Recall", "Brier score"],
      [["Gradient boosting (main)", c.main], ["Random forest", c.rf], ["Logistic regression", c.lr]].map(([n, m]) => [n, m.auc.toFixed(3), m.precision.toFixed(2), m.recall.toFixed(2), m.brier.toFixed(3)]));
    tblC.rows[1].classList.add("best");
    const tblR = K.table(["Recovery ratio", "R²", "RMSE"],
      [["Gradient boosting (main)", rg.main], ["Random forest", rg.rf], ["Linear regression", rg.linear], ["Guess the average", rg.mean]].map(([n, m]) => [n, m.r2.toFixed(3), m.rmse.toFixed(3)]));
    tblR.rows[1].classList.add("best");
    $("#score-tables").append(tblC, document.createElement("br"), tblR);
    const best = c.main.auc >= Math.max(c.rf.auc, c.lr.auc) && c.main.brier <= Math.min(c.rf.brier, c.lr.brier);
    $("#score-tables").insertAdjacentHTML("beforeend", `<p class="small">${best ? "Gradient boosting scored best of the three models on AUC and Brier score." : "Compare the rows: no single model won on every score."} Its AUC is ${c.intervals.auc_minus_lr.lo.toFixed(3)} to ${c.intervals.auc_minus_lr.hi.toFixed(3)} above logistic regression (95% interval of the difference). AUC across the 10 folds ranged from ${c.main.fold_auc.min.toFixed(2)} to ${c.main.fold_auc.max.toFixed(2)}. Using the bottom 20% or 33% instead gives AUC ${c.sensitivity.lagging_q20.main_auc.toFixed(3)} and ${c.sensitivity.lagging_q33.main_auc.toFixed(3)}.</p>`);
    const calTitle = Math.abs(c.main.calibration_slope - 1) < 0.1 && Math.abs(c.main.mean_p - c.main.prevalence) < 0.02
      ? "Predicted chances roughly match what happened" : "Predicted chances are close, but not an exact match";
    $("#cal").appendChild(K.figure({ title: calTitle, chart: K.calibration(c.main.calibration, "gradient boosting model"),
      source: `Each dot is a tenth of the squares, grouped by predicted chance. Dashed line: perfect match. Calibration slope ${c.main.calibration_slope.toFixed(2)} (1 is ideal); average predicted ${pctN(c.main.mean_p)} against ${pctN(c.main.prevalence)} actually slow.`,
      table: K.table(["Predicted", "Actually slow", "Squares"], c.main.calibration.map(p => [pctN(p.pred), pctN(p.obs), p.n.toLocaleString()])) }));
    const cm = c.main.confusion;
    $("#conf").innerHTML = `<figure><figcaption>${Math.round(100 * cm.tp / (cm.tp + cm.fn))}% of slow squares were flagged</figcaption>
      <table class="scores"><caption class="sr-only">Squares by what the model said and what happened</caption><thead><tr><th scope="col">Outcome</th><th scope="col">Flagged</th><th scope="col">Not flagged</th></tr></thead><tbody>
      <tr><th scope="row">Actually slow</th><td>${cm.tp.toLocaleString()}</td><td>${cm.fn.toLocaleString()}</td></tr>
      <tr><th scope="row">Actually normal</th><td>${cm.fp.toLocaleString()}</td><td>${cm.tn.toLocaleString()}</td></tr></tbody></table>
      <p class="chart-src">Counts of squares at the ${pctN(c.main.cutoff)} cutoff, spatial cross-validation.</p></figure>`;
    $("#imp").appendChild(K.figure({ title: `${R.importance[0].label} and ${R.importance[1].label.toLowerCase()} shaped the risk most`,
      chart: K.bars(R.importance.slice(0, 12).map(r => ({ label: r.label, v: r.mean_abs_shap * 100 })), { digits: 1, unit: " pts", valueLabel: "average effect on risk (percentage points)" }),
      source: `Mean absolute TreeSHAP value across all squares, gradient boosting model. 12 of ${R.importance.length} factors shown.` }));
    const bts = R.forecast.backtests;
    const rows = [];
    bts.forEach(b => Object.entries(b).forEach(([y, r]) => { if (r && r.years_ahead) rows.push([`${b.fire === "jasper" ? "Jasper" : "Chetamon"} ${y}, from ${b.origin} (${b.use})`, r.years_ahead, r.model.mae.toFixed(3), r.stage_increment.mae.toFixed(3), r.persistence.mae.toFixed(3), pctN(r.model.coverage_10_90), r.model.interval_score.toFixed(3)]); }));
    const beatsInc = rows.filter(r => +r[2] < +r[3]).length;
    $("#fcbt").appendChild(K.figure({ title: `The forecast beat the typical-yearly-gain rule in ${beatsInc} of ${rows.length} tests, and its range is not a steady 80%`,
      chart: K.bars(rows.flatMap(r => [{ label: `${r[0]}: model`, v: +r[2] }, { label: `${r[0]}: typical yearly gain`, v: +r[3], colour: "var(--axis-strong)" }]), { digits: 3, valueLabel: "average error in greenness (NDVI)" }),
      source: "Each test trains only on summers up to the date the forecast is made, from either fire, and never on the test squares' own blocks. \"Typical yearly gain\" adds the median one-year change of the training rows at each stage of recovery.",
      table: K.table(["Test", "Years ahead", "Model error", "Typical yearly gain error", "\"No change\" error", "Inside the likely range", "Interval score"], rows) }));
    $("#fcbt").insertAdjacentHTML("beforeend", `<p>${fcCoverageText()} Typical forecast greenness for 2030 is ${f2(R.forecast.median_by_year["2030"])}, against ${f2(R.forecast.observed_median["2023"])} before the fire.</p>`);
  }
  if (tab === "checks") {
    const asof = R.as_of_fall_2024, lf = c.label_cutoffs_from_training_folds;
    P.innerHTML = `<p class="summary">Four checks on the headline score: how much comes from arithmetic, how much from nearby squares, what the model loses with only fall-2024 inputs, and whether the label leaks.</p>
    <h2>Part of the skill is arithmetic</h2>
    <p>The label is built from the ${g("nbr")} before the fire (2023), just after it (2024) and in 2026, and the first two are also predictors. A rule with no model at all, built from those numbers, already scores well. The models below are all scored the same way.</p><div id="ladder"></div>
    <h2>Nearby squares make the score look better</h2>
    <p>Neighbouring squares recover alike. With plain blocks, ${pctN(sp.neighbour_in_other_fold_share["100"])} of test squares had a training square within 100 m and ${pctN(sp.neighbour_in_other_fold_share["600"])} within 600 m. Dropping training squares near the test squares lowers the score:</p><div id="buffers"></div>
    <h2>A reconstruction, not a warning from fall 2024</h2>
    <p>Some inputs were published after the fire: the 2020 forest maps (SCANFI v2) in February 2026, Daymet summer weather for 2024 around September 2025 and for 2025 in 2026, and the fire outline used here in May 2026. Squares were also kept only if clear satellite views existed every summer from 2023 to 2026. Without the forest maps and weather (${asof.n_features} of ${c.features.length} factors left), the model scores AUC ${asof.auc.toFixed(3)}${ci(asof.auc_ci)} and R² ${asof.r2.toFixed(2)}. Even that version still depends on the 2026 fire outline and the 2023–2026 clear-view rule.</p>
    <div id="releases"></div>
    <h2>The label doesn't leak much</h2>
    <p>The slow-to-recover cut-offs were set from all burned squares. Setting them from the training blocks only changes ${pctN(1 - lf.label_agreement_with_published)} of labels and gives AUC ${lf.auc.toFixed(3)}. Missing values (pine share in ${R.cells.missing_filled_by_model.scanfi2020_pine_share ?? 0} squares) are handled inside each training fold, never filled from test squares.</p>
    <h2>Harder tests</h2>
    <p>Holding out five contiguous south-to-north strips, with a ${(R.stress_tests.northing_holdouts_main.exclusion_m / 1000).toLocaleString()} km gap, the main model scores AUC ${R.stress_tests.northing_holdouts_main.auc.toFixed(3)} and the fall-2024-inputs version ${R.stress_tests.northing_holdouts_as_of.auc.toFixed(3)}. The neighbourhood factors reach 600 m, so gaps smaller than that still let test-square information into training. Judging squares by their absolute 2026 burn index instead of the recovery ratio changes ${pctN(R.stress_tests.absolute_nbr_target.labels_changed_share)} of labels; the published model scores ${R.stress_tests.absolute_nbr_target.original_model_auc_on_new_target.toFixed(3)} on that target and a model retrained for it ${R.stress_tests.absolute_nbr_target.retrained_auc.toFixed(3)}. A second no-model rule, which ranks each square only against training squares of the same severity, scores ${R.arithmetic_benchmarks.rank_within_class.auc.toFixed(3)} (the published rule ${R.arithmetic_benchmarks.published.auc.toFixed(3)}).</p>
    <h2>Skill by burn severity</h2><div id="bysev"></div>`;
    $("#ladder").appendChild(K.figure({ title: "A rule with no model reaches most of the way; the full model adds the rest",
      chart: K.bars(B.map(b => ({ label: b.name, v: b.auc, colour: b.id === "main" ? "var(--accent)" : "var(--axis-strong)" })), { max: 1, digits: 3, valueLabel: "AUC (0.5 = coin flip)" }),
      source: "Same squares and the same 10 spatial folds for every row.",
      table: K.table(["Model", "AUC"], B.map(b => [b.name, b.auc.toFixed(3)])) }));
    $("#buffers").appendChild(K.table(["Gap between training and test squares", "AUC", "Training squares kept"],
      [["None (main result)", c.main.auc.toFixed(3), "100%"], ...sp.buffered.map(b => [`${b.buffer_m.toLocaleString()} m`, b.auc.toFixed(3), pctN(b.training_cells_kept_share)])]));
    $("#releases").appendChild(K.table(["Input", "First public"], Object.entries(R.framing.input_releases)));
    $("#bysev").appendChild(K.table(["Burn severity", "Squares", "AUC", "Recovery ratio, mean (spread)"],
      c.by_severity.map(s => [s.severity, s.cells.toLocaleString(), s.auc.toFixed(3), `${s.ratio_mean.toFixed(2)} (±${s.ratio_sd.toFixed(2)})`])));
    $("#bysev").insertAdjacentHTML("beforeend", `<p class="small">Low-severity squares lost little burn index, so their recovery ratio divides by a small number and jumps around. Their label is the least reliable.</p>`);
  }
  if (tab === "transfer") {
    const a = tr.class_main.jasper_cv.auc, cm = tr.class_main.chetamon, b = cm.auc, fv = tr.class_main.chetamon_first_version.auc;
    P.innerHTML = `<p class="summary">Trained on the 2024 Jasper fire and tested on the 2022 Chetamon fire, the model's skill dropped from ${a.toFixed(2)} to ${b.toFixed(2)} on the ${term("auc", "AUC")} scale${ci(cm.auc_ci, 2)}, where 0.5 is a coin flip. That is weak transfer: better than chance, but well below Jasper. A manager using it on a new fire would need local data first.</p>
    <div class="grid-2"><div id="tr-bars"></div><div><h3 style="margin-top:14px">Where it went wrong at Chetamon</h3><div class="mini-map" id="map-chet"></div><div class="legend legend-static" id="legend-chet"></div></div></div>
    <h2>How the two fires were matched</h2>
    <p>Chetamon burned in September and October 2022. Both fires are described the same way: the first image after the fire (October 2022 for Chetamon), the first severity assessment, and recovery to the second summer (2024 for Chetamon, 2026 for Jasper), with the same severity thresholds. ${tr.n_chetamon.toLocaleString()} Chetamon squares had that first image. An earlier version used Chetamon's summer-2023 image and later severity map, which mixed up the stages and gave AUC ${fv.toFixed(2)}.</p>
    <h2>One change at a time</h2>
    <p>The first release described Chetamon's distance to surviving trees from its summer-2023 burn map, a later stage than its October 2022 image. The table changes one thing per row. Rows A and B share one Jasper model, so B differs from A only in that distance.</p><div id="tr-ladder"></div>
    <p>Every row uses one declared cutoff: the probability that flagged 25% of Jasper squares in Jasper's own spatial cross-validation (${pctN(tr.class_main.threshold.value)} for this model). At that cutoff the model flagged ${pctN(cm.flagged_share)} of Chetamon squares instead of 25%. Its probabilities are off for the new fire: Brier score ${cm.brier.toFixed(3)}, against ${cm.brier_constant.toFixed(3)} for guessing 25% everywhere. A separate experiment that uses Chetamon's own labels (adjusting the probabilities on half of its blocks and testing on the other half) brings the Brier score to ${tr.adaptation_experiment.brier.toFixed(3)}, but can't improve the ranking, and it is no longer a test on an unseen fire. The recovery-ratio model transfers worse still (R² ${tr.reg_main.chetamon.r2.toFixed(2)}, where 0 means no better than guessing the average).</p>`;
    $("#tr-bars").appendChild(K.figure({ title: "Skill fell on the second fire, but stayed above chance",
      chart: K.bars([
        { label: "Gradient boosting, Jasper", v: a }, { label: "Gradient boosting, Chetamon", v: b, colour: "var(--pos)" },
        { label: "Random forest, Jasper", v: tr.class_rf.jasper_cv.auc }, { label: "Random forest, Chetamon", v: tr.class_rf.chetamon.auc, colour: "var(--pos)" },
        { label: "Logistic, Jasper", v: tr.class_lr.jasper_cv.auc }, { label: "Logistic, Chetamon", v: tr.class_lr.chetamon.auc, colour: "var(--pos)" },
      ], { max: 1, digits: 2, valueLabel: "AUC (0.5 = coin flip)" }),
      source: `Jasper: spatial cross-validation with the ${tr.features.length} factors known right after a fire. Chetamon: trained on all of Jasper, ${tr.n_chetamon.toLocaleString()} squares tested.` }));
    const cc = tr.controlled_comparison;
    if (cc) $("#tr-ladder").appendChild(K.table(["Row", "Squares", "AUC", "Brier (constant guess)", "Cutoff", "Flagged", "Recall", "Precision", "R² (ratio)"],
      cc.rows.map(r => [r.name, r.cells.toLocaleString(), r.auc.toFixed(3), `${r.brier.toFixed(3)} (${r.brier_constant.toFixed(3)})`, r.threshold.value.toFixed(3), pctN(r.flagged_share), r.recall.toFixed(2), r.precision.toFixed(2), r.ratio_r2.toFixed(2)])));
    const cas = tr.exclusion_cascade;
    if (cas) $("#tr-ladder").insertAdjacentHTML("beforeend", `<p class="small">Rows A and B share one Jasper model (package heat load); C and D share the corrected model, the same one as the headline above. Row D keeps row C's slow-to-recover cut-offs; re-estimating them on D's squares (last row) switches ${cc.rows.at(-1).labels_switched_vs_fixed_endpoint} labels, so it measures a different outcome. From ${cas.steps[0].cells.toLocaleString()} burned squares: ${cas.steps.slice(1).map(st => `${st.step}: ${st.cells.toLocaleString()}`).join("; ")}.</p>`);
    initChetamon();
  }
  if (tab === "more") {
    const o = R.one_summer_comparison, w25 = R.without_2025_weather, sm = R.scenarios.summer_2025, mo = R.scenarios.moisture;
    const seed = R.scenarios.cases.filter(s => s.climate === "observed");
    const clim = R.scenarios.cases.filter(s => s.seed_shift_m === 0 && s.climate !== "observed");
    P.innerHTML = `<h2>One summer of regrowth images makes the scores much higher, but later</h2>
    <p>Adding the summer 2025 greenness and burn index raises the scores to AUC ${o.auc.toFixed(3)} and R² ${o.r2.toFixed(2)}. That model can only be run a year after the fire, and much of its skill comes from regrowth it can already see.</p>
    <h2>Summer 2025 was close to normal for the area</h2>
    <p>Across the area, the 2025 summer moisture index was ${Math.round(sm.area_anomaly_mm)} mm against the 2000–2023 normal, the ${ordinal(sm.rank_driest_of[0])} driest of ${sm.rank_driest_of[1]} summers, and ERA5-Land counted ${Math.round(sm.era5_jja_precip_pct)}% of normal June–August rain. Square by square the index ran from ${Math.round(sm.cell_anomaly_range_mm[0])} to ${Math.round(sm.cell_anomaly_range_mm[1])} mm, mostly because of elevation (correlation ${sm.corr_with_elevation.toFixed(2)}). Without this factor the model scores AUC ${w25.auc.toFixed(3)}.</p>
    <h2>The summer what-if measures the model, not the weather</h2>
    <p>The what-if moves every square ${mo.applied_shift_mm.toFixed(1)} mm drier or wetter (one standard deviation of all rated squares, ${mo.requested_shift_mm.toFixed(2)} mm, rounded to 0.1 mm), then holds it inside the range seen by the training squares of the model that scores it (overall ${Math.round(mo.train_min_mm)} to ${Math.round(mo.train_max_mm)} mm). ${clim.map(s => `${pctN(s.clipped_to_training_range_share)} of squares hit that limit in the ${SUMMERS[s.climate].toLowerCase()} case`).join(" and ")}. Each square is scored by the same cross-validation model as its map value, so "as it happened" equals the map. Average change in risk: ${clim.map(s => `${SUMMERS[s.climate].toLowerCase()} ${s.mean_risk_change >= 0 ? "+" : "−"}${Math.abs(s.mean_risk_change * 100).toFixed(1)} points (${pctN(s.flagged_share)} flagged)`).join("; ")}. That overall range is wide only because moisture tracks elevation: ${clim.map(s => `${pctN(s.outside_local_support_share)} of squares in the ${SUMMERS[s.climate].toLowerCase()} case`).join(" and ")} end up outside the range that model's training squares showed at the same elevation (200 m bands), and the card says so. A band with no training squares counts as outside.</p>
    <h2>Moving surviving trees closer gives a result we don't trust</h2>
    <p>Each case moves the square's distance to surviving trees, and its neighbours' average distances, by the same amount. In the model, shrinking the distance tends to <em>raise</em> the chance of slow recovery, the opposite of what foresters expect. Squares far from surviving trees sit in the hardest-burned patches, where the burn index fell the most, so the recovery ratio can climb faster there. We think this reflects how the ratio is calculated, not how seeds spread, so this control is kept off the main map.</p>
    <div id="seed-bars"></div>`;
    $("#seed-bars").appendChild(K.figure({ title: "Closer trees raised predicted risk, which points the wrong way",
      chart: K.divergingBars(seed.filter(s => s.seed_shift_m !== 0).map(s => ({ label: `Trees ${Math.abs(s.seed_shift_m)} m ${s.seed_shift_m < 0 ? "closer" : "farther"}`, v: s.mean_risk_change * 100 })), { digits: 1, unit: " pts", valueLabel: "average change in chance of slow recovery (percentage points)" }),
      source: "Every square's distance to surviving trees shifted by the same amount (never below 0 m), and its 300 m and 600 m neighbourhood averages recomputed from the shifted neighbours; same cross-validation models as the map.",
      table: K.table(["Shift", "Average change (points)"], seed.map(s => [`${s.seed_shift_m} m`, (s.mean_risk_change * 100).toFixed(2)])) }));
  }
  bindTerms();
}
const ordinal = n => `${n}${["th", "st", "nd", "rd"][(n % 100 - 20) % 10] || ["th", "st", "nd", "rd"][n % 100] || "th"}`;

let chetMap;
async function initChetamon() {
  $("#legend-chet").innerHTML = `<div class="t">Predicted minus actual recovery ratio</div><div class="s">Red: the model expected more recovery than happened. Blue: less.</div>
  <div class="ramp" style="background:${gradientCss(DIVERGING)}"></div><div class="scale"><span>−0.6 too low</span><span>0</span><span>+0.6 too high</span></div>`;
  if (!webglOk()) { $("#map-chet").innerHTML = `<p class="nomap">This browser can't show the map (WebGL is off).</p>`; document.body.dataset.ready = "1"; return; }
  try {
    const [ch, per] = await Promise.all([D.pack("chetamon"), D.json("perimeter_chetamon.geojson")]);
    if (chetMap) chetMap.remove();
    chetMap = await M.createMap("map-chet", { hillshade: R.hillshade, bounds: M.boundsOf(ch.lon, ch.lat) });
    const GC = M.makeGrid(R.grid_chetamon, ch.col, ch.row);
    chetMap.on("load", () => {
      M.addCells(chetMap, "chet", GC); M.addPerimeter(chetMap, "cp", per);
      M.setValues(chetMap, "chet", GC, ch.ratio_err, rampFn(DIVERGING, -0.6, 0.6));
      document.body.dataset.ready = "1";
    });
  } catch (e) {
    $("#map-chet").innerHTML = `<p class="nomap">The map couldn't load.</p>`; document.body.dataset.ready = "1";
  }
}

/* ---------- about ---------- */
function bioText() {
  const b = R.biodiversity; if (!b) return "";
  const u = b.units, f = b.introduced_flag, blk = f.difference_ci_pp.find(x => x.cluster === "block_2km_merged");
  return `After the fire, ${u.records.toLocaleString()} research-grade iNaturalist plant records from ${u.observers} people fell in ${u.cells} of the ${u.labelled_cells_total.toLocaleString()} rated squares (${u.blocks} of the 2 km blocks). In slow-to-recover squares ${f.records_slow[0]} of ${f.records_slow[1]} records (${pctN(f.share_slow)}) were of plants iNaturalist marks as introduced, against ${f.records_other[0]} of ${f.records_other[1]} (${pctN(f.share_other)}) elsewhere. Resampling whole blocks, the difference could be anywhere from ${blk.lo_pp.toFixed(1)} to ${blk.hi_pp.toFixed(1)} percentage points, so it may be zero. Recorded squares lie a median ${Math.round(b.effort_bias.median_travel_proxy_m_recorded_cells)} m from a road or trail, against ${Math.round(b.effort_bias.median_travel_proxy_m_unrecorded_cells)} m for the rest, so the records show where people walk, not the whole burn. The "introduced" mark is not a local invasive-species finding, a photo of a tree species is not proof of seedlings, and a square with no records has unknown plants, not missing ones.`;
}
function renderAbout() {
  $("#about-body").innerHTML = `<h1>About this project</h1>
  <p class="summary">A student project for the STEM Fellowship National High School Big Data &amp; AI Challenge, 2026–27. It uses only open satellite, forest and climate data.</p>
  <h2>What we asked</h2>
  <p>Main question: after the 2024 Jasper wildfire, does forest grow back more slowly on hotter, drier ground, and which patches were still behind in 2026? We rebuild the answer after the fact, and test how much of it could have been known in fall 2024.</p>
  <ol>
    <li>How did ${g("ndvi")} and the ${g("nbr")} change from 2023 to 2026 at each level of burn severity?</li>
    <li>Do sunnier, hotter slopes recover more slowly when the fire and the forest before it were the same?</li>
    <li>Did summer 2025 moisture, square by square, relate to slower recovery beyond what the land itself explains?</li>
    <li>Can a model pick out the slow patches, and how much skill is left with only the inputs that were public in fall 2024? (The map and the Methods page answer this one.)</li>
    <li>Do plant sightings shared by the public on iNaturalist agree with the satellite picture?</li>
  </ol>
  <h2>What the plant sightings can and can't say (question 5)</h2>
  <p>${bioText()}</p>
  <h2>Who made it</h2>
  <p>Eason Zhang and teammates, as an entry in the 2026–27 STEM Fellowship challenge. The full team credit will appear here once it is confirmed. The code was written with an AI coding assistant; the research question, choices and interpretation are the team's.</p>
  <h2>Data and licences</h2>
  <ul>
    <li>Sentinel-2 satellite images, European Space Agency Copernicus programme (free and open; contains modified Copernicus Sentinel data 2019–2026).</li>
    <li>Fire perimeters: Canadian National Burned Area Composite, Natural Resources Canada (Open Government Licence – Canada).</li>
    <li>Forest before the fire: SCANFI v2 (2020), Canadian Forest Service (Open Government Licence – Canada).</li>
    <li>Elevation and terrain map: Copernicus DEM GLO-30, © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018, provided under COPERNICUS by the European Union and ESA.</li>
    <li>Climate: Daymet V4 R1 (NASA ORNL DAAC) and ERA5-Land (Copernicus Climate Change Service; contains modified Copernicus Climate Change Service information).</li>
    <li>Land cover: ESA WorldCover 2021 (CC BY 4.0).</li>
    <li>Roads and trails: CanVec 1:50,000, Natural Resources Canada, 2018 edition (Open Government Licence – Canada).</li>
    <li>Plant sightings: iNaturalist research-grade records (GBIF used only to remove duplicates). Licences are set by each observer and are mixed: of the ${Object.values(R.biodiversity.licences_records).reduce((a, b) => a + b, 0).toLocaleString()} records kept, ${Object.entries(R.biodiversity.licences_records).map(([k, v]) => `${v.toLocaleString()} ${k}`).join(", ")}. This release uses only counts per block, per square and per observer (observers are numbered, not named). An earlier release (rc2-2026-12-10) published a table with one row per record, including observer names, dates and squares; it stays in that release's history, and what to share from now on is the team's decision.</li>
    <li>Satellite background map and the phone preview picture: Sentinel-2 cloudless 2023 by EOX IT Services GmbH (CC BY-NC-SA 4.0).</li>
    <li>Map software: MapLibre GL JS 5.24.1 (BSD licence).</li>
  </ul>
  <h2>Method in brief</h2>
  <p>The burned forest is split into ${R.cells.total.toLocaleString()} squares of 100 m. For each, we measured greenness and a burn index every late summer from 2019 to 2026. A gradient boosting model learns which squares end up slow to recover from burn severity, terrain, the forest before the fire and summer moisture. A second model forecasts greenness a year at a time to 2030. Every number on this site is rebuilt by one script in the project's code repository, except two earlier scores quoted for history.</p>
  <p><a href="https://github.com/EasonZhang416/jasper-recovery-forecaster">Code and data on GitHub</a></p>
  <p class="small">This site uses no cookies, analytics or tracking. Your theme choice is saved only in your own browser.</p>`;
  bindTerms();
}

/* ---------- glossary: a disclosure that opens next to its button ---------- */
let popOwner = null;
function closePop(returnFocus) {
  const pop = $("#pop"); if (pop.hidden) return;
  pop.hidden = true;
  if (popOwner) { popOwner.setAttribute("aria-expanded", "false"); if (returnFocus) popOwner.focus(); }
  popOwner = null;
}
function bindTerms() {
  document.querySelectorAll(".term").forEach(b => {
    if (b.dataset.bound) return; b.dataset.bound = "1";
    b.addEventListener("click", e => {
      e.stopPropagation();
      if (popOwner === b) { closePop(false); return; }
      closePop(false);
      const [t, d] = GLOSSARY[b.dataset.term]; const pop = $("#pop");
      pop.innerHTML = `<strong id="pop-title">${esc(t)}</strong>${esc(d)}`; pop.hidden = false;
      const r = b.getBoundingClientRect();
      pop.style.left = `${Math.max(8, Math.min(innerWidth - 316, r.left))}px`;
      pop.style.top = `${r.bottom + 6 + 200 > innerHeight ? Math.max(8, r.top - pop.offsetHeight - 6) : r.bottom + 6}px`;
      b.setAttribute("aria-expanded", "true"); popOwner = b;
    });
    b.addEventListener("blur", () => setTimeout(() => { if (popOwner === b && document.activeElement !== b) closePop(false); }, 0));
  });
}
document.addEventListener("click", () => closePop(false));

/* ---------- tour: a modal dialog that keeps focus inside and gives it back ---------- */
let tourIdx = 0, tourReturn = null;
function tourOpen() { return !$("#tour").hidden; }
function showTour(i) {
  if (!tourOpen()) tourReturn = document.activeElement;
  tourIdx = i; const [t, x] = TOUR[i];
  $("#tour").hidden = false;
  document.querySelectorAll("body > :not(#tour):not(script)").forEach(el => el.setAttribute("inert", ""));
  $("#tour-step").textContent = `Step ${i + 1} of ${TOUR.length}`;
  $("#tour-title").textContent = t; $("#tour-text").textContent = x;
  $("#tour-back").disabled = i === 0;
  $("#tour-next").textContent = i === TOUR.length - 1 ? "Start exploring" : "Next";
  $("#tour-next").focus();
}
function endTour() {
  $("#tour").hidden = true;
  document.querySelectorAll("[inert]").forEach(el => el.removeAttribute("inert"));
  try { localStorage.setItem("tourDone", "1"); } catch (e) { /* ignore */ }
  (tourReturn && tourReturn !== document.body ? tourReturn : $("#main"))?.focus();
}
$("#tour-next").onclick = () => tourIdx < TOUR.length - 1 ? showTour(tourIdx + 1) : endTour();
$("#tour-back").onclick = () => tourIdx > 0 && showTour(tourIdx - 1);
$("#tour-skip").onclick = endTour;
$("#tour-link").onclick = e => { e.preventDefault(); closeMenu(); showTour(0); };
document.addEventListener("keydown", e => {
  if (e.key !== "Escape") return;
  if (tourOpen()) { endTour(); return; }
  if (!$("#pop").hidden) closePop(true);
});

/* ---------- header, skip link, panel handles ---------- */
function closeMenu() { $("#nav").classList.remove("open"); $("#menu-btn").setAttribute("aria-expanded", "false"); }
$("#theme-btn").onclick = () => { setTheme(currentTheme() === "dark" ? "light" : "dark"); if (state.view === "methods") keepFocus(renderMethods); };
$("#menu-btn").onclick = () => { const n = $("#nav"); n.classList.toggle("open"); $("#menu-btn").setAttribute("aria-expanded", String(n.classList.contains("open"))); };
document.querySelectorAll(".nav a[data-view]").forEach(a => a.addEventListener("click", closeMenu));
$(".skip").onclick = e => { e.preventDefault(); const t = document.querySelector(".view.active h1, .view.active .panel, #main"); t.setAttribute("tabindex", "-1"); t.focus(); };
$("#handle").onclick = () => openPanel($("#panel").classList.contains("collapsed"));
const repHandle = document.querySelector("#panel-replant .handle");
repHandle.onclick = () => { const p = $("#panel-replant"); p.classList.toggle("collapsed"); repHandle.setAttribute("aria-expanded", String(!p.classList.contains("collapsed"))); };
document.querySelectorAll("[data-basemap]").forEach(b => b.onclick = async () => {
  $("#tile-message").hidden = true;
  state.basemap = b.dataset.basemap; document.querySelectorAll("[data-basemap]").forEach(x => x.setAttribute("aria-pressed", String(x === b)));
  if (previewOn) $("#map-preview").hidden = true;
  if (await startMain()) M.setBasemap(mapMain, state.basemap);
  writeHash();
});
window.addEventListener("hashchange", () => { if (writing) return; readHash(); validateCell(); showView(); if (state.view === "map") redraw(); });
function validateCell() { if (Number.isFinite(state.cell) && !(state.cell < core.lon.length)) state.cell = null; }

// For the browser checks (tests/site/checks.mjs)
window.__forecaster = { get map() { return mapMain; }, get grid() { return G; } };

(async function start() {
  readHash(); updateThemeBtn();
  try {
    [R, core] = await Promise.all([D.report(), D.pack("core")]);
  } catch (e) {
    $("#map-loading").textContent = "The map's data didn't load.";
    document.body.dataset.ready = "1";
    return;
  }
  validateCell();
  M.lib().catch(() => {}); // start fetching the map library once the data is in
  document.querySelectorAll("[data-basemap]").forEach(x => x.setAttribute("aria-pressed", String(x.dataset.basemap === state.basemap)));
  showView();
  if (state.panelOpen || innerWidth > 760) openPanel(true);
  if (state.view === "replant" && (state.panelOpen || innerWidth > 760)) { $("#panel-replant").classList.remove("collapsed"); repHandle.setAttribute("aria-expanded", "true"); }
  if (state.tourStep !== undefined) showTour(state.tourStep);
  else { let done = false; try { done = localStorage.getItem("tourDone") === "1"; } catch (e) { /* ignore */ } if (!done && !location.hash.includes("notour")) showTour(0); }
  if (state.view !== "map" && state.view !== "replant") document.body.dataset.ready = "1";
})();
