"""Transferability: train on the 2024 Jasper fire, test on the 2022 Chetamon fire.

Uses only predictors known right after a fire (FEATURES_TRANSFER), because Chetamon has no
matching post-fire climate years.

Main test (stage-matched): both fires are described the same way. Jasper's "just after" image
is its first post-fire composite (Aug-Sep 2024) and its severity is the initial assessment, so
for Chetamon we use its October 2022 image and initial dNBR, and its recovery ratio runs from
that image to its second summer (2024), as Jasper's runs from 2024 to its second summer (2026).
Severity classes use the same dNBR thresholds as Jasper's CFS classes. Chetamon cells without
the October 2022 image are left out.

Also reported: the first published version (Chetamon described from summer 2023 with the
extended dNBR, data/transfer_test/README_transfer_test.md), and a recalibrated version in which
the probabilities are adjusted on half of Chetamon's blocks and scored on the other half.
Recalibration can fix the probabilities (Brier score) but not the ranking (AUC).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, mean_squared_error, r2_score, roc_auc_score

from . import config as C
from . import evaluation as EV
from . import models as M

# Key & Benson dNBR x1000 thresholds, the same ones behind Jasper's CFS classes
SEV_BREAKS = [-np.inf, 100, 270, 440, 660, np.inf]
SEV_NAMES = ["Unburned or unchanged", "Low", "Moderate", "High", "Extreme"]


def chetamon_stage_matched(c: pd.DataFrame) -> pd.DataFrame:
    k = c[c.dnbr_initial_x1000.notna() & c.nbr_post2022ia.notna()].copy()
    k["dnbr_x1000"] = k.dnbr_initial_x1000
    k["ndvi_pre"], k["nbr_pre"] = k.ndvi_pre2022, k.nbr_pre2022
    k["ndvi_post"], k["nbr_post"] = k.ndvi_post2022ia, k.nbr_post2022ia
    k["sev"] = pd.cut(k.dnbr_x1000, SEV_BREAKS, labels=SEV_NAMES).astype(str)
    k = k[k.sev != "Unburned or unchanged"].copy()
    k["ratio"] = (k.nbr_2024 - k.nbr_post) / (k.nbr_pre - k.nbr_post)
    cut = k.groupby("sev").ratio.transform(lambda v: v.quantile(C.LABEL_SHARE))
    k["y_lag"] = (k.ratio <= cut).astype(int)
    return k.reset_index(drop=True)


def _recalibrated_brier(y, p, blocks) -> dict:
    """Platt scaling fitted on one half of the blocks and scored on the other, both ways."""
    ub = np.unique(blocks); half = set(ub[::2])
    a = np.array([b in half for b in blocks])
    lp = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))[:, None]
    q = np.zeros(len(p))
    for fit, test in ((a, ~a), (~a, a)):
        q[test] = LogisticRegression().fit(lp[fit], y[fit]).predict_proba(lp[test])[:, 1]
    return {"brier": float(brier_score_loss(y, q)), "auc": float(roc_auc_score(y, q))}


def _score(y, p, cut, blocks) -> dict:
    mk = M.class_metrics(y, p, cut)
    out = _slim(mk)
    out["brier_constant"] = float(brier_score_loss(y, np.full(len(y), y.mean())))
    out["recalibrated"] = _recalibrated_brier(y, p, blocks)
    out["auc_ci"] = EV.block_bootstrap(blocks, {"auc": lambda i: roc_auc_score(y[i], p[i])})["auc"]
    out["blocks"] = int(len(np.unique(blocks)))
    return out


def run(t: pd.DataFrame, c: pd.DataFrame) -> dict:
    F = C.FEATURES_TRANSFER
    t = t[t.lagging_q25.notna()].copy()
    t["y_lag"] = t.lagging_q25.astype(bool).astype(int)
    J = t[t.fire == "jasper_2024"].reset_index(drop=True)
    K0 = t[t.fire == "chetamon_2022"].reset_index(drop=True)
    K = chetamon_stage_matched(c)

    cj = M.run_classifier(J, F, with_shap=False)
    rj = M.run_regressor(J, F, "nbr_recovery_ratio_y2")
    XJ = J[F].to_numpy(float)
    out = {"features": F, "n_jasper": len(J), "n_chetamon": len(K), "n_chetamon_first_version": len(K0)}
    gb = M.gbm_classifier().fit(XJ, J.y_lag); rf = M.rf_classifier().fit(XJ, J.y_lag); lr = M.lr_classifier().fit(XJ, J.y_lag)
    for key, mdl in (("main", gb), ("rf", rf), ("lr", lr)):
        cut = cj[f"metrics_{key}"]["cutoff"]  # Jasper's cutoff, as a manager would use it
        p = mdl.predict_proba(K[F].to_numpy(float))[:, 1]
        res = {"jasper_cv": _slim(cj[f"metrics_{key}"]),
               "chetamon": _score(K.y_lag.to_numpy(), p, cut, K.block_2km_merged.to_numpy())}
        p0 = mdl.predict_proba(K0[F].to_numpy(float))[:, 1]
        res["chetamon_first_version"] = _slim(M.class_metrics(K0.y_lag.to_numpy(), p0, cut))
        out[f"class_{key}"] = res
        if key == "main":
            out["chetamon_p"] = p
    gbr = M.gbm_regressor().fit(XJ, J.nbr_recovery_ratio_y2)
    rfr = M.rf_regressor().fit(XJ, J.nbr_recovery_ratio_y2); lin = M.lin_regressor().fit(XJ, J.nbr_recovery_ratio_y2)
    yr = K.ratio.to_numpy()
    for key, mdl in (("main", gbr), ("rf", rfr), ("linear", lin)):
        p = mdl.predict(K[F].to_numpy(float))
        p0 = mdl.predict(K0[F].to_numpy(float))
        out[f"reg_{key}"] = {"jasper_cv": {"r2": rj[f"metrics_{key}"]["r2"], "rmse": rj[f"metrics_{key}"]["rmse"]},
                             "chetamon": {"r2": float(r2_score(yr, p)), "rmse": float(np.sqrt(mean_squared_error(yr, p)))},
                             "chetamon_first_version": {"r2": float(r2_score(K0.nbr_recovery_ratio_y2, p0))}}
        if key == "main":
            out["chetamon_ratio_pred"] = p
    out["median_ndvi_post"] = {"jasper": float(J.ndvi_post.median()), "chetamon": float(K.ndvi_post.median()),
                               "chetamon_first_version": float(K0.ndvi_post.median())}
    out["chetamon_cells"] = K.rename(columns={"ratio": "nbr_recovery_ratio_y2"})[
        ["cell_id", "lon", "lat", "x_utm", "y_utm", "y_lag", "nbr_recovery_ratio_y2"]]
    return out


def _slim(m: dict) -> dict:
    return {k: m[k] for k in ("auc", "brier", "cutoff", "flagged_share", "precision", "recall", "f1", "confusion")}
