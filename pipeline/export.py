"""Write the app's data files and manifest.json.

Cell arrays go into small binary "packs" (typed arrays, little-endian). Each array's dtype,
scale and byte offset are recorded in manifest.json; value = stored integer * scale, and the
nodata integer marks cells without a value. This keeps the first view well under 2 MB.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from . import config as C

NODATA = {"int16": -32768, "uint8": 255, "int32": -2147483648, "float32": None}


class Pack:
    def __init__(self, name: str, script: str, rows: int):
        self.name, self.script, self.rows = name, script, rows
        self.arrays: list[dict] = []
        self.chunks: list[bytes] = []
        self.offset = 0

    def add(self, key: str, values, dtype: str, scale: float = 1.0, unit: str = "") -> None:
        v = np.asarray(values, float)
        if len(v) != self.rows:
            raise ValueError(f"{self.name}.{key}: {len(v)} values, expected {self.rows}")
        nd = NODATA[dtype]
        if dtype == "float32":
            raw = v.astype("<f4"); decimals = None
        else:
            q = np.round(v / scale)
            info = np.iinfo(dtype)
            lo = info.min + (1 if nd == info.min else 0); hi = info.max - (1 if nd == info.max else 0)
            bad = np.isfinite(q) & ((q < lo) | (q > hi))
            if bad.any():
                raise ValueError(f"{self.name}.{key}: {bad.sum()} values out of {dtype} range at scale {scale}")
            q = np.where(np.isfinite(q), q, nd)
            raw = q.astype(np.dtype(dtype).newbyteorder("<"))
            decimals = int(round(-np.log10(scale))) if scale < 1 else 0
        b = raw.tobytes()
        pad = (-len(b)) % 4
        self.arrays.append({"key": key, "dtype": dtype, "scale": scale, "nodata": nd, "offset": self.offset,
                            "length": self.rows, "unit": unit, "rounding_decimals": decimals})
        self.chunks.append(b + b"\0" * pad)
        self.offset += len(b) + pad

    def write(self, out: Path) -> dict:
        path = out / f"{self.name}.bin"
        data = b"".join(self.chunks)
        path.write_bytes(data)
        return _entry(path, self.script, self.rows) | {"format": "pack", "arrays": self.arrays}


def _entry(path: Path, script: str, rows: int | None) -> dict:
    b = path.read_bytes()
    return {"file": path.name, "script": script, "rows": rows, "bytes": len(b),
            "sha256": hashlib.sha256(b).hexdigest()}


def round_floats(o, nd: int = 4):
    if isinstance(o, float):
        return round(o, nd)
    if isinstance(o, dict):
        return {k: round_floats(v, nd) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [round_floats(v, nd) for v in o]
    if isinstance(o, (np.floating,)):
        return round(float(o), nd)
    if isinstance(o, (np.integer,)):
        return int(o)
    return o


def write_json(out: Path, name: str, obj, script: str, rows: int | None = None, nd: int = 4) -> dict:
    path = out / name
    path.write_text(json.dumps(round_floats(obj, nd), separators=(",", ":"), ensure_ascii=False))
    return _entry(path, script, rows) | {"format": "json", "rounding_decimals": nd}


def write_manifest(out: Path, entries: list[dict], meta: dict) -> None:
    man = {"generated_by": "python -m pipeline.run", "seed": C.SEED, **meta, "files": entries}
    (out / "manifest.json").write_text(json.dumps(man, indent=1, ensure_ascii=False))
