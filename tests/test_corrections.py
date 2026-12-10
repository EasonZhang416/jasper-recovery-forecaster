"""Second-audit corrections (2026-12-10): unit tests that need no pipeline run."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from upstream.heat_load import fold_deg, heat_load_eq1, legacy_fold_deg
from pipeline import config as C
from pipeline import features as FT

ROOT = Path(__file__).resolve().parents[1]


# ---------- ticket 2: heat load ----------
def test_fold_reference_angles():
    np.testing.assert_allclose(fold_deg([0, 90, 45, 225, 359, 1, 180, 270]), [45, 45, 0, 180, 46, 44, 135, 135])


def test_legacy_fold_was_wrong_below_45():
    assert legacy_fold_deg([0])[0] == -45  # the package's defect, kept documented
    np.testing.assert_allclose(fold_deg(np.arange(45, 360)), legacy_fold_deg(np.arange(45, 360)))


def test_heat_load_continuous_across_north():
    h = heat_load_eq1(np.array([25.0, 25.0]), np.array([359.0, 1.0]), 52.8)
    assert abs(h[0] - h[1]) < 0.01
    hl = heat_load_eq1(np.array([25.0, 25.0]), np.array([359.0, 1.0]), 52.8, fold=legacy_fold_deg)
    assert abs(hl[0] - hl[1]) > 0.05  # the legacy fold jumped here


def test_heat_load_flat_rule_and_southwest_peak():
    lat = 52.8
    flat = heat_load_eq1(np.array([1.0, 0.0]), np.array([123.0, -1.0]), lat)
    np.testing.assert_allclose(flat, np.exp(-1.467 + 1.582 * np.cos(np.radians(lat))))
    a = np.arange(0, 360, 5.0)
    h = heat_load_eq1(np.full(a.shape, 30.0), a, lat)
    assert 180 <= a[np.argmax(h)] <= 230 and 20 <= a[np.argmin(h)] <= 70


def test_derived_heat_load_matches_formula_scale():
    h = pd.read_csv(C.JASPER_HLI)
    assert len(h) == 29121 and h.cell_id.is_unique
    changed = (h.heat_load_index - h.heat_load_index_legacy).abs()
    raw = pd.read_csv(C.JASPER_CELLS, usecols=["cell_id"])
    assert int((changed[h.cell_id.isin(raw.cell_id)] > 0.01).sum()) == 3117  # audit anchor


# ---------- ticket 3: Chetamon cohort ----------
def test_chetamon_cohort_and_seed_parents():
    from pipeline import cohorts, load
    c = load.load_chetamon()
    k, log = cohorts.chetamon_initial(c)
    assert log["eligible_at_issue"] == 3922 and log["missing_verification_outcome"] == 5
    assert (k.dnbr_x1000 > 100).all()
    assert (k.seed_source_dist_m == k.seed_source_dist_initial_m).all()
    s = json.loads((C.DERIVED / "chetamon_cohort_summary.json").read_text())
    assert s["legacy_forecast_outside_initial_burn"] == 68 and s["legacy_forecast_omitted_qualifying"] == 5
    assert s["seed_extended_matches_package"]


# ---------- ticket 4: neighbourhood seed shifts ----------
@pytest.fixture(scope="module")
def jasper():
    from pipeline import load
    return load.load_jasper()


def _brute(xy, v, i, r):
    d = np.hypot(*(xy - xy[i]).T)
    j = np.flatnonzero((d <= r) & (np.arange(len(xy)) != i))
    return np.nanmean(v[j]) if len(j) else np.nan


@pytest.mark.parametrize("shift", [-200, -100, 0, 100])
def test_shifted_neighbour_means_match_brute_force(jasper, shift):
    from pipeline import scenarios
    xy = jasper[["x_utm", "y_utm"]].to_numpy(float)
    W = {r: FT.neighbour_matrix(xy, r) for r in FT.RADII}
    sf = scenarios.seed_features(jasper, W, shift)
    v = np.maximum(0, jasper.seed_source_dist_m.to_numpy(float) + shift)
    # interior cell (most neighbours), boundary cells (fewest), and a fixed sample
    cnt = jasper.nb600_count.to_numpy()
    pick = [int(np.argmax(cnt)), int(np.argmin(np.where(cnt > 0, cnt, 1e9))), 0, 62, 5000, 27000]
    for r in FT.RADII:
        for i in pick:
            np.testing.assert_allclose(sf[f"nb{r}_seed_source_dist_m"][i], _brute(xy, v, i, r), rtol=1e-9)
    if shift == 0:
        for r in FT.RADII:
            np.testing.assert_allclose(sf[f"nb{r}_seed_source_dist_m"], jasper[f"nb{r}_seed_source_dist_m"], rtol=1e-9)


def test_clipping_the_mean_is_not_the_mean_of_clipped(jasper):
    from pipeline import scenarios
    xy = jasper[["x_utm", "y_utm"]].to_numpy(float)
    W = {600: FT.neighbour_matrix(xy, 600), 300: FT.neighbour_matrix(xy, 300)}
    sf = scenarios.seed_features(jasper, W, -200)
    wrong = np.maximum(0, jasper.nb600_seed_source_dist_m.to_numpy(float) - 200)
    assert int(np.sum(np.abs(sf["nb600_seed_source_dist_m"] - wrong) > 1e-6)) > 20000  # audit: 25,084 cells


# ---------- ticket 6: small upstream sample, offline ----------
FIX = ROOT / "tests" / "fixtures" / "source_sample"


def test_source_sample_recomposites_package_pixels():
    from upstream.source_sample import check
    r = check()
    for k in ("3483_2024", "12504_2026"):
        a = r[k]["acquisition"]
        assert a["ndvi_max_abs_vs_package"] < 1e-6 and a["nbr_max_abs_vs_package"] < 1e-6 and a["clear_max_abs_vs_package"] == 0
    # Same-day precedence matters: filename order gives a different 2026 value for cell 12504
    assert abs(r["12504_2026"]["acquisition"]["nbr_mean"] - (-0.003799)) < 1e-5
    assert abs(r["12504_2026"]["item_id"]["nbr_mean"] - 0.005686) < 1e-5


def test_terrain_sample_rebuilds_legacy_heat_load():
    z = np.load(FIX / "terrain_3483_30m.npz")
    asp = np.where(z["aspect_deg"] == -9999, np.nan, z["aspect_deg"])
    legacy = heat_load_eq1(z["slope_deg"], asp, 52.8, fold=legacy_fold_deg)
    np.testing.assert_allclose(legacy, z["heat_load_index"], atol=1e-6)
    fixed = heat_load_eq1(z["slope_deg"], asp, 52.8)
    moved = np.abs(fixed - legacy) > 1e-9
    assert np.all((asp[moved] < 45) & (asp[moved] >= 0))  # only aspects below 45 deg change
