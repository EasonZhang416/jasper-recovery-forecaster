"""Ticket 3: Chetamon initial-condition cohort and seed-source predictor.

The package (grid_f2.py) computed seed_source_dist_m from the EXTENDED dNBR (pre-fire Aug 2022
to summer 2023). The stage-matched transfer test and the forecast describe Chetamon from its
initial assessment (October 2022 image), so a predictor built on summer-2023 information is
out of stage. This script keeps both, under distinct names, and traces each to its parents:

  seed_source_dist_extended_m  parent: s2_dnbr_extended_2022to2023_x1000 + WorldCover 2021 trees
  seed_source_dist_initial_m   parent: s2_dnbr_initial_2022_x1000     + WorldCover 2021 trees
Rule (same as scripts/seed.py and grid_f2.py): seed pixels = dNBR < 270 and >= 50% tree cover
at 20 m; distance = Euclidean pixel distance x 20 m, read at the cell's centre pixel.
A pixel with no initial dNBR (cloud) is not a seed source.

It also records image support for the initial (post-fire) image separately for NDVI and NBR
(finite 20 m pixels out of 25) and the number of clear acquisition days, and two separately
named eligibility fields:
  eligible_at_issue    forest in 2021, >= 20/25 pre-fire pixels, initial dNBR > 100
                       (known in fall 2022, apart from the perimeter version)
  outcome_available_2024  >= 20/25 valid NDVI pixels in summer 2023 and 2024 (known later)

Output: data/derived/v2/chetamon_100m_cells_v2.csv (every burned Chetamon cell, all package
columns plus the new ones; seed_source_dist_m itself is left as the package's extended value).
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd
from scipy.ndimage import distance_transform_edt

from .common import cell_index, cell_pixels, fire_dir, grid20, read, sha256

SEED_DNBR_MAX = 270
TREE_SHARE_MIN = 0.5
QA_MIN_VALID = 20  # of 25 pixels


def seed_distance(dnbr: np.ndarray, wc10: np.ndarray) -> np.ndarray:
    H, W = dnbr.shape
    tree = (wc10[:H * 2, :W * 2] == 10).reshape(H, 2, W, 2).mean(axis=(1, 3)) >= TREE_SHARE_MIN
    seed = (dnbr < SEED_DNBR_MAX) & tree  # NaN compares False: no seed where dNBR is missing
    return distance_transform_edt(~seed) * 20.0


def build() -> tuple[pd.DataFrame, dict]:
    fd = fire_dir("chetamon")
    s2 = fd / "sentinel2"
    T20, shape, _ = grid20("chetamon")
    c = pd.read_csv(fd / "chetamon_100m_cells_all.csv")
    forest_ids = set(pd.read_csv(fd / "chetamon_100m_forest_cells_analysis.csv", usecols=["cell_id"]).cell_id)
    rr, cc = cell_index(T20, c.x_utm.to_numpy(), c.y_utm.to_numpy())
    wc10, *_ = read(fd / "landcover/esa_worldcover_2021_10m_utm11n.tif")
    files = {"initial": "s2_dnbr_initial_2022_x1000_20m_utm11n.tif",
             "extended": "s2_dnbr_extended_2022to2023_x1000_20m_utm11n.tif"}
    for k, f in files.items():
        d, *_ = read(s2 / f)
        dist = seed_distance(d, wc10)
        c[f"seed_source_dist_{k}_m"] = np.round(dist[rr * 5 + 2, cc * 5 + 2])
    check_ext = int((c.seed_source_dist_extended_m != c.seed_source_dist_m).sum())
    for v in ("ndvi", "nbr"):
        a, *_ = read(s2 / f"s2_{v}_postfire_2022_sep25-oct31_20m_utm11n.tif")
        c[f"valid_px_{v}_post2022ia"] = np.isfinite(cell_pixels(a, rr, cc)).sum((1, 2))
    a, *_ = read(s2 / "s2_nbr_prefire_2022_aug01-aug31_20m_utm11n.tif")
    c["valid_px_nbr_pre2022"] = np.isfinite(cell_pixels(a, rr, cc)).sum((1, 2))
    c["clear_days_post2022ia"] = c.clear_obs_post2022ia  # minimum clear acquisition days over the cell's pixels
    c["eligible_at_issue"] = (c.tree_frac_2021 >= 0.7) & (c.valid_px_pre2022 >= QA_MIN_VALID) & (c.dnbr_initial_x1000 > 100)
    c["outcome_available_2024"] = (c.valid_px_2023 >= QA_MIN_VALID) & (c.valid_px_2024 >= QA_MIN_VALID) & c.nbr_2024.notna()
    c["initial_qa_pass"] = (c.valid_px_ndvi_post2022ia >= QA_MIN_VALID) & (c.valid_px_nbr_post2022ia >= QA_MIN_VALID)
    c["in_package_forest_table"] = c.cell_id.isin(forest_ids)
    e = c[c.eligible_at_issue]
    legacy_forecast = c.in_package_forest_table & (c.severity_class_cfs != "Unburned or unchanged") \
        & c.dnbr_initial_x1000.notna() & c.ndvi_post2022ia.notna()
    new_forecast = c.eligible_at_issue & c.ndvi_post2022ia.notna() & c.outcome_available_2024
    info = {
        "burned_cells": int(len(c)),
        "eligible_at_issue": int(len(e)),
        "eligible_with_outcome_2024": int(e.outcome_available_2024.sum()),
        "eligible_missing_outcome_2024": int((~e.outcome_available_2024).sum()),
        "seed_extended_matches_package": check_ext == 0,
        "seed_changed_in_eligible": int((e.seed_source_dist_initial_m != e.seed_source_dist_extended_m).sum()),
        "seed_median_initial_vs_extended_m": [float(e.seed_source_dist_initial_m.median()),
                                              float(e.seed_source_dist_extended_m.median())],
        "initial_ndvi_valid_lt20": int((e.valid_px_ndvi_post2022ia < QA_MIN_VALID).sum()),
        "initial_nbr_valid_lt20": int((e.valid_px_nbr_post2022ia < QA_MIN_VALID).sum()),
        "initial_qa_pass": int(e.initial_qa_pass.sum()),
        "clear_days_initial_distribution": {str(k): int(v) for k, v in e.clear_days_post2022ia.value_counts().sort_index().items()},
        "legacy_forecast_cohort": int(legacy_forecast.sum()),
        "legacy_forecast_outside_initial_burn": int((legacy_forecast & ~c.eligible_at_issue).sum()),
        "legacy_forecast_omitted_qualifying": int((new_forecast & ~legacy_forecast).sum()),
        "inputs": {f: sha256(s2 / f) for f in files.values()} | {
            "landcover/esa_worldcover_2021_10m_utm11n.tif": sha256(fd / "landcover/esa_worldcover_2021_10m_utm11n.tif"),
            "chetamon_100m_cells_all.csv": sha256(fd / "chetamon_100m_cells_all.csv")},
    }
    # Initial-image quality by severity and aspect (eligible cells)
    sev = pd.cut(e.dnbr_initial_x1000, [100, 270, 440, 660, np.inf], labels=["Low", "Moderate", "High", "Extreme"])
    q = e.assign(sev=sev.astype(str)).groupby(["sev", "aspect_class"]).agg(
        cells=("cell_id", "size"), ndvi_lt20=("valid_px_ndvi_post2022ia", lambda v: int((v < 20).sum())),
        nbr_lt20=("valid_px_nbr_post2022ia", lambda v: int((v < 20).sum())),
        median_clear_days=("clear_days_post2022ia", "median"))
    info["initial_qa_by_severity_aspect"] = [{"severity": a, "aspect": b} | {k: (float(v) if k == "median_clear_days" else int(v))
                                             for k, v in r.items()} for (a, b), r in q.iterrows()]
    return c, info


def main(argv: list[str]) -> int:
    from .build import DERIVED
    c, info = build()
    DERIVED.mkdir(parents=True, exist_ok=True)
    c.round(5).to_csv(DERIVED / "chetamon_100m_cells_v2.csv", index=False)
    (DERIVED / "chetamon_cohort_summary.json").write_text(json.dumps(info, indent=1))
    print(json.dumps({k: v for k, v in info.items() if k not in ("inputs", "initial_qa_by_severity_aspect")}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
