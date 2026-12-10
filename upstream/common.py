"""Shared helpers: package paths and the 100 m cell <-> 20 m pixel lookup used by grid2.py/grid_f2.py."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

import numpy as np
import rasterio
from rasterio.warp import Resampling, reproject

FIRES = {
    "jasper": {"dir": "", "lat_deg": 52.8, "ref_ndvi": "s2_ndvi_2023_aug15-sep30_20m_utm11n.tif",
               "cells_all": "jasper_100m_cells_all.csv", "forest": "jasper_100m_forest_cells_analysis.csv"},
    "chetamon": {"dir": "transfer_test/chetamon_2022", "lat_deg": 53.1,
                 "ref_ndvi": "s2_ndvi_2023_aug15-sep30_20m_utm11n.tif",
                 "cells_all": "chetamon_100m_cells_all.csv", "forest": "chetamon_100m_forest_cells_analysis.csv"},
}


def package_data() -> Path:
    p = os.environ.get("JASPER_PACKAGE")
    if not p:
        raise SystemExit("Set JASPER_PACKAGE to the extracted Jasper_Project_Package folder (it holds data/).")
    d = Path(p) / "data"
    if not (d / "scripts").is_dir():
        raise SystemExit(f"{d} does not look like the package data folder (no scripts/).")
    return d


def fire_dir(fire: str) -> Path:
    return package_data() / FIRES[fire]["dir"] if FIRES[fire]["dir"] else package_data()


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read(path: Path) -> tuple[np.ndarray, rasterio.Affine, object, object]:
    with rasterio.open(path) as s:
        return s.read(1), s.transform, s.crs, s.nodata


def grid20(fire: str):
    """Transform, shape and CRS of the fire's 20 m Sentinel-2 grid (the cell lattice parent)."""
    with rasterio.open(fire_dir(fire) / "sentinel2" / FIRES[fire]["ref_ndvi"]) as s:
        return s.transform, s.shape, s.crs


def cell_index(T, x_utm: np.ndarray, y_utm: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Row/col of each 100 m cell in the 5x5-aggregated 20 m grid (same lattice as grid2.py)."""
    rr = np.round((T.f - np.asarray(y_utm) - 50) / 100).astype(int)
    cc = np.round((np.asarray(x_utm) - 50 - T.c) / 100).astype(int)
    return rr, cc


def cell_pixels(a: np.ndarray, rr: np.ndarray, cc: np.ndarray, scale: int = 5) -> np.ndarray:
    """(n_cells, scale, scale) block of pixels under each cell."""
    k = np.arange(scale)
    return a[rr[:, None, None] * scale + k[None, :, None], cc[:, None, None] * scale + k[None, None, :]]


def to_grid20(a30: np.ndarray, T30, crs, T20, shape20, resampling=Resampling.bilinear) -> np.ndarray:
    """30 m terrain raster to the 20 m grid exactly as grid2.py's t20() does."""
    out = np.full(shape20, np.nan, np.float32)
    reproject(a30.astype(np.float32), out, src_transform=T30, src_crs=crs, dst_transform=T20, dst_crs=crs,
              resampling=resampling, src_nodata=np.nan, dst_nodata=np.nan)
    return out
