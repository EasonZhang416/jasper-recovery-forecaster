"""Hillshade for the app's terrain basemap, from the project's 30 m Copernicus DEM."""
from __future__ import annotations

import numpy as np
import rasterio
from PIL import Image
from pyproj import Transformer

from . import config as C

DEM = C.RAW / "dem_elevation_m_30m_utm11n.tif"


def hillshade(z: np.ndarray, res: float, azimuth: float = 315, altitude: float = 45) -> np.ndarray:
    dy, dx = np.gradient(z, res)
    slope = np.arctan(np.hypot(dx, dy))
    aspect = np.arctan2(-dx, dy)
    az, alt = np.deg2rad(azimuth), np.deg2rad(altitude)
    hs = np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect)
    return np.clip(hs, 0, 1)


def run(out) -> dict:
    with rasterio.open(DEM) as r:
        z = r.read(1).astype(float)
        b = r.bounds
        res = r.res[0]
    z = np.where(np.isfinite(z), z, np.nanmean(z))
    hs = hillshade(z, res)
    img = Image.fromarray((hs * 255).astype(np.uint8), mode="L")
    path = out / "hillshade.png"
    img.save(path, optimize=True)
    tf = Transformer.from_crs("EPSG:32611", "EPSG:4326", always_xy=True)
    corners = [tf.transform(x, y) for x, y in ((b.left, b.top), (b.right, b.top), (b.right, b.bottom), (b.left, b.bottom))]
    return {"file": "hillshade.png", "corners": [[round(a, 6), round(c, 6)] for a, c in corners],
            "source": "Copernicus DEM GLO-30, 30 m, sun from the northwest at 45 degrees"}
