"""One cohort builder for every task that uses Chetamon at its initial assessment (ticket 3).

Transfer (TRANSFER-C22) and the forecast's Chetamon rows declare the same population, so both
take it from here:
  eligible_at_issue  forest in 2021, >= 20/25 pre-fire pixels, initial dNBR > 100 (applied FIRST)
  + finite NDVI and NBR in the October 2022 image (needed to describe the cell)
Every predictor describes the cell at the initial assessment: dnbr_x1000 = initial dNBR,
ndvi/nbr_post = October 2022 image, seed_source_dist_m = distance to seed sources mapped from
the initial dNBR (upstream/chetamon_initial.py). Verification outcomes (summer 2024 NBR) are
joined afterwards: cells without one stay in the cohort and are counted, not silently dropped.

Task-specific exclusions are returned in `log`, never applied silently.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C

SEV_BREAKS = [-np.inf, 100, 270, 440, 660, np.inf]
SEV_NAMES = ["Unburned or unchanged", "Low", "Moderate", "High", "Extreme"]
QA_MIN_VALID = 20


def chetamon_initial(c: pd.DataFrame, qa: bool = False, seed: str = "initial") -> tuple[pd.DataFrame, dict]:
    log = {"burned_cells": int(len(c))}
    k = c[c.eligible_at_issue.astype(bool)].copy()
    log["eligible_at_issue"] = int(len(k))
    has_img = k.ndvi_post2022ia.notna() & k.nbr_post2022ia.notna()
    log["excluded_no_initial_image"] = int((~has_img).sum())
    k = k[has_img]
    if qa:
        ok = (k.valid_px_ndvi_post2022ia >= QA_MIN_VALID) & (k.valid_px_nbr_post2022ia >= QA_MIN_VALID)
        log["excluded_initial_qa_lt20_of_25"] = int((~ok).sum())
        k = k[ok]
    k["dnbr_x1000"] = k.dnbr_initial_x1000
    k["ndvi_pre"], k["nbr_pre"] = k.ndvi_pre2022, k.nbr_pre2022
    k["ndvi_post"], k["nbr_post"] = k.ndvi_post2022ia, k.nbr_post2022ia
    k["ndvi_2022"] = k.ndvi_post2022ia
    k["seed_source_dist_m"] = k[f"seed_source_dist_{seed}_m"]
    k["sev"] = pd.cut(k.dnbr_x1000, SEV_BREAKS, labels=SEV_NAMES).astype(str)
    k["has_outcome"] = k.outcome_available_2024.astype(bool) & k.nbr_2024.notna()
    log["cohort"] = int(len(k))
    log["missing_verification_outcome"] = int((~k.has_outcome).sum())
    log["seed_parent"] = f"dNBR {seed} (s2_dnbr_{'initial_2022' if seed == 'initial' else 'extended_2022to2023'}_x1000) + WorldCover 2021 trees"
    return k.reset_index(drop=True), log


def label_y2(k: pd.DataFrame) -> pd.DataFrame:
    """Recovery ratio to summer 2024 and bottom-25%-within-severity label, outcome rows only."""
    k = k[k.has_outcome].copy()
    k["ratio"] = (k.nbr_2024 - k.nbr_post) / (k.nbr_pre - k.nbr_post)
    cut = k.groupby("sev").ratio.transform(lambda v: v.quantile(C.LABEL_SHARE))
    k["y_lag"] = (k.ratio <= cut).astype(int)
    return k.reset_index(drop=True)
