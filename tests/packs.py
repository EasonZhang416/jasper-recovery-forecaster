"""Read the app's binary packs the same way the browser does."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

DATA = Path(__file__).resolve().parents[1] / "site" / "data"


def manifest(data: Path = DATA) -> dict:
    return json.loads((data / "manifest.json").read_text())


def read_pack(entry: dict, data: Path = DATA) -> dict[str, np.ndarray]:
    raw = (data / entry["file"]).read_bytes()
    out = {}
    for a in entry["arrays"]:
        dt = np.dtype(a["dtype"]).newbyteorder("<")
        v = np.frombuffer(raw, dtype=dt, count=a["length"], offset=a["offset"]).astype(float)
        if a["nodata"] is not None:
            v[v == a["nodata"]] = np.nan
        out[a["key"]] = v * a["scale"]
    return out


def pack(name: str, data: Path = DATA) -> dict[str, np.ndarray]:
    e = next(f for f in manifest(data)["files"] if f["file"] == f"{name}.bin")
    return read_pack(e, data)
