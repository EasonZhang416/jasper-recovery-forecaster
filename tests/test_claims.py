"""Round 3, WP1: every retained headline comes from the claim register, and the register agrees with
the artifacts it names. A stale AUC, a drifted interval, a mismatched release/vintage, an
inconsistent README block or retired wording must each fail."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from release import claims as CL  # noqa: E402


@pytest.fixture
def tree(tmp_path, monkeypatch):
    """A copy of just the files the register reads, so edits never touch the repository."""
    files = {CL.REPORT, CL.CHAL, CL.EIGHT, *CL.FOLLOWUPS, "release/claims.json", "README.md", *CL.SCAN}
    for f in files:
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / f, tmp_path / f)
    monkeypatch.setattr(CL, "ROOT", tmp_path)
    return tmp_path


def test_register_matches_artifacts():
    assert CL.problems() == []


def test_every_claim_has_the_required_fields():
    reg = json.loads((ROOT / "release" / "claims.json").read_text())
    need = {"id", "experiment", "fire", "population", "split", "model", "features", "endpoint", "units",
            "vintage", "issue_status", "uncertainty", "artifact", "pointer", "value", "release", "data_version"}
    for r in reg["claims"]:
        assert need <= set(r), (r["id"], need - set(r))
    ids = [r["id"] for r in reg["claims"]] + [a["id"] for a in reg["archived"]]
    assert len(ids) == len(set(ids))
    assert {"UPDATE-J25-AUC", "FC-J24-H2-MAE"} <= set(ids)  # first-summer update and backtest have distinct IDs


def test_stale_auc_in_register_fails(tree):
    p = tree / "release/claims.json"; reg = json.loads(p.read_text())
    next(r for r in reg["claims"] if r["id"] == "RETRO-J24-AUC")["value"] = 0.881
    p.write_text(json.dumps(reg))
    assert any("RETRO-J24-AUC" in b for b in CL.problems())


def test_artifact_change_without_rebuild_fails(tree):
    p = tree / CL.REPORT; rep = json.loads(p.read_text())
    rep["classifier"]["main"]["auc"] = 0.95
    p.write_text(json.dumps(rep))
    assert any("RETRO-J24-AUC" in b for b in CL.problems())


def test_mismatched_vintage_fails(tree):
    p = tree / "release/claims.json"; reg = json.loads(p.read_text())
    reg["claims"][0]["data_version"] = "v2"
    p.write_text(json.dumps(reg))
    assert any("data version" in b for b in CL.problems())


def test_inconsistent_transfer_cutoff_fails(tree):
    """Row C scored at the in-sample cutoff (63.80% flagged, as in rc2) while the headline uses the
    out-of-fold cutoff (65.13%) must fail."""
    p = tree / CL.REPORT; rep = json.loads(p.read_text())
    rc = next(r for r in rep["transfer"]["controlled_comparison"]["rows"] if r["id"] == "C_initial_cohort")
    rc["flagged_share"] = 0.638; rc["threshold"]["value"] = 0.4
    p.write_text(json.dumps(rep))
    assert any("different cutoffs" in b for b in CL.problems())


def test_hand_edited_readme_block_fails(tree):
    p = tree / "README.md"
    p.write_text(p.read_text().replace("0.909", "0.919", 1))
    assert any("README" in b for b in CL.problems())


@pytest.mark.parametrize("text", ["trained on only data available at the time", "thick, healthy forest",
                                  "licensed CC0, CC BY or CC BY-NC", "the model issued a historical warning", "AUC 0.881"])
def test_retired_wording_fails(tree, text):
    p = tree / "site/js/text.js"
    p.write_text(p.read_text() + f"\n// {text}\n")
    assert any("retired" in b for b in CL.problems())
