"""Reproducibility: a clean run rebuilds every data file byte for byte.

The pipeline is deterministic (fixed seeds, pinned libraries), so every file must have the same
SHA-256 as the committed one. If a file differs, the test then reports how large the
differences are, to help tell a real change from a library or platform rounding difference.
Slow (about 30 minutes). Run with: python -m pytest -q -m slow tests/test_reproducibility.py
(GitHub runs it in .github/workflows/rebuild.yml.)
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from packs import DATA, manifest, read_pack

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.slow
def test_clean_run_matches(tmp_path):
    env = dict(os.environ, JASPER_OUT=str(tmp_path))
    subprocess.run([sys.executable, "-m", "pipeline.run"], cwd=ROOT, env=env, check=True)
    old, new = manifest(DATA), manifest(tmp_path)
    from test_manifest_schema import diff_layout
    assert diff_layout(old, new) == [], "manifest layout (files, arrays, scales, offsets, nodata, feature order) changed"
    differ = [eo["file"] for eo, en in zip(old["files"], new["files"]) if eo["sha256"] != en["sha256"]]
    if not differ:
        return
    # Not identical: say by how much, then fail either way.
    for eo, en in zip(old["files"], new["files"]):
        if eo["format"] == "pack":
            a, b = read_pack(eo, DATA), read_pack(en, tmp_path)
            for arr in eo["arrays"]:
                k = arr["key"]
                tol = arr["scale"] * 1.01 if arr["dtype"] != "float32" else 1e-5
                np.testing.assert_allclose(a[k], b[k], atol=tol, equal_nan=True, err_msg=f"{eo['file']}:{k}")
        elif not eo["file"].endswith((".json", ".geojson")):
            assert (DATA / eo["file"]).read_bytes() == (tmp_path / en["file"]).read_bytes(), eo["file"]
        else:
            ja = (DATA / eo["file"]).read_text(); jb = (tmp_path / en["file"]).read_text()
            if eo["file"].endswith(".geojson"):
                assert ja == jb
            else:
                _close(json.loads(ja), json.loads(jb), 10 ** -(eo.get("rounding_decimals") or 4), eo["file"])
    pytest.fail(f"Rebuilt files are within rounding but not byte-identical: {differ}")


def _close(a, b, tol, where):
    if isinstance(a, dict):
        assert a.keys() == b.keys(), where
        for k in a:
            _close(a[k], b[k], tol, f"{where}.{k}")
    elif isinstance(a, list):
        assert len(a) == len(b), where
        for i, (x, y) in enumerate(zip(a, b)):
            _close(x, y, tol, f"{where}[{i}]")
    elif isinstance(a, float) or isinstance(b, float):
        assert abs(a - b) <= tol * 1.01, f"{where}: {a} vs {b}"
    else:
        assert a == b, where
