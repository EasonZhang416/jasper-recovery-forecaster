// Screenshot every screen in light and dark mode at phone (390 px) and laptop (1440 px) width.
// Usage: node tests/site/screens.mjs <base-url> <out-dir>
import { chromium } from "playwright-core";
import fs from "node:fs";

const base = process.argv[2] || "http://localhost:8000/";
const out = process.argv[3] || "tests/screenshots";
const only = process.argv[4];
fs.mkdirSync(out, { recursive: true });

export const SCREENS = [
  ["map-greenness", "#/map?layer=greenness&year=2026&notour"],
  ["map-risk", "#/map?layer=risk&notour"],
  ["map-risk-observed", "#/map?layer=risk&observed=1&notour"],
  ["map-gap", "#/map?layer=gap&gapYear=2026&notour"],
  ["map-cell", "#/map?layer=risk&cell=CELL&panel=open&notour"],
  ["map-forecast", "#/map?layer=forecast&fcYear=2030&notour"],
  ["map-whatif", "#/map?layer=forecast&fcYear=2030&summer=dry&panel=open&notour"],
  ["map-terrain", "#/map?layer=greenness&basemap=terrain&notour"],
  ["replant", "#/replant?panel=open&notour"],
  ["methods-report", "#/methods?tab=report&notour"],
  ["methods-transfer", "#/methods?tab=transfer&notour"],
  ["methods-more", "#/methods?tab=more&notour"],
  ["about", "#/about?notour"],
  ["tour", "#/map?tour=0"],
];
const CELL = process.env.CELL || "12000";
const browser = await chromium.launch({ executablePath: "/usr/bin/google-chrome", args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
const errors = [];
for (const [w, h, dev] of [[1440, 900, "laptop"], [390, 844, "phone"]]) {
  for (const theme of ["light", "dark"]) {
    const ctx = await browser.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 1, colorScheme: theme, hasTouch: dev === "phone", isMobile: dev === "phone" });
    for (const [name, hash] of SCREENS) {
      if (only && !name.startsWith(only)) continue;
      const page = await ctx.newPage();
      page.on("console", m => { if (m.type() === "error") errors.push(`${dev}/${theme}/${name}: ${m.text()}`); });
      page.on("pageerror", e => errors.push(`${dev}/${theme}/${name}: ${e.message}`));
      await page.goto(base + hash.replace("CELL", CELL), { waitUntil: "load" });
      try { await page.waitForSelector("body[data-ready='1']", { timeout: 30000 }); } catch { errors.push(`${dev}/${theme}/${name}: not ready after 30 s`); }
      await page.waitForTimeout(name.startsWith("map") || name === "replant" || name === "methods-transfer" ? 3500 : 600);
      if (!name.startsWith("map") && name !== "replant" && name !== "tour")
        await page.addStyleTag({ content: "html,body,main,.view.page{height:auto!important;overflow:visible!important}" });
      await page.screenshot({ path: `${out}/${dev}-${theme}-${name}.png`, fullPage: !name.startsWith("map") && name !== "replant" && name !== "tour" });
      await page.close();
    }
    await ctx.close();
  }
}
await browser.close();
fs.writeFileSync(`${out}/console-errors.txt`, errors.join("\n"));
console.log(`done; ${errors.length} console errors`);
if (errors.length) console.log(errors.slice(0, 20).join("\n"));
