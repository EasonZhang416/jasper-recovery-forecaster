"""Round 3, WP3: each release gate fails on the change it is meant to catch.

A scale-only manifest edit, a changed byte, a truncated pack, a missing declared parent and a
changed v2 source must each fail; a pristine copy must pass."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

from packs import DATA

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from release import compare_build as G  # noqa: E402


@pytest.fixture
def copy(tmp_path):
    d = tmp_path / "data"
    shutil.copytree(DATA, d)
    return d


def test_pristine_copy_passes(copy):
    assert G.verify(copy) == []
    r = G.compare(DATA, copy)
    assert r["ok"] and r["identical"]


def test_scale_only_edit_fails(copy):
    m = json.loads((copy / "manifest.json").read_text())
    e = next(f for f in m["files"] if f["file"] == "risk.bin")
    e["arrays"][0]["scale"] *= 2  # the pack bytes and their SHA-256 are untouched
    (copy / "manifest.json").write_text(json.dumps(m))
    r = G.compare(DATA, copy)
    assert not r["ok"] and "risk.bin" in r["layout"]


def test_unit_only_edit_fails(copy):
    m = json.loads((copy / "manifest.json").read_text())
    a = next(f for f in m["files"] if f["file"] == "recovery.bin")["arrays"][0]
    a["unit"] = "percent"
    (copy / "manifest.json").write_text(json.dumps(m))
    assert not G.compare(DATA, copy)["ok"]


def test_edited_byte_fails(copy):
    f = copy / "forecast.bin"
    b = bytearray(f.read_bytes()); b[1000] ^= 0xFF
    f.write_bytes(bytes(b))
    assert any("forecast.bin" in p for p in G.verify(copy))
    r = G.compare(DATA, copy)
    assert not r["ok"] and r["files"]["forecast.bin"]["status"] == "failed"


def test_truncated_pack_fails(copy):
    f = copy / "chetamon.bin"
    f.write_bytes(f.read_bytes()[:-8])
    assert any("chetamon.bin" in p for p in G.verify(copy))


def test_feature_order_change_fails(copy):
    m = json.loads((copy / "manifest.json").read_text())
    m["features"] = m["features"][::-1]
    (copy / "manifest.json").write_text(json.dumps(m))
    assert "features" in G.compare(DATA, copy)["layout"]


def test_declared_tolerance_is_reported_not_hidden(copy):
    """A small change to the RF comparator is tolerated and reported; the same change to the
    boosted model fails."""
    import numpy as np
    m = json.loads((copy / "manifest.json").read_text())
    e = next(f for f in m["files"] if f["file"] == "risk.bin")
    raw = bytearray((copy / "risk.bin").read_bytes())
    for key, expect in (("p_rf", "tolerated"), ("p_main", "failed")):
        work = bytearray(raw)
        a = next(x for x in e["arrays"] if x["key"] == key)
        v = np.frombuffer(bytes(work), dtype=np.dtype(a["dtype"]).newbyteorder("<"), count=a["length"], offset=a["offset"]).copy()
        i = int(np.flatnonzero(v != a["nodata"])[0]) if a["nodata"] is not None else 0
        v[i] = v[i] + 1  # one scale step
        work[a["offset"]:a["offset"] + v.nbytes] = v.astype(np.dtype(a["dtype"]).newbyteorder("<")).tobytes()
        (copy / "risk.bin").write_bytes(bytes(work))
        r = G.compare(DATA, copy)
        assert r["files"]["risk.bin"]["status"] == expect, (key, r["files"]["risk.bin"])
        assert key in r["files"]["risk.bin"]["arrays"]


def test_missing_or_changed_parent_fails(tmp_path, monkeypatch):
    from pipeline import config as C
    from pipeline import load as L
    raw = tmp_path / "raw"; raw.mkdir()
    for f in C.RAW.iterdir():
        (raw / f.name).symlink_to(f)
    monkeypatch.setattr(C, "RAW", raw)
    L.check_derived()  # all parents present and unchanged
    name = json.loads((C.DERIVED / "VERSION.json").read_text())["parents_v1"]
    victim = sorted(name)[0]
    (raw / victim).unlink()
    with pytest.raises(L.InputError, match="missing"):
        L.check_derived()
    (raw / victim).write_text("changed\n")
    with pytest.raises(L.InputError, match="changed"):
        L.check_derived()


def test_changed_v2_source_fails(tmp_path, monkeypatch):
    from pipeline import config as C
    from pipeline import load as L
    v2 = tmp_path / "v2"
    shutil.copytree(C.DERIVED, v2)
    monkeypatch.setattr(C, "DERIVED", v2)
    L.check_v3()
    f = v2 / "chetamon_heat_load_cells.csv"
    f.write_text(f.read_text().replace("0.", "0.0", 1))
    with pytest.raises(L.InputError):
        L.check_v3()
    with pytest.raises(L.InputError):
        L.check_derived()


def test_v3_declared_file_missing_fails(tmp_path, monkeypatch):
    from pipeline import config as C
    from pipeline import load as L
    v3 = tmp_path / "v3"
    shutil.copytree(C.DERIVED_V3, v3)
    monkeypatch.setattr(C, "DERIVED_V3", v3)
    victim = sorted(json.loads((v3 / "VERSION.json").read_text())["files"])[0]
    (v3 / victim).unlink()
    with pytest.raises(L.InputError, match="missing"):
        L.check_v3()


def test_target_must_be_immutable():
    with pytest.raises(SystemExit):
        G.from_commit("main", Path("/tmp"))
