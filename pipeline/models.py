"""Lagging-risk classifier and recovery regressor with spatial block cross-validation."""
from __future__ import annotations

import numpy as np
import pandas as pd
import shap
from joblib import Parallel, delayed
from sklearn.ensemble import (HistGradientBoostingClassifier, HistGradientBoostingRegressor,
                              RandomForestClassifier, RandomForestRegressor)
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import (brier_score_loss, f1_score, mean_squared_error, precision_score,
                             r2_score, recall_score, roc_auc_score, roc_curve)
from sklearn.impute import SimpleImputer
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from . import config as C


# Main models since 2026-12-08: gradient boosting beat the random forest under the same block CV
# (experiments/feature_tests.py). Settings are fixed defaults chosen before tuning; the full
# tuning grid and its results are in experiments/gbm_tuning.py and gbm_tuning.csv. Early stopping
# is off: scikit-learn's automatic early stopping would hold out a random (not spatial) 10% of
# each training fold.
def gbm_classifier() -> HistGradientBoostingClassifier:
    return HistGradientBoostingClassifier(max_iter=500, learning_rate=0.04, max_leaf_nodes=31, min_samples_leaf=40,
                                          l2_regularization=1.0, early_stopping=False, random_state=C.SEED)


def gbm_regressor() -> HistGradientBoostingRegressor:
    return HistGradientBoostingRegressor(max_iter=600, learning_rate=0.04, max_leaf_nodes=31, min_samples_leaf=40,
                                         l2_regularization=1.0, early_stopping=False, random_state=C.SEED)


def rf_classifier() -> RandomForestClassifier:
    # Depth and leaf size are capped so exact TreeSHAP for all 27k cells runs in minutes.
    return RandomForestClassifier(n_estimators=200, min_samples_leaf=20, max_depth=12, max_features="sqrt",
                                  n_jobs=-1, random_state=C.SEED)


def lr_classifier():
    return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(max_iter=3000))


def rf_regressor() -> RandomForestRegressor:
    return RandomForestRegressor(n_estimators=300, min_samples_leaf=5, max_features=0.5,
                                 n_jobs=-1, random_state=C.SEED)


def lin_regressor():
    return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LinearRegression())


def folds(groups: np.ndarray) -> list[tuple[np.ndarray, np.ndarray]]:
    idx = np.zeros(len(groups))
    return list(GroupKFold(n_splits=C.N_FOLDS).split(idx, idx, groups))


def _shap_chunk(ex, X):
    s = ex.shap_values(X, check_additivity=False)
    return s[:, :, 1] if s.ndim == 3 else s


def tree_shap(ex, X: np.ndarray, n_jobs: int = -1) -> np.ndarray:
    """Exact TreeSHAP, split across CPU cores (results are identical to a single call)."""
    chunks = np.array_split(np.arange(len(X)), max(1, min(len(X) // 200, 16)))
    parts = Parallel(n_jobs=n_jobs)(delayed(_shap_chunk)(ex, X[c]) for c in chunks)
    return np.vstack(parts)


def logit_shap_to_prob(s_logit: np.ndarray, b_logit: float, p: np.ndarray) -> np.ndarray:
    """Rescale log-odds SHAP values so each cell's contributions add up to p - baseline probability.

    TreeSHAP is exact in log-odds. This per-cell linear rescaling keeps each contribution's sign
    and relative size and makes them sum exactly to p - sigmoid(baseline log-odds); it is an
    approximation of probability-scale SHAP, not an exact one. The baseline sigmoid(mean
    log-odds) is the model's starting point, which is lower than the average predicted risk.
    """
    total = s_logit.sum(1)
    pb = 1 / (1 + np.exp(-b_logit))
    with np.errstate(divide="ignore", invalid="ignore"):
        f = np.where(np.abs(total) > 1e-6, (p - pb) / total, pb * (1 - pb))
    return s_logit * f[:, None]


def class_metrics(y: np.ndarray, p: np.ndarray, cutoff: float) -> dict:
    flag = (p >= cutoff).astype(int)
    tn = int(((flag == 0) & (y == 0)).sum()); fp = int(((flag == 1) & (y == 0)).sum())
    fn = int(((flag == 0) & (y == 1)).sum()); tp = int(((flag == 1) & (y == 1)).sum())
    # calibration: 10 equal-count bins of predicted probability
    bins = pd.qcut(p, 10, duplicates="drop")
    cal = pd.DataFrame({"p": p, "y": y}).groupby(bins, observed=True).agg(pred=("p", "mean"), obs=("y", "mean"), n=("y", "size"))
    fpr, tpr, _ = roc_curve(y, p)
    lp = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
    rc = LogisticRegression(C=1e6, max_iter=1000).fit(lp[:, None], y)
    keep = np.unique(np.linspace(0, len(fpr) - 1, 60).astype(int))
    return {
        "auc": roc_auc_score(y, p),
        "brier": brier_score_loss(y, p),
        "cutoff": cutoff,
        "flagged_share": flag.mean(),
        "precision": precision_score(y, flag, zero_division=0),
        "recall": recall_score(y, flag),
        "f1": f1_score(y, flag),
        "confusion": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
        "calibration": [{"pred": r.pred, "obs": r.obs, "n": int(r.n)} for r in cal.itertuples()],
        "calibration_slope": float(rc.coef_[0, 0]), "calibration_intercept": float(rc.intercept_[0]),
        "mean_p": float(np.mean(p)), "prevalence": float(np.mean(y)),
        "roc": [{"fpr": float(fpr[i]), "tpr": float(tpr[i])} for i in keep],
    }


def fold_spread(y, p, fl, fn) -> dict:
    vals = [fn(y[te], p[te]) for _, te in fl if len(np.unique(y[te])) > 1]
    return {"min": float(np.min(vals)), "max": float(np.max(vals))}


def run_classifier(m: pd.DataFrame, features: list[str], with_shap: bool = True, with_rf: bool = True,
                   keep_models: bool = False) -> dict:
    X = m[features].to_numpy(float); y = m.y_lag.to_numpy(); g = m.block_2km_merged.to_numpy()
    fl = folds(g)
    P = {k: np.zeros(len(y)) for k in ("main", "rf", "lr")}; fold_id = np.zeros(len(y), int)
    sv = np.zeros((len(y), len(features)), np.float32); base = np.zeros(C.N_FOLDS)
    kept = []
    for k, (tr, te) in enumerate(fl):
        gb = gbm_classifier().fit(X[tr], y[tr])
        if keep_models:
            kept.append((te, gb))
        P["main"][te] = gb.predict_proba(X[te])[:, 1]
        if with_rf:
            P["rf"][te] = rf_classifier().fit(X[tr], y[tr]).predict_proba(X[te])[:, 1]
        P["lr"][te] = lr_classifier().fit(X[tr], y[tr]).predict_proba(X[te])[:, 1]
        fold_id[te] = k
        if with_shap:
            ex = shap.TreeExplainer(gb)
            s_logit = tree_shap(ex, X[te])
            b_logit = float(np.atleast_1d(ex.expected_value)[-1])
            sv[te] = logit_shap_to_prob(s_logit, b_logit, P["main"][te])
            base[k] = 1 / (1 + np.exp(-b_logit))
    # cutoff flags the same share of cells as the label (25% for q25)
    out = {"features": features, "p_main": P["main"], "p_rf": P["rf"], "p_lr": P["lr"], "fold": fold_id, "y": y,
           "fold_models": kept}
    for key in (("main", "rf", "lr") if with_rf else ("main", "lr")):
        p = P[key]
        cut = float(np.quantile(p, 1 - C.LABEL_SHARE))
        out[f"metrics_{key}"] = class_metrics(y, p, cut)
        out[f"metrics_{key}"]["fold_auc"] = fold_spread(y, p, fl, roc_auc_score)
    if with_shap:
        out["shap"] = sv; out["shap_base"] = base; out["shap_base_cell"] = base[fold_id]
    return out


def run_regressor(m: pd.DataFrame, features: list[str], target: str, with_rf: bool = True,
                  keep_models: bool = False) -> dict:
    X = m[features].to_numpy(float); yv = m[target].to_numpy(float); g = m.block_2km_merged.to_numpy()
    fl = folds(g)
    p_gb = np.zeros(len(yv)); p_rf = np.zeros(len(yv)); p_lin = np.zeros(len(yv)); p_mean = np.zeros(len(yv))
    kept = []
    for tr, te in fl:
        gr = gbm_regressor().fit(X[tr], yv[tr])
        p_gb[te] = gr.predict(X[te])
        if keep_models:
            kept.append((te, gr))
        if with_rf:
            p_rf[te] = rf_regressor().fit(X[tr], yv[tr]).predict(X[te])
        p_lin[te] = lin_regressor().fit(X[tr], yv[tr]).predict(X[te])
        p_mean[te] = yv[tr].mean()
    res = {"p_main": p_gb, "p_rf": p_rf, "p_lin": p_lin, "fold_models": kept}
    keys = (("main", p_gb), ("rf", p_rf), ("linear", p_lin), ("mean", p_mean)) if with_rf else \
        (("main", p_gb), ("linear", p_lin), ("mean", p_mean))
    for key, p in keys:
        res[f"metrics_{key}"] = {
            "r2": r2_score(yv, p),
            "rmse": float(np.sqrt(mean_squared_error(yv, p))),
            "fold_r2": fold_spread(yv, p, fl, r2_score) if key != "mean" else None,
        }
    return res


def global_importance(shap_values: np.ndarray, X: np.ndarray, features: list[str]) -> list[dict]:
    imp = np.abs(shap_values).mean(0)
    order = np.argsort(-imp)
    rows = []
    for i in order:
        x = X[:, i]; s = shap_values[:, i]
        r = np.corrcoef(x, s)[0, 1] if np.std(x) > 0 and np.std(s) > 0 else 0.0
        rows.append({"feature": features[i], "label": C.FEATURE_LABELS[features[i]],
                     "mean_abs_shap": float(imp[i]), "direction": float(r)})
    return rows


def full_fit_classifier(m: pd.DataFrame, features: list[str]):
    return gbm_classifier().fit(m[features].to_numpy(float), m.y_lag.to_numpy())


def full_fit_regressor(m: pd.DataFrame, features: list[str], target: str):
    return gbm_regressor().fit(m[features].to_numpy(float), m[target].to_numpy(float))
