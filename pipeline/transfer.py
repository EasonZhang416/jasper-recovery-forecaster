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

from . import cohorts


def chetamon_stage_matched(c: pd.DataFrame, qa: bool = False, seed: str = "initial") -> tuple[pd.DataFrame, dict]:
    """Initial-assessment cohort (pipeline/cohorts.py), labelled where a 2024 outcome exists."""
    k, log = cohorts.chetamon_initial(c, qa=qa, seed=seed)
    k = k[k.sev != "Unburned or unchanged"]
    return cohorts.label_y2(k), log


def _released_rows(c: pd.DataFrame) -> pd.DataFrame:
    """The 2026-12-09 release's stage-matched rows: package forest table, initial dNBR, extended seed."""
    k = c[c.in_package_forest_table & c.dnbr_initial_x1000.notna() & c.nbr_post2022ia.notna()].copy()
    k["dnbr_x1000"] = k.dnbr_initial_x1000
    k["ndvi_pre"], k["nbr_pre"] = k.ndvi_pre2022, k.nbr_pre2022
    k["ndvi_post"], k["nbr_post"] = k.ndvi_post2022ia, k.nbr_post2022ia
    k["sev"] = pd.cut(k.dnbr_x1000, cohorts.SEV_BREAKS, labels=cohorts.SEV_NAMES).astype(str)
    k = k[k.sev != "Unburned or unchanged"].copy()
    k["seed_source_dist_m"] = k.seed_source_dist_extended_m
    k["heat_load_index"] = k.heat_load_index_legacy
    k["has_outcome"] = True
    return cohorts.label_y2(k)


THRESHOLD_ORIGIN = ("out-of-fold development cutoff: the 75th percentile of Jasper's 10-fold spatial "
                    "block-CV probabilities for this model (25% flagged in development)")


# Round 4 (task 4): the headline TRANSFER-C22 model and controlled rows C/D are the same fit
# (same rows, features, hyper-parameters and seed), so they share ONE model and threshold ID.
TRANSFER_MAIN_MODEL_ID = "TRANSFER-C22:gbm-10-transfer-factors-corrected-heat"
TRANSFER_MAIN_THRESHOLD_ID = "jasper_oof_cutoff_main"


def declared_threshold(name: str, value: float, model: str, model_id: str | None = None, aliases: list | None = None) -> dict:
    out = {"name": name, "value": float(value), "origin": THRESHOLD_ORIGIN, "model": model}
    if model_id:
        out["model_id"] = model_id
    if aliases:
        out["aliases"] = aliases
    return out


def _budget_metrics(y, p, thr: dict, share=C.LABEL_SHARE) -> dict:
    cut = thr["value"]
    flag = p >= cut
    top = np.argsort(-p, kind="stable")[: int(round(share * len(p)))]
    tp = int((flag & (y == 1)).sum()); fp = int((flag & (y == 0)).sum())
    fn = int((~flag & (y == 1)).sum()); tn = int((~flag & (y == 0)).sum())
    return {"cells": int(len(y)), "positives": int(y.sum()), "prevalence": float(y.mean()), "auc": float(roc_auc_score(y, p)),
            "brier": float(brier_score_loss(y, p)), "brier_constant": float(brier_score_loss(y, np.full(len(y), y.mean()))),
            "threshold": thr, "flagged_share": float(flag.mean()),
            "precision": float(y[flag].mean()) if flag.any() else None,
            "recall": float(y[flag].sum() / max(1, y.sum())),
            "confusion": {"tn": tn, "fp": fp, "fn": fn, "tp": tp, "threshold": thr["name"], "threshold_value": thr["value"]},
            "precision_at_25pct_budget": float(y[top].mean()), "recall_at_25pct_budget": float(y[top].sum() / max(1, y.sum())),
            "budget_ranking": "top 25% of cells by probability (rank-based; independent of the threshold)"}


def controlled_comparison(t: pd.DataFrame, c: pd.DataFrame) -> dict:
    """Ticket 3 / round 3 WP2: one change at a time, one declared threshold per Jasper fit.

    Rows A and B share one Jasper fit (legacy heat load); rows C and D share the corrected fit,
    which is the same fit TRANSFER-C22's headline uses, so row C reproduces the headline exactly.
    Every row's flags use the fit's out-of-fold development cutoff. The in-sample cutoff the
    2026-12-10 release used here (which flagged 63.80% of row C against 65.13% in the headline)
    is printed as a named diagnostic only. Row D keeps row C's label cut-offs (fixed endpoint);
    the re-quantiled version is a separately named sensitivity row."""
    F = C.FEATURES_TRANSFER
    J = t[(t.fire == "jasper_2024") & t.lagging_q25.notna()].copy().reset_index(drop=True)
    J["y_lag"] = J.lagging_q25.astype(bool).astype(int)
    yj = J.y_lag.to_numpy()
    JL = J.assign(heat_load_index=J.heat_load_index_legacy)
    fits = {}
    for key, frame in (("legacy_heat", JL), ("corrected_heat", J)):
        X = frame[F].to_numpy(float)
        clf = M.gbm_classifier().fit(X, yj)
        reg = M.gbm_regressor().fit(X, frame.nbr_recovery_ratio_y2.to_numpy(float))
        oof = M.run_classifier(frame, F, with_shap=False, with_rf=False)["metrics_main"]["cutoff"]
        insample = float(np.quantile(clf.predict_proba(X)[:, 1], 1 - C.LABEL_SHARE))
        fits[key] = {"clf": clf, "reg": reg,
                     "threshold": (declared_threshold(TRANSFER_MAIN_THRESHOLD_ID, oof, f"GBM on {len(F)} transfer factors, corrected heat",
                                                      TRANSFER_MAIN_MODEL_ID, ["jasper_oof_cutoff_corrected_heat"]) if key == "corrected_heat" else
                                   declared_threshold(f"jasper_oof_cutoff_{key}", oof, f"GBM on {len(F)} transfer factors, {key.replace('_', ' ')}",
                                                      "TRANSFER-C22-CONTROLLED:gbm-10-transfer-factors-legacy-heat")),
                     "diagnostic_in_sample_cutoff": insample}
    A = _released_rows(c)
    B = A.copy(); B["seed_source_dist_m"] = B.seed_source_dist_initial_m
    Cc, logc = chetamon_stage_matched(c)
    cut_c = Cc.attrs["label_cutoffs"]
    Dq0, logd = cohorts.chetamon_initial(c, qa=True)
    Dq0 = Dq0[Dq0.sev != "Unburned or unchanged"]
    Dfix = cohorts.label_y2(Dq0, cutoffs=cut_c)
    Dre = cohorts.label_y2(Dq0)
    switched = int((Dfix.set_index("cell_id").y_lag != Dre.set_index("cell_id").y_lag.reindex(Dfix.cell_id)).sum())
    rows = []
    for rid, name, K, fk in [
        ("A_released", "Released cohort and features (extended seed distance, legacy heat load)", A, "legacy_heat"),
        ("B_seed_only", "Same rows, only seed distance corrected to the initial assessment", B, "legacy_heat"),
        ("C_initial_cohort", "Initial cohort (burn mask applied first), initial seed, corrected heat load (Jasper refit)", Cc, "corrected_heat"),
        ("D_initial_qa", "C restricted to >= 20 of 25 valid NDVI and NBR pixels in the October 2022 image; labels keep C's cut-offs", Dfix, "corrected_heat"),
        ("D_sensitivity_recomputed_cutoffs", "Sensitivity: D with label cut-offs re-estimated on the retained rows (endpoint changes)", Dre, "corrected_heat")]:
        f = fits[fk]
        X = K[F].to_numpy(float); y = K.y_lag.to_numpy()
        p = f["clf"].predict_proba(X)[:, 1]
        r = f["reg"].predict(X)
        row = {"id": rid, "name": name, "jasper_fit": fk, **_budget_metrics(y, p, f["threshold"]),
               "ratio_r2": float(r2_score(K.ratio, r)), "blocks": int(K.block_2km_merged.nunique()),
               "seed_changed_vs_A": int((K.seed_source_dist_initial_m != K.seed_source_dist_extended_m).sum()) if rid == "B_seed_only" else None,
               "flagged_share_at_diagnostic_in_sample_cutoff": float((p >= f["diagnostic_in_sample_cutoff"]).mean())}
        if rid.startswith("D"):
            row["labels_switched_vs_fixed_endpoint"] = switched if rid == "D_sensitivity_recomputed_cutoffs" else 0
        rows.append(row)
        if rid == "C_initial_cohort":
            row["flagged_cell_ids_sha256"] = _ids_hash(K.cell_id.to_numpy()[p >= f["threshold"]["value"]])
    return {"rows": rows, "cohort_log": logc, "cohort_log_qa": logd,
            "label_cutoffs_row_C": cut_c,
            "thresholds": {k: v["threshold"] | {"diagnostic_in_sample_cutoff": v["diagnostic_in_sample_cutoff"]} for k, v in fits.items()},
            "note": "A and B use one Jasper fit with the package heat load, so B differs from A only in seed distance. "
                    "C and D use the corrected fit, identical to the headline transfer model. Each fit's flags use its own "
                    "out-of-fold development cutoff; the in-sample cutoff is a diagnostic. D keeps C's endpoint; the "
                    "recomputed-cutoff row is a sensitivity. Counts and scores belong to their own row."}


def _ids_hash(ids) -> str:
    import hashlib
    return hashlib.sha256(",".join(str(int(i)) for i in sorted(ids)).encode()).hexdigest()


def _recalibrated_brier(y, p, blocks) -> dict:
    """Platt scaling fitted on one half of the blocks and scored on the other, both ways."""
    ub = np.unique(blocks); half = set(ub[::2])
    a = np.array([b in half for b in blocks])
    lp = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))[:, None]
    q = np.zeros(len(p))
    for fit, test in ((a, ~a), (~a, a)):
        q[test] = LogisticRegression().fit(lp[fit], y[fit]).predict_proba(lp[test])[:, 1]
    return {"brier": float(brier_score_loss(y, q)), "auc": float(roc_auc_score(y, q))}


def _score(y, p, thr: dict, blocks) -> dict:
    mk = M.class_metrics(y, p, thr["value"])
    out = _slim(mk, thr)
    out["brier_constant"] = float(brier_score_loss(y, np.full(len(y), y.mean())))
    out["prevalence"] = float(y.mean())
    out["auc_ci"] = EV.block_bootstrap(blocks, {"auc": lambda i: roc_auc_score(y[i], p[i])})["auc"]
    out["blocks"] = int(len(np.unique(blocks)))
    return out


def run(t: pd.DataFrame, c: pd.DataFrame) -> dict:
    F = C.FEATURES_TRANSFER
    t = t[t.lagging_q25.notna()].copy()
    t["y_lag"] = t.lagging_q25.astype(bool).astype(int)
    J = t[t.fire == "jasper_2024"].reset_index(drop=True)
    K0 = t[t.fire == "chetamon_2022"].reset_index(drop=True)
    K, klog = chetamon_stage_matched(c)

    cj = M.run_classifier(J, F, with_shap=False)
    rj = M.run_regressor(J, F, "nbr_recovery_ratio_y2")
    XJ = J[F].to_numpy(float)
    out = {"features": F, "n_jasper": len(J), "n_chetamon": len(K), "n_chetamon_first_version": len(K0),
           "experiment": "TRANSFER-C22", "cohort_log": klog, "exclusion_cascade": cohorts.exclusion_cascade(c),
           "seed_parent": klog["seed_parent"]}
    gb = M.gbm_classifier().fit(XJ, J.y_lag); rf = M.rf_classifier().fit(XJ, J.y_lag); lr = M.lr_classifier().fit(XJ, J.y_lag)
    for key, mdl in (("main", gb), ("rf", rf), ("lr", lr)):
        # One declared Jasper threshold per model: its out-of-fold development cutoff
        thr = declared_threshold(f"jasper_oof_cutoff_{key}", cj[f"metrics_{key}"]["cutoff"], f"{key} on {len(F)} transfer factors",
                                 TRANSFER_MAIN_MODEL_ID if key == "main" else f"TRANSFER-C22:{key}-10-transfer-factors-corrected-heat",
                                 ["jasper_oof_cutoff_corrected_heat"] if key == "main" else None)
        p = mdl.predict_proba(K[F].to_numpy(float))[:, 1]
        res = {"threshold": thr, "jasper_cv": _slim(cj[f"metrics_{key}"], thr),
               "chetamon": _score(K.y_lag.to_numpy(), p, thr, K.block_2km_merged.to_numpy())}
        p0 = mdl.predict_proba(K0[F].to_numpy(float))[:, 1]
        res["chetamon_first_version"] = _slim(M.class_metrics(K0.y_lag.to_numpy(), p0, thr["value"]), thr)
        out[f"class_{key}"] = res
        if key == "main":
            out["chetamon_p"] = p
            out["chetamon_flag"] = (p >= thr["value"]).astype(int)
            out["chetamon_flagged_ids_sha256"] = _ids_hash(K.cell_id.to_numpy()[p >= thr["value"]])
            out["adaptation_experiment"] = {
                "experiment": "ADAPT-C22",
                "name": "Labelled-data adaptation: Platt recalibration on half of Chetamon's blocks, scored on the other half (both ways)",
                "uses_chetamon_labels": True, "not_zero_shot": True,
                **_recalibrated_brier(K.y_lag.to_numpy(), p, K.block_2km_merged.to_numpy()),
                "brier_zero_shot": float(brier_score_loss(K.y_lag, p)),
                "brier_constant": float(brier_score_loss(K.y_lag, np.full(len(K), K.y_lag.mean())))}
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
    out["label_cutoffs"] = K.attrs["label_cutoffs"]
    out["chetamon_cells"] = K.rename(columns={"ratio": "nbr_recovery_ratio_y2"})[
        ["cell_id", "lon", "lat", "x_utm", "y_utm", "y_lag", "nbr_recovery_ratio_y2"]]
    return out


def _slim(m: dict, thr: dict | None = None) -> dict:
    out = {k: m[k] for k in ("auc", "brier", "cutoff", "flagged_share", "precision", "recall", "f1", "confusion")}
    if thr is not None:
        out["threshold"] = thr["name"]
        out["confusion"] = dict(out["confusion"]) | {"threshold": thr["name"], "threshold_value": thr["value"]}
    return out
