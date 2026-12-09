"""Precomputed what-if cases. The app snaps to these and shows nothing else.

Each case changes inputs for every cell and re-runs the full-data gradient boosting models:
- Summer 2025 moisture: each cell's own anomaly (gs_cmi_anom_2025_mm) moved one standard
  deviation drier or wetter, then held inside the range of values the model was trained on.
  The model learned this factor from differences between places within one summer (it tracks
  elevation closely), not from year-to-year swings, so these cases show how sensitive the
  model is to it, not what a different summer would have done.
- Distance to surviving trees: shifted by fixed steps (never below 0 m), for the cell and for
  its 300 m and 600 m neighbourhood averages together, so the inputs stay consistent.

The app shows each case as a change from the as-observed case run through the same model,
added to the cross-validated values, so "as it happened" on screen matches the main map.
No forecast (NDVI) what-if is offered: the forecast model has no weather input.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C

SEED_COLS = ["seed_source_dist_m", "nb300_seed_source_dist_m", "nb600_seed_source_dist_m"]


def climate_shift(anom: np.ndarray) -> dict:
    a = anom[np.isfinite(anom)]
    sd = float(np.std(a))
    return {"sd_mm": sd, "train_min_mm": float(a.min()), "train_max_mm": float(a.max()),
            "train_mean_mm": float(a.mean()),
            "shift_mm": {"drier": -sd, "observed": 0.0, "wetter": sd}}


def cases(shift: dict) -> list[dict]:
    out = []
    for cname in C.CLIMATE_SCENARIOS:
        for s in C.SEED_SHIFTS_M:
            out.append({"id": f"{cname}_{s:+d}".replace("+0", "0"), "climate": cname,
                        "moisture_shift_mm": round(shift["shift_mm"][cname], 1), "seed_shift_m": s})
    return out


def run(m: pd.DataFrame, clf, reg) -> dict:
    F = C.FEATURES_JASPER
    X0 = m[F].copy()
    p_ref = clf.predict_proba(X0.to_numpy(float))[:, 1]
    r_ref = reg.predict(X0.to_numpy(float))
    anom = X0["gs_cmi_anom_2025_mm"].to_numpy(float)
    sh = climate_shift(anom)
    dp, dr = [], []
    cs = cases(sh)
    for case in cs:
        X = X0.copy()
        X["gs_cmi_anom_2025_mm"] = np.clip(anom + case["moisture_shift_mm"], sh["train_min_mm"], sh["train_max_mm"])
        for c in SEED_COLS:
            X[c] = np.maximum(0, X0[c] + case["seed_shift_m"])
        p = clf.predict_proba(X.to_numpy(float))[:, 1]
        r = reg.predict(X.to_numpy(float))
        dp.append(p - p_ref); dr.append(r - r_ref)
        case["mean_risk_change"] = float((p - p_ref).mean())
        case["mean_ratio_change"] = float((r - r_ref).mean())
        case["cells_changed_share"] = float(np.mean(np.abs(p - p_ref) > 1e-4))
    return {"cases": cs, "d_prob": np.column_stack(dp), "d_ratio": np.column_stack(dr),
            "reference": "as observed (observed_0)", "climate": sh}
