"""Which changes raise the models' block-CV scores without leaking the answer?

Each candidate is scored with the same 10-fold spatial block cross-validation as the
pipeline. Run: python -m experiments.feature_tests  (writes experiments/feature_tests.csv)
"""
from __future__ import annotations

import sys
import time

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
from sklearn.ensemble import HistGradientBoostingRegressor, HistGradientBoostingClassifier, RandomForestClassifier, RandomForestRegressor
from sklearn.metrics import r2_score, roc_auc_score

from pipeline import config as C, load
from pipeline.models import folds


def neighbourhood(d: pd.DataFrame, radius: float, cols: list[str]) -> pd.DataFrame:
    """Mean of predictor columns over burned forest cells within `radius` m (cell itself excluded)."""
    xy = d[["x_utm", "y_utm"]].to_numpy(float)
    tree = cKDTree(xy)
    nb = tree.query_ball_point(xy, r=radius)
    out = {}
    vals = {c: d[c].to_numpy(float) for c in cols}
    hi = d.severity_class_cfs.isin(["High", "Extreme"]).to_numpy(float)
    for c in cols + ["_hi"]:
        v = hi if c == "_hi" else vals[c]
        out[f"nb{int(radius)}_{c.strip('_')}"] = np.array([np.nanmean(v[[j for j in n if j != i]]) if len(n) > 1 else np.nan
                                                          for i, n in enumerate(nb)])
    out[f"nb{int(radius)}_count"] = np.array([len(n) - 1 for n in nb], float)
    return pd.DataFrame(out, index=d.index)


def add_features(d: pd.DataFrame) -> pd.DataFrame:
    d = d.copy()
    a = np.deg2rad(d.aspect_deg.fillna(0))
    flat = d.aspect_deg.isna()
    d["northness"] = np.where(flat, 0, np.cos(a)); d["eastness"] = np.where(flat, 0, np.sin(a))
    nb_cols = ["dnbr_x1000", "ndvi_post", "nbr_post", "ndvi_pre", "seed_source_dist_m"]
    for r in (300, 600):
        d = d.join(neighbourhood(d, r, nb_cols))
    for r in (300, 600):
        d[f"nb{r}_dnbr_contrast"] = d.dnbr_x1000 - d[f"nb{r}_dnbr_x1000"]
    return d


def cv_reg(d, feats, target, model="rf", mask=None):
    m = d if mask is None else d[mask]
    X = m[feats].to_numpy(float); y = m[target].to_numpy(float); g = m.block_2km_merged.to_numpy()
    p = np.zeros(len(y))
    for tr, te in folds(g):
        if model == "rf":
            mdl = RandomForestRegressor(n_estimators=200, min_samples_leaf=5, max_features=0.5, n_jobs=-1, random_state=C.SEED)
            X_ = np.nan_to_num(X, nan=-9999)
        else:
            mdl = HistGradientBoostingRegressor(max_iter=600, learning_rate=0.04, max_leaf_nodes=31, min_samples_leaf=40,
                                                l2_regularization=1.0, random_state=C.SEED); X_ = X
        p[te] = mdl.fit(X_[tr], y[tr]).predict(X_[te])
    return r2_score(y, p)


def cv_cls(d, feats, model="rf"):
    X = d[feats].to_numpy(float); y = d.y_lag.to_numpy(); g = d.block_2km_merged.to_numpy()
    p = np.zeros(len(y))
    for tr, te in folds(g):
        if model == "rf":
            mdl = RandomForestClassifier(n_estimators=200, min_samples_leaf=20, max_depth=12, max_features="sqrt", n_jobs=-1, random_state=C.SEED)
            X_ = np.nan_to_num(X, nan=-9999)
        else:
            mdl = HistGradientBoostingClassifier(max_iter=500, learning_rate=0.04, max_leaf_nodes=31, min_samples_leaf=40,
                                                 l2_regularization=1.0, random_state=C.SEED); X_ = X
        p[te] = mdl.fit(X_[tr], y[tr]).predict_proba(X_[te])[:, 1]
    return roc_auc_score(y, p)


def main():
    t0 = time.time()
    d = load.model_rows(load.load_jasper(), C.FEATURES_JASPER)
    d = add_features(d)
    base = C.FEATURES_JASPER
    extra_site = ["northness", "eastness", "tree_frac_2021", "scanfi2020_lodgepolePine_cc_pct",
                  "scanfi2020_otherConiferous_cc_pct", "scanfi2020_broadleaf_cc_pct", "scanfi2020_douglasFir_cc_pct",
                  "scanfi2020_total_closure_pct", "clear_obs_2023", "clear_obs_2024"]
    nb = [c for c in d.columns if c.startswith(("nb300_", "nb600_"))]
    assert not any("2025" in c or "2026" in c or "ratio" in c for c in base + extra_site + nb if not c.startswith("gs_cmi_anom")), "outcome-year column in predictors"
    one_summer = ["ndvi_2025", "nbr_2025"]
    T = C.TARGET
    rows = []

    def rec(name, kind, score, note=""):
        rows.append({"candidate": name, "model": kind, "score": round(score, 4), "note": note})
        print(f"[{time.time() - t0:5.0f}s] {kind:14s} {score:.4f}  {name}", flush=True)

    print("neighbourhood columns:", nb, flush=True)
    rec("A. current predictors", "RF R2", 0.6095, "from the first run")
    rec("B. + aspect, species cover, data quality", "RF R2", cv_reg(d, base + extra_site, T))
    rec("C. + neighbourhood context (300/600 m)", "RF R2", cv_reg(d, base + nb, T))
    rec("D. B + C", "RF R2", cv_reg(d, base + extra_site + nb, T))
    rec("E. D, gradient boosting", "GBM R2", cv_reg(d, base + extra_site + nb, T, model="gbm"))
    ok = (d.nbr_2023 - d.nbr_2024) >= 0.2
    rec("F. D, cells with NBR drop >= 0.2 only", "RF R2", cv_reg(d, base + extra_site + nb, T, mask=ok),
        f"drops {int((~ok).sum())} cells whose ratio is unstable")
    rec("G. D + first-summer (2025) NDVI/NBR", "RF R2", cv_reg(d, base + extra_site + nb + one_summer, T),
        "changes the question: needs one summer of regrowth")
    rec("A. current predictors", "RF AUC", cv_cls(d, base))
    rec("D. + site, quality, neighbourhood", "RF AUC", cv_cls(d, base + extra_site + nb))
    rec("E. D, gradient boosting", "GBM AUC", cv_cls(d, base + extra_site + nb, model="gbm"))
    rec("G. D + first-summer (2025) NDVI/NBR", "RF AUC", cv_cls(d, base + extra_site + nb + one_summer),
        "changes the question: needs one summer of regrowth")
    pd.DataFrame(rows).to_csv("experiments/feature_tests.csv", index=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
