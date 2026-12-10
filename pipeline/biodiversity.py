"""What the public plant records can and cannot say (ticket 5).

Unit of every number is named: records, cells, 2 km blocks or observers. Records come from
the v3 per-clustering count tables (round 3), which reproduce the v2 record-level numbers;
formerly data/derived/v2/inat_postfire_research_cells.csv (upstream/biodiversity.py: research grade,
not obscured, accuracy <= 100 m, after the fire, joined to labelled cells).

- Descriptive proportions of records carrying iNaturalist's "introduced" flag (and of tree-taxon
  records) in slow-to-recover versus other cells.
- The ordinary record-level chi-square p-value is reported but treats records as independent;
  intervals for the difference resample whole clusters (blocks, observers or cells; 4,000 draws).
- Sampling effort: recorded cells sit much nearer roads and trails than unrecorded ones, and
  one observer contributes many records, so the records are not a sample of the burn.
- A record of a tree taxon is not evidence of seedling recruitment, and the "introduced" flag is
  not a local invasive-species determination. Unrecorded cells have unknown species status.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency

from . import config as C

N_RESAMPLE = 4000


def _cluster_ci_counts(v: pd.DataFrame, unit: str, col: str) -> dict:
    """Cluster bootstrap of the slow-minus-other share difference from a per-cluster count table."""
    w = v.pivot_table(index=unit, columns="y", values=["records", col], aggfunc="sum", fill_value=0)
    w = w.reindex(columns=pd.MultiIndex.from_product([["records", col], [0, 1]]), fill_value=0)
    size = w["records"].to_numpy(); hit = w[col].to_numpy()
    rng = np.random.default_rng(C.SEED)
    idx = rng.integers(0, len(w), (N_RESAMPLE, len(w)))
    with np.errstate(invalid="ignore", divide="ignore"):
        out = hit[idx].sum(1) / size[idx].sum(1)
    diff = (out[:, 1] - out[:, 0]) * 100
    lo, hi = np.nanpercentile(diff, [2.5, 97.5])
    return {"cluster": unit, "clusters": int(len(w)), "lo_pp": float(lo), "hi_pp": float(hi)}


UNIT_NAMES = {"block": "block_2km_merged", "observer": "user_login", "cell": "cell_id"}  # names used in report.json


def run(m: pd.DataFrame, road_dist_m: pd.Series) -> dict:
    """Round 3 (WP1): computed from the v3 per-clustering count tables, not the record table."""
    V = C.DERIVED_V3
    src = json.loads((V / "inat_counts_summary.json").read_text())
    tabs = {k: pd.read_csv(V / f"inat_counts_by_{k}.csv") for k in ("block", "observer", "cell")}
    lab = set(m.cell_id)
    cell = tabs["cell"]
    assert set(cell.cell_id) <= lab, "count table has cells outside the labelled set"
    out = {"source": "iNaturalist research-grade plant records after the fire, as per-clustering count tables (upstream/biodiversity_counts.py, data v3)",
           "filters": src["filter_steps"], "gbif": src["gbif"],
           "licences_records": src["licences_records_in_forest_cells"],
           "licences_records_labelled_cells": src["licences_records_in_labelled_cells"],
           "distribution": {"record_level_table": "data/derived/v2/inat_postfire_research_cells.csv (published in rc2-2026-12-10; one row per observation with observer login, date, taxon, licence and cell ID; 174 records carry no open licence). Whether to keep distributing it is a team decision.",
                            "used_by_this_release": "per-clustering count tables with opaque observer keys (data/derived/v3/inat_counts_by_*.csv)",
                            "supports": src["supports"], "does_not_support": src["does_not_support"]},
           "units": {"records": int(cell.records.sum()), "cells": int(cell.cell_id.nunique()),
                     "blocks": int(tabs["block"].block_2km_merged.nunique()),
                     "observers": int(tabs["observer"].observer_key.nunique()), "taxa": int(src["taxa"]),
                     "labelled_cells_total": int(len(m)), "labelled_cells_with_records_share": float(cell.cell_id.nunique() / len(m))}}
    tot = cell.groupby("y")[["records", "introduced", "tree"]].sum().reindex([0, 1], fill_value=0)
    for col, name in (("introduced", "introduced_flag"), ("tree", "tree_taxon")):
        tab = np.array([[tot.loc[0, "records"] - tot.loc[0, col], tot.loc[0, col]],
                        [tot.loc[1, "records"] - tot.loc[1, col], tot.loc[1, col]]])
        res = {"records_slow": [int(tab[1, 1]), int(tab[1].sum())],
               "records_other": [int(tab[0, 1]), int(tab[0].sum())],
               "share_slow": float(tab[1, 1] / tab[1].sum()), "share_other": float(tab[0, 1] / tab[0].sum()),
               "record_level_chi2_p": float(chi2_contingency(tab).pvalue),
               "record_level_note": "treats records as independent, which they are not",
               "difference_ci_pp": [_cluster_ci_counts(tabs[k], c, col) | {"cluster": UNIT_NAMES[k]}
                                    for k, c in (("block", "block_2km_merged"), ("observer", "observer_key"), ("cell", "cell_id"))]}
        ob = tabs["observer"]; rest = ob[~ob.top_observer].groupby("y")[["records", col]].sum()
        res["without_top_observer"] = {str(k): float(r[col] / r["records"]) for k, r in rest.iterrows()}
        out[name] = res
    out["top_observer_records"] = int(tabs["observer"][tabs["observer"].top_observer].records.sum())
    rec = m.cell_id.isin(cell.cell_id).to_numpy()
    rd = road_dist_m.to_numpy(float)
    out["effort_bias"] = {"median_travel_proxy_m_recorded_cells": float(np.median(rd[rec])),
                          "median_travel_proxy_m_unrecorded_cells": float(np.median(rd[~rec])),
                          "note": "Distance to the nearest mapped road or trail (CanVec 2018), a travel proxy."}
    out["edge_uncertainty"] = src["edge_uncertainty"]
    out["introduced_taxa_top"] = dict(list(src["introduced_taxa_counts"].items())[:8])
    out["claims"] = {
        "supported": "Where people photographed plants after the fire, records from slow-to-recover cells carried iNaturalist's introduced flag somewhat more often (record shares above).",
        "not_supported": ["that slow cells have more invasive species (the flag is not a local determination, and the block-resampled interval includes zero)",
                          "anything about unrecorded cells (unknown, not absent)",
                          "tree seedling recruitment or the effect of any treatment (needs plot data with access and metadata)"]}
    return out
