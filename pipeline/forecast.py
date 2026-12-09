"""Greenness (NDVI) forecast for 2027-2030 with 10-90 percent bands.

Method (see DECISIONS.md for why):
- A quantile random forest learns one year of change in NDVI from last year's NDVI, the
  pre-fire NDVI, burn severity, site and stand predictors, and the stage of recovery
  (summers since the fire).
- Training rows (burned cells only): Jasper 2024 -> 2025 and 2025 -> 2026 (stages 1-2) plus
  Chetamon 2022 -> 2023 up to 2025 -> 2026 (stages 1-4). Chetamon, burned in 2022 in the same
  park, is the only source of later-stage recovery. For both fires burn severity is the
  initial assessment (Jasper's only assessment; Chetamon's October 2022 image), so severity
  means the same thing in every row. Chetamon cells without that image are left out.
  Stages past 4 are treated as stage 4.
- Each cell is stepped forward a year at a time. The 10th, 50th and 90th percentile paths
  each keep their own quantile every year, so the band assumes errors add up year after year.
- Backtests are calendar-clean (rolling origin): a forecast issued in the fall of year T is
  trained only on transitions whose target summer is T or earlier, from either fire, and is
  scored against persistence on the same cells. Horizons 1 and 2 can be tested; 3 and 4
  (2029, 2030) have no history to test against and are reported as untested.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from quantile_forest import RandomForestQuantileRegressor

from . import config as C
from .models import folds

STEP_FEATURES = ["ndvi_prev", "ndvi_pre", "dnbr_x1000", "stage", "heat_load_index",
                 "topographic_wetness_index", "slope_deg", "elevation_m", "seed_source_dist_m",
                 "scanfi2020_pine_share"]
SITE = ["dnbr_x1000", "heat_load_index", "topographic_wetness_index", "slope_deg", "elevation_m",
        "seed_source_dist_m", "scanfi2020_pine_share"]
Q = [0.1, 0.5, 0.9]
MAX_STAGE = 4


def qrf() -> RandomForestQuantileRegressor:
    return RandomForestQuantileRegressor(n_estimators=200, min_samples_leaf=20, max_features=0.6,
                                         n_jobs=-1, random_state=C.SEED)


def _site(df: pd.DataFrame, med: pd.Series) -> pd.DataFrame:
    """Site predictors with missing values filled from Jasper training medians."""
    return df[SITE].copy().fillna(med)


def _rows(site: pd.DataFrame, pre, prev, nxt, stage: int, target_year: int, src: str, block) -> pd.DataFrame:
    s = site.copy()
    s["ndvi_pre"] = np.asarray(pre); s["ndvi_prev"] = np.asarray(prev)
    s["stage"] = stage; s["delta"] = np.asarray(nxt) - np.asarray(prev)
    s["target_year"] = target_year; s["src"] = src; s["block"] = np.asarray(block)
    return s


def jasper_rows(d: pd.DataFrame, med: pd.Series, stages=(1, 2)) -> pd.DataFrame:
    """Jasper (fire July 2024): stage 1 = summer 2025, stage 2 = summer 2026. Burned cells only."""
    s0 = _site(d, med)
    return pd.concat([_rows(s0, d.ndvi_2023, d[f"ndvi_{2023 + st}"], d[f"ndvi_{2024 + st}"], st, 2024 + st,
                            "jasper", d.block_2km_merged) for st in stages], ignore_index=True)


def chetamon_frame(c: pd.DataFrame) -> pd.DataFrame:
    k = c[(c.severity_class_cfs != "Unburned or unchanged") & c.dnbr_initial_x1000.notna() & c.ndvi_post2022ia.notna()].copy()
    k["dnbr_x1000"] = k.dnbr_initial_x1000  # initial assessment, as for Jasper
    k["ndvi_2022"] = k.ndvi_post2022ia
    return k.reset_index(drop=True)


def chetamon_rows(k: pd.DataFrame, med: pd.Series, stages=(1, 2, 3, 4)) -> pd.DataFrame:
    """Chetamon (fire Sep-Oct 2022): stage 1 = summer 2023, stage 4 = 2026."""
    s0 = _site(k, med)
    return pd.concat([_rows(s0, k.ndvi_pre2022, k[f"ndvi_{2021 + st}"], k[f"ndvi_{2022 + st}"], st, 2022 + st,
                            "chetamon", k.block_2km_merged) for st in stages], ignore_index=True)


def _predict_q(model, X: pd.DataFrame) -> np.ndarray:
    return np.asarray(model.predict(X[STEP_FEATURES].to_numpy(float), quantiles=Q))


def _fit(rows: pd.DataFrame):
    return qrf().fit(rows[STEP_FEATURES].to_numpy(float), rows.delta.to_numpy(float))


def step_paths(model, start: pd.DataFrame, start_stage: int, n_years: int) -> dict[float, np.ndarray]:
    """Step each quantile path forward n_years from start['ndvi_prev'] (the last observed NDVI)."""
    paths = {}
    for qi, q in enumerate(Q):
        X = start.copy()
        vals = []
        cur = X.ndvi_prev.to_numpy(float).copy()
        for k in range(n_years):
            X["ndvi_prev"] = cur
            X["stage"] = min(start_stage + 1 + k, MAX_STAGE)
            dq = _predict_q(model, X)[:, qi]
            cur = np.clip(cur + dq, -0.2, 1.0)
            vals.append(cur.copy())
        paths[q] = np.column_stack(vals)
    return paths


def _err(obs, pred) -> dict:
    e = obs - pred
    return {"mae": float(np.abs(e).mean()), "rmse": float(np.sqrt((e ** 2).mean())), "bias": float(e.mean())}


def _score(obs, paths, k, persist) -> dict:
    lo, med, hi = paths[0.1][:, k], paths[0.5][:, k], paths[0.9][:, k]
    return {"years_ahead": k + 1, "cells": int(len(obs)),
            "model": _err(obs, med) | {"coverage_10_90": float(((obs >= lo) & (obs <= hi)).mean()),
                                        "mean_band_width": float((hi - lo).mean())},
            "persistence": _err(obs, persist)}


def rolling_origin(fire: str, start_df: pd.DataFrame, pool: pd.DataFrame, origin: int, start_stage: int,
                   obs_years: list[int], prev_col: str, pre_col: str, med: pd.Series) -> dict:
    """Forecast issued in fall `origin`; trained on transitions with target year <= origin.

    Cells of the fire being forecast are scored by spatial block folds, so the model never sees
    the test cells' own history, even for earlier years.
    """
    train_all = pool[pool.target_year <= origin]
    start = _site(start_df, med)
    start["ndvi_pre"] = start_df[pre_col].to_numpy(); start["ndvi_prev"] = start_df[prev_col].to_numpy()
    n = len(start_df); H = len(obs_years)
    P = {q: np.zeros((n, H)) for q in Q}
    blocks = start_df.block_2km_merged.to_numpy()
    if not (train_all.src == fire).any():  # no history of this fire before the origin: one fit
        p = step_paths(_fit(train_all), start, start_stage, H)
        P = p
    for tr, te in (folds(blocks) if (train_all.src == fire).any() else []):
        test_blocks = set(blocks[te])
        rows = train_all[~((train_all.src == fire) & train_all.block.isin(test_blocks))]
        p = step_paths(_fit(rows), start.iloc[te], start_stage, H)
        for q in Q:
            P[q][te] = p[q]
    persist = start_df[prev_col].to_numpy()
    res = {"fire": fire, "origin": f"fall {origin}",
           "training_rows": {s: int((train_all.src == s).sum()) for s in ("jasper", "chetamon")},
           "training_target_years": sorted(int(y) for y in train_all.target_year.unique())}
    for k, y in enumerate(obs_years):
        res[str(y)] = _score(start_df[f"ndvi_{y}"].to_numpy(), P, k, persist)
    return res


def run(d: pd.DataFrame, c: pd.DataFrame) -> dict:
    lab = d[d[C.LABEL].notna()]
    med = lab[SITE].median()
    k = chetamon_frame(c)
    pool = pd.concat([jasper_rows(lab, med), chetamon_rows(k, med)], ignore_index=True)
    model = _fit(pool)
    start = _site(lab, med)
    start["ndvi_pre"] = lab.ndvi_2023.to_numpy(); start["ndvi_prev"] = lab.ndvi_2026.to_numpy()
    paths = step_paths(model, start, start_stage=2, n_years=len(C.FORECAST_YEARS))
    pos = d.index.get_indexer(lab.index)
    full = {}
    for q, key in zip(Q, ("q10", "q50", "q90")):
        a = np.full((len(d), len(C.FORECAST_YEARS)), np.nan); a[pos] = paths[q]; full[key] = a
    backtests = [
        rolling_origin("jasper", lab, pool, 2025, 1, [2026], "ndvi_2025", "ndvi_2023", med),
        rolling_origin("jasper", lab, pool, 2024, 0, [2025, 2026], "ndvi_2024", "ndvi_2023", med),
        rolling_origin("chetamon", k, pool, 2024, 2, [2025, 2026], "ndvi_2024", "ndvi_pre2022", med),
    ]
    tested = {}
    for b in backtests:
        for y, r in b.items():
            if isinstance(r, dict) and "years_ahead" in r:
                tested.setdefault(str(r["years_ahead"]), []).append(r["model"]["coverage_10_90"])
    return {
        **full,
        "backtests": backtests,
        "coverage_by_horizon": {h: {"min": float(min(v)), "max": float(max(v)), "tests": len(v)} for h, v in tested.items()},
        "untested_horizons": [3, 4],
        "model": model,
        "training_rows": {"jasper": int((pool.src == "jasper").sum()), "chetamon": int((pool.src == "chetamon").sum())},
        "chetamon_cells_used": int(len(k)),
    }
