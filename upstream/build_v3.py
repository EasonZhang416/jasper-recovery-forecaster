"""Build derived data version v3 (additive): python -m upstream.build_v3

v3 adds files and changes none: v1 (data/raw/) and v2 (data/derived/v2/) stay byte-identical,
and v3's VERSION.json records the v2 files it extends, every package raster it read, and the
processing environment (Python, GDAL, PROJ, platform), so a missing or changed parent fails.

  chetamon_outcome_support.csv / .json   band-specific outcome support (work package 2)
  inat_counts_by_{block,observer,cell}.csv, inat_counts_summary.json   plant-record sufficient
                                         statistics with opaque observer keys (work package 1)
"""
from __future__ import annotations

import json
import platform
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
V2 = ROOT / "data" / "derived" / "v2"
V3 = ROOT / "data" / "derived" / "v3"


def environment() -> dict:
    import numpy
    import pyproj
    import rasterio
    return {"python": platform.python_version(), "platform": platform.platform(), "numpy": numpy.__version__,
            "pandas": pd.__version__, "rasterio": rasterio.__version__, "gdal": rasterio.__gdal_version__,
            "proj": pyproj.proj_version_str}


def main(argv: list[str]) -> int:
    from . import biodiversity_counts, outcome_support
    from .common import package_data, sha256
    V3.mkdir(parents=True, exist_ok=True)
    v2 = pd.read_csv(V2 / "chetamon_100m_cells_v2.csv")
    sup, info = outcome_support.build(v2)
    sup.to_csv(V3 / "chetamon_outcome_support.csv", index=False)
    (V3 / "chetamon_outcome_support.json").write_text(json.dumps(info, indent=1) + "\n")
    print(json.dumps({k: v for k, v in info.items() if k != "inputs"}, indent=1))
    print(biodiversity_counts.build(V3))
    pkg = package_data()
    raster_parents = {f"transfer_test/chetamon_2022/sentinel2/{k}": v for k, v in info["inputs"].items()}
    version = {
        "version": "v3",
        "extends": "v2",
        "built_by": "python -m upstream.build_v3",
        "changes": ["round 3 WP2: band-specific Chetamon outcome support (NBR pixels per summer, NDVI 2026)",
                    "round 3 WP1: plant-record per-clustering count tables with opaque observer keys"],
        "parents_v2": {p.name: sha256(p) for p in sorted(V2.glob("*")) if p.name != "VERSION.json"},
        "parents_package": raster_parents | {
            f"biodiversity/{k}": v for k, v in json.loads((V3 / "inat_counts_summary.json").read_text())["inputs"].items()} | {
            "jasper_100m_forest_cells_analysis.csv": sha256(pkg / "jasper_100m_forest_cells_analysis.csv")},
        "environment": environment(),
        "files": {p.name: sha256(p) for p in sorted(V3.glob("*")) if p.name != "VERSION.json"},
    }
    (V3 / "VERSION.json").write_text(json.dumps(version, indent=1) + "\n")
    print("wrote", V3 / "VERSION.json")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
