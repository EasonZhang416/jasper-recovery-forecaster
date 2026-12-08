// Loads the pipeline's output. Every number on screen comes from these files.
const BASE = "data/";
let manifestP = null;
const packCache = new Map();
const jsonCache = new Map();

export function manifest() {
  if (!manifestP) manifestP = fetch(BASE + "manifest.json").then(r => r.json());
  return manifestP;
}

export async function json(name) {
  if (!jsonCache.has(name)) jsonCache.set(name, fetch(BASE + name).then(r => r.json()));
  return jsonCache.get(name);
}

// A pack is a set of typed arrays in one file; manifest.json gives dtype, scale, offset, nodata.
export async function pack(name) {
  if (!packCache.has(name)) {
    packCache.set(name, (async () => {
      const man = await manifest();
      const entry = man.files.find(f => f.file === `${name}.bin`);
      if (!entry) throw new Error(`No pack ${name} in manifest`);
      const buf = await fetch(BASE + entry.file).then(r => r.arrayBuffer());
      const out = { rows: entry.rows };
      for (const a of entry.arrays) {
        const T = { int16: Int16Array, int32: Int32Array, uint8: Uint8Array, float32: Float32Array }[a.dtype];
        const raw = new T(buf, a.offset, a.length);
        const v = new Float32Array(a.length);
        for (let i = 0; i < a.length; i++) {
          const x = raw[i];
          v[i] = (a.nodata !== null && x === a.nodata) ? NaN : x * a.scale;
        }
        out[a.key] = v;
      }
      return out;
    })());
  }
  return packCache.get(name);
}

export const report = () => json("report.json");
