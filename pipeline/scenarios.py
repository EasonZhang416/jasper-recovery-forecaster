"""Precomputed what-if cases. The app snaps to these and shows nothing else.

Each case changes one or two inputs for every cell and re-runs the full-data random forests:
- Summer moisture: the first full summer after the fire (2025) set to a dry, average or wet
  summer from the 2000-2025 Daymet record (10th percentile, normal, 90th percentile of the
  area-mean May-Sep moisture anomaly). Each cell keeps its own difference from the area mean.
- Distance to surviving trees: shifted by fixed steps (never below 0 m).

The app shows each case as a change from the as-observed case run through the same model,
added to the cross-validated values, so "as observed" on screen matches the main map.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C


def cases(clim: dict) -> list[dict]:
    vals = {"dry": clim["dry_mm"], "average": clim["average_mm"], "observed": None, "wet": clim["wet_mm"]}
    out = []
    for cname in C.CLIMATE_SCENARIOS:
        for s in C.SEED_SHIFTS_M:
            out.append({"id": f"{cname}_{s:+d}".replace("+0", "0"), "climate": cname,
                        "summer_2025_anomaly_mm": None if vals[cname] is None else round(vals[cname], 1),
                        "seed_shift_m": s})
    return out


def run(m: pd.DataFrame, clf, reg, clim: dict) -> dict:
    F = C.FEATURES_JASPER
    X0 = m[F].copy()
    p_ref = clf.predict_proba(X0.to_numpy(float))[:, 1]
    r_ref = reg.predict(X0.to_numpy(float))
    anom = X0["gs_cmi_anom_2025_mm"].to_numpy()
    resid = anom - anom.mean()
    drop = (m.ndvi_pre - m.ndvi_post).to_numpy()
    dp, dr, dg = [], [], []
    cs = cases(clim)
    for case in cs:
        X = X0.copy()
        if case["summer_2025_anomaly_mm"] is not None:
            X["gs_cmi_anom_2025_mm"] = resid + case["summer_2025_anomaly_mm"]
        X["seed_source_dist_m"] = np.maximum(0, X0.seed_source_dist_m + case["seed_shift_m"])
        p = clf.predict_proba(X.to_numpy(float))[:, 1]
        r = reg.predict(X.to_numpy(float))
        dp.append(p - p_ref); dr.append(r - r_ref)
        # forecast shift: change in recovery ratio applied to the cell's fire-caused NDVI drop
        dg.append((r - r_ref) * drop)
        case["mean_risk_change"] = float((p - p_ref).mean())
        case["mean_ratio_change"] = float((r - r_ref).mean())
    return {"cases": cs, "d_prob": np.column_stack(dp), "d_ratio": np.column_stack(dr),
            "d_ndvi": np.column_stack(dg), "reference": "as observed (observed_0)"}
