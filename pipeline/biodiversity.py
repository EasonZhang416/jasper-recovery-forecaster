"""What the public plant records can and cannot say (ticket 5).

Unit of every number is named: records, cells, 2 km blocks or observers. Records come from
data/derived/v2/inat_postfire_research_cells.csv (upstream/biodiversity.py: research grade,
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


def _cluster_ci(q: pd.DataFrame, col: str, unit: str) -> dict:
    v = q.groupby([unit, "y"])[col].agg(["size", "sum"]).unstack(fill_value=0)
    rng = np.random.default_rng(C.SEED)
    idx = rng.integers(0, len(v), (N_RESAMPLE, len(v)))
    with np.errstate(invalid="ignore", divide="ignore"):
        out = v["sum"].to_numpy()[idx].sum(1) / v["size"].to_numpy()[idx].sum(1)
    diff = (out[:, 1] - out[:, 0]) * 100
    lo, hi = np.nanpercentile(diff, [2.5, 97.5])
    return {"cluster": unit, "clusters": int(len(v)), "lo_pp": float(lo), "hi_pp": float(hi)}


def run(m: pd.DataFrame, road_dist_m: pd.Series) -> dict:
    path = C.DERIVED / "inat_postfire_research_cells.csv"
    src = json.loads((C.DERIVED / "biodiversity_sources.json").read_text())
    r = pd.read_csv(path)
    lab = m[["cell_id", "block_2km_merged", "y_lag"]]
    q = r.merge(lab, on="cell_id", how="inner").rename(columns={"y_lag": "y"})
    out = {"source": "iNaturalist research-grade plant records after the fire (via upstream/biodiversity.py)",
           "filters": src["filter_steps"], "gbif": {k: src[k] for k in ("gbif_rows", "gbif_from_inaturalist", "gbif_not_inaturalist",
                                                                        "kept_records_also_in_gbif")},
           "licences_records": src["licences"],
           "units": {"records": int(len(q)), "cells": int(q.cell_id.nunique()), "blocks": int(q.block_2km_merged.nunique()),
                     "observers": int(q.user_login.nunique()), "taxa": int(q.taxon_name.nunique()),
                     "labelled_cells_total": int(len(m)), "labelled_cells_with_records_share": float(q.cell_id.nunique() / len(m))}}
    for col, name in (("introduced_flag", "introduced_flag"), ("tree_taxon", "tree_taxon")):
        tab = pd.crosstab(q.y, q[col]).reindex(index=[0, 1], columns=[False, True], fill_value=0)
        res = {"records_slow": [int(tab.loc[1, True]), int(tab.loc[1].sum())],
               "records_other": [int(tab.loc[0, True]), int(tab.loc[0].sum())],
               "share_slow": float(tab.loc[1, True] / tab.loc[1].sum()), "share_other": float(tab.loc[0, True] / tab.loc[0].sum()),
               "record_level_chi2_p": float(chi2_contingency(tab.to_numpy()).pvalue),
               "record_level_note": "treats records as independent, which they are not",
               "difference_ci_pp": [_cluster_ci(q, col, u) for u in ("block_2km_merged", "user_login", "cell_id")]}
        top = q.user_login.value_counts().index[0]
        res["without_top_observer"] = {str(k): float(v) for k, v in q[q.user_login != top].groupby("y")[col].mean().items()}
        out[name] = res
    out["top_observer_records"] = int(q.user_login.value_counts().iloc[0])
    rec = m.cell_id.isin(q.cell_id).to_numpy()
    rd = road_dist_m.to_numpy(float)
    out["effort_bias"] = {"median_travel_proxy_m_recorded_cells": float(np.median(rd[rec])),
                          "median_travel_proxy_m_unrecorded_cells": float(np.median(rd[~rec])),
                          "note": "Distance to the nearest mapped road or trail (CanVec 2018), a travel proxy."}
    out["introduced_taxa_top"] = q[q.introduced_flag].taxon_name.value_counts().head(8).to_dict()
    out["claims"] = {
        "supported": "Where people photographed plants after the fire, records from slow-to-recover cells carried iNaturalist's introduced flag somewhat more often (record shares above).",
        "not_supported": ["that slow cells have more invasive species (the flag is not a local determination, and the block-resampled interval includes zero)",
                          "anything about unrecorded cells (unknown, not absent)",
                          "tree seedling recruitment or the effect of any treatment (needs plot data with access and metadata)"]}
    return out
