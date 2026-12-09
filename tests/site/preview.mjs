// Make the still map picture that phones see before the live map loads (site/img/map-preview.webp).
// Usage: node tests/site/preview.mjs [base-url]   (needs the local server running)
import { launch } from "./browser.mjs";
import { execFileSync } from "node:child_process";

const base = process.argv[2] || "http://localhost:8000/";
const browser = await launch();
const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
const page = await ctx.newPage();
await page.goto(base + "#/map?notour&live", { waitUntil: "load" });
await page.waitForSelector("body[data-ready='1']", { timeout: 60000 });
await page.addStyleTag({ content: ".maplibregl-control-container, .legend, .basemap-switch { display: none !important; }" });
await page.waitForTimeout(6000);
await page.locator("#map").screenshot({ path: "/tmp/map-preview.png" });
await browser.close();
// Shrink to 1.5x phone width and save as WebP (about 100 KB) with the project's Python.
execFileSync(process.env.PYTHON || "python", ["-c", "from PIL import Image; im=Image.open('/tmp/map-preview.png').convert('RGB'); im=im.resize((585, round(im.height*585/im.width)), Image.LANCZOS); im.save('site/img/map-preview.webp','WEBP',quality=55,method=6)"]);
console.log("wrote site/img/map-preview.webp");
