// One way to start the browser for every site script: Playwright's own Chromium, or the
// browser at CHROME_PATH if set. Software WebGL (SwiftShader) so maps draw without a GPU.
import { chromium } from "playwright";

export function launch(extra = []) {
  return chromium.launch({
    ...(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {}),
    args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", ...extra],
  });
}
