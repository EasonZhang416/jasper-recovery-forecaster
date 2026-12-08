// Colour-blind-safe scales. Viridis and cividis for magnitude, a blue-red diverging scale
// (grey midpoint) only for errors and changes that can go either way.
export const VIRIDIS = ["#440154", "#482878", "#3e4989", "#31688e", "#26828e", "#1f9e89", "#35b779", "#6ece58", "#b5de2b", "#fde725"];
export const CIVIDIS = ["#00224e", "#123570", "#3b496c", "#575d6d", "#707173", "#8a8779", "#a69d75", "#c4b56c", "#e4cf5b", "#fee838"];
export const DIVERGING = ["#2166ac", "#4393c3", "#92c5de", "#d1e5f0", "#d9d9d9", "#fddbc7", "#f4a582", "#d6604d", "#b2182b"];

export function stops(ramp, lo, hi) {
  const out = [];
  ramp.forEach((c, i) => { out.push(lo + (hi - lo) * i / (ramp.length - 1), c); });
  return out;
}

export function gradientCss(ramp) {
  return `linear-gradient(to right, ${ramp.map((c, i) => `${c} ${(100 * i / (ramp.length - 1)).toFixed(0)}%`).join(", ")})`;
}

export function colourAt(ramp, t) {
  t = Math.max(0, Math.min(1, t));
  const x = t * (ramp.length - 1), i = Math.min(ramp.length - 2, Math.floor(x)), f = x - i;
  const a = hex(ramp[i]), b = hex(ramp[i + 1]);
  return `rgb(${a.map((v, k) => Math.round(v + (b[k] - v) * f)).join(",")})`;
}
const hex = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));

// Fast colour lookup for painting cells: value -> [r,g,b], or null for no data
export function rampFn(ramp, lo, hi) {
  const lut = Array.from({ length: 256 }, (_, k) => colourAt(ramp, k / 255).match(/\d+/g).map(Number));
  return v => Number.isFinite(v) ? lut[Math.max(0, Math.min(255, Math.round((v - lo) / (hi - lo) * 255)))] : null;
}
export function catFn(map) {
  const m = new Map(Object.entries(map).map(([k, c]) => [Number(k), hex(c)]));
  return v => m.get(v) ?? null;
}
