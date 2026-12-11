"""Round 3 regression tests: issue-date boundary (WP4), sealed eight-visit replay (WP5),
scenario fold support (WP2), forecast curve fallback (WP7) and transfer threshold
consistency (WP2). Each test names the failure it guards against."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from packs import DATA, pack

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from experiments import issue_time as IT  # noqa: E402

REPORT = json.loads((DATA / "report.json").read_text())


# ---- WP4: availability inventory and time boundary -------------------------------------------

def test_late_published_input_is_not_issue_date_valid():
    with pytest.raises(IT.LateInputError, match="after the issue date"):
        IT.check_available(["ndvi_2023", "ndvi_2024"], date(2023, 10, 31))
    with pytest.raises(IT.LateInputError, match="after the issue date"):
        IT.check_available(["deficit_2026_adj"], date(2023, 10, 31))


def test_undated_input_is_not_issue_date_valid():
    with pytest.raises(IT.LateInputError, match="no availability record"):
        IT.check_available(["ndvi_2023", "some_new_column"], date(2023, 10, 31))


def test_issue_columns_pass_and_grouping_is_not_a_predictor():
    from experiments.dated_replay import ISSUE_COLS
    out = IT.check_available(ISSUE_COLS, date(2023, 10, 31))
    assert all(not v["grouping_only"] for v in out.values())
    assert "block_2km_merged" not in ISSUE_COLS


FIRES = {"chetamon_2022": (2022, [2022, 2023, 2024, 2025, 2026]), "jasper_2024": (2024, [2024, 2025, 2026])}


def test_cross_fire_boundary_positive():
    """Jasper fall-2024 issue: Chetamon's 2022->23 and 23->24 transitions were public by then."""
    k = IT.training_transitions(FIRES, date(2024, 10, 31), "jasper_2024")["kept"]
    assert {(t.fire, t.from_year, t.to_year) for t in k} == {("chetamon_2022", 2022, 2023), ("chetamon_2022", 2023, 2024)}


def test_cross_fire_boundary_negative_older_fire_outcome_known_too_late():
    """An older fire's transition whose target summer was published after the issue is refused,
    and the test fire's own transitions are always refused."""
    r = IT.training_transitions(FIRES, date(2024, 10, 31), "jasper_2024")["refused"]
    refused = {(t.fire, t.from_year, t.to_year) for t, _ in r}
    assert ("chetamon_2022", 2024, 2025) in refused and ("chetamon_2022", 2025, 2026) in refused
    assert ("jasper_2024", 2024, 2025) in refused
    # one day before the 2024 composite is public, 2023->24 is refused too
    k = IT.training_transitions(FIRES, date(2024, 10, 14), "jasper_2024")["kept"]
    assert ("chetamon_2022", 2023, 2024) not in {(t.fire, t.from_year, t.to_year) for t in k}


# ---- WP4/WP5: sealed replay -------------------------------------------------------------------

def _run(*args, cwd=ROOT):
    return subprocess.run([sys.executable, "-m", "experiments.dated_replay", *args], cwd=cwd, check=True,
                          capture_output=True, text=True)


ISSUE_FILES = ("issue_manifest.json", "SEAL", "patches.csv", "patches.geojson", "issue_cells.csv")


@pytest.fixture(scope="module")
def sealed(tmp_path_factory):
    t = tmp_path_factory.mktemp("replay")
    _run("prepare", "--issue-dir", str(t / "issue"), "--outcome-dir", str(t / "outcome"))
    _run("issue", "--issue-dir", str(t / "issue"), "--run", str(t / "run1"))
    return t


def test_issue_runs_with_outcomes_physically_absent(sealed):
    hidden = sealed / "outcome_hidden"
    shutil.move(sealed / "outcome", hidden)
    try:
        _run("issue", "--issue-dir", str(sealed / "issue"), "--run", str(sealed / "run_absent"))
    finally:
        shutil.move(hidden, sealed / "outcome")
    for f in ISSUE_FILES:
        assert (sealed / "run1" / f).read_bytes() == (sealed / "run_absent" / f).read_bytes(), f


def test_changed_or_deleted_outcomes_leave_issue_outputs_unchanged(sealed):
    o = pd.read_csv(sealed / "outcome" / "outcomes.csv")
    o2 = o.copy()
    num = [c for c in o2.columns if c != "cell_id" and pd.api.types.is_numeric_dtype(o2[c])]
    o2[num] = o2[num].sample(frac=1, random_state=1).to_numpy()  # replace future labels
    (sealed / "outcome_edit").mkdir()
    o2.to_csv(sealed / "outcome_edit" / "outcomes.csv", index=False)
    shutil.rmtree(sealed / "outcome_edit")  # and delete them
    _run("issue", "--issue-dir", str(sealed / "issue"), "--run", str(sealed / "run2"))
    for f in ISSUE_FILES:
        assert (sealed / "run1" / f).read_bytes() == (sealed / "run2" / f).read_bytes(), f


def test_score_refuses_a_tampered_seal(sealed):
    run = sealed / "run_tamper"
    shutil.copytree(sealed / "run1", run)
    m = json.loads((run / "issue_manifest.json").read_text())
    m["protocol"]["budget"] = 9
    (run / "issue_manifest.json").write_text(json.dumps(m))
    with pytest.raises(subprocess.CalledProcessError):
        _run("score", "--run", str(run), "--outcome-dir", str(sealed / "outcome"))


def test_independent_verifier_agrees(sealed):
    run = sealed / "run_scored"
    shutil.copytree(sealed / "run1", run)
    _run("score", "--run", str(run), "--outcome-dir", str(sealed / "outcome"))
    v = subprocess.run([sys.executable, "-m", "experiments.verify_eight_visits", str(run), str(sealed / "outcome")],
                       cwd=ROOT, capture_output=True, text=True)
    assert v.returncode == 0, v.stdout[-1500:]


def test_eight_visit_outputs_are_labelled_exploratory():
    issue = json.loads((DATA / "eight_visits_issue.json").read_text())
    reveal = json.loads((DATA / "eight_visits_reveal.json").read_text())
    assert issue["status"] == "exploratory" and reveal["status"] == "exploratory"
    # the issue file (what the picker loads) carries no outcome field for any patch
    keys = set().union(*(p.keys() for p in issue["patches"]))
    assert keys == {"patch_id", "label", "area_ha", "early_signal_pct", "road_m", "road_covered", "visit_x", "visit_y", "ring", "geometry"}
    for patch in issue["patches"]:
        geom = patch["geometry"]
        assert set(geom) == {"type", "coordinates"}
        assert geom["type"] in {"Polygon", "MultiPolygon"}
        polygons = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
        assert all(len(ring) >= 4 and ring[0] == ring[-1] for poly in polygons for ring in poly)
        assert all(len(point) == 2 and all(isinstance(value, (float, int)) for value in point)
                   for poly in polygons for ring in poly for point in ring)

    assert set(reveal["patches"]) == {p["patch_id"] for p in issue["patches"]}
    assert REPORT["eight_visits"]["status"] == "exploratory"


# ---- WP2: scenario fold support ---------------------------------------------------------------

def test_fold_support_unseen_band_and_zero_shift():
    from pipeline.scenarios import fold_support
    band = np.array([0, 0, 0, 1, 1, 1, 2])
    anom = np.array([-1.0, 0.0, 1.0, -2.0, 0.0, 2.0, 0.5])
    folds = [np.array([0, 3]), np.array([1, 4]), np.array([2, 5, 6])]
    z = fold_support(band, anom, folds, anom.copy())
    assert not z["unseen_band"][:6].any() and z["unseen_band"][6]  # band 2 has no training cell
    assert not z["supported"][6]  # an unseen band is unsupported, never silently supported
    assert np.array_equal(z["clipped"], anom) and not z["clipped_flag"].any()  # zero shift is exact
    big = fold_support(band, anom, folds, anom + 100)
    assert big["clipped_flag"].all() and np.all(big["clipped"] <= np.maximum(big["fold_max"], anom))
    small = fold_support(band, anom, folds, anom - 100)  # never moved past the observed value the wrong way
    assert np.all(small["clipped"] <= anom)


def test_scenario_report_records_requested_applied_and_checks():
    s = REPORT["scenarios"]
    txt = json.dumps(s)
    for key in ("requested_shift_mm", "applied_shift_mm"):
        assert key in txt, key
    assert s["checks"]["zero_shift_exact"] is True
    assert s["checks"]["zero_shift_seed_nb_max_abs_diff"] == 0


# ---- WP7: forecast curve fallback -------------------------------------------------------------

def test_curve_fallback_when_unidentified():
    from pipeline.forecast import MIN_CURVE_ROWS, fit_curve
    few = pd.DataFrame({"ndvi_pre": [.8] * 10, "ndvi_prev": [.5] * 10, "delta": [.05] * 10})
    f = fit_curve(few)
    assert f["k"] is None and not f["identified"] and f["fallback"] == "stage_increment" and f["rows"] < MIN_CURVE_ROWS
    rng = np.random.default_rng(0)
    gap = rng.uniform(.05, .5, 500)
    ok = pd.DataFrame({"ndvi_pre": .8, "ndvi_prev": .8 - gap, "delta": .25 * gap})
    g = fit_curve(ok)
    assert g["identified"] and abs(g["k"] - .25) < 1e-9


def test_forecast_segments_mark_extrapolation():
    seg = {s["year"]: s["status"] for s in REPORT["forecast"]["segments"]}
    assert all("extrapolation" in seg[y] for y in (2029, 2030))
    assert all(seg[y].startswith("tested") for y in (2027, 2028))


# ---- WP2: one declared threshold for every transfer table -------------------------------------

def test_transfer_threshold_is_one_named_value_everywhere():
    """Headline, controlled-comparison row C, the map pack and the UI all use the same named
    out-of-fold cutoff and flag the same cell IDs (63.80% vs 65.13% before round 3)."""
    import hashlib
    t = REPORT["transfer"]
    thr = t["class_main"]["threshold"]
    assert thr["origin"].startswith("out-of-fold") and thr["name"] == "jasper_oof_cutoff_main"
    head = t["class_main"]["chetamon"]
    assert head["threshold"] == thr["name"] and head["confusion"]["threshold_value"] == thr["value"]
    rc = next(r for r in t["controlled_comparison"]["rows"] if r["id"] == "C_initial_cohort")
    assert rc["threshold"]["value"] == thr["value"] and rc["flagged_share"] == head["flagged_share"] and rc["auc"] == head["auc"]
    assert rc["flagged_cell_ids_sha256"] == t["chetamon_flagged_ids_sha256"]
    c = pack("chetamon")
    ids = sorted(int(i) for i, f in zip(c["cell_id"], c["flag"]) if f == 1)
    assert hashlib.sha256(",".join(map(str, ids)).encode()).hexdigest() == t["chetamon_flagged_ids_sha256"]
    assert round(len(ids) / len(c["flag"]), 4) == head["flagged_share"]
    for r in t["controlled_comparison"]["rows"]:
        assert r["confusion"]["threshold"] == r["threshold"]["name"] and r["confusion"]["threshold_value"] == r["threshold"]["value"]
