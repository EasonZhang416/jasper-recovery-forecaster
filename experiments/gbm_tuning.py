"""Gradient boosting: predictor sets and a small tuning grid, same block CV.

The pipeline's settings (learning rate 0.04, 31 leaves, 40 per leaf) were fixed before this grid.
Scores here use the same folds that are reported, so picking the best grid point would overstate
skill; the grid is reported, not used to choose. Run: python -m experiments.gbm_tuning
(writes experiments/gbm_tuning.csv; about 30 minutes on 4 cores)."""
import itertools
import numpy as np, pandas as pd
from sklearn.metrics import r2_score, roc_auc_score
from pipeline import config as C, load
from pipeline.models import folds, gbm_classifier, gbm_regressor
from experiments.feature_tests import add_features

d = add_features(load.model_rows(load.load_jasper(), C.FEATURES_JASPER))
base = list(C.FEATURES_FIRST_VERSION)
site = ["northness", "eastness", "tree_frac_2021", "scanfi2020_lodgepolePine_cc_pct", "scanfi2020_otherConiferous_cc_pct",
        "scanfi2020_broadleaf_cc_pct", "scanfi2020_douglasFir_cc_pct", "scanfi2020_total_closure_pct", "clear_obs_2023", "clear_obs_2024"]
nb = list(C.FEATURES_NB)
assert base + site + nb == C.FEATURES_JASPER, "candidate D must equal the pipeline's predictor list"
g = d.block_2km_merged.to_numpy(); F = folds(g)

def cv(feats, cls, **grid):
    """Block-CV score. With no grid arguments this is exactly the production estimator
    (pipeline/models.py: classifier 500 iterations, regressor 600); grid points override
    only the parameters they name (2026-12-10: the old default used 600 for both)."""
    X = d[feats].to_numpy(float); y = (d.y_lag if cls else d[C.TARGET]).to_numpy(float); p = np.zeros(len(y))
    names = {"lr": "learning_rate", "leaves": "max_leaf_nodes", "leaf": "min_samples_leaf", "l2": "l2_regularization", "it": "max_iter"}
    for tr, te in F:
        m = (gbm_classifier() if cls else gbm_regressor()).set_params(**{names[k]: v for k, v in grid.items()})
        m.fit(X[tr], y[tr]); p[te] = m.predict_proba(X[te])[:, 1] if cls else m.predict(X[te])
    return roc_auc_score(y, p) if cls else r2_score(y, p)

rows = []
for name, feats in [("A current", base), ("B +site", base + site), ("D +site+nb", base + site + nb)]:
    rows.append({"set": name, "params": "default", "r2": cv(feats, False), "auc": cv(feats, True)}); print(rows[-1], flush=True)
best = None
for lr, leaves, leaf in itertools.product([0.03, 0.06], [15, 31, 63], [20, 60]):
    feats = base + site + nb
    r2 = cv(feats, False, lr=lr, leaves=leaves, leaf=leaf, it=int(24 / lr))
    auc = cv(feats, True, lr=lr, leaves=leaves, leaf=leaf, it=int(20 / lr))
    rows.append({"set": "D +site+nb", "params": f"lr={lr},leaves={leaves},leaf={leaf}", "r2": r2, "auc": auc}); print(rows[-1], flush=True)
pd.DataFrame(rows).round(4).to_csv("experiments/gbm_tuning.csv", index=False)
