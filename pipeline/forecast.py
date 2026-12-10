"""Greenness (NDVI) forecast for 2027-2030 with 10-90 percent bands.

Method (see DECISIONS.md for why):
- A quantile random forest learns one year of change in NDVI from last year's NDVI, the
  pre-fire NDVI, burn severity, site and stand predictors, and the stage of recovery
  (summers since the fire).
- Training rows (burned cells only): Jasper 2024 -> 2025 and 2025 -> 2026 (stages 1-2) plus
  Chetamon 2022 -> 2023 up to 2025 -> 2026 (stages 1-4). Chetamon, burned in 2022 in the same
  park, is the only source of later-stage recovery. For both fires burn severity is the
  initial assessment (Jasper's only assessment; Chetamon's October 2022 image), so severity
  means the same thing in every row. Chetamon rows come from the shared initial-assessment
  cohort (pipeline/cohorts.py): burn mask applied first, seed distance mapped from the initial
  dNBR (2026-12-10, ticket 3). Transitions with a missing NDVI are left out and counted.
  Stages past 4 are treated as stage 4.
- Each cell is stepped forward a year at a time. The 10th, 50th and 90th percentile paths
  each keep their own quantile every year, so the band assumes errors add up year after year.
- Backtests are calendar-clean (rolling origin): a forecast issued in the fall of year T is
  trained only on transitions whose target summer is T or earlier, from either fire, and the
  forecast fire's own test blocks are excluded. Missing site values are filled with medians of
  the training rows at that origin (never of the test cells). Each backtest is scored on the
  same rows against persistence and against the median training increment for each recovery
  stage, with MAE, RMSE, bias, 10-90 coverage, width and the interval score.
  Jasper can be tested 1-2 years ahead (stages 1-2); Chetamon from fall 2023 up to 3 years
  ahead (stages 2-4). Jasper's 2029-2030 forecasts (stages 5-6, treated as stage 4) have no
  matching history and are extrapolations.
- Round 3 (WP7): a third benchmark, a one-parameter saturating curve
  next NDVI = current NDVI + k x (pre-fire NDVI - current NDVI), with one k in [0, 1] fitted by
  least squares on the same training transitions as the forest at each origin and fold
  (k = sum(gap x delta) / sum(gap^2), gap = pre - current). If the training gaps cannot
  identify k (fewer than MIN_CURVE_ROWS rows or sum(gap^2) ~ 0) the predefined fallback is the
  stage-increment benchmark and the row says so. Every backtest row reports, for forest,
  curve, stage increment and persistence, MAE, RMSE and bias defined as mean(observed -
  predicted), plus the forest's 10-90 coverage, width and interval score, and paired spatial
  block bootstrap intervals for forest minus stage and curve minus forest.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from quantile_forest import RandomForestQuantileRegressor

from . import cohorts
from . import config as C
from .models import folds

STEP_FEATURES = ["ndvi_prev", "ndvi_pre", "dnbr_x1000", "stage", "heat_load_index",
                 "topographic_wetness_index", "slope_deg", "elevation_m", "seed_source_dist_m",
                 "scanfi2020_pine_share"]
SITE = ["dnbr_x1000", "heat_load_index", "topographic_wetness_index", "slope_deg", "elevation_m",
        "seed_source_dist_m", "scanfi2020_pine_share"]
Q = [0.1, 0.5, 0.9]
ALPHA = 0.2  # 10-90 central interval
MAX_STAGE = 4
MIN_CURVE_ROWS = 200
N_PAIR_BOOT = 4000


def qrf() -> RandomForestQuantileRegressor:
    return RandomForestQuantileRegressor(n_estimators=200, min_samples_leaf=20, max_features=0.6,
                                         n_jobs=-1, random_state=C.SEED)


def _rows(df: pd.DataFrame, pre, prev, nxt, stage: int, target_year: int, src: str) -> pd.DataFrame:
    s = df[SITE].copy()
    s["ndvi_pre"] = np.asarray(pre); s["ndvi_prev"] = np.asarray(prev)
    s["stage"] = stage; s["delta"] = np.asarray(nxt) - np.asarray(prev)
    s["target_year"] = target_year; s["src"] = src; s["block"] = df.block_2km_merged.to_numpy()
    s["cell_id"] = df.cell_id.to_numpy()
    return s


def jasper_rows(d: pd.DataFrame, stages=(1, 2)) -> pd.DataFrame:
    """Jasper (fire July 2024): stage 1 = summer 2025, stage 2 = summer 2026. Burned cells only."""
    return pd.concat([_rows(d, d.ndvi_2023, d[f"ndvi_{2023 + st}"], d[f"ndvi_{2024 + st}"], st, 2024 + st, "jasper")
                      for st in stages], ignore_index=True)


def chetamon_frame(c: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    k, log = cohorts.chetamon_initial(c)
    log["excluded_unburned_initial"] = int((k.sev == "Unburned or unchanged").sum())  # 0: eligibility needs dNBR > 100
    return k[k.sev != "Unburned or unchanged"].reset_index(drop=True), log


def chetamon_rows(k: pd.DataFrame, stages=(1, 2, 3, 4)) -> pd.DataFrame:
    """Chetamon (fire Sep-Oct 2022): stage 1 = summer 2023, stage 4 = 2026."""
    return pd.concat([_rows(k, k.ndvi_pre2022, k[f"ndvi_{2021 + st}"], k[f"ndvi_{2022 + st}"], st, 2022 + st, "chetamon")
                      for st in stages], ignore_index=True)


class StepModel:
    """QRF on one-year NDVI changes; missing site values filled with the training rows' medians."""

    def __init__(self, rows: pd.DataFrame):
        rows = rows[np.isfinite(rows.delta) & rows.ndvi_prev.notna() & rows.ndvi_pre.notna()]
        self.n_rows = int(len(rows))
        self.med = rows[SITE].median()
        self.stage_median = rows.groupby("stage").delta.median()
        self.curve = fit_curve(rows)
        self.model = qrf().fit(self._X(rows), rows.delta.to_numpy(float))

    def _X(self, X: pd.DataFrame) -> np.ndarray:
        X = X.copy(); X[SITE] = X[SITE].fillna(self.med)
        return X[STEP_FEATURES].to_numpy(float)

    def predict_q(self, X: pd.DataFrame) -> np.ndarray:
        return np.asarray(self.model.predict(self._X(X), quantiles=Q))

    def increment(self, stage: int) -> float:
        st = min(stage, MAX_STAGE)
        return float(self.stage_median.get(st, self.stage_median.iloc[-1]))


def fit_curve(rows: pd.DataFrame) -> dict:
    """Least-squares k for next = cur + k (pre - cur), pinned to [0, 1]; training rows only."""
    gap = (rows.ndvi_pre - rows.ndvi_prev).to_numpy(float); dl = rows.delta.to_numpy(float)
    ok = np.isfinite(gap) & np.isfinite(dl)
    gg = float(gap[ok] @ gap[ok])
    identified = int(ok.sum()) >= MIN_CURVE_ROWS and gg > 1e-9
    k_raw = float(gap[ok] @ dl[ok] / gg) if gg > 0 else float("nan")
    return {"k": float(np.clip(k_raw, 0, 1)) if identified else None, "k_unclipped": k_raw, "rows": int(ok.sum()),
            "identified": bool(identified), "pinned": bool(identified and not 0 <= k_raw <= 1),
            "gap_sd": float(np.std(gap[ok])) if ok.any() else None,
            "fallback": None if identified else "stage_increment"}


def step_paths(model: StepModel, start: pd.DataFrame, start_stage: int, n_years: int) -> dict:
    """Step each quantile path forward n_years from start['ndvi_prev'] (the last observed NDVI).

    Also returns the stage-increment benchmark path ('inc')."""
    paths = {}
    for qi, q in enumerate(Q):
        X = start.copy()
        vals = []
        cur = X.ndvi_prev.to_numpy(float).copy()
        for k in range(n_years):
            X["ndvi_prev"] = cur
            X["stage"] = min(start_stage + 1 + k, MAX_STAGE)
            dq = model.predict_q(X)[:, qi]
            cur = np.clip(cur + dq, -0.2, 1.0)
            vals.append(cur.copy())
        paths[q] = np.column_stack(vals)
    cur = start.ndvi_prev.to_numpy(float).copy(); vals = []
    for k in range(n_years):
        cur = np.clip(cur + model.increment(start_stage + 1 + k), -0.2, 1.0); vals.append(cur.copy())
    paths["inc"] = np.column_stack(vals)
    if model.curve["identified"]:
        cur = start.ndvi_prev.to_numpy(float).copy(); pre = start.ndvi_pre.to_numpy(float); vals = []
        for k in range(n_years):
            cur = cur + model.curve["k"] * (pre - cur); vals.append(cur.copy())
        paths["curve"] = np.column_stack(vals)
    else:
        paths["curve"] = paths["inc"].copy()
    return paths


def _err(obs, pred) -> dict:
    e = obs - pred
    return {"mae": float(np.abs(e).mean()), "rmse": float(np.sqrt((e ** 2).mean())), "bias": float(e.mean())}


def interval_score(obs, lo, hi, alpha=ALPHA) -> float:
    return float(np.mean((hi - lo) + (2 / alpha) * (lo - obs) * (obs < lo) + (2 / alpha) * (obs - hi) * (obs > hi)))


def paired_block_ci(err_a, err_b, blocks, seed: int = C.SEED) -> dict:
    """Mean of |err_a| - |err_b| with a 95% interval from resampling whole spatial blocks."""
    dif = np.abs(err_a) - np.abs(err_b)
    tab = pd.DataFrame({"b": blocks, "d": dif}).groupby("b").d.agg(["sum", "size"])
    idx = np.random.default_rng(seed).integers(0, len(tab), (N_PAIR_BOOT, len(tab)))
    est = tab["sum"].to_numpy()[idx].sum(1) / tab["size"].to_numpy()[idx].sum(1)
    lo, hi = np.quantile(est, [0.025, 0.975])
    return {"mae_difference": float(dif.mean()), "lo": float(lo), "hi": float(hi), "blocks": int(len(tab)),
            "draws": N_PAIR_BOOT, "spans_zero": bool(lo <= 0 <= hi)}


def _score(obs, paths, k, persist, blocks=None) -> dict:
    lo, med, hi = paths[0.1][:, k], paths[0.5][:, k], paths[0.9][:, k]
    ok = np.isfinite(obs)
    o = obs[ok]
    out = {"years_ahead": k + 1, "cells": int(ok.sum()), "missing_outcome": int((~ok).sum()),
           "bias_definition": "mean(observed - predicted)",
           "model": _err(o, med[ok]) | {"coverage_10_90": float(((o >= lo[ok]) & (o <= hi[ok])).mean()),
                                         "mean_band_width": float((hi[ok] - lo[ok]).mean()),
                                         "interval_score": interval_score(o, lo[ok], hi[ok])},
           "stage_increment": _err(o, paths["inc"][ok, k]),
           "saturating_curve": _err(o, paths["curve"][ok, k]),
           "persistence": _err(o, persist[ok])}
    if blocks is not None:
        b = np.asarray(blocks)[ok]
        out["paired"] = {"forest_minus_stage": paired_block_ci(o - med[ok], o - paths["inc"][ok, k], b),
                         "curve_minus_forest": paired_block_ci(o - paths["curve"][ok, k], o - med[ok], b),
                         "curve_minus_stage": paired_block_ci(o - paths["curve"][ok, k], o - paths["inc"][ok, k], b)}
    return out


def rolling_origin(fire: str, start_df: pd.DataFrame, pool: pd.DataFrame, origin: int, start_stage: int,
                   obs_years: list[int], prev_col: str, pre_col: str) -> dict:
    """Forecast issued in fall `origin`; trained on transitions with target year <= origin.

    Cells of the fire being forecast are scored by spatial block folds, so the model never sees
    the test cells' own history, even for earlier years.
    """
    train_all = pool[pool.target_year <= origin]
    start = start_df[SITE].copy()
    start["ndvi_pre"] = start_df[pre_col].to_numpy(); start["ndvi_prev"] = start_df[prev_col].to_numpy()
    n = len(start_df); H = len(obs_years)
    P = {q: np.full((n, H), np.nan) for q in Q + ["inc", "curve"]}
    blocks = start_df.block_2km_merged.to_numpy()
    within = bool((train_all.src == fire).any())
    curves = []
    if not within:  # no history of this fire before the origin: one fit, new-fire use
        sm = StepModel(train_all)
        P = step_paths(sm, start, start_stage, H); curves.append(sm.curve)
    for tr, te in (folds(blocks) if within else []):
        test_blocks = set(blocks[te])
        rows = train_all[~((train_all.src == fire) & train_all.block.isin(test_blocks))]
        sm = StepModel(rows)
        p = step_paths(sm, start.iloc[te], start_stage, H); curves.append(sm.curve)
        for q in P:
            P[q][te] = p[q]
    persist = start_df[prev_col].to_numpy(float)
    res = {"fire": fire, "origin": f"fall {origin}", "use": "within-fire" if within else "new-fire",
           "start_stage": start_stage, "test_blocks": int(len(np.unique(blocks))),
           "training_rows": {s: int((train_all.src == s).sum()) for s in ("jasper", "chetamon")},
           "training_target_years": sorted(int(y) for y in train_all.target_year.unique()),
           "training_stages": sorted(int(s) for s in train_all.stage.unique()),
           "curve_fits": {"k": [c["k"] for c in curves], "rows": [c["rows"] for c in curves],
                          "identified": all(c["identified"] for c in curves), "pinned_any": any(c["pinned"] for c in curves),
                          "fallback": next((c["fallback"] for c in curves if c["fallback"]), None)}}
    for k, y in enumerate(obs_years):
        res[str(y)] = _score(start_df[f"ndvi_{y}"].to_numpy(float), P, k, persist, blocks)
        res[str(y)]["target_stage"] = start_stage + 1 + k
    return res


def segments(backtests: list[dict]) -> list[dict]:
    """Per chart segment (Jasper target year), which history tests that stage and horizon (WP7)."""
    out = []
    for i, y in enumerate(C.FORECAST_YEARS):
        stage = 3 + i
        tested = [{"backtest": f"{b['fire']} {b['origin']} -> {yy}", "years_ahead": r["years_ahead"],
                   "coverage_10_90": r["model"]["coverage_10_90"], "cells": r["cells"]}
                  for b in backtests for yy, r in b.items()
                  if isinstance(r, dict) and r.get("target_stage") == min(stage, 99) and r.get("years_ahead") == i + 1]
        stage_any = [f"{b['fire']} {b['origin']} -> {yy}" for b in backtests for yy, r in b.items()
                     if isinstance(r, dict) and r.get("target_stage") == stage]
        out.append({"year": y, "jasper_stage": stage, "years_ahead": i + 1,
                    "status": "tested at this stage and horizon" if tested else (
                        "stage analogue only (Chetamon reached this stage, not at this horizon)" if stage_any else "extrapolation"),
                    "tested_by": tested, "stage_analogues": stage_any,
                    "joint_coverage": "not guaranteed: each quantile path is stepped on its own, so a cell's 10-90 band is not a joint interval over years"})
    return out


def run(d: pd.DataFrame, c: pd.DataFrame) -> dict:
    lab = d[d[C.LABEL].notna()]
    k, klog = chetamon_frame(c)
    pool = pd.concat([jasper_rows(lab), chetamon_rows(k)], ignore_index=True)
    model = StepModel(pool)
    start = lab[SITE].copy()
    start["ndvi_pre"] = lab.ndvi_2023.to_numpy(); start["ndvi_prev"] = lab.ndvi_2026.to_numpy()
    paths = step_paths(model, start, start_stage=2, n_years=len(C.FORECAST_YEARS))
    pos = d.index.get_indexer(lab.index)
    full = {}
    for q, key in zip(Q, ("q10", "q50", "q90")):
        a = np.full((len(d), len(C.FORECAST_YEARS)), np.nan); a[pos] = paths[q]; full[key] = a
    kk = k[k.ndvi_2023.notna()]
    backtests = [
        rolling_origin("jasper", lab, pool, 2025, 1, [2026], "ndvi_2025", "ndvi_2023"),
        rolling_origin("jasper", lab, pool, 2024, 0, [2025, 2026], "ndvi_2024", "ndvi_2023"),
        rolling_origin("chetamon", kk, pool, 2023, 1, [2024, 2025, 2026], "ndvi_2023", "ndvi_pre2022"),
        rolling_origin("chetamon", k[k.ndvi_2024.notna()], pool, 2024, 2, [2025, 2026], "ndvi_2024", "ndvi_pre2022"),
    ]
    tested = {}
    for b in backtests:
        for y, r in b.items():
            if isinstance(r, dict) and "years_ahead" in r:
                tested.setdefault(str(r["years_ahead"]), []).append(r["model"]["coverage_10_90"])
    support = {str(y): {"jasper_stage": 2 + i + 1,
                        "tested_by": [f"{b['fire']} {b['origin']} -> {yy}" for b in backtests for yy, r in b.items()
                                      if isinstance(r, dict) and r.get("years_ahead") == i + 1 and r.get("target_stage") == min(3 + i, 99)]}
               for i, y in enumerate(C.FORECAST_YEARS)}
    return {
        **full,
        "backtests": backtests,
        "coverage_by_horizon": {h: {"min": float(min(v)), "max": float(max(v)), "tests": len(v)} for h, v in tested.items()},
        "untested_horizons": [i + 1 for i, y in enumerate(C.FORECAST_YEARS) if not support[str(y)]["tested_by"]],
        "horizon_support": support,
        "model": model,
        "training_rows": {"jasper": int((pool.src == "jasper").sum()), "chetamon": int((pool.src == "chetamon").sum())},
        "training_rows_used": model.n_rows,
        "chetamon_cells_used": int(len(k)),
        "chetamon_cohort": klog,
        "stage_median_increment": {str(int(s)): float(v) for s, v in model.stage_median.items()},
        "curve_full_fit": model.curve,
        "segments": segments(backtests),
    }
