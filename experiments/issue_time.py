"""Issue-date evaluation boundary (round 3, work package 4): schema, availability and sealing.

Status: EXPLORATORY. The team has not yet frozen the survey objective, the patch definition or
an untouched test fire, so nothing built here is a confirmatory result. Jasper and Chetamon have
both influenced development. The code provides the boundary a confirmatory run would use:

1. An availability inventory names every input column, the product it comes from and the
   earliest date it was public. `check_available` refuses any column published after the issue
   date, so a late-published input can never be called issue-date valid.
2. `prepare` splits an archive table into an ISSUE directory (issue-time columns only, plus the
   inventory) and a separate OUTCOME directory (later labels with a QA reason per eligible ID).
3. The issue step (experiments/dated_replay.py issue) reads only the issue directory and writes
   a sealed manifest: input hashes, stable IDs, thresholds, predictions, patches and picks.
4. Scoring runs in a second process, verifies the seal, and joins outcomes.

`training_transitions` applies the same boundary across fires: a transition from an older fire
enters training only if its target summer was public by the issue date.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

EXPLORATORY = {
    "status": "exploratory",
    "why": ["survey objective, patch definition and test fire are not yet approved by the team",
            "Jasper and Chetamon have both influenced development (no untouched fire)",
            "the Chetamon cell universe comes from an NBAC perimeter of unknown vintage (not archived at issue)"],
    "confirmatory_requires": ["team-approved endpoint, visit unit, patch rule, budget and travel constraint",
                              "an unopened test fire with an archived issue-date perimeter",
                              "a locked protocol (this manifest's parameters) registered before outcomes are opened"],
}


@dataclass(frozen=True)
class Source:
    product: str
    public: date          # earliest date the value could be known
    note: str = ""


S2 = "Sentinel-2 L2A composite (Copernicus, public within days of acquisition)"
# Chetamon 2022 (fire Sep-Oct 2022). Dates are the end of each composite window plus a margin.
CHETAMON_INVENTORY: dict[str, Source] = {
    "cell_id": Source("package 100 m lattice", date(2022, 10, 31), "lattice fixed by the 20 m S2 grid"),
    "x_utm": Source("package 100 m lattice", date(2022, 10, 31)),
    "y_utm": Source("package 100 m lattice", date(2022, 10, 31)),
    "lon": Source("package 100 m lattice", date(2022, 10, 31)),
    "lat": Source("package 100 m lattice", date(2022, 10, 31)),
    "tree_frac_2021": Source("ESA WorldCover 2021", date(2022, 10, 28)),
    "valid_px_pre2022": Source(S2 + ", Aug 2022", date(2022, 9, 15)),
    "ndvi_pre2022": Source(S2 + ", Aug 2022", date(2022, 9, 15)),
    "nbr_pre2022": Source(S2 + ", Aug 2022", date(2022, 9, 15)),
    "dnbr_initial_x1000": Source(S2 + ", Aug and Sep 25-Oct 31 2022", date(2022, 11, 15)),
    "ndvi_post2022ia": Source(S2 + ", Sep 25-Oct 31 2022", date(2022, 11, 15)),
    "nbr_post2022ia": Source(S2 + ", Sep 25-Oct 31 2022", date(2022, 11, 15)),
    "valid_px_ndvi_post2022ia": Source(S2 + ", Sep 25-Oct 31 2022", date(2022, 11, 15)),
    "valid_px_nbr_post2022ia": Source(S2 + ", Sep 25-Oct 31 2022", date(2022, 11, 15)),
    "seed_source_dist_initial_m": Source("derived: initial dNBR + WorldCover 2021", date(2022, 11, 15)),
    "elevation_m": Source("Copernicus DEM GLO-30", date(2021, 12, 31)),
    "slope_deg": Source("Copernicus DEM GLO-30", date(2021, 12, 31)),
    "aspect_class": Source("Copernicus DEM GLO-30", date(2021, 12, 31)),
    "topographic_wetness_index": Source("Copernicus DEM GLO-30", date(2021, 12, 31)),
    "heat_load_index": Source("derived from Copernicus DEM GLO-30 (v2 corrected fold)", date(2021, 12, 31)),
    "ndvi_2023": Source(S2 + ", Aug 15-Sep 30 2023", date(2023, 10, 15)),
    "valid_px_2023": Source(S2 + ", Aug 15-Sep 30 2023", date(2023, 10, 15)),
    "block_2km_merged": Source("package 2 km blocks (merged by cell counts of the released table)", date(2026, 5, 13),
                               "used only to group uncertainty after outcomes are opened, never for selection"),
    # outcome-side columns: never in an issue directory
    "deficit_2026_adj": Source("S2 2026 composite and unburned control cells", date(2026, 10, 15)),
    "ndvi_2024": Source(S2 + ", 2024", date(2024, 10, 15)),
    "ndvi_2026": Source(S2 + ", 2026", date(2026, 10, 15)),
    "valid_px_2026": Source(S2 + ", 2026", date(2026, 10, 15)),
    "nbr_2024": Source(S2 + ", 2024", date(2024, 10, 15)),
    "outcome_available_2024": Source("NDVI support 2023/2024", date(2024, 10, 15)),
    "eligible_at_issue": Source("derived: tree_frac_2021, valid_px_pre2022, dnbr_initial_x1000", date(2022, 11, 15)),
}
# Columns whose stated date is a grouping convenience, not a predictor (allowed after the issue)
GROUPING_ONLY = {"block_2km_merged"}


class LateInputError(ValueError):
    pass


def check_available(columns: list[str], issue: date, inventory: dict[str, Source] = CHETAMON_INVENTORY) -> dict:
    """Every predictor column must have been public by the issue date; unknown columns fail too."""
    out, late, unknown = {}, [], []
    for c in columns:
        if c not in inventory:
            unknown.append(c); continue
        s = inventory[c]
        if s.public > issue and c not in GROUPING_ONLY:
            late.append(f"{c} ({s.product}, public {s.public.isoformat()})")
        out[c] = {"product": s.product, "public": s.public.isoformat(), "note": s.note,
                  "grouping_only": c in GROUPING_ONLY}
    if unknown:
        raise LateInputError(f"no availability record for {unknown}; an undated input is not issue-date valid")
    if late:
        raise LateInputError(f"published after the issue date {issue.isoformat()}: {late}")
    return out


def sha256_file(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def sha256_json(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def stable_cell_id(fire: str, cell_id: int, x: float, y: float) -> str:
    """Geographically meaningful, stable ID: fire, package cell and 100 m UTM 11N cell centre (km)."""
    return f"{fire}-c{int(cell_id)}-E{x / 1000:.1f}N{y / 1000:.1f}"


@dataclass(frozen=True)
class Transition:
    fire: str
    from_year: int
    to_year: int
    public: date  # when the target summer's composite became public


def summer_public(year: int) -> date:
    """Aug 15-Sep 30 composites: treated as public on 15 Oct of that year."""
    return date(year, 10, 15)


def training_transitions(fires: dict[str, tuple[int, list[int]]], issue: date, test_fire: str) -> dict:
    """Transitions usable for a forecast issued on `issue` for `test_fire`.

    fires: name -> (burn year, observed summers). A transition (y-1 -> y) of another fire enters
    only if summer y was public by the issue date; the test fire's own transitions are excluded
    entirely (they belong to its outcome). Returns kept and refused transitions with reasons."""
    kept, refused = [], []
    for name, (burn, years) in fires.items():
        for y0, y1 in zip(years[:-1], years[1:]):
            t = Transition(name, y0, y1, summer_public(y1))
            if name == test_fire:
                refused.append((t, "test fire: its later summers are outcomes"))
            elif t.public > issue:
                refused.append((t, f"target summer {y1} public {t.public.isoformat()}, after the issue date"))
            else:
                kept.append(t)
    return {"kept": kept, "refused": refused}


def prepare(archive: pd.DataFrame, issue: date, issue_cols: list[str], outcome_cols: list[str], universe: pd.Series,
            issue_dir: Path, outcome_dir: Path, fire: str, reasons: pd.Series) -> dict:
    """Split an archive table into an issue directory and an outcome directory."""
    inv = check_available(issue_cols, issue)
    issue_dir.mkdir(parents=True, exist_ok=True); outcome_dir.mkdir(parents=True, exist_ok=True)
    a = archive[universe.to_numpy()].reset_index(drop=True)
    a[issue_cols].to_csv(issue_dir / "cells.csv", index=False, float_format="%.10g")  # portable bytes
    (issue_dir / "inventory.json").write_text(json.dumps(
        {"fire": fire, "issue_date": issue.isoformat(), "columns": inv, **EXPLORATORY}, indent=1) + "\n")
    o = a[["cell_id"] + outcome_cols].copy()
    o["outcome_qa_reason"] = reasons[universe.to_numpy()].reset_index(drop=True).to_numpy()
    o.to_csv(outcome_dir / "outcomes.csv", index=False, float_format="%.10g")
    return {"issue_cells": int(len(a)), "outcome_rows": int(len(o)),
            "missing_outcome": int((o.outcome_qa_reason != "ok").sum())}
