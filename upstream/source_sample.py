"""Ticket 6: rebuild one 100 m cell from the public Sentinel-2 archive and compare with the package.

  JASPER_PACKAGE=... python -m upstream.source_sample fetch 3483 2024     # needs network
  python -m upstream.source_sample check                                  # offline, from fixtures

`fetch` reads the scene list the package used (sentinel2/s2_scenes_<year>.txt), fetches each
Earth Search item, and reads a 5 x 5 window of 20 m pixels (red, nir08, swir22 bilinear; SCL
nearest) under the cell. It stores the raw values, each item's acquisition time, processing
baseline and offset flag, and the package's composite values for the same window, in
tests/fixtures/source_sample/<cell>_<year>.npz.

`check` recomposites offline with the package's rules (scripts/s2.py): reflectance = DN x 1e-4
(Earth Search v1 has removed the -1000 offset; items without boa_offset_applied are rejected),
DN <= 0 is missing, same-day scenes are merged by solar day with the EARLIER ACQUISITION TIME
taking precedence (odc-stac's groupby='solar_day' order), SCL classes 4, 5 and 6 are clear,
and the late-summer value is the median over clear days. It also reports the result with plain
item-ID (filename) precedence, which differs for cell 12504 in 2026.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

FIX = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "source_sample"
BANDS = ["red", "nir08", "swir22", "scl"]


def fetch(cell_id: int, year: int) -> Path:
    import pandas as pd
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.windows import from_bounds
    from .common import package_data
    data = package_data()
    df = pd.read_csv(data / "jasper_100m_forest_cells_analysis.csv", usecols=["cell_id", "x_utm", "y_utm"])
    r = df[df.cell_id == cell_id].iloc[0]
    x, y = float(r.x_utm), float(r.y_utm)
    ids = [l.split()[0] for l in (data / f"sentinel2/s2_scenes_{year}.txt").read_text().splitlines() if l.strip()]
    vals, times, meta = [], [], []
    env = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_TIMEOUT="30", GDAL_HTTP_MAX_RETRY="3",
               CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif")
    for i in ids:
        it = json.loads(subprocess.check_output(["curl", "-fsSL", "--retry", "3",
                                                 f"https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a/items/{i}"]))
        arr = []
        with rasterio.Env(**env):
            for b in BANDS:
                with rasterio.open(it["assets"][b]["href"]) as src:
                    arr.append(src.read(1, window=from_bounds(x - 50, y - 50, x + 50, y + 50, src.transform), out_shape=(5, 5),
                                        resampling=Resampling.nearest if b == "scl" else Resampling.bilinear).astype(float))
        vals.append(arr); times.append(it["properties"]["datetime"])
        meta.append({"id": i, "datetime": it["properties"]["datetime"],
                     "processing_baseline": it["properties"].get("s2:processing_baseline"),
                     "boa_offset_applied": it["properties"].get("earthsearch:boa_offset_applied")})
        print(i, it["properties"]["datetime"], flush=True)
    pkg = {}
    for k in ("ndvi", "nbr", "clear_obs_count"):
        with rasterio.open(next((data / "sentinel2").glob(f"s2_{k}_{year}_*.tif"))) as src:
            pkg[k] = src.read(1, window=from_bounds(x - 50, y - 50, x + 50, y + 50, src.transform)).astype(float)
    FIX.mkdir(parents=True, exist_ok=True)
    out = FIX / f"{cell_id}_{year}.npz"
    np.savez_compressed(out, values=np.asarray(vals), pkg_ndvi=pkg["ndvi"], pkg_nbr=pkg["nbr"], pkg_clear=pkg["clear_obs_count"],
                        meta=json.dumps({"cell_id": cell_id, "year": year, "x_utm": x, "y_utm": y, "items": meta}))
    return out


def composite(values: np.ndarray, items: list[dict], order: str = "acquisition"):
    """Recomposite the window. order='acquisition' (package) or 'item_id' (filename)."""
    assert all(m["boa_offset_applied"] or float(m["processing_baseline"] or 0) < 4 for m in items), "uncorrected offset"
    key = (lambda k: (items[k]["datetime"], items[k]["id"])) if order == "acquisition" else (lambda k: items[k]["id"])
    idx = sorted(range(len(items)), key=key)
    days = sorted({items[k]["id"].split("_")[2] for k in idx})
    nd, nb, ok = [], [], []
    for day in days:
        dest = [np.zeros((5, 5)) for _ in BANDS]
        for k in [k for k in idx if items[k]["id"].split("_")[2] == day]:
            for b in range(4):
                miss = dest[b] == 0
                dest[b][miss] = values[k][b][miss]
        red, nir, swir, scl = [d * (1e-4 if b < 3 else 1) for b, d in enumerate(dest)]
        good = np.isin(scl, [4, 5, 6])
        nd.append(np.where(good & (red > 0) & (nir > 0), (nir - red) / (nir + red), np.nan))
        nb.append(np.where(good & (swir > 0) & (nir > 0), (nir - swir) / (nir + swir), np.nan))
        ok.append(good)
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        return np.nanmedian(nd, 0), np.nanmedian(nb, 0), np.sum(ok, 0)


def check() -> dict:
    res = {}
    for f in sorted(p for p in FIX.glob("*.npz") if not p.name.startswith("terrain_")):
        z = np.load(f, allow_pickle=False)
        meta = json.loads(str(z["meta"]))
        out = {}
        for order in ("acquisition", "item_id"):
            ndvi, nbr, clear = composite(z["values"], meta["items"], order)
            out[order] = {"ndvi_mean": float(np.nanmean(ndvi)), "nbr_mean": float(np.nanmean(nbr)), "clear_mean": float(clear.mean()),
                          "ndvi_max_abs_vs_package": float(np.nanmax(np.abs(ndvi - z["pkg_ndvi"]))),
                          "nbr_max_abs_vs_package": float(np.nanmax(np.abs(nbr - z["pkg_nbr"]))),
                          "clear_max_abs_vs_package": float(np.max(np.abs(clear - z["pkg_clear"])))}
        out["package"] = {"ndvi_mean": float(np.nanmean(z["pkg_ndvi"])), "nbr_mean": float(np.nanmean(z["pkg_nbr"]))}
        out["scenes"] = len(meta["items"]); out["days"] = len({m["id"].split("_")[2] for m in meta["items"]})
        res[f.stem] = out
    return res


if __name__ == "__main__":
    if sys.argv[1] == "fetch":
        print(fetch(int(sys.argv[2]), int(sys.argv[3])))
    else:
        print(json.dumps(check(), indent=1))
