// Small SVG charts. Each has a title that states its finding, labelled axes with units,
// a source line, a text alternative, and a hover tooltip on every mark (<title>).
const NS = "http://www.w3.org/2000/svg";
const fmt = (v, d = 2) => (v === null || v === undefined || Number.isNaN(v)) ? "–" : Number(v).toFixed(d);

function svg(w, h, label) {
  const s = document.createElementNS(NS, "svg");
  s.setAttribute("viewBox", `0 0 ${w} ${h}`);
  s.setAttribute("class", "chart");
  s.setAttribute("role", "img");
  s.setAttribute("aria-label", label);
  return s;
}
function el(parent, tag, attrs = {}, text) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (text !== undefined) e.textContent = text;
  parent.appendChild(e);
  return e;
}
function tip(node, text) { el(node, "title", {}, text); return node; }
function scale(d0, d1, r0, r1) { return v => r0 + (v - d0) / (d1 - d0) * (r1 - r0); }

export function figure({ title, chart, source, table }) {
  const f = document.createElement("figure");
  const c = document.createElement("figcaption"); c.textContent = title; f.appendChild(c);
  f.appendChild(chart);
  if (source) { const p = document.createElement("p"); p.className = "chart-src"; p.textContent = source; f.appendChild(p); }
  if (table) {
    const d = document.createElement("details"); d.className = "small";
    const s = document.createElement("summary"); s.textContent = "Show the numbers as a table"; d.appendChild(s);
    d.appendChild(table); f.appendChild(d);
  }
  return f;
}

export function table(head, rows) {
  const t = document.createElement("table"); t.className = "scores";
  const th = t.createTHead().insertRow(); head.forEach(h => { const c = document.createElement("th"); c.textContent = h; th.appendChild(c); });
  const tb = t.createTBody(); rows.forEach(r => { const tr = tb.insertRow(); r.forEach(v => { tr.insertCell().textContent = v; }); });
  return t;
}

// Greenness through time for one cell: observed line, forecast median and 10-90% band
export function trajectory({ years, obs, fcYears, q10, q50, q90, pre, ctrl, segs }) {
  const W = 360, H = 200, L = 46, R = 12, T = 12, B = 30;
  const all = [...obs, ...q10, ...q90, pre, ...(ctrl || [])].filter(Number.isFinite);
  const y0 = Math.max(-0.1, Math.floor((Math.min(...all) - 0.05) * 10) / 10), y1 = Math.min(1, Math.ceil((Math.max(...all) + 0.05) * 10) / 10);
  const xs = scale(years[0], fcYears[fcYears.length - 1], L, W - R), ys = scale(y0, y1, H - B, T);
  const s = svg(W, H, `Greenness from ${years[0]} to ${fcYears.at(-1)}: observed ${fmt(obs.at(-1))} in ${years.at(-1)}, forecast ${fmt(q50.at(-1))} in ${fcYears.at(-1)} (likely range ${fmt(q10.at(-1))} to ${fmt(q90.at(-1))}).`);
  for (let v = y0; v <= y1 + 1e-9; v += 0.1) {
    el(s, "line", { x1: L, x2: W - R, y1: ys(v), y2: ys(v), class: "grid" });
    el(s, "text", { x: L - 6, y: ys(v) + 4, "text-anchor": "end" }, v.toFixed(1));
  }
  [...years, ...fcYears].forEach(y => { if (y % 2 === 0 || y === years[0]) el(s, "text", { x: xs(y), y: H - B + 16, "text-anchor": "middle" }, y); });
  el(s, "text", { x: 10, y: (H - B + T) / 2, transform: `rotate(-90 10 ${(H - B + T) / 2})`, "text-anchor": "middle" }, "greenness (NDVI)");
  el(s, "line", { x1: L, x2: W - R, y1: H - B, y2: H - B, class: "axis" });
  // fire marker
  const xf = xs(2024) - (xs(2024) - xs(2023)) / 2;
  el(s, "line", { x1: xf, x2: xf, y1: T, y2: H - B, stroke: "var(--pos)", "stroke-dasharray": "3 3" });
  el(s, "text", { x: xf + 4, y: T + 10 }, "fire");
  // pre-fire reference
  el(s, "line", { x1: L, x2: W - R, y1: ys(pre), y2: ys(pre), stroke: "var(--ink-2)", "stroke-dasharray": "1 3" });
  el(s, "text", { x: W - R, y: ys(pre) - 4, "text-anchor": "end" }, "before the fire");
  // evidence per forecast year: shade extrapolated years and label them (round 3, WP7)
  const ext = (segs || []).filter(g => g.status === "extrapolation").map(g => g.year);
  if (ext.length) {
    const xa = xs(Math.min(...ext)) - (xs(fcYears[1] ?? fcYears[0]) - xs(fcYears[0])) / 2, xb = W - R;
    el(s, "rect", { x: xa, y: T, width: xb - xa, height: H - B - T, fill: "var(--line)", opacity: 0.35 });
    el(s, "text", { x: (xa + xb) / 2, y: T + 10, "text-anchor": "middle" }, "extrapolated");
  }
  // band
  const last = years.length - 1;
  const bx = [years[last], ...fcYears], bl = [obs[last], ...q10], bh = [obs[last], ...q90], bm = [obs[last], ...q50];
  const poly = bx.map((y, i) => `${xs(y)},${ys(bh[i])}`).concat(bx.slice().reverse().map((y, i) => `${xs(y)},${ys(bl[bl.length - 1 - i])}`)).join(" ");
  tip(el(s, "polygon", { points: poly, fill: "var(--band)" }), "Likely range (10 to 90 percent)");
  el(s, "polyline", { points: bx.map((y, i) => `${xs(y)},${ys(bm[i])}`).join(" "), fill: "none", stroke: "var(--accent)", "stroke-width": 2, "stroke-dasharray": "5 3" });
  el(s, "polyline", { points: years.map((y, i) => Number.isFinite(obs[i]) ? `${xs(y)},${ys(obs[i])}` : "").join(" "), fill: "none", stroke: "var(--ink)", "stroke-width": 2 });
  years.forEach((y, i) => { if (Number.isFinite(obs[i])) tip(el(s, "circle", { cx: xs(y), cy: ys(obs[i]), r: 4, fill: "var(--ink)", stroke: "var(--surface)", "stroke-width": 2 }), `${y}: ${fmt(obs[i])} (measured)`); });
  fcYears.forEach((y, i) => {
    const seg = (segs || []).find(g => g.year === y), x = seg && seg.status === "extrapolation";
    tip(el(s, "circle", { cx: xs(y), cy: ys(q50[i]), r: 4, fill: "var(--surface)", stroke: "var(--accent)", "stroke-width": 2, ...(x ? { "stroke-dasharray": "2 2" } : {}) }),
      `${y}: ${fmt(q50[i])} forecast, likely ${fmt(q10[i])} to ${fmt(q90[i])}${seg ? ` (${segWords(seg)})` : ""}`);
  });
  return s;
}

export function segWords(seg) {
  if (seg.status === "extrapolation") return "extrapolation: no past test reaches this stage of recovery";
  const t = seg.tested_by[0];
  return t ? `tested at this stage, ${seg.years_ahead} year${seg.years_ahead > 1 ? "s" : ""} ahead, on ${t.backtest.replace("chetamon", "Chetamon")}: the range held ${Math.round(t.coverage_10_90 * 100)}% of ${t.cells.toLocaleString()} squares` : "stage analogue only";
}

// Probability as text, without claiming certainty: "<1%" and ">99%" at the ends
export function pctTxt(v) {
  if (!Number.isFinite(v)) return "–";
  if (v < 0.005) return "<1%";
  if (v > 0.995) return ">99%";
  return `${Math.round(v * 100)}%`;
}

// Contributions to one cell's risk, in percentage points, from the model's starting point.
// The last item can be "all other factors", so the bars add up exactly to the prediction.
export function contributions(items, base, p) {
  const W = 360, rowH = 26, L = 150, R = 44, T = 22;
  const H = T + rowH * items.length + 24;
  const m = Math.max(0.05, ...items.map(d => Math.abs(d.v)));
  const xs = scale(-m, m, L, W - R);
  const s = svg(W, H, `Starting from the model's starting point of ${pctTxt(base)}, these factors move this cell to ${pctTxt(p)}. ` +
    items.map(d => `${d.label}: ${d.v >= 0 ? "+" : "−"}${Math.abs(d.v * 100).toFixed(1)} points`).join("; "));
  el(s, "text", { x: xs(0), y: 12, "text-anchor": "middle" }, `starting point ${pctTxt(base)}`);
  el(s, "line", { x1: xs(0), x2: xs(0), y1: 16, y2: H - 20, class: "axis" });
  items.forEach((d, i) => {
    const y = T + i * rowH;
    el(s, "text", { x: L - 8, y: y + 15, "text-anchor": "end", style: "fill:var(--ink)" }, d.label);
    const x0 = xs(Math.min(0, d.v)), w = Math.max(2, Math.abs(xs(d.v) - xs(0)));
    tip(el(s, "rect", { x: x0, y: y + 4, width: w, height: 16, rx: 3, fill: d.v >= 0 ? "var(--pos)" : "var(--neg)",
      ...(d.other ? { "fill-opacity": 0.55, stroke: d.v >= 0 ? "var(--pos)" : "var(--neg)", "stroke-dasharray": "3 2" } : {}) }),
      `${d.label}: ${d.v >= 0 ? "raised" : "lowered"} risk by ${Math.abs(d.v * 100).toFixed(1)} points`);
    el(s, "text", { x: d.v >= 0 ? xs(d.v) + 4 : xs(d.v) - 4, y: y + 16, "text-anchor": d.v >= 0 ? "start" : "end" },
      `${d.v >= 0 ? "+" : "−"}${Math.abs(d.v * 100).toFixed(1)}`);
  });
  el(s, "text", { x: W - R, y: H - 4, "text-anchor": "end" }, "change in risk (percentage points)");
  return s;
}

// Predicted versus observed share, by tenths of predicted probability
export function calibration(points, label) {
  const W = 340, H = 300, L = 44, R = 12, T = 12, B = 40;
  const xs = scale(0, 1, L, W - R), ys = scale(0, 1, H - B, T);
  const s = svg(W, H, `Calibration of the ${label}: ` + points.map(p => `predicted ${fmt(p.pred)}, observed ${fmt(p.obs)}`).join("; "));
  for (let v = 0; v <= 1.001; v += 0.25) {
    el(s, "line", { x1: L, x2: W - R, y1: ys(v), y2: ys(v), class: "grid" });
    el(s, "text", { x: L - 6, y: ys(v) + 4, "text-anchor": "end" }, `${v * 100}%`);
    el(s, "text", { x: xs(v), y: H - B + 16, "text-anchor": "middle" }, `${v * 100}%`);
  }
  el(s, "line", { x1: xs(0), y1: ys(0), x2: xs(1), y2: ys(1), stroke: "var(--ink-2)", "stroke-dasharray": "4 4" });
  el(s, "polyline", { points: points.map(p => `${xs(p.pred)},${ys(p.obs)}`).join(" "), fill: "none", stroke: "var(--accent)", "stroke-width": 2 });
  points.forEach(p => tip(el(s, "circle", { cx: xs(p.pred), cy: ys(p.obs), r: 5, fill: "var(--accent)", stroke: "var(--surface)", "stroke-width": 2 }),
    `Predicted ${Math.round(p.pred * 100)}%, actually slow ${Math.round(p.obs * 100)}% (${p.n.toLocaleString()} cells)`));
  el(s, "text", { x: (L + W - R) / 2, y: H - 6, "text-anchor": "middle" }, "predicted chance of slow recovery");
  el(s, "text", { x: 12, y: (T + H - B) / 2, transform: `rotate(-90 12 ${(T + H - B) / 2})`, "text-anchor": "middle" }, "share that was slow");
  return s;
}

// Horizontal bars, one value per row. On narrow screens each label sits above its bar,
// so the text stays readable instead of shrinking with a wide chart.
const narrow = () => window.innerWidth < 600;
export function bars(rows, { unit = "", max, digits = 3, valueLabel = "" } = {}) {
  const stack = narrow();
  const W = stack ? 340 : 620, rowH = stack ? 40 : 24, L = stack ? 0 : 320, R = 60, T = 4;
  const H = T + rows.length * rowH + 22;
  const m = max ?? Math.max(...rows.map(r => r.v));
  const xs = scale(0, m, L, W - R);
  const s = svg(W, H, rows.map(r => `${r.label}: ${fmt(r.v, digits)}${unit}`).join("; "));
  rows.forEach((r, i) => {
    const y = T + i * rowH + (stack ? 16 : 0);
    if (stack) el(s, "text", { x: 0, y: y, style: "fill:var(--ink)" }, r.label);
    else el(s, "text", { x: L - 8, y: y + 15, "text-anchor": "end", style: "fill:var(--ink)" }, r.label);
    tip(el(s, "rect", { x: L, y: y + 4, width: Math.max(2, xs(r.v) - L), height: 15, rx: 3, fill: r.colour || "var(--accent)" }), `${r.label}: ${fmt(r.v, digits)}${unit}`);
    el(s, "text", { x: xs(r.v) + 4, y: y + 16 }, `${fmt(r.v, digits)}${unit}`);
  });
  if (valueLabel) el(s, "text", { x: W - (stack ? 0 : R), y: H - 4, "text-anchor": "end" }, valueLabel);
  return s;
}

// Bars that can go either way from zero (blue = lower, red = higher)
export function divergingBars(rows, { unit = "", digits = 1, valueLabel = "" } = {}) {
  const W = narrow() ? 380 : 620, rowH = 26, L = narrow() ? 140 : 200, R = 70, T = 4;
  const H = T + rows.length * rowH + 24;
  const m = Math.max(...rows.map(r => Math.abs(r.v)), 1e-6);
  const xs = scale(-m, m, L, W - R);
  const s = svg(W, H, rows.map(r => `${r.label}: ${r.v >= 0 ? "+" : "−"}${fmt(Math.abs(r.v), digits)}${unit}`).join("; "));
  el(s, "line", { x1: xs(0), x2: xs(0), y1: 0, y2: H - 22, class: "axis" });
  rows.forEach((r, i) => {
    const y = T + i * rowH;
    el(s, "text", { x: L - 10, y: y + 16, "text-anchor": "end", style: "fill:var(--ink)" }, r.label);
    tip(el(s, "rect", { x: xs(Math.min(0, r.v)), y: y + 5, width: Math.max(2, Math.abs(xs(r.v) - xs(0))), height: 15, rx: 3,
      fill: r.v >= 0 ? "var(--pos)" : "var(--neg)" }), `${r.label}: ${r.v >= 0 ? "+" : "−"}${fmt(Math.abs(r.v), digits)}${unit}`);
    el(s, "text", { x: r.v >= 0 ? xs(r.v) + 5 : xs(r.v) - 5, y: y + 17, "text-anchor": r.v >= 0 ? "start" : "end" },
      `${r.v >= 0 ? "+" : "−"}${fmt(Math.abs(r.v), digits)}${unit}`);
  });
  if (valueLabel) el(s, "text", { x: W - (narrow() ? 0 : R), y: H - 4, "text-anchor": "end" }, valueLabel);
  return s;
}

export { fmt };
