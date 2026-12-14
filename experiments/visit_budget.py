"""Constraint-matched comparison of eight-visit selectors (Round 4, task 3). EXPLORATORY.

Every policy here faces the SAME constraints: budget K, minimum spacing between visit
locations, the allowed map coverage (all reported patches, or only patches inside the road
map's latitude footprint) and a cap on the mean straight-line distance to a mapped road or
trail. Each policy is an integer program (scipy.optimize.milp) that maximizes the sum of a
score over the chosen patches:

  severity       mean initial dNBR (deployable at issue time)
  proposed       the published 2/3 risk + 1/3 access score (deployable at issue time)
  risk_only      the heat, seed-distance and severity rule (deployable at issue time)
  random         uniform random scores, one integer program per draw (deployable; a
                 constraint-matched random baseline, NOT the site's access-tercile draws)
  feasible_oracle  the patch outcomes themselves: REVEAL-ONLY. The most useful visits any
                 policy could have found under these constraints. Never an observed field
                 success and never available at issue time.

"Any K patches" (min(K, useful patches in the coverage)) is reported separately as the
unconstrained ceiling; it ignores spacing and access.

If K visits cannot satisfy the constraints the policy abstains: it takes the largest feasible
number of visits (cap applied to the mean over the visits actually taken) and reports the
rest as abstentions. Unverified patches stay in the counted universe and are never hits.

Reference: Round 4 package budget.py (same formulation); this port adds abstention, the
constraint-matched random baseline, tie-breaking by patch ID and the field-rate denominators.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix, csr_matrix, vstack
from scipy.spatial import cKDTree

from experiments import eight_visits as EV

BUDGETS = (4, 8, 12)
MEAN_ROAD_CAPS_M = (500.0, 1500.0, 3000.0, None)
COVERAGES = ("all_reported", "inside_latitude_footprint")
DEFAULT = {"coverage": "all_reported", "budget": EV.BUDGET, "max_mean_road_m": 500.0}
N_RANDOM = 200
RANDOM_SEED = EV.SEED + 4000


def _spacing_rows(xy: np.ndarray, gap: float) -> csr_matrix:
    n = len(xy)
    pairs = cKDTree(xy).query_pairs(gap, output_type="ndarray") if n > 1 else np.empty((0, 2), int)
    if len(pairs):
        pairs = pairs[np.linalg.norm(xy[pairs[:, 0]] - xy[pairs[:, 1]], axis=1) < gap]  # exactly `gap` apart is allowed
    r = np.repeat(np.arange(len(pairs)), 2)
    return coo_matrix((np.ones(len(r)), (r, pairs.ravel())), shape=(len(pairs), n)).tocsr()


def solve(utility, xy, cost, k: int, gap: float = EV.MIN_SPACING_M, mean_cap: float | None = None) -> np.ndarray | None:
    """Exactly k visits maximizing summed utility under spacing and mean-cost cap; None if infeasible."""
    n = len(xy)
    if k == 0:
        return np.array([], int)
    if k > n:
        return None
    u = np.asarray(utility, float)
    span = float(np.ptp(u)) or 1.0
    u = u / span - 1e-7 * np.arange(n) / n  # secondary preference only, not guaranteed lexicographic
    pm = _spacing_rows(np.asarray(xy, float), gap)
    rows, lo, hi = [csr_matrix(np.ones((1, n)))], [k], [k]
    if mean_cap is not None:
        rows.append(csr_matrix(np.asarray(cost, float)[None, :])); lo.append(-np.inf); hi.append(k * mean_cap)
    if pm.shape[0]:
        rows.append(pm); lo += [-np.inf] * pm.shape[0]; hi += [1] * pm.shape[0]
    sol = milp(-u, integrality=np.ones(n), bounds=Bounds(0, 1), options={"mip_rel_gap": 1e-9},
               constraints=LinearConstraint(vstack(rows, format="csr"), np.array(lo, float), np.array(hi, float)))
    if sol.status == 2:  # HiGHS proved infeasibility
        return None
    if not sol.success:
        raise RuntimeError(f"indeterminate visit optimization: {sol.message}")
    chosen = np.flatnonzero(sol.x > 0.5)
    if len(chosen) != k or (pm @ (sol.x > .5) > 1).any():
        raise RuntimeError("invalid spacing or budget")
    if mean_cap is not None and np.mean(np.asarray(cost)[chosen]) > mean_cap + 1e-7:
        raise RuntimeError("invalid cost")
    return chosen


def solve_or_abstain(utility, xy, cost, k: int, gap: float = EV.MIN_SPACING_M, mean_cap: float | None = None) -> np.ndarray:
    """Largest feasible number of visits <= k (credible abstention instead of failure)."""
    for m in range(min(k, len(xy)), -1, -1):
        sel = solve(utility, xy, cost, m, gap, mean_cap)
        if sel is not None:
            return sel
    return np.array([], int)


def canonical_oracle(p, useful, xy, cost, k, cap):
    """Maximise count then hits, finally prefer inclusion of earlier IDs in exact binary chunks."""
    first = solve_or_abstain(useful.astype(float), xy, cost, k, mean_cap=cap)
    size, n = len(first), len(p)
    if not size:
        return first
    if not p.patch_id.is_unique:
        raise ValueError("duplicate patch ID")
    order = np.argsort(p.patch_id.to_numpy(str))
    goal = int(useful[first].sum())
    pm = _spacing_rows(xy, EV.MIN_SPACING_M)
    constraints = [LinearConstraint(np.ones(n), size, size), LinearConstraint(useful.astype(float), goal, goal)]
    if pm.shape[0]:
        constraints.append(LinearConstraint(pm, -np.inf, 1))
    if cap is not None:
        constraints.append(LinearConstraint(cost, -np.inf, size * cap))
    lo, hi = np.zeros(n), np.ones(n)
    for offset in range(0, n, 14):
        ix = order[offset:offset + 14]
        weights = np.zeros(n)
        weights[ix] = 2.0 ** np.arange(len(ix) - 1, -1, -1)
        res = milp(-weights, integrality=np.ones(n), bounds=Bounds(lo, hi), constraints=constraints,
                   options={"mip_rel_gap": 0.0})
        if not res.success:
            raise RuntimeError(f"tie resolution failed: {res.message}")
        lo[ix] = hi[ix] = np.rint(res.x[ix])
        if lo.sum() == size:
            break
    sel = order[lo[order] == 1]
    if len(sel) != size or useful[sel].sum() != goal or (pm @ lo > 1).any():
        raise RuntimeError("oracle feasibility changed")
    if cap is not None and cost[sel].mean() > cap + 1e-7:
        raise RuntimeError("oracle exceeded cap")
    return sel


def _row(name, sel, p, useful, unverified, k, coverage, cap, deployable):
    hits = int(useful[sel].sum()); unv = int(unverified[sel].sum())
    return {"coverage": coverage, "budget": k, "max_mean_road_m": cap, "policy": name, "deployable_at_issue": deployable,
            **EV.field_rates(k, len(sel), hits, unv),
            "mean_road_m": float(p.road_m.iloc[sel].mean()) if len(sel) else None,
            "patch_ids": "|".join(p.patch_id.iloc[sel])}


def compare(t: pd.DataFrame, po: pd.DataFrame, budgets=BUDGETS, caps=MEAN_ROAD_CAPS_M, coverages=COVERAGES,
            n_random: int = N_RANDOM) -> pd.DataFrame:
    """All policies under identical constraints. `po` (patch outcomes) is used only to count hits
    and, for the reveal-only feasible oracle, as the objective."""
    o = po.set_index("patch_id")
    out = []
    for coverage in coverages:
        p = (t if coverage == "all_reported" else t[t.road_covered]).reset_index(drop=True)
        useful = o.useful.reindex(p.patch_id).to_numpy(bool)
        unverified = o.unverified.reindex(p.patch_id).to_numpy(bool)
        xy = p[["visit_x", "visit_y"]].to_numpy(float); cost = p.road_m.to_numpy(float)
        scores = {"severity": p.dnbr_mean.to_numpy(float), "proposed": p.proposed.to_numpy(float), "risk_only": p.risk.to_numpy(float)}
        for k in budgets:
            for cap in caps:
                for name, u in scores.items():
                    out.append(_row(name, solve_or_abstain(u, xy, cost, k, mean_cap=cap), p, useful, unverified, k, coverage, cap, True))
                oracle = canonical_oracle(p, useful, xy, cost, k, cap)
                out.append(_row("feasible_oracle", oracle, p, useful, unverified, k, coverage, cap, False))
                ceiling = min(k, int(useful.sum()))
                out.append({"coverage": coverage, "budget": k, "max_mean_road_m": cap, "policy": "any_k_patches_ceiling",
                            "deployable_at_issue": False, **EV.field_rates(k, k, ceiling, 0), "mean_road_m": None, "patch_ids": ""})
                if n_random:
                    rng = np.random.default_rng(RANDOM_SEED + 1000 * k + (0 if cap is None else int(cap)) + (0 if coverage == "all_reported" else 7))
                    hits = []
                    for _ in range(n_random):
                        sel = solve_or_abstain(rng.random(len(p)), xy, cost, k, mean_cap=cap)
                        hits.append(int(useful[sel].sum()))
                    h = np.array(hits, float)
                    out.append({"coverage": coverage, "budget": k, "max_mean_road_m": cap, "policy": "random_constrained",
                                "deployable_at_issue": True, "requested": k, "hits_mean": float(h.mean()),
                                "hits_q025": float(np.quantile(h, 0.025)), "hits_q975": float(np.quantile(h, 0.975)),
                                "draws": n_random, "patch_ids": ""})
    return pd.DataFrame(out)


def default_summary(df: pd.DataFrame) -> dict:
    d = df[(df.coverage == DEFAULT["coverage"]) & (df.budget == DEFAULT["budget"]) & (df.max_mean_road_m == DEFAULT["max_mean_road_m"])]
    s = {r.policy: (int(r.hits) if r.policy != "random_constrained" else float(r.hits_mean)) for r in d.itertuples()}
    return {"constraints": DEFAULT | {"min_spacing_m": EV.MIN_SPACING_M}, "hits": s,
            "label": "reveal-only retrospective comparison on the development fire; the feasible oracle uses outcomes and is not a deployable policy or an observed field success"}
