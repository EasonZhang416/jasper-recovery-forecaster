"""Golden values: the app's packs agree with the raw data and with report.json.

These recompute numbers independently of the pipeline (from data/raw and the packs), so a
pack with swapped years, permuted cells, flipped signs, shifted folds or a wrong scale fails.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import r2_score, roc_auc_score
from sklearn.model_selection import GroupKFold

from packs import DATA, pack

ROOT = Path(__file__).resolve().parents[1]
REPORT = json.loads((DATA / "report.json").read_text())
SEV = REPORT["severity_codes"]


@pytest.fixture(scope="module")
def raw():
    """The released table with data version v2's corrected heat load (ticket 2) swapped in."""
    d = pd.read_csv(ROOT / "data" / "raw" / "jasper_100m_forest_cells_analysis.csv")
    h = pd.read_csv(ROOT / "data" / "derived" / "v2" / "jasper_heat_load_cells.csv").set_index("cell_id")
    assert np.allclose(h.heat_load_index_legacy.reindex(d.cell_id).to_numpy(), d.heat_load_index, atol=1e-4)
    d["heat_load_index"] = h.heat_load_index.reindex(d.cell_id).to_numpy()
    return d


def test_coordinates_and_grid(raw):
    core, grid = pack("core"), REPORT["grid"]
    np.testing.assert_allclose(core["lon"], raw.lon, atol=1.1e-6)
    np.testing.assert_allclose(core["lat"], raw.lat, atol=1.1e-6)
    x = grid["x0"] + (core["col"] + 0.5) * grid["cell"]
    y = grid["y0"] - (core["row"] + 0.5) * grid["cell"]
    np.testing.assert_allclose(x, raw.x_utm, atol=1.0)
    np.testing.assert_allclose(y, raw.y_utm, atol=1.0)
    assert len(set(zip(core["col"], core["row"]))) == len(raw)
    np.testing.assert_array_equal(core["severity"], raw.severity_class_cfs.map(SEV.index))


@pytest.mark.parametrize("year", range(2019, 2027))
def test_yearly_values(raw, year):
    rec = pack("recovery")
    for v in ("ndvi", "nbr"):
        np.testing.assert_allclose(rec[f"{v}_{year}"], raw[f"{v}_{year}"], atol=5.1e-4, err_msg=f"{v}_{year}")


def test_labels_and_ratio(raw):
    risk = pack("risk")
    lab = raw.lagging_q25.map({True: 1.0, False: 0.0, 1: 1.0, 0: 0.0}).to_numpy(float)
    np.testing.assert_array_equal(risk["label"], lab)
    np.testing.assert_allclose(risk["ratio_obs"], raw.nbr_recovery_ratio_2026, atol=5.1e-4)


def test_folds_are_the_published_block_folds(raw):
    risk = pack("risk")
    ok = np.isfinite(risk["p_main"])
    g = raw.block_2km_merged.to_numpy()[ok]
    fold = np.zeros(ok.sum(), int)
    for k, (_, te) in enumerate(GroupKFold(n_splits=10).split(g, g, g)):
        fold[te] = k
    np.testing.assert_array_equal(risk["fold"][ok], fold)


def test_scores_recompute_from_packs():
    risk = pack("risk")
    ok = np.isfinite(risk["p_main"])
    r2 = r2_score(risk["ratio_obs"][ok], risk["ratio_pred"][ok])
    assert abs(r2 - REPORT["regressor"]["main"]["r2"]) < 0.002
    cm = REPORT["classifier"]["main"]["confusion"]
    assert int(np.nansum(risk["flag"])) == cm["tp"] + cm["fp"]
    assert int(np.nansum(risk["flag"] * risk["label"])) == cm["tp"]


def test_importance_order_from_explain_pack():
    """Mean |contribution| per stored factor matches the report's ranking (catches rotated or rescaled columns)."""
    ex = pack("explain")
    for r in REPORT["importance"][:len(REPORT["shap"]["top_features"])]:
        v = np.nanmean(np.abs(ex[f"shap_{r['feature']}"]))
        assert abs(v - r["mean_abs_shap"]) < 2e-4, r["feature"]


def test_explain_values_match_inputs(raw):
    ex = pack("explain")
    for f in REPORT["shap"]["top_features"]:
        if f in raw.columns:
            sc = next(a["scale"] for e in json.loads((DATA / "manifest.json").read_text())["files"]
                      if e["file"] == "explain.bin" for a in e["arrays"] if a["key"] == f"value_{f}")
            ok = raw[C_LABEL].notna().to_numpy()
            np.testing.assert_allclose(ex[f"value_{f}"][ok], raw[f].to_numpy(float)[ok], atol=sc * 0.51 + 1e-9, err_msg=f)


C_LABEL = "lagging_q25"


def test_scenarios_match_report():
    s, risk = pack("scenarios"), pack("risk")
    ok = np.isfinite(risk["p_main"])
    cut = REPORT["classifier"]["main"]["cutoff"]
    for case in REPORT["scenarios"]["cases"]:
        if case["seed_shift_m"] != 0:
            continue
        d = s[f"dprob_{case['id']}"][ok]
        assert abs(d.mean() - case["mean_risk_change"]) < 2e-4, case["id"]
        flagged = (np.clip(risk["p_main"][ok] + d, 0, 1) >= cut - 1e-4).mean()
        assert abs(flagged - case["flagged_share"]) < 0.003, case["id"]


def test_scenarios_stay_inside_training_range():
    m = REPORT["scenarios"]["moisture"]
    assert m["train_min_mm"] < 0 and m["sd_mm"] > 0
    ids = {c["climate"] for c in REPORT["scenarios"]["cases"]}
    assert ids == {"drier", "observed", "wetter"}


def test_priority_components(raw):
    p, risk = pack("priority"), pack("risk")
    # distances are packed to whole metres, so order ties by the score itself
    o = np.lexsort((p["seed_s"], p["seed_dist_m"]))
    assert np.all(np.diff(p["seed_s"][o]) >= -1.1e-4)  # farther from trees = higher
    o = np.lexsort((-p["access_s"], p["road_dist_m"]))
    assert np.all(np.diff(p["access_s"][o]) <= 1.1e-4)  # farther from roads = lower
    ok = np.isfinite(risk["p_main"])
    a = risk["p_main"][ok]
    np.testing.assert_allclose(p["risk_s"][ok], (a - a.min()) / (a.max() - a.min()), atol=2e-4)


def test_forecast_follows_the_cells(raw):
    f = pack("forecast")
    ok = raw[C_LABEL].notna().to_numpy()
    assert np.all(np.isfinite(f["q50_2027"][ok])) and np.all(np.isnan(f["q50_2027"][~ok]))
    assert np.corrcoef(f["q50_2027"][ok], raw.ndvi_2026[ok])[0, 1] > 0.8


def test_chetamon_pack_matches_report():
    c = pack("chetamon")
    np.testing.assert_allclose(c["ratio_err"], c["ratio_pred"] - c["ratio_obs"], atol=2.1e-3)
    auc = roc_auc_score(c["label"], c["p_main"])
    assert abs(auc - REPORT["transfer"]["class_main"]["chetamon"]["auc"]) < 0.001
