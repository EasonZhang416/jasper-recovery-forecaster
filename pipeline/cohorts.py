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

Round 3 (WP2): finite outcome, band-specific support and analysis inclusion are separate
fields. The verification join for the NBR recovery ratio uses NBR outcome support
(>= 20/25 valid NBR pixels in summer 2024, data/derived/v3), not the v2 NDVI 2023/2024 gate;
the same five cells fail both. `exclusion_cascade` lists every step from burned cells to each
analysis, and `label_y2` can apply fixed, previously estimated label cut-offs so a QA subset
keeps the endpoint of the full cohort.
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
    k["finite_outcome"] = k.nbr_2024.notna()
    k["has_outcome"] = k.finite_outcome & k.support_nbr_ratio_y2.astype(bool)
    log["cohort"] = int(len(k))
    log["finite_nbr_2024"] = int(k.finite_outcome.sum())
    log["outcome_support_rule"] = "summer-2024 NBR: >= 20 of 25 valid 20 m pixels (data/derived/v3/chetamon_outcome_support.csv)"
    log["v2_ndvi_gate_agrees"] = bool((k.has_outcome == k.outcome_available_2024.astype(bool)).all())
    log["missing_verification_outcome"] = int((~k.has_outcome).sum())
    log["seed_parent"] = f"dNBR {seed} (s2_dnbr_{'initial_2022' if seed == 'initial' else 'extended_2022to2023'}_x1000) + WorldCover 2021 trees"
    return k.reset_index(drop=True), log


def label_y2(k: pd.DataFrame, cutoffs: dict | None = None) -> pd.DataFrame:
    """Recovery ratio to summer 2024 and bottom-25%-within-severity label, outcome rows only.

    With `cutoffs` (severity -> ratio cut-off, from an earlier call) the label keeps that
    endpoint; otherwise the cut-offs are estimated on these rows. Either way they are stored in
    `k.attrs["label_cutoffs"]`."""
    k = k[k.has_outcome].copy()
    k["ratio"] = (k.nbr_2024 - k.nbr_post) / (k.nbr_pre - k.nbr_post)
    if cutoffs is None:
        cutoffs = {str(s): float(v) for s, v in k.groupby("sev").ratio.quantile(C.LABEL_SHARE).items()}
    k["y_lag"] = (k.ratio <= k.sev.map(cutoffs)).astype(int)
    k = k.reset_index(drop=True)
    k.attrs["label_cutoffs"] = cutoffs
    return k


def exclusion_cascade(c: pd.DataFrame) -> dict:
    """From every burned Chetamon cell to each analysis, with QA by severity and aspect (WP2)."""
    e = c[c.eligible_at_issue.astype(bool)]
    img = e.ndvi_post2022ia.notna() & e.nbr_post2022ia.notna()
    qa = (e.valid_px_ndvi_post2022ia >= QA_MIN_VALID) & (e.valid_px_nbr_post2022ia >= QA_MIN_VALID)
    out = e.support_nbr_ratio_y2.astype(bool) & e.nbr_2024.notna()
    sev = pd.cut(e.dnbr_initial_x1000, SEV_BREAKS, labels=SEV_NAMES).astype(str)
    steps = [
        {"step": "burned cells in the v2 Chetamon table", "cells": int(len(c))},
        {"step": "eligible at issue (forest 2021, >= 20/25 pre-fire pixels, initial dNBR > 100)", "cells": int(len(e)),
         "issue_registry": True},
        {"step": "finite NDVI and NBR in the October 2022 image", "cells": int(img.sum())},
        {"step": "finite summer-2024 NBR", "cells": int((img & e.nbr_2024.notna()).sum())},
        {"step": "summer-2024 NBR outcome support >= 20/25 (verification join; TRANSFER-C22 denominator)",
         "cells": int((img & out).sum())},
        {"step": "plus initial-image QA >= 20/25 NDVI and NBR (row D only)", "cells": int((img & out & qa).sum())},
    ]
    t = pd.DataFrame({"severity": sev, "aspect": e.aspect_class, "qa_fail": ~qa, "outcome_fail": ~out}).groupby(
        ["severity", "aspect"]).agg(cells=("qa_fail", "size"), initial_qa_fail=("qa_fail", "sum"),
                                    outcome_support_fail=("outcome_fail", "sum")).reset_index()
    fits = {
        "TRANSFER-C22 scoring (rows A, B, C)": "eligible at issue with October 2022 image and summer-2024 NBR outcome support",
        "TRANSFER-C22 row D": "row C rows that also pass initial-image QA; labels keep row C's cut-offs",
        "Jasper fit for TRANSFER-C22": "all labelled Jasper cells in the package transfer table; no Chetamon rows",
        "FORECAST training (Chetamon rows)": "eligible at issue with October 2022 image; each NDVI transition enters where both years are finite (no outcome-support gate)",
    }
    return {"steps": steps, "qa_by_severity_aspect": [{k: (int(v) if k not in ("severity", "aspect") else v) for k, v in r.items()}
                                                       for r in t.to_dict("records")],
            "rows_entering_fits": fits, "eligible_ids": int(len(e))}
