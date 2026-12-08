# Decisions

Every assumption and choice behind the Forecaster, with the date it was made.

## Chosen by Eason

- 2026-12-08: The headline "slow to recover" label is `lagging_q25`: the bottom 25% of `nbr_recovery_ratio_2026` within each burn-severity class. q20 and q33 are reported as a sensitivity check.
- 2026-12-08: The recovery model predicts `nbr_recovery_ratio_2026`, the same measure the labels are built from.
- 2026-12-08: The repo is public so the site can use free GitHub Pages.
- 2026-12-08: Repo name `jasper-recovery-forecaster`.
- 2026-12-08: Parks Canada field plots have not arrived. The ground-truth overlay (stretch feature) will use iNaturalist only until they do.

## Made during the build

- 2026-12-08: Python 3.11 with the versions pinned in `requirements.txt`; random seed 42 everywhere.
- 2026-12-08: Raw inputs the pipeline needs (about 30 MB) are committed in `data/raw/` so anyone can rerun it from a clone. The full 424 MB package stays out of the repo.
- 2026-12-08: Spatial cross-validation uses `GroupKFold` with 10 folds on `block_2km_merged` (91 blocks, each with at least 100 cells).
- 2026-12-08: The 8 cells with no SCANFI pine share get the median value instead of being dropped, so every labelled cell has a map value. The 9 unburned cells have no label and are left out of the models.
- 2026-12-08: Random forests are not class-weighted, so their probabilities stay on the real 25% base rate and the calibration plot is meaningful. The cutoff flags the top 25% of cross-validated probabilities, the same share as the label.
- 2026-12-08: The risk map shows cross-validated probabilities (each cell predicted by a model that never saw its block). Per-cell SHAP values come from that same fold model, and the panel shows that model's own baseline.
- 2026-12-08: Jasper models use the Daymet moisture anomalies for 2024 and 2025, never the raw values (raw CMI tracks elevation at r = 0.96). The transfer models use only the post-fire predictor list in `README_transfer_test.md`.
- 2026-12-08: Control-adjusted greenness gap for 2024, 2025 and 2026 = (NDVI 2023 − NDVI year) + (control NDVI year − control NDVI 2023), the same formula as `deficit_2026_adj` (`scripts/grid2.py`). The pipeline checks that its 2026 value matches the package to within 0.0001.
- 2026-12-08: **Forecast method changed from a fitted per-cell curve.** A log-shaped curve fitted to 2024 and 2025 predicted 2026 worse than simply repeating 2025 (MAE 0.098 vs 0.060), because most of the regrowth came in the first year. The forecast instead uses a quantile random forest that learns one year of NDVI change from last year's NDVI, pre-fire NDVI, severity, site and stand, and the recovery stage. It trains on Jasper 2025→2026 plus Chetamon 2023→2024, 2024→2025 and 2025→2026, because Chetamon (same park, burned 2022) is the only source of later-stage recovery. Stages past 4 are treated as 4. The 10th, 50th and 90th percentile paths keep their quantile each year, which assumes errors add up and gives a wide, cautious band.
- 2026-12-08: What-if cases: first full summer (2025) set to dry, average or wet (10th, 50th, 90th percentile of the 2000–2025 Daymet area-mean May–Sep moisture anomaly), crossed with seed-source distance shifted by −200, −100, 0 and +100 m. Each is shown as the change from the as-observed case in the same full-data model, added to the cross-validated map values. The forecast shift is the change in predicted recovery ratio times the cell's fire-caused NDVI drop (an approximation, since the ratio is NBR-based).
- 2026-12-08: **Roads and trails come from CanVec, not OpenStreetMap.** The OpenStreetMap download server (Overpass) refused every connection from the build machine. CanVec 1:50,000 Transport for Alberta (Natural Resources Canada, Open Government Licence – Canada) has both roads and trails. Its Alberta release is dated 2018, so trails built or closed since then are missing.
- 2026-12-08: Replanting priority components are min–max scaled after clipping distances at their 99th percentile.
- 2026-12-08: The lagging-risk random forest is capped at depth 12 with at least 20 cells per leaf and 200 trees, so exact TreeSHAP for all 27,456 cells runs in about 5 minutes instead of an hour. Block-CV AUC fell from 0.885 to 0.873.
- 2026-12-08: Code is under the MIT licence (a default; Eason can change it). Data keep their own licences, listed in the README.
- 2026-12-08 (Eason): What-if controls on the main screen are summer moisture only (dry, average, wet), labelled as outside the range the model saw. Seed-tree distance shifts move to the Methods area.
- 2026-12-08 (Eason asked to raise the model scores): tested candidates under the same block CV (`experiments/feature_tests.py`, `experiments/gbm_tuning.py`, logs alongside). Kept: gradient boosting (scikit-learn HistGradientBoosting) as the main model for both the risk map and the recovery ratio, plus 26 new predictors (slope direction, species cover, canopy closure, tree cover, clear-scene counts for 2023 and 2024, and neighbourhood averages of predictors within 300 m and 600 m). The random forest, logistic and linear models stay as comparisons on the report card. Dropped: removing cells with a small NBR drop (no gain), and a 2026 clear-scene count (outcome-year data). A first test run scored R² 0.997 because a column-name filter picked up `nbr_2026` and the ratio itself; the pipeline now refuses any predictor named for 2026, the ratio or the labels.
- 2026-12-08 (Eason): a model that also uses first-summer (2025) NDVI and NBR is reported in Methods as a comparison only. The main model stays a right-after-the-fire warning.
- 2026-12-08: The risk panel's SHAP values are computed in log-odds and rescaled per cell so they add up to the cell's probability minus the baseline.
- 2026-12-08: About page research questions are plain-language versions of Q1 to Q5 from the refined proposal (Eason didn't pick between verbatim and plain; plain fits the public audience). Team credit reads "Eason Zhang and teammates" until he sends names.

## 2026-12-08: Keep summer 2025 dryness in the main model, label it honestly
Eason chose to keep `gs_cmi_anom_2025_mm` as a predictor. The site says the warning uses fall 2024 information plus how dry summer 2025 was (risk legend, tour, About, Q4 wording, Methods). Methods also reports a fall-2024-only model (same GBM, that one predictor dropped) under `report.fall_2024_only`.

## 2026-12-08: Phone map loads on first touch
Lighthouse mobile scored 0.27 with 27,465 polygons, and 0.39 after switching to one image per layer: MapLibre itself costs about 4 s of blocked time on a throttled phone with software graphics. Phones now see a still picture of the default map (site/img/map-preview.webp, made by tests/site/preview.mjs) and the live map loads on the first touch, or at once if the link opens a non-default view. Laptops load the live map straight away. Score now 0.83, map visible at 4.3 s. The terrain picture loads only when chosen.
