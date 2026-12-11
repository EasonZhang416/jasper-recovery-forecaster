"""Round 4, task 5: repeat one fold metric and one external metric without the pipeline's or the
audit's metric code.  python -m experiments.round4.independent_check [site/data]

Reads only the shipped packs (as the browser does) and report.json, and computes AUC with a
hand-written Mann-Whitney rank statistic (average ranks for ties), not scikit-learn.

  fold      RETRO-J24 out-of-fold AUC for every spatial fold (min/max vs report.json classifier.main.fold_auc)
            and the pooled out-of-fold AUC vs classifier.main.auc
  external  TRANSFER-C22 zero-shot Chetamon AUC, the number of cells flagged at the declared
            cutoff and the SHA-256 of their sorted IDs vs report.json transfer

Probabilities are packed at 1e-4, so AUCs agree to about 1e-3 (ties created by rounding), not
to machine precision. Flags and IDs are compared exactly using the packed flag array.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]


def _pack(data: Path, name: str) -> dict:
    man = json.loads((data / "manifest.json").read_text())
    e = next(f for f in man["files"] if f["file"] == f"{name}.bin")
    raw = (data / e["file"]).read_bytes(); out = {}
    for a in e["arrays"]:
        v = np.frombuffer(raw, dtype=np.dtype(a["dtype"]).newbyteorder("<"), count=a["length"], offset=a["offset"]).astype(float)
        if a["nodata"] is not None:
            v[v == a["nodata"]] = np.nan
        out[a["key"]] = v * a["scale"]
    return out


def mann_whitney_auc(y: np.ndarray, p: np.ndarray) -> float:
    order = np.argsort(p, kind="mergesort"); ps = p[order]
    ranks = np.empty(len(p)); i = 0
    while i < len(ps):
        j = i
        while j + 1 < len(ps) and ps[j + 1] == ps[i]:
            j += 1
        ranks[order[i:j + 1]] = (i + j) / 2 + 1; i = j + 1
    n1 = int(y.sum()); n0 = len(y) - n1
    return float((ranks[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def main(data: Path) -> int:
    rep = json.loads((data / "report.json").read_text())
    out, bad = {}, []
    r = _pack(data, "risk"); ok = ~np.isnan(r["label"]) & ~np.isnan(r["p_main"])
    folds = sorted(set(r["fold"][ok].astype(int)))
    per = {int(k): mann_whitney_auc(r["label"][ok & (r["fold"] == k)].astype(int), r["p_main"][ok & (r["fold"] == k)]) for k in folds}
    pooled = mann_whitney_auc(r["label"][ok].astype(int), r["p_main"][ok])
    ref = rep["classifier"]["main"]
    fa = {"per_fold_independent": {k: round(v, 5) for k, v in per.items()},
          "min": {"independent": round(min(per.values()), 5), "report": ref["fold_auc"]["min"]},
          "max": {"independent": round(max(per.values()), 5), "report": ref["fold_auc"]["max"]},
          "pooled_oof": {"independent": round(pooled, 5), "report": ref["auc"]}}
    for k in ("min", "max", "pooled_oof"):
        if abs(fa[k]["independent"] - fa[k]["report"]) > 2e-3:
            bad.append(f"fold {k}")
    out["fold_auc"] = fa
    c = _pack(data, "chetamon"); t = rep["transfer"]; m = ~np.isnan(c["label"])
    auc = mann_whitney_auc(c["label"][m].astype(int), c["p_main"][m])
    ref = t["class_main"]["chetamon"]["auc"]
    flagged = c["cell_id"][(c["flag"] == 1) & m].astype(int)
    h = hashlib.sha256(",".join(str(i) for i in sorted(flagged)).encode()).hexdigest()
    out["transfer"] = {"auc_independent": round(auc, 5), "auc_report": ref, "abs_diff": round(abs(auc - ref), 5),
                       "cells": int(m.sum()), "flagged": int(len(flagged)), "flagged_ids_sha256": h,
                       "matches_report_hash": h == t["chetamon_flagged_ids_sha256"]}
    if abs(auc - ref) > 2e-3 or h != t["chetamon_flagged_ids_sha256"]:
        bad.append("transfer")
    out["mismatches"] = bad
    print(json.dumps(out, indent=1))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "site" / "data"))
