// Ticket 1/4 evidence: print the card at each step of Risk -> drier -> Forecast -> Risk for legacy
// array index 62 (and its stable cell_id when the build exports one). Works on any build.
// Usage: node tests/site/legacy62.mjs <base-url>
import { launch } from "./browser.mjs";
const base = process.argv[2] || "http://localhost:8000/";
const b = await launch(); const page = await b.newPage({ viewport: { width: 1280, height: 860 } });
const chip = () => page.locator("#cell-detail p").filter({ has: page.locator(".risk-chip") }).innerText();
const legend = async () => (await page.textContent("#legend")).replace(/\s+/g, " ").match(/\d+% of squares flagged[^.]*\.?[^.]*/)?.[0] ?? "";
const step = async (name) => { await page.waitForSelector("#cell-detail .risk-chip"); await page.waitForTimeout(600); console.log(`${name}: ${await chip()} | legend: ${await legend()} | ${page.url().split("#")[1]}`); };
await page.goto(base + "#/map?layer=risk&panel=open&cell=62&notour"); await page.waitForSelector("body[data-ready='1']");
await step("risk");
await page.selectOption("#summer", "drier"); await step("drier");
await page.click("[data-layer=forecast]"); await page.waitForSelector("#fcYear"); await step("forecast");
await page.click("[data-layer=risk]"); await step("back to risk");
await b.close();
