"""Load the raw package and stop with a clear error if anything looks wrong."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C
from . import features


class InputError(RuntimeError):
    pass


def _need(cond: bool, msg: str) -> None:
    if not cond:
        raise InputError(msg)


def _check_columns(df: pd.DataFrame, cols: list[str], name: str) -> None:
    missing = [c for c in cols if c not in df.columns]
    _need(not missing, f"{name}: missing columns {missing}")


def _check_range(df: pd.DataFrame, col: str, lo: float, hi: float, name: str) -> None:
    v = df[col].dropna()
    bad = ((v < lo) | (v > hi)).sum()
    _need(bad == 0, f"{name}: {bad} values of {col} outside [{lo}, {hi}]")


def _sha(path) -> str:
    import hashlib
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_derived() -> dict:
    """v2 files exist, match VERSION.json, and were built from the v1 tables in data/raw/."""
    import json
    vf = C.DERIVED / "VERSION.json"
    _need(vf.exists(), f"Missing {vf}. Build it with: JASPER_PACKAGE=... python -m upstream.build")
    v = json.loads(vf.read_text())
    for name, h in v["files"].items():
        _need((C.DERIVED / name).exists() and _sha(C.DERIVED / name) == h, f"{name} in {C.DERIVED} does not match VERSION.json")
    for name, h in v["parents_v1"].items():
        # A declared parent that is missing fails, like a changed one (round 3, WP3).
        _need((C.RAW / name).exists(), f"data/raw/{name} is a declared parent of data version {v['version']} but is missing")
        _need(_sha(C.RAW / name) == h, f"data/raw/{name} changed since data version {v['version']} was built")
    v3 = check_v3()
    return {**v, "version": v3["version"], "extends": v3["extends"], "files_v3": v3["files"]}


def check_v3() -> dict:
    """v3 files exist and match VERSION.json, and the v2 files they extend are unchanged."""
    import json
    vf = C.DERIVED_V3 / "VERSION.json"
    _need(vf.exists(), f"Missing {vf}. Build it with: JASPER_PACKAGE=... python -m upstream.build_v3")
    v = json.loads(vf.read_text())
    for name, h in v["files"].items():
        _need((C.DERIVED_V3 / name).exists(), f"{name} is declared in {vf} but is missing")
        _need(_sha(C.DERIVED_V3 / name) == h, f"{name} in {C.DERIVED_V3} does not match VERSION.json")
    for name, h in v["parents_v2"].items():
        _need((C.DERIVED / name).exists(), f"v2 parent {name} is missing")
        _need(_sha(C.DERIVED / name) == h, f"v2 parent {name} changed since v3 was built")
    return v


def apply_heat_load(df: pd.DataFrame, path, id_col: str = "cell_id") -> pd.DataFrame:
    """Replace heat_load_index with the corrected value (ticket 2); keep the package value as _legacy."""
    h = pd.read_csv(path).set_index("cell_id")
    ids = df[id_col]
    _need(ids.isin(h.index).all(), f"{path.name}: {int((~ids.isin(h.index)).sum())} cells have no corrected heat load")
    legacy = h.heat_load_index_legacy.reindex(ids).to_numpy()
    diff = np.nanmax(np.abs(legacy - df.heat_load_index.to_numpy()))
    _need(diff < 1e-4, f"{path.name}: legacy heat load differs from the table by {diff}")
    df = df.copy()
    df["heat_load_index_legacy"] = df.heat_load_index
    df["heat_load_index"] = h.heat_load_index.reindex(ids).to_numpy()
    return df


def load_jasper() -> pd.DataFrame:
    _need(C.JASPER_CELLS.exists(), f"Missing {C.JASPER_CELLS}. See README: put the raw package files in data/raw/.")
    d = pd.read_csv(C.JASPER_CELLS)
    name = C.JASPER_CELLS.name
    _need(len(d) == 27465, f"{name}: expected 27,465 rows, found {len(d):,}")
    _need(d.shape[1] == 97, f"{name}: expected 97 columns, found {d.shape[1]}")
    _need(d.cell_id.is_unique, f"{name}: cell_id is not unique")
    yearly = [f"{v}_{y}" for v in ("ndvi", "nbr") for y in C.YEARS_ALL]
    ctrl = [f"ctrl_ndvi_{y}" for y in range(2023, 2027)]
    derived = {"ndvi_pre", "ndvi_post", "nbr_pre", "nbr_post", "northness", "eastness"} | set(C.FEATURES_NB)
    raw_feats = [f for f in C.FEATURES_JASPER if f not in derived] + ["aspect_deg"]
    _check_columns(d, yearly + ctrl + raw_feats + [
        "cell_id", "lon", "lat", "x_utm", "y_utm", "block_2km_merged", "severity_class_cfs",
        C.LABEL, "lagging_q20", "lagging_q33", C.TARGET, "deficit_2026_adj", "rebound_2026_adj",
        "inat_records_postfire", "inat_species_postfire",
    ], name)
    _need(d.block_2km_merged.nunique() == 91, f"{name}: expected 91 merged blocks, found {d.block_2km_merged.nunique()}")
    _need(d.groupby("block_2km_merged").size().min() >= 100, f"{name}: a merged block has fewer than 100 cells")
    for c in yearly + ctrl:
        _check_range(d, c, -1, 1, name)
    _check_range(d, "dnbr_x1000", -1000, 2000, name)
    _check_range(d, "elevation_m", 800, 3500, name)
    _check_range(d, "slope_deg", 0, 90, name)
    _check_range(d, "seed_source_dist_m", 0, 5000, name)
    _check_range(d, "scanfi2020_pine_share", 0, 1, name)
    _check_range(d, "lon", -118.3, -117.6, name)
    _check_range(d, "lat", 52.5, 53.1, name)
    for c in ["ndvi_2023", "ndvi_2024", "ndvi_2025", "ndvi_2026", "nbr_2023", "nbr_2024", "nbr_2026"]:
        _need(d[c].notna().all(), f"{name}: {c} has missing values")
    sev = set(d.severity_class_cfs.unique())
    _need(sev <= set(C.SEVERITY_ORDER), f"{name}: unknown severity classes {sev - set(C.SEVERITY_ORDER)}")
    lab = d[C.LABEL]
    _need(lab.isna().sum() == (d.severity_class_cfs == "Unburned or unchanged").sum(),
          f"{name}: {C.LABEL} is missing outside the unburned class")

    d = apply_heat_load(d, C.JASPER_HLI)
    d["ndvi_pre"], d["nbr_pre"] = d.ndvi_2023, d.nbr_2023
    d["ndvi_post"], d["nbr_post"] = d.ndvi_2024, d.nbr_2024
    # Control-adjusted greenness gap for each post-fire year, same method as deficit_2026_adj
    # (scripts/grid2.py in the data package): raw gap plus the change in matched unburned forest.
    for y in C.YEARS_POST:
        d[f"gap_adj_{y}"] = (d.ndvi_2023 - d[f"ndvi_{y}"]) + (d[f"ctrl_ndvi_{y}"] - d.ctrl_ndvi_2023)
    diff = (d.gap_adj_2026 - d.deficit_2026_adj).abs().max()
    _need(diff < 1e-4, f"{name}: recomputed 2026 adjusted gap differs from deficit_2026_adj by {diff}")
    d = features.add(d)
    leak = [f for f in C.FEATURES_JASPER if ("2026" in f or "ratio" in f or "lagging" in f)]
    _need(not leak, f"outcome columns among predictors: {leak}")
    return d


def model_rows(d: pd.DataFrame, features: list[str]) -> pd.DataFrame:
    """Cells usable for modelling: the labelled ones (every burned cell).

    Missing predictor values (pine share in 8 cells; neighbourhood means in 4 isolated cells)
    stay missing. Gradient boosting and the random forest handle them natively, and the
    logistic and linear models fill them with medians learned inside each training fold, so
    test cells never shape the fill values.
    """
    m = d[d[C.LABEL].notna()].copy()
    m["y_lag"] = m[C.LABEL].astype(bool).astype(int)
    return m


def load_transfer() -> pd.DataFrame:
    _need(C.TRANSFER_CELLS.exists(), f"Missing {C.TRANSFER_CELLS}")
    t = pd.read_csv(C.TRANSFER_CELLS)
    name = C.TRANSFER_CELLS.name
    counts = t.fire.value_counts().to_dict()
    _need(counts == {"jasper_2024": 27465, "chetamon_2022": 4806}, f"{name}: unexpected fire counts {counts}")
    _check_columns(t, C.FEATURES_TRANSFER + ["fire", "cell_id", "lon", "lat", "block_2km_merged",
                                             "lagging_q25", "nbr_recovery_ratio_y2", "deficit_y2_adj"], name)
    parts = [apply_heat_load(t[t.fire == "jasper_2024"], C.JASPER_HLI),
             apply_heat_load(t[t.fire == "chetamon_2022"], C.CHETAMON_HLI)]
    return pd.concat(parts).loc[t.index]


def load_chetamon() -> pd.DataFrame:
    """Every burned Chetamon cell (data version v2) with corrected heat load and initial fields."""
    _need(C.CHETAMON_V2.exists(), f"Missing {C.CHETAMON_V2}")
    c = pd.read_csv(C.CHETAMON_V2)
    _need(len(c) == 5239 and c.cell_id.is_unique, f"{C.CHETAMON_V2.name}: expected 5,239 unique burned cells")
    _check_columns(c, ["seed_source_dist_initial_m", "seed_source_dist_extended_m", "valid_px_ndvi_post2022ia",
                       "valid_px_nbr_post2022ia", "eligible_at_issue", "outcome_available_2024", "initial_qa_pass",
                       "in_package_forest_table"], C.CHETAMON_V2.name)
    released = pd.read_csv(C.CHETAMON_CELLS, usecols=["cell_id", "seed_source_dist_m"])
    _need(set(released.cell_id) == set(c.cell_id[c.in_package_forest_table]), "v2 Chetamon table does not contain the released forest cells")
    # v3: band-specific outcome support for every eligible-at-issue cell (round 3, WP2)
    sup = pd.read_csv(C.DERIVED_V3 / "chetamon_outcome_support.csv")
    _need(set(sup.cell_id) == set(c.cell_id[c.eligible_at_issue.astype(bool)]), "v3 outcome support must list every eligible-at-issue cell")
    keep = ["cell_id", "valid_px_nbr_2023", "valid_px_nbr_2024", "valid_px_nbr_2025", "valid_px_nbr_2026",
            "valid_px_ndvi_2026", "support_nbr_ratio_y2", "support_ndvi_gate_v2", "support_ndvi_deficit_y4"]
    c = c.merge(sup[keep], on="cell_id", how="left")
    for k in ("support_nbr_ratio_y2", "support_ndvi_gate_v2", "support_ndvi_deficit_y4"):
        c[k] = c[k].astype("boolean").fillna(False).astype(bool)
    return apply_heat_load(c, C.CHETAMON_HLI)


def climate_scenarios() -> dict:
    """Dry, average and wet first-summer moisture anomalies from the Daymet record.

    Area mean of the May-Sep climate moisture index (CMI) over the Daymet 2 km grid, as an
    anomaly against 2000-2023. Dry and wet are the 10th and 90th percentiles of 2000-2025.
    """
    g = pd.read_csv(C.DAYMET_GRID)
    _check_columns(g, ["year", "gs_cmi_mm"], C.DAYMET_GRID.name)
    yr = g.groupby("year").gs_cmi_mm.mean()
    normal = yr.loc[2000:2023].mean()
    anom = (yr - normal)
    era = pd.read_csv(C.ERA5_SUMMARY)
    return {
        "normal_cmi_mm": float(normal),
        "anomaly_by_year_mm": {int(k): round(float(v), 1) for k, v in anom.items()},
        "dry_mm": float(np.percentile(anom.values, 10)),
        "wet_mm": float(np.percentile(anom.values, 90)),
        "average_mm": 0.0,
        "era5_jja_precip_pct_of_mean": {int(r.year): round(float(r.jja_precip_pct_of_2000_2023_mean), 1)
                                        for r in era.itertuples()},
    }
