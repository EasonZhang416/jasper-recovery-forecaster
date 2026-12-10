"""Challenge the science (round 3, work package 6): python -m experiments.challengers [OUTDIR]

One results table on identical rows and identical spatial folds, plus the checks that could
falsify the proposed explanation. Writes OUTDIR/challengers.json (default
experiments/results/) and challengers_table.csv, folds.csv. About 15 minutes on 4 cores.

Endpoints (all on the 27,456 labelled Jasper cells):
  ratio_q25      historical label: bottom 25% of the 2026 NBR recovery ratio within severity
                 (kept for comparability; within-fire retrospective percentile endpoint)
  abs_nbr_q25    bottom 25% of absolute 2026 NBR within severity
  deficit_q75    top 25% of the 2026 control-adjusted NDVI deficit within severity
Methods (same folds; preprocessing inside folds; no tuning, so the CV score is the outer score):
  arithmetic (published rule), arithmetic (rank within class, estimated training ratios),
  severity only, pre/post only, geography only (coordinates), terrain/stand only, logistic (all
  factors), boosted (all factors), boosted without the severity/ratio family.
Metrics: AUC, average precision, Brier and constant Brier, calibration slope/intercept, false
positives, recall/precision at frozen budgets (top 10% and 25%), and paired block-bootstrap
AUC differences against boosted (1,000 draws over the 91 blocks).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline import config as C  # noqa: E402
from pipeline import evaluation as EV  # noqa: E402
from pipeline import load  # noqa: E402
from pipeline import models as M  # noqa: E402

SEV_RATIO_FAMILY = sorted(set(C.RATIO_TERM_FEATURES) | {"ndvi_post", "nb300_ndvi_post", "nb600_ndvi_post", "nb300_hi", "nb600_hi"})
TERRAIN_STAND = ["heat_load_index", "topographic_wetness_index", "slope_deg", "elevation_m", "northness", "eastness",
                 "seed_source_dist_m", "scanfi2020_pine_share", "scanfi2020_age_years", "scanfi2020_biomass_t_ha",
                 "scanfi2020_height_m", "tree_frac_2021", "scanfi2020_lodgepolePine_cc_pct", "scanfi2020_otherConiferous_cc_pct",
                 "scanfi2020_broadleaf_cc_pct", "scanfi2020_douglasFir_cc_pct", "scanfi2020_total_closure_pct"]
N_BOOT = 1000


def endpoints(m: pd.DataFrame) -> dict:
    s = m.severity_class_cfs
    return {"ratio_q25": m.y_lag.to_numpy(),
            "abs_nbr_q25": (m.nbr_2026 <= m.groupby("severity_class_cfs").nbr_2026.transform("quantile", q=.25)).astype(int).to_numpy(),
            "deficit_q75": (m.deficit_2026_adj >= m.deficit_2026_adj.groupby(s).transform("quantile", q=.75)).astype(int).to_numpy()}


def cv_predict(m, feats, y, kind="gbm"):
    X = m[feats].to_numpy(float); g = m.block_2km_merged.to_numpy(); p = np.zeros(len(m))
    for tr, te in M.folds(g):
        mdl = M.gbm_classifier() if kind == "gbm" else M.lr_classifier()
        p[te] = mdl.fit(X[tr], y[tr]).predict_proba(X[te])[:, 1]
    return p


def calib(y, p):
    lp = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
    r = LogisticRegression(C=1e6, max_iter=1000).fit(lp[:, None], y)
    return float(r.coef_[0, 0]), float(r.intercept_[0])


def metrics(y, p, is_prob=True):
    out = {"auc": float(roc_auc_score(y, p)), "average_precision": float(average_precision_score(y, p)), "prevalence": float(y.mean())}
    if is_prob:
        out |= {"brier": float(brier_score_loss(y, p)), "brier_constant": float(brier_score_loss(y, np.full(len(y), y.mean())))}
        out["calibration_slope"], out["calibration_intercept"] = calib(y, p)
    order = np.argsort(-p, kind="stable")
    for b in (0.10, 0.25):
        k = int(round(b * len(y))); top = order[:k]
        out[f"precision_top{int(b * 100)}"] = float(y[top].mean())
        out[f"recall_top{int(b * 100)}"] = float(y[top].sum() / y.sum())
        out[f"false_positives_top{int(b * 100)}"] = int(k - y[top].sum())
    return out


def paired_auc(y, pa, pb, g, n=N_BOOT, seed=C.SEED):
    blocks = [np.flatnonzero(g == u) for u in np.unique(g)]
    rng = np.random.default_rng(seed); d = []
    for _ in range(n):
        i = np.concatenate([blocks[j] for j in rng.integers(0, len(blocks), len(blocks))])
        if len(np.unique(y[i])) > 1:
            d.append(roc_auc_score(y[i], pa[i]) - roc_auc_score(y[i], pb[i]))
    return {"difference": float(roc_auc_score(y, pa) - roc_auc_score(y, pb)),
            "lo": float(np.percentile(d, 2.5)), "hi": float(np.percentile(d, 97.5)), "draws": len(d)}


def morans(m, z, lags=(100, 300, 600, 1000, 2000)):
    xy = m[["x_utm", "y_utm"]].to_numpy(float); z = z - z.mean(); tree = cKDTree(xy)
    out = []
    lo = 0
    for hi in lags:
        pr = tree.query_pairs(hi + 1, output_type="ndarray")
        dd = np.hypot(*(xy[pr[:, 0]] - xy[pr[:, 1]]).T)
        pr = pr[(dd > lo + 1) & (dd <= hi + 1)] if lo else pr
        out.append({"lag_m": f"{lo}-{hi}", "pairs": int(len(pr)),
                    "moran_i": float(len(z) * np.sum(z[pr[:, 0]] * z[pr[:, 1]]) / (len(pr) * np.dot(z, z)))})
        lo = hi
    return out


def match_aspects(m, cal=(.05, 100, 5, 75), extra=None, reverse=False):
    """Greedy 1:1 north/south matching within block and severity (the audit's exploratory design)."""
    cols = ["ndvi_2023", "elevation_m", "slope_deg", "dnbr_x1000"] + ([extra[0]] if extra else [])
    calv = np.array(list(cal) + ([extra[1]] if extra else []), float)
    rows = []
    for (g, sev), f in m.groupby(["block_2km_merged", "severity_class_cfs"]):
        n = f[f.aspect_class == "N"].sort_values("cell_id", ascending=not reverse)
        s = f[f.aspect_class == "S"].sort_values("cell_id")
        if not len(n) or not len(s):
            continue
        xx = s[cols].to_numpy(float) / calv; tree = cKDTree(xx); used = set()
        for _, r in n.iterrows():
            u = r[cols].to_numpy(float) / calv
            el = set(tree.query_ball_point(u, 1.0, p=np.inf)) - used
            if not el:
                continue
            b = min(el, key=lambda k: (np.linalg.norm(xx[k] - u), int(s.cell_id.iloc[k]))); used.add(b); o = s.iloc[b]
            rows.append([g, int(r.cell_id), int(o.cell_id), r.nbr_recovery_ratio_2026 - o.nbr_recovery_ratio_2026,
                         r.clear_obs_2024 - o.clear_obs_2024, r.ndvi_2022 - o.ndvi_2022 - (r.ndvi_2019 - o.ndvi_2019)])
    df = pd.DataFrame(rows, columns=["block", "north_id", "south_id", "ratio_diff", "clear_obs_2024_diff", "prefire_change_diff"])
    return df


def block_ci(df, col, n=4000):
    a = df.groupby("block")[col].agg(["sum", "size"])
    ids = np.random.default_rng(42).integers(0, len(a), (n, len(a)))
    lo, hi = np.percentile(a["sum"].to_numpy()[ids].sum(1) / a["size"].to_numpy()[ids].sum(1), [2.5, 97.5])
    return {"pairs": int(len(df)), "blocks": int(len(a)), "mean": float(df[col].mean()), "lo": float(lo), "hi": float(hi)}


def heat_ols(m, draws=200, reps=1, extra=None, mask=None):
    z = m.dropna(subset=["scanfi2020_pine_share"]).copy()
    if mask is not None:
        z = z[mask(z)]
    z["logseed"] = np.log1p(z.seed_source_dist_m)
    z = z[np.isfinite(z.nbr_recovery_ratio_2026.to_numpy(float))]  # e.g. the placebo outcome is missing where 2019 had no clear view
    cols = ["heat_load_index", "ndvi_2023", "dnbr_x1000", "elevation_m", "slope_deg", "topographic_wetness_index", "logseed",
            "scanfi2020_pine_share"] + (extra or [])
    X = np.column_stack([np.ones(len(z)), z[cols]]); y = z.nbr_recovery_ratio_2026.to_numpy() if "y" not in z else z.y.to_numpy()
    g = z.block_2km_merged.to_numpy(); ub = np.unique(g)
    A = np.stack([X[g == b].T @ X[g == b] for b in ub]); v = np.stack([X[g == b].T @ y[g == b] for b in ub])
    rng = np.random.default_rng(42); co = []
    for _ in range(reps):
        ids = rng.integers(0, len(v), (draws, len(v))); Mx = A[ids].sum(1); N = v[ids].sum(1); n = Mx[:, 0, 0]
        sd = np.sqrt((Mx[:, 1, 1] - Mx[:, 1, 0] ** 2 / n) / (n - 1))
        co.extend(np.linalg.solve(Mx, N[:, :, None])[:, 1, 0] * sd)
    beta = np.linalg.lstsq(X, y, rcond=None)[0][1] * z.heat_load_index.std()
    lo, hi = np.percentile(co, [2.5, 97.5])
    return {"rows": int(len(z)), "per_sd": float(beta), "lo": float(lo), "hi": float(hi), "draws": len(co)}


def main(argv) -> int:
    out_dir = Path(argv[1]) if len(argv) > 1 else ROOT / "experiments" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    load.check_derived()
    d = load.load_jasper(); m = load.model_rows(d, C.FEATURES_JASPER).reset_index(drop=True)
    g = m.block_2km_merged.to_numpy(); F = C.FEATURES_JASPER
    ratio = m[C.TARGET]
    res = {"status": "development fires only (Jasper); exploratory challenge, not a confirmatory test",
           "rows": int(len(m)), "blocks": int(len(np.unique(g))),
           "ratio_edge_cases": {"negative": int((ratio < 0).sum()), "above_one": int((ratio > 1).sum()),
                                "small_denominator_lt_0.05": int(((m.nbr_pre - m.nbr_post).abs() < .05).sum()),
                                "tied_values_at_label_cutoffs": int(sum((ratio[m.severity_class_cfs == s] == ratio[m.severity_class_cfs == s].quantile(.25)).sum()
                                                                        for s in m.severity_class_cfs.unique())),
                                "handling": "kept as computed (legitimate negative and above-one ratios); the label compares within severity; ties at a cut-off count as lagging (<=)"},
           "severity_ratio_family_removed": SEV_RATIO_FAMILY}
    fold = np.zeros(len(m), int)
    for k, (_, te) in enumerate(M.folds(g)):
        fold[te] = k
    pd.DataFrame({"cell_id": m.cell_id, "fold": fold, "block": g, "x_utm": m.x_utm, "y_utm": m.y_utm}).to_csv(out_dir / "folds.csv", index=False)
    xy = m[["x_utm", "y_utm"]].to_numpy(float)
    near = np.zeros(len(m))
    for k in range(C.N_FOLDS):
        tr = fold != k
        near[fold == k] = cKDTree(xy[tr]).query(xy[fold == k])[0]
    res["split"] = {"nearest_training_distance_m": {q: float(np.quantile(near, q)) for q in (0.05, 0.25, 0.5, 0.75, 0.95)},
                    "test_cells_with_training_within_600m": float(np.mean(near <= 600)),
                    "test_cells_with_training_within_1200m": float(np.mean(near <= 1200)),
                    "neighbourhood_overlap": "Neighbourhood predictors average cells within 300 and 600 m, so a test and a training cell whose centres are less than 1,200 m apart can share covariate inputs. Sharing covariates is not label leakage: no test label enters training. The buffered scores below remove that overlap."}
    res["buffered"] = EV.buffered_cv(m, F, buffers=[600, 1000, 1200])
    res["northing_strips"] = EV.northing_holdouts(m, F)
    ys = endpoints(m)
    methods = {"severity_only": ["dnbr_x1000"], "prepost_only": ["ndvi_pre", "nbr_pre", "ndvi_post", "nbr_post"],
               "geography_only": ["x_utm", "y_utm"], "terrain_stand_only": TERRAIN_STAND,
               "boosted_no_severity_ratio_family": [f for f in F if f not in SEV_RATIO_FAMILY]}
    table = []
    for ep, y in ys.items():
        mm = m.assign(y_lag=y)
        preds = {"boosted": cv_predict(mm, F, y), "logistic": cv_predict(mm, F, y, "lr")}
        for k, f in methods.items():
            preds[k] = cv_predict(mm, f, y)
        if ep == "ratio_q25":
            preds["arithmetic_published"] = EV._arith_benchmark(mm)
            preds["arithmetic_rank_within_class"] = EV.arith_rank_within_class(mm)
            resid = y - preds["boosted"]
            res["residual_moran"] = {"rook_100m": morans(m, resid, (100,))[0], "by_distance": morans(m, resid)}
        for k, p in preds.items():
            row = {"endpoint": ep, "method": k, "rows": int(len(y)),
                   **metrics(y, p, is_prob=not k.startswith("arithmetic"))}
            if k != "boosted":
                row["auc_minus_boosted"] = paired_auc(y, p, preds["boosted"], g)
            table.append(row)
        print(ep, "done", flush=True)
    res["table"] = table
    # matching (exploratory, development data)
    base = match_aspects(m)
    first = base.iloc[0].to_dict()
    res["aspect_matching"] = {
        "design": "greedy 1:1 north/south pairs within block and severity; calipers NDVI 2023 .05, elevation 100 m, slope 5 deg, dNBR 75; stable-ID order",
        "unit": "NBR recovery ratio (share of the fire's NBR drop regained by 2026), north minus south",
        "main": block_ci(base, "ratio_diff"), "example_pair": {k: (float(v) if isinstance(v, (float, np.floating)) else v) for k, v in first.items()},
        "clear_obs_2024_imbalance": block_ci(base, "clear_obs_2024_diff"),
        "prefire_placebo_change_2019_2022": block_ci(base, "prefire_change_diff"),
        "with_exact_clear_obs_2024": block_ci(match_aspects(m, extra=("clear_obs_2024", 0.5)), "ratio_diff"),
        "calipers_half": block_ci(match_aspects(m, cal=(.025, 50, 2.5, 37.5)), "ratio_diff"),
        "calipers_double": block_ci(match_aspects(m, cal=(.1, 200, 10, 150)), "ratio_diff"),
        "reverse_matching_order": block_ci(match_aspects(m, reverse=True), "ratio_diff")}
    res["aspect_matching"]["with_exact_clear_obs_2024_imbalance"] = block_ci(match_aspects(m, extra=("clear_obs_2024", 0.5)), "clear_obs_2024_diff")
    # heat-load OLS and sensitivities
    res["heat_load_ols"] = {
        "unit": "change in 2026 NBR recovery ratio per SD of corrected heat load (Eq. 1, circular fold)",
        "main_200": heat_ols(m), "main_4000": heat_ols(m, draws=200, reps=20),
        "add_moisture": heat_ols(m, extra=["gs_cmi_anom_2025_mm"]),
        "leave_declining_out": heat_ols(m, mask=lambda z: z.prefire_ndvi_trend_per_yr >= 0) | {"definition": "pre-fire NDVI trend >= 0"},
        "clear_obs_control": heat_ols(m, extra=["clear_obs_2024", "clear_obs_2023"]),
        "within_severity": {s: heat_ols(m, mask=lambda z, s=s: z.severity_class_cfs == s) for s in ("Moderate", "High", "Extreme")},
        "placebo_prefire_2019_2022": heat_ols(m.assign(nbr_recovery_ratio_2026=m.ndvi_2022 - m.ndvi_2019)) | {"outcome": "NDVI 2022 - NDVI 2019 (before the fire; should be ~0)"},
    }
    # seed-distance contrasts within severity and pine strata
    q = m.dropna(subset=["scanfi2020_pine_share"]).copy()
    q["pine_hi"] = q.scanfi2020_pine_share >= q.scanfi2020_pine_share.median()
    q["far"] = q.seed_source_dist_m >= q.groupby("severity_class_cfs").seed_source_dist_m.transform("median")
    sc = []
    for (s, ph), f in q.groupby(["severity_class_cfs", "pine_hi"]):
        if f.far.nunique() == 2 and len(f) >= 200:
            far_m = f[f.far].nbr_recovery_ratio_2026.mean(); near_m = f[~f.far].nbr_recovery_ratio_2026.mean()
            # block bootstrap of the far-minus-near difference in means (whole 2 km blocks resampled)
            a = f.groupby(["block_2km_merged", "far"]).nbr_recovery_ratio_2026.agg(["sum", "size"]).unstack(fill_value=0)
            ids = np.random.default_rng(42).integers(0, len(a), (2000, len(a)))
            S = a["sum"].to_numpy()[ids].sum(1); N = a["size"].to_numpy()[ids].sum(1)
            with np.errstate(invalid="ignore", divide="ignore"):
                dd = S[:, 1] / N[:, 1] - S[:, 0] / N[:, 0]
            lo, hi = np.nanpercentile(dd, [2.5, 97.5])
            sc.append({"severity": s, "pine_share_above_median": bool(ph), "cells": int(len(f)), "blocks": int(len(a)),
                       "far_minus_near_ratio": float(far_m - near_m), "lo": float(lo), "hi": float(hi)})
    res["seed_distance_contrasts"] = {"unit": "mean 2026 NBR recovery ratio, far minus near (split at the severity-class median distance)", "rows": sc}
    # RBR instead of dNBR (relativized burn ratio), same folds
    rbr = (m.nbr_pre - m.nbr_post) / (m.nbr_pre + 1.001)
    pr = cv_predict(m.assign(rbr=rbr), [f if f != "dnbr_x1000" else "rbr" for f in F], m.y_lag.to_numpy())
    res["rbr_instead_of_dnbr"] = {"auc": float(roc_auc_score(m.y_lag, pr)), "definition": "RBR = (NBR pre - NBR post) / (NBR pre + 1.001)"}
    # control trajectories (control medians come from the package; rebuilding them needs the control table)
    res["controls"] = {"trajectories_median": {str(y): {"burned": float(d[f"ndvi_{y}"].median()), "control": float(d[f"ctrl_ndvi_{y}"].median())}
                                               for y in range(2023, 2027)},
                       "pretreatment_trend_median_burned": float(d.prefire_ndvi_trend_per_yr.median()),
                       "fallback_counts": "not recomputed here: the control-cell table is in the package, not in data/raw (the audit reproduced the control medians to 5e-6)"}
    res["open_checks"] = [
        "Late-only or pixel-specific post-burn windows: 5 of 11 Jasper 2024 scenes overlapped or preceded the last recorded hotspot; per-scene bands and QA are not in the package (only composites and scene lists), so this check remains open.",
        "Season-matched Landsat comparison: no Landsat data in the package; open.",
        "Controls selected solely on pre-fire information: the package control table is defined relative to the 2026 perimeter (>= 300 m outside); rebuilding a pre-fire-only control pool needs the raw control rasters; open.",
        "Plots or independent repeat surveys for regeneration, invasive spread or treatment benefit: none available; claims about these stay out of the results.",
    ]
    tbl = pd.DataFrame([{k: (v if not isinstance(v, dict) else None) for k, v in r.items()} | (
        {"auc_minus_boosted": r["auc_minus_boosted"]["difference"], "diff_lo": r["auc_minus_boosted"]["lo"], "diff_hi": r["auc_minus_boosted"]["hi"]}
        if "auc_minus_boosted" in r else {}) for r in table])
    tbl.to_csv(out_dir / "challengers_table.csv", index=False)
    (out_dir / "challengers.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    print(json.dumps({k: res[k] for k in ("residual_moran", "aspect_matching", "heat_load_ols")}, indent=1, default=float)[:4000])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
