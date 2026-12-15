# B · Independent research record
14 December 2026 · Internal, AI-assisted exploration · See [reproduction guide](REPRODUCE.md) for exact commands, source versions and output names.

## The claim worth defending

Among comparable burned forest cells in Jasper, north-facing members of matched pairs regained a larger fraction of their initial spectral loss. This pattern appears in a second sensor. It is strongest where there are many matches. Equal geographic weighting weakens it, some pre-fire differences persist and a control-adjusted greenness endpoint is less convincing. **Geography changes what “typical” means.** This is a better research question than how to push a within-fire AUC higher.

All results below are development evidence. Intervals condition on the observed fires, fixed score functions or selected pairs. They do not capture between-fire variation, all preprocessing choices or specification search. Data collected here include new Jasper satellite crops. No new-fire outcome was queried.

## 1 · Reproduction and populations

- Main `eecbe11`, v3, forest analysis table from the original package, corrected v2 heat cells and Chetamon initial cohort. The map has 27,465 Jasper forest cells, 27,456 labels and 27,448 complete rows in the core ecological regression. Chetamon has 3,922 initial rows and 3,917 scored rows in 18 merged blocks, including 981 positives. The Jasper folds cover 91 blocks. One hectare per 100 m square is nominal grid area.
- Re-executed the eight comparisons in PR #4’s confirm function, its specification analysis and seed analysis. Separately reconstructed the two paired comparisons, transfer fits and several continuous targets. Pooled score AUC .90857, block-fold range .87695–.93684. Arithmetic .7266, 1 km buffer .8725 and separated strips .8351. The last three are release benchmarks checked against the production build. A buffer reduces near-neighbour help but cannot create an independent fire.
- The 43-feature model is a reconstruction using retrospective features and cohort selection. Restricting inputs gives .89484, still conditional on the later perimeter and clear-view screen. The first-summer update .9785 observes part of recovery. A genuine operational claim needs a frozen universe selected before the outcomes, historical release evidence and a model trained on targets mature by issue. Outcome-adaptive feature selection across previous runs also limits inference from reusing the folds.

## 2 · A second satellite and a harder pairing test

**Reproduction.** The original nearest-available, no-reuse matcher restricts by merged block and severity, with calipers .05 pre-fire NDVI, 100 m elevation, 5° slope and 75 dNBR units on the ×1000 scale. Its 1,044 pairs give +.04569. The 2019–22 change in NDVI differs by +.00430 [−.00043, .00835]. Matching 2024 clear-view counts gives 708 pairs, +.06642, but the *same 708 pairs* have a pre-fire contrast of **+.00723 [.00347, .01079]**. Do not borrow the weaker placebo from 1,044 pairs. These are differences in NDVI units, not amounts to subtract from a recovery ratio.

**New matching.** In `pairs.py`, each block × severity stratum solves a rectangular assignment. Forbidden edges cost more than leaving a row unmatched, and one unmatched row costs more than the sum of all admissible distances. This maximizes pair count then minimizes Euclidean caliper-scaled distance. The 2024 clear-view version yields 767 pairs and +.07030 [.03807, .09755]. Matching also on pre-fire NBR and mean 2019–23 NBR within .05 and NDVI trend within .01/year leaves 542 pairs. Matching instead on NBR, pine share within .15 and age within 20 years leaves 343 and +.0765 [.0292, .1275]. Requiring clear counts across 2023, 2024 and 2026 plus pre NBR leaves just 71, +.0393 [.0042, .0694]. The latter is measurement sensitivity with outcome-year selection.

**Independent imagery.** I fetched the surface-reflectance bands and QA for six [USGS Landsat Collection 2 Level 2](https://www.usgs.gov/landsat-missions/landsat-collection-2-surface-reflectance) acquisitions via [Planetary Computer](https://planetarycomputer.microsoft.com/dataset/landsat-c2-l2). Path 045 row 023, 2 and 10 Sep 2023, 19 Aug and 4 Sep 2024, 25 Aug and 18 Sep 2026. Directly processed the 30 m red, NIR and SWIR2 bands. Multiply by .0000275 and subtract .2. Reject [QA_PIXEL](https://www.usgs.gov/landsat-missions/landsat-collection-2-quality-assessment-bands) bits 0–5, any nonzero QA_RADSAT and reflectances outside (0,1). Use at least 6 valid pixels of the 3×3 window around each cell centre. This approximates a 90 m footprint with pixel-centre offsets, not exact 100 m area integration. Compute mean pixel normalized differences for each scene then equal-weight available dates. Per-scene masks are shared across indices. The stored 30 crops and reduced scene metadata allow a network-free replay. These are processed L2 observations, not raw detector data.

NBR is (NIR − SWIR2)/(NIR + SWIR2). Recovery is (2026 − 2024)/(2023 − 2024). Landsat requires an initial drop above .10. Corresponding Landsat/Sentinel cell NBR correlations are .984, .960 and .987, with mean Landsat excess .0467, .0087 and .0228. Correlation alone hides those offsets. Usable cell counts are 27,456, 27,434 and 27,456. Native Sentinel input is the supplied seasonal composite. I did not reprocess the entire Sentinel archive from raw scenes.

| Matched population | Pairs / blocks | Sentinel-2 | Landsat | Landsat with equal block weights |
|---|---:|---:|---:|---:|
| Sentinel + pre-fire history | 542 / 58 | +.0706 | +.0562 [.0242, .0882] | +.0161 [−.0101, .0394] |
| Landsat spectral inputs and severity | 894 / 66 | +.0741 | +.0586 [.0267, .0899] | +.0158 [−.0099, .0396] |
| Both sensors | 484 / 55 | +.0807 | +.0660 [.0343, .0978] | +.0210 [−.0088, .0480] |
| Both + prior change and baseline | 189 / 42 | +.0764 | +.0613 [.0189, .1064] | +.0156 [−.0236, .0556] |
| Both + starting NBR within .025 | 246 / 47 | +.0929 | +.0764 [.0353, .1170] | +.0404 [.0087, .0684] |

Each estimate averages N minus S. Each interval resamples merged blocks 2,000 times with replacement, seed 42. Pair weighting divides the resampled sum by resampled pair count. Equal-block weighting averages block means. It represents blocks with matches, not all park area. The Landsat rematch recomputes severity and optical matches on Landsat measurements, retaining the original Sentinel-derived frame, aspect, elevation and blocks. The dual designs retain Sentinel severity, require Landsat dNBR agreement within 75 and both sensors’ pre-fire NBR/NDVI within .05. The balanced design adds .01 pre-change and .05 pre-NBR history calipers. Its placebo +.00026 is engineered balance, never independent proof. These designs overlap. No multiple-testing claim.

**What survived.** Across all eight single-date triplets on the history design, means span +.0461 to +.0697 with 520–538 complete pairs. Sentinel’s history contrast stays +.0534 to +.0742 removing any one block. Its equal-block result is +.0271 [.0009, .0508]. The upper and lower halves, split by median Jasper northing of cells and classified by the north member, yield +.1070 versus +.0262, with the latter interval crossing zero. Only 14 pairs have average slope ≥20°. Both-pine-majority pairs give +.0781 (66), both at or below half +.0600 (252). These exploratory splits do not demonstrate species interactions. “Other” mixes types. With the longer NBR baseline the mean is +.0619. Absolute future NBR differs by +.0498 Sentinel and +.0547 Landsat. The sign-reversed control-adjusted NDVI deficit differs by just +.0114 [−.0082, .0314]. The history placebo is +.00712 [.00434, .00955].

**A failed correction.** `landsat.py` computes incidence from sun angles and 30 m local slope/aspect. Excluding cosine ≤.2 leaves +.0563. A trial SCS+C style factor (cos slope × cos zenith + C)/(cos incidence + C), C = intercept/slope of scene reflectance against incidence, gives +.1515. Several regressions lacked a positive C so bands received unequal correction. Initial N–S drop imbalance balloons from .0250 to .1289 versus Sentinel .0048. Reject this mixed correction. The independent signal is credible as a spectral contrast. Terrain shading, phenology, differing initial damage and stand history still compete with a moisture explanation. Use the [viewer](Slope-Lab.html) to inspect reversals. See `sensor_agreement.csv`, `illumination.csv`, `rematch.csv`, `pairs.csv` and `influence.csv`.

## 3 · Heat and seed mechanisms

The code implements McCune & Keon **Equation 1**, with folded heat aspect A = |180 − |aspect − 225||, L latitude, S slope, trigonometric inputs in radians. Log index = −1.467 + 1.582 cos L cos S − 1.5 cos A sin S sin L − .262 sin L sin S + .607 sin A sin S. The project uses a flat-slope exception. Independent evaluation at 360 azimuths × 5 non-flat slopes matches within 4.45×10⁻¹⁶. Cite the [original paper, table on page 605](https://sites.science.oregonstate.edu/~mccuneb/JVSreprint13.603-606.pdf#page=3) and [correction](https://sites.science.oregonstate.edu/~mccuneb/McCune2007JVS-HeatLoad.pdf). Change the PDF Eq. 3 reference, preserve the actual calculation.

PR #4 counts 31 negatives, 26 excluding zero in marginal intervals. The file has 32 rows including northness. Drop the invalid legacy fold too and there are 30 estimates, 25 excluding zero and 27 distinct point values at ten decimals. Several rows share estimates, others change the response and its units. A median across these coefficients has no single ecological unit. Core coefficient per SD −.02695 [−.04155, −.01156], with clear views −.01602 [−.03198, .00033], with block effects and clear views −.0116 [−.02723, .00427]. Consistency of direction supports investigation, not 31 independent confirmations.

**Seed-distance decomposition.** Fit identical OLS designs on 27,448 rows with standardized log(1+distance), heat, pre NDVI, dNBR, elevation, slope, wetness and pine. Use block-clustered sandwich errors. Let G = future NBR − post, D = pre − post. For identical regressors, the coefficient on G equals the coefficient on future minus the coefficient on post. The ratio coefficient equals the coefficient on G/mean(D) plus the remainder on G(1/D − 1/mean(D)). This is an exact accounting identity with no causal identification.

| Design | Ratio coefficient | Gain | Starting contribution −post | Future level |
|---|---:|---:|---:|---:|
| Base | .07878 | .04689 | .02858 | .01831 |
| Block effects and 2024/26 views | .05012 | .02757 | .02526 | .00231 |
| Also condition on post, post², D² and post×D | .0017 (SE .0059) | .0004 | 0 by construction | .0004 |

In the second row .03914 of the ratio coefficient is scaled gain and .01099 is the remainder. The start term accounts for about 92% of the gain coefficient. Under curved adjustment the greener NDVI endpoint actually slopes down by .0106 per SD. A denominator-only story is insufficient. Spectral starting point and selection plausibly explain much of the association. Conditioning on post can itself remove real pathways. Never conclude distance benefits seedlings or proves delayed mortality. Independent OLS also finds adjusted R² .195818 for the eight-variable fit and .244724 adding summer 2025 moisture. PR #4 had called the raw gain adjusted. The corrected rerun matches the adjusted gain .048906. The low severity median distance is zero and strict below-median selection is empty. `pr4.patch` records counts, non-estimability and nulls instead of illegal JSON NaN values.

## 4 · What transfer rescaling buys

`transfer.py` fits the registered shared-ten hist-gradient classifier (500 iterations, .04 learning rate, 31 leaves, 40 minimum rows, L2 1, no early stopping, seed 42). Recomputed ten grouped Jasper folds give a pooled 75th-percentile threshold .383685881. All variants below use this operating point for comparability. The refactored PR #4 experiment also recomputes its own cutoffs. Thresholded fractions are distinct from precision at a fixed budget. Labels are local worst quartiles within fixed burn classes. Chetamon outcomes have influenced development. No new test-fire claim.

| Transform | ROC AUC | Average precision | Brier ↓ | Flagged |
|---|---:|---:|---:|---:|
| None | .69940 | .4159 | .28106 | 65.13% |
| PR #4, scoreable rows | .69929 | .4333 | .18071 | 24.25% |
| All 3,922 eligible reference rows | .69941 | .4330 | .18077 | 24.30% |
| Median / IQR | .6614 | .3936 | .1900 | 31.7% |
| Within-fire ranks | .7001 | .4694 | .1756 | 22.72% |
| Raw odds shifted to 25% | .6994 | .4159 | .1800 | 26.58% |
| Z for the three optical features | .7014 | .4500 | .1858 | 33.09% |
| Z without scored block in reference | .7007 | .4360 | .1822 | 26.93% |
| Z using only that block | .6716 | .4139 | .1910 | 24.59% |

PR #4 selects verified rows before calculating moments. This uses future verification status even though the outcome values do not enter the transform. Removing it changes Brier by only +.000061. Use full issue-only moments with stable IDs in a retrospective analysis. SCANFI vintage and the Jasper frame still preclude an issue-date claim. Ranks and z-scores need target distribution information. Spatial tests exclude one block from normalization or use a single local reference. They do not constitute external replication.

**The strongest competing explanation.** Add a scalar to raw logits until mean predicted risk equals .25. This diagnostic uses the scored score distribution and the quartile design, preserves every ranking and almost exactly recovers the Brier gain. It would be unjustified with unknown biological prevalence. Raw and eligible-z mean scores are .5362 and .2441. Calibration intercept/slope from logistic regression on log odds move from −1.319/.465 to −.472/.459, far from 0/1. Under the exact in-sample isotonic decomposition, Brier = uncertainty − discrimination + miscalibration. The last two components move from .0188/.1122 to .0203/.0133. Most change is in calibration. Isotonic here measures a decomposition, never an out-of-sample calibrator. The registered .1722 adaptation uses local labels.

Reweight the same 18 target blocks in 2,000 paired draws. Eligible-z minus raw Brier −.10029 [−.14117, −.06337], versus constant .25 −.00695 [−.03609, .02477], versus shifted raw +.00077 [−.01612, .01861]. Constant empirical prevalence Brier .1877. Eligible-z minus raw AUC +.00001 [−.0560, .0501]. Ranks improve AP by .0535 [−.0173, .1134]. The four class AUCs move from .617/.777/.721/.683 to .772/.642/.675/.720. Moderate severity loses ranking skill. Take raw, fixed-prior diagnostic, ranks and z forward only as development comparisons. See `transfer*.csv`, `corrected_std.json`, `paired_brier.csv` and `feature_shift.csv`.

## 5 · Endpoints and control construction

`outcomes.py` independently fits continuous boosted regressors (140 trees, depth controlled by 15 leaves, seed 42) on the shared inputs. Negate healthy outcomes so larger means slower. Score the signed distance to training severity-specific 75th percentiles, with five grouped Jasper folds and a complete Jasper refit externally. C-local replaces cutoffs with Chetamon outcome quantiles for diagnostic purposes. These AUCs answer a different question from the production classifier.

| Target | Jasper | C frozen | C local | C positive at frozen cutoff |
|---|---:|---:|---:|---:|
| Slow NBR ratio | .830 | .644 | .698 | 74.0% |
| Low absolute NBR | .819 | .650 | .674 | 43.3% |
| Unadjusted NDVI loss | .877 | .589 | .641 | 68.7% |
| Adjusted deficit | .857 | .564 | .587 | 48.0% |
| Low future NDVI | .874 | .688 | .703 | 40.6% |
| Low NDVI gain from post | .805 | .699 | .702 | 45.6% |

Deficit = pre NDVI − future NDVI + control change. Chetamon pre NDVI is 1.09 Jasper SD higher. Mean control changes shift from +.018 to +.025 across Jasper classes to −.026 to −.020 in Chetamon. No Chetamon row exceeds the frozen upper quartile for the control term alone, so its AUC is undefined. Freezing cutoffs conflates background season differences and regrowth. Even local recutting only raises deficit AUC to .587. Removing burn and both NDVI predictors drops local Jasper deficit AUC to .734 but raises frozen Chetamon AUC to .614. This implicates dependence on starting reflectance and domain shift as well as the cutoff. No single demonstrated cause.

Rerunning the Round 4 control builder from archived rasters gave 47,126 pre-screened control cells, 46,682 with 2026 QA versus 45,570 packaged. The alternative changes 92 Jasper quartile labels, maximum absolute deficit change .02944. This local perturbation alone cannot explain the transfer collapse. See `controls.py`, `outcome_shift.csv`, `outcomes.csv`. Keep the ratio primary for comparability, report future NBR and NDVI gain alongside, and treat adjusted deficit as local context. A ratio shares pre and post terms with predictors. Absolute levels retain pre-fire differences. Greenness can be herbs or shrubs. None establishes recruitment.

## 6 · What eight visits can and cannot do

`monitor.py` replays all 195 verified development patches. Seven meet the binary criterion and 174 have zero deficit share. K = 4/8/12, minimum 500 m, mean mapped-road caps 500/1,500/3,000 m. These are Euclidean proxies, not route feasibility. All policies share each constraint set. Static policies maximize summed utilities by integer optimization. Sequential policies require feasible completion, checked by a greedy certificate or exact optimization. Random means 200 random-score optimizations per full scenario. It is neither uniform over feasible sets nor access-tercile matching.

The monitoring kernel is .4 exp(−distance/1800) + .4 exp(−squared standardized feature distance/8) + .2. Inputs are early signal, first-summer NDVI, burn and heuristic risk. Use fixed prior mean .25 and noise .25. Entropy picks maximum posterior variance, coverage maximizes summed posterior variance reduction, active takes posterior mean + .5 SD, boundary emphasizes uncertainty near .5. Others include maximin diversity, feature anomaly, a coverage/risk/cost hybrid and static baselines. The artificial prior is a stress test. Active and boundary require immediate feedback from a simulated proxy already known historically. No field outcome was obtained.

| Hits at K = 8 | 500 m | 1,500 m | 3,000 m |
|---|---:|---:|---:|
| Severity | 1 | 2 | 2 |
| Published / hybrid | 0 | 0 | 0 |
| Risk / entropy | 0 / 0 | 1 / 0 | 1 / 1 |
| Active | 0 | 1 | 2 |
| Boundary / coverage / anomaly | 0 | 1 | 1 |
| Maximin | 1 | 1 | 1 |
| Random mean | .250 | .385 | .260 |

For the distinct objective of estimating continuous deficit share, exclude one of five grouped spatial folds from visit selection and feedback, rotate, predict the held-out patches, 50 random draws per fold. Coverage beats severity at 500 m in MAE .107 vs .238. But always predicting zero costs **.052 MAE**. With predictions clipped to [0,1], coverage RMSE .195 vs zero .199, MSE difference −.0017 [−.0094, .0035] using fixed predictions and 2,000 2 km block draws. Other caps also span zero. Do not claim a monitoring breakthrough. Retain severity for this retrospective detection exercise. If the goal is an unbiased population estimate, design a probability sample with known inclusion chances and actual field response before deployment. No tuning on these seven hits. See `survey*.csv*` and `monitor_zero.csv`.

## 7 · Forecast value

Release QRF MAE wins seven of eight correlated fire-origin-horizon comparisons. For Jasper issued retrospectively in 2024, horizon 1 is .0913 vs stage .0927, horizon 2 is .0776 vs .0762. A saturating curve is approximately .0647 at horizon 2. For Jasper origin 2025 the QRF wins .0426 vs .0505, with nominal 80% coverage only 67.0%. Over all eight cases actual coverage spans 62.65–97.99%. Two fires with shared years provide weak evidence of general forecasting skill.

New replay in `forecast.py` reuses the earlier gap-closure code. Estimate the bounded least-squares fraction of remaining pre-fire greenness gap closed annually. Shrink stage × severity estimates toward the pool by n/(n+10) using independent fire-block counts. Test a half stage-gain, half shrunk ensemble, alongside pooled, stage, persistence and shrunk. Five grouped splits where within-fire data exist. Exclude test blocks from same-fire training. Retain only transitions ending by origin. Slight fold differences from production prevent treating between-script contrasts as paired.

| Origin | Horizon | Stage | Pooled | Blend | Released QRF |
|---|---:|---:|---:|---:|---:|
| Jasper 2024 | 1 / 2 | .0927 / .0762 | .0988 / .0646 | .0918 / .0699 | .0913 / .0776 |
| Jasper 2025 | 1 | .0505 | .0616 | .0463 | .0426 |
| Chetamon 2023 | 1 / 2 / 3 | .0738 / .1456 / .2232 | .0586 / .0822 / .0917 | .0656 / .1131 / .1566 | .0479 / .0647 / .0819 |
| Chetamon 2024 | 1 / 2 | .0351 / .0467 | .0395 / .0528 | .0350 / .0465 | .0303 / .0361 |

Pooled minus stage H2 Jasper −.01161 [−.01405, −.00909] conditional on fixed fits. No universal replacement. For blend intervals reserve hashed fire-blocks, use only completed paths of the same stage and horizon, empirical 10/90 order statistics and a minimum support fallback. Five Chetamon cases lack eligible residual history and abstain. Across the three Jasper cases (2024 H1/H2, 2025 H1), pooled residual coverage .864/.916/.696, severity .769/.880/.725 and local gap .611/.674/.720. Mean interval scores for severity .359/.314/.211, lower is better. Locality is not enough to protect against shift. No exchangeability guarantee. Keep QRF as a comparator with horizon-specific caveats, show the simple curve, label 2029–30 extrapolation and environmental changes as conditional model responses. No weather intervention, calibrated long-run probability, species recovery or causal attribution was established.

## 8 · Third fire

The [incident plan](Third-fire.md) records separate metadata-only preparation. No external accuracy, treatment effect, field success or untouched confirmation has been earned by this round.

