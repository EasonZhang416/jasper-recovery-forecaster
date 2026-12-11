"""Independent check of an eight-visit run: python -m experiments.verify_eight_visits RUN OUTCOME_DIR

Written without importing experiments.eight_visits. From the sealed manifest, patches.csv and the
outcome file it reconstructs: the seal, every deterministic selector's eight patch IDs, the
1,000 random draws of each random selector from their saved seeds, each patch's outcome, the
hits, the travel proxy and the random-hit distributions, and compares them with scores.json.
Exit code 1 on any mismatch.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd


def h(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def greedy(xy, order, k, gap):
    out = []
    for i in order:
        if all(np.sqrt(((xy[i] - xy[j]) ** 2).sum()) >= gap for j in out):
            out.append(int(i))
        if len(out) == k:
            break
    return out


def strat(xy, strata, alloc, seed, k, gap):
    perm = np.random.default_rng(seed).permutation(len(xy))
    out, used = [], {}
    for quota in (True, False):
        for i in perm:
            if len(out) == k:
                return out
            if i in out or (quota and used.get(strata[i], 0) >= alloc.get(strata[i], 0)):
                continue
            if all(np.sqrt(((xy[i] - xy[j]) ** 2).sum()) >= gap for j in out):
                out.append(int(i)); used[strata[i]] = used.get(strata[i], 0) + 1
    return out


def main(run: Path, odir: Path) -> int:
    bad = []
    man = json.loads((run / "issue_manifest.json").read_text())
    sc = json.loads((run / "scores.json").read_text())
    seal = (run / "SEAL").read_text().strip()
    if h(run / "issue_manifest.json") != seal or sc["seal"] != seal:
        bad.append("seal")
    pr = man["protocol"]; k = pr["budget"]; gap = pr["min_spacing_m"]
    t = pd.read_csv(run / "patches.csv")
    xy = t[["visit_x", "visit_y"]].to_numpy(float)
    n = np.arange(len(t))
    for name, col in (("proposed", "proposed"), ("risk_only", "risk"), ("severity_only", "dnbr_mean")):
        order = sorted(n, key=lambda i: (-t[col].iloc[i], t.patch_id.iloc[i]))
        ids = t.patch_id.iloc[greedy(xy, order, k, gap)].tolist()
        if ids != man["picks"][name]:
            bad.append(f"picks {name}")
    alloc_a = {int(a): v for a, v in man["allocations"]["random_access_terciles"].items()}
    alloc_s = man["allocations"]["random_stratified_severity"]
    for name, strata, alloc in (("random_access", t.access_tercile.to_numpy(), alloc_a),
                                ("random_stratified", t.severity_majority.to_numpy(), alloc_s)):
        for d, seed in enumerate(man["random_seeds"][name]):
            if t.patch_id.iloc[strat(xy, strata, alloc, seed, k, gap)].tolist() != man["random_picks"][name][d]:
                bad.append(f"{name} draw {d}"); break
    # outcomes, recomputed from the outcome file and the member cells
    o = pd.read_csv(odir / "outcomes.csv").set_index("cell_id")
    v = o[o.outcome_qa_reason == "ok"]
    sev = pd.cut(v.dnbr_initial_x1000, [100, 270, 440, 660, np.inf]).astype(str)
    later = v.deficit_2026_adj >= v.groupby(sev).deficit_2026_adj.transform(lambda s: s.quantile(0.75))
    useful = {}
    for pid, mem in zip(t.patch_id, t.member_cell_ids):
        ids = [int(i) for i in mem.split()]
        ver = [i for i in ids if i in later.index]
        useful[pid] = len(ver) >= len(ids) / 2 and later.reindex(ver).mean() > 0.5
    for name, picks in man["picks"].items():
        hits = sum(useful[p] for p in picks)
        if hits != sc["selectors"][name]["hits"]:
            bad.append(f"hits {name}")
        s_ = sc["selectors"][name]; sel = len(picks); req = s_["requested"]
        unv = sum(len([i for i in t.set_index("patch_id").member_cell_ids[p].split() if int(i) in later.index])
                  < len(t.set_index("patch_id").member_cell_ids[p].split()) / 2 for p in picks)
        expect = {"selected": sel, "abstentions": req - sel, "unverified": unv, "verified": sel - unv,
                  "yield_per_requested": hits / req if req else None, "precision_selected": hits / sel if sel else None,
                  "precision_verified": hits / (sel - unv) if sel - unv else None}
        for kk, vv in expect.items():
            if (vv is None) != (s_.get(kk) is None) or (vv is not None and abs(vv - s_[kk]) > 1e-12):
                bad.append(f"{kk} {name}")
        road = float(t.set_index("patch_id").road_m.reindex(picks).mean())
        if abs(road - sc["selectors"][name]["travel_mean_road_m"]) > 1e-6:
            bad.append(f"travel {name}")
    for name, draws in man["random_picks"].items():
        hh = np.array([sum(useful[p] for p in d) for d in draws], float)
        if abs(hh.mean() - sc["random"][name]["hits_mean"]) > 1e-12:
            bad.append(f"random hits {name}")
    out = {"checked": ["seal", "deterministic picks", "random draws from seeds", "patch outcomes", "hits", "field rates", "travel proxy",
                       "random hit distributions"], "mismatches": bad,
           "eight_ids": {k_: v_ for k_, v_ in man["picks"].items()}}
    print(json.dumps(out, indent=1))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
