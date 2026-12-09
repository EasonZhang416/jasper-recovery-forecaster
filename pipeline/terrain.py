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
    """Hillshade warped to Web Mercator, so MapLibre can place it exactly by its four corners.

    (An image is stretched evenly between its corners in Web Mercator; a UTM image placed that
    way drifts by tens of metres in the middle.)
    """
    from rasterio.warp import Resampling, calculate_default_transform, reproject
    with rasterio.open(DEM) as r:
        z = r.read(1).astype(float)
        res = r.res[0]
        z = np.where(np.isfinite(z), z, np.nanmean(z))
        hs = hillshade(z, res).astype(np.float32)
        dst_crs = "EPSG:3857"
        tr, w, h = calculate_default_transform(r.crs, dst_crs, r.width, r.height, *r.bounds)
        dst = np.zeros((h, w), np.float32)
        reproject(hs, dst, src_transform=r.transform, src_crs=r.crs, dst_transform=tr, dst_crs=dst_crs,
                  resampling=Resampling.bilinear, src_nodata=None, dst_nodata=0)
    img = Image.fromarray((np.clip(dst, 0, 1) * 255).astype(np.uint8), mode="L")
    path = out / "hillshade.png"
    img.save(path, optimize=True)
    left, top = tr * (0, 0); right, bottom = tr * (w, h)
    tf = Transformer.from_crs("EPSG:3857", "EPSG:4326", always_xy=True)
    corners = [tf.transform(x, y) for x, y in ((left, top), (right, top), (right, bottom), (left, bottom))]
    return {"file": "hillshade.png", "corners": [[round(a, 6), round(c, 6)] for a, c in corners],
            "crs": "EPSG:3857", "source": "Copernicus DEM GLO-30, 30 m, sun from the northwest at 45 degrees"}
