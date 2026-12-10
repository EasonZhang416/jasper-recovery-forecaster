"""Ticket 6 / round 3 WP3: compare the manifest's layout (schema, scales, offsets, nodata, units, ids,
feature order) and the real files, not only a manifest with itself. The comparison lives in
release/compare_build.py; this file runs it on the committed data and, optionally, on another build:
JASPER_COMPARE_TO=/path/to/other/site/data python -m pytest tests/test_manifest_schema.py"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from packs import DATA, manifest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from release.compare_build import compare, diff_layout, layout, verify  # noqa: E402,F401  (re-exported)


def test_manifest_matches_real_files():
    assert verify(DATA) == []


def test_manifest_self_consistent():
    m = manifest()
    for e in m["files"]:
        if e.get("format") == "pack":
            ends = [a["offset"] for a in e["arrays"]]
            assert ends == sorted(ends) and len(set(a["key"] for a in e["arrays"])) == len(e["arrays"])
            assert all(a.get("unit") is not None for a in e["arrays"]), f"{e['file']}: an array has no unit"
    assert m["features"] and len(m["features"]) == len(set(m["features"]))
    assert m["release"] and m["data_version"] == "v3"


@pytest.mark.skipif(not os.environ.get("JASPER_COMPARE_TO"), reason="set JASPER_COMPARE_TO to compare another build")
def test_layout_matches_other_build():
    r = compare(DATA, Path(os.environ["JASPER_COMPARE_TO"]))
    assert r["layout"] == [] and r["ok"], r
