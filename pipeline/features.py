"""Derived predictors: slope direction, and the neighbourhood around each cell.

Neighbourhood values average predictors (never outcomes) over the other burned forest cells
within 300 m and 600 m. They describe the patch a cell sits in: how hard the area around it
burned and how far its neighbours are from surviving trees.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

NB_SOURCE = ["dnbr_x1000", "ndvi_post", "nbr_post", "ndvi_pre", "seed_source_dist_m"]
RADII = (300, 600)


def _neighbour_means(xy: np.ndarray, values: dict[str, np.ndarray], radius: float) -> dict[str, np.ndarray]:
    tree = cKDTree(xy)
    nb = tree.query_ball_point(xy, r=radius)
    out = {k: np.full(len(xy), np.nan) for k in values}
    count = np.zeros(len(xy))
    for i, n in enumerate(nb):
        j = [k for k in n if k != i]
        count[i] = len(j)
        if j:
            for k, v in values.items():
                out[k][i] = np.nanmean(v[j])
    out["count"] = count
    return out


def neighbour_matrix(xy: np.ndarray, radius: float):
    """Sparse 0/1 matrix W with W[i, j] = 1 when j != i lies within `radius` of i."""
    from scipy.sparse import coo_matrix
    pairs = cKDTree(xy).query_pairs(r=radius, output_type="ndarray")
    a, b = pairs[:, 0], pairs[:, 1]
    n = len(xy)
    return coo_matrix((np.ones(2 * len(a)), (np.r_[a, b], np.r_[b, a])), shape=(n, n)).tocsr()


def neighbour_mean(W, v: np.ndarray) -> np.ndarray:
    """Mean of v over each cell's neighbours (ignoring missing values), as _neighbour_means does."""
    ok = np.isfinite(v)
    num = W @ np.where(ok, v, 0.0); den = W @ ok.astype(float)
    return np.divide(num, den, out=np.full(len(v), np.nan), where=den > 0)


def add(d: pd.DataFrame) -> pd.DataFrame:
    d = d.copy()
    a = np.deg2rad(d.aspect_deg.fillna(0).to_numpy())
    flat = d.aspect_deg.isna().to_numpy()
    d["northness"] = np.where(flat, 0.0, np.cos(a))
    d["eastness"] = np.where(flat, 0.0, np.sin(a))
    xy = d[["x_utm", "y_utm"]].to_numpy(float)
    vals = {c: d[c].to_numpy(float) for c in NB_SOURCE}
    vals["hi"] = d.severity_class_cfs.isin(["High", "Extreme"]).to_numpy(float)
    for r in RADII:
        res = _neighbour_means(xy, vals, r)
        for k, v in res.items():
            d[f"nb{r}_{k}"] = v
        d[f"nb{r}_dnbr_contrast"] = d.dnbr_x1000 - d[f"nb{r}_dnbr_x1000"]
    return d


NB_FEATURES = [f"nb{r}_{k}" for r in RADII for k in NB_SOURCE + ["hi", "count"]] + [f"nb{r}_dnbr_contrast" for r in RADII]
