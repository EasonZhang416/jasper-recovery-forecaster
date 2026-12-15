"""Dated replay with a sealed issue step (round 3, WP4) and the eight-visit demo (WP5).

EXPLORATORY: the protocol below is a default, not the team's locked protocol.

  # 1. split the archive into an issue directory and a separate outcome directory
  python -m experiments.dated_replay prepare --issue-dir runs/issue --outcome-dir runs/outcome
  # 2. issue step: reads ONLY the issue directory (and the 2018 road map); seals predictions,
  #    patches and every selector's picks. The outcome directory may be absent.
  python -m experiments.dated_replay issue --issue-dir runs/issue --run runs/run
  # 3. optional judge: lock eight picks before anything is revealed
  python -m experiments.dated_replay lock --run runs/run --judge judge.json
  # 4. second process: verify the seal, join outcomes, compare selectors
  python -m experiments.dated_replay score --run runs/run --outcome-dir runs/outcome
  # 5. independent reconstruction from the manifest
  python -m experiments.verify_eight_visits runs/run runs/outcome
  # historical diagnostics (audit definitions: 38/981/11 cells, 195/21/7 and 128/17/5 patches;
  # 22 omitted Jasper cells, 507 labelled neighbours within 600 m)
  python -m experiments.dated_replay audit
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from . import eight_visits as EV
from . import issue_time as IT

ROOT = Path(__file__).resolve().parents[1]
ISSUE_DATE = date(2023, 10, 31)
ISSUE_COLS = ["cell_id", "x_utm", "y_utm", "lon", "lat", "tree_frac_2021", "valid_px_pre2022", "dnbr_initial_x1000",
              "ndvi_pre2022", "ndvi_post2022ia", "seed_source_dist_initial_m", "elevation_m", "slope_deg", "aspect_class",
              "heat_load_index", "ndvi_2023", "valid_px_2023"]
OUTCOME_COLS = ["deficit_2026_adj", "ndvi_2026", "valid_px_2026", "dnbr_initial_x1000", "block_2km_merged"]
ROAD_LAT_MAX = 53.1  # northern edge of the CanVec extract in data/raw


def archive() -> pd.DataFrame:
    sys.path.insert(0, str(ROOT))
    from pipeline import load
    load.check_derived()
    return load.load_chetamon()


def cmd_prepare(a) -> int:
    c = archive()
    universe = c.eligible_at_issue.astype(bool) & (c.valid_px_2023 >= 20) & c.ndvi_2023.notna()
    reason = pd.Series("ok", index=c.index)
    reason[c.valid_px_2026 < 20] = "summer-2026 NDVI support < 20/25 valid pixels"
    reason[c.deficit_2026_adj.isna()] = "no control-adjusted 2026 deficit"
    info = IT.prepare(c, ISSUE_DATE, ISSUE_COLS, OUTCOME_COLS, universe, Path(a.issue_dir), Path(a.outcome_dir), "chetamon_2022", reason)
    print(json.dumps(info))
    return 0


def _roads(cells: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, str]:
    sys.path.insert(0, str(ROOT))
    from pipeline import config as C
    from pipeline.priority import road_distance
    dist, _ = road_distance(cells)
    return dist, (cells.lat <= ROAD_LAT_MAX).to_numpy(), IT.sha256_file(C.ROADS)


SEAL_DIGITS = 10


def _round(o):
    """Round every float to SEAL_DIGITS significant digits (portable sealed bytes)."""
    if isinstance(o, float):
        return float(f"{o:.{SEAL_DIGITS}g}")
    if isinstance(o, dict):
        return {k: _round(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_round(v) for v in o]
    return o


def issue(issue_dir: Path, run: Path, judge: list[str] | None = None) -> dict:
    """Everything decided at the issue date. Reads only issue_dir and the road map."""
    inv = json.loads((issue_dir / "inventory.json").read_text())
    cells = pd.read_csv(issue_dir / "cells.csv")
    IT.check_available(list(cells.columns), date.fromisoformat(inv["issue_date"]))
    run.mkdir(parents=True, exist_ok=True)
    road, covered, road_hash = _roads(cells)
    green = EV.early_signal(cells)
    out = {}
    for conn in (EV.PROTOCOL["connectivity"], EV.PROTOCOL["connectivity_sensitivity"]):
        pl = EV.form_patches(cells, green, conn)
        t, polys = EV.patch_table(cells, pl, "chetamon22", road, covered)
        out[conn] = (pl, t, polys)
    pl, t, polys = out[EV.PROTOCOL["connectivity"]]
    pol = EV.policies(t, judge)
    cells_out = cells[["cell_id", "x_utm", "y_utm", "lon", "lat", "dnbr_initial_x1000", "ndvi_2023"]].assign(
        stable_id=[IT.stable_cell_id("chetamon22", i, x, y) for i, x, y in zip(cells.cell_id, cells.x_utm, cells.y_utm)],
        green=green.to_numpy())
    # map patch labels to stable patch IDs through member cells
    member = {int(cid): pid for pid, ids in zip(t.patch_id, t.member_cell_ids) for cid in ids.split()}
    cells_out["patch_id"] = cells_out.cell_id.map(member)
    # Sealed files store floats at SEAL_DIGITS significant digits, so the seal does not depend on
    # last-bit differences between CPUs (a CI runner and a laptop gave different full-precision bytes).
    cells_out.to_csv(run / "issue_cells.csv", index=False, float_format=f"%.{SEAL_DIGITS}g")
    t.to_csv(run / "patches.csv", index=False, float_format=f"%.{SEAL_DIGITS}g")
    (run / "patches.geojson").write_text(json.dumps(_round(EV.to_geojson(t, polys, {
        "crs": "EPSG:4326, [longitude, latitude] (RFC 7946); areas computed in EPSG:32611", **IT.EXPLORATORY})), separators=(",", ":")))
    sens = out[EV.PROTOCOL["connectivity_sensitivity"]][1]
    manifest = {
        **IT.EXPLORATORY, "protocol": EV.PROTOCOL, "issue_date": inv["issue_date"], "fire": inv["fire"],
        "inputs": {"issue_cells_csv": IT.sha256_file(issue_dir / "cells.csv"),
                   "inventory_json": IT.sha256_file(issue_dir / "inventory.json"), "roads_geojson": road_hash},
        "inventory": inv["columns"],
        "universe": {"cells": int(len(cells)), "green_cells": int(green.sum()),
                     "green_thresholds_ndvi_2023": {k: float(v) for k, v in cells.ndvi_2023.groupby(EV.severity(cells.dnbr_initial_x1000)).quantile(EV.GREEN_Q).items()}},
        "patches": {"count": int(len(t)), "singletons": int((t.cells == 1).sum()), "max_area_ha": float(t.area_ha.max()),
                    "area_ha_quantiles": {q: float(t.area_ha.quantile(q)) for q in (0.5, 0.9)},
                    "outside_road_coverage": int((~t.road_covered).sum()),
                    "sensitivity_8_connected": {"count": int(len(sens)), "singletons": int((sens.cells == 1).sum())}},
        "outputs": {"issue_cells_csv": IT.sha256_file(run / "issue_cells.csv"), "patches_csv": IT.sha256_file(run / "patches.csv"),
                    "patches_geojson": IT.sha256_file(run / "patches.geojson")},
        "picks": {k: t.patch_id.iloc[v].tolist() for k, v in pol["deterministic"].items()},
        "random_picks": {k: [t.patch_id.iloc[v].tolist() for v in draws] for k, draws in pol["random"].items()},
        "random_seeds": {"random_access": [EV.SEED + d for d in range(EV.N_DRAWS)],
                         "random_stratified": [EV.SEED + EV.N_DRAWS + d for d in range(EV.N_DRAWS)]},
        "allocations": pol["allocations"],
        "requested_vs_selected": {k: [EV.BUDGET, len(v)] for k, v in pol["deterministic"].items()},
    }
    manifest["pick_hash"] = IT.sha256_json({"picks": manifest["picks"], "random_picks": manifest["random_picks"]})
    (run / "issue_manifest.json").write_text(json.dumps(_round(manifest), indent=1, ensure_ascii=False) + "\n")
    (run / "SEAL").write_text(IT.sha256_file(run / "issue_manifest.json") + "\n")
    return manifest


def cmd_issue(a) -> int:
    judge = json.loads(Path(a.judge).read_text())["picks"] if a.judge else None
    m = issue(Path(a.issue_dir), Path(a.run), judge)
    print(json.dumps({"patches": m["patches"]["count"], "pick_hash": m["pick_hash"], "seal": (Path(a.run) / "SEAL").read_text().strip()}))
    return 0


def cmd_lock(a) -> int:
    run = Path(a.run)
    seal = (run / "SEAL").read_text().strip()
    if IT.sha256_file(run / "issue_manifest.json") != seal:
        raise SystemExit("issue manifest changed after sealing")
    if (run / "scores.json").exists():
        raise SystemExit("outcomes were already revealed for this run; a new lock is not blind")
    judge = json.loads(Path(a.judge).read_text())
    t = pd.read_csv(run / "patches.csv")
    picks = judge["picks"]
    idx = {p: i for i, p in enumerate(t.patch_id)}
    jp = [idx[p] for p in picks]  # KeyError = outside the universe
    xy = t[["visit_x", "visit_y"]].to_numpy(float)
    if len(jp) > EV.BUDGET or any(np.hypot(*(xy[a_] - xy[b])) < EV.MIN_SPACING_M for n, a_ in enumerate(jp) for b in jp[n + 1:]):
        raise SystemExit("judge picks break the budget or the 500 m spacing rule")
    lock = {"judge": judge.get("name", "judge"), "picks": picks, "abstentions": EV.BUDGET - len(picks), "seal": seal,
            "lock_hash": IT.sha256_json({"picks": picks, "seal": seal})}
    with (run / "judge_lock.json").open("x") as locked:
        locked.write(json.dumps(lock, indent=1) + "\n")
    print(json.dumps(lock))
    return 0


def score(run: Path, outcome_dir: Path) -> dict:
    seal = (run / "SEAL").read_text().strip()
    if IT.sha256_file(run / "issue_manifest.json") != seal:
        raise SystemExit("issue manifest changed after sealing: refusing to score")
    man = json.loads((run / "issue_manifest.json").read_text())
    for k, f in (("issue_cells_csv", "issue_cells.csv"), ("patches_csv", "patches.csv"), ("patches_geojson", "patches.geojson")):
        if IT.sha256_file(run / f) != man["outputs"][k]:
            raise SystemExit(f"{f} changed after sealing")
    t = pd.read_csv(run / "patches.csv")
    cells = pd.read_csv(run / "issue_cells.csv")
    out = pd.read_csv(outcome_dir / "outcomes.csv")
    po = EV.patch_outcomes(t, cells, None, out)
    idx = {p: i for i, p in enumerate(t.patch_id)}
    res = {k: EV.score_picks([idx[p] for p in v], t, po) for k, v in man["picks"].items()}
    lock = run / "judge_lock.json"
    if lock.exists():
        L = json.loads(lock.read_text())
        if L["seal"] != seal:
            raise SystemExit("judge lock belongs to another seal")
        if L["lock_hash"] != IT.sha256_json({"picks": L["picks"], "seal": seal}):
            raise SystemExit("judge record differs from its lock")
        points = t.set_index("patch_id")[["visit_x", "visit_y"]]
        picks = L["picks"]
        if len(picks) > EV.BUDGET or len(set(picks)) != len(picks) or any(p not in idx for p in picks):
            raise SystemExit("invalid locked selection")
        coords = points.loc[picks].to_numpy(float)
        if any(np.linalg.norm(a - b) < EV.MIN_SPACING_M for i, a in enumerate(coords) for b in coords[i + 1:]):
            raise SystemExit("spacing violation in locked selection")
        res["judge"] = EV.score_picks([idx[p] for p in L["picks"]], t, po) | {"lock_hash": L["lock_hash"]}
    rnd = {k: [EV.score_picks([idx[p] for p in d], t, po) for d in draws] for k, draws in man["random_picks"].items()}
    summ = {k: EV.summarize_random(v) for k, v in rnd.items()}
    for k, r in res.items():
        for rk, rv in rnd.items():
            h = np.array([s["hits"] for s in rv])
            r[f"share_of_{rk}_draws_with_at_least_as_many_hits"] = float(np.mean(h >= r["hits"]))
    # paired spatial uncertainty: resample the outcome blocks of the PATCHES (whole blocks), re-score hits
    blocks = out.set_index("cell_id").block_2km_merged
    t["block"] = [blocks.reindex([int(c)]).iloc[0] for c in t.visit_cell_id]
    ub = np.sort(t.block.dropna().unique())
    rng = np.random.default_rng(EV.SEED)
    boot = {k: [] for k in res}
    useful = po.useful.to_numpy()
    for _ in range(2000):
        w = pd.Series(rng.multinomial(len(ub), np.full(len(ub), 1 / len(ub))), index=ub)
        for k, r in res.items():
            pk = [idx[p] for p in r["patch_ids"]]
            wt = t.block.iloc[pk].map(w).fillna(0).to_numpy()
            boot[k].append(float((useful[pk] * wt).sum() / max(wt.sum(), 1e-9)) if wt.sum() else np.nan)
    unc = {k: {"precision_lo": float(np.nanpercentile(v, 2.5)), "precision_hi": float(np.nanpercentile(v, 97.5))} for k, v in boot.items()}
    examples = _examples(t, po, res)
    po.to_csv(run / "patch_outcomes.csv", index=False)
    # Round 4: every deployable policy against severity, constraint-matched random draws and the
    # reveal-only feasible oracle under the SAME budget, spacing, coverage and mean-access cap.
    from experiments import visit_budget as VB
    budget = VB.compare(t.drop(columns="block"), po)
    budget.to_csv(run / "budget.csv", index=False, float_format="%.10g")
    constrained = VB.default_summary(budget) | {
        "table": "budget.csv",
        "site_random_access_draws_match": "the proposed rule's picks, by access tercile (counts per tercile), under spacing and budget only; they are not matched on the mean-access cap used here"}
    result = {**IT.EXPLORATORY, "seal": seal, "outcome_file": IT.sha256_file(outcome_dir / "outcomes.csv"),
              "outcome_qa": out.outcome_qa_reason.value_counts().to_dict(),
              "patches": {"count": int(len(t)), "useful": int(po.useful.sum()), "any_hit": int(po.any_hit.sum()),
                          "unverified": int(po.unverified.sum())},
              "selectors": res, "random": summ, "block_bootstrap_precision": unc, "examples": examples,
              "constrained_comparison": constrained,
              "replication_unit": "one fire: no claim across fires is possible (fires, not cells, are the replication unit)",
              "reading": "Compare each selector with the random distributions and with each other; with one fire and 8 visits an advantage must clear the random spread and the block interval before it is called real."}
    (run / "scores.json").write_text(json.dumps(result, indent=1, default=float) + "\n")
    return result


def _examples(t, po, res) -> dict:
    """Pick real cases only: a success and a miss of the proposed rule, an abstention (if a judge
    abstained) and a patch a simple strategy found that the proposed rule did not."""
    pid = set(res["proposed"]["patch_ids"])
    po = po.set_index("patch_id")
    ex = {}
    hit = [p for p in res["proposed"]["patch_ids"] if po.loc[p, "useful"]]
    miss = [p for p in res["proposed"]["patch_ids"] if not po.loc[p, "useful"] and not po.loc[p, "unverified"]]
    ex["success"] = hit[0] if hit else None
    ex["miss"] = miss[0] if miss else None
    ex["abstention"] = res["judge"]["abstentions"] if "judge" in res and res["judge"]["abstentions"] else None
    simple = [p for k in ("severity_only", "risk_only") for p in res[k]["patch_ids"] if po.loc[p, "useful"] and p not in pid]
    ex["simple_strategy_found"] = simple[0] if simple else None
    ex["simple_strategy_wins"] = [k for k in ("severity_only", "risk_only") if res[k]["hits"] > res["proposed"]["hits"]]
    ex["note"] = "None means no such case occurred; no example was manufactured."
    return ex


def cmd_score(a) -> int:
    r = score(Path(a.run), Path(a.outcome_dir))
    print(json.dumps({k: {kk: r["selectors"][k][kk] for kk in ("requested", "selected", "verified", "hits", "misses", "unverified",
                                                               "abstentions", "yield_per_requested", "precision_selected")}
                      for k in r["selectors"]}, indent=1))
    print(json.dumps({k: {kk: v[kk] for kk in ("hits_mean", "hits_mc_se", "hits_quantiles")} for k, v in r["random"].items()}, indent=1))
    return 0


def audit() -> dict:
    """Historical diagnostics, reproduced with the audit's definitions (not issue-time valid)."""
    from scipy.spatial import cKDTree
    c = archive()
    d = c[c.eligible_at_issue.astype(bool) & c.outcome_available_2024.astype(bool)].copy()
    s = pd.cut(d.dnbr_initial_x1000, [100, 270, 440, 660, np.inf])
    early = d.ndvi_2023 >= d.ndvi_2023.groupby(s, observed=True).transform("quantile", q=.75)
    later = d.deficit_2026_adj >= d.deficit_2026_adj.groupby(s, observed=True).transform("quantile", q=.75)
    out = {"audit_universe": "eligible_at_issue & outcome_available_2024 (uses a 2024 filter: NOT issue-time valid)",
           "cells": int(len(d)), "early": int(early.sum()), "early_and_later": int((early & later).sum()),
           "blocks": int(d[early & later].block_2km_merged.nunique())}
    for conn in (4, 8):
        pl = EV.form_patches(d.reset_index(drop=True), early.reset_index(drop=True), conn)
        a = pd.DataFrame({"p": pl[early.to_numpy()], "l": later[early].to_numpy()}).groupby("p").l.agg(["size", "sum"])
        out[f"connectivity_{conn}"] = {"patches": int(len(a)), "singletons": int((a["size"] == 1).sum()), "max_area_ha": int(a["size"].max()),
                                       "with_any_later": int((a["sum"] > 0).sum()), "majority_later": int((a["sum"] / a["size"] > .5).sum())}
    sys.path.insert(0, str(ROOT))
    from pipeline import config as C, load
    j = load.load_jasper(); m = j[j[C.LABEL].notna()]
    x = pd.read_csv(C.DERIVED / "issue_time_fall2024_extra_cells.csv")
    dist = cKDTree(x[["x_utm", "y_utm"]].to_numpy(float)).query(m[["x_utm", "y_utm"]].to_numpy(float))[0]
    out["jasper_fall2024"] = {
        "omitted_cells_knowable_at_issue": int(len(x)), "labelled_within_300m": int((dist <= 300).sum()),
        "labelled_within_600m": int((dist <= 600).sum()),
        "which_can_enter_a_dated_universe": "All 22 pass the 2023/2024 image rule and are forest in 2021, so they belong in a fall-2024 issue universe and in its 300/600 m neighbourhood counts. They cannot be labelled with the 2026 ratio (they lack clear 2025 or 2026 views), so at scoring time they carry a missing-outcome reason instead of being dropped. The perimeter used to define the universe (NBAC 20260513) is itself a later product.",
        "dated_forecast_training": {k: [f"{tt.fire} {tt.from_year}->{tt.to_year}" + (f" ({why})" if why else "") for tt, why in v]
                                    for k, v in {"kept": [(tt, "") for tt in IT.training_transitions(
                                        {"chetamon_2022": (2022, [2022, 2023, 2024, 2025, 2026]), "jasper_2024": (2024, [2024, 2025, 2026])},
                                        date(2024, 10, 31), "jasper_2024")["kept"]],
                                        "refused": IT.training_transitions(
                                        {"chetamon_2022": (2022, [2022, 2023, 2024, 2025, 2026]), "jasper_2024": (2024, [2024, 2025, 2026])},
                                        date(2024, 10, 31), "jasper_2024")["refused"]}.items()}}
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="cmd", required=True)
    a = sp.add_parser("prepare"); a.add_argument("--issue-dir", required=True); a.add_argument("--outcome-dir", required=True)
    a = sp.add_parser("issue"); a.add_argument("--issue-dir", required=True); a.add_argument("--run", required=True); a.add_argument("--judge")
    a = sp.add_parser("lock"); a.add_argument("--run", required=True); a.add_argument("--judge", required=True)
    a = sp.add_parser("score"); a.add_argument("--run", required=True); a.add_argument("--outcome-dir", required=True)
    sp.add_parser("audit")
    args = p.parse_args(argv)
    if args.cmd == "audit":
        print(json.dumps(audit(), indent=1)); return 0
    return {"prepare": cmd_prepare, "issue": cmd_issue, "lock": cmd_lock, "score": cmd_score}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
