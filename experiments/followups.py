"""Manuscript follow-up analyses (10 Dec 2026): python -m experiments.followups TASK [OUTDIR]

TASK is one of: confirm, early_warning, lagmap, q2_robust, seed, transfer_std, shap_heat, all.
Results go to OUTDIR (default experiments/results/followups/): one JSON per task plus figures in
figures/. Every task reads the same inputs as pipeline/run.py (data/raw + data/derived v2/v3,
checked by load.check_derived) and uses the same rows, spatial folds and model settings, so its
numbers can be compared with release/claims.json. Nothing here changes a shipped number.

  confirm        Q2 (heat load, aspect), Q3 (summer-2025 moisture), Q4 (RETRO-J24 and ASOF-J24
                 risk models) and the Chetamon transfer, recomputed from scratch and compared with
                 the claim register (exact match expected in the canonical environment).
  early_warning  Does one more summer (2025 NBR, 2025 CMI anomaly) improve on the fall-2024-inputs model (ASOF-J24)?
                 Every row names its issue time: fall-2024 rows use inputs public by 31 Oct 2024;
                 rows with 2025 inputs are a fall-2025 update with a one-summer lead, not a
                 fall-2024 model.
  lagmap         Lag-risk map figure (out-of-fold probabilities, flags at the declared cutoff,
                 agreement with the observed label) and a per-cell CSV.
  q2_robust      Specification curve for the heat-load coefficient (outcome, controls, sample,
                 fixed effects, heat-load version, bootstrap block size).
  seed           Why cells far from surviving trees recovered better (sign diagnostics).
  transfer_std   Chetamon transfer with burn severity standardized within each fire.
  shap_heat      SHAP dependence of heat load in the main risk and recovery models.

All of it is retrospective and exploratory except `confirm`, which re-derives registered claims.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline import config as C  # noqa: E402
from pipeline import evaluation as EV  # noqa: E402
from pipeline import load  # noqa: E402
from pipeline import models as M  # noqa: E402
from pipeline import transfer as T  # noqa: E402
from experiments import challengers as CH  # noqa: E402

OUT = ROOT / "experiments" / "results" / "followups"
STATUS = "exploratory, retrospective, development data (Jasper 2024; Chetamon 2022 for transfer); not confirmatory"
# Text colours and series hues (dataviz reference palette, light mode)
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def jdump(obj, path: Path):
    path.write_text(json.dumps(obj, indent=1, default=lambda o: float(o) if isinstance(o, (np.floating, np.integer)) else str(o)) + "\n")


def data():
    load.check_derived()
    d = load.load_jasper()
    m = load.model_rows(d, C.FEATURES_JASPER).reset_index(drop=True)
    return d, m


def oof(m, feats, y=None, kind="clf"):
    """Out-of-fold predictions on the pipeline's 10 spatial block folds."""
    X = m[feats].to_numpy(float); g = m.block_2km_merged.to_numpy(); p = np.zeros(len(m))
    yy = m.y_lag.to_numpy() if y is None else np.asarray(y)
    for tr, te in M.folds(g):
        if kind == "clf":
            p[te] = M.gbm_classifier().fit(X[tr], yy[tr]).predict_proba(X[te])[:, 1]
        else:
            p[te] = M.gbm_regressor().fit(X[tr], yy[tr]).predict(X[te])
    return p


def auc_ci(y, p, g):
    return EV.block_bootstrap(g, {"auc": lambda i: roc_auc_score(y[i], p[i])})["auc"]


def paired(y, pa, pb, g, n=C.N_BOOT):
    return CH.paired_auc(y, pa, pb, g, n=n)


def top_share(y, p, share=0.25):
    k = int(round(share * len(y))); top = np.argsort(-p, kind="stable")[:k]
    return {"precision": float(y[top].mean()), "recall": float(y[top].sum() / y.sum())}


def plt_setup():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
                         "ytick.color": INK2, "text.color": INK, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "figure.dpi": 100,
                         "savefig.dpi": 200, "savefig.bbox": "tight"})
    return plt


# ---------------------------------------------------------------- 1. confirm (Q2, Q3, Q4, transfer)

def ols_coef(z, y, cols, target, draws=200, groups=None, fe=None):
    """Standardized OLS coefficient for `target` with a block bootstrap (whole blocks resampled).

    fe: None or a column name; with fixed effects y and X are demeaned within that column's groups
    (equivalent to dummies, and invariant to duplicating a block in a resample)."""
    z = z.copy()
    Xd = z[cols].astype(float); yd = z[y].astype(float)
    if fe is not None:
        Xd = Xd - Xd.groupby(z[fe]).transform("mean"); yd = yd - yd.groupby(z[fe]).transform("mean")
    X = np.column_stack([np.ones(len(z)), Xd.to_numpy()]); yy = yd.to_numpy()
    g = z.block_2km_merged.to_numpy() if groups is None else np.asarray(groups)
    ub = np.unique(g); j = 1 + cols.index(target)
    A = np.stack([X[g == b].T @ X[g == b] for b in ub]); v = np.stack([X[g == b].T @ yy[g == b] for b in ub])
    sdt = z[target].std()
    beta = np.linalg.lstsq(X, yy, rcond=None)[0]
    rng = np.random.default_rng(42); ids = rng.integers(0, len(ub), (draws, len(ub)))
    co = np.linalg.solve(A[ids].sum(1), v[ids].sum(1)[:, :, None])[:, j, 0] * sdt
    lo, hi = np.percentile(co, [2.5, 97.5])
    resid = yy - X @ beta; n, k = X.shape
    rss = float(resid @ resid); aic = n * np.log(rss / n) + 2 * k
    return {"rows": int(len(z)), "per_sd": float(beta[j] * sdt), "lo": float(lo), "hi": float(hi), "draws": draws,
            "blocks": int(len(ub)), "aic": float(aic), "r2": float(1 - rss / ((yy - yy.mean()) @ (yy - yy.mean())))}


HEAT_COLS = ["heat_load_index", "ndvi_2023", "dnbr_x1000", "elevation_m", "slope_deg", "topographic_wetness_index", "logseed",
             "scanfi2020_pine_share"]


def heat_frame(m):
    z = m.dropna(subset=["scanfi2020_pine_share"]).copy()
    z["logseed"] = np.log1p(z.seed_source_dist_m)
    return z


def confirm(out: Path) -> dict:
    d, m = data()
    claims = {r["id"]: r for r in json.loads((ROOT / "release" / "claims.json").read_text())["claims"]} \
        if isinstance(json.loads((ROOT / "release" / "claims.json").read_text()), dict) else \
        {r["id"]: r for r in json.loads((ROOT / "release" / "claims.json").read_text())}
    chal = json.loads((ROOT / "experiments" / "results" / "challengers.json").read_text())
    y = m.y_lag.to_numpy(); g = m.block_2km_merged.to_numpy()
    rows = []

    def add(q, cid, val, lo=None, hi=None, ref=None, note=""):
        r = claims.get(cid)
        rv = (r["value"], r.get("lo"), r.get("hi")) if r else ref
        ok = rv is not None and abs(val - rv[0]) < 5e-5 and (lo is None or rv[1] is None or (abs(lo - rv[1]) < 5e-5 and abs(hi - rv[2]) < 5e-5))
        rows.append({"question": q, "claim": cid, "rerun": val, "rerun_lo": lo, "rerun_hi": hi,
                     "registered": rv[0] if rv else None, "registered_lo": rv[1] if rv else None, "registered_hi": rv[2] if rv else None,
                     "match": bool(ok), "note": note})
        log(f"{q} {cid}: rerun {val:.4f} vs registered {rv[0] if rv else float('nan'):.4f} -> {'MATCH' if ok else 'DIFF'}")

    log("Q4: RETRO-J24 (43 factors) and ASOF-J24 (fall-2024 inputs), 10-fold spatial block CV")
    p_retro = oof(m, C.FEATURES_JASPER)
    ci = auc_ci(y, p_retro, g)
    add("Q4", "RETRO-J24-AUC", roc_auc_score(y, p_retro), ci["lo"], ci["hi"])
    p_asof = oof(m, C.FEATURES_AS_OF_FALL_2024)
    ci = auc_ci(y, p_asof, g)
    add("Q4", "ASOF-J24-AUC", roc_auc_score(y, p_asof), ci["lo"], ci["hi"])
    pd.DataFrame({"cell_id": m.cell_id, "x_utm": m.x_utm, "y_utm": m.y_utm, "block": g, "y_lag": y,
                  "p_retro": p_retro, "p_asof": p_asof}).to_csv(out / "oof_predictions.csv.gz", index=False, float_format="%.6g")

    log("Q2: heat-load OLS and matched north/south contrast")
    z = heat_frame(m)
    h = CH.heat_ols(m); add("Q2", "HEAT-OLS-J24", h["per_sd"], h["lo"], h["hi"])
    h = CH.heat_ols(m, extra=["clear_obs_2024", "clear_obs_2023"]); add("Q2", "HEAT-OLS-J24-CLEAROBS", h["per_sd"], h["lo"], h["hi"])
    a = CH.block_ci(CH.match_aspects(m), "ratio_diff"); add("Q2", "ASPECT-MATCH-J24", a["mean"], a["lo"], a["hi"])
    a = CH.block_ci(CH.match_aspects(m, extra=("clear_obs_2024", 0.5)), "ratio_diff")
    add("Q2", "ASPECT-MATCH-J24-CLEAROBS", a["mean"], a["lo"], a["hi"])

    log("Q3: summer-2025 moisture anomaly added to the Q2 model")
    h = CH.heat_ols(m, extra=["gs_cmi_anom_2025_mm"])
    ref = chal["heat_load_ols"]["add_moisture"]
    add("Q3", "challengers.json heat_load_ols.add_moisture (heat load with moisture control)", h["per_sd"], h["lo"], h["hi"],
        ref=(ref["per_sd"], ref["lo"], ref["hi"]), note="not a registered claim; compared with experiments/results/challengers.json")
    base = ols_coef(z, C.TARGET, HEAT_COLS, "heat_load_index")
    q3 = ols_coef(z, C.TARGET, HEAT_COLS + ["gs_cmi_anom_2025_mm"], "gs_cmi_anom_2025_mm")
    q3["delta_aic_vs_without"] = q3["aic"] - base["aic"]
    q3["adj_r2_gain"] = q3["r2"] - base["r2"]

    log("Transfer: Jasper (10 transfer factors) -> Chetamon 2022 at initial assessment")
    tr = load.load_transfer(); che = load.load_chetamon()
    J, K = transfer_rows(tr, che)
    pk = M.gbm_classifier().fit(J[C.FEATURES_TRANSFER].to_numpy(float), J.y_lag).predict_proba(K[C.FEATURES_TRANSFER].to_numpy(float))[:, 1]
    ci = auc_ci(K.y_lag.to_numpy(), pk, K.block_2km_merged.to_numpy())
    add("Transfer", "TRANSFER-C22-AUC", roc_auc_score(K.y_lag, pk), ci["lo"], ci["hi"])

    res = {"status": "re-derivation of registered claims (claims register values are the reference)",
           "rows": rows, "all_match": all(r["match"] for r in rows),
           "q3_moisture_coefficient": q3 | {"definition": "standardized OLS coefficient of the summer-2025 CMI anomaly on the 2026 NBR recovery ratio, with the 8 Q2 predictors; 200 block draws",
                                            "issue_time": "retrospective (Daymet 2025 released in 2026)"},
           "tolerance": "5e-5 absolute on value and interval ends",
           "environment": {"python": sys.version.split()[0], "platform": sys.platform}}
    jdump(res, out / "confirm.json")
    return res


def transfer_rows(tr, che):
    t = tr[tr.lagging_q25.notna()].copy()
    t["y_lag"] = t.lagging_q25.astype(bool).astype(int)
    J = t[t.fire == "jasper_2024"].reset_index(drop=True)
    K, _ = T.chetamon_stage_matched(che)
    return J, K


# ---------------------------------------------------------------- 2. one more summer

def early_warning(out: Path) -> dict:
    d, m = data()
    y = m.y_lag.to_numpy(); g = m.block_2km_merged.to_numpy()
    m = m.assign(ratio_2025=(m.nbr_2025 - m.nbr_post) / (m.nbr_pre - m.nbr_post))
    A = C.FEATURES_AS_OF_FALL_2024
    specs = [
        ("ASOF-J24", "fall 2024 (31 Oct 2024)", "Fall-2024 inputs only (registered ASOF-J24)", A),
        ("F25-CMI", "fall 2025 update", "+ summer-2025 CMI anomaly", A + ["gs_cmi_anom_2025_mm"]),
        ("F25-NBR", "fall 2025 update", "+ summer-2025 NBR", A + ["nbr_2025"]),
        ("F25-NBR-CMI", "fall 2025 update", "+ summer-2025 NBR and CMI anomaly (the test asked for)", A + ["nbr_2025", "gs_cmi_anom_2025_mm"]),
        ("F25-NBR-NDVI-CMI", "fall 2025 update", "+ summer-2025 NBR, NDVI and CMI anomaly", A + ["nbr_2025", "ndvi_2025", "gs_cmi_anom_2025_mm"]),
        ("RETRO-J24", "retrospective (inputs to May 2026)", "RETRO-J24, 43 factors (includes 2025 CMI)", C.FEATURES_JASPER),
        ("UPDATE-J25", "retrospective first-summer update", "RETRO-J24 + 2025 NBR and NDVI (registered UPDATE-J25)", C.FEATURES_ONE_SUMMER),
    ]
    P = {}
    rows = []
    for sid, issue, name, f in specs:
        log(f"early warning: {sid}")
        P[sid] = oof(m, f)
    # no-model persistence: rank cells by their 2025 recovery ratio (lower = more likely to lag)
    P["PERSIST-2025"] = -m.ratio_2025.to_numpy()
    specs.append(("PERSIST-2025", "fall 2025 update", "No model: 2025 NBR recovery ratio alone (lower = flagged)", ["nbr_pre", "nbr_post", "nbr_2025"]))
    for sid, issue, name, f in specs:
        p = P[sid]
        r = {"id": sid, "issue_time": issue, "name": name, "n_features": len(f), "auc": float(roc_auc_score(y, p)),
             "auc_ci": auc_ci(y, p, g), "top25": top_share(y, p)}
        if sid != "ASOF-J24":
            r["minus_asof"] = paired(y, p, P["ASOF-J24"], g)
        if sid.startswith("F25") and sid != "F25-CMI":
            r["minus_persistence"] = paired(y, p, P["PERSIST-2025"], g)
        rows.append(r)
        log(f"  {sid}: AUC {r['auc']:.4f} ({r['auc_ci']['lo']:.4f}-{r['auc_ci']['hi']:.4f})")
    res = {"status": STATUS, "question": "Does one more summer of data (2025 NBR and 2025 CMI anomaly) improve the early warning? (The main models are retrospective reconstructions; no warning was issued.)",
           "endpoint": "lagging_q25 (bottom 25% of the 2026 NBR recovery ratio within severity class); 27,456 cells; 10-fold spatial block CV; 1,000 block draws",
           "issue_time_rule": "ASOF-J24 is the fall-2024-inputs model (inputs public by 31 Oct 2024; still uses the 2026 perimeter and the 2023-2026 clear-view rule). Any row with a 2025 input is a fall-2025 update: it can only be issued after summer 2025 and warns one summer ahead of the 2026 outcome, not two. The CMI anomaly comes from Daymet 2025 (released 2026); a real fall-2025 issue would need a near-real-time source such as ERA5-Land.",
           "label_coupling": "The label uses NBR 2026 relative to NBR 2023 and 2024. NBR 2025 is one year closer to the outcome, so most of its gain is persistence; the PERSIST-2025 row measures how much the model adds beyond it.",
           "ratio_2025_missing": int(m.ratio_2025.isna().sum()), "rows": rows}
    jdump(res, out / "early_warning.json")
    plot_early(res, out)
    return res


def plot_early(res, out: Path):
    rows = res["rows"]
    plt = plt_setup()
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    order = ["ASOF-J24", "F25-CMI", "PERSIST-2025", "F25-NBR", "F25-NBR-CMI", "F25-NBR-NDVI-CMI", "RETRO-J24", "UPDATE-J25"]
    rr = {r["id"]: r for r in rows}
    col = {"fall 2024 (31 Oct 2024)": BLUE, "fall 2025 update": ORANGE}
    for i, k in enumerate(order):
        r = rr[k]; c = col.get(r["issue_time"], INK2)
        ax.plot([r["auc_ci"]["lo"], r["auc_ci"]["hi"]], [i, i], color=c, lw=2, solid_capstyle="round")
        ax.plot(r["auc"], i, "o", color=c, ms=7, mec="white", mew=1.5)
        ax.text(r["auc_ci"]["hi"] + .003, i, f"{r['auc']:.3f}", va="center", fontsize=8, color=INK)
    ax.set_yticks(range(len(order)), [rr[k]["name"].replace(" (the test asked for)", "").replace(" (registered ASOF-J24)", "").replace("No model: ", "No model, ") for k in order], fontsize=7.5)
    ax.invert_yaxis(); ax.set_xlabel("AUC, slow-recovery label (95% block-bootstrap interval)")
    ax.set_title("Out-of-fold AUC by input set and issue time", loc="left", fontsize=10)
    from matplotlib.lines import Line2D
    ax.legend(handles=[Line2D([], [], color=BLUE, marker="o", lw=2, label="Fall-2024 inputs"),
                       Line2D([], [], color=ORANGE, marker="o", lw=2, label="Adds 2025 inputs (one summer later)"),
                       Line2D([], [], color=INK2, marker="o", lw=2, label="Retrospective (later inputs)")],
              loc="upper center", bbox_to_anchor=(0.4, -0.2), ncol=3, fontsize=7, frameon=False)
    fig.text(0, -0.2, "Jasper 2024, 27,456 cells, 10-fold spatial block CV. Retrospective and exploratory.", fontsize=7, color=INK2)
    fig.savefig(out / "figures" / "early_warning_auc.png"); plt.close(fig)


# ---------------------------------------------------------------- 3. lag-risk map

def lagmap(out: Path) -> dict:
    f = out / "oof_predictions.csv.gz"
    if not f.exists():
        confirm(out)
    p = pd.read_csv(f)
    claims = json.loads((ROOT / "release" / "claims.json").read_text())
    p_r, p_a, y = p.p_retro.to_numpy(), p.p_asof.to_numpy(), p.y_lag.to_numpy()
    cut_r = float(np.quantile(p_r, 1 - C.LABEL_SHARE)); cut_a = float(np.quantile(p_a, 1 - C.LABEL_SHARE))
    p["flag_retro"] = (p_r >= cut_r).astype(int); p["flag_asof"] = (p_a >= cut_a).astype(int)
    p["agreement_retro"] = np.select([(p.flag_retro == 1) & (y == 1), (p.flag_retro == 1) & (y == 0), (p.flag_retro == 0) & (y == 1)],
                                     ["hit", "false alarm", "missed"], "correct pass")
    p[["cell_id", "x_utm", "y_utm", "y_lag", "p_retro", "flag_retro", "p_asof", "flag_asof", "agreement_retro"]].to_csv(
        out / "lag_risk_cells.csv", index=False, float_format="%.5f")
    # perimeter in UTM 11N
    from pyproj import Transformer
    gj = json.loads(C.JASPER_PERIMETER.read_text()); tf = Transformer.from_crs(4326, 32611, always_xy=True)
    rings = []
    for ft in gj["features"]:
        geom = ft["geometry"]; polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
        for poly in polys:
            for ring in poly:
                a = np.asarray(ring)[:, :2]; rings.append(np.column_stack(tf.transform(a[:, 0], a[:, 1])))
    x0, y0 = p.x_utm.min() - 50, p.y_utm.min() - 50
    nx = int(round((p.x_utm.max() - x0 + 50) / 100)); ny = int(round((p.y_utm.max() - y0 + 50) / 100))
    ix = ((p.x_utm - x0) // 100).astype(int).to_numpy(); iy = ((p.y_utm - y0) // 100).astype(int).to_numpy()
    ext = [x0 / 1000, (x0 + nx * 100) / 1000, y0 / 1000, (y0 + ny * 100) / 1000]

    def grid(v):
        a = np.full((ny, nx), np.nan); a[iy, ix] = v; return a
    plt = plt_setup()
    from matplotlib.colors import ListedColormap, BoundaryNorm
    seq = ListedColormap(["#fdeee2", "#fbd0b0", "#f8a877", "#f47230", "#c9501a", "#8f3510"])
    bounds = [0, .05, .1, .25, .5, .75, 1]; norm = BoundaryNorm(bounds, seq.N)
    fig, axs = plt.subplots(1, 3, figsize=(11, 5.4), sharex=True, sharey=True)
    for ax in axs:
        ax.set_facecolor("#f4f4f4"); ax.grid(False); ax.set_aspect("equal")
        for r in rings:
            ax.plot(r[:, 0] / 1000, r[:, 1] / 1000, color=INK2, lw=0.5)
        ax.set_xlim(ext[0] - .5, ext[1] + .5); ax.set_ylim(ext[2] - .5, ext[3] + .5)
    auc_r = roc_auc_score(y, p_r); auc_a = roc_auc_score(y, p_a)
    im = axs[0].imshow(grid(p_r), origin="lower", extent=ext, cmap=seq, norm=norm, interpolation="nearest")
    axs[0].set_title(f"A  Risk of slow recovery, retrospective\nRETRO-J24, AUC {auc_r:.3f}", loc="left", fontsize=9)
    axs[1].imshow(grid(p_a), origin="lower", extent=ext, cmap=seq, norm=norm, interpolation="nearest")
    axs[1].set_title(f"B  Risk with fall-2024 inputs only\nASOF-J24, AUC {auc_a:.3f}", loc="left", fontsize=9)
    cats = {"correct pass": 0, "hit": 1, "false alarm": 2, "missed": 3}
    cm = ListedColormap(["#e8e8e8", ORANGE, BLUE, "#6a4ce2"])
    axs[2].imshow(grid(p.agreement_retro.map(cats).to_numpy(float)), origin="lower", extent=ext, cmap=cm, vmin=-.5, vmax=3.5,
                  interpolation="nearest")
    cnt = p.agreement_retro.value_counts()
    axs[2].set_title("C  Panel A's flags (top 25%) vs 2026 outcome", loc="left", fontsize=9)
    from matplotlib.patches import Patch
    axs[2].legend(handles=[Patch(color=ORANGE, label=f"Flagged, lagged ({cnt.get('hit', 0):,})"),
                           Patch(color=BLUE, label=f"Flagged, recovered ({cnt.get('false alarm', 0):,})"),
                           Patch(color="#6a4ce2", label=f"Not flagged, lagged ({cnt.get('missed', 0):,})"),
                           Patch(color="#e8e8e8", label=f"Not flagged, recovered ({cnt.get('correct pass', 0):,})")],
                  loc="upper left", bbox_to_anchor=(1.0, 1.0), fontsize=7, frameon=False)
    fig.subplots_adjust(bottom=.27, wspace=.08)
    p0, p1 = axs[0].get_position(), axs[1].get_position()
    cax = fig.add_axes([p0.x0, .14, p1.x1 - p0.x0, .03])
    cb = fig.colorbar(im, cax=cax, orientation="horizontal", ticks=bounds)
    cb.set_label("Out-of-fold probability of lagging (bottom 25% of 2026 NBR recovery ratio within severity class)", fontsize=8)
    axs[0].set_ylabel("Northing, km (UTM 11N)")
    for ax in axs:
        ax.set_xlabel("Easting, km")
    fig.text(0.01, 0.02, "100 m cells, Jasper 2024 fire (grey line: NBAC perimeter). Each cell is predicted by a model that never saw its 2 km block. "
             "Retrospective reconstruction: no warning was issued.", fontsize=7, color=INK2)
    fig.savefig(out / "figures" / "lag_risk_map.png"); plt.close(fig)
    res = {"status": "figure of registered out-of-fold predictions (RETRO-J24 and ASOF-J24); retrospective",
           "auc_retro": auc_r, "auc_asof": auc_a, "cutoff_retro": cut_r, "cutoff_asof": cut_a,
           "registered_auc_retro": next(r["value"] for r in (claims["claims"] if isinstance(claims, dict) else claims) if r["id"] == "RETRO-J24-AUC"),
           "agreement_counts_retro": {k: int(v) for k, v in cnt.items()},
           "flags_agree_retro_vs_asof": float((p.flag_retro == p.flag_asof).mean()),
           "files": ["figures/lag_risk_map.png", "lag_risk_cells.csv"]}
    jdump(res, out / "lagmap.json")
    return res


# ---------------------------------------------------------------- 4. Q2 robustness

def q2_robust(out: Path) -> dict:
    d, m = data()
    z = heat_frame(m)
    z["nbr_gain_2026"] = z.nbr_2026 - z.nbr_post
    z["ndvi_ratio_2026"] = (z.ndvi_2026 - z.ndvi_post) / (z.ndvi_pre - z.ndvi_post)
    z["ratio_2025"] = (z.nbr_2025 - z.nbr_post) / (z.nbr_pre - z.nbr_post)
    z["neg_deficit_2026_adj"] = -z.deficit_2026_adj
    z["block_4km"] = (z.x_utm // 4000).astype(int).astype(str) + "_" + (z.y_utm // 4000).astype(int).astype(str)
    z["block_8km"] = (z.x_utm // 8000).astype(int).astype(str) + "_" + (z.y_utm // 8000).astype(int).astype(str)
    B = HEAT_COLS
    CL = ["clear_obs_2024", "clear_obs_2023"]
    specs = []

    def S(group, sid, name, frame=None, y=C.TARGET, cols=B, fe=None, groups=None, heat="heat_load_index"):
        f = z if frame is None else frame
        cc = [heat if c == "heat_load_index" else c for c in cols]
        r = ols_coef(f, y, cc, heat, draws=1000, fe=fe, groups=None if groups is None else f[groups].to_numpy())
        specs.append({"group": group, "id": sid, "name": name, "outcome": y, **r})
        log(f"  {sid:28s} {r['per_sd']:+.4f} ({r['lo']:+.4f} to {r['hi']:+.4f}) n={r['rows']}")
    log("Q2 specification curve (1,000 block draws each)")
    S("main", "main", "Registered model: 8 predictors, NBR ratio 2026")
    S("main", "main_clearobs", "Registered sensitivity: + clear views 2023, 2024", cols=B + CL)
    # outcome definitions (all oriented so positive = better recovery)
    S("outcome", "y_nbr_gain", "Outcome: NBR gain 2024-2026 (not a ratio)", y="nbr_gain_2026")
    S("outcome", "y_nbr_2026_level", "Outcome: NBR 2026 level, controlling NBR 2024", y="nbr_2026", cols=B + ["nbr_post"])
    S("outcome", "y_ndvi_ratio", "Outcome: NDVI recovery ratio 2026", frame=z[np.isfinite(z.ndvi_ratio_2026) & z.ndvi_ratio_2026.between(-2, 3)], y="ndvi_ratio_2026")
    S("outcome", "y_neg_deficit", "Outcome: minus control-adjusted NDVI deficit 2026", y="neg_deficit_2026_adj")
    S("outcome", "y_ratio_2025", "Outcome: NBR ratio 2025 (one summer)", frame=z[np.isfinite(z.ratio_2025)], y="ratio_2025")
    # controls
    S("controls", "c_moisture", "+ summer-2025 moisture anomaly", cols=B + ["gs_cmi_anom_2025_mm"])
    S("controls", "c_clear_moist", "+ clear views and moisture", cols=B + CL + ["gs_cmi_anom_2025_mm"])
    S("controls", "c_no_elev", "- elevation", cols=[c for c in B if c != "elevation_m"])
    S("controls", "c_elev_sq", "+ elevation squared", frame=z.assign(elev2=(z.elevation_m - z.elevation_m.mean()) ** 2), cols=B + ["elev2"])
    S("controls", "c_species", "+ species cover, closure, age, height", cols=B + ["scanfi2020_douglasFir_cc_pct", "scanfi2020_broadleaf_cc_pct",
                                                                                 "scanfi2020_otherConiferous_cc_pct", "scanfi2020_total_closure_pct",
                                                                                 "scanfi2020_age_years", "scanfi2020_height_m"])
    S("controls", "c_neighbourhood", "+ neighbourhood severity (300 m, 600 m)", cols=B + ["nb300_dnbr_x1000", "nb600_hi"],
      frame=z.dropna(subset=["nb300_dnbr_x1000", "nb600_hi"]))
    S("controls", "c_prepost", "+ NBR before and just after", cols=B + ["nbr_pre", "nbr_post"])
    S("controls", "c_xy", "+ easting and northing (linear trend)", cols=B + ["x_utm", "y_utm"])
    # fixed effects
    S("fixed effects", "fe_severity", "Severity-class fixed effects", fe="severity_class_cfs")
    S("fixed effects", "fe_block", "2 km block fixed effects (within-block)", fe="block_2km_merged")
    S("fixed effects", "fe_block_clear", "Block fixed effects + clear views", fe="block_2km_merged", cols=B + CL)
    # samples
    S("sample", "s_moderate", "Moderate severity only", frame=z[z.severity_class_cfs == "Moderate"])
    S("sample", "s_high", "High severity only", frame=z[z.severity_class_cfs == "High"])
    S("sample", "s_extreme", "Extreme severity only", frame=z[z.severity_class_cfs == "Extreme"])
    S("sample", "s_slope5", "Slopes >= 5 degrees (aspect defined)", frame=z[z.slope_deg >= 5])
    S("sample", "s_denominator", "NBR drop >= 0.1 (stable ratio)", frame=z[(z.nbr_pre - z.nbr_post) >= .1])
    S("sample", "s_trim", "Ratio between 1st and 99th percentile", frame=z[z[C.TARGET].between(*z[C.TARGET].quantile([.01, .99]))])
    S("sample", "s_no_decline", "Pre-fire NDVI trend >= 0", frame=z[z.prefire_ndvi_trend_per_yr >= 0])
    S("sample", "s_clear_ge_median", "Clear views 2024 >= median", frame=z[z.clear_obs_2024 >= z.clear_obs_2024.median()])
    S("sample", "s_clear_lt_median", "Clear views 2024 < median", frame=z[z.clear_obs_2024 < z.clear_obs_2024.median()])
    # heat load version and inference
    S("heat load / inference", "h_legacy", "Package heat load (wrong aspect fold, archived)", heat="heat_load_index_legacy")
    S("heat load / inference", "h_northness", "Northness instead of heat load (sign flips: north = cool)", heat="northness")
    S("heat load / inference", "boot_4km", "Bootstrap over 4 km blocks", groups="block_4km")
    S("heat load / inference", "boot_8km", "Bootstrap over 8 km blocks", groups="block_8km")
    # block-level (ecological) regression: one row per 2 km block, block means
    bm = z.groupby("block_2km_merged")[B + [C.TARGET]].mean().reset_index()
    bm["block_2km_merged"] = bm.block_2km_merged
    S("heat load / inference", "block_means", "Block means (91 rows, no within-block information)", frame=bm)
    main = specs[0]
    hl = [s for s in specs if not s["id"].startswith("h_northness")]
    res = {"status": STATUS,
           "unit": "standardized OLS coefficient of heat load (per SD) on the outcome named in each row; positive outcome = better recovery (deficit sign flipped); 95% intervals from 1,000 block-bootstrap draws (2 km merged blocks unless stated)",
           "registered_main": "HEAT-OLS-J24 uses 200 draws; with 1,000 draws the point estimate is identical and the interval shifts slightly",
           "specs": specs,
           "summary": {"specs": len(hl), "negative": int(sum(s["per_sd"] < 0 for s in hl)),
                       "negative_ci_excludes_zero": int(sum(s["hi"] < 0 for s in hl)),
                       "positive_ci_excludes_zero": int(sum(s["lo"] > 0 for s in hl)),
                       "median_per_sd": float(np.median([s["per_sd"] for s in hl])),
                       "main_per_sd": main["per_sd"]},
           "moran_note": "Residual spatial autocorrelation is strong (registered MORAN-J24 for the risk model; 8 Dec q2.py OLS residual Moran's I 0.70), which is why every interval resamples whole blocks; the 4 km, 8 km and block-mean rows test whether 2 km blocks are large enough."}
    jdump(res, out / "q2_robust.json")
    plt = plt_setup()
    fig, ax = plt.subplots(figsize=(6.6, 7.2))
    groups = list(dict.fromkeys(s["group"] for s in specs))
    yy = 0; ticks = []
    for gname in groups:
        ax.text(-0.2, yy, gname.upper(), fontsize=7, color=INK2, transform=ax.get_yaxis_transform(), ha="left", va="center", fontweight="bold")
        yy += 1
        for s in [s for s in specs if s["group"] == gname]:
            c = BLUE if s["id"] in ("main", "main_clearobs") else (INK2 if s["id"] == "h_northness" else ORANGE)
            ax.plot([s["lo"], s["hi"]], [yy, yy], color=c, lw=2, solid_capstyle="round")
            ax.plot(s["per_sd"], yy, "o", color=c, ms=5.5, mec="white", mew=1)
            ticks.append((yy, s["name"])); yy += 1
        yy += .4
    ax.axvline(0, color=INK, lw=.8)
    ax.set_yticks([t[0] for t in ticks], [t[1] for t in ticks], fontsize=7)
    ax.invert_yaxis(); ax.set_ylim(yy, -1)
    ax.set_xlabel("Heat-load coefficient per SD (outcome units; 95% block-bootstrap interval)")
    ax.set_title(f"Heat-load coefficient across {len(hl)} specifications (plus northness)", loc="left", fontsize=10)
    fig.text(0, -0.02, "Blue: registered estimates. Grey: northness (opposite meaning). Outcomes differ in units, so compare signs and intervals, not sizes.\n"
             "Jasper 2024, retrospective associations, not causal effects.", fontsize=7, color=INK2)
    fig.savefig(out / "figures" / "q2_spec_curve.png"); plt.close(fig)
    return res


# ---------------------------------------------------------------- 5. seed-distance sign

def seed(out: Path) -> dict:
    d, m = data()
    z = heat_frame(m)
    z["nbr_gain_2026"] = z.nbr_2026 - z.nbr_post
    z["nbr_drop"] = z.nbr_pre - z.nbr_post
    z["nbr_change_24_25"] = z.nbr_2025 - z.nbr_2024
    z["further_decline_2025"] = (z.nbr_2025 < z.nbr_2024 - 0.02).astype(int)
    z["ndvi_ratio_2026"] = (z.ndvi_2026 - z.ndvi_post) / (z.ndvi_pre - z.ndvi_post)
    z["neg_deficit_2026_adj"] = -z.deficit_2026_adj
    z["dist_bin"] = pd.cut(z.seed_source_dist_m, [-1, 50, 150, 300, 500, 5000], labels=["0-50", "50-150", "150-300", "300-500", ">500"])
    z["dnbr_decile"] = pd.qcut(z.dnbr_x1000, 10, labels=False)
    res = {"status": STATUS, "definition": "seed_source_dist_m = distance from the cell to the nearest 20 m pixel that was forest in 2021 with dNBR < 270 (package README)"}
    # 1. the reversal itself
    res["ols_log_seed"] = {
        "ratio_2026": ols_coef(z, C.TARGET, HEAT_COLS, "logseed", draws=1000),
        "ratio_2026_plus_clear_moist": ols_coef(z, C.TARGET, HEAT_COLS + ["clear_obs_2024", "clear_obs_2023", "gs_cmi_anom_2025_mm"], "logseed", draws=1000),
        "ratio_2026_block_fe": ols_coef(z, C.TARGET, HEAT_COLS, "logseed", draws=1000, fe="block_2km_merged"),
        "ratio_2026_dnbr_decile_fe": ols_coef(z, C.TARGET, HEAT_COLS, "logseed", draws=1000, fe="dnbr_decile"),
        "nbr_gain_2026": ols_coef(z, "nbr_gain_2026", HEAT_COLS, "logseed", draws=1000),
        "ratio_2026_ctrl_post_nbr": ols_coef(z, C.TARGET, HEAT_COLS + ["nbr_post", "nbr_pre"], "logseed", draws=1000),
        "nbr_gain_2026_ctrl_post_nbr": ols_coef(z, "nbr_gain_2026", HEAT_COLS + ["nbr_post", "nbr_pre"], "logseed", draws=1000),
        "nbr_2026_level_ctrl_post": ols_coef(z, "nbr_2026", HEAT_COLS + ["nbr_post"], "logseed", draws=1000),
        "neg_deficit_2026_adj": ols_coef(z, "neg_deficit_2026_adj", HEAT_COLS, "logseed", draws=1000),
        "ndvi_ratio_2026": ols_coef(z[np.isfinite(z.ndvi_ratio_2026) & z.ndvi_ratio_2026.between(-2, 3)], "ndvi_ratio_2026", HEAT_COLS, "logseed", draws=1000),
        "nbr_change_2024_2025": ols_coef(z, "nbr_change_24_25", HEAT_COLS, "logseed", draws=1000),
        "unit": "per SD of log(1 + seed distance); positive = farther cells did better",
    }
    for k, v in res["ols_log_seed"].items():
        if isinstance(v, dict):
            log(f"  log seed -> {k:30s} {v['per_sd']:+.4f} ({v['lo']:+.4f} to {v['hi']:+.4f})")
    # 2. what seed distance travels with
    cor_cols = ["dnbr_x1000", "nbr_drop", "nbr_post", "ndvi_post", "ndvi_2023", "elevation_m", "heat_load_index", "scanfi2020_pine_share",
                "scanfi2020_age_years", "nb300_hi", "clear_obs_2024", "gs_cmi_anom_2025_mm", C.TARGET, "nbr_gain_2026"]
    res["spearman_with_seed_distance"] = {c: float(z[[c, "seed_source_dist_m"]].corr("spearman").iloc[0, 1]) for c in cor_cols}
    # 3. binned profile within severity
    prof = z.groupby(["severity_class_cfs", "dist_bin"], observed=True).agg(
        cells=(C.TARGET, "size"), ratio_mean=(C.TARGET, "mean"), nbr_gain_mean=("nbr_gain_2026", "mean"), nbr_drop_mean=("nbr_drop", "mean"),
        dnbr_mean=("dnbr_x1000", "mean"), nbr_2024=("nbr_2024", "mean"), nbr_2025=("nbr_2025", "mean"), nbr_2026=("nbr_2026", "mean"),
        nbr_2023=("nbr_2023", "mean"), further_decline_2025=("further_decline_2025", "mean"), pine_share=("scanfi2020_pine_share", "mean"),
        ndvi_post=("ndvi_post", "mean")).reset_index()
    res["profile_by_severity_and_distance"] = prof.to_dict("records")
    # 4. delayed decline (edge mortality) and the ratio denominator
    near = z.seed_source_dist_m < z.groupby("severity_class_cfs").seed_source_dist_m.transform("median")
    res["near_vs_far_within_severity"] = []
    for s, f in z.groupby("severity_class_cfs"):
        n = near.loc[f.index]
        res["near_vs_far_within_severity"].append({
            "severity": s, "cells": int(len(f)),
            "near_further_decline_2025": float(f[n].further_decline_2025.mean()), "far_further_decline_2025": float(f[~n].further_decline_2025.mean()),
            "near_nbr_drop": float(f[n].nbr_drop.mean()), "far_nbr_drop": float(f[~n].nbr_drop.mean()),
            "near_ratio": float(f[n][C.TARGET].mean()), "far_ratio": float(f[~n][C.TARGET].mean()),
            "near_nbr_gain": float(f[n].nbr_gain_2026.mean()), "far_nbr_gain": float(f[~n].nbr_gain_2026.mean()),
            "near_nbr_2026": float(f[n].nbr_2026.mean()), "far_nbr_2026": float(f[~n].nbr_2026.mean())})
    # 5. contrast within dNBR decile x pine tercile x block (finest matching): far-minus-near via within-stratum OLS
    z["pine_t"] = pd.qcut(z.scanfi2020_pine_share.rank(method="first"), 3, labels=["low", "mid", "high"])
    z["far"] = (~near).astype(float)
    z["stratum"] = z.dnbr_decile.astype(str) + "_" + z.pine_t.astype(str)
    res["far_minus_near_fine_strata"] = {
        "ratio_2026_dnbr_decile_x_pine": ols_coef(z, C.TARGET, ["far", "ndvi_2023", "elevation_m", "heat_load_index"], "far", draws=1000, fe="stratum"),
        "nbr_gain_dnbr_decile_x_pine": ols_coef(z, "nbr_gain_2026", ["far", "ndvi_2023", "elevation_m", "heat_load_index"], "far", draws=1000, fe="stratum"),
        "ratio_2026_by_pine_tercile": {t: ols_coef(z[z.pine_t == t], C.TARGET, ["far", "ndvi_2023", "elevation_m", "heat_load_index"], "far", draws=1000,
                                                   fe="dnbr_decile") for t in ("low", "mid", "high")},
        "unit": "far minus near indicator coefficient x SD of the indicator (so per_sd/0.5 ~ mean difference)",
    }
    # 6. cells that contain or touch surviving forest
    res["cells_with_seed_within_50m"] = float((z.seed_source_dist_m <= 50).mean())
    res["interpretation_checks"] = {
        "denominator": "If far cells only look better because their NBR drop is larger (ratio arithmetic), the sign should vanish for absolute NBR gain and for NBR 2026 level controlling NBR 2024.",
        "delayed_mortality": "If edge cells keep losing trees after the fire (scorched survivors dying in 2025), near cells should show more further decline in NBR from 2024 to 2025.",
        "serotiny": "Lodgepole pine reseeds from its own serotinous cones, so distance to outside seed sources should matter least where pine share is high.",
        "early_signal": "Two summers after the fire, NBR mainly measures herbs and shrubs, not tree seedlings, so a seed-dispersal effect may not be visible yet.",
    }
    jdump(res, out / "seed_distance.json")
    # figure: ratio and NBR gain by distance bin within severity, plus NBR trajectories
    plt = plt_setup()
    fig, axs = plt.subplots(1, 3, figsize=(11, 3.4))
    sev = ["Moderate", "High", "Extreme"]; cols = {"Moderate": AQUA, "High": ORANGE, "Extreme": BLUE}
    bins = ["0-50", "50-150", "150-300", "300-500", ">500"]
    for s in sev:
        f = prof[prof.severity_class_cfs == s].set_index("dist_bin").reindex(bins)
        ok = f.cells >= 100
        axs[0].plot(np.arange(5)[ok], f.ratio_mean[ok], "-o", color=cols[s], lw=2, ms=5, label=s, mec="white")
        axs[1].plot(np.arange(5)[ok], f.nbr_gain_mean[ok], "-o", color=cols[s], lw=2, ms=5, label=s, mec="white")
    for ax, t in zip(axs[:2], ["A  NBR recovery ratio 2026", "B  NBR gain 2024 to 2026 (not a ratio)"]):
        ax.set_xticks(range(5), bins); ax.set_xlabel("Distance to surviving forest, m"); ax.set_title(t, loc="left", fontsize=9)
    axs[0].legend(frameon=False, fontsize=7, title="Severity", title_fontsize=7)
    for s in sev:
        f = z[z.severity_class_cfs == s]; nn = near.loc[f.index]
        yrs = [2023, 2024, 2025, 2026]
        axs[2].plot(yrs, [f[nn][f"nbr_{y}"].mean() for y in yrs], "--", color=cols[s], lw=1.5)
        axs[2].plot(yrs, [f[~nn][f"nbr_{y}"].mean() for y in yrs], "-", color=cols[s], lw=2)
    axs[2].set_xticks([2023, 2024, 2025, 2026]); axs[2].set_title("C  Mean NBR, near (dashed) vs far (solid)", loc="left", fontsize=9)
    axs[2].set_ylabel("NBR")
    fig.text(0, -0.06, "Bins with fewer than 100 cells hidden. Near/far split at each severity class's median distance. Jasper 2024, 27,448 cells; retrospective.",
             fontsize=7, color=INK2)
    fig.savefig(out / "figures" / "seed_distance.png"); plt.close(fig)
    return res


# ---------------------------------------------------------------- 6. transfer with within-fire severity

def transfer_std(out: Path) -> dict:
    load.check_derived()
    tr = load.load_transfer(); che = load.load_chetamon()
    J, K = transfer_rows(tr, che)
    F = C.FEATURES_TRANSFER
    yk = K.y_lag.to_numpy(); gk = K.block_2km_merged.to_numpy()

    def z(v, ref):
        return (v - ref.mean()) / ref.std()

    def pct(v):
        return pd.Series(v).rank(pct=True).to_numpy()
    variants = {
        "registered": ({}, "Registered TRANSFER-C22: raw dNBR"),
        "dnbr_z": ({"dnbr_x1000": z}, "dNBR as a z-score within each fire (the test asked for)"),
        "dnbr_pct": ({"dnbr_x1000": "pct"}, "dNBR as a percentile rank within each fire"),
        "dnbr_ndvi_post_z": ({"dnbr_x1000": z, "ndvi_post": z}, "dNBR and NDVI just after, z-scored within each fire"),
        "all_spectral_z": ({"dnbr_x1000": z, "ndvi_post": z, "ndvi_pre": z}, "dNBR, NDVI before and NDVI just after, z-scored within each fire"),
        "all_z": ({f: z for f in F}, "All 10 transfer factors z-scored within each fire"),
    }
    P = {}; rows = []
    for vid, (tfm, name) in variants.items():
        Jv, Kv = J[F].copy(), K[F].copy()
        for f, fn in tfm.items():
            if fn == "pct":
                Jv[f] = pct(J[f].to_numpy()); Kv[f] = pct(K[f].to_numpy())
            else:
                Jv[f] = fn(J[f], J[f]); Kv[f] = fn(K[f], K[f])
        clf = M.gbm_classifier().fit(Jv.to_numpy(float), J.y_lag)
        p = clf.predict_proba(Kv.to_numpy(float))[:, 1]
        cv = M.run_classifier(J.assign(**{c: Jv[c] for c in F}), F, with_shap=False, with_rf=False)
        cut = cv["metrics_main"]["cutoff"]
        P[vid] = p
        r = {"id": vid, "name": name, "auc": float(roc_auc_score(yk, p)), "auc_ci": auc_ci(yk, p, gk),
             "jasper_cv_auc": float(cv["metrics_main"]["auc"]), "flagged_share_at_jasper_oof_cutoff": float((p >= cut).mean()),
             "top25": top_share(yk, p),
             "brier": float(np.mean((p - yk) ** 2))}
        if vid != "registered":
            r["minus_registered"] = paired(yk, p, P["registered"], gk)
        rows.append(r)
        log(f"  {vid:18s} Chetamon AUC {r['auc']:.4f} ({r['auc_ci']['lo']:.4f}-{r['auc_ci']['hi']:.4f}), flagged {r['flagged_share_at_jasper_oof_cutoff']:.3f}")
    sev_cmp = {"jasper": {"mean": float(J.dnbr_x1000.mean()), "sd": float(J.dnbr_x1000.std()), "median": float(J.dnbr_x1000.median())},
               "chetamon": {"mean": float(K.dnbr_x1000.mean()), "sd": float(K.dnbr_x1000.std()), "median": float(K.dnbr_x1000.median())},
               "ndvi_post": {"jasper_median": float(J.ndvi_post.median()), "chetamon_median": float(K.ndvi_post.median())}}
    # severity-only ranking inside Chetamon (how much ranking the label leaves to severity)
    sev_only = float(roc_auc_score(yk, K.dnbr_x1000))
    res = {"status": STATUS + "; zero-shot transfer except that standardizing uses Chetamon's own predictor distribution (no labels)",
           "endpoint": "bottom 25% of the summer-2024 NBR recovery ratio within severity class (Chetamon labels unchanged; class cut-offs use absolute dNBR as registered)",
           "cells": {"jasper": int(len(J)), "chetamon": int(len(K)), "chetamon_blocks": int(len(np.unique(gk)))},
           "severity_distributions": sev_cmp, "chetamon_auc_of_raw_dnbr_alone": sev_only, "rows": rows,
           "note": "Within-fire z-scores use each fire's own mean and SD over the scored cells; this uses Chetamon's unlabelled predictor distribution, which is available at issue time."}
    jdump(res, out / "transfer_std.json")
    return res


# ---------------------------------------------------------------- 7. SHAP dependence for heat load

def shap_heat(out: Path) -> dict:
    import shap
    d, m = data()
    F = C.FEATURES_JASPER; X = m[F].to_numpy(float); y = m.y_lag.to_numpy(); g = m.block_2km_merged.to_numpy()
    yr = m[C.TARGET].to_numpy(float)
    j = F.index("heat_load_index")
    sv_c = np.zeros(len(m)); sv_r = np.zeros(len(m)); fold = np.zeros(len(m), int)
    for k, (tr, te) in enumerate(M.folds(g)):
        log(f"SHAP fold {k + 1}/10")
        gb = M.gbm_classifier().fit(X[tr], y[tr])
        sv_c[te] = M.tree_shap(shap.TreeExplainer(gb), X[te])[:, j]
        gr = M.gbm_regressor().fit(X[tr], yr[tr])
        sv_r[te] = M.tree_shap(shap.TreeExplainer(gr), X[te])[:, j]
        fold[te] = k
    h = m.heat_load_index.to_numpy()
    edges = np.quantile(h, np.linspace(0, 1, 21))
    b = np.clip(np.searchsorted(edges, h, side="right") - 1, 0, 19)
    curve = []
    for i in range(20):
        s = b == i
        # spread across fold models: the bin mean per fold
        fm_c = [sv_c[s & (fold == k)].mean() for k in range(10) if (s & (fold == k)).sum() >= 20]
        fm_r = [sv_r[s & (fold == k)].mean() for k in range(10) if (s & (fold == k)).sum() >= 20]
        curve.append({"heat_load_lo": float(edges[i]), "heat_load_hi": float(edges[i + 1]), "heat_load_mid": float(np.median(h[s])), "cells": int(s.sum()),
                      "shap_risk_logodds_mean": float(sv_c[s].mean()), "shap_risk_fold_min": float(min(fm_c)), "shap_risk_fold_max": float(max(fm_c)),
                      "shap_ratio_mean": float(sv_r[s].mean()), "shap_ratio_fold_min": float(min(fm_r)), "shap_ratio_fold_max": float(max(fm_r))})
    rank = {"risk": int((np.abs(sv_c) > 0).sum())}
    pd.DataFrame({"cell_id": m.cell_id, "heat_load_index": h, "shap_risk_logodds": sv_c, "shap_ratio": sv_r, "clear_obs_2024": m.clear_obs_2024,
                  "fold": fold}).to_csv(out / "shap_heat_cells.csv.gz", index=False, float_format="%.6g")
    from scipy.stats import spearmanr
    res = {"status": STATUS, "models": "RETRO-J24 boosted classifier (log-odds SHAP) and boosted recovery-ratio regressor (ratio-unit SHAP), each from its out-of-fold model (cell predicted by the fold model that did not see its block)",
           "mean_abs_shap": {"risk_logodds": float(np.abs(sv_c).mean()), "ratio": float(np.abs(sv_r).mean())},
           "spearman_heat_vs_shap": {"risk": float(spearmanr(h, sv_c)[0]), "ratio": float(spearmanr(h, sv_r)[0])},
           "spearman_clear_obs_2024_vs_heat": float(spearmanr(h, m.clear_obs_2024)[0]),
           "top_minus_bottom_bin": {"risk_logodds": curve[-1]["shap_risk_logodds_mean"] - curve[0]["shap_risk_logodds_mean"],
                                    "ratio": curve[-1]["shap_ratio_mean"] - curve[0]["shap_ratio_mean"]},
           "curve_20_quantile_bins": curve,
           "reading": "SHAP shows how the fitted model uses heat load given the other 42 factors (including clear-view counts and neighbourhood terms); it is not a causal effect."}
    jdump(res, out / "shap_heat.json")
    plt = plt_setup()
    fig, axs = plt.subplots(1, 2, figsize=(10.4, 3.6), gridspec_kw={"wspace": .38})
    rng = np.random.default_rng(42); s = rng.choice(len(h), 6000, replace=False)
    for ax, v, key, lab, ttl in [(axs[0], sv_c, "risk", "SHAP value for heat load\n(log-odds of slow recovery)", "A  Slow-recovery risk model"),
                                 (axs[1], sv_r, "ratio", "SHAP value for heat load\n(NBR recovery ratio units)", "B  Recovery-ratio model")]:
        sc = ax.scatter(h[s], v[s], c=m.clear_obs_2024.to_numpy()[s], cmap="Blues", vmin=0, s=3, alpha=.6, lw=0, rasterized=True)
        mid = [c["heat_load_mid"] for c in curve]
        ax.fill_between(mid, [c[f"shap_{key if key == 'ratio' else 'risk'}_fold_min"] for c in curve],
                        [c[f"shap_{key if key == 'ratio' else 'risk'}_fold_max"] for c in curve], color=ORANGE, alpha=.25, lw=0)
        ax.plot(mid, [c["shap_risk_logodds_mean" if key == "risk" else "shap_ratio_mean"] for c in curve], color=ORANGE, lw=2)
        ax.axhline(0, color=INK, lw=.7); ax.set_xlabel("Heat load index (corrected, McCune 2007 fold)"); ax.set_ylabel(lab, fontsize=8)
        ax.set_title(ttl, loc="left", fontsize=9)
    cb = fig.colorbar(sc, ax=axs, fraction=.025, pad=.02); cb.set_label("Clear views 2024", fontsize=7)
    fig.text(0, -0.08, "Dots: 6,000 random cells, coloured by clear satellite views in 2024. Orange line: mean in 20 equal-count bins; band: range of the 10 fold models' bin means.\n"
             "Out-of-fold TreeSHAP from the main models (43 factors). Jasper 2024, retrospective; describes the model, not a causal effect.", fontsize=7, color=INK2)
    fig.savefig(out / "figures" / "shap_heat_load.png"); plt.close(fig)
    return res


TASKS = {"replot_early": lambda out: plot_early(json.loads((out / "early_warning.json").read_text()), out), "confirm": confirm, "early_warning": early_warning, "lagmap": lagmap, "q2_robust": q2_robust, "seed": seed,
         "transfer_std": transfer_std, "shap_heat": shap_heat}


def main(argv) -> int:
    task = argv[1] if len(argv) > 1 else "all"
    out = Path(argv[2]) if len(argv) > 2 else OUT
    (out / "figures").mkdir(parents=True, exist_ok=True)
    todo = [t for t in TASKS if t != "replot_early"] if task == "all" else [task]
    for t in todo:
        t0 = time.time(); log(f"== {t}")
        TASKS[t](out)
        log(f"== {t} done in {time.time() - t0:.0f} s")
    if "confirm" in todo:
        r = json.loads((out / "confirm.json").read_text())
        return 0 if r["all_match"] else 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
