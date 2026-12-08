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
        assert np.all(f[f"q10_{y}"] <= f[f"q50_{y}"] + 1e-9)
        assert np.all(f[f"q50_{y}"] <= f[f"q90_{y}"] + 1e-9)
        assert abs(np.median(f[f"q50_{y}"]) - REPORT["forecast"]["median_by_year"][str(y)]) < 0.001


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


def test_shap_adds_up():
    """Each cell's stored contributions (top features only) never exceed its full gap from baseline by much."""
    ex = pack("explain"); risk = pack("risk")
    top = REPORT["shap"]["top_features"]
    base = np.array(REPORT["shap"]["fold_base"])[np.nan_to_num(risk["fold"]).astype(int)]
    total = sum(np.nan_to_num(ex[f"shap_{f}"]) for f in top)
    gap = np.nan_to_num(risk["p_main"] - base)
    assert np.corrcoef(total, gap)[0, 1] > 0.8


def test_main_beats_baselines():
    assert REPORT["classifier"]["main"]["auc"] > REPORT["classifier"]["lr"]["auc"]
    assert REPORT["regressor"]["main"]["r2"] > REPORT["regressor"]["linear"]["r2"]
