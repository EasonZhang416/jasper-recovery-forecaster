"""Precomputed what-if cases. The app snaps to these and shows nothing else.

2026-12-10 (second audit, ticket 4): every case is predicted by the SAME cross-validation model
that produced the cell's map value (the fold model that never saw its block), for both the
as-observed and the changed inputs. So the as-observed case equals the map exactly, and a
what-if probability is a real model output (always between 0 and 1), not a full-data change
added to a cross-validated value.

- Summer 2025 moisture: each cell's own anomaly (gs_cmi_anom_2025_mm) moved one standard
  deviation of the training values drier or wetter, then held inside the overall training range.
  That range is wide only because the anomaly tracks elevation (r about 0.84); at a given
  elevation the observed range is much narrower. Each cell is therefore flagged when its what-if
  value lies outside the range observed among cells in its own 200 m elevation band
  ("local support"), and the app says so on the card. The model learned this factor from
  differences between places within one summer, so these cases show model sensitivity, not
  what a different summer would have done.
- Distance to surviving trees: each cell's distance is shifted (never below 0 m) and the 300 m
  and 600 m neighbourhood means are recomputed from the shifted neighbours,
  mean(max(0, neighbour distance + shift)), not by shifting and clipping the old mean.

The app shows each case as a change from the as-observed case (dprob_* in scenarios.bin),
which here is exactly p_case - p_main.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C
from . import features as FT

SEED_COLS = ["seed_source_dist_m", "nb300_seed_source_dist_m", "nb600_seed_source_dist_m"]
LEGACY_SHIFT_MM = 11.7  # the 2026-12-09 release's +-1 SD shift, kept for reference only
ELEV_BAND_M = 200


def climate_shift(anom: np.ndarray) -> dict:
    a = anom[np.isfinite(anom)]
    sd = float(np.std(a))
    return {"sd_mm": sd, "train_min_mm": float(a.min()), "train_max_mm": float(a.max()),
            "train_mean_mm": float(a.mean()), "legacy_shift_mm": LEGACY_SHIFT_MM,
            "shift_mm": {"drier": -sd, "observed": 0.0, "wetter": sd}}


def cases(shift: dict) -> list[dict]:
    out = []
    for cname in C.CLIMATE_SCENARIOS:
        for s in C.SEED_SHIFTS_M:
            out.append({"id": f"{cname}_{s:+d}".replace("+0", "0"), "climate": cname,
                        "moisture_shift_mm": round(shift["shift_mm"][cname], 1), "seed_shift_m": s})
    return out


def seed_features(d: pd.DataFrame, W: dict, shift: float) -> dict[str, np.ndarray]:
    """Seed distance and its neighbourhood means after shifting every cell's distance (all cells of d)."""
    v = np.maximum(0.0, d.seed_source_dist_m.to_numpy(float) + shift)
    v = np.where(d.seed_source_dist_m.notna(), v, np.nan)
    out = {"seed_source_dist_m": v}
    for r in FT.RADII:
        out[f"nb{r}_seed_source_dist_m"] = FT.neighbour_mean(W[r], v)
    return out


def local_support(m: pd.DataFrame, values: np.ndarray) -> np.ndarray:
    """True where a what-if moisture value lies inside the range seen in the cell's elevation band."""
    band = (m.elevation_m // ELEV_BAND_M).to_numpy()
    a = m.gs_cmi_anom_2025_mm.to_numpy(float)
    rng = pd.DataFrame({"b": band, "a": a}).groupby("b").a.agg(["min", "max"])
    lo = rng["min"].reindex(band).to_numpy(); hi = rng["max"].reindex(band).to_numpy()
    return (values >= lo) & (values <= hi)


def _fold_predict(models, X: np.ndarray, proba: bool) -> np.ndarray:
    out = np.full(len(X), np.nan)
    for te, mdl in models:
        out[te] = mdl.predict_proba(X[te])[:, 1] if proba else mdl.predict(X[te])
    return out


def run(d: pd.DataFrame, m: pd.DataFrame, cls: dict, reg: dict) -> dict:
    F = C.FEATURES_JASPER
    pos = d.index.get_indexer(m.index)
    xy = d[["x_utm", "y_utm"]].to_numpy(float)
    W = {r: FT.neighbour_matrix(xy, r) for r in FT.RADII}
    X0 = m[F].copy()
    p_ref = _fold_predict(cls["fold_models"], X0.to_numpy(float), True)
    r_ref = _fold_predict(reg["fold_models"], X0.to_numpy(float), False)
    check = {"max_abs_diff_baseline_vs_cv_risk": float(np.max(np.abs(p_ref - cls["p_main"]))),
             "max_abs_diff_baseline_vs_cv_ratio": float(np.max(np.abs(r_ref - reg["p_main"])))}
    zero = seed_features(d, W, 0.0)
    check["zero_shift_seed_nb_max_abs_diff"] = float(max(np.nanmax(np.abs(zero[c][pos] - m[c].to_numpy(float)))
                                                         for c in SEED_COLS))
    anom = X0["gs_cmi_anom_2025_mm"].to_numpy(float)
    sh = climate_shift(anom)
    dp, dr, outside = [], [], {}
    cs = cases(sh)
    for case in cs:
        X = X0.copy()
        mv = np.clip(anom + case["moisture_shift_mm"], sh["train_min_mm"], sh["train_max_mm"])
        X["gs_cmi_anom_2025_mm"] = mv
        if case["seed_shift_m"]:
            sf = seed_features(d, W, case["seed_shift_m"])
            for c in SEED_COLS:
                X[c] = sf[c][pos]
            case["seed_nb600_changed_cells"] = int(np.sum(np.abs(X["nb600_seed_source_dist_m"].to_numpy(float)
                                                             - np.maximum(0, X0["nb600_seed_source_dist_m"].to_numpy(float) + case["seed_shift_m"])) > 1e-6))
        Xa = X.to_numpy(float)
        p = _fold_predict(cls["fold_models"], Xa, True)
        r = _fold_predict(reg["fold_models"], Xa, False)
        dp.append(p - p_ref); dr.append(r - r_ref)
        case["mean_risk_change"] = float((p - p_ref).mean())
        case["mean_ratio_change"] = float((r - r_ref).mean())
        case["cells_changed_share"] = float(np.mean(np.abs(p - p_ref) > 1e-4))
        case["clipped_to_training_range_share"] = float(np.mean(mv != anom + case["moisture_shift_mm"]))
        if case["climate"] != "observed":
            ok = local_support(m, mv)
            case["outside_local_support_share"] = float(np.mean(~ok))
            if case["seed_shift_m"] == 0:
                outside[case["climate"]] = ~ok
        case["p_out_of_bounds"] = int(np.sum((p < 0) | (p > 1)))
    return {"cases": cs, "d_prob": np.column_stack(dp), "d_ratio": np.column_stack(dr),
            "reference": "as observed (observed_0)", "climate": sh, "outside_local": outside, "checks": check,
            "method": "same cross-validation fold model for baseline and what-if; neighbourhood seed means recomputed from shifted neighbours"}
