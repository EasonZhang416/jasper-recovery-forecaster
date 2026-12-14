"""Round 4 regression tests: archived release, visit-patch geometry and lock integrity (task 2),
field metrics and constraint-matched budget comparison (task 3). Each test names the failure
it guards against. No test opens any outcome beyond the development fires' existing files."""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import shapely
from shapely.geometry import MultiPolygon, Polygon, box, mapping, shape

from packs import DATA

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from experiments import eight_visits as EV  # noqa: E402
from experiments import visit_budget as VB  # noqa: E402

RES = ROOT / "experiments" / "results" / "eight_visits"
ARCHIVE = ROOT / "release" / "archive" / "rc3-5cdd039"


# ---- task 1: previous release preserved ------------------------------------------------------

def test_archived_release_is_unchanged():
    """The 5cdd039 seals, manifests and scores must never be regenerated in place."""
    for line in (ARCHIVE / "ARCHIVE-SHA256SUMS").read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        assert hashlib.sha256((ARCHIVE / name).read_bytes()).hexdigest() == digest, name
    assert (ARCHIVE / "eight_visits" / "SEAL").read_text().strip().startswith("3d5877355c7c2791")


# ---- task 2: geometry, canonical form and lock integrity -------------------------------------

def test_issue_file_keeps_every_geometry_and_the_four_holes():
    issue = json.loads((DATA / "eight_visits_issue.json").read_text())
    src = {f["properties"]["patch_id"]: shape(f["geometry"]) for f in json.loads((RES / "patches.geojson").read_text())["features"]}
    assert len(issue["patches"]) == len(src) == 195
    holes = 0
    for p in issue["patches"]:
        g = shape(p["geometry"])
        a = src[p["patch_id"]]
        assert g.geom_type == a.geom_type and g.hausdorff_distance(a) < 1e-5
        polys = list(g.geoms) if g.geom_type == "MultiPolygon" else [g]
        assert all(q.exterior.is_ccw and not any(r.is_ccw for r in q.interiors) for q in polys)
        holes += any(len(q.interiors) for q in polys)
        assert p["ring"][0] == p["ring"][-1]  # display fallback for older clients is kept
    assert holes == 4


def _feature_for(poly):
    t = pd.DataFrame([{"patch_id": "x", "member_cell_ids": "1"}])
    return json.dumps(EV.to_geojson(t, {"x": poly}, {})["features"][0]["geometry"])


def test_reordered_equivalent_polygon_has_the_same_canonical_serialization():
    outer = [(500000, 5800000), (500300, 5800000), (500300, 5800300), (500000, 5800300)]
    hole = [(500100, 5800100), (500200, 5800100), (500200, 5800200), (500100, 5800200)]
    a = Polygon(outer, [hole])
    b = Polygon(outer[2:] + outer[:2], [hole[::-1]])  # different start vertex and winding
    c = Polygon(outer[::-1], [hole])
    assert _feature_for(a) == _feature_for(b) == _feature_for(c)


def test_multipolygon_geometry_survives_issue_and_fallback_ring():
    """Diagonal (8-connected) patches can be MultiPolygons: keep every part and hole."""
    mp = MultiPolygon([box(500000, 5800000, 500100, 5800100), box(500100, 5800100, 500300, 5800300).difference(box(500150, 5800150, 500250, 5800250))])
    g = json.loads(_feature_for(mp))
    assert g["type"] == "MultiPolygon" and len(g["coordinates"]) == 2
    assert sum(len(poly) - 1 for poly in g["coordinates"]) == 1  # one hole kept
    for poly in g["coordinates"]:
        assert shapely.Polygon(poly[0]).exterior.is_ccw
        assert all(not shapely.LinearRing(r).is_ccw for r in poly[1:])


def _run(*args, ok=True):
    p = subprocess.run([sys.executable, "-m", "experiments.dated_replay", *map(str, args)], cwd=ROOT, capture_output=True, text=True)
    assert (p.returncode == 0) == ok, p.stderr[-800:]
    return p


@pytest.fixture(scope="module")
def issued(tmp_path_factory):
    t = tmp_path_factory.mktemp("r4replay")
    _run("prepare", "--issue-dir", t / "issue", "--outcome-dir", t / "outcome")
    shutil.move(t / "outcome", t / "hidden")  # outcomes physically absent while issuing
    _run("issue", "--issue-dir", t / "issue", "--run", t / "run")
    shutil.move(t / "hidden", t / "outcome")
    return t


def test_lock_is_exclusive_and_an_edited_record_fails_scoring(issued):
    run = issued / "run_lock"
    shutil.copytree(issued / "run", run)
    key = json.loads((run / "issue_manifest.json").read_text())["picks"]["severity_only"][:2]
    choice = issued / "choice.json"; choice.write_text(json.dumps({"name": "fixture", "picks": key}))
    _run("lock", "--run", run, "--judge", choice)
    _run("lock", "--run", run, "--judge", choice, ok=False)  # second lock refused
    lock = run / "judge_lock.json"; original = lock.read_bytes()
    lock.write_text(json.dumps(json.loads(original) | {"picks": key[:1]}))  # edited IDs, original digest
    _run("score", "--run", run, "--outcome-dir", issued / "outcome", ok=False)
    lock.write_bytes(original)
    _run("score", "--run", run, "--outcome-dir", issued / "outcome")
    s = json.loads((run / "scores.json").read_text())["selectors"]["judge"]
    assert s["requested"] == 8 and s["selected"] == 2 and s["abstentions"] == 6
    assert s["yield_per_requested"] == s["hits"] / 8 and s["precision_selected"] == s["hits"] / 2


# ---- task 3: field metrics -------------------------------------------------------------------

def test_field_rates_use_separate_denominators():
    r = EV.field_rates(8, 2, 1, 0)
    assert r["yield_per_requested"] == 1 / 8 and r["precision_selected"] == 1 / 2 and r["precision_verified"] == 1 / 2
    assert r["abstentions"] == 6 and r["misses"] == 1 and r["verified"] == 2
    r = EV.field_rates(8, 3, 1, 1)  # one unverified pick stays in the counted universe
    assert r["precision_selected"] == 1 / 3 and r["precision_verified"] == 1 / 2 and r["misses"] == 1


def test_undefined_rates_are_null_not_zero():
    r = EV.field_rates(8, 0, 0, 0)
    assert r["yield_per_requested"] == 0 and r["precision_selected"] is None and r["precision_verified"] is None
    r = EV.field_rates(8, 2, 0, 2)
    assert r["precision_selected"] == 0 and r["precision_verified"] is None
    with pytest.raises(ValueError):
        EV.field_rates(8, 2, 2, 1)


def test_published_selector_results_are_retained():
    """Round 3's exploratory counts must not move: proposed 0 of 8, severity-only 2 of 8."""
    s = json.loads((DATA / "eight_visits_reveal.json").read_text())["selectors"]
    assert (s["proposed"]["hits"], s["proposed"]["requested"]) == (0, 8)
    assert (s["severity_only"]["hits"], s["severity_only"]["requested"]) == (2, 8)
    assert s["severity_only"]["yield_per_requested"] == 0.25 and s["proposed"]["precision_selected"] == 0
    assert "precision_at_budget" not in s["proposed"]  # ambiguous key retired


def _toy(xy, useful, road=None, unverified=None):
    n = len(xy)
    t = pd.DataFrame({"patch_id": [f"p{i:02d}" for i in range(n)], "visit_x": [a for a, _ in xy], "visit_y": [b for _, b in xy],
                      "road_m": road if road is not None else [100.0] * n, "road_covered": [True] * n,
                      "dnbr_mean": np.linspace(600, 200, n), "proposed": np.linspace(0, 1, n), "risk": np.linspace(1, 0, n)})
    po = pd.DataFrame({"patch_id": t.patch_id, "useful": useful, "unverified": unverified if unverified is not None else [False] * n})
    return t, po


def test_insufficient_candidates_abstain_instead_of_failing():
    # three patches all within 500 m of each other: only one visit is feasible
    t, po = _toy([(0, 0), (200, 0), (0, 300)], [True, False, True])
    df = VB.compare(t, po, budgets=(8,), caps=(None,), coverages=("all_reported",), n_random=3)
    for name in ("severity", "proposed", "feasible_oracle"):
        r = df[df.policy == name].iloc[0]
        assert r.selected == 1 and r.abstentions == 7 and r.yield_per_requested == r.hits / 8
    assert df[df.policy == "feasible_oracle"].iloc[0].hits == 1
    assert df[df.policy == "any_k_patches_ceiling"].iloc[0].hits == 2  # unconstrained ceiling differs


def test_exact_spacing_boundary_is_feasible():
    t, po = _toy([(0, 0), (500, 0), (499.999, 300)], [True, True, False])
    sel = VB.solve(np.ones(3), t[["visit_x", "visit_y"]].to_numpy(), t.road_m.to_numpy(), 2)
    assert sel is not None and set(sel) <= {0, 1, 2}
    assert VB.solve(np.ones(2), np.array([[0, 0], [500.0, 0]]), np.zeros(2), 2) is not None
    assert VB.solve(np.ones(2), np.array([[0, 0], [499.999, 0]]), np.zeros(2), 2) is None


def test_access_cap_binds_and_disconnected_groups_are_handled():
    # two far-apart clusters; the useful patches are expensive to reach
    xy = [(0, 0), (600, 0), (1200, 0), (50000, 0), (50600, 0)]
    t, po = _toy(xy, [False, False, False, True, True], road=[100, 100, 100, 4000, 4000])
    capped = VB.compare(t, po, budgets=(2,), caps=(500.0,), coverages=("all_reported",), n_random=0)
    free = VB.compare(t, po, budgets=(2,), caps=(None,), coverages=("all_reported",), n_random=0)
    assert capped[capped.policy == "feasible_oracle"].iloc[0].hits == 0
    assert free[free.policy == "feasible_oracle"].iloc[0].hits == 2


def test_default_chetamon_constraint_matched_comparison():
    """Package reference (budget.py): K 8, 500 m spacing, mean access <= 500 m, all patches:
    severity 1, proposed 0, feasible oracle 3. Reveal-only, never a field success."""
    sc = json.loads((RES / "scores.json").read_text())["constrained_comparison"]
    assert sc["hits"]["severity"] == 1 and sc["hits"]["proposed"] == 0 and sc["hits"]["feasible_oracle"] == 3
    assert "reveal-only" in sc["label"] and "not a deployable policy" in sc["label"]
    df = pd.read_csv(RES / "budget.csv")
    assert {"feasible_oracle", "any_k_patches_ceiling", "random_constrained", "severity", "proposed", "risk_only"} <= set(df.policy)
    assert not df[df.policy.isin(["feasible_oracle", "any_k_patches_ceiling"])].deployable_at_issue.any()
    # every deployable policy is compared on the same constraint grid as the oracle
    keys = ["coverage", "budget", "max_mean_road_m"]
    grid = {p: set(map(tuple, g[keys].fillna(-1).to_numpy())) for p, g in df.groupby("policy")}
    assert len({frozenset(v) for v in grid.values()}) == 1


def test_package_reference_budget_rows_match():
    ref = ROOT / "experiments" / "round4" / "results" / "budget.csv"
    if not ref.exists():
        pytest.skip("Round 4 reference results not present")
    r = pd.read_csv(ref).replace({"published": "proposed", "oracle_upper_bound": "feasible_oracle"})
    m = pd.read_csv(RES / "budget.csv").merge(r, on=["coverage", "budget", "max_mean_road_m", "policy"], suffixes=("", "_ref"))
    assert len(m) == 54 and (m.hits == m.hits_ref).all()


# ---- task 5: reference package kept as delivered --------------------------------------------

def test_round4_package_matches_its_manifest():
    """Every copied reference file is byte-identical to the delivered ZIP's manifest."""
    r4 = ROOT / "experiments" / "round4"
    where = {"README.md": r4 / "PACKAGE-README.md"}
    checked = 0
    for line in (r4 / "MANIFEST.sha256").read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        if name in where:
            f = where[name]
        elif name.startswith(("results/", "reports/")):
            f = r4 / name
        elif name == "Field-evidence.html":
            f = r4 / "prototype" / name
        elif (r4 / name).exists():
            f = r4 / name
        else:
            f = r4 / "reference" / name
        assert hashlib.sha256(f.read_bytes()).hexdigest() == digest, name
        checked += 1
    assert checked == 81


# ---- task 6: confirmation preflight (synthetic fixtures only) -------------------------------

from experiments.confirmation.freeze import PreflightError, preflight  # noqa: E402


def _fixture(tmp_path):
    import copy  # noqa: F401
    p = tmp_path / "synthetic"; p.write_bytes(b"x"); h = hashlib.sha256(b"x").hexdigest()
    plan = {k: "fixture" for k in ["endpoint", "patch_rule", "horizon", "objective", "comparison", "missingness", "uncertainty", "student_approval"]}
    plan.update(issue_date="2022-10-31", heldout_fire="H", model_sha256=h)
    rows = [dict(role=r, fire=f, path=p, available_on="2022-10-30", availability_evidence="fixture release record", version="v1", sha256=h,
                 target_mature_on="2021-09-30") for r, f in [("training", "D"), ("issue", "H"), ("model", "D")]]
    return plan, rows


def test_preflight_digest_is_order_free_and_vintage_rules_hold(tmp_path):
    import copy
    plan, rows = _fixture(tmp_path)
    assert preflight(plan, rows, synthetic=True) == preflight(plan, list(reversed(rows)), synthetic=True)
    later = copy.deepcopy(rows); later[-1]["available_on"] = "2026-12-10"
    with pytest.raises(PreflightError):
        preflight(plan, later, synthetic=True)  # a model made today needs its training cutoff
    later[-1]["training_data_cutoff"] = "2022-10-31"
    assert preflight(plan | {"mode": "historical_replay"}, later, synthetic=True)
    with pytest.raises(PreflightError):
        preflight(plan | {"mode": "archived_forecast"}, later, synthetic=True)  # never backdate a model
    later[-1]["training_data_cutoff"] = "2025-10-31"
    with pytest.raises(PreflightError):
        preflight(plan, later, synthetic=True)


@pytest.mark.parametrize("edit", [dict(fire="H"), dict(role="outcome"), dict(available_on="2023-01-01"), dict(target_mature_on="2023-01-01"),
                                  dict(sha256="0" * 64), dict(overlap_with_heldout_ha=183.0), dict(version="")])
def test_preflight_refuses_leaks_and_late_or_unverified_inputs(tmp_path, edit):
    import copy
    plan, rows = _fixture(tmp_path)
    bad = copy.deepcopy(rows); bad[0].update(edit)
    with pytest.raises(PreflightError):
        preflight(plan, bad, synthetic=True)


def test_preflight_overlap_is_allowed_only_when_excluded(tmp_path):
    plan, rows = _fixture(tmp_path)
    rows[0].update(overlap_with_heldout_ha=183.0, overlap_excluded=True)
    assert preflight(plan, rows, synthetic=True)


def test_placeholder_approval_is_for_synthetic_tests_only(tmp_path):
    plan, rows = _fixture(tmp_path)
    with pytest.raises(PreflightError, match="synthetic tests only"):
        preflight(plan, rows)
    template = json.loads((ROOT / "experiments" / "confirmation" / "plan.template.json").read_text())
    with pytest.raises(PreflightError):
        preflight(template, rows)  # the shipped template cannot pass as a real protocol


# ---- task 4: registered headlines, vintages and one transfer identifier ---------------------

from release import claims as CL  # noqa: E402


@pytest.fixture
def tree(tmp_path, monkeypatch):
    files = {CL.REPORT, CL.CHAL, CL.EIGHT, *CL.FOLLOWUPS, "release/claims.json", "README.md", *CL.SCAN}
    for f in files:
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / f, tmp_path / f)
    monkeypatch.setattr(CL, "ROOT", tmp_path)
    return tmp_path


def test_register_and_pins_agree():
    assert CL.problems() == []


def test_rebuilt_register_with_a_moved_headline_still_fails(tree):
    """Changing the artifact AND rebuilding the register is not enough: the pin must be updated deliberately."""
    p = tree / CL.REPORT; rep = json.loads(p.read_text()); rep["classifier"]["main"]["auc"] = 0.95; p.write_text(json.dumps(rep))
    CL.build()
    assert any("RETRO-J24-AUC" in b and "registered pin" in b for b in CL.problems())


@pytest.mark.parametrize("field,value", [("vintage", "issued fall 2024"), ("endpoint_family", "absolute_nbr")])
def test_changed_vintage_or_endpoint_family_fails(tree, field, value):
    p = tree / "release/claims.json"; reg = json.loads(p.read_text())
    reg["claims"][0][field] = value; p.write_text(json.dumps(reg))
    assert any("registered pin" in b for b in CL.problems())


def test_transfer_headline_and_row_c_share_one_identifier(tree):
    rep = json.loads((tree / CL.REPORT).read_text())
    t = rep["transfer"]; rc = next(r for r in t["controlled_comparison"]["rows"] if r["id"] == "C_initial_cohort")
    assert rc["threshold"]["name"] == t["class_main"]["threshold"]["name"] == "jasper_oof_cutoff_main"
    assert rc["threshold"]["model_id"] == t["class_main"]["threshold"]["model_id"]
    assert round(t["class_main"]["threshold"]["value"], 4) == 0.3837 and t["chetamon_flagged_ids_sha256"].startswith("b4385c18")
    rc["threshold"]["name"] = "jasper_oof_cutoff_corrected_heat"
    (tree / CL.REPORT).write_text(json.dumps(rep))
    assert any("one model and threshold identifier" in b for b in CL.problems())


def test_qa_rows_keep_the_shared_cutoff(tree):
    p = tree / CL.REPORT; rep = json.loads(p.read_text())
    next(r for r in rep["transfer"]["controlled_comparison"]["rows"] if r["id"] == "D_initial_qa")["threshold"]["value"] = 0.39
    p.write_text(json.dumps(rep))
    assert any("D_initial_qa" in b for b in CL.problems())


def test_aspect_headline_shows_the_quality_adjusted_interval():
    reg = json.loads((ROOT / "release" / "claims.json").read_text())
    a = next(r for r in reg["claims"] if r["id"] == "ASPECT-MATCH-J24")
    assert "quality-adjusted" in a["headline"] and a["displayed_with"]["pointer"][-2] == "with_exact_clear_obs_2024"
    assert {r["endpoint_family"] for r in reg["claims"]} <= set(CL.ENDPOINT_FAMILIES)


@pytest.mark.parametrize("text", ["an AI early warning for forest patches", "inputs were available at the issue date",
                                  "trained on information available in fall 2024", "hot, south-facing slopes recover more slowly"])
def test_round4_retired_wording_fails(tree, text):
    p = tree / "site/js/text.js"
    p.write_text(p.read_text() + f"\n// {text}\n")
    assert any("retired" in b for b in CL.problems())


def test_v2_observation_file_presence_is_recorded():
    """Until the team decides stewardship, the record-level file stays and its presence is stated."""
    assert (ROOT / "data/derived/v2/inat_postfire_research_cells.csv").exists()
    assert "still present in the current public tree" in (ROOT / "README.md").read_text()
    assert "inat_postfire_research_cells.csv" in (ROOT / "release" / "CHANGELEDGER.md").read_text()
