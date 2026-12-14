"""Round 4 release diff: a NARROW field-level comparison of site/data with the deployed release.

    python -m release.round4_diff [site/data] [--target SHA] [--json OUT]

`compare_build` correctly fails the three JSON files Round 4 changes on purpose. This script
says exactly which fields changed and fails if anything else did. It does not relax any other
comparison: every binary pack must still be byte-identical (checked by compare_build), and
every scientific number in report.json outside the allowlist must match exactly.

Allowed changes (each one documented in release/CHANGELEDGER.md, Round 4):
  report.json   release.id, release.corrects; transfer threshold model_id/aliases and the
                controlled corrected-heat threshold name (same value); eight_visits seal,
                selector field-rate keys, constrained comparison, travel-proxy wording
  issue file    seal; each patch gains `geometry`; `ring` may start at a different vertex
                (same closed ring after canonical normalization)
  reveal file   seal; selector field-rate keys; constrained comparison
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from shapely.geometry import Polygon

ROOT = Path(__file__).resolve().parents[1]
DEPLOYED = "5cdd0399cc6ef87972247178d3f1d4f405c468b7"

ALLOWED = [r"^\.release\.(id|corrects)$",
           r"^\.transfer\..*threshold(s\.corrected_heat)?\.(model_id|aliases)$",
           r"^\.transfer\.controlled_comparison\.rows\[\d\]\.threshold\.(name|model_id|aliases)$",
           r"^\.transfer\.controlled_comparison\.thresholds\.corrected_heat\.(name|model_id|aliases)$",
           r"^\.transfer\.controlled_comparison\.thresholds\.legacy_heat\.model_id$",
           r"^\.transfer\.class_(main|rf|lr)\.threshold\.(model_id|aliases)$",
           r"^\.transfer\.controlled_comparison\.rows\[\d\]\.threshold\.model_id$",
           r"^\.transfer\.controlled_comparison\.rows\[\d\]\.confusion\.threshold$",
           r"^\.eight_visits\.seal$", r"^\.seal$",
           r"^(\.eight_visits)?\.selectors\.\w+\.(verified|abstentions|yield_per_requested|precision_selected|precision_verified|precision_at_budget)$",
           r"^(\.eight_visits)?\.constrained(\..*)?$",
           r"^\.eight_visits\.protocol\.travel_proxy$", r"^\.protocol\.travel_proxy$",
           r"^\.patches\[\d+\]\.geometry$"]


def _git(sha: str, path: str) -> dict:
    return json.loads(subprocess.check_output(["git", "show", f"{sha}:{path}"], cwd=ROOT))


def diff(a, b, path="", out=None):
    out = [] if out is None else out
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(f"{path}.{k}")
            else:
                diff(a[k], b[k], f"{path}.{k}", out)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            diff(x, y, f"{path}[{i}]", out)
    elif a != b:
        out.append(path)
    return out


def _same_ring(r1, r2) -> bool:
    p, q = Polygon(r1), Polygon(r2)
    return p.normalize().equals_exact(q.normalize(), 1e-9)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("data", nargs="?", default="site/data"); ap.add_argument("--target", default=DEPLOYED)
    ap.add_argument("--json"); a = ap.parse_args(argv)
    data = (ROOT / a.data) if not Path(a.data).is_absolute() else Path(a.data)
    res, bad = {}, []
    for name in ("report.json", "eight_visits_issue.json", "eight_visits_reveal.json"):
        old, new = _git(a.target, f"site/data/{name}"), json.loads((data / name).read_text())
        changed = diff(old, new)
        ring_paths = [c for c in changed if re.match(r"\.patches\[\d+\]\.ring", c)]
        idx = sorted({int(re.search(r"\d+", c).group()) for c in ring_paths})
        ring_ok = all(_same_ring(old["patches"][i]["ring"], new["patches"][i]["ring"]) for i in idx)
        rings = idx
        other = [c for c in changed if c not in ring_paths and not any(re.match(p, c) for p in ALLOWED)]
        res[name] = {"changed_fields": len(changed), "rings_reordered_same_shape": len(rings), "rings_equal_after_normalization": ring_ok,
                     "unexpected": other, "allowed_examples": sorted({re.sub(r"\[\d+\]", "[i]", c) for c in changed if c not in ring_paths and c not in other})}
        if other or not ring_ok:
            bad.append(name)
    res["ok"] = not bad
    txt = json.dumps(res, indent=1)
    if a.json:
        Path(a.json).write_text(txt + "\n")
    print(txt)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
