"""Number agreement: the files in site/data match the manifest and each other."""
from __future__ import annotations

import hashlib
import json

import numpy as np
import pytest
from sklearn.metrics import roc_auc_score

from packs import DATA, manifest, pack

MAN = manifest()
REPORT = json.loads((DATA / "report.json").read_text())


@pytest.mark.parametrize("entry", MAN["files"], ids=lambda e: e["file"])
def test_checksum_and_size(entry):
    b = (DATA / entry["file"]).read_bytes()
    assert len(b) == entry["bytes"]
    assert hashlib.sha256(b).hexdigest() == entry["sha256"]


def test_every_data_file_is_listed():
    listed = {e["file"] for e in MAN["files"]} | {"manifest.json"}
    on_disk = {p.name for p in DATA.iterdir() if p.is_file()}
    assert on_disk == listed


def test_first_view_under_2mb():
    first = {"core.bin", "perimeter_jasper.geojson", "report.json"}
    assert sum(e["bytes"] for e in MAN["files"] if e["file"] in first) < 2_000_000


def test_cell_counts():
    core = pack("core")
    assert len(core["lon"]) == REPORT["cells"]["total"] == 27465
    risk = pack("risk")
    assert np.isfinite(risk["p_main"]).sum() == REPORT["cells"]["modelled"]
    assert np.nansum(risk["label"]) == REPORT["cells"]["lagging"]


def test_auc_recomputes_from_map_values():
    risk = pack("risk")
    ok = np.isfinite(risk["p_main"])
    for key in ("main", "rf", "lr"):
        auc = roc_auc_score(risk["label"][ok], risk[f"p_{key}"][ok])
        assert abs(auc - REPORT["classifier"][key]["auc"]) < 0.001


def test_cutoff_flags_quarter():
    risk = pack("risk")
    p = risk["p_main"][np.isfinite(risk["p_main"])]
    share = (p >= REPORT["classifier"]["main"]["cutoff"] - 1e-4).mean()
    assert abs(share - 0.25) < 0.005


def test_forecast_band_ordered():
    f = pack("forecast")
    for y in REPORT["forecast"]["years"]:
        ok = np.isfinite(f[f"q50_{y}"])
        assert np.all(f[f"q10_{y}"][ok] <= f[f"q50_{y}"][ok] + 1e-9)
        assert np.all(f[f"q50_{y}"][ok] <= f[f"q90_{y}"][ok] + 1e-9)
        assert abs(np.nanmedian(f[f"q50_{y}"]) - REPORT["forecast"]["median_by_year"][str(y)]) < 0.001


def test_scenario_reference_is_zero():
    s = pack("scenarios")
    v = s["dprob_observed_0"]
    assert np.nanmax(np.abs(v)) == 0


def test_priority_scaled():
    p = pack("priority")
    for k in ("risk_s", "seed_s", "access_s"):
        v = p[k][np.isfinite(p[k])]
        assert v.min() >= 0 and v.max() <= 1


def test_gap_medians():
    r = pack("recovery")
    for y, v in REPORT["gap_adj_median"].items():
        assert abs(np.nanmedian(r[f"gap_adj_{y}"]) - v) < 0.001


def test_transfer_rows():
    c = pack("chetamon")
    assert len(c["lon"]) == REPORT["transfer"]["n_chetamon"]


def test_shap_adds_up_exactly():
    """Starting point + the eight bars + "all other factors" = the cell's predicted risk."""
    ex = pack("explain"); risk = pack("risk")
    top = REPORT["shap"]["top_features"]
    ok = np.isfinite(risk["p_main"])
    total = ex["base"] + sum(ex[f"shap_{f}"] for f in top) + ex["shap_other"]
    assert np.nanmax(np.abs(total[ok] - risk["p_main"][ok])) < 0.0012  # 10 stored values, each rounded to 1e-4
    base = np.array(REPORT["shap"]["fold_base"])[risk["fold"][ok].astype(int)]
    assert np.max(np.abs(ex["base"][ok] - base)) < 1e-4


def test_benchmarks_reported_on_same_rows():
    ids = [r["id"] for r in REPORT["benchmarks"]["rows"]]
    assert ids[0] == "arithmetic" and ids[-1] == "main"
    assert abs(REPORT["benchmarks"]["rows"][-1]["auc"] - REPORT["classifier"]["main"]["auc"]) < 1e-9
    # Inputs, not outcomes: a benchmark may score below chance and still be correctly computed.
    feats = set(REPORT["classifier"]["features"]) | {"severity class"}
    for r in REPORT["benchmarks"]["rows"]:
        assert 0 <= r["auc"] <= 1
        assert r["features"] == "all" or set(r["features"]) <= feats, r["id"]


def test_intervals_contain_point_estimates():
    c = REPORT["classifier"]
    assert c["intervals"]["auc"]["lo"] <= c["main"]["auc"] <= c["intervals"]["auc"]["hi"]
    r = REPORT["regressor"]
    assert r["intervals"]["r2"]["lo"] <= r["main"]["r2"] <= r["intervals"]["r2"]["hi"]
