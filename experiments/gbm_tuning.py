"""Gradient boosting: predictor sets and a small tuning grid, same block CV.
Run: python -m experiments.gbm_tuning  (writes experiments/gbm_tuning.csv)"""
import itertools, time
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, HistGradientBoostingClassifier
from sklearn.metrics import r2_score, roc_auc_score
from pipeline import config as C, load
from pipeline.models import folds
from experiments.feature_tests import add_features

d = add_features(load.model_rows(load.load_jasper(), C.FEATURES_JASPER))
base = C.FEATURES_JASPER
site = ["northness", "eastness", "tree_frac_2021", "scanfi2020_lodgepolePine_cc_pct", "scanfi2020_otherConiferous_cc_pct",
        "scanfi2020_broadleaf_cc_pct", "scanfi2020_douglasFir_cc_pct", "scanfi2020_total_closure_pct", "clear_obs_2023", "clear_obs_2024"]
nb = [c for c in d.columns if c.startswith(("nb300_", "nb600_"))]
g = d.block_2km_merged.to_numpy(); F = folds(g)

def cv(feats, cls, lr=0.04, leaves=31, leaf=40, l2=1.0, it=600):
    X = d[feats].to_numpy(float); y = (d.y_lag if cls else d[C.TARGET]).to_numpy(float); p = np.zeros(len(y))
    for tr, te in F:
        M = HistGradientBoostingClassifier if cls else HistGradientBoostingRegressor
        m = M(max_iter=it, learning_rate=lr, max_leaf_nodes=leaves, min_samples_leaf=leaf, l2_regularization=l2, random_state=C.SEED)
        m.fit(X[tr], y[tr]); p[te] = m.predict_proba(X[te])[:, 1] if cls else m.predict(X[te])
    return roc_auc_score(y, p) if cls else r2_score(y, p)

rows = []
for name, feats in [("A current", base), ("B +site", base + site), ("D +site+nb", base + site + nb)]:
    rows.append({"set": name, "params": "default", "r2": cv(feats, False), "auc": cv(feats, True)}); print(rows[-1], flush=True)
best = None
for lr, leaves, leaf in itertools.product([0.03, 0.06], [15, 31, 63], [20, 60]):
    r2 = cv(base + site, False, lr=lr, leaves=leaves, leaf=leaf, it=int(24 / lr))
    rows.append({"set": "B +site", "params": f"lr={lr},leaves={leaves},leaf={leaf}", "r2": r2, "auc": None}); print(rows[-1], flush=True)
pd.DataFrame(rows).round(4).to_csv("experiments/gbm_tuning.csv", index=False)
