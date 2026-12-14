// Loads the pipeline's output. Every number on screen comes from these files.
// Each download is checked (HTTP status and, for packs, the byte length in manifest.json).
// A failed download is retried once, then dropped from the cache so the next request tries
// again, and the error is passed on so the page can say what went wrong.
const BASE = "data/";
const packCache = new Map();
const jsonCache = new Map();
const listeners = new Set();

export function onError(fn) { listeners.add(fn); }
function emit(err) { for (const fn of listeners) try { fn(err); } catch (e) { /* ignore */ } }

async function get(url, kind) {
  let last;
  for (let attempt = 0; attempt < 2; attempt++) {
    try {
      const r = await fetch(url, attempt ? { cache: "reload" } : undefined);
      if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
      return kind === "json" ? await r.json() : await r.arrayBuffer();
    } catch (e) {
      last = e;
      await new Promise(res => setTimeout(res, 400));
    }
  }
  throw last;
}

function cached(cache, key, make) {
  if (!cache.has(key)) {
    const p = make().catch(e => { cache.delete(key); emit(e); throw e; });
    cache.set(key, p);
  }
  return cache.get(key);
}

export const manifest = () => cached(jsonCache, "manifest.json", () => get(BASE + "manifest.json", "json"));
export const json = (name) => cached(jsonCache, name, () => get(BASE + name, "json"));

const TYPES = { int16: Int16Array, int32: Int32Array, uint8: Uint8Array, float32: Float32Array };

// A pack is a set of typed arrays in one file; manifest.json gives dtype, scale, offset, nodata.
export function pack(name) {
  return cached(packCache, name, async () => {
    const man = await manifest();
    const entry = man.files.find(f => f.file === `${name}.bin`);
    if (!entry) throw new Error(`No pack ${name} in manifest`);
    const buf = await get(BASE + entry.file, "bin");
    if (buf.byteLength !== entry.bytes) throw new Error(`${entry.file}: ${buf.byteLength} bytes, manifest says ${entry.bytes}`);
    const out = { rows: entry.rows };
    for (const a of entry.arrays) {
      const raw = new TYPES[a.dtype](buf, a.offset, a.length);
      // Coordinates keep full precision; everything else fits Float32.
      const v = new (a.unit === "degrees" ? Float64Array : Float32Array)(a.length);
      for (let i = 0; i < a.length; i++) {
        const x = raw[i];
        v[i] = (a.nodata !== null && x === a.nodata) ? NaN : x * a.scale;
      }
      out[a.key] = v;
    }
    return out;
  });
}

export const report = () => json("report.json");

// Match exact response bytes to the release manifest. This detects accidental mixing
// and corruption. It cannot authenticate a compromised origin serving both files.
export function verifiedVisit(name) {
  return cached(jsonCache, "verified:" + name, async () => {
    const entry = (await manifest()).files.find(f => f.file === name);
    const bytes = await get(BASE + name, "bytes");
    const digest = Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)),
      v => v.toString(16).padStart(2, "0")).join("");
    if (!entry || digest !== entry.sha256) throw new Error("Visit asset digest mismatch");
    return JSON.parse(new TextDecoder().decode(bytes));
  });
}
