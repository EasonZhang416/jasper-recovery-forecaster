// Site checks, run before every deploy. Exits non-zero if any check fails.
// - accessibility (axe, serious and critical), console errors, failed requests
// - numbers on screen against report.json, read from the elements that show them
// - behaviour: what-if card matches the map, cross-layer card state (Risk -> drier -> Forecast -> Risk), exports, keyboard focus survives controls, zero weights,
//   phone buttons before the live map, bad links, skip link, tap lands on the drawn square,
//   failed downloads retry or show an error, no WebGL
// Usage: node tests/site/checks.mjs <base-url> <out-dir> [--no-links]
import AxeBuilder from "@axe-core/playwright";
import fs from "node:fs";
import { launch } from "./browser.mjs";

const base = process.argv[2] || "http://localhost:8000/";
const out = process.argv[3] || "tests/check-output";
const checkLinks = !process.argv.includes("--no-links");
fs.mkdirSync(out, { recursive: true });
const report = await (await fetch(new URL("data/report.json", base))).json();
const man = await (await fetch(new URL("data/manifest.json", base))).json();

async function pack(name) {
  const e = man.files.find(f => f.file === `${name}.bin`);
  const buf = await (await fetch(new URL(`data/${e.file}`, base))).arrayBuffer();
  const T = { int16: Int16Array, int32: Int32Array, uint8: Uint8Array, float32: Float32Array };
  const o = {};
  for (const a of e.arrays) { const r = new T[a.dtype](buf, a.offset, a.length); o[a.key] = Array.from(r, x => (a.nodata !== null && x === a.nodata) ? NaN : x * a.scale); }
  return o;
}
const pctTxt = v => v < 0.005 ? "<1%" : v > 0.995 ? ">99%" : `${Math.round(v * 100)}%`;

const results = { failures: [], axe: [], console: [], links: [], text: {} };
const fail = (what, detail) => results.failures.push({ what, detail });
const SCREENS = [
  ["map-greenness", "#/map?layer=greenness&notour"],
  ["map-gap", "#/map?layer=gap&notour"],
  ["map-risk", "#/map?layer=risk&notour"],
  ["map-cell", "#/map?layer=risk&cell=12000&panel=open&notour"],
  ["map-whatif", "#/map?layer=risk&summer=drier&cell=12000&panel=open&notour"],
  ["map-forecast", "#/map?layer=forecast&notour"],
  ["replant", "#/replant?panel=open&notour"],
  ["methods-report", "#/methods?tab=report&notour"],
  ["methods-checks", "#/methods?tab=checks&notour"],
  ["methods-transfer", "#/methods?tab=transfer&notour"],
  ["methods-more", "#/methods?tab=more&notour"],
  ["visits", "#/visits?notour"],
  ["about", "#/about?notour"],
  ["tour", "#/map?tour=0"],
];
const browser = await launch();
const links = new Set();
const ready = page => page.waitForSelector("body[data-ready='1']", { timeout: 45000 });
function watch(page, tag) {
  page.on("console", m => { if (m.type() === "error") results.console.push(`${tag}: ${m.text()}`); });
  page.on("pageerror", e => results.console.push(`${tag}: ${e.message}`));
  page.on("requestfailed", r => { if (!r.url().includes("tiles.maps.eox.at")) results.console.push(`${tag}: request failed ${r.url()}`); });
}

/* ---------- every screen, both themes, laptop and phone ---------- */
for (const theme of ["light", "dark"]) {
  for (const [w, h] of [[1440, 900], [390, 844]]) {
    const ctx = await browser.newContext({ viewport: { width: w, height: h }, colorScheme: theme });
    for (const [name, hash] of SCREENS) {
      const page = await ctx.newPage(); const tag = `${theme}/${w}/${name}`;
      watch(page, tag);
      await page.goto(base + hash);
      await ready(page).catch(() => fail("page ready", tag));
      await page.waitForTimeout(800);
      const axe = await new AxeBuilder({ page }).analyze();
      for (const v of axe.violations.filter(v => ["serious", "critical"].includes(v.impact)))
        results.axe.push({ screen: tag, id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.slice(0, 3).map(n => n.target.join(" ")) });
      for (const a of await page.$$eval("a[href]", as => as.map(a => a.href))) links.add(a);
      const sw = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
      if (sw > 0) fail("no sideways scroll", `${tag}: ${sw}px`);
      if (theme === "light" && w === 1440) results.text[name] = await page.evaluate(() => {
        const sel = ".view.active p, .view.active li, .view.active .note, .legend .s, .view.active figcaption, .tour:not([hidden]) p, .view.active h2";
        return [...document.querySelectorAll(sel)].map(e => e.innerText.replace(/\s+/g, " ").trim()).filter(Boolean).join("\n\n");
      });
      if (theme === "light" && w === 1440 && name === "methods-report") {
        const big = await page.$$eval(".big-num", els => els.map(e => e.textContent.trim()));
        const bt = report.forecast.backtests.find(b => b.fire === "jasper" && b.origin === "fall 2025")["2026"];
        const want = [report.classifier.main.auc.toFixed(3), report.regressor.main.r2.toFixed(2), bt.model.mae.toFixed(3)];
        if (JSON.stringify(big) !== JSON.stringify(want)) fail("report card numbers", `${big} vs ${want}`);
        const cells = await page.$$eval("#score-tables table:first-of-type tbody tr", trs => trs.map(tr => [...tr.cells].map(c => c.textContent)));
        const exp = [["main"], ["rf"], ["lr"]].map(([k]) => [report.classifier[k].auc.toFixed(3), report.classifier[k].precision.toFixed(2)]);
        cells.forEach((r, i) => { if (r[1] !== exp[i][0] || r[2] !== exp[i][1]) fail("score table", `${r} vs ${exp[i]}`); });
        const conf = await page.$$eval("#conf td", tds => tds.map(t => t.textContent));
        const cm = report.classifier.main.confusion;
        if (conf.join("|") !== [cm.tp, cm.fn, cm.fp, cm.tn].map(v => v.toLocaleString()).join("|")) fail("confusion matrix", conf.join("|"));
      }
      if (theme === "light" && w === 1440 && name === "methods-transfer") {
        const s = await page.innerText("#tabpanel .summary");
        for (const v of [report.transfer.class_main.jasper_cv.auc.toFixed(2), report.transfer.class_main.chetamon.auc.toFixed(2)])
          if (!s.includes(v)) fail("transfer summary", v);
      }
      await page.close();
    }
    await ctx.close();
  }
}

/* ---------- behaviour ---------- */
const risk = await pack("risk"), scen = await pack("scenarios");
async function fresh(hash, opts = {}) {
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 860 }, ...opts });
  const page = await ctx.newPage(); watch(page, `behaviour ${hash}`);
  await page.goto(base + hash); await ready(page);
  return { ctx, page };
}

// 1. What-if: the card shows the same number the map is coloured by, and the same flag
for (const summer of ["drier", "wetter"]) {
  const d = scen[`dprob_${summer}_0`];
  let cell = 0, best = -1;
  for (let i = 0; i < d.length; i++) if (Math.abs(d[i]) > best) { best = Math.abs(d[i]); cell = i; }
  const { ctx, page } = await fresh(`#/map?layer=risk&summer=${summer}&cell=${cell}&notour`);
  await page.waitForSelector(".risk-chip");
  const v = Math.min(1, Math.max(0, risk.p_main[cell] + d[cell]));
  const chip = await page.textContent(".risk-chip");
  if (!chip.startsWith(pctTxt(v))) fail("what-if card matches map", `${summer} cell ${cell}: card "${chip}", map ${pctTxt(v)}`);
  const flagged = (await page.textContent("#cell-detail")).includes("Flagged");
  if (flagged !== (v >= report.classifier.main.cutoff)) fail("what-if flag", `${summer} cell ${cell}`);
  await ctx.close();
}

// 1b. Cross-layer state (second audit, ticket 4). Legacy index 62 is the cell the audit used;
// it is resolved to its stable package cell_id first. On Risk the card shows the baseline; with
// a what-if it shows the what-if and names it; leaving Risk shows the baseline again, with no
// what-if left on the card, legend, flag or explanation, and returning to Risk starts from the baseline. Repeated for a second cell, with slow
// pack downloads and rapid changes, and after a deep-link reload.
{
  const pri = await pack("priority");
  const legacy = 62, legacyCellId = Math.round(pri.cell_id[legacy]);
  results.text.legacy_index_62_cell_id = String(legacyCellId);
  const d = scen.dprob_drier_0;
  let second = -1;
  for (let i = 0; i < d.length; i++) if (i !== legacy && Math.abs(d[i]) > 0.05 && risk.p_main[i] > 0.2 && risk.p_main[i] < 0.8) { second = i; break; }
  const chipText = page => page.locator("#cell-detail p").filter({ has: page.locator(".risk-chip") }).innerText();
  const settle = async page => { await page.waitForSelector("#cell-detail .risk-chip"); await page.waitForTimeout(400); };
  for (const [cell, slow] of [[legacy, false], [second, false], [second, true]]) {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 860 } });
    const page = await ctx.newPage(); watch(page, `cross-layer ${cell}${slow ? " slow" : ""}`);
    if (slow) await page.route("**/data/*.bin", async r => { await new Promise(res => setTimeout(res, 700)); await r.continue(); });
    await page.goto(base + `#/map?layer=risk&panel=open&cell=${cell}&notour`); await ready(page); await settle(page);
    const p0 = risk.p_main[cell], pd = Math.min(1, Math.max(0, p0 + d[cell]));
    const exp = (txt, want, what) => { if (!txt.startsWith(pctTxt(want))) fail("cross-layer card", `${what} cell ${cell}: "${txt.slice(0, 60)}" want ${pctTxt(want)}`); };
    exp(await chipText(page), p0, "risk baseline");
    await page.selectOption("#summer", "drier");
    if (slow) { await page.click("[data-layer=forecast]"); await page.click("[data-layer=risk]"); await page.selectOption("#summer", "drier"); }
    await page.waitForFunction(() => document.querySelector("#scen-qual")); await settle(page);
    exp(await chipText(page), pd, "drier");
    if (!(await page.textContent("#legend")).includes("What-if")) fail("cross-layer legend", `drier legend has no what-if, cell ${cell}`);
    if (!(await page.$("#shap-baseline-note"))) fail("cross-layer explanation", `drier card does not say the explanation is the baseline, cell ${cell}`);
    await page.click("[data-layer=forecast]"); await page.waitForSelector("#fcYear"); await settle(page);
    const fc = await chipText(page);
    exp(fc, p0, "forecast layer");
    if (fc.includes("what-if") || await page.$("#shap-baseline-note") || (await page.textContent("#legend")).includes("What-if")) fail("cross-layer forecast", `what-if text left on Forecast, cell ${cell}`);
    if (page.url().includes("summer=")) fail("cross-layer address", `summer kept in the address on Forecast: ${page.url()}`);
    await page.click("[data-layer=risk]"); await settle(page);
    exp(await chipText(page), p0, "back to risk");
    await page.selectOption("#summer", "drier"); await page.waitForFunction(() => document.querySelector("#scen-qual")); await settle(page);
    const url = page.url(); await page.reload(); await ready(page); await settle(page);
    exp(await chipText(page), pd, "deep-link reload");
    const flagShown = (await chipText(page)).includes("Flagged") && !(await chipText(page)).includes("Not flagged");
    if (flagShown !== (pd >= report.classifier.main.cutoff)) fail("cross-layer flag", `cell ${cell} after reload ${url}`);
    await ctx.close();
  }
}

// 1c. Field-visit exports carry the stable ID, release, spacing and the actual selected count
{
  const { ctx, page } = await fresh("#/replant?panel=open&notour");
  await page.waitForSelector("#rank .rank-btn");
  const leg = await page.textContent("#legend-replant");
  if (/Replanting/i.test(leg)) fail("field-visit wording", leg.slice(0, 60));
  const dl = page.waitForEvent("download"); await page.click("#dl-csv");
  const lines = fs.readFileSync(await (await dl).path(), "utf8").trim().split("\n");
  const head = lines[0].split(","), row = lines[1].split(",");
  for (const k of ["cell_id", "release", "status", "crs", "min_separation_m", "requested", "selected"]) if (!head.includes(k)) fail("export columns", k);
  if (+row[head.indexOf("selected")] !== lines.length - 1) fail("export selected count", `${row[head.indexOf("selected")]} vs ${lines.length - 1}`);
  await ctx.close();
}

// 2. Keyboard: arrow keys on a slider keep focus and keep working
{
  const { ctx, page } = await fresh("#/map?notour");
  await page.focus("#year"); await page.keyboard.press("ArrowLeft"); await page.keyboard.press("ArrowLeft");
  const r = await page.evaluate(() => [document.activeElement.id, document.querySelector("#year").value]);
  if (r[0] !== "year" || r[1] !== "2024") fail("slider keeps focus", JSON.stringify(r));
  await page.click("[data-layer=risk]");
  const id = await page.evaluate(() => document.activeElement.dataset.layer);
  if (id !== "risk") fail("layer button keeps focus", String(id));
  await ctx.close();
}

// 3. Field visits: all weights at zero clears the ranking and disables downloads; focus stays
{
  const { ctx, page } = await fresh("#/replant?panel=open&notour");
  await page.waitForSelector("#rank .rank-btn");
  for (const k of ["risk", "seed", "access"]) { await page.focus(`#w-${k}`); await page.keyboard.press("Home"); }
  const r = await page.evaluate(() => [document.activeElement.id, document.querySelectorAll("#rank li").length, document.querySelector("#dl-csv").disabled]);
  if (r[0] !== "w-access" || r[1] !== 0 || r[2] !== true) fail("zero weights", JSON.stringify(r));
  await ctx.close();
}

// 4. Phone: buttons work before the live map has loaded
{
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  const page = await ctx.newPage(); const errs = []; page.on("pageerror", e => errs.push(e.message));
  await page.goto(base + "#/map?notour&panel=open"); await ready(page);
  await page.click("#pick-high"); await page.waitForSelector("#cell-title", { timeout: 30000 }).catch(() => errs.push("no card"));
  await page.goto(base + "#/map?notour"); await page.reload(); await ready(page);
  await page.click("[data-basemap=terrain]"); await page.waitForTimeout(1500);
  if (errs.length) fail("phone buttons before live map", errs.join("; "));
  await ctx.close();
}

// 5. Bad links fall back to defaults instead of breaking the page
for (const q of ["layer=foo", "year=2018", "cell=99999", "fcYear=2031", "fcQ=q75", "summer=hot", "tour=9", "cell=-3"]) {
  const ctx = await browser.newContext(); const page = await ctx.newPage(); const errs = [];
  page.on("pageerror", e => errs.push(e.message));
  await page.goto(base + `#/map?notour&${q}`);
  await ready(page).catch(() => errs.push("not ready"));
  if (errs.length) fail("bad link", `${q}: ${errs.join("; ")}`);
  await ctx.close();
}

// 6. Skip link keeps the current page
{
  const { ctx, page } = await fresh("#/methods?notour");
  await page.keyboard.press("Tab"); await page.keyboard.press("Enter");
  const v = await page.evaluate(() => document.querySelector(".view.active").id);
  if (v !== "view-methods") fail("skip link", v);
  await ctx.close();
}

// 7. The drawn square under a point is the square a tap there selects (sampled over the whole grid)
{
  const { ctx, page } = await fresh("#/map?layer=risk&notour");
  const r = await page.evaluate(async () => {
    const M = await import("./js/map.js");
    const G = window.__forecaster.grid, R = 6378137;
    const mx = lon => R * lon * Math.PI / 180, my = lat => R * Math.log(Math.tan(Math.PI / 4 + lat * Math.PI / 360));
    const [nw, ne, se] = G.imgCorners;
    let n = 0, bad = 0;
    for (let i = 0; i < G.col.length; i += 37) {
      for (const [fx, fy] of [[0.5, 0.5], [0.2, 0.2], [0.8, 0.8], [0.2, 0.8], [0.8, 0.2]]) {
        const [lon, lat] = M.utm11inv(G.x0 + (G.col[i] + fx) * G.cell, G.y0 - (G.row[i] + fy) * G.cell);
        const c = Math.floor((mx(lon) - mx(nw[0])) / (mx(ne[0]) - mx(nw[0])) * G.W);
        const rr = Math.floor((my(nw[1]) - my(lat)) / (my(nw[1]) - my(se[1])) * G.H);
        n++; if (G.pix[rr * G.W + c] !== i || M.cellAt(G, lon, lat) !== i) bad++;
      }
    }
    return { n, bad };
  });
  // Points 20% in from a corner can fall on a neighbouring image pixel (pixels are a third of a square)
  if (r.bad / r.n > 0.02) fail("drawn square matches tapped square", JSON.stringify(r));
  await ctx.close();
}

// 8. A failed download is retried; a missing file shows an error, not an endless spinner
{
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 860 } });
  const page = await ctx.newPage(); let n = 0;
  await page.route("**/data/risk.bin", r => (n++ === 0 ? r.fulfill({ status: 503, body: "" }) : r.continue()));
  await page.goto(base + "#/map?layer=risk&cell=100&notour"); await ready(page);
  await page.waitForSelector(".risk-chip", { timeout: 20000 }).catch(() => fail("retry after a failed download", "card never loaded"));
  await ctx.close();
  const ctx2 = await browser.newContext(); const p2 = await ctx2.newPage();
  await p2.route("**/data/report.json", r => r.fulfill({ status: 404, body: "" }));
  await p2.goto(base + "#/map?notour"); await ready(p2).catch(() => {});
  const shown = await p2.evaluate(() => !document.querySelector("#error").hidden || /didn't load/.test(document.body.innerText));
  if (!shown) fail("missing file shows an error", "no message");
  await ctx2.close();
}

// 9. Without WebGL the page says so and the panel still works
{
  const b2 = await launch(["--disable-webgl", "--disable-3d-apis"]);
  const page = await (await b2.newContext({ viewport: { width: 1280, height: 860 } })).newPage();
  await page.goto(base + "#/map?notour&panel=open"); await ready(page).catch(() => fail("no WebGL", "not ready"));
  await page.click("#pick-high").catch(() => {});
  await page.waitForSelector("#cell-title", { timeout: 20000 }).catch(() => fail("no WebGL", "card did not open"));
  await b2.close();
}

// 10. Eight visits (exploratory demo): keyboard only, outcomes not fetched before the lock,
//     the "You" row matches the reveal file, delayed data, rapid route changes, GeoJSON export
{
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, acceptDownloads: true });
  const page = await ctx.newPage(); const errs = []; const reqs = [];
  page.on("pageerror", e => errs.push(e.message)); page.on("request", r => reqs.push(r.url()));
  await page.route("**/data/eight_visits_issue.json", async r => { await new Promise(res => setTimeout(res, 1500)); await r.continue(); });
  await page.goto(base + "#/visits?notour"); await ready(page);
  const loading = await page.evaluate(() => /Loading the patches/.test(document.querySelector("#visits-body").innerText));
  if (!loading) fail("visits: delayed data shows a loading message", "none");
  await page.waitForSelector("#visits-body input[data-i]", { timeout: 20000 });
  const n = await page.$$eval("#visits-body input[data-i]", xs => xs.length);
  for (let i = 0; i < n; i++) {
    const picked = await page.$$eval("#visits-body input[data-i]:checked", xs => xs.length);
    if (picked >= 8) break;
    await page.focus(`#visits-body input[data-i="${i}"]`); await page.keyboard.press("Space");
  }
  const st = await page.evaluate(() => [document.querySelectorAll("#visits-body input[data-i]:checked").length, document.activeElement?.dataset?.i ?? null]);
  if (st[0] !== 8 || st[1] === null) fail("visits: keyboard picks keep focus", JSON.stringify(st));
  if (reqs.some(u => u.includes("eight_visits_reveal"))) fail("visits: outcomes fetched before the lock", "reveal requested early");
  const [dl] = await Promise.all([page.waitForEvent("download"), page.click("#v-dl")]);
  const gj = JSON.parse(fs.readFileSync(await dl.path(), "utf8"));
  if (gj.features.length !== n || gj.metadata.status !== "exploratory" || gj.features.filter(f => f.properties.picked).length !== 8 || gj.features.some(f => ["useful", "unverified", "deficit_cells"].some(k => k in f.properties)))
    fail("visits: GeoJSON export", `${gj.features.length} features, status ${gj.metadata.status}`);
  await page.focus("#v-lock"); await page.keyboard.press("Enter");
  await page.waitForFunction(() => document.activeElement?.id === "v-reveal");
  if (reqs.some(u => u.includes("eight_visits_reveal"))) fail("visits: outcomes fetched at lock", "");
  await page.keyboard.press("Enter");
  await page.waitForSelector("#v-dist svg, #v-dist figure", { timeout: 20000 }).catch(() => fail("visits: reveal", "no distribution chart"));
  const mine = await page.evaluate(() => [...document.querySelectorAll("#visits-body table")].flatMap(t => [...t.querySelectorAll("tbody tr")]).find(tr => tr.cells[0]?.textContent === "You")?.cells[2]?.textContent);
  const rv = await (await fetch(new URL("data/eight_visits_reveal.json", base))).json();
  const iss = await (await fetch(new URL("data/eight_visits_issue.json", base))).json();
  const ids = await page.$$eval("#visits-body input[data-i]:checked", xs => xs.map(x => +x.dataset.i));
  const want = ids.map(i => iss.patches[i].patch_id).filter(p => rv.patches[p].useful).length;
  if (String(want) !== String(mine)) fail("visits: your useful visits match the reveal file", `${mine} vs ${want}`);
  for (const h of ["#/map?notour", "#/visits?notour", "#/methods?notour", "#/visits?notour", "#/about?notour", "#/visits?notour"]) await page.evaluate(x => { location.hash = x; }, h.slice(1));
  await page.waitForTimeout(800);
  const vis = await page.evaluate(() => document.querySelector(".view.active")?.id);
  if (vis !== "view-visits") fail("visits: rapid route changes end on the right page", String(vis));
  const sw = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  if (sw > 0) fail("visits: no sideways scroll on a phone", `${sw}px`);
  if (errs.length) fail("visits: page errors", errs.join("; "));
  await ctx.close();
}

if (checkLinks) for (const l of links) {
  if (l.startsWith(base) || l.startsWith("blob:")) continue;
  try { const r = await fetch(l, { method: "GET", redirect: "follow" }); results.links.push({ url: l, status: r.status }); }
  catch (e) { results.links.push({ url: l, status: `error ${e.message}` }); }
}
await browser.close();
for (const a of results.axe) fail("axe", `${a.screen} ${a.id}: ${a.nodes.join(", ")}`);
for (const c of results.console) fail("console", c);
fs.writeFileSync(`${out}/site-checks.json`, JSON.stringify(results, null, 1));
for (const [k, v] of Object.entries(results.text)) fs.writeFileSync(`${out}/text-${k}.txt`, v);
const badLinks = results.links.filter(l => l.status !== 200);
console.log(`axe serious/critical: ${results.axe.length}; console errors: ${results.console.length}; links checked: ${results.links.length} (${badLinks.length} not 200, warning only)`);
if (badLinks.length) console.log(JSON.stringify(badLinks));
if (results.failures.length) {
  console.log(`FAILED ${results.failures.length} check(s):`);
  for (const f of results.failures.slice(0, 40)) console.log(` - ${f.what}: ${f.detail}`);
  process.exit(1);
}
console.log("All site checks passed.");
