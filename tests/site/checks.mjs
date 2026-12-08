// Site checks: accessibility (axe), console errors, links, on-screen numbers vs report.json,
// and the interface text for the writing scan. Usage: node tests/site/checks.mjs <base-url> <out-dir>
import { chromium } from "playwright-core";
import AxeBuilder from "@axe-core/playwright";
import fs from "node:fs";

const base = process.argv[2] || "http://localhost:8000/";
const out = process.argv[3] || "tests/check-output";
fs.mkdirSync(out, { recursive: true });
const report = await (await fetch(new URL("data/report.json", base))).json();

const SCREENS = [
  ["map-greenness", "#/map?layer=greenness&notour"],
  ["map-gap", "#/map?layer=gap&notour"],
  ["map-risk", "#/map?layer=risk&notour"],
  ["map-cell", "#/map?layer=risk&cell=12000&panel=open&notour"],
  ["map-forecast", "#/map?layer=forecast&summer=dry&notour"],
  ["replant", "#/replant?panel=open&notour"],
  ["methods-report", "#/methods?tab=report&notour"],
  ["methods-transfer", "#/methods?tab=transfer&notour"],
  ["methods-more", "#/methods?tab=more&notour"],
  ["about", "#/about?notour"],
  ["tour", "#/map?tour=0"],
];
const browser = await chromium.launch({ executablePath: "/usr/bin/google-chrome", args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] });
const results = { axe: [], console: [], links: [], numbers: [], text: {} };
const links = new Set();

for (const theme of ["light", "dark"]) {
  for (const [w, h] of [[1440, 900], [390, 844]]) {
    const ctx = await browser.newContext({ viewport: { width: w, height: h }, colorScheme: theme });
    for (const [name, hash] of SCREENS) {
      const page = await ctx.newPage();
      page.on("console", m => { if (m.type() === "error") results.console.push(`${theme}/${w}/${name}: ${m.text()}`); });
      page.on("pageerror", e => results.console.push(`${theme}/${w}/${name}: ${e.message}`));
      page.on("requestfailed", r => results.console.push(`${theme}/${w}/${name}: request failed ${r.url()}`));
      await page.goto(base + hash);
      await page.waitForSelector("body[data-ready='1']", { timeout: 30000 }).catch(() => results.console.push(`${theme}/${w}/${name}: not ready`));
      await page.waitForTimeout(1500);
      const axe = await new AxeBuilder({ page }).exclude(".maplibregl-canvas").analyze();
      for (const v of axe.violations.filter(v => ["serious", "critical"].includes(v.impact)))
        results.axe.push({ screen: `${theme}/${w}/${name}`, id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.slice(0, 3).map(n => n.target.join(" ")) });
      for (const a of await page.$$eval("a[href]", as => as.map(a => a.href))) links.add(a);
      if (theme === "light" && w === 1440) results.text[name] = await page.evaluate(() => {
        // prose only: paragraphs, list items, notes, legend notes, captions and tour text (not button or axis labels)
        const sel = ".view.active p, .view.active li:not(.rank li), .view.active .note, .legend .s, .view.active figcaption, .tour:not([hidden]) p, .view.active h2";
        return [...document.querySelectorAll(sel)].map(e => e.innerText.replace(/\s+/g, " ").trim()).filter(Boolean).join("\n\n");
      });
      if (theme === "light" && w === 1440 && name === "methods-report") {
        const txt = await page.innerText("#methods-body");
        const want = [
          ["main AUC", report.classifier.main.auc.toFixed(3)], ["LR AUC", report.classifier.lr.auc.toFixed(3)],
          ["RF AUC", report.classifier.rf.auc.toFixed(3)], ["main R2", report.regressor.main.r2.toFixed(3)],
          ["linear R2", report.regressor.linear.r2.toFixed(3)], ["forecast MAE", report.forecast.backtest_jasper.model.mae.toFixed(3)],
          ["persistence MAE", report.forecast.backtest_jasper.persistence.mae.toFixed(3)],
          ["TP", report.classifier.main.confusion.tp.toLocaleString("en-CA")], ["TN", report.classifier.main.confusion.tn.toLocaleString("en-CA")],
          ["coverage", `${Math.round(report.forecast.backtest_jasper.model.coverage_10_90 * 100)}%`],
        ];
        for (const [k, v] of want) results.numbers.push({ what: k, expected: v, found: txt.includes(v) });
      }
      if (theme === "light" && w === 1440 && name === "methods-transfer") {
        const txt = await page.innerText("#methods-body");
        for (const [k, v] of [["Jasper AUC", report.transfer.class_main.jasper_cv.auc.toFixed(2)], ["Chetamon AUC", report.transfer.class_main.chetamon.auc.toFixed(2)]])
          results.numbers.push({ what: k, expected: v, found: txt.includes(v) });
      }
      await page.close();
    }
    await ctx.close();
  }
}
for (const l of links) {
  if (l.startsWith(base) || l.startsWith("blob:")) continue;
  try { const r = await fetch(l, { method: "GET", redirect: "follow" }); results.links.push({ url: l, status: r.status }); }
  catch (e) { results.links.push({ url: l, status: `error ${e.message}` }); }
}
await browser.close();
fs.writeFileSync(`${out}/site-checks.json`, JSON.stringify(results, null, 1));
for (const [k, v] of Object.entries(results.text)) fs.writeFileSync(`${out}/text-${k}.txt`, v);
console.log(`axe serious/critical: ${results.axe.length}; console errors: ${results.console.length}; links: ${results.links.length} (${results.links.filter(l => l.status !== 200).length} not 200); numbers: ${results.numbers.filter(n => n.found).length}/${results.numbers.length} found`);
if (results.axe.length) console.log(JSON.stringify(results.axe.slice(0, 10), null, 1));
if (results.console.length) console.log(results.console.slice(0, 10).join("\n"));
console.log(JSON.stringify(results.links.filter(l => l.status !== 200)));
console.log(JSON.stringify(results.numbers.filter(n => !n.found)));
