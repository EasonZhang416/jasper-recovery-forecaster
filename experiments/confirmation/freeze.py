"""Preflight for a student-controlled confirmatory run (Round 4, task 6). PREFLIGHT ONLY.

    python -m experiments.confirmation.freeze PLAN.json INVENTORY.json   -> prints the protocol digest

What it checks (and what it cannot):
  * the protocol names every team decision: held-out fire, issue date, endpoint, patch rule,
    horizon, objective, comparison, missingness rule, uncertainty method, student approval and
    the SHA-256 of the model artifact;
  * every input has an immutable version, an availability date with evidence, a checksum that
    matches the file, and a role of training, issue or model (anything else, e.g. outcomes, is
    refused: outcomes are mounted only on a separate, authorized scoring run);
  * training rows never come from the held-out fire, and geographic overlap with it must be
    excluded; issue rows come only from the held-out fire;
  * nothing used at issue was published after the issue date, and every training target was
    already mature (observed) by the issue date;
  * prediction vintage: `historical_replay` (a model fitted today on date-eligible records:
    its training-data cutoff must be on or before the issue date) or `archived_forecast`
    (only when the model artifact itself existed by the issue date). Never backdate a model.

The digest covers the plan and the inventory (paths excluded), so archive the reviewed protocol
and this digest outside the writable run directory and have a student custodian attest the
real date. Code cannot establish that a person never saw the held-out data, and passing this
preflight on synthetic fixtures checks logic, not any team approval or source availability.

Reference: Round 4 package freeze.py; this port adds the placeholder-approval guard, the
geographic-overlap rule and a command line. Any change after outcome access is a new,
exploratory run.
"""
from __future__ import annotations

import math
import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path

REQUIRED = ("heldout_fire", "issue_date", "endpoint", "patch_rule", "horizon", "objective", "comparison",
            "missingness", "uncertainty", "student_approval", "model_sha256")
ROLES = ("training", "issue", "model")
MODES = ("historical_replay", "archived_forecast")
PLACEHOLDERS = re.compile(r"TEAM DECISION|YYYY|^\s*(fixture|placeholder|synthetic|tbd|todo|x+|-+|n/?a|none|pending)\s*$", re.I)


class PreflightError(ValueError):
    pass


def preflight(plan: dict, inputs: list[dict], synthetic: bool = False) -> str:
    """Return the protocol digest, or raise PreflightError. `synthetic=True` only for tests:
    it allows placeholder text in the plan's decision fields (never in a real run)."""
    if any(not plan.get(k) for k in REQUIRED):
        raise PreflightError("incomplete protocol")
    if not synthetic:
        bad = [k for k in REQUIRED if isinstance(plan[k], str) and (not plan[k].strip() or PLACEHOLDERS.search(plan[k]))]
        if bad:
            raise PreflightError(f"placeholder values are for synthetic tests only: {bad}")
    issue = date.fromisoformat(plan["issue_date"])
    mode = plan.get("mode", "historical_replay")
    if mode not in MODES:
        raise PreflightError("unknown prediction vintage")
    if not re.fullmatch("[0-9a-f]{64}", plan["model_sha256"]):
        raise PreflightError("missing model digest")
    if not inputs or not set(ROLES) <= {x["role"] for x in inputs}:
        raise PreflightError("incomplete inventory")
    for row in inputs:
        if row["role"] not in ROLES:
            raise PreflightError("future material (e.g. outcomes) in the input inventory")
        if row["role"] == "training" and row["fire"] == plan["heldout_fire"]:
            raise PreflightError("held-out fire used in development")
        if not synthetic:
            for key in ("fire", "version", "uri", "availability_evidence"):
                if not isinstance(row.get(key), str) or not row[key].strip() or PLACEHOLDERS.search(row[key]):
                    raise PreflightError("missing or placeholder inventory field " + key)
            if row["role"] == "model" and not row.get("training_data_cutoff"):
                raise PreflightError("all real models need a training cutoff")
        if row["role"] == "training":
            area = row.get("overlap_with_heldout_ha", 0 if synthetic else None)
            if type(area) not in (int, float) or not math.isfinite(area) or area < 0:
                raise PreflightError("declare measured nonnegative overlap, including zero")
            if area > 0 and row.get("overlap_excluded") is not True:
                raise PreflightError("exclude overlap plus declared buffer")
            if area > 0 and not synthetic and not re.fullmatch("[0-9a-f]{64}", str(row.get("mask_sha256", ""))):
                raise PreflightError("missing exclusion mask digest")
        if row["role"] == "issue" and row["fire"] != plan["heldout_fire"]:
            raise PreflightError("wrong issue universe")
        if not row.get("version") or not row.get("availability_evidence"):
            raise PreflightError("historical availability missing")
        available = date.fromisoformat(row["available_on"])
        if row["role"] != "model" or mode == "archived_forecast":
            if available > issue:
                raise PreflightError("asset released too late")
        elif available > issue and not row.get("training_data_cutoff"):
            raise PreflightError("later replay model missing its training cutoff")
        if row["role"] == "model" and row.get("training_data_cutoff") and date.fromisoformat(row["training_data_cutoff"]) > issue:
            raise PreflightError("replay model used later data")
        if row["role"] == "training" and date.fromisoformat(row["target_mature_on"]) > issue:
            raise PreflightError("immature training target")
        actual = hashlib.sha256(Path(row["path"]).read_bytes()).hexdigest()
        if actual != row["sha256"] or (row["role"] == "model" and actual != plan["model_sha256"]):
            raise PreflightError("asset digest mismatch")
    inventory = [{k: v for k, v in row.items() if k != "path"} for row in inputs]
    envelope = {"schema": 2, "synthetic": synthetic, "plan": plan, "inputs": sorted(inventory, key=lambda r: json.dumps(r, sort_keys=True, allow_nan=False))}
    return hashlib.sha256(json.dumps(envelope, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__.splitlines()[2].strip()); return 2
    plan = json.loads(Path(argv[0]).read_text())
    inputs = json.loads(Path(argv[1]).read_text())
    try:
        print(preflight(plan, inputs))
    except PreflightError as e:
        print(f"preflight refused: {e}", file=sys.stderr); return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
