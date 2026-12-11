"""Eight-visit competition (round 3, work package 5). EXPLORATORY until the team approves the
survey objective, the patch definition and an untouched test fire.

Question: which apparently green patches still develop a persistent spectral deficit, and what
could a crew learn from eight visits?

Exploratory defaults (each one a team decision, recorded in the run manifest):
  fire / issue      Chetamon 2022, issued 31 Oct 2023 (one summer after the fire)
  universe          eligible at issue (forest 2021, pre-fire support, initial dNBR > 100) with
                    >= 20/25 valid NDVI pixels in summer 2023; no later-image filter
  apparently green  NDVI 2023 >= the 75th percentile of its initial-severity class (issue time)
  patch             side-connected (4-neighbour) green cells; diagonal (8) is a sensitivity
  visit location    the patch's medoid cell (the cell with the least summed distance to the
                    patch's other cells), so distances are between places a crew could stand,
                    not between centroids that can fall outside an irregular polygon
  spacing           visit locations at least 500 m apart; budget 8; ties broken by patch ID
  endpoint (proxy)  year-four (2026) control-adjusted NDVI deficit >= the 75th percentile of
                    its severity class among verified cells (a within-fire retrospective
                    percentile: a proxy, not a field measurement)
  useful visit      more than half of the patch's verified cells in persistent deficit;
                    "any cell" and the continuous share are reported as alternatives
  unverified        a patch with fewer than half of its cells verified
Selectors, all on the same candidate universe, budget, spacing and travel data:
  judge             picks supplied in a JSON file (or the web demo); may abstain (< 8)
  proposed          2/3 x risk rule + 1/3 x access rank (the site's equal-weight idea, applied
                    to patches); the risk rule is the mean percentile of heat load, distance to
                    seed sources and initial dNBR among candidate cells, declared before reveal
  risk_only         the risk rule alone
  severity_only     mean initial dNBR
  random_access     random, matched to the proposed picks' access terciles (1,000 draws)
  random_stratified random, allocated to severity classes in proportion to patches (1,000 draws)
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import shapely
from scipy.ndimage import generate_binary_structure, label
from shapely.geometry import box, mapping

SEV_BREAKS = [100, 270, 440, 660, np.inf]
SEV_NAMES = ["Low", "Moderate", "High", "Extreme"]
BUDGET = 8
MIN_SPACING_M = 500.0
N_DRAWS = 1000
SEED = 20261210
GREEN_Q = 0.75
DEFICIT_Q = 0.75

PROTOCOL = {
    "status": "exploratory", "fire": "chetamon_2022", "issue_date": "2023-10-31",
    "early_signal": "NDVI 2023 >= 75th percentile within initial-severity class (issue-time universe)",
    "connectivity": 4, "connectivity_sensitivity": 8, "visit_location": "patch medoid cell",
    "budget": BUDGET, "min_spacing_m": MIN_SPACING_M, "ties": "patch ID ascending",
    "endpoint": "deficit_2026_adj >= 75th percentile within severity class among verified cells (proxy)",
    "useful_visit": "majority (> 0.5) of verified cells in persistent deficit",
    "unverified": "fewer than half of the patch's cells have a verified outcome",
    "random_draws": N_DRAWS, "random_seed_base": SEED,
    "travel_proxy": "straight-line distance from the visit cell to the nearest CanVec 2018 road or trail; the extract stops at 53.1 N, so northern Chetamon distances are upper bounds for the same complete road/trail network (flagged)",
}


def severity(dnbr: pd.Series) -> pd.Series:
    return pd.cut(dnbr, SEV_BREAKS, labels=SEV_NAMES).astype(str)


def early_signal(cells: pd.DataFrame) -> pd.Series:
    sev = severity(cells.dnbr_initial_x1000)
    return cells.ndvi_2023 >= cells.ndvi_2023.groupby(sev).transform("quantile", q=GREEN_Q)


def grid_xy(cells: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    x = ((cells.x_utm - cells.x_utm.min()) / 100).round().astype(int).to_numpy()
    y = ((cells.y_utm - cells.y_utm.min()) / 100).round().astype(int).to_numpy()
    return x, y


def form_patches(cells: pd.DataFrame, green: pd.Series, connectivity: int = 4) -> np.ndarray:
    """Patch label per cell (0 = not a candidate). Labels are renumbered later by stable ID."""
    x, y = grid_xy(cells)
    g = np.zeros((y.max() + 1, x.max() + 1), bool)
    gm = green.to_numpy(bool)
    g[y[gm], x[gm]] = True
    lab, _ = label(g, generate_binary_structure(2, 1 if connectivity == 4 else 2))
    out = np.zeros(len(cells), int)
    out[gm] = lab[y[gm], x[gm]]
    return out


def _pct(v: pd.Series) -> pd.Series:
    return v.rank(pct=True, method="average")


def patch_table(cells: pd.DataFrame, plabel: np.ndarray, fire: str, road_m: np.ndarray, road_covered: np.ndarray) -> tuple[pd.DataFrame, dict]:
    """One row per patch with a stable ID, polygon, visit cell and issue-time scores."""
    c = cells.assign(_p=plabel, _road=road_m, _cov=road_covered)
    cand = c[c._p > 0].copy()
    cand["risk_cell"] = (_pct(cand.heat_load_index) + _pct(cand.seed_source_dist_initial_m.fillna(cand.seed_source_dist_initial_m.median()))
                         + _pct(cand.dnbr_initial_x1000)) / 3
    sev = severity(cand.dnbr_initial_x1000)
    cand["_sev"] = sev
    cand["early_pct"] = cand.groupby("_sev").ndvi_2023.rank(pct=True)
    rows, polys = [], {}
    for p, g in cand.groupby("_p"):
        xy = g[["x_utm", "y_utm"]].to_numpy(float)
        dsum = np.sqrt(((xy[:, None, :] - xy[None, :, :]) ** 2).sum(-1)).sum(1)
        v = int(np.lexsort((g.cell_id.to_numpy(), dsum))[0])
        vx, vy = xy[v]
        pid = f"{fire}-P-E{vx / 1000:.1f}N{vy / 1000:.1f}-c{int(g.cell_id.iloc[v])}"
        poly = shapely.union_all([box(a - 50, b - 50, a + 50, b + 50) for a, b in xy])
        polys[pid] = poly
        rows.append({"patch_id": pid, "cells": int(len(g)), "area_ha": float(len(g)), "visit_cell_id": int(g.cell_id.iloc[v]),
                     "visit_x": float(vx), "visit_y": float(vy), "visit_lon": float(g.lon.iloc[v]), "visit_lat": float(g.lat.iloc[v]),
                     "severity_majority": g._sev.mode().sort_values().iloc[0], "early_signal_pct": float(g.early_pct.mean()),
                     "ndvi_2023_mean": float(g.ndvi_2023.mean()),
                     "risk": float(g.risk_cell.mean()), "dnbr_mean": float(g.dnbr_initial_x1000.mean()),
                     "road_m": float(g._road.iloc[v]), "road_covered": bool(g._cov.iloc[v]),
                     "eligible": True, "member_cell_ids": " ".join(str(int(i)) for i in sorted(g.cell_id)),
                     "evidence": f"cells {len(g)}: NDVI 2023 mean {g.ndvi_2023.mean():.3f} (green for its severity class)"})
    t = pd.DataFrame(rows).sort_values("patch_id").reset_index(drop=True)
    t["access_rank"] = 1 - _pct(t.road_m)
    t["proposed"] = (2 * t.risk + t.access_rank) / 3
    t["access_tercile"] = pd.qcut(t.road_m.rank(method="first"), 3, labels=False).astype(int)
    return t, polys


def select(t: pd.DataFrame, order: np.ndarray, k: int = BUDGET, spacing: float = MIN_SPACING_M) -> list[int]:
    """Greedy picks in `order` (row indices), keeping visit locations >= spacing apart."""
    xy = t[["visit_x", "visit_y"]].to_numpy(float); out: list[int] = []
    for i in order:
        if all(np.hypot(*(xy[i] - xy[j])) >= spacing for j in out):
            out.append(int(i))
        if len(out) == k:
            break
    return out


def ranked(t: pd.DataFrame, col: str) -> np.ndarray:
    """Descending score, ties by patch ID (rows are sorted by patch ID)."""
    return np.lexsort((np.arange(len(t)), -t[col].to_numpy(float)))


def _alloc(weights: dict, k: int) -> dict:
    tot = sum(weights.values())
    raw = {s: k * w / tot for s, w in weights.items()}
    n = {s: int(np.floor(v)) for s, v in raw.items()}
    for s in sorted(raw, key=lambda s: (-(raw[s] - n[s]), s))[: k - sum(n.values())]:
        n[s] += 1
    return n


def random_stratified(t: pd.DataFrame, strata: pd.Series, alloc: dict, rng: np.random.Generator, k: int = BUDGET) -> list[int]:
    """Random order; a patch is taken if its stratum's quota is open and it keeps the spacing.

    If quotas cannot be met under the spacing rule, a second pass fills the remaining visits in
    the same random order ignoring quotas (the same infeasibility rule for every draw)."""
    perm = rng.permutation(len(t))
    xy = t[["visit_x", "visit_y"]].to_numpy(float)
    picks: list[int] = []; used: dict = {}
    sv = strata.to_numpy()
    for quota in (True, False):
        for i in perm:
            if len(picks) == k:
                return picks
            if i in picks or (quota and used.get(sv[i], 0) >= alloc.get(sv[i], 0)):
                continue
            if all(np.hypot(*(xy[i] - xy[j])) >= MIN_SPACING_M for j in picks):
                picks.append(int(i)); used[sv[i]] = used.get(sv[i], 0) + 1
    return picks


def policies(t: pd.DataFrame, judge: list[str] | None = None) -> dict:
    out = {"proposed": select(t, ranked(t, "proposed")), "risk_only": select(t, ranked(t, "risk")),
           "severity_only": select(t, ranked(t, "dnbr_mean"))}
    if judge is not None:
        idx = {p: i for i, p in enumerate(t.patch_id)}
        bad = [p for p in judge if p not in idx]
        if bad:
            raise ValueError(f"judge picked patches outside the candidate universe: {bad}")
        jp = [idx[p] for p in judge]
        xy = t[["visit_x", "visit_y"]].to_numpy(float)
        close = [(a, b) for n, a in enumerate(jp) for b in jp[n + 1:] if np.hypot(*(xy[a] - xy[b])) < MIN_SPACING_M]
        if close or len(jp) > BUDGET:
            raise ValueError("judge picks break the budget or the spacing rule")
        out["judge"] = jp
    acc = _alloc({s: int(n) for s, n in t.access_tercile.value_counts().items()}, BUDGET)
    pa = t.access_tercile.iloc[out["proposed"]].value_counts().to_dict()
    acc_matched = {int(s): int(pa.get(s, 0)) for s in sorted(t.access_tercile.unique())}
    sev = _alloc({s: int(n) for s, n in t.severity_majority.value_counts().items()}, BUDGET)
    draws = {"random_access": [], "random_stratified": []}
    for d in range(N_DRAWS):
        rng = np.random.default_rng(SEED + d)
        draws["random_access"].append(random_stratified(t, t.access_tercile, acc_matched, rng))
        rng = np.random.default_rng(SEED + N_DRAWS + d)
        draws["random_stratified"].append(random_stratified(t, t.severity_majority, sev, rng))
    return {"deterministic": out, "random": draws,
            "allocations": {"random_access_terciles": acc_matched, "random_stratified_severity": sev,
                            "stratified_alloc_unrounded_weights": {s: int(n) for s, n in t.severity_majority.value_counts().items()}}}


def patch_outcomes(t: pd.DataFrame, cells: pd.DataFrame, plabel: np.ndarray, outcomes: pd.DataFrame) -> pd.DataFrame:
    """Join outcomes AFTER selection: share of verified cells in persistent deficit, per patch."""
    o = outcomes.set_index("cell_id")
    ok = o.outcome_qa_reason.eq("ok")
    ver = o[ok]
    sev = severity(ver.dnbr_initial_x1000) if "dnbr_initial_x1000" in ver else None
    if sev is None:
        sev = severity(cells.set_index("cell_id").dnbr_initial_x1000.reindex(ver.index))
    later = ver.deficit_2026_adj >= ver.deficit_2026_adj.groupby(sev).transform("quantile", q=DEFICIT_Q)
    rows = []
    for _, r in t.iterrows():
        ids = [int(i) for i in r.member_cell_ids.split()]
        v = [i for i in ids if i in later.index]
        hits = int(later.reindex(v).sum()) if v else 0
        share = hits / len(v) if v else np.nan
        unverified = len(v) < len(ids) / 2
        rows.append({"patch_id": r.patch_id, "cells": len(ids), "verified_cells": len(v), "deficit_cells": hits,
                     "deficit_share": share, "any_hit": hits > 0, "useful": (not unverified) and share > 0.5,
                     "unverified": unverified})
    return pd.DataFrame(rows)


def tour_km(xy: np.ndarray) -> float:
    """Nearest-neighbour tour through the picks from the westmost pick (a travel proxy)."""
    if len(xy) < 2:
        return 0.0
    left = list(range(len(xy))); cur = int(np.argmin(xy[:, 0])); left.remove(cur); d = 0.0
    while left:
        nxt = min(left, key=lambda j: (np.hypot(*(xy[cur] - xy[j])), j)); d += np.hypot(*(xy[cur] - xy[nxt])); cur = nxt; left.remove(nxt)
    return float(d / 1000)


def field_rates(requested: int, selected: int, hits: int, unverified: int) -> dict:
    """Field-survey counts and rates with separate denominators (Round 4, task 3).

    yield_per_requested   hits / requested visits (abstentions count as visits that found nothing)
    precision_selected    hits / selected visits (null when nothing was selected)
    precision_verified    hits / selected visits whose outcome is verified (null when none is);
                          a separate denominator: unverified picks stay in the counted universe
                          of the first two rates and are never treated as hits.
    Example: budget 8, two selected, one useful -> 1/8 and 1/2."""
    if not 0 <= hits + unverified <= selected <= requested:
        raise ValueError("need 0 <= hits + unverified <= selected <= requested")
    verified = selected - unverified
    return {"requested": int(requested), "selected": int(selected), "verified": int(verified), "hits": int(hits),
            "misses": int(verified - hits), "unverified": int(unverified), "abstentions": int(requested - selected),
            "yield_per_requested": hits / requested if requested else None,
            "precision_selected": hits / selected if selected else None,
            "precision_verified": hits / verified if verified else None}


def score_picks(picks: list[int], t: pd.DataFrame, po: pd.DataFrame, requested: int = BUDGET) -> dict:
    r = po.iloc[picks]
    useful_total = int(po.useful.sum())
    hits = int(r.useful.sum()); unver = int(r.unverified.sum())
    return {**field_rates(requested, len(picks), hits, unver),
            "recall": hits / useful_total if useful_total else None,
            "achievable_recall": hits / min(requested, useful_total) if useful_total else None,
            "any_hit": int(r.any_hit.sum()), "mean_deficit_share": float(np.nanmean(r.deficit_share)) if picks else None,
            "travel_mean_road_m": float(t.road_m.iloc[picks].mean()) if picks else None,
            "travel_tour_km": tour_km(t[["visit_x", "visit_y"]].to_numpy(float)[picks]),
            "picks_outside_road_coverage": int((~t.road_covered.iloc[picks]).sum()),
            "patch_ids": t.patch_id.iloc[picks].tolist()}


def summarize_random(scores: list[dict]) -> dict:
    h = np.array([s["hits"] for s in scores], float)
    sel = np.array([s["selected"] for s in scores])
    return {"draws": len(scores), "hits_mean": float(h.mean()), "hits_mc_se": float(h.std(ddof=1) / np.sqrt(len(h))),
            "hits_quantiles": {q: float(np.quantile(h, q)) for q in (0.025, 0.25, 0.5, 0.75, 0.975)},
            "hits_distribution": {int(k): int(v) for k, v in zip(*np.unique(h, return_counts=True))},
            "infeasible_draws": int((sel < BUDGET).sum()),
            "travel_tour_km_mean": float(np.mean([s["travel_tour_km"] for s in scores]))}


def to_geojson(t: pd.DataFrame, polys: dict, meta: dict) -> dict:
    from pyproj import Transformer
    from shapely.ops import transform
    tf = Transformer.from_crs("EPSG:32611", "EPSG:4326", always_xy=True).transform
    feats = []
    for _, r in t.iterrows():
        g = shapely.orient_polygons(transform(tf, polys[r.patch_id]).normalize())
        props = {k: (v.item() if hasattr(v, "item") else v) for k, v in r.items() if k != "member_cell_ids"}
        feats.append({"type": "Feature", "geometry": mapping(g), "properties": props})
    return {"type": "FeatureCollection", "metadata": meta, "features": feats}
