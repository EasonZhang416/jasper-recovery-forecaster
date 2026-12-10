"""Ticket 6: compare the manifest's layout (schema, scales, offsets, nodata, ids, feature order),
not only file bytes. Used by test_reproducibility and runnable against any other build:
JASPER_COMPARE_TO=/path/to/other/site/data python -m pytest tests/test_manifest_schema.py"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from packs import DATA, manifest


def layout(m: dict) -> dict:
    out = {"files": [e["file"] for e in m["files"]], "features": m.get("features"), "cells": m.get("cells"),
           "label": m.get("label"), "target": m.get("target")}
    for e in m["files"]:
        out[e["file"]] = {"format": e.get("format"), "rows": e.get("rows"),
                          "arrays": [(a["key"], a["dtype"], a["scale"], a["nodata"], a["offset"], a["length"], a["unit"])
                                     for a in e.get("arrays", [])]}
    return out


def diff_layout(a: dict, b: dict) -> list[str]:
    la, lb = layout(a), layout(b)
    return [k for k in sorted(set(la) | set(lb)) if la.get(k) != lb.get(k)]


def test_manifest_self_consistent():
    m = manifest()
    for e in m["files"]:
        if e.get("format") == "pack":
            ends = [a["offset"] for a in e["arrays"]]
            assert ends == sorted(ends) and len(set(a["key"] for a in e["arrays"])) == len(e["arrays"])
    assert m["features"] and len(m["features"]) == len(set(m["features"]))
    assert m["release"] and m["data_version"] == "v2"


@pytest.mark.skipif(not os.environ.get("JASPER_COMPARE_TO"), reason="set JASPER_COMPARE_TO to compare another build")
def test_layout_matches_other_build():
    other = manifest(Path(os.environ["JASPER_COMPARE_TO"]))
    assert diff_layout(manifest(DATA), other) == []
