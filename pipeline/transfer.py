"""Transferability: train on the 2024 Jasper fire, test on the 2022 Chetamon fire.

Uses only predictors known right after a fire (FEATURES_TRANSFER), because Chetamon has no
matching post-fire climate years. "Two summers later" is 2026 for Jasper and 2024 for
Chetamon (data/transfer_test/README_transfer_test.md).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import r2_score, mean_squared_error, roc_auc_score

from . import config as C
from . import models as M


def run(t: pd.DataFrame) -> dict:
    F = C.FEATURES_TRANSFER
    t = t[t.lagging_q25.notna()].copy()
    for f in F:
        t[f] = t[f].fillna(t.loc[t.fire == "jasper_2024", f].median())
    t["y_lag"] = t.lagging_q25.astype(bool).astype(int)
    J = t[t.fire == "jasper_2024"].reset_index(drop=True)
    K = t[t.fire == "chetamon_2022"].reset_index(drop=True)

    # Jasper skill with the same predictors (block CV) for a fair comparison
    cj = M.run_classifier(J, F, with_shap=False)
    rj = M.run_regressor(J, F, "nbr_recovery_ratio_y2")

    XJ, XK = J[F].to_numpy(float), K[F].to_numpy(float)
    out = {"features": F, "n_jasper": len(J), "n_chetamon": len(K)}
    gb = M.gbm_classifier().fit(XJ, J.y_lag); rf = M.rf_classifier().fit(XJ, J.y_lag); lr = M.lr_classifier().fit(XJ, J.y_lag)
    yk = K.y_lag.to_numpy()
    for key, mdl in (("main", gb), ("rf", rf), ("lr", lr)):
        p = mdl.predict_proba(XK)[:, 1]
        cut = cj[f"metrics_{key}"]["cutoff"]  # Jasper's cutoff, as a manager would use it
        mk = M.class_metrics(yk, p, cut)
        out[f"class_{key}"] = {"jasper_cv": _slim(cj[f"metrics_{key}"]), "chetamon": _slim(mk)}
        if key == "main":
            out["chetamon_p"] = p
    gbr = M.gbm_regressor().fit(XJ, J.nbr_recovery_ratio_y2)
    rfr = M.rf_regressor().fit(XJ, J.nbr_recovery_ratio_y2); lin = M.lin_regressor().fit(XJ, J.nbr_recovery_ratio_y2)
    yr = K.nbr_recovery_ratio_y2.to_numpy()
    for key, mdl in (("main", gbr), ("rf", rfr), ("linear", lin)):
        p = mdl.predict(XK)
        out[f"reg_{key}"] = {"jasper_cv": {"r2": rj[f"metrics_{key}"]["r2"], "rmse": rj[f"metrics_{key}"]["rmse"]},
                             "chetamon": {"r2": float(r2_score(yr, p)), "rmse": float(np.sqrt(mean_squared_error(yr, p)))}}
        if key == "main":
            out["chetamon_ratio_pred"] = p
    out["chetamon_cells"] = K[["cell_id", "lon", "lat", "x_utm", "y_utm", "y_lag", "nbr_recovery_ratio_y2"]]
    return out


def _slim(m: dict) -> dict:
    return {k: m[k] for k in ("auc", "brier", "cutoff", "flagged_share", "precision", "recall", "f1", "confusion")}
