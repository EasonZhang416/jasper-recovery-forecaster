# Manuscript follow-up analyses (10 Dec 2026)

Made by `experiments/followups.py` on top of release candidate `rc3-candidate` (data v3). Nothing here changes a
shipped number: the site, `report.json` and every existing claim are untouched. Seven new entries were added to the
claim register (`release/claims.py`), each marked exploratory.

**Status.** Everything except section 1 is exploratory and retrospective: it uses Jasper 2024 (and Chetamon 2022
for the transfer test), which are both development fires, and no analysis was pre-registered. Report these as
sensitivity analyses, not confirmatory tests.

**Reproduce.** Python 3.13 with `requirements.txt` (the canonical environment in `release/tolerances.json`), from
the repository root. Times are wall clock on 4 cores.

```sh
pip install -r requirements.txt matplotlib
python -m experiments.followups confirm        # 75 s   -> confirm.json, oof_predictions.csv.gz (exit 1 if any number differs)
python -m experiments.followups early_warning  # 7 min  -> early_warning.json, figures/early_warning_auc.png
python -m experiments.followups lagmap         # 10 s   -> lagmap.json, lag_risk_cells.csv, figures/lag_risk_map.png
python -m experiments.followups q2_robust      # 10 s   -> q2_robust.json, figures/q2_spec_curve.png
python -m experiments.followups seed           # 20 s   -> seed_distance.json, figures/seed_distance.png
python -m experiments.followups transfer_std   # 2 min  -> transfer_std.json
python -m experiments.followups shap_heat      # 2 min  -> shap_heat.json, shap_heat_cells.csv.gz, figures/shap_heat_load.png
python -m experiments.followups all            # everything, about 12 min
python -m release.claims check                 # the register still agrees with every artifact
```

Colab: `notebooks/manuscript_followups.ipynb` clones a chosen commit, installs the pinned versions and runs the same
commands (`RUN_HEAVY = True` reruns everything; otherwise it shows these committed results).

## 1. Q2, Q3, Q4 and transfer: confirmed

No team Colab notebook for Q2–Q4 was found in the repository or the project files (the two notebooks in the data
package are Earth Engine notebooks), so `notebooks/manuscript_followups.ipynb` is new. It recomputes every number from
`data/raw` and `data/derived` and compares it with the register to 5e-5.

| Question | Claim | Rerun | Register | Match |
|---|---|---|---|---|
| Q4 | RETRO-J24-AUC | 0.9086 (0.8932–0.9224) | 0.9086 (0.8932–0.9224) | yes |
| Q4 | ASOF-J24-AUC (fall-2024 inputs) | 0.8948 (0.8771–0.9111) | 0.8948 (0.8771–0.9111) | yes |
| Q2 | HEAT-OLS-J24 (per SD) | −0.0270 (−0.0404 to −0.0133) | same | yes |
| Q2 | HEAT-OLS-J24-CLEAROBS | −0.0160 (−0.0308 to +0.00004) | same | yes |
| Q2 | ASPECT-MATCH-J24 | +0.0457 (+0.0127 to +0.0773) | same | yes |
| Q2 | ASPECT-MATCH-J24-CLEAROBS | +0.0664 (+0.0364 to +0.0939) | same | yes |
| Q3 | heat load with the 2025 moisture control (challengers.json) | −0.0291 | −0.0291 | yes |
| Transfer | TRANSFER-C22-AUC | 0.6994 (0.6309–0.7506) | 0.6994 (0.6309–0.7506) | yes |

All eight match exactly. Q3 has no registered claim. The rerun gives the summer-2025 CMI anomaly a coefficient of
+0.087 per SD (0.056 to 0.118) on the 2026 NBR ratio, ΔAIC −1,721, R² +0.049. The 8 Dec value was +0.0868
(0.0554 to 0.1183), which used the old heat load, so the moisture result survives the heat-load correction.
Daymet 2025 was released in 2026, so this association is retrospective.

## 2. One more summer (2025 NBR and CMI): large gain, mostly persistence

Same 27,456 cells, the same 10 spatial folds and 1,000 block draws. **Issue time is part of each row.** The fall-2024-inputs
model is ASOF-J24. Any row with 2025 inputs can only be issued after summer 2025, so it warns one summer ahead of
the 2026 outcome instead of two.

| Row | Issued | AUC (95% block interval) | minus ASOF-J24 | Precision in top 25% |
|---|---|---|---|---|
| ASOF-J24, fall-2024 inputs | fall 2024 | 0.895 (0.877–0.911) | | 0.680 |
| + 2025 CMI anomaly | fall 2025 | 0.900 (0.884–0.914) | +0.005 (+0.002 to +0.009) | 0.685 |
| No model: 2025 NBR ratio alone | fall 2025 | 0.942 (0.930–0.953) | +0.047 | 0.777 |
| + 2025 NBR | fall 2025 | 0.972 (0.967–0.977) | +0.078 | 0.841 |
| **+ 2025 NBR and CMI (UPDATE-F25-AUC)** | fall 2025 | **0.973 (0.968–0.977)** | **+0.078 (+0.065 to +0.092)** | 0.840 |
| + 2025 NBR, NDVI and CMI | fall 2025 | 0.978 (0.973–0.982) | +0.083 | 0.856 |

Reading:
- 2025 CMI alone adds almost nothing (+0.005). 2025 NBR adds a lot.
- Most of that gain is persistence. The no-model rule "flag the lowest 2025 recovery ratios" reaches 0.942. The
  model with 2025 NBR and CMI beats it by +0.031 (+0.024 to +0.039), which is a real but smaller gain.
- The label uses NBR 2026 measured from the same 2023 and 2024 baseline, so a 2025 NBR value one year closer to the
  outcome is partly the answer already. Earlier scoring (fall 2024) and better accuracy (fall 2025) trade off.
- A real fall-2025 issue could not use Daymet 2025 (released 2026). It would need a near-real-time source such as
  ERA5-Land, and the CMI gain is small enough that leaving it out costs little (0.972 without it).

## 3. Lag-risk map

`figures/lag_risk_map.png`: (A) RETRO-J24 out-of-fold probability, (B) ASOF-J24 out-of-fold probability,
(C) panel A's flags (top 25%, cutoff 0.390) against the 2026 label: 4,800 flagged and lagged, 2,064 flagged but
recovered, 2,065 lagged but not flagged, 18,527 correctly not flagged. The two models flag the same cells 93.7% of
the time. Per-cell values are in `lag_risk_cells.csv` (cell id, UTM 11N centre, probabilities, flags, agreement
class). Each cell is predicted by a model that never saw its 2 km block. The map is a retrospective reconstruction,
not an issued warning.

## 4. Q2 robustness: the heat-load sign holds, the size depends on spatial and clear-view controls

31 specifications (`q2_robust.json`, `figures/q2_spec_curve.png`), each with 1,000 block draws. All 31 are negative
(higher heat load, lower recovery ratio). In 26 of them the interval excludes zero, and in none is it positive. The median is
−0.027 per SD (registered −0.0270).

| Change from the registered model | Coefficient per SD (95%) |
|---|---|
| Registered (HEAT-OLS-J24) | −0.0270 (−0.0415 to −0.0116) |
| + clear views 2023–2024 (registered sensitivity) | −0.0160 (−0.0320 to +0.0003) |
| Within 2 km blocks (HEAT-OLS-J24-BLOCKFE) | −0.0178 (−0.0335 to −0.0019) |
| Within blocks + clear views | −0.0116 (−0.0272 to +0.0043) |
| Outcome: NBR gain 2024–2026 (no ratio) | −0.0195 (−0.0309 to −0.0081) |
| Outcome: NDVI recovery ratio | −0.0347 (−0.0472 to −0.0213) |
| Outcome: control-adjusted NDVI deficit (sign flipped) | −0.0113 (−0.0190 to −0.0035) |
| Outcome: NBR ratio after one summer (2025) | −0.0051 (−0.0200 to +0.0096) |
| Pre-fire NDVI trend ≥ 0 only | −0.0149 (−0.0338 to +0.0032) |
| Moderate severity only (1,674 cells) | −0.0334 (−0.0930 to +0.0317) |
| Bootstrap over 8 km blocks | −0.0270 (−0.0424 to −0.0053) |
| 91 block means (no within-block information) | −0.0247 (−0.0486 to −0.0017) |
| Package heat load (archived) | −0.0278 (−0.0421 to −0.0125) |

Five intervals cross zero: the two clear-view rows above, the one-summer outcome, the non-declining subset and the
small moderate class. Larger bootstrap blocks (4 km, 8 km) widen the interval a little but keep it below zero. The
safe manuscript wording is: the heat-load coefficient was negative across outcomes, samples and spatial scales, but about half
of the effect overlaps with satellite clear-view counts and with location within the fire, so its size is uncertain.
The "NBR drop ≥ 0.1" row equals the main row because no labelled cell with pine share has a smaller drop.

## 5. Seed-distance sign: farther cells "recovered better" because they started darker

The Q2 model gives log seed distance +0.079 per SD (0.063 to 0.093) on the 2026 NBR ratio (SEED-OLS-J24). Far cells
regained more of their NBR drop, the opposite of the seed-limitation hypothesis. What the checks show
(`seed_distance.json`, `figures/seed_distance.png`):

| Outcome or control | log seed distance, per SD (95%) |
|---|---|
| NBR ratio 2026 (registered model) | +0.079 (+0.063 to +0.093) |
| + clear views and 2025 moisture | +0.064 (+0.049 to +0.077) |
| Within 2 km blocks | +0.054 (+0.039 to +0.067) |
| Within dNBR deciles | +0.074 (+0.056 to +0.089) |
| NBR ratio, controlling NBR before and just after | +0.036 (+0.021 to +0.049) |
| NBR gain 2024–2026 | +0.047 (+0.037 to +0.055) |
| NBR 2026 level, controlling NBR 2024 | +0.021 (+0.012 to +0.028) |
| **Control-adjusted NDVI deficit 2026 (SEED-OLS-J24-ADJDEFICIT)** | **−0.001 (−0.008 to +0.005)** |

1. **Starting point.** Seed distance tracks how dark a cell was just after the fire (Spearman −0.48 with NBR 2024,
   +0.63 with the share of badly burned neighbours). Panel C of the figure shows that near and far cells end up at
   about the same NBR in 2026, but far cells fell further in 2024. They had more to regain, so the ratio and the gain
   favour them. Controlling the post-fire NBR halves the coefficient.
2. **Against pre-fire and unburned forest**, the control-adjusted NDVI deficit in 2026 shows no seed-distance
   difference at all. Far cells are not greener relative to where they started.
3. **Not serotiny.** The far-minus-near difference is the same in the low, middle and high pine-share thirds
   (+0.035, +0.043, +0.036 per SD within dNBR deciles), so on-site pine cones do not explain the sign.
4. **Some delayed decline near edges.** In the high class, 2.8% of near cells lost more NBR from 2024 to 2025,
   against 0.2% of far cells (extreme: 0.5% against 0.0%). This fits scorched edge trees dying a year late, but it
   affects too few cells to drive the result.
5. **Too early for seedlings.** Two summers after the fire, Sentinel-2 NBR mostly records herbs, shrubs and the loss
   of char, not conifer seedlings. Seed limitation should show up later or in plot counts, which we don't have.

Suggested wording: "Distance to surviving forest was associated with larger spectral gains, but this reflects darker
post-fire starting points; it showed no association with the control-adjusted NDVI deficit, so our data cannot test
seed limitation two summers after the fire."

## 6. Transfer with severity standardized within each fire: no gain in ranking; calibration improves without labels

Jasper fit on its 10 transfer factors, scored zero-shot on 3,917 Chetamon cells (18 blocks). The Chetamon labels and
cohort are unchanged. Standardizing uses each fire's own mean and SD (or rank) over its scored cells. That needs
Chetamon's predictor values but no Chetamon labels, so it is available at issue time.

| Variant | Chetamon AUC (95%) | minus registered (95%) | Flagged at Jasper cutoff | Brier |
|---|---|---|---|---|
| Registered TRANSFER-C22: raw dNBR | 0.699 (0.631–0.751) | | 65.1% | 0.281 |
| **dNBR z-score within each fire (TRANSFER-C22-SEVZ-AUC)** | **0.687 (0.616–0.739)** | **−0.012 (−0.019 to −0.008)** | 65.1% | 0.282 |
| dNBR percentile within each fire | 0.688 (0.616–0.739) | −0.012 (−0.019 to −0.006) | 66.5% | 0.287 |
| dNBR and NDVI just after, z-scored | 0.705 (0.634–0.758) | +0.005 (−0.013 to +0.031) | 56.1% | 0.241 |
| dNBR, NDVI before and after, z-scored | 0.701 (0.604–0.768) | +0.002 (−0.041 to +0.041) | 33.1% | 0.186 |
| All 10 factors z-scored | 0.699 (0.607–0.768) | −0.000 (−0.057 to +0.046) | 24.3% | 0.181 |

The severity distributions already agree (Jasper mean dNBR 704, SD 179; Chetamon 675, SD 199), so rescaling dNBR moves
little, and the AUC drops slightly. The negative result holds: severity scaling does not explain the weak transfer.
Standardizing every factor fixes most of the calibration, though: the share flagged falls from 65% to 24% (target 25%)
and the Brier score from 0.281 to 0.181, close to the labelled-data recalibration ADAPT-C22 (0.172), but without
using any Chetamon labels. Within Jasper these transforms are affine, so the Jasper CV AUC is unchanged (0.859).
Only the six rows above were run. The all-factor variant was not pre-declared, so treat it as a lead to test on a
third fire.

## 7. SHAP dependence for heat load

`figures/shap_heat_load.png` and `shap_heat.json`. Out-of-fold TreeSHAP from the main 43-factor models, with each
cell explained by the fold model that did not see its block.

- **Risk model (log-odds of lagging).** Heat load pushes risk down on cool slopes (below about 0.5, about −0.48
  log-odds in the lowest bin). It crosses zero near 0.55 and levels off at +0.1 to +0.2 above 0.6. The effect is a
  threshold, not a straight line, and the cool-slope side carries most of it. Mean |SHAP| is 0.17 log-odds.
- **Recovery-ratio model.** The curve is U-shaped: about +0.02 on the coolest slopes, −0.005 to −0.007 between 0.6
  and 0.8, and back up to about +0.014 on the hottest (steep, south-facing). Mean |SHAP| is 0.007 ratio units, small
  next to the OLS −0.027 per SD, because the boosted model also has clear-view counts, neighbourhood and moisture
  terms that share the signal.
- Clear-view counts in 2024 hardly track heat load across cells (Spearman −0.04), so the colours show no gradient.
  Clear views reduce the OLS coefficient through their own association with recovery, not because they stand in for
  heat load.

SHAP describes how the fitted model uses heat load given the other 42 factors. It is not a causal effect.

## Files

| File | Contents |
|---|---|
| `confirm.json` | Section 1 table, Q3 coefficient, environment |
| `oof_predictions.csv.gz` | RETRO-J24 and ASOF-J24 out-of-fold probabilities per cell (used by the map) |
| `early_warning.json` | Section 2, with paired block-bootstrap differences against ASOF-J24 and persistence |
| `lagmap.json`, `lag_risk_cells.csv` | Section 3 |
| `q2_robust.json` | Section 4, all 32 rows (31 heat-load specifications plus northness) |
| `seed_distance.json` | Section 5, OLS rows, correlations, profiles by severity and distance |
| `transfer_std.json` | Section 6 |
| `shap_heat.json`, `shap_heat_cells.csv.gz` | Section 7, the 20-bin curves and per-cell SHAP values |
| `figures/*.png` | Manuscript figures (200 dpi, light) |
