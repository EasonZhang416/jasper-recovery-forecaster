"""Round 3, work package 1: plant-record statistics without distributing individual records.

The v2 file `inat_postfire_research_cells.csv` (still in history, unchanged) carries one row per
observation with observer login, date, taxon, licence and a geolocatable cell ID; 174 of its
records have no open licence ("all rights reserved"). What to distribute, keep private and
credit is the team's decision. This script offers the computational alternative: per-clustering
count tables (sufficient statistics) that reproduce every published plant-record number,
including the block, observer and cell bootstraps, with opaque observer keys.

Each table has one row per (cluster, label) with record, introduced-flag and tree-taxon counts:
  inat_counts_by_block.csv     block_2km_merged, y, records, introduced, tree
  inat_counts_by_observer.csv  observer_key (opaque; numbered in sorted login order), top_observer, y, records, introduced, tree
  inat_counts_by_cell.csv      cell_id, y, records, introduced, tree
  inat_counts_summary.json     unit counts, filter steps, licences, introduced-taxon counts

Limits (stated in the JSON): a cross-cluster analysis, such as resampling observers within
blocks, needs the governed record-level table; these tables support only one clustering at a
time. Observer keys are opaque numbers, not logins, and are not stable across data versions.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from .biodiversity import records
from .common import package_data, sha256


def build(outdir) -> dict:
    out, steps, gb = records()
    lab = pd.read_csv(package_data() / "jasper_100m_forest_cells_analysis.csv",
                      usecols=["cell_id", "block_2km_merged", "lagging_q25"])
    lab = lab[lab.lagging_q25.notna()]
    lab["y"] = lab.lagging_q25.astype(bool).astype(int)
    q = out.merge(lab[["cell_id", "block_2km_merged", "y"]], on="cell_id", how="inner")
    # Opaque keys numbered in the sorted order the record-level bootstrap used, so the observer
    # bootstrap reproduces the published interval draw for draw. The observer with the most
    # records (value_counts order, as the pipeline picked it) is marked, not named.
    key = {u: i + 1 for i, u in enumerate(sorted(q.user_login.unique()))}
    q["observer_key"] = q.user_login.map(key)
    top = q.user_login.value_counts().index[0]
    files = {}
    for unit, name in (("block_2km_merged", "block"), ("observer_key", "observer"), ("cell_id", "cell")):
        t = q.groupby([unit, "y"]).agg(records=("inat_id", "size"), introduced=("introduced_flag", "sum"),
                                       tree=("tree_taxon", "sum")).reset_index().sort_values([unit, "y"])
        t[["introduced", "tree"]] = t[["introduced", "tree"]].astype(int)
        if unit == "observer_key":
            t["top_observer"] = t.observer_key == key[top]
        p = outdir / f"inat_counts_by_{name}.csv"
        t.to_csv(p, index=False)
        files[p.name] = p
    gid = gb.references.astype(str).str.extract(r"observations/(\d+)")[0].astype(float)
    # Edge/coordinate uncertainty: a record whose positional-accuracy circle crosses its 100 m
    # cell's edge could belong to a neighbouring cell (WP6). Recompute the label shares without them.
    raw = pd.read_csv(package_data() / "biodiversity" / "inaturalist_plants_2018-2026_jasper.csv",
                      usecols=["id", "x_utm", "y_utm"]).drop_duplicates("id").set_index("id")
    cxy = pd.read_csv(package_data() / "jasper_100m_forest_cells_analysis.csv", usecols=["cell_id", "x_utm", "y_utm"]).set_index("cell_id")
    dx = (raw.x_utm.reindex(q.inat_id).to_numpy() - cxy.x_utm.reindex(q.cell_id).to_numpy())
    dy = (raw.y_utm.reindex(q.inat_id).to_numpy() - cxy.y_utm.reindex(q.cell_id).to_numpy())
    edge_m = 50 - np.maximum(np.abs(dx), np.abs(dy))
    unsure = q.positional_accuracy.to_numpy(float) > edge_m

    def shares(f):
        g = f.groupby("y").agg(records=("inat_id", "size"), introduced=("introduced_flag", "sum"), tree=("tree_taxon", "sum"))
        return {("lagging" if y else "not_lagging"): {"records": int(r.records), "introduced_share": float(r.introduced / r.records),
                                                     "tree_share": float(r.tree / r.records)} for y, r in g.iterrows()}
    edge = {"definition": "positional accuracy (m) larger than the distance from the point to its 100 m cell's nearest edge",
            "records_edge_uncertain": int(unsure.sum()), "records": int(len(q)),
            "median_distance_to_edge_m": float(np.median(edge_m)), "max_point_to_cell_centre_offset_m": float(np.nanmax(np.maximum(np.abs(dx), np.abs(dy)))),
            "shares_all_records": shares(q), "shares_without_edge_uncertain": shares(q[~unsure])}
    summary = {
        "edge_uncertainty": edge,
        "records": int(len(q)), "cells": int(q.cell_id.nunique()), "blocks": int(q.block_2km_merged.nunique()),
        "observers": int(q.observer_key.nunique()), "taxa": int(q.taxon_name.nunique()),
        "filter_steps": steps,
        "gbif": {"gbif_rows": int(len(gb)), "gbif_from_inaturalist": int(gb.from_inaturalist.sum()),
                 "gbif_not_inaturalist": int((~gb.from_inaturalist).sum()),
                 "kept_records_also_in_gbif": int(out.inat_id.isin(gid).sum())},
        "licences_records_in_forest_cells": out.license.value_counts().to_dict(),
        "licences_records_in_labelled_cells": q.license.value_counts().to_dict(),
        "introduced_taxa_counts": q[q.introduced_flag].taxon_name.value_counts().to_dict(),
        "introduced_flag_source": "iNaturalist taxon 'introduced' attribute for the place queried (not a local invasive-species determination)",
        "supports": ["record shares by label", "block, observer and cell cluster bootstraps (one clustering at a time)",
                     "leave-top-observer-out shares (top_observer)", "recorded-cell sets for effort bias"],
        "does_not_support": ["resampling two clusterings jointly (observers within blocks)", "re-filtering by date, accuracy or licence",
                             "crediting individual observers (needs the governed record table)"],
        "inputs": {p.name: sha256(p) for p in (package_data() / "biodiversity" / "inaturalist_plants_2018-2026_jasper.csv",
                                               package_data() / "biodiversity" / "gbif_plants_2018-2026_jasper.csv")},
    }
    (outdir / "inat_counts_summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n")
    return {k: summary[k] for k in ("records", "cells", "blocks", "observers", "taxa")}
