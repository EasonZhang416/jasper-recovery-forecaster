# Change ledger: release candidate rc2-2026-12-10

Corrects the audited release `8cf26f28471d640028a3a0ff09847e7bba3eb782` (public main, 9 Dec 2026) after the
second independent audit. Branch `claude/project-thread-gy6e0i`. Not merged or deployed: the live site still
serves 8cf26f2 until the team merges.

Kinds of change: **S** = measured scientific change (numbers move because the science changed),
**E** = engineering correction (the calculation was wrong or fragile), **W** = wording correction.
Every "corrected" number below comes from `site/data/report.json` of this branch; every "legacy" number from
a clean rebuild of 8cf26f2 (byte-identical to what is served; `release/reference-8cf26f2.json`).

## Environment and commands

Python 3.13.18 (CI uses 3.11), numpy 2.4.6, pandas 3.1.2, scikit-learn 1.9.1, shap 0.51.0, quantile-forest 1.5.0,
scipy 1.17.1, rasterio 1.4.4; Node 22 with Playwright 1.63 and Chromium 1243 (SwiftShader WebGL); 4 CPU cores.

```bash
pip install -r requirements.txt
# 1. upstream sample and derived data (needs the team's Jasper_Project_Package)
JASPER_PACKAGE=/path/to/Jasper_Project_Package python -m upstream.build /tmp/jasper_upstream_v2
python -m upstream.source_sample check            # offline
# 2. processed experiment (about 20 minutes on 4 cores)
python -m pipeline.run
python -m pytest -q                                # 58 data and unit tests
# 3. candidate website
python tests/site/serve_gzip.py 8000 &
node tests/site/checks.mjs http://localhost:8000/ tests/check-output
node tests/site/legacy62.mjs http://localhost:8000/   # the cross-layer card, step by step
# reference freeze
git worktree add ../ref 8cf26f2 && (cd ../ref && JASPER_OUT=/tmp/refout python -m pipeline.run)
python -m release.freeze_reference ../ref /tmp/refout
```

## Ticket 1: reference frozen and reproduced (E)

- Files: `release/freeze_reference.py`, `release/reference-8cf26f2.json`, `release/reference-8cf26f2-folds.csv`,
  `release/evidence/legacy62_reference_8cf26f2.txt`; experiment names in `pipeline/config.py → EXPERIMENTS`
  (RETRO-J24, ASOF-J24, TRANSFER-C22, FORECAST-BACKTEST) and on each score in `report.json`.
- Clean rebuild of 8cf26f2: all 12 served files byte-identical. Baseline recomputed from the packs: 27,456 labelled
  cells, 6,865 slow, 91 merged blocks, AUC 0.90804, Brier 0.10405, ratio R² 0.66908; ASOF-J24 0.8943; Chetamon
  stage-matched 0.6752. Fold membership is stored by stable `cell_id`.
- Live card defect reproduced locally at legacy array index 62 (stable `cell_id` 88): Risk 52% → drier 68% →
  Forecast still 68% with no qualifier and a baseline explanation.
- Distinguishing changes: `tests/test_manifest_schema.py` compares layout (arrays, dtypes, scales, offsets,
  nodata, feature order); with `JASPER_COMPARE_TO=/tmp/refout` it lists the packs whose layout changed
  (explain, priority, scenarios) separately from packs whose bytes changed.

## Ticket 2: heat load fold (E, then S downstream)

- Files: `upstream/heat_load.py`, `data/derived/v2/{jasper,chetamon}_heat_load_cells.csv`, `pipeline/load.py`.
- Defect: package uses McCune & Keon (2002) **Equation 1** coefficients (comment says Eq. 3) with fold
  `180 − |aspect − 225|`, which gives −45° for a 0° aspect and a jump across north.
- Correction: same Eq. 1 coefficients and latitudes, fold `|((aspect − 45 + 180) mod 360) − 180|`, flat rule
  before direction terms. Legacy formula rebuilds the package raster to 2.4e-7.
- Affected: 192,454 Jasper 30 m pixels and 61,209 Chetamon pixels change by > 0.001; 3,117 of 27,465 Jasper forest
  cells and 391 of 4,806 Chetamon cells change by > 0.01 (max 0.122 and 0.095).
- Downstream: standardized OLS heat-load coefficient on the 2026 ratio −0.0278 → −0.0270 (95% block interval
  −0.040 to −0.013), still negative under moisture adjustment (−0.0291), severity fixed effects (−0.0267) and
  without pre-fire-declining cells (−0.0285). Heat-load mean |SHAP| 0.0155 → 0.0149.
- Tests: `tests/test_corrections.py` (0°/90° → 45°, 45° → 0°, 225° → 180°, 359° ≈ 1°, flat rule, legacy rebuild
  on a terrain fixture, 3,117-cell anchor).
- Limitation: the author's errata page was unreachable from the build machine; the citation wording needs checking.
  Equation 3 not evaluated (a separate, named change if the team wants it).

## Ticket 3: Chetamon initial cohort and seed predictor (E + S)

- Files: `upstream/chetamon_initial.py`, `data/derived/v2/chetamon_100m_cells_v2.csv`, `pipeline/cohorts.py`,
  `pipeline/transfer.py`, `pipeline/forecast.py`.
- Seed distance now has two named fields with traced parents (initial dNBR 2022 vs extended dNBR 2022→2023);
  burn mask (`eligible_at_issue`: forest, ≥ 20/25 pre-fire pixels, initial dNBR > 100) applied before rows are
  chosen; `outcome_available_2024` kept separate; one cohort builder for transfer and forecast.
- Population: 3,922 eligible at issue, 3,917 with a 2024 outcome (5 missing, counted). Old forecast cohort 3,980
  had 68 cells outside the initial burn criterion and omitted 5 that qualified. Seed distance changes in 3,179 of
  the 3,917 transfer cells (3,184 of 3,922 eligible). 393 transfer cells (394 eligible) have < 20/25 valid initial
  NDVI pixels, the same cells for NBR.

| TRANSFER-C22 row | cells | AUC | Brier (constant) | precision, top 25% | ratio R² |
|---|---|---|---|---|---|
| A released (extended seed, legacy heat load) | 3,917 | 0.6752 | 0.3020 (0.1877) | 0.415 | −0.002 |
| B same rows, seed only corrected (same Jasper fit) | 3,917 | 0.6938 | 0.2828 | 0.427 | 0.014 |
| C initial cohort, initial seed, corrected heat load | 3,917 | 0.6994 | 0.2811 | 0.440 | 0.015 |
| D C + ≥ 20/25 valid initial NDVI and NBR | 3,524 | 0.7054 | 0.2798 | 0.446 | 0.005 |

- Published transfer AUC 0.6752 → **0.6994** (row C). Still weak: the model flags 64% of Chetamon at Jasper's cutoff
  and its Brier score stays worse than a constant guess.
- Limitation: Chetamon now influences development (it was inspected in two audits), so it is not an untouched test fire.

## Ticket 4: what-ifs and the live card (E)

- Files: `pipeline/scenarios.py`, `pipeline/features.py`, `pipeline/models.py`, `site/js/app.js`, `tests/site/checks.mjs`,
  `tests/site/legacy62.mjs`.
- Baseline and what-if now come from the same cross-validation fold model: baseline equals the map exactly
  (max difference 0), 0 probabilities outside [0, 1] before clipping (legacy hybrid: 361 drier, 1,064 wetter).
  Seed shifts recompute `mean(max(0, neighbour + shift))`: at −200 m the 600 m mean differs from the old clipped mean
  in 25,079 cells (audit: 25,084 on its own neighbour definition). Zero shift reproduces the stored features exactly.
- ±1 SD = 11.68 mm (legacy 11.7 mm kept as reference). Training range −57.4 to +3.4 mm; 50.8% of drier values are
  clipped to it. New: 30.9% (drier) and 11.3% (wetter) of cells fall outside the range seen in their own 200 m
  elevation band; the card says so for those cells.
- Card: a what-if exists only on the Risk layer. Leaving Risk ends the what-if: the card, flag, legend, picker,
  explanation and address all return to the baseline, and coming back to Risk starts from it. Within a what-if the
  explanation is labelled as the baseline's. Candidate at index 62: Risk 38% → drier 57% (qualified) → Forecast 38%
  (no qualifier) → Risk 38% (`release/evidence/legacy62_candidate.txt`).
- Mean what-if effects: drier +3.3 points (28.2% flagged), wetter −3.2 points (21.2% flagged).
- Tests: brute-force neighbour means for interior, boundary and sampled cells at −200/−100/0/+100 m; browser
  sequence Risk → drier → Forecast → Risk for index 62 and a second cell, with 700 ms delayed packs and rapid
  switching, and a deep-link reload.
- Note on index 62: its baseline moved 52% → 38% although its own heat load did not change. Refitting the
  boosting models after the heat-load correction moved individual probabilities (median 0.9 points; 1,010 cells by
  more than 10 points; 692 cells changed flag) while the overall scores barely moved. Single-cell probabilities
  are less stable than the headline scores suggest.

## Ticket 5: biodiversity and field visits (S + W)

- Files: `upstream/biodiversity.py`, `data/derived/v2/inat_postfire_research_cells.csv`, `pipeline/biodiversity.py`,
  `site/js/app.js` (About, field-visit panel, exports).
- Join: research grade, not obscured, accuracy ≤ 100 m, post-fire: 930 records, 311 labelled cells, 45 blocks,
  207 observers, 160 taxa. GBIF: 9,206 of 9,310 records are iNaturalist copies (728 of the 930 kept records are
  among them), so GBIF is not pooled. Licences: 471 CC BY-NC, 174 all rights reserved, 153 CC BY, 123 CC0,
  9 CC BY-NC-ND, 1 CC BY-SA (only aggregates are published).
- Introduced flag: 31/204 (15.2%) of records in slow cells vs 66/726 (9.1%) elsewhere; record-level p = 0.017 (treats
  records as independent). Difference interval: blocks −1.5 to +12.9 points, observers +0.5 to +12.2, cells −1.0 to
  +14.4. Recorded cells sit a median 70 m from a road or trail vs 904 m for the rest; one observer has 107 records.
  Tree-taxon records: 5/204 vs 32/726, block interval −5.1 to +2.3.
- Wording: legend "Replanting priority" → "Field-visit ranking"; access described as a travel proxy; About answers
  question 5 with units, the interval, effort bias and what the records cannot show.
- Exports: `cell_id` (stable), CRS, release, retrospective status, weights, spacing, requested and actual selected
  count, component values; GeoJSON carries the same metadata.
- Limitation: no local invasive-species list or plot data; claims about recruitment or treatment remain unsupported.
  Export geometry is still the cell centre point, not a patch.

## Ticket 6: reproducibility (E)

- Notebook default `REF` is the immutable SHA 8cf26f2; it stops if the checkout resolves elsewhere and if any rebuilt
  file's layout or bytes differ.
- `experiments/gbm_tuning.py` and `feature_tests.py` now build gradient boosting from `pipeline/models.py`
  (classifier 500 iterations, regressor 600); the old tuning default used 600 for both. RF variants there are
  labelled as declared experiment configurations. The experiments were not re-run here.
- Tests that required every benchmark to beat chance now check inputs (`0 ≤ AUC ≤ 1`, features are model inputs).
- Source sample: `upstream/source_sample.py` with fixtures for cell 3483 (2024) and 12504 (2026). Acquisition-time
  precedence reproduces the package pixels to 6e-8; filename precedence gives NBR +0.005686 vs −0.003799 for 12504.
- Ran: 58 Python tests pass (1 skipped: the cross-build layout comparison, which needs `JASPER_COMPARE_TO`);
  `tests/site/checks.mjs` in Chromium on every screen, light and dark, laptop and phone: axe serious/critical 0,
  console errors 0, all behaviour checks including the new cross-layer and export checks pass. External link
  checks were skipped (`--no-links`). Not done: comparison of deployed bytes (no
  deployment authorised); Firefox/WebKit not installed.

## Ticket 7: dated replay (not built; limitation recorded)

- `report.json → dated_replay`: 22 forest cells pass the 2023/24 image rule but were dropped by the 2025–26 rule;
  156 labelled cells lie within 300 m and 507 within 600 m of one.
- Missing inputs: a fire perimeter as archived in fall 2024, a mature training fire observable by then, and an
  untouched test fire chosen by the team. RETRO-J24 ships as a retrospective benchmark.

## Ticket 8: harder geography and outcome (S)

| Comparison (same 27,456 cells, 91 blocks) | AUC | AP | Brier | cal. slope | precision / recall at 25% |
|---|---|---|---|---|---|
| RETRO-J24 block CV | 0.9086 (0.893–0.922) | 0.770 | 0.1038 | 0.92 | 0.699 / 0.699 |
| ASOF-J24 block CV | 0.8948 | 0.744 | 0.1107 | 0.88 | 0.680 / 0.680 |
| No-model rule, published ranking | 0.7266 | | | | |
| No-model rule, ranked within class | 0.7323 | 0.483 | 0.2464 | 0.50 | 0.501 / 0.501 |
| Northing holdouts, 5 strips, 1 km gap, main | 0.8351 (strips 0.81–0.93) | | | | |
| Northing holdouts, ASOF-J24 | 0.8277 (audit restricted: 0.825) | | | | |
| Buffered 600 m / 1 km | 0.8869 / 0.8725 | | | | |

- Absolute 2026 NBR target changes 17.7% of labels; the released model scores 0.7345 on it, a retrained model 0.889.
- Not done: valley holdouts, residual spatial correlation, nested tuning, paired block uncertainty for every row.

## Ticket 9: terrain explanation (S, partial)

- Heat-load coefficients above (ticket 2). North minus south median 2026 ratio +0.070 with north slopes starting
  0.034 NDVI greener before the fire. Not done: matched north/south pairs, placebo years, image-window tests,
  RBR/Landsat check, pre-fire-only controls.

## Ticket 10: forecast benchmarks (S)

Rolling-origin, calendar-clean; MAE in NDVI (model / typical-stage-gain / persistence), 10–90 coverage.

| Fire, origin (use) | target | model | stage gain | persistence | coverage |
|---|---|---|---|---|---|
| Jasper fall 2025 (within) | 2026 | 0.0426 | 0.0505 | 0.0603 | 67% |
| Jasper fall 2024 (new fire) | 2025 | 0.0913 | 0.0927 | 0.1778 | 63% |
| Jasper fall 2024 (new fire) | 2026 | 0.0776 | **0.0762** | 0.2131 | 84% |
| Chetamon fall 2023 (within) | 2024 / 2025 / 2026 | 0.048 / 0.065 / 0.082 | 0.075 / 0.146 / 0.225 | 0.061 / 0.108 / 0.150 | 92 / 98 / 98% |
| Chetamon fall 2024 (within) | 2025 / 2026 | 0.030 / 0.036 | 0.035 / 0.047 | 0.055 / 0.093 | 86 / 97% |

- Legacy fall-2024 Jasper replay (audit): stage gain 0.0938 / 0.0773 vs forest 0.0963 / 0.0794. The simple rule still
  wins two years ahead for a new fire. Training-site medians now come from the training rows at each origin.
- Jasper 2027 and 2028 are supported by Chetamon stage-3/4 tests; 2029 and 2030 are extrapolations and are labelled
  so on the legend and in Methods. Not done: saturating-curve baseline; uncertainty display on the cell chart.

## Ticket 11: eight-visit survey replay (not started)

Needs team decisions first: endpoint, patch unit, survey objective and an untouched test fire.

## Ticket 12 provenance gaps kept

The first audit PDF does not individually identify F19, F26, F27 or F28, nor enumerate its 14 high-priority items;
this ledger does not reconstruct them.
