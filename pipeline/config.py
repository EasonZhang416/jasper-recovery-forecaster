"""Paths, constants and predictor lists shared by every pipeline step."""
from __future__ import annotations

import os
from pathlib import Path

SEED = 42
N_FOLDS = 10

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get("JASPER_RAW", ROOT / "data" / "raw"))
OUT = Path(os.environ.get("JASPER_OUT", ROOT / "site" / "data"))

JASPER_CELLS = RAW / "jasper_100m_forest_cells_analysis.csv"
TRANSFER_CELLS = RAW / "transfer_test_cells_jasper2024_chetamon2022.csv"
JASPER_PERIMETER = RAW / "jasper_2024_perimeter_wgs84.geojson"
CHETAMON_PERIMETER = RAW / "chetamon_2022_perimeter_wgs84.geojson"
DAYMET_GRID = RAW / "daymet_grid_2km_summer_moisture_2000-2025.csv"
ERA5_SUMMARY = RAW / "era5land_ee_jja_summary_2000-2026.csv"
ROADS = RAW / "canvec_roads_trails_jasper.geojson"
CHETAMON_CELLS = RAW / "chetamon_100m_forest_cells_analysis.csv"

# Derived data version (2026-12-10, second audit). v1 = data/raw/ as released by the package.
# v2 = data/derived/v2/, built by `python -m upstream.build` from the package rasters: corrected
# heat load for both fires (ticket 2) and the Chetamon initial-condition cohort and seed
# distance (ticket 3). The pipeline applies v2 on top of v1 and checks v2's recorded parents.
DATA_VERSION = "v2"
DERIVED = Path(os.environ.get("JASPER_DERIVED", ROOT / "data" / "derived" / DATA_VERSION))
# v3 (2026-12-10, round 3) is additive: it extends v2 with band-specific outcome support and
# plant-record count tables (upstream/build_v3.py) and leaves every v1/v2 byte unchanged.
DERIVED_V3 = Path(os.environ.get("JASPER_DERIVED_V3", ROOT / "data" / "derived" / "v3"))
JASPER_HLI = DERIVED / "jasper_heat_load_cells.csv"
CHETAMON_HLI = DERIVED / "chetamon_heat_load_cells.csv"
CHETAMON_V2 = DERIVED / "chetamon_100m_cells_v2.csv"
# Release identity written into report.json, manifest.json and every export.
# Round 4 (11 Dec 2026): the live release is main 5cdd039, deployed 10 Dec 2026 with the data label
# "rc3-candidate" (kept in its archived bytes, release/archive/rc3-5cdd039). The team names a final
# release when one is cut; until then this branch is the next candidate.
RELEASE = "rc4-candidate"
REFERENCE_SHA = "5cdd0399cc6ef87972247178d3f1d4f405c468b7"  # deployed release this candidate corrects (rc3-candidate, live 10 Dec 2026)
PREVIOUS_REFERENCES = {"rc3-candidate (deployed 2026-12-10)": "5cdd0399cc6ef87972247178d3f1d4f405c468b7",
                       "rc2-2026-12-10": "3a5fa8a6000943e49f1c2248f3651215034ef5dc", "8cf26f2": "8cf26f28471d640028a3a0ff09847e7bba3eb782"}
# Experiment designations (ticket 1): every score in report.json names one of these.
EXPERIMENTS = {
    "RETRO-J24": "Within-Jasper retrospective reconstruction: labels from summer 2026, inputs partly published after the fire, spatial block CV.",
    "ASOF-J24": "Same rows and folds as RETRO-J24 with only inputs public by 31 Oct 2024; still uses the 2026 perimeter and 2023-2026 clear-view rule, so it is not a dated replay.",
    "TRANSFER-C22": "Trained on all of Jasper 2024 (retrospective), applied zero-shot to Chetamon 2022 described at its initial assessment (Oct 2022), outcome summer 2024.",
    "FORECAST-BACKTEST": "Rolling-origin NDVI backtests: training rows have target summers no later than the issue date, from either fire; the forecast fire's own test blocks are excluded.",
    "UPDATE-J25": "First-summer update: RETRO-J24 plus NDVI/NBR 2025. Needs a year of regrowth images; retrospective, never issued, not a historical warning.",
    "ADAPT-C22": "Labelled-data adaptation on Chetamon: Platt recalibration fitted on half of Chetamon's blocks and scored on the other half. Uses Chetamon labels, so it is not a zero-shot transfer.",
    "FORECAST-2030": "NDVI forecast 2027-2030 for Jasper from one fit on every available transition; 2029-2030 are extrapolations.",
    "ECOLOGY-J24": "Associations on Jasper (heat-load OLS, matched north/south contrast): retrospective, exploratory, development data (experiments/challengers.py).",
    "EIGHT-VISIT-C22": "Exploratory eight-visit demonstration on Chetamon 2022 issued 31 Oct 2023 (experiments/dated_replay.py); protocol not approved, development fire, not blinded.",
}

# Headline label and recovery target (chosen by Eason, 2026-12-08; see DECISIONS.md)
LABEL = "lagging_q25"
LABEL_SHARE = 0.25
TARGET = "nbr_recovery_ratio_2026"

YEARS_ALL = list(range(2019, 2027))
YEARS_POST = [2024, 2025, 2026]
FORECAST_YEARS = [2027, 2028, 2029, 2030]

# Predictors known right after a fire. Used for the transfer test (README_transfer_test.md).
FEATURES_TRANSFER = [
    "dnbr_x1000", "ndvi_pre", "ndvi_post", "heat_load_index",
    "topographic_wetness_index", "slope_deg", "elevation_m",
    "seed_source_dist_m", "scanfi2020_pine_share", "scanfi2020_age_years",
]

# Jasper models: the transfer set plus extra stand and NBR detail, and the
# Daymet moisture ANOMALIES (never raw CMI, which tracks elevation at r = 0.96).
FEATURES_JASPER = FEATURES_TRANSFER + [
    "nbr_pre", "nbr_post", "scanfi2020_biomass_t_ha", "scanfi2020_height_m",
    "prefire_ndvi_trend_per_yr", "gs_cmi_anom_2024_mm", "gs_cmi_anom_2025_mm",
]

# Added 2026-12-08 after experiments/feature_tests.py: slope direction, more stand detail,
# scene counts before the outcome year, and neighbourhood context (pipeline/features.py).
FEATURES_SITE = [
    "northness", "eastness", "tree_frac_2021", "scanfi2020_lodgepolePine_cc_pct",
    "scanfi2020_otherConiferous_cc_pct", "scanfi2020_broadleaf_cc_pct", "scanfi2020_douglasFir_cc_pct",
    "scanfi2020_total_closure_pct", "clear_obs_2023", "clear_obs_2024",
]
FEATURES_NB = [f"nb{r}_{k}" for r in (300, 600) for k in
               ["dnbr_x1000", "ndvi_post", "nbr_post", "ndvi_pre", "seed_source_dist_m", "hi", "count"]] + \
              [f"nb{r}_dnbr_contrast" for r in (300, 600)]
FEATURES_FIRST_VERSION = list(FEATURES_JASPER)
FEATURES_JASPER = FEATURES_JASPER + FEATURES_SITE + FEATURES_NB
# Methods-only comparison: what one summer of regrowth images adds (Eason chose 2026-12-08)
FEATURES_ONE_SUMMER = FEATURES_JASPER + ["ndvi_2025", "nbr_2025"]

# Plain-language names used by the app
FEATURE_LABELS = {
    "dnbr_x1000": "Burn severity",
    "ndvi_pre": "Greenness before the fire",
    "ndvi_post": "Greenness just after the fire",
    "nbr_pre": "Burn index before the fire",
    "nbr_post": "Burn index just after the fire",
    "heat_load_index": "Sun and heat on the slope",
    "topographic_wetness_index": "How wet the ground tends to be",
    "slope_deg": "Steepness",
    "elevation_m": "Elevation",
    "seed_source_dist_m": "Distance to surviving trees",
    "scanfi2020_pine_share": "Share of pine before the fire",
    "scanfi2020_age_years": "Forest age before the fire",
    "scanfi2020_biomass_t_ha": "Wood mass before the fire",
    "scanfi2020_height_m": "Tree height before the fire",
    "prefire_ndvi_trend_per_yr": "Greenness trend before the fire",
    "gs_cmi_anom_2024_mm": "Dryness in summer 2024",
    "gs_cmi_anom_2025_mm": "Dryness in summer 2025",
    "northness": "Faces north", "eastness": "Faces east",
    "tree_frac_2021": "Tree cover in 2021",
    "scanfi2020_lodgepolePine_cc_pct": "Lodgepole pine cover",
    "scanfi2020_otherConiferous_cc_pct": "Spruce and fir cover",
    "scanfi2020_broadleaf_cc_pct": "Aspen and poplar cover",
    "scanfi2020_douglasFir_cc_pct": "Douglas-fir cover",
    "scanfi2020_total_closure_pct": "Canopy cover before the fire",
    "clear_obs_2023": "Clear satellite views, 2023",
    "clear_obs_2024": "Clear satellite views, 2024",
    "ndvi_2025": "Greenness in summer 2025", "nbr_2025": "Burn index in summer 2025",
}
for _r in (300, 600):
    FEATURE_LABELS.update({
        f"nb{_r}_dnbr_x1000": f"Neighbours' burn severity ({_r} m)",
        f"nb{_r}_ndvi_post": f"Neighbours' greenness after the fire ({_r} m)",
        f"nb{_r}_nbr_post": f"Neighbours' burn index after the fire ({_r} m)",
        f"nb{_r}_ndvi_pre": f"Neighbours' greenness before the fire ({_r} m)",
        f"nb{_r}_seed_source_dist_m": f"Neighbours' distance to surviving trees ({_r} m)",
        f"nb{_r}_hi": f"Share of neighbours badly burned ({_r} m)",
        f"nb{_r}_count": f"Burned forest squares nearby ({_r} m)",
        f"nb{_r}_dnbr_contrast": f"Burned harder than neighbours ({_r} m)",
    })

FEATURE_UNITS = {
    "dnbr_x1000": "dNBR x1000", "ndvi_pre": "NDVI", "ndvi_post": "NDVI",
    "nbr_pre": "NBR", "nbr_post": "NBR", "heat_load_index": "index 0-1",
    "topographic_wetness_index": "index", "slope_deg": "degrees",
    "elevation_m": "m", "seed_source_dist_m": "m",
    "scanfi2020_pine_share": "share 0-1", "scanfi2020_age_years": "years",
    "scanfi2020_biomass_t_ha": "t/ha", "scanfi2020_height_m": "m",
    "prefire_ndvi_trend_per_yr": "NDVI per year",
    "gs_cmi_anom_2024_mm": "mm vs 2000-2023", "gs_cmi_anom_2025_mm": "mm vs 2000-2023",
    "northness": "-1 to 1", "eastness": "-1 to 1", "tree_frac_2021": "share 0-1",
    "scanfi2020_lodgepolePine_cc_pct": "%", "scanfi2020_otherConiferous_cc_pct": "%",
    "scanfi2020_broadleaf_cc_pct": "%", "scanfi2020_douglasFir_cc_pct": "%",
    "scanfi2020_total_closure_pct": "%", "clear_obs_2023": "scenes", "clear_obs_2024": "scenes",
    "ndvi_2025": "NDVI", "nbr_2025": "NBR",
}
for _r in (300, 600):
    FEATURE_UNITS.update({f"nb{_r}_dnbr_x1000": "dNBR x1000", f"nb{_r}_ndvi_post": "NDVI", f"nb{_r}_nbr_post": "NBR",
                          f"nb{_r}_ndvi_pre": "NDVI", f"nb{_r}_seed_source_dist_m": "m", f"nb{_r}_hi": "share 0-1",
                          f"nb{_r}_count": "cells", f"nb{_r}_dnbr_contrast": "dNBR x1000"})

SEVERITY_ORDER = ["Unburned or unchanged", "Low", "Moderate", "High", "Extreme"]

# Scenario controls (the app snaps to these and nothing else). Climate cases move each cell's
# summer-2025 moisture anomaly by one standard deviation of the values the model was trained on,
# and stay inside that range (pipeline/scenarios.py), so the model is never asked to extrapolate.
SEED_SHIFTS_M = [-200, -100, 0, 100]
CLIMATE_SCENARIOS = ["drier", "observed", "wetter"]

# Inputs and when they first became public (checked 2026-12-09; see DECISIONS.md, "Input dates").
# The main model is a retrospective reconstruction: it uses some inputs published after the fire.
# FEATURES_AS_OF_FALL_2024 keeps only inputs that existed by 31 Oct 2024.
INPUT_RELEASES = {
    "Sentinel-2 L2A 2019-2024 composites": "within days of each image (Copernicus)",
    "Copernicus DEM GLO-30 (terrain, heat load, wetness)": "2021",
    "ESA WorldCover 2021 (tree_frac_2021)": "Oct 2022",
    "SCANFI v2, 2020 forest attributes": "released 12 Feb 2026 (open.canada.ca)",
    "Daymet V4 R1, 2024 summer": "about Sep 2025 (ORNL DAAC forum, Earthdata)",
    "Daymet V4 R1, 2025 summer": "2026",
    "NBAC fire perimeter (version 20260513)": "13 May 2026",
    "Cell eligibility (clear views every summer 2023-2026)": "needs the 2026 images",
}
POST_ORIGIN_FEATURES = [f for f in FEATURES_JASPER if f.startswith("scanfi2020_") or f.startswith("gs_cmi_anom_")]
FEATURES_AS_OF_FALL_2024 = [f for f in FEATURES_JASPER if f not in POST_ORIGIN_FEATURES]
FEATURES_TRANSFER_AS_OF = [f for f in FEATURES_TRANSFER if not f.startswith("scanfi2020_")]

# Terms of the recovery ratio, used by the benchmark ladder (pipeline/benchmarks.py)
RATIO_TERM_FEATURES = ["nbr_pre", "nbr_post", "dnbr_x1000"] + [f"nb{r}_{k}" for r in (300, 600)
                                                               for k in ("dnbr_x1000", "nbr_post", "dnbr_contrast")]
N_BOOT = 1000
BUFFERS_M = [600, 1000]
