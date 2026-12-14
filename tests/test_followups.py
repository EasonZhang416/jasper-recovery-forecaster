"""Manuscript follow-ups (experiments/followups.py): the committed confirmation must match the claim
register, and every follow-up result must carry its status and issue-time labels."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FU = ROOT / "experiments" / "results" / "followups"


def test_confirmation_matches_register():
    c = json.loads((FU / "confirm.json").read_text())
    reg = {r["id"]: r for r in json.loads((ROOT / "release" / "claims.json").read_text())["claims"]}
    assert c["all_match"]
    for r in c["rows"]:
        if r["claim"] in reg:
            assert abs(r["rerun"] - reg[r["claim"]]["value"]) < 5e-5, r["claim"]
    assert {"RETRO-J24-AUC", "ASOF-J24-AUC", "TRANSFER-C22-AUC", "HEAT-OLS-J24", "ASPECT-MATCH-J24"} <= {r["claim"] for r in c["rows"]}


def test_followups_are_labelled_exploratory():
    for f in ("early_warning", "q2_robust", "seed_distance", "transfer_std", "shap_heat"):
        assert "exploratory" in json.loads((FU / f"{f}.json").read_text())["status"], f


def test_2025_inputs_are_never_a_fall_2024_issue():
    e = json.loads((FU / "early_warning.json").read_text())
    for r in e["rows"]:
        uses_2025 = r["id"].startswith(("F25", "PERSIST", "UPDATE"))
        assert (r["issue_time"].startswith("fall 2024")) == (r["id"] == "ASOF-J24"), r["id"]
        if uses_2025:
            assert "2024" not in r["issue_time"], r["id"]
