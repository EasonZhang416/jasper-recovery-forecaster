"""Ticket 5: occurrence-to-cell join for the biodiversity check.

Keeps iNaturalist plant records that are research grade, not obscured, positional accuracy
<= 100 m, and observed after the fire (period == post_fire, i.e. on or after 22 Jul 2024), and
joins each to the 100 m Jasper cell lattice. GBIF is used only to deduplicate and to count:
nearly all its records in the area are iNaturalist research-grade copies (matched here by
observation URL), so pooling the two would count the same sighting twice.

Output: data/derived/v2/inat_postfire_research_cells.csv (one row per record, with observer,
licence, taxon, introduced flag and cell_id) and biodiversity_sources.json (counts, licences).
Unrecorded cells are not "absent": they simply have no records.
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from .common import package_data, sha256

TREE_GENERA = "Pinus Picea Abies Pseudotsuga Larix Populus Betula Thuja Tsuga Juniperus".split()


def records() -> tuple[pd.DataFrame, dict, pd.DataFrame]:
    """Filtered, cell-joined record table (in memory only), filter counts and the GBIF table."""
    bd = package_data() / "biodiversity"
    i = pd.read_csv(bd / "inaturalist_plants_2018-2026_jasper.csv")
    gb = pd.read_csv(bd / "gbif_plants_2018-2026_jasper.csv", low_memory=False)
    cells = pd.read_csv(package_data() / "jasper_100m_forest_cells_analysis.csv", usecols=["cell_id", "x_utm", "y_utm"])
    steps = {"inat_rows": int(len(i))}
    q = i[i.quality_grade == "research"]; steps["research_grade"] = int(len(q))
    q = q[~q.obscured.fillna(False).astype(bool)]; steps["not_obscured"] = int(len(q))
    q = q[q.positional_accuracy.le(100)]; steps["accuracy_le_100m"] = int(len(q))
    q = q[q.period == "post_fire"].copy(); steps["post_fire"] = int(len(q))
    q = q.drop_duplicates("id"); steps["unique_ids"] = int(len(q))
    px, py = cells.x_utm.iloc[0] % 100, cells.y_utm.iloc[0] % 100
    q["cx"] = np.floor((q.x_utm - px + 50) / 100) * 100 + px
    q["cy"] = np.floor((q.y_utm - py + 50) / 100) * 100 + py
    q = q.merge(cells.rename(columns={"x_utm": "cx", "y_utm": "cy"}), on=["cx", "cy"], how="inner", suffixes=("_pkg", ""))
    steps["in_forest_cells"] = int(len(q))
    q["genus"] = q.taxon_name.str.split().str[0]
    q["tree_taxon"] = q.genus.isin(TREE_GENERA)
    q["introduced_flag"] = q.introduced.eq(True)
    out = q[["id", "observed_on", "taxon_name", "taxon_rank", "genus", "introduced_flag", "tree_taxon", "user_login",
             "license", "positional_accuracy", "cell_id"]].rename(columns={"id": "inat_id"})
    out["license"] = out.license.fillna("none (all rights reserved)")
    return out.sort_values("inat_id").reset_index(drop=True), steps, gb


def build():
    from .build import DERIVED
    bd = package_data() / "biodiversity"
    out, steps, gb = records()
    DERIVED.mkdir(parents=True, exist_ok=True)
    out.sort_values("inat_id").to_csv(DERIVED / "inat_postfire_research_cells.csv", index=False)
    gid = gb.references.astype(str).str.extract(r"observations/(\d+)")[0].astype(float)
    info = {"filter_steps": steps,
            "gbif_rows": int(len(gb)), "gbif_from_inaturalist": int(gb.from_inaturalist.sum()),
            "gbif_not_inaturalist": int((~gb.from_inaturalist).sum()),
            "kept_records_also_in_gbif": int(out.inat_id.isin(gid).sum()),
            "licences": out.license.value_counts().to_dict(),
            "introduced_flag_source": "iNaturalist taxon 'introduced' attribute for the place queried (not a local invasive-species determination)",
            "inputs": {p.name: sha256(p) for p in (bd / "inaturalist_plants_2018-2026_jasper.csv", bd / "gbif_plants_2018-2026_jasper.csv")}}
    (DERIVED / "biodiversity_sources.json").write_text(json.dumps(info, indent=1))
    print(json.dumps({k: v for k, v in info.items() if k != "inputs"}, indent=1))


if __name__ == "__main__":
    build(); sys.exit(0)
