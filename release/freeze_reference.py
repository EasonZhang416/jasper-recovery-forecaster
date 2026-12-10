"""Ticket 1: freeze the reference release so later changes can be told apart.

  python -m release.freeze_reference <checkout of the reference SHA> <its rebuilt site/data> [out.json]

Records Git SHA, Python and package versions, input checksums, grid definition, label rule,
ordered features, fold membership by stable cell_id, served manifest/pack checksums, and the
baseline counts and scores (recomputed from the packs, not copied from report.json). Writes
release/reference-<sha7>.json and release/reference-<sha7>-folds.csv.
"""
from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
from importlib import metadata
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, r2_score, roc_auc_score


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read_pack(data: Path, man: dict, name: str) -> dict:
    e = next(f for f in man["files"] if f["file"] == f"{name}.bin")
    raw = (data / e["file"]).read_bytes(); out = {}
    for a in e["arrays"]:
        v = np.frombuffer(raw, dtype=np.dtype(a["dtype"]).newbyteorder("<"), count=a["length"], offset=a["offset"]).astype(float)
        if a["nodata"] is not None:
            v[v == a["nodata"]] = np.nan
        out[a["key"]] = v * a["scale"]
    return out


def main(repo: Path, data: Path, out: Path | None = None) -> int:
    head = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
    man = json.loads((data / "manifest.json").read_text()); rep = json.loads((data / "report.json").read_text())
    committed = json.loads((repo / "site/data/manifest.json").read_text())
    raw = pd.read_csv(repo / "data/raw/jasper_100m_forest_cells_analysis.csv")
    risk = read_pack(data, man, "risk")
    ok = np.isfinite(risk["p_main"])
    y = risk["label"][ok].astype(int); p = risk["p_main"][ok]
    folds = pd.DataFrame({"cell_id": raw.cell_id[ok].to_numpy(), "block_2km_merged": raw.block_2km_merged[ok].to_numpy(),
                          "fold": risk["fold"][ok].astype(int), "label": y})
    sha7 = head[:7]
    outdir = Path(__file__).resolve().parent
    folds.to_csv(outdir / f"reference-{sha7}-folds.csv", index=False)
    rec = {
        "sha": head, "python": platform.python_version(), "platform": platform.platform(),
        "packages": {k: metadata.version(k) for k in ("numpy", "pandas", "scikit-learn", "shap", "quantile-forest", "scipy", "rasterio", "shapely", "pyproj")},
        "inputs_sha256": {p.name: sha(p) for p in sorted((repo / "data/raw").iterdir())},
        "grid": rep["grid"], "label": rep["label"], "target": rep["target"],
        "features_ordered": rep["classifier"]["features"],
        "folds_file": f"reference-{sha7}-folds.csv", "folds_sha256": sha(outdir / f"reference-{sha7}-folds.csv"),
        "served_manifest_sha256": sha(repo / "site/data/manifest.json"),
        "served_files_sha256": {e["file"]: e["sha256"] for e in committed["files"]},
        "rebuild_identical_to_served": all(a["sha256"] == b["sha256"] for a, b in zip(committed["files"], man["files"])),
        "baseline": {
            "labelled_cells": int(ok.sum()), "positives": int(y.sum()), "merged_blocks": int(raw.block_2km_merged.nunique()),
            "packed_auc": float(roc_auc_score(y, p)), "packed_brier": float(brier_score_loss(y, p)),
            "packed_ratio_r2": float(r2_score(raw.nbr_recovery_ratio_2026[ok], risk["ratio_pred"][ok])),
            "as_of_fall_2024_auc_report": rep["as_of_fall_2024"]["auc"],
            "chetamon_stage_matched_auc_report": rep["transfer"]["class_main"]["chetamon"]["auc"],
            "packing_tolerance": "p_main stored as int16 x 1e-4; packed scores differ from float scores by < 1e-4",
        },
        "experiments_kept_separate": {"RETRO-J24": "packed_auc", "ASOF-J24 (32 predictors)": "as_of_fall_2024_auc_report",
                                      "TRANSFER-C22": "chetamon_stage_matched_auc_report"},
    }
    out = out or outdir / f"reference-{sha7}.json"
    out.write_text(json.dumps(rec, indent=1) + "\n")
    print(json.dumps(rec["baseline"], indent=1), rec["rebuild_identical_to_served"])
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]) if len(sys.argv) > 3 else None))
