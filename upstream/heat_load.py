"""Ticket 2: heat load index with a correct angular fold.

What the package did (data/scripts/dem.py and terr_f2.py):
    fa = radians(180 - |aspect - 225|)
That is McCune and Keon (2002) **Equation 1** (latitude, slope and folded aspect; the
coefficients -1.467, 1.582, -1.5, -0.262, 0.607), although the comments call it Equation 3.
The fold is missing its outer absolute value, so for aspects below 45 degrees it returns a
negative angle: 0 deg folds to -45 instead of 45, and 359 deg folds to 46. sin(fa) changes sign
across north, so north-north-east slopes got the wrong heat load.

Correction (first step, as the brief asks): keep the Equation 1 coefficients and the package's
latitudes (52.8 deg Jasper, 53.1 deg Chetamon), and fold on the circular angular distance from
45 deg (north-east):
    folded = |((aspect - 45 + 180) mod 360) - 180|      -> 0 at 45 deg (NE), 180 at 225 deg (SW)
This equals McCune and Keon's |180 - |aspect - 225|| for every aspect in [0, 360). Flat pixels
(slope < 2 deg, aspect stored as -1) take the flat-slope value exp(-1.467 + 1.582 cos L) before
any direction-dependent term is applied. Degrees are converted to radians once.

Switching to Equation 3 (the heat-load form) would be a separate, named methodological change.

Run:  JASPER_PACKAGE=/path/to/Jasper_Project_Package python -m upstream.heat_load OUTDIR
Writes OUTDIR/<fire>_heat_load_index_eq1fold_30m_utm11n.tif, a legacy-minus-corrected difference
map, and data/derived/v2/<fire>_heat_load_cells.csv (cell_id, legacy and corrected cell means).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio

from .common import FIRES, cell_index, cell_pixels, fire_dir, grid20, read, sha256, to_grid20

FLAT_SLOPE_DEG = 2.0
B0, B_COS_COS, B_COSA, B_SIN, B_SINA = -1.467, 1.582, -1.5, -0.262, 0.607


def fold_deg(aspect_deg: np.ndarray) -> np.ndarray:
    """Circular angular distance from 45 deg, in degrees (0..180)."""
    a = np.asarray(aspect_deg, float)
    return np.abs((a - 45.0 + 180.0) % 360.0 - 180.0)


def legacy_fold_deg(aspect_deg: np.ndarray) -> np.ndarray:
    """The package's fold, kept to document the defect: 180 - |aspect - 225|."""
    return 180.0 - np.abs(np.asarray(aspect_deg, float) - 225.0)


def heat_load_eq1(slope_deg: np.ndarray, aspect_deg: np.ndarray, lat_deg: float, fold=fold_deg) -> np.ndarray:
    """McCune and Keon (2002) Equation 1 with the folded aspect; flat pixels use the flat rule."""
    slope = np.asarray(slope_deg, float)
    aspect = np.asarray(aspect_deg, float)
    flat = (slope < FLAT_SLOPE_DEG) | (aspect < 0) | ~np.isfinite(aspect)
    L = np.radians(lat_deg)
    S = np.radians(slope)
    A = np.radians(fold(np.where(flat, 0.0, aspect)))
    h = np.exp(B0 + B_COS_COS * np.cos(L) * np.cos(S) + B_COSA * np.cos(A) * np.sin(S) * np.sin(L)
               + B_SIN * np.sin(L) * np.sin(S) + B_SINA * np.sin(A) * np.sin(S))
    h = np.where(flat, np.exp(B0 + B_COS_COS * np.cos(L)), h)
    return np.where(np.isfinite(slope), h, np.nan)


def run_fire(fire: str, outdir: Path, derived: Path) -> dict:
    fd = fire_dir(fire)
    slope, T30, crs, _ = read(fd / "terrain/slope_deg_30m_utm11n.tif")
    aspect, _, _, nd = read(fd / "terrain/aspect_deg_30m_utm11n.tif")
    legacy, _, _, _ = read(fd / "terrain/heat_load_index_30m_utm11n.tif")
    aspect = np.where(aspect == nd, np.nan, aspect)
    lat = FIRES[fire]["lat_deg"]
    fixed = heat_load_eq1(slope, aspect, lat).astype(np.float32)
    rebuilt_legacy = heat_load_eq1(slope, aspect, lat, fold=legacy_fold_deg).astype(np.float32)
    legacy_err = float(np.nanmax(np.abs(rebuilt_legacy - legacy)))
    prof = dict(driver="GTiff", height=slope.shape[0], width=slope.shape[1], count=1, crs=crs, transform=T30,
                compress="deflate", tiled=True, dtype="float32", nodata=np.nan)
    outdir.mkdir(parents=True, exist_ok=True)
    with rasterio.open(outdir / f"{fire}_heat_load_index_eq1fold_30m_utm11n.tif", "w", **prof) as o:
        o.write(fixed, 1)
    with rasterio.open(outdir / f"{fire}_heat_load_index_corrected_minus_legacy_30m_utm11n.tif", "w", **prof) as o:
        o.write(fixed - legacy, 1)

    # Aggregate to cells through the normal path: 30 m -> 20 m bilinear, then 5x5 mean.
    T20, shape20, _ = grid20(fire)
    cells = pd.read_csv(fd / FIRES[fire]["cells_all"], usecols=["cell_id", "x_utm", "y_utm", "heat_load_index"])
    rr, cc = cell_index(T20, cells.x_utm.to_numpy(), cells.y_utm.to_numpy())
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        new_c = np.nanmean(cell_pixels(to_grid20(fixed, T30, crs, T20, shape20), rr, cc), (1, 2))
        old_c = np.nanmean(cell_pixels(to_grid20(legacy, T30, crs, T20, shape20), rr, cc), (1, 2))
    agg_err = float(np.nanmax(np.abs(old_c - cells.heat_load_index.to_numpy())))
    out = pd.DataFrame({"cell_id": cells.cell_id, "heat_load_index_legacy": np.round(old_c, 5),
                        "heat_load_index": np.round(new_c, 5)})
    derived.mkdir(parents=True, exist_ok=True)
    out.to_csv(derived / f"{fire}_heat_load_cells.csv", index=False)
    diff = out.heat_load_index - cells.heat_load_index
    fo = pd.read_csv(fd / FIRES[fire]["forest"], usecols=["cell_id"])
    dfo = diff[cells.cell_id.isin(fo.cell_id).to_numpy()]
    return {"fire": fire, "latitude_deg": lat,
            "pixels_changed_gt_0.001": int(np.nansum(np.abs(fixed - legacy) > 1e-3)),
            "legacy_formula_rebuild_max_abs_error": legacy_err,
            "legacy_cell_aggregation_max_abs_error": agg_err,
            "forest_cells": int(len(dfo)),
            "forest_cells_changed_gt_0.001": int((dfo.abs() > 1e-3).sum()),
            "forest_cells_changed_gt_0.01": int((dfo.abs() > 1e-2).sum()),
            "forest_cells_max_change": float(dfo.abs().max()),
            "inputs": {p: sha256(fd / p) for p in ("terrain/slope_deg_30m_utm11n.tif", "terrain/aspect_deg_30m_utm11n.tif",
                                                   "terrain/heat_load_index_30m_utm11n.tif")}}


def main(argv: list[str]) -> int:
    import json
    outdir = Path(argv[1]) if len(argv) > 1 else Path("/tmp/jasper_upstream_v2")
    from .build import DERIVED
    res = [run_fire(f, outdir, DERIVED) for f in FIRES]
    print(json.dumps(res, indent=1))
    (DERIVED / "heat_load_summary.json").write_text(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
