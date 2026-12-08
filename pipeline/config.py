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
OSM_ROADS = RAW / "osm_roads_trails_jasper.geojson"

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
}

FEATURE_UNITS = {
    "dnbr_x1000": "dNBR x1000", "ndvi_pre": "NDVI", "ndvi_post": "NDVI",
    "nbr_pre": "NBR", "nbr_post": "NBR", "heat_load_index": "index 0-1",
    "topographic_wetness_index": "index", "slope_deg": "degrees",
    "elevation_m": "m", "seed_source_dist_m": "m",
    "scanfi2020_pine_share": "share 0-1", "scanfi2020_age_years": "years",
    "scanfi2020_biomass_t_ha": "t/ha", "scanfi2020_height_m": "m",
    "prefire_ndvi_trend_per_yr": "NDVI per year",
    "gs_cmi_anom_2024_mm": "mm vs 2000-2023", "gs_cmi_anom_2025_mm": "mm vs 2000-2023",
}

SEVERITY_ORDER = ["Unburned or unchanged", "Low", "Moderate", "High", "Extreme"]

# Scenario controls (the app snaps to these and nothing else)
SEED_SHIFTS_M = [-200, -100, 0, 100]
CLIMATE_SCENARIOS = ["dry", "average", "observed", "wet"]
