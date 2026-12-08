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
from . import forecast, load, models, priority, scenarios, terrain, transfer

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


def main() -> int:
    out = C.OUT
    out.mkdir(parents=True, exist_ok=True)
    np.random.seed(C.SEED)
    entries = []

    log("Loading and validating inputs")
    d = load.load_jasper()
    m = load.model_rows(d, C.FEATURES_JASPER)
    pos = d.index.get_indexer(m.index)  # model row -> cell row
    n = len(d)
    clim = load.climate_scenarios()
    tr = load.load_transfer()
    che = pd.read_csv(C.RAW / "chetamon_100m_forest_cells_analysis.csv")

    def full(vals, fill=np.nan):
        a = np.full(n, fill, float); a[pos] = vals; return a

    log("Lagging-risk models (block CV + TreeSHAP)")
    cls = models.run_classifier(m, C.FEATURES_JASPER, with_shap=True)
    X = m[C.FEATURES_JASPER].to_numpy(float)
    imp = models.global_importance(cls["shap"], X, C.FEATURES_JASPER)
    top = [r["feature"] for r in imp[:TOP_K]]
    for q in ("lagging_q20", "lagging_q33"):
        mq = m.copy(); mq["y_lag"] = mq[q].astype(bool).astype(int)
        r = models.run_classifier(mq, C.FEATURES_JASPER, with_shap=False, with_rf=False)
        cls[f"sensitivity_{q}"] = {"main_auc": r["metrics_main"]["auc"], "lr_auc": r["metrics_lr"]["auc"]}

    log("Methods-only comparison: adding first-summer (2025) images")
    m1 = load.model_rows(d, C.FEATURES_ONE_SUMMER)
    c1 = models.run_classifier(m1, C.FEATURES_ONE_SUMMER, with_shap=False, with_rf=False)
    r1 = models.run_regressor(m1, C.FEATURES_ONE_SUMMER, C.TARGET, with_rf=False)
    one_summer = {"features_added": ["ndvi_2025", "nbr_2025"], "auc": c1["metrics_main"]["auc"],
                  "r2": r1["metrics_main"]["r2"], "rmse": r1["metrics_main"]["rmse"],
                  "note": "Needs a year of regrowth images, so it warns a year later than the main model."}

    log("Methods-only comparison: fall-2024 information only (no summer 2025 weather)")
    fs = [f for f in C.FEATURES_JASPER if f != "gs_cmi_anom_2025_mm"]
    cs = models.run_classifier(m, fs, with_shap=False, with_rf=False)
    rs = models.run_regressor(m, fs, C.TARGET, with_rf=False)
    fall_2024 = {"feature_removed": "gs_cmi_anom_2025_mm", "auc": cs["metrics_main"]["auc"],
                 "precision": cs["metrics_main"]["precision"], "r2": rs["metrics_main"]["r2"],
                 "note": "Same model without summer 2025 dryness: a warning from information available in fall 2024 only."}

    log("Recovery models (block CV)")
    reg = models.run_regressor(m, C.FEATURES_JASPER, C.TARGET)

    log("Full-data fits for what-if cases")
    clf_full = models.full_fit_classifier(m, C.FEATURES_JASPER)
    reg_full = models.full_fit_regressor(m, C.FEATURES_JASPER, C.TARGET)
    scen = scenarios.run(m, clf_full, reg_full, clim)

    log("Forecast 2027-2030 and backtests")
    fc = forecast.run(d, che)

    log("Replanting priority")
    pr = priority.run(d, full(cls["p_main"]))

    log("Transfer test (Chetamon 2022)")
    tf = transfer.run(tr)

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
    risk.add("ratio_obs", d[C.TARGET], "int16", 1e-3, "ratio")
    risk.add("ratio_pred", full(reg["p_main"]), "int16", 1e-3, "ratio")
    entries.append(risk.write(out))

    ex = E.Pack("explain", "pipeline/models.py", n)
    for f in top:
        i = C.FEATURES_JASPER.index(f)
        ex.add(f"shap_{f}", full(cls["shap"][:, i]), "int16", 1e-4, "probability")
    for f in top:
        ex.add(f"value_{f}", full(m[f].to_numpy(float)), "float32", 1.0, C.FEATURE_UNITS[f])
    entries.append(ex.write(out))

    fcp = E.Pack("forecast", "pipeline/forecast.py", n)
    for k, y in enumerate(C.FORECAST_YEARS):
        for q in ("q10", "q50", "q90"):
            fcp.add(f"{q}_{y}", fc[q][:, k], "int16", 1e-3, "NDVI")
    entries.append(fcp.write(out))

    sc = E.Pack("scenarios", "pipeline/scenarios.py", n)
    for j, case in enumerate(scen["cases"]):
        sc.add(f"dprob_{case['id']}", full(scen["d_prob"][:, j]), "int16", 1e-4, "probability")
        sc.add(f"dndvi_{case['id']}", full(scen["d_ndvi"][:, j]), "int16", 1e-4, "NDVI")
    entries.append(sc.write(out))

    pp = E.Pack("priority", "pipeline/priority.py", n)
    pp.add("risk_s", pr["risk_s"], "int16", 1e-4, "0-1")
    pp.add("seed_s", pr["seed_s"], "int16", 1e-4, "0-1")
    pp.add("access_s", pr["access_s"], "int16", 1e-4, "0-1")
    pp.add("road_dist_m", pr["road_dist_m"], "int16", 1.0, "m")
    pp.add("seed_dist_m", d.seed_source_dist_m, "int16", 1.0, "m")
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
    entries.append(ch.write(out))

    entries.append(perimeter(C.JASPER_PERIMETER, "perimeter_jasper.geojson", out))
    entries.append(perimeter(C.CHETAMON_PERIMETER, "perimeter_chetamon.geojson", out))
    hs = terrain.run(out)
    entries.append(E._entry(out / "hillshade.png", "pipeline/terrain.py", None) | {"format": "png"})

    log("Writing report.json")
    sev_counts = d.severity_class_cfs.value_counts().to_dict()
    report = {
        "label": {"column": C.LABEL, "share": C.LABEL_SHARE,
                  "definition": "Bottom 25% of the 2026 NBR recovery ratio within each burn-severity class"},
        "target": {"column": C.TARGET,
                   "definition": "(NBR 2026 - NBR 2024) / (NBR 2023 - NBR 2024): share of the fire's NBR drop regained by 2026"},
        "cells": {"total": n, "modelled": int(len(m)), "lagging": int(m.y_lag.sum()),
                  "blocks": int(d.block_2km_merged.nunique()), "severity": sev_counts},
        "severity_codes": C.SEVERITY_ORDER,
        "models": {"main": "Gradient boosting (scikit-learn HistGradientBoosting)", "rf": "Random forest",
                   "lr": "Logistic regression", "linear": "Linear regression", "mean": "Training-fold mean"},
        "first_version": {"features": C.FEATURES_FIRST_VERSION, "rf_auc": 0.873, "rf_r2": 0.6098,
                          "note": "Random forest with 17 predictors, pipeline run of 2026-12-08 (commit c9a311a)"},
        "one_summer_comparison": one_summer,
        "fall_2024_only": fall_2024,
        "classifier": {"features": C.FEATURES_JASPER, "main": cls["metrics_main"], "rf": cls["metrics_rf"],
                       "lr": cls["metrics_lr"],
                       "sensitivity": {k: cls[f"sensitivity_{k}"] for k in ("lagging_q20", "lagging_q33")}},
        "regressor": {k: reg[f"metrics_{k}"] for k in ("main", "rf", "linear", "mean")},
        "pilot": {"rf_r2": 0.56, "linear_r2": 0.43},
        "importance": imp,
        "shap": {"top_features": top, "labels": {f: C.FEATURE_LABELS[f] for f in top},
                 "units": {f: C.FEATURE_UNITS[f] for f in top},
                 "fold_base": cls["shap_base"].tolist(),
                 "note": "TreeSHAP from the cross-validation model that predicted each cell, computed in log-odds and rescaled so each cell's contributions add up to its probability minus the baseline (that model's average prediction)."},
        "forecast": {"years": C.FORECAST_YEARS, "features": forecast.STEP_FEATURES,
                     "training_rows": fc["training_rows"], "backtest_jasper": fc["backtest_jasper"],
                     "backtest_chetamon": fc["backtest_chetamon"],
                     "median_by_year": {str(y): float(np.median(fc["q50"][:, k])) for k, y in enumerate(C.FORECAST_YEARS)},
                     "observed_median": {str(y): float(d[f"ndvi_{y}"].median()) for y in range(2023, 2027)}},
        "scenarios": {"cases": scen["cases"], "reference": scen["reference"], "climate": clim},
        "priority": pr["info"] | {"default_weights": {"risk": 1, "seed": 1, "access": 1}},
        "transfer": {k: v for k, v in tf.items() if k.startswith(("class_", "reg_", "n_", "features"))},
        "hillshade": hs,
        "grid": grid, "grid_chetamon": cgrid,
        "gap_adj_median": {str(y): float(d[f"gap_adj_{y}"].median()) for y in C.YEARS_POST},
    }
    entries.append(E.write_json(out, "report.json", report, "pipeline/run.py"))
    E.write_manifest(out, entries, {"cells": n, "label": C.LABEL, "target": C.TARGET})
    total_first = sum(e["bytes"] for e in entries if e["file"] in ("core.bin", "perimeter_jasper.geojson", "report.json"))
    log(f"Done. {len(entries)} files; first-view data {total_first / 1e6:.2f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
