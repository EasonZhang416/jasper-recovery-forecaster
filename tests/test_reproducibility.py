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

import pytest

from packs import DATA

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.slow
def test_clean_run_matches(tmp_path):
    """Rebuild into a scratch folder and compare real file contents (release/compare_build.py).
    In the canonical environment every file must be byte-identical; elsewhere only the
    differences declared in release/tolerances.json may appear, and they are reported."""
    sys.path.insert(0, str(ROOT))
    from release.compare_build import compare
    env = dict(os.environ, JASPER_OUT=str(tmp_path))
    subprocess.run([sys.executable, "-m", "pipeline.run"], cwd=ROOT, env=env, check=True)
    res = compare(DATA, tmp_path)
    (tmp_path / "compare.json").write_text(json.dumps(res, indent=1))
    assert res["layout"] == [], f"manifest layout changed: {res['layout']}"
    assert res["ok"], {k: v for k, v in res["files"].items() if v["status"] == "failed"}
    if not res["identical"]:
        pytest.fail(f"Rebuilt files differ within declared tolerances only: "
                    f"{ {k: v for k, v in res['files'].items() if v['status'] != 'identical'} }")
