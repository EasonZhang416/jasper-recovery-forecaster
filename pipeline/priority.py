"""Replanting priority components, each scaled 0 to 1 (1 = higher priority).

- risk: cross-validated probability that the cell is slow to recover
- seed: distance to surviving trees (farther = fewer natural seeds = higher priority)
- access: closeness to the nearest road or trail (closer = easier to reach crews = higher)

Distances are clipped at their 99th percentile before scaling so a few remote cells don't
squash everything else (so the top 1% share the value 1); risk is scaled without clipping.
The app breaks ties by risk, then by cell number, and can keep picks at least 500 m apart. The app combines the three with weights the visitor picks
(equal by default).

Roads and trails: Natural Resources Canada CanVec 1:50,000 Transport (Alberta), Open
Government Licence - Canada. OpenStreetMap was the first choice but its download server
could not be reached from the build machine; see DECISIONS.md.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import shapely
from pyproj import Transformer
from shapely.geometry import shape
from shapely.ops import transform

from . import config as C

ROADS = C.ROADS


def _scale(v: np.ndarray, invert: bool = False, clip: bool = True) -> np.ndarray:
    v = np.asarray(v, float)
    hi = np.nanpercentile(v, 99) if clip else np.nanmax(v); lo = np.nanmin(v)
    s = (np.clip(v, lo, hi) - lo) / (hi - lo) if hi > lo else np.zeros_like(v)
    return 1 - s if invert else s


def road_distance(d: pd.DataFrame) -> tuple[np.ndarray, dict]:
    if not ROADS.exists():
        raise FileNotFoundError(f"Missing {ROADS}")
    gj = json.loads(ROADS.read_text())
    tf = Transformer.from_crs("EPSG:4326", "EPSG:32611", always_xy=True).transform
    lines = [transform(tf, shape(f["geometry"])) for f in gj["features"]]
    kinds = [f["properties"]["kind"] for f in gj["features"]]
    tree = shapely.STRtree(lines)
    pts = shapely.points(d.x_utm.to_numpy(float), d.y_utm.to_numpy(float))
    idx = tree.nearest(pts)
    dist = shapely.distance(pts, np.asarray(lines, dtype=object)[idx])
    nearest_kind = np.array([kinds[i] for i in idx])
    return dist, {"n_features": len(lines), "nearest_is_trail_share": float((nearest_kind == "trail").mean())}


def run(d: pd.DataFrame, p_risk: np.ndarray) -> dict:
    dist, info = road_distance(d)
    return {
        "risk_s": _scale(p_risk, clip=False),
        "seed_s": _scale(d.seed_source_dist_m.to_numpy(float)),
        "access_s": _scale(dist, invert=True),
        "road_dist_m": dist,
        "info": info | {"road_dist_median_m": float(np.median(dist)),
                        "road_dist_p99_m": float(np.percentile(dist, 99))},
    }
