"""Release gate: compare two builds of site/data by their real file contents (round 3, WP3).

The old check compared a manifest with itself. This one reads the files.

  verify DIR            Every file the manifest lists exists, has the listed size and SHA-256,
                        every pack decodes to the listed number of values, offsets do not overlap,
                        feature names are unique and stable cell IDs are unique.
  compare A B           verify both, then compare layouts (file list, feature order, counts,
                        label/target, and per array: key, dtype, scale, offset, nodata, length,
                        unit), stable IDs and decoded values. Differences are classified against
                        release/tolerances.json: "identical", "tolerated" (declared, with the
                        largest difference) or "failed". Exit code 1 on any failure.
  compare A --target SHA
                        B is the site/data of an immutable commit (full 40-character SHA), read
                        with `git archive`, so nothing in the working tree is used.
  fetch URL DIR         Download a published site's manifest and every listed file into DIR,
                        for an independent comparison with the audited commit.

Examples
  python -m release.compare_build verify site/data
  JASPER_OUT=rebuilt python -m pipeline.run && python -m release.compare_build compare site/data rebuilt --json rebuilt/compare.json
  python -m release.compare_build fetch https://easonzhang416.github.io/jasper-recovery-forecaster/data/ /tmp/live
  python -m release.compare_build compare /tmp/live --target 5cdd0399cc6ef87972247178d3f1d4f405c468b7
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
TOLERANCES = Path(__file__).with_name("tolerances.json")
ID_KEYS = {"cell_id"}  # stable identifiers: must match exactly, whatever the tolerance file says


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def manifest(d: Path) -> dict:
    return json.loads((d / "manifest.json").read_text())


def decode(entry: dict, raw: bytes) -> dict[str, np.ndarray]:
    out = {}
    for a in entry["arrays"]:
        dt = np.dtype(a["dtype"]).newbyteorder("<")
        v = np.frombuffer(raw, dtype=dt, count=a["length"], offset=a["offset"]).astype(float)
        if a["nodata"] is not None:
            v[v == a["nodata"]] = np.nan
        out[a["key"]] = v * a["scale"]
    return out


def layout(m: dict) -> dict:
    out = {"files": [e["file"] for e in m["files"]], "features": m.get("features"), "cells": m.get("cells"),
           "label": m.get("label"), "target": m.get("target"), "data_version": m.get("data_version")}
    for e in m["files"]:
        out[e["file"]] = {"format": e.get("format"), "rows": e.get("rows"),
                          "arrays": [(a["key"], a["dtype"], a["scale"], a["nodata"], a["offset"], a["length"], a.get("unit"))
                                     for a in e.get("arrays", [])]}
    return out


def diff_layout(a: dict, b: dict) -> list[str]:
    la, lb = layout(a), layout(b)
    return [k for k in sorted(set(la) | set(lb)) if la.get(k) != lb.get(k)]


def verify(d: Path) -> list[str]:
    """Problems with one build: the manifest against the real files."""
    p: list[str] = []
    try:
        m = manifest(d)
    except Exception as e:  # noqa: BLE001
        return [f"manifest.json unreadable: {e}"]
    feats = m.get("features") or []
    if len(feats) != len(set(feats)):
        p.append("features: duplicate names")
    for e in m["files"]:
        f = d / e["file"]
        if not f.exists():
            p.append(f"{e['file']}: listed but missing")
            continue
        raw = f.read_bytes()
        if e.get("bytes") is not None and len(raw) != e["bytes"]:
            p.append(f"{e['file']}: {len(raw)} bytes, manifest says {e['bytes']}")
        if sha(raw) != e.get("sha256"):
            p.append(f"{e['file']}: SHA-256 differs from the manifest")
        if e.get("format") != "pack":
            continue
        spans = []
        for a in e["arrays"]:
            n = a["length"] * np.dtype(a["dtype"]).itemsize
            spans.append((a["offset"], a["offset"] + n, a["key"]))
            if a["length"] != e.get("rows"):
                p.append(f"{e['file']}:{a['key']}: length {a['length']} but the file has {e.get('rows')} rows")
            if a["offset"] % np.dtype(a["dtype"]).itemsize:
                p.append(f"{e['file']}:{a['key']}: offset not aligned to {a['dtype']}")
        spans.sort()
        if spans and spans[-1][1] > len(raw):
            p.append(f"{e['file']}: arrays end at byte {spans[-1][1]} but the file has {len(raw)} bytes")
        for (s0, e0, k0), (s1, _, k1) in zip(spans, spans[1:]):
            if s1 < e0:
                p.append(f"{e['file']}: {k0} and {k1} overlap")
        if len({k for *_, k in spans}) != len(spans):
            p.append(f"{e['file']}: duplicate array keys")
        if not p or not any(x.startswith(e["file"]) for x in p):
            vals = decode(e, raw)
            for k in ID_KEYS & set(vals):
                v = vals[k]
                if np.isnan(v).any() or len(np.unique(v)) != len(v):
                    p.append(f"{e['file']}:{k}: stable IDs missing or not unique")
    return p


def _json_diff(a, b, where="") -> tuple[float, list[str]]:
    """Largest numeric difference, and structural differences (keys, lengths, strings)."""
    if isinstance(a, dict) and isinstance(b, dict):
        worst, s = 0.0, []
        if a.keys() != b.keys():
            s.append(f"{where}: keys differ ({sorted(set(a) ^ set(b))[:5]})")
        for k in a.keys() & b.keys():
            w, ss = _json_diff(a[k], b[k], f"{where}.{k}")
            worst, s = max(worst, w), s + ss
        return worst, s
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return 0.0, [f"{where}: length {len(a)} vs {len(b)}"]
        worst, s = 0.0, []
        for i, (x, y) in enumerate(zip(a, b)):
            w, ss = _json_diff(x, y, f"{where}[{i}]")
            worst, s = max(worst, w), s + ss
        return worst, s
    num = (int, float)
    if isinstance(a, num) and isinstance(b, num) and not isinstance(a, bool) and not isinstance(b, bool):
        return abs(float(a) - float(b)), []
    return 0.0, ([] if a == b else [f"{where}: {str(a)[:40]!r} vs {str(b)[:40]!r}"])


def compare(a: Path, b: Path, tol: dict | None = None) -> dict:
    tol = tol if tol is not None else json.loads(TOLERANCES.read_text())
    allowed = tol.get("tolerated", {})
    res = {"a": str(a), "b": str(b), "verify_a": verify(a), "verify_b": verify(b), "layout": [], "files": {}}
    ma, mb = manifest(a), manifest(b)
    res["layout"] = diff_layout(ma, mb)
    eb = {e["file"]: e for e in mb["files"]}
    for e in ma["files"]:
        f = e["file"]
        if f not in eb or not (a / f).exists() or not (b / f).exists():
            res["files"][f] = {"status": "failed", "why": "missing in one build"}
            continue
        ra, rb = (a / f).read_bytes(), (b / f).read_bytes()
        if ra == rb:
            res["files"][f] = {"status": "identical"}
            continue
        r: dict = {"status": "failed", "arrays": {}}
        if e.get("format") == "pack" and f not in res["layout"]:
            va, vb = decode(e, ra), decode(eb[f], rb)
            bad = False
            for k in va:
                x, y = va[k], vb[k]
                nan_ok = bool(np.array_equal(np.isnan(x), np.isnan(y)))
                d = float(np.nanmax(np.abs(x - y))) if nan_ok and np.isfinite(x).any() else (0.0 if nan_ok else float("inf"))
                n = int(np.sum(~np.isclose(x, y, rtol=0, atol=0, equal_nan=True)))
                if d == 0 and nan_ok:
                    continue
                lim = 0.0 if k in ID_KEYS else allowed.get(f"{f}:{k}", {}).get("max_abs", 0.0)
                ok = nan_ok and d <= lim
                r["arrays"][k] = {"max_abs": d, "n_changed": n, "allowed": lim, "ok": ok}
                bad |= not ok
            r["status"] = "failed" if bad else "tolerated"
        elif f.endswith(".json") and f not in res["layout"]:
            d, struct = _json_diff(json.loads(ra), json.loads(rb))
            lim = allowed.get(f, {}).get("max_abs", 0.0)
            r.update(max_abs=d, structural=struct[:20], allowed=lim)
            r["status"] = "tolerated" if not struct and d <= lim else "failed"
        else:
            r["why"] = "bytes differ"
        res["files"][f] = r
    res["ok"] = not (res["verify_a"] or res["verify_b"] or res["layout"]
                     or any(v["status"] == "failed" for v in res["files"].values()))
    res["identical"] = res["ok"] and all(v["status"] == "identical" for v in res["files"].values())
    return res


def from_commit(target: str, dest: Path) -> Path:
    if len(target) != 40 or any(c not in "0123456789abcdef" for c in target):
        raise SystemExit("--target must be a full 40-character commit SHA (immutable); tags and branches can move")
    blob = subprocess.run(["git", "archive", "--format=tar", target, "site/data"], cwd=ROOT,
                          check=True, capture_output=True).stdout
    with tarfile.open(fileobj=io.BytesIO(blob)) as t:
        t.extractall(dest, filter="data")
    return dest / "site" / "data"


def fetch(url: str, dest: Path) -> Path:
    dest.mkdir(parents=True, exist_ok=True)
    url = url.rstrip("/") + "/"

    def get(name: str) -> bytes:
        with urllib.request.urlopen(url + name, timeout=60) as r:  # noqa: S310 (https URL given by the user)
            return r.read()
    m = get("manifest.json")
    (dest / "manifest.json").write_bytes(m)
    for e in json.loads(m)["files"]:
        if "/" in e["file"] or e["file"].startswith("."):
            raise SystemExit(f"refusing odd file name in the fetched manifest: {e['file']!r}")
        (dest / e["file"]).write_bytes(get(e["file"]))
    return dest


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("verify"); v.add_argument("dir", type=Path)
    c = sub.add_parser("compare"); c.add_argument("a", type=Path); c.add_argument("b", type=Path, nargs="?")
    c.add_argument("--target", help="full commit SHA whose site/data is B")
    c.add_argument("--json", type=Path, help="write the machine-readable comparison here")
    c.add_argument("--strict", action="store_true", help="fail on tolerated differences too")
    f = sub.add_parser("fetch"); f.add_argument("url"); f.add_argument("dir", type=Path)
    a = ap.parse_args(argv)
    if a.cmd == "verify":
        p = verify(a.dir)
        print("\n".join(p) if p else f"{a.dir}: every listed file matches its manifest")
        return 1 if p else 0
    if a.cmd == "fetch":
        print("fetched into", fetch(a.url, a.dir))
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        b = from_commit(a.target, Path(tmp)) if a.target else a.b
        if b is None:
            raise SystemExit("give B or --target SHA")
        res = compare(a.a, b)
        if a.target:
            res["b"] = f"commit {a.target}"
    if a.json:
        a.json.parent.mkdir(parents=True, exist_ok=True)
        a.json.write_text(json.dumps(res, indent=1) + "\n")
    summary = {k: v["status"] for k, v in res["files"].items()}
    print(json.dumps({"ok": res["ok"], "identical": res["identical"], "layout": res["layout"],
                      "verify_a": res["verify_a"], "verify_b": res["verify_b"], "files": summary}, indent=1))
    for k, v in res["files"].items():
        if v["status"] != "identical":
            print(k, json.dumps({kk: vv for kk, vv in v.items() if kk != "status"})[:600])
    if not res["ok"] or (a.strict and not res["identical"]):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
