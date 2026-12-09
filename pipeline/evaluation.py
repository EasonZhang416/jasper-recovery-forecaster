"""How much of the headline skill is real: intervals, buffers, benchmarks and label checks.

Everything here re-scores the main lagging-risk model (or simpler rivals) on the same rows and
the same spatial folds as pipeline/models.py, so numbers can be compared directly.

- block_bootstrap: 95% intervals by resampling whole 2 km blocks (cells within a block are not
  independent), paired when two models are compared on the same resample.
- buffered_cv: the same folds, but training cells closer than a buffer to any test cell are
  dropped, so near neighbours can't give away the answer.
- benchmark_ladder: a no-model rule built from the label's own arithmetic, then models with
  fewer and fewer of the ratio's terms.
- label_in_fold: the slow-to-recover cut-offs learned from the training folds only.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
from sklearn.metrics import brier_score_loss, r2_score, roc_auc_score

from . import config as C
from . import models as M


def _block_index(groups: np.ndarray) -> list[np.ndarray]:
    return [np.flatnonzero(groups == u) for u in np.unique(groups)]


def block_bootstrap(groups: np.ndarray, stats: dict, n: int = C.N_BOOT, seed: int = C.SEED) -> dict:
    """95% percentile intervals for statistics fn(idx) -> float, resampling whole blocks.

    All statistics share the same resamples, so differences between them are paired.
    """
    rng = np.random.default_rng(seed)
    blocks = _block_index(groups)
    vals = {k: [] for k in stats}
    for _ in range(n):
        pick = rng.integers(0, len(blocks), len(blocks))
        idx = np.concatenate([blocks[b] for b in pick])
        for k, fn in stats.items():
            try:
                vals[k].append(fn(idx))
            except ValueError:  # a resample with one class only
                continue
    out = {}
    for k, v in vals.items():
        v = np.asarray(v, float)
        out[k] = {"lo": float(np.percentile(v, 2.5)), "hi": float(np.percentile(v, 97.5)), "n": int(len(v))}
    out["_method"] = f"block bootstrap, {n} resamples of {len(blocks)} blocks, 2.5th-97.5th percentile"
    return out


def classifier_intervals(y, p_main, p_lr, groups, cutoff) -> dict:
    def prec(idx, p=p_main):
        f = p[idx] >= cutoff
        return float(y[idx][f].mean()) if f.any() else np.nan
    return block_bootstrap(groups, {
        "auc": lambda i: roc_auc_score(y[i], p_main[i]),
        "brier": lambda i: brier_score_loss(y[i], p_main[i]),
        "precision": prec,
        "auc_minus_lr": lambda i: roc_auc_score(y[i], p_main[i]) - roc_auc_score(y[i], p_lr[i]),
    })


def regressor_intervals(yv, p_main, p_lin, groups) -> dict:
    return block_bootstrap(groups, {
        "r2": lambda i: r2_score(yv[i], p_main[i]),
        "r2_minus_linear": lambda i: r2_score(yv[i], p_main[i]) - r2_score(yv[i], p_lin[i]),
    })


def buffered_cv(m: pd.DataFrame, features: list[str], buffers=C.BUFFERS_M) -> list[dict]:
    """Same folds, with training cells inside a buffer around the test cells removed."""
    X = m[features].to_numpy(float); y = m.y_lag.to_numpy(); g = m.block_2km_merged.to_numpy()
    xy = m[["x_utm", "y_utm"]].to_numpy(float)
    fl = M.folds(g)
    out = []
    for b in buffers:
        p = np.zeros(len(y)); kept = []
        for tr, te in fl:
            dist, _ = cKDTree(xy[te]).query(xy[tr], k=1)
            tr_b = tr[dist >= b]
            kept.append(len(tr_b) / len(tr))
            p[te] = M.gbm_classifier().fit(X[tr_b], y[tr_b]).predict_proba(X[te])[:, 1]
        out.append({"buffer_m": b, "auc": float(roc_auc_score(y, p)),
                    "training_cells_kept_share": float(np.mean(kept))})
    return out


def neighbour_shares(m: pd.DataFrame) -> dict:
    """Share of test cells with a cell from another fold within 100, 300 and 600 m."""
    xy = m[["x_utm", "y_utm"]].to_numpy(float); g = m.block_2km_merged.to_numpy()
    out = {}
    fold = np.zeros(len(m), int)
    for k, (_, te) in enumerate(M.folds(g)):
        fold[te] = k
    tree = cKDTree(xy)
    for r in (100, 300, 600):
        nb = tree.query_ball_point(xy, r=r + 0.5)
        out[str(r)] = float(np.mean([any(fold[j] != fold[i] for j in n) for i, n in enumerate(nb)]))
    return out


def _arith_benchmark(m: pd.DataFrame) -> np.ndarray:
    """No model: assume each cell reaches its severity class's median 2026 NBR (training folds)."""
    g = m.block_2km_merged.to_numpy(); risk = np.zeros(len(m))
    sev = m.severity_class_cfs.to_numpy(); n26 = m.nbr_2026.to_numpy()
    pre, post = m.nbr_pre.to_numpy(), m.nbr_post.to_numpy()
    for tr, te in M.folds(g):
        med = pd.Series(n26[tr]).groupby(sev[tr]).median()
        exp26 = pd.Series(sev[te]).map(med).to_numpy()
        ratio = (exp26 - post[te]) / (pre[te] - post[te])
        risk[te] = -ratio
    return risk


def _cv_auc(m: pd.DataFrame, features: list[str]) -> tuple[float, np.ndarray]:
    X = m[features].to_numpy(float); y = m.y_lag.to_numpy(); p = np.zeros(len(y))
    for tr, te in M.folds(m.block_2km_merged.to_numpy()):
        p[te] = M.gbm_classifier().fit(X[tr], y[tr]).predict_proba(X[te])[:, 1]
    return float(roc_auc_score(y, p)), p


def benchmark_ladder(m: pd.DataFrame, main_auc: float, p_main: np.ndarray) -> dict:
    y = m.y_lag.to_numpy()
    rows = [{"id": "arithmetic", "name": "No model: every square reaches its severity class's typical 2026 burn index",
             "features": ["nbr_pre", "nbr_post", "severity class"], "auc": float(roc_auc_score(y, _arith_benchmark(m)))}]
    for rid, name, feats in [
        ("severity_only", "Burn severity only", ["dnbr_x1000"]),
        ("nbr_terms", "Burn index before and after the fire only", ["nbr_pre", "nbr_post"]),
        ("no_ratio_terms", "Main model without the ratio's own terms",
         [f for f in C.FEATURES_JASPER if f not in C.RATIO_TERM_FEATURES]),
    ]:
        auc, p = _cv_auc(m, feats)
        rows.append({"id": rid, "name": name, "features": feats, "auc": auc})
    rows.append({"id": "main", "name": "Main model (all 43 factors)", "features": "all", "auc": main_auc})
    return {"rows": rows,
            "note": "The label is built from NBR before (2023), just after (2024) and in 2026; the first two are also predictors."}


def label_in_fold(m: pd.DataFrame, features: list[str]) -> dict:
    """Slow-to-recover cut-offs (bottom 25% within severity class) learned from training folds only."""
    X = m[features].to_numpy(float); g = m.block_2km_merged.to_numpy()
    ratio = m[C.TARGET].to_numpy(); sev = m.severity_class_cfs.to_numpy()
    y_fold = np.zeros(len(m), int); p = np.zeros(len(m))
    for tr, te in M.folds(g):
        cut = pd.Series(ratio[tr]).groupby(sev[tr]).quantile(C.LABEL_SHARE)
        y_tr = (ratio[tr] <= pd.Series(sev[tr]).map(cut).to_numpy()).astype(int)
        y_fold[te] = (ratio[te] <= pd.Series(sev[te]).map(cut).to_numpy()).astype(int)
        p[te] = M.gbm_classifier().fit(X[tr], y_tr).predict_proba(X[te])[:, 1]
    agree = float((y_fold == m.y_lag.to_numpy()).mean())
    return {"auc": float(roc_auc_score(y_fold, p)), "label_agreement_with_published": agree}


def by_severity(m: pd.DataFrame, p: np.ndarray) -> list[dict]:
    out = []
    for s in C.SEVERITY_ORDER[1:]:
        k = (m.severity_class_cfs == s).to_numpy()
        if k.sum() and len(np.unique(m.y_lag[k])) > 1:
            out.append({"severity": s, "cells": int(k.sum()), "auc": float(roc_auc_score(m.y_lag[k], p[k])),
                        "ratio_mean": float(m[C.TARGET][k].mean()), "ratio_sd": float(m[C.TARGET][k].std())})
    return out
