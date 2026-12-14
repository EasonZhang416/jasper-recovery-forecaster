"""Rebuild every file in site/data/ from the raw package: python -m pipeline.run"""
from __future__ import annotations

import json
import sys
import time

import numpy as np
import pandas as pd
import shapely
from shapely.geometry import mapping, shape

from . import config as C
from . import export as E
from sklearn.metrics import roc_auc_score

from . import evaluation as EV
from . import biodiversity, forecast, load, models, priority, scenarios, terrain, transfer

SEV_CODES = {s: i for i, s in enumerate(C.SEVERITY_ORDER)}
TOP_K = 8


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def perimeter(src, out_name: str, out) -> dict:
    gj = json.loads(src.read_text())
    geom = shapely.union_all([shape(f["geometry"]) for f in gj["features"]]).simplify(0.0001)

    def rnd(c):
        return [rnd(x) for x in c] if isinstance(c[0], (list, tuple)) else [round(c[0], 5), round(c[1], 5)]
    g = mapping(geom)
    g = {"type": g["type"], "coordinates": rnd(g["coordinates"])}
    (out / out_name).write_text(json.dumps({"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {}, "geometry": g}]}, separators=(",", ":")))
    return E._entry(out / out_name, "pipeline/run.py:perimeter", 1) | {"format": "geojson", "rounding_decimals": 5}


def grid_info(x: np.ndarray, y: np.ndarray, cell: float = 100.0) -> tuple[dict, np.ndarray, np.ndarray]:
    """Cells sit on a regular 100 m UTM 11N lattice; the app draws them as one small image."""
    from pyproj import Transformer
    x0, y0 = float(x.min() - cell / 2), float(y.max() + cell / 2)
    col = np.round((x - x0 - cell / 2) / cell).astype(int)
    row = np.round((y0 - cell / 2 - y) / cell).astype(int)
    cols, rows = int(col.max() + 1), int(row.max() + 1)
    x1, y1 = x0 + cols * cell, y0 - rows * cell
    tf = Transformer.from_crs("EPSG:32611", "EPSG:4326", always_xy=True)
    corners = [list(map(lambda v: round(v, 7), tf.transform(a, b))) for a, b in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    return {"crs": "EPSG:32611", "x0": x0, "y0": y0, "cell": cell, "cols": cols, "rows": rows, "corners": corners}, col, row


def value_scale(v: np.ndarray) -> float:
    """Smallest power-of-ten step that fits the values into int16."""
    mx = float(np.nanmax(np.abs(v))) if np.isfinite(v).any() else 1.0
    return float(10.0 ** np.ceil(np.log10(max(mx, 1e-9) / 32000)))


def eight_visits(out) -> dict:
    """Run experiments/dated_replay.py prepare -> issue -> score in separate processes and write
    the site's two files: the issue file (no outcomes) and the reveal file (outcomes, scores)."""
    import subprocess
    import tempfile
    from pathlib import Path
    res_dir = C.ROOT / "experiments" / "results" / "eight_visits"
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        py = [sys.executable, "-m", "experiments.dated_replay"]
        kw = dict(cwd=C.ROOT, check=True, capture_output=True, text=True)
        subprocess.run(py + ["prepare", "--issue-dir", str(t / "issue"), "--outcome-dir", str(t / "outcome")], **kw)
        subprocess.run(py + ["issue", "--issue-dir", str(t / "issue"), "--run", str(t / "run")], **kw)  # outcome dir is not passed
        subprocess.run(py + ["score", "--run", str(t / "run"), "--outcome-dir", str(t / "outcome")], **kw)
        v = subprocess.run([sys.executable, "-m", "experiments.verify_eight_visits", str(t / "run"), str(t / "outcome")], cwd=C.ROOT,
                           capture_output=True, text=True)
        if v.returncode:
            raise RuntimeError("eight-visit verification failed: " + v.stdout[-2000:])
        res_dir.mkdir(parents=True, exist_ok=True)
        for f in ("issue_manifest.json", "SEAL", "patches.csv", "patches.geojson", "issue_cells.csv", "scores.json", "patch_outcomes.csv", "budget.csv"):
            (res_dir / f).write_bytes((t / "run" / f).read_bytes())
        (res_dir / "outcomes.csv").write_bytes((t / "outcome" / "outcomes.csv").read_bytes())
        (res_dir / "verification.json").write_text(v.stdout)
    man = json.loads((res_dir / "issue_manifest.json").read_text())
    sc = json.loads((res_dir / "scores.json").read_text())
    gj = json.loads((res_dir / "patches.geojson").read_text())
    pt = pd.read_csv(res_dir / "patches.csv")
    po = pd.read_csv(res_dir / "patch_outcomes.csv").set_index("patch_id")

    def ring(geom):
        g = shape(geom); g = g if g.geom_type == "Polygon" else max(g.geoms, key=lambda q: q.area)
        return [[round(x, 5), round(y, 5)] for x, y in g.exterior.coords]
    rings = {f["properties"]["patch_id"]: ring(f["geometry"]) for f in gj["features"]}
    geometries = {f["properties"]["patch_id"]: f["geometry"] for f in gj["features"]}
    patches = [{"patch_id": r.patch_id, "label": f"{k + 1}. {int(r.area_ha)} ha at {r.visit_lat:.3f}° N, {abs(r.visit_lon):.3f}° W",
                "area_ha": int(r.area_ha), "early_signal_pct": round(float(r.early_signal_pct), 3), "road_m": round(float(r.road_m)),
                "road_covered": bool(r.road_covered), "visit_x": float(r.visit_x), "visit_y": float(r.visit_y), "geometry": geometries[r.patch_id], "ring": rings[r.patch_id]}
               for k, r in enumerate(pt.sort_values(["visit_y", "visit_x"], ascending=[False, True]).itertuples())]
    issue = {**{k: man[k] for k in ("status", "why", "protocol", "issue_date", "fire")}, "seal": (res_dir / "SEAL").read_text().strip(),
             "patches": patches, "patches_outside_road_coverage": int((~pt.road_covered).sum())}
    ex = sc["examples"]
    ex_text = " ".join(x for x in [
        f"Example success of the proposed rule: {ex['success']}." if ex["success"] else "The proposed rule had no useful visit, so there is no success to show.",
        f"Example miss: {ex['miss']}." if ex["miss"] else "",
        f"A simple strategy found a useful patch the proposed rule missed ({ex['simple_strategy_found']})." if ex["simple_strategy_found"] else "",
        f"Simple strategies with more useful visits than the proposed rule: {', '.join(ex['simple_strategy_wins'])}." if ex["simple_strategy_wins"] else ""] if x)
    reveal = {"status": sc["status"], "outcome_sha256": sc["outcome_file"], "seal": sc["seal"],
              "patches": {pid: {"useful": bool(r.useful), "unverified": bool(r.unverified), "deficit_cells": int(r.deficit_cells),
                                "verified_cells": int(r.verified_cells)} for pid, r in po.iterrows()},
              "patches_summary": sc["patches"], "selectors": {k: {kk: v[kk] for kk in ("requested", "selected", "verified", "hits", "misses", "unverified", "abstentions",
                                                                                           "yield_per_requested", "precision_selected", "precision_verified", "travel_tour_km")}
                                                              for k, v in sc["selectors"].items()},
              "random": {k: {kk: v[kk] for kk in ("hits_mean", "hits_mc_se", "hits_quantiles", "hits_distribution", "travel_tour_km_mean", "infeasible_draws")}
                         for k, v in sc["random"].items()},
              "constrained": sc["constrained_comparison"], "reading": sc["reading"], "examples_text": ex_text}
    ents = [E.write_json(out, "eight_visits_issue.json", issue, "experiments/dated_replay.py issue", len(patches), nd=5),
            E.write_json(out, "eight_visits_reveal.json", reveal, "experiments/dated_replay.py score", len(patches), nd=5)]
    return {"experiment": "EIGHT-VISIT-C22", "status": "exploratory", "seal": issue["seal"], "pick_hash": man["pick_hash"],
            "patches": sc["patches"], "selectors": reveal["selectors"], "random": reveal["random"],
            "examples": ex, "constrained": sc["constrained_comparison"], "protocol": man["protocol"], "results_dir": "experiments/results/eight_visits", "entries": ents}


def main() -> int:
    out = C.OUT
    out.mkdir(parents=True, exist_ok=True)
    np.random.seed(C.SEED)
    entries = []

    log("Loading and validating inputs")
    version = load.check_derived()
    d = load.load_jasper()
    m = load.model_rows(d, C.FEATURES_JASPER)
    pos = d.index.get_indexer(m.index)  # model row -> cell row
    n = len(d)
    clim = load.climate_scenarios()
    tr = load.load_transfer()
    che = load.load_chetamon()
    g = m.block_2km_merged.to_numpy()

    def full(vals, fill=np.nan):
        a = np.full(n, fill, float); a[pos] = vals; return a

    log("Lagging-risk models (block CV + TreeSHAP)")
    cls = models.run_classifier(m, C.FEATURES_JASPER, with_shap=True, keep_models=True)
    X = m[C.FEATURES_JASPER].to_numpy(float)
    imp = models.global_importance(cls["shap"], X, C.FEATURES_JASPER)
    top = [r["feature"] for r in imp[:TOP_K]]
    for q in ("lagging_q20", "lagging_q33"):
        mq = m.copy(); mq["y_lag"] = mq[q].astype(bool).astype(int)
        r = models.run_classifier(mq, C.FEATURES_JASPER, with_shap=False, with_rf=False)
        cls[f"sensitivity_{q}"] = {"main_auc": r["metrics_main"]["auc"], "lr_auc": r["metrics_lr"]["auc"]}
    y = cls["y"]; cutoff = cls["metrics_main"]["cutoff"]

    log("Recovery models (block CV)")
    reg = models.run_regressor(m, C.FEATURES_JASPER, C.TARGET, keep_models=True)

    log("Intervals (block bootstrap)")
    ci_cls = EV.classifier_intervals(y, cls["p_main"], cls["p_lr"], g, cutoff)
    ci_reg = EV.regressor_intervals(m[C.TARGET].to_numpy(float), reg["p_main"], reg["p_lin"], g)

    log("Benchmark ladder, buffered CV, label checks")
    ladder = EV.benchmark_ladder(m, cls["metrics_main"]["auc"], cls["p_main"])
    buffered = EV.buffered_cv(m, C.FEATURES_JASPER)
    nb_share = EV.neighbour_shares(m)
    lab_fold = EV.label_in_fold(m, C.FEATURES_JASPER)
    sev_auc = EV.by_severity(m, cls["p_main"])

    log("Methods-only comparison: adding first-summer (2025) images")
    c1 = models.run_classifier(m, C.FEATURES_ONE_SUMMER, with_shap=False, with_rf=False)
    r1 = models.run_regressor(m, C.FEATURES_ONE_SUMMER, C.TARGET, with_rf=False)
    one_summer = {"experiment": "UPDATE-J25", "issue_status": "retrospective first-summer update; never issued; not a historical warning",
                  "features_added": ["ndvi_2025", "nbr_2025"], "auc": c1["metrics_main"]["auc"],
                  "r2": r1["metrics_main"]["r2"], "rmse": r1["metrics_main"]["rmse"],
                  "note": "Needs a year of regrowth images, so it warns a year later than the main model."}

    log("As-of model: only inputs that were public by fall 2024")
    ca = models.run_classifier(m, C.FEATURES_AS_OF_FALL_2024, with_shap=False, with_rf=False)
    ra = models.run_regressor(m, C.FEATURES_AS_OF_FALL_2024, C.TARGET, with_rf=False)
    as_of = {"experiment": "ASOF-J24", "features_removed": C.POST_ORIGIN_FEATURES, "n_features": len(C.FEATURES_AS_OF_FALL_2024),
             "auc": ca["metrics_main"]["auc"], "precision": ca["metrics_main"]["precision"],
             "r2": ra["metrics_main"]["r2"],
             "auc_ci": EV.block_bootstrap(g, {"auc": lambda i: roc_auc_score(y[i], ca["p_main"][i])})["auc"],
             "still_uses_later_data": ["cell eligibility needs clear views in every summer 2023-2026",
                                       "fire perimeter is NBAC version 20260513"],
             "note": "Drops SCANFI v2 (released Feb 2026) and Daymet 2024-2025 (released Sep 2025 and later)."}
    fs = [f for f in C.FEATURES_JASPER if f != "gs_cmi_anom_2025_mm"]
    cs = models.run_classifier(m, fs, with_shap=False, with_rf=False)
    no_2025 = {"feature_removed": "gs_cmi_anom_2025_mm", "auc": cs["metrics_main"]["auc"]}

    log("What-if cases (same fold models as the map)")
    scen = scenarios.run(d, m, cls, reg)
    for j, case in enumerate(scen["cases"]):
        pj = np.clip(cls["p_main"] + scen["d_prob"][:, j], 0, 1)
        case["flagged_share"] = float((pj >= cutoff).mean())

    log("Forecast 2027-2030 and backtests")
    fc = forecast.run(d, che)

    log("Replanting priority")
    pr = priority.run(d, full(cls["p_main"]))

    log("Transfer test (Chetamon 2022) and controlled comparison")
    tf = transfer.run(tr, che)
    tf["controlled_comparison"] = transfer.controlled_comparison(tr, che)

    log("Biodiversity records, stress tests and terrain checks")
    bio = biodiversity.run(m, pd.Series(pr["road_dist_m"][pos]))
    arith = EV.arithmetic_variants(m)
    stress = {
        "main_block_cv": EV.full_class_report(y, cls["p_main"], g),
        "as_of_block_cv": EV.full_class_report(y, ca["p_main"], g),
        "arithmetic_rank_within_class": EV.full_class_report(y, EV.arith_rank_within_class(m), g),
        "northing_holdouts_main": EV.northing_holdouts(m, C.FEATURES_JASPER),
        "northing_holdouts_as_of": EV.northing_holdouts(m, C.FEATURES_AS_OF_FALL_2024),
        "absolute_nbr_target": EV.absolute_nbr_target(m, C.FEATURES_JASPER, cls["p_main"]),
    }
    terr = EV.heat_load_terrain(m)
    from scipy.spatial import cKDTree
    extra = pd.read_csv(C.DERIVED / "issue_time_fall2024_extra_cells.csv")
    dx = cKDTree(extra[["x_utm", "y_utm"]].to_numpy(float)).query(m[["x_utm", "y_utm"]].to_numpy(float))[0]
    dated = {"status": "not built: the retrospective benchmark (RETRO-J24) is shipped with this limitation",
             "fall2024_issue_universe_extra_cells": int(len(extra)),
             "labelled_cells_within_300m_of_extra": int((dx <= 300).sum()), "labelled_cells_within_600m_of_extra": int((dx <= 600).sum()),
             "missing_inputs": ["fire perimeter as archived in fall 2024 (the package has NBAC version 20260513 only)",
                                "a training fire whose outcomes were observable by fall 2024 and is not the test fire",
                                "an untouched test fire, chosen by the team before its outcomes are opened"],
             "note": "Neighbourhood predictors are computed over the released cells, which the 2025-2026 image rule selected; at a fall-2024 issue these 22 extra cells would also count."}

    log("Writing packs")
    S = "pipeline/run.py"
    core = E.Pack("core", S, n)
    core.add("lon", d.lon, "int32", 1e-6, "degrees")
    core.add("lat", d.lat, "int32", 1e-6, "degrees")
    grid, gcol, grow = grid_info(d.x_utm.to_numpy(float), d.y_utm.to_numpy(float))
    core.add("col", gcol, "int16")
    core.add("row", grow, "int16")
    core.add("severity", d.severity_class_cfs.map(SEV_CODES), "uint8")
    core.add("ndvi_2026", d.ndvi_2026, "int16", 1e-3, "NDVI")
    core.add("gap_adj_2026", d.gap_adj_2026, "int16", 1e-3, "NDVI")
    entries.append(core.write(out))

    rec = E.Pack("recovery", "pipeline/load.py", n)
    for y in C.YEARS_ALL:
        rec.add(f"ndvi_{y}", d[f"ndvi_{y}"], "int16", 1e-3, "NDVI")
    for y in C.YEARS_ALL:
        rec.add(f"nbr_{y}", d[f"nbr_{y}"], "int16", 1e-3, "NBR")
    for y in C.YEARS_POST:
        rec.add(f"gap_adj_{y}", d[f"gap_adj_{y}"], "int16", 1e-3, "NDVI")
        rec.add(f"ctrl_ndvi_{y}", d[f"ctrl_ndvi_{y}"], "int16", 1e-3, "NDVI")
    rec.add("ctrl_ndvi_2023", d.ctrl_ndvi_2023, "int16", 1e-3, "NDVI")
    entries.append(rec.write(out))

    risk = E.Pack("risk", "pipeline/models.py", n)
    risk.add("p_main", full(cls["p_main"]), "int16", 1e-4, "probability")
    risk.add("p_rf", full(cls["p_rf"]), "int16", 1e-4, "probability")
    risk.add("p_lr", full(cls["p_lr"]), "int16", 1e-4, "probability")
    risk.add("label", full(cls["y"]), "uint8")
    risk.add("fold", full(cls["fold"]), "uint8")
    risk.add("flag", full((cls["p_main"] >= cutoff).astype(float)), "uint8")
    risk.add("ratio_obs", d[C.TARGET], "int16", 1e-3, "ratio")
    risk.add("ratio_pred", full(reg["p_main"]), "int16", 1e-3, "ratio")
    entries.append(risk.write(out))

    ex = E.Pack("explain", "pipeline/models.py", n)
    for f in top:
        i = C.FEATURES_JASPER.index(f)
        ex.add(f"shap_{f}", full(cls["shap"][:, i]), "int16", 1e-4, "probability")
    other = cls["p_main"] - cls["shap_base_cell"] - cls["shap"][:, [C.FEATURES_JASPER.index(f) for f in top]].sum(1)
    ex.add("shap_other", full(other), "int16", 1e-4, "probability")
    ex.add("base", full(cls["shap_base_cell"]), "int16", 1e-4, "probability")
    for f in top:
        v = m[f].to_numpy(float)
        ex.add(f"value_{f}", full(v), "int16", value_scale(v), C.FEATURE_UNITS[f])
    entries.append(ex.write(out))

    fcp = E.Pack("forecast", "pipeline/forecast.py", n)
    for k, y in enumerate(C.FORECAST_YEARS):
        for q in ("q10", "q50", "q90"):
            fcp.add(f"{q}_{y}", fc[q][:, k], "int16", 1e-3, "NDVI")
    entries.append(fcp.write(out))

    sc = E.Pack("scenarios", "pipeline/scenarios.py", n)
    for j, case in enumerate(scen["cases"]):
        if case["seed_shift_m"] == 0:
            sc.add(f"dprob_{case['id']}", full(scen["d_prob"][:, j]), "int16", 1e-4, "probability")
    for k, v in scen["outside_local"].items():
        sc.add(f"outside_local_{k}", full(v.astype(float)), "uint8")
    entries.append(sc.write(out))

    pp = E.Pack("priority", "pipeline/priority.py", n)
    pp.add("risk_s", pr["risk_s"], "int16", 1e-4, "0-1")
    pp.add("seed_s", pr["seed_s"], "int16", 1e-4, "0-1")
    pp.add("access_s", pr["access_s"], "int16", 1e-4, "0-1")
    pp.add("road_dist_m", pr["road_dist_m"], "int16", 1.0, "m")
    pp.add("seed_dist_m", d.seed_source_dist_m, "int16", 1.0, "m")
    pp.add("cell_id", d.cell_id, "int32", 1.0, "package cell_id")
    entries.append(pp.write(out))

    K = tf["chetamon_cells"]
    ch = E.Pack("chetamon", "pipeline/transfer.py", len(K))
    ch.add("lon", K.lon, "int32", 1e-6, "degrees")
    ch.add("lat", K.lat, "int32", 1e-6, "degrees")
    cgrid, ccol, crow = grid_info(K.x_utm.to_numpy(float), K.y_utm.to_numpy(float))
    ch.add("col", ccol, "int16")
    ch.add("row", crow, "int16")
    ch.add("label", K.y_lag, "uint8")
    ch.add("p_main", tf["chetamon_p"], "int16", 1e-4, "probability")
    ch.add("ratio_obs", K.nbr_recovery_ratio_y2, "int16", 1e-3, "ratio")
    ch.add("ratio_pred", tf["chetamon_ratio_pred"], "int16", 1e-3, "ratio")
    ch.add("ratio_err", tf["chetamon_ratio_pred"] - K.nbr_recovery_ratio_y2.to_numpy(), "int16", 1e-3, "ratio")
    ch.add("flag", tf["chetamon_flag"], "uint8")  # declared Jasper out-of-fold cutoff (round 3, WP2)
    ch.add("cell_id", K.cell_id, "int32", 1.0, "package cell_id")
    entries.append(ch.write(out))

    entries.append(perimeter(C.JASPER_PERIMETER, "perimeter_jasper.geojson", out))
    entries.append(perimeter(C.CHETAMON_PERIMETER, "perimeter_chetamon.geojson", out))
    hs = terrain.run(out)
    entries.append(E._entry(out / "hillshade.png", "pipeline/terrain.py", None) | {"format": "png"})

    log("Eight-visit exploratory demo (sealed issue step, separate scoring process)")
    ev8 = eight_visits(out)
    entries.extend(ev8.pop("entries"))

    log("Writing report.json")
    sev_counts = d.severity_class_cfs.value_counts().to_dict()
    an = clim["anomaly_by_year_mm"]
    dry_rank = sorted(an, key=lambda k: an[k]).index(2025) + 1
    cell25 = m.gs_cmi_anom_2025_mm.to_numpy(float)
    report = {
        "release": {"id": C.RELEASE, "data_version": version["version"], "corrects": C.REFERENCE_SHA,
                    "derived_files": version["files"]},
        "experiments": C.EXPERIMENTS,
        "framing": {"id": "RETRO-J24", "name": "Retrospective reconstruction of the 2024 Jasper fire",
                    "plain": "The main model is rebuilt after the fact. Some of its inputs were published after the fire, so it shows what could be learned from this fire, not a warning that could have been issued in fall 2024.",
                    "input_releases": C.INPUT_RELEASES},
        "label": {"column": C.LABEL, "share": C.LABEL_SHARE,
                  "definition": "Bottom 25% of the 2026 NBR recovery ratio within each burn-severity class (cut-offs from all burned cells)"},
        "target": {"column": C.TARGET,
                   "definition": "(NBR 2026 - NBR 2024) / (NBR 2023 - NBR 2024): share of the fire's NBR drop regained by 2026"},
        "cells": {"total": n, "modelled": int(len(m)), "lagging": int(m.y_lag.sum()),
                  "blocks": int(d.block_2km_merged.nunique()), "severity": sev_counts,
                  "missing_filled_by_model": {f: int(m[f].isna().sum()) for f in C.FEATURES_JASPER if m[f].isna().any()}},
        "severity_codes": C.SEVERITY_ORDER,
        "models": {"main": "Gradient boosting (scikit-learn HistGradientBoosting)", "rf": "Random forest",
                   "lr": "Logistic regression", "linear": "Linear regression", "mean": "Training-fold mean"},
        "quoted_from_earlier_runs": {
            "first_version": {"features": C.FEATURES_FIRST_VERSION, "rf_auc": 0.873, "rf_r2": 0.6098,
                              "source": "pipeline run of 2026-12-08, commit c9a311a (random forest, 17 predictors)"},
            "pilot": {"rf_r2": 0.56, "linear_r2": 0.43,
                      "source": "data-package pilot of 2026-12-07 (scripts outside this repo)"},
            "note": "Quoted for history; not rebuilt by this pipeline."},
        "one_summer_comparison": one_summer,
        "as_of_fall_2024": as_of,
        "without_2025_weather": no_2025,
        "classifier": {"experiment": "RETRO-J24", "issue": "retrospective", "target_year": 2026,
                       "population": "labelled burned forest cells", "split": "10-fold spatial block CV (91 merged 2 km blocks)",
                       "features": C.FEATURES_JASPER, "main": cls["metrics_main"], "rf": cls["metrics_rf"],
                       "lr": cls["metrics_lr"], "intervals": ci_cls,
                       "sensitivity": {k: cls[f"sensitivity_{k}"] for k in ("lagging_q20", "lagging_q33")},
                       "label_cutoffs_from_training_folds": lab_fold,
                       "by_severity": sev_auc},
        "regressor": {k: reg[f"metrics_{k}"] for k in ("main", "rf", "linear", "mean")} | {"intervals": ci_reg},
        "benchmarks": ladder,
        "spatial": {"buffered": buffered, "neighbour_in_other_fold_share": nb_share,
                    "note": "Unbuffered folds let cells next to a test cell train the model; buffered scores drop the training cells within the buffer."},
        "importance": imp,
        "shap": {"top_features": top, "labels": {f: C.FEATURE_LABELS[f] for f in top},
                 "units": {f: C.FEATURE_UNITS[f] for f in top},
                 "fold_base": cls["shap_base"].tolist(),
                 "mean_predicted_risk": float(np.mean(cls["p_main"])),
                 "other_abs_median": float(np.median(np.abs(cls["p_main"] - cls["shap_base_cell"] - cls["shap"][:, [C.FEATURES_JASPER.index(f) for f in top]].sum(1)))),
                 "note": "TreeSHAP from the cross-validation model that predicted each cell, exact in log-odds, then rescaled per cell so the contributions add up to its probability minus the model's starting point (the probability at the average log-odds, lower than the average predicted risk). The rescaling is an approximation. The app shows the 8 strongest factors overall plus one bar for all other factors, so the bars add up exactly."},
        "forecast": {"years": C.FORECAST_YEARS, "features": forecast.STEP_FEATURES,
                     "training_rows": fc["training_rows"], "chetamon_cells_used": fc["chetamon_cells_used"],
                     "backtests": fc["backtests"], "coverage_by_horizon": fc["coverage_by_horizon"],
                     "untested_horizons": fc["untested_horizons"], "horizon_support": fc["horizon_support"],
                     "stage_median_increment": fc["stage_median_increment"], "chetamon_cohort": fc["chetamon_cohort"],
                     "training_rows_used": fc["training_rows_used"], "experiment": "FORECAST-BACKTEST",
                     "curve_full_fit": fc["curve_full_fit"], "segments": fc["segments"],
                     "curve_note": "Saturating curve: next = current + k x (pre-fire - current), one k in [0, 1] fitted by least squares on each origin's training transitions; fallback stage increment if unidentifiable.",
                     "extrapolation_note": "2029 and 2030 are recursive extrapolations: no history tests Jasper's stages 5-6 and the band's calibration there is unknown.",
                     "median_by_year": {str(y): float(np.nanmedian(fc["q50"][:, k])) for k, y in enumerate(C.FORECAST_YEARS)},
                     "observed_median": {str(y): float(d[f"ndvi_{y}"].median()) for y in range(2023, 2027)}},
        "scenarios": {"cases": scen["cases"], "reference": scen["reference"], "climate": clim,
                      "moisture": scen["climate"], "checks": scen["checks"], "method": scen["method"],
                      "summer_2025": {"area_anomaly_mm": an[2025], "rank_driest_of": [dry_rank, len(an)],
                                      "cell_anomaly_range_mm": [float(np.nanmin(cell25)), float(np.nanmax(cell25))],
                                      "cell_anomaly_mean_mm": float(np.nanmean(cell25)),
                                      "cells_below_normal_share": float(np.nanmean(cell25 < 0)),
                                      "corr_with_elevation": float(np.corrcoef(m.gs_cmi_anom_2025_mm, m.elevation_m)[0, 1]),
                                      "era5_jja_precip_pct": clim["era5_jja_precip_pct_of_mean"].get(2025)}},
        "priority": pr["info"] | {"name": "Field-visit ranking (places to check, not a planting plan)",
                                  "eligible": "burned forest cells with a risk value (labelled cells)",
                                  "eligible_cells": int(np.isfinite(pr["risk_s"]).sum()),
                                  "access_is": "travel proxy: distance to the nearest mapped road or trail (CanVec 2018), not travel time or permission",
                                  "experiment": "RETRO-J24",
                                  "default_weights": {"risk": 1, "seed": 1, "access": 1},
                                  "ties_at_one": {k: int((pr[k] >= 1 - 1e-9).sum()) for k in ("risk_s", "seed_s", "access_s")},
                                  "min_separation_m": 500},
        "transfer": {k: v for k, v in tf.items() if k.startswith(("class_", "reg_", "n_", "features", "median_", "controlled",
                                                                  "experiment", "cohort", "seed_parent", "adaptation", "exclusion",
                                                                  "label_cutoffs", "chetamon_flagged", "threshold"))},
        "biodiversity": bio,
        "arithmetic_benchmarks": arith,
        "stress_tests": stress,
        "terrain_heat_load": terr,
        "dated_replay": dated,
        "eight_visits": ev8,
        "hillshade": hs,
        "grid": grid, "grid_chetamon": cgrid,
        "gap_adj_median": {str(y): float(d[f"gap_adj_{y}"].median()) for y in C.YEARS_POST},
    }
    entries.append(E.write_json(out, "report.json", report, "pipeline/run.py"))
    E.write_manifest(out, entries, {"cells": n, "label": C.LABEL, "target": C.TARGET, "release": C.RELEASE,
                                    "data_version": version["version"], "corrects": C.REFERENCE_SHA,
                                    "features": C.FEATURES_JASPER})
    total_first = sum(e["bytes"] for e in entries if e["file"] in ("core.bin", "perimeter_jasper.geojson", "report.json"))
    log(f"Done. {len(entries)} files; first-view data {total_first / 1e6:.2f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
