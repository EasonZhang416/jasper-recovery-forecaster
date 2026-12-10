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

Round 3 (WP2): support and clipping now come from each held-out fold's TRAINING cells, the
cells the fold model actually saw, not from all cells:
- the common physical shift is one standard deviation of all labelled cells' anomaly
  (requested, 11.68 mm), rounded to 0.1 mm before it is applied (applied, 11.7 mm; the
  convention of the 2026-12-09 release, kept so the cases stay comparable). Its purpose is to
  set one shift size for every fold; it is not a fold training bound.
- each test cell's requested value (anomaly + applied shift) is clipped to its fold's training
  minimum and maximum (clipped value), and the clipped share is reported per case;
- local support asks whether the clipped value lies inside the range seen among the fold's
  training cells in the same 200 m elevation band. A band with no training cells in that fold
  (an unseen elevation band) has no support: the cell is flagged, never silently filled.
The zero shift stays exact (observed case = map), and seed shifts keep full-neighbour updates.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C
from . import features as FT

SEED_COLS = ["seed_source_dist_m", "nb300_seed_source_dist_m", "nb600_seed_source_dist_m"]
LEGACY_SHIFT_MM = 11.7  # the 2026-12-09 release's +-1 SD shift, kept for reference only
ELEV_BAND_M = 200


SHIFT_ROUNDING_MM = 0.1


def climate_shift(anom: np.ndarray) -> dict:
    a = anom[np.isfinite(anom)]
    sd = float(np.std(a))
    applied = round(sd / SHIFT_ROUNDING_MM) * SHIFT_ROUNDING_MM
    return {"sd_mm": sd, "requested_shift_mm": sd, "applied_shift_mm": round(applied, 1),
            "shift_rounding": f"one SD of all labelled cells' summer-2025 anomaly, rounded to {SHIFT_ROUNDING_MM} mm before it is applied",
            "shift_source": "all labelled cells (one common physical shift for every fold); fold training bounds are separate",
            "train_min_mm": float(a.min()), "train_max_mm": float(a.max()),
            "train_mean_mm": float(a.mean()), "legacy_shift_mm": LEGACY_SHIFT_MM,
            "shift_mm": {"drier": -round(applied, 1), "observed": 0.0, "wetter": round(applied, 1)}}


def cases(shift: dict) -> list[dict]:
    out = []
    for cname in C.CLIMATE_SCENARIOS:
        for s in C.SEED_SHIFTS_M:
            out.append({"id": f"{cname}_{s:+d}".replace("+0", "0"), "climate": cname,
                        "moisture_shift_mm": shift["shift_mm"][cname], "seed_shift_m": s})
    return out


def fold_support(band: np.ndarray, anom: np.ndarray, fold_tests: list[np.ndarray], requested: np.ndarray,
                 clip: bool = True) -> dict:
    """Clip to each fold's training range (widened to the cell's observed value) and test elevation-band
    support against the fold's training cells.

    Returns per-cell clipped values, clip flags, support flags and why support failed."""
    n = len(anom)
    clipped = np.full(n, np.nan); supported = np.zeros(n, bool); unseen_band = np.zeros(n, bool)
    lo_f = np.full(n, np.nan); hi_f = np.full(n, np.nan)
    for te in fold_tests:
        tr = np.setdiff1d(np.arange(n), te)
        lo, hi = np.nanmin(anom[tr]), np.nanmax(anom[tr])
        lo_f[te], hi_f[te] = lo, hi
        # Bounds widened to include the cell's own observed value: the observed (zero-shift) case
        # stays exact, and clipping never moves a cell opposite to the requested direction.
        lo_c = np.minimum(lo, anom[te]); hi_c = np.maximum(hi, anom[te])
        clipped[te] = np.clip(requested[te], lo_c, hi_c) if clip else requested[te]
        rng = pd.DataFrame({"b": band[tr], "a": anom[tr]}).groupby("b").a.agg(["min", "max"])
        blo = rng["min"].reindex(band[te]).to_numpy(); bhi = rng["max"].reindex(band[te]).to_numpy()
        unseen_band[te] = np.isnan(blo)
        with np.errstate(invalid="ignore"):
            supported[te] = (clipped[te] >= blo) & (clipped[te] <= bhi)  # NaN band -> False
    return {"clipped": clipped, "clipped_flag": clipped != requested, "supported": supported,
            "unseen_band": unseen_band, "fold_min": lo_f, "fold_max": hi_f}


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
    band = (m.elevation_m // ELEV_BAND_M).to_numpy()
    fold_tests = [te for te, _ in cls["fold_models"]]
    dp, dr, outside = [], [], {}
    cs = cases(sh)
    for case in cs:
        X = X0.copy()
        requested = anom + case["moisture_shift_mm"]
        fs = fold_support(band, anom, fold_tests, requested)
        mv = fs["clipped"]
        if case["moisture_shift_mm"] == 0:
            _assert = np.array_equal(mv, anom)
            check["zero_shift_exact"] = bool(_assert)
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
        case["requested_moisture_shift_mm"] = sh["requested_shift_mm"] * np.sign(case["moisture_shift_mm"])
        case["applied_moisture_shift_mm"] = case["moisture_shift_mm"]
        case["clipped_to_training_range_share"] = float(np.mean(fs["clipped_flag"]))
        case["clipped_cells"] = int(np.sum(fs["clipped_flag"]))
        case["support_source"] = "held-out fold's training cells (same fold model as the map)"
        if case["climate"] != "observed":
            ok = fs["supported"]
            case["outside_local_support_share"] = float(np.mean(~ok))
            case["outside_local_support_cells"] = int(np.sum(~ok))
            case["unseen_elevation_band_cells"] = int(np.sum(fs["unseen_band"]))
            if case["seed_shift_m"] == 0:
                outside[case["climate"]] = ~ok
                # diagnostic: the 2026-12-10 release's all-cell band check at the same applied values
                glob = np.clip(requested, sh["train_min_mm"], sh["train_max_mm"])
                old = local_support(m, glob)
                same = fold_support(band, anom, fold_tests, glob, clip=False)["supported"]
                check[f"{case['climate']}_old_flags_vs_fold_bands_same_values"] = int(np.sum(old != same))
                check[f"{case['climate']}_old_flags_vs_new_flags"] = int(np.sum(old != ok))
                check[f"{case['climate']}_outside_fold_training_extrema"] = int(np.sum(fs["clipped_flag"]))
        case["p_out_of_bounds"] = int(np.sum((p < 0) | (p > 1)))
    return {"cases": cs, "d_prob": np.column_stack(dp), "d_ratio": np.column_stack(dr),
            "reference": "as observed (observed_0)", "climate": sh, "outside_local": outside, "checks": check,
            "method": "same cross-validation fold model for baseline and what-if; moisture clipped to, and elevation-band support tested against, the fold's training cells; neighbourhood seed means recomputed from shifted neighbours",
        "empty_band_fallback": "a test cell whose 200 m elevation band has no training cells in its fold is marked outside support (no fill-in)"}
