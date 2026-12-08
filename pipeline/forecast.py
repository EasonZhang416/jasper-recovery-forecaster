"""Greenness (NDVI) forecast for 2027-2030 with 10-90 percent bands.

Method (see DECISIONS.md for why):
- A quantile random forest learns one year of change in NDVI from last year's NDVI, the
  pre-fire NDVI, burn severity, site and stand predictors, and the stage of recovery
  (summers since the fire).
- Training rows: Jasper 2025 -> 2026 (stage 2) plus Chetamon 2023 -> 2024, 2024 -> 2025 and
  2025 -> 2026 (stages 2 to 4). Chetamon, burned in 2022 in the same park, is the only
  source of later-stage recovery we have. Stages past 4 are treated as stage 4.
- Each cell is stepped forward a year at a time. The 10th, 50th and 90th percentile paths
  each keep their own quantile every year, so the band assumes errors add up year after
  year (a wide, cautious band).
- Backtests: (1) Jasper 2026 predicted from 2025 with spatial block cross-validation;
  (2) Chetamon 2025 and 2026 predicted two years ahead from 2024 by a model that never saw
  Chetamon after 2024.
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
Q = [0.1, 0.5, 0.9]
MAX_STAGE = 4


def qrf() -> RandomForestQuantileRegressor:
    return RandomForestQuantileRegressor(n_estimators=200, min_samples_leaf=20, max_features=0.6,
                                         n_jobs=-1, random_state=C.SEED)


def _site(df: pd.DataFrame) -> pd.DataFrame:
    s = df[["dnbr_x1000", "heat_load_index", "topographic_wetness_index", "slope_deg", "elevation_m",
            "seed_source_dist_m", "scanfi2020_pine_share"]].copy()
    return s.fillna(s.median())


def jasper_rows(d: pd.DataFrame) -> pd.DataFrame:
    """Jasper: stage 1 = summer 2025 (first full summer), stage 2 = 2026."""
    s = _site(d)
    s["ndvi_pre"] = d.ndvi_2023.values
    s["ndvi_prev"] = d.ndvi_2025.values
    s["stage"] = 2
    s["delta"] = (d.ndvi_2026 - d.ndvi_2025).values
    s["ndvi_now"] = d.ndvi_2026.values
    s["src"] = "jasper"
    return s


def chetamon_rows(c: pd.DataFrame, stages=(2, 3, 4)) -> pd.DataFrame:
    """Chetamon (fire Sep-Oct 2022): stage 1 = summer 2023, stage 4 = 2026."""
    out = []
    s0 = _site(c)
    for st in stages:
        y = 2022 + st
        s = s0.copy()
        s["ndvi_pre"] = c.ndvi_pre2022.values
        s["ndvi_prev"] = c[f"ndvi_{y - 1}"].values
        s["stage"] = st
        s["delta"] = (c[f"ndvi_{y}"] - c[f"ndvi_{y - 1}"]).values
        s["src"] = "chetamon"
        out.append(s)
    return pd.concat(out, ignore_index=True)


def _predict_q(model, X: pd.DataFrame) -> np.ndarray:
    return np.asarray(model.predict(X[STEP_FEATURES].to_numpy(float), quantiles=Q))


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


def backtest_jasper(d: pd.DataFrame, cro: pd.DataFrame) -> dict:
    J = jasper_rows(d)
    g = d.block_2km_merged.to_numpy()
    pred = np.zeros((len(J), 3))
    for tr, te in folds(g):
        m = qrf().fit(pd.concat([J.iloc[tr], cro])[STEP_FEATURES].to_numpy(float),
                      pd.concat([J.iloc[tr], cro]).delta.to_numpy(float))
        pred[te] = _predict_q(m, J.iloc[te])
    obs = d.ndvi_2026.to_numpy(); prev = d.ndvi_2025.to_numpy(); prev2 = d.ndvi_2024.to_numpy()
    med = prev + pred[:, 1]; lo = prev + pred[:, 0]; hi = prev + pred[:, 2]
    curve = prev2 + (prev - prev2) / np.log(2) * np.log(3)
    return {
        "what": "Jasper NDVI 2026 predicted from 2025, spatial block cross-validation",
        "model": _err(obs, med) | {"coverage_10_90": float(((obs >= lo) & (obs <= hi)).mean()),
                                    "mean_band_width": float((hi - lo).mean())},
        "persistence": _err(obs, prev),
        "log_curve": _err(obs, curve),
    }


def backtest_chetamon(d: pd.DataFrame, c: pd.DataFrame) -> dict:
    """Two years ahead: train on Jasper + Chetamon stage 2 only; predict Chetamon 2025, 2026 from 2024."""
    J = jasper_rows(d)
    tr = pd.concat([J, chetamon_rows(c, stages=(2,))])
    m = qrf().fit(tr[STEP_FEATURES].to_numpy(float), tr.delta.to_numpy(float))
    start = _site(c); start["ndvi_pre"] = c.ndvi_pre2022.values; start["ndvi_prev"] = c.ndvi_2024.values
    p = step_paths(m, start, start_stage=2, n_years=2)
    res = {"what": "Chetamon NDVI 2025 and 2026 predicted from 2024 by a model that never saw Chetamon after 2024"}
    for k, y in enumerate((2025, 2026)):
        obs = c[f"ndvi_{y}"].to_numpy()
        lo, med, hi = p[0.1][:, k], p[0.5][:, k], p[0.9][:, k]
        res[str(y)] = {"years_ahead": k + 1,
                       "model": _err(obs, med) | {"coverage_10_90": float(((obs >= lo) & (obs <= hi)).mean()),
                                                   "mean_band_width": float((hi - lo).mean())},
                       "persistence": _err(obs, c.ndvi_2024.to_numpy())}
    return res


def _err(obs, pred) -> dict:
    e = obs - pred
    return {"mae": float(np.abs(e).mean()), "rmse": float(np.sqrt((e ** 2).mean())), "bias": float(e.mean())}


def run(d: pd.DataFrame, c: pd.DataFrame) -> dict:
    cro = chetamon_rows(c)
    J = jasper_rows(d)
    tr = pd.concat([J, cro])
    model = qrf().fit(tr[STEP_FEATURES].to_numpy(float), tr.delta.to_numpy(float))
    start = J.copy(); start["ndvi_prev"] = d.ndvi_2026.values
    paths = step_paths(model, start, start_stage=2, n_years=len(C.FORECAST_YEARS))
    return {
        "q10": paths[0.1], "q50": paths[0.5], "q90": paths[0.9],
        "backtest_jasper": backtest_jasper(d, cro),
        "backtest_chetamon": backtest_chetamon(d, c),
        "model": model,
        "training_rows": {"jasper": int(len(J)), "chetamon": int(len(cro))},
    }
