"""Round 3, work package 2: band-specific outcome support for the Chetamon issue registry.

v2 decided `outcome_available_2024` from NDVI pixel support in 2023 and 2024
(`valid_px_2023`, `valid_px_2024`, both counted on the NDVI rasters) plus a finite 2024 NBR.
The transfer endpoint, however, is the NBR recovery ratio (NBR 2024 - NBR Oct 2022) /
(NBR pre - NBR Oct 2022): it never uses 2023 and never uses NDVI. The five eligible cells v2
called "missing" all have a finite 2024 NBR; they failed only the NDVI gate. Counting NBR pixels
shows the same five cells have only 11-17 of 25 valid NBR pixels in 2024 (the NDVI and NBR
rasters share one cloud mask), so they also fail an NBR-specific outcome rule: the denominator
of 3,917 stands, now for the reason that applies to the NBR endpoint.

This script counts finite 20 m NBR pixels (of 25) under every Chetamon cell for each summer, so
each endpoint can declare the support it actually needs:

  nbr_ratio_y2 (TRANSFER-C22)  outcome support: >= 20/25 valid NBR pixels in summer 2024
                               (initial-image QA, >= 20/25 in Oct 2022, is a predictor-side filter
                               and is kept separate: it defines row D, not the denominator)
  ndvi transitions (forecast)  needs finite NDVI in both years of the transition (unchanged)
  ndvi deficit y4 (eight-visit exploratory endpoint) needs >= 20/25 valid NDVI pixels in 2026

It also recomputes each cell's NBR mean from the same pixels and reports the largest difference
from the package value, which checks that the cell lattice and the raster agree.

Output (data version v3, additive): data/derived/v3/chetamon_outcome_support.csv with one row
per eligible-at-issue cell (all 3,922 IDs) and data/derived/v3/chetamon_outcome_support.json.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from .common import cell_index, cell_pixels, fire_dir, grid20, read, sha256

QA_MIN_VALID = 20
NBR_FILES = {
    "post2022ia": "s2_nbr_postfire_2022_sep25-oct31_20m_utm11n.tif",
    "2023": "s2_nbr_2023_aug15-sep30_20m_utm11n.tif",
    "2024": "s2_nbr_2024_aug15-sep30_20m_utm11n.tif",
    "2025": "s2_nbr_2025_aug15-sep30_20m_utm11n.tif",
    "2026": "s2_nbr_2026_aug15-sep30_20m_utm11n.tif",
}
NDVI_FILES = {"2026": "s2_ndvi_2026_aug15-sep30_20m_utm11n.tif"}


def build(v2: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    fd = fire_dir("chetamon"); s2 = fd / "sentinel2"
    T20, _, _ = grid20("chetamon")
    e = v2[v2.eligible_at_issue.astype(bool)].copy()
    rr, cc = cell_index(T20, e.x_utm.to_numpy(), e.y_utm.to_numpy())
    out = e[["cell_id", "block_2km_merged", "aspect_class",
             "dnbr_initial_x1000", "valid_px_2023", "valid_px_2024", "valid_px_ndvi_post2022ia",
             "valid_px_nbr_post2022ia", "nbr_2024", "outcome_available_2024"]].copy()
    check = {}
    for k, f in NBR_FILES.items():
        a, *_ = read(s2 / f)
        px = cell_pixels(a, rr, cc)
        n = np.isfinite(px).sum((1, 2))
        out[f"valid_px_nbr_{k}"] = n
        if k in ("2023", "2024", "2025", "2026"):
            with np.errstate(invalid="ignore"):
                mean = np.nanmean(np.where(n[:, None, None] > 0, px, np.nan), axis=(1, 2))
            pkg = e[f"nbr_{k}"].to_numpy(float)
            both = np.isfinite(mean) & np.isfinite(pkg)
            check[f"nbr_{k}_max_abs_diff_vs_package"] = float(np.max(np.abs(mean[both] - pkg[both]))) if both.any() else None
    for k, f in NDVI_FILES.items():
        a, *_ = read(s2 / f)
        out[f"valid_px_ndvi_{k}"] = np.isfinite(cell_pixels(a, rr, cc)).sum((1, 2))
    out = out.rename(columns={"valid_px_2023": "valid_px_ndvi_2023", "valid_px_2024": "valid_px_ndvi_2024"})
    out["finite_nbr_2024"] = out.nbr_2024.notna()
    # Outcome support (verification join) is separate from predictor support at issue (initial QA).
    out["support_nbr_ratio_y2"] = (out.valid_px_nbr_2024 >= QA_MIN_VALID) & out.finite_nbr_2024
    out["initial_qa_pass"] = (out.valid_px_ndvi_post2022ia >= QA_MIN_VALID) & (out.valid_px_nbr_post2022ia >= QA_MIN_VALID)
    out["support_ndvi_gate_v2"] = out.outcome_available_2024.astype(bool)
    out["support_ndvi_deficit_y4"] = out.valid_px_ndvi_2026 >= QA_MIN_VALID
    out = out.drop(columns=["nbr_2024"])
    info = {
        "eligible_at_issue": int(len(out)),
        "finite_nbr_2024": int(out.finite_nbr_2024.sum()),
        "v2_ndvi_gate_pass": int(out.support_ndvi_gate_v2.sum()),
        "v2_ndvi_gate_fail": int((~out.support_ndvi_gate_v2).sum()),
        "v2_fail_with_finite_nbr_2024": int((~out.support_ndvi_gate_v2 & out.finite_nbr_2024).sum()),
        "nbr_ratio_y2_support_pass": int(out.support_nbr_ratio_y2.sum()),
        "nbr_2024_valid_lt20": int((out.valid_px_nbr_2024 < QA_MIN_VALID).sum()),
        "v2_fail_nbr_2024_valid_px": out.loc[~out.support_ndvi_gate_v2, "valid_px_nbr_2024"].astype(int).tolist(),
        "initial_qa_pass": int(out.initial_qa_pass.sum()),
        "nbr_ratio_y2_pass_but_v2_fail": int((out.support_nbr_ratio_y2 & ~out.support_ndvi_gate_v2).sum()),
        "v2_pass_but_nbr_ratio_y2_fail": int((~out.support_nbr_ratio_y2 & out.support_ndvi_gate_v2).sum()),
        "v2_fail_reasons": {
            "ndvi_2023_lt20": int(((out.valid_px_ndvi_2023 < QA_MIN_VALID) & ~out.support_ndvi_gate_v2).sum()),
            "ndvi_2024_lt20": int(((out.valid_px_ndvi_2024 < QA_MIN_VALID) & ~out.support_ndvi_gate_v2).sum()),
            "nbr_2024_missing": int((~out.finite_nbr_2024).sum())},
        "ndvi_2023_gate_needed_by": {"nbr_ratio_y2": False, "ndvi_transition_2022_2023_and_2023_2024": True,
                                     "ndvi_deficit_y4": False},
        "lattice_check": check,
        "inputs": {f: sha256(s2 / f) for f in list(NBR_FILES.values()) + list(NDVI_FILES.values())},
    }
    return out.reset_index(drop=True), info
