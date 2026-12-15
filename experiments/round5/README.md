# Round 5 evidence (14 Dec 2026) · internal, AI-assisted development research

This folder holds the Round 5 independent-verification kit as delivered (`Jasper-Round-5-Claude-Code.zip`,
SHA-256 `70be6da38568bfa3166e509ac9b7219676630f7c107bf49c48fc4e2e5129e404`, 177 files, all matching its
`MANIFEST.sha256`). **Nothing here is student-authored competition material.** Students must verify, rerun and
explain any analysis they use, write their own submission and disclose AI assistance (STEM Fellowship terms §6.2).
`experiments/round4/` is kept unchanged beside it.

| Path | What it is |
|---|---|
| `reports/` | Kit documents A–F, `REPRODUCE.md`, `Third-fire.md` (a **draft** design record, not an approved protocol). |
| `*.py`, `viewer.html.in`, `requirements.txt` | Research scripts, run from this folder (`from common import *`); they write to `results/`. Set `JASPER_REPO` (a disposable checkout) and `JASPER_PACKAGE` (the unzipped Jasper_Project_Package). |
| `results/` | Tabular evidence, logs, version record (`versions.json`, `inventory.csv`), draft third-fire masks. Negative and failed results are kept. |
| `inputs/landsat_crops/` | 30 public USGS Landsat Collection 2 Level 2 clips (path 045 row 023; 2/10 Sep 2023, 19 Aug/4 Sep 2024, 25 Aug/18 Sep 2026) and 3 reduced STAC metadata files. Research inputs only, never part of the web payload. |
| `browser/` | `browser.cjs` (visit integrity + Slope Lab) and `fallback.cjs` (satellite-tile failure) fixtures. |
| `patches/` | The five patches as delivered (applied to their own bases; see the Round 5 ledger). |
| `Evidence.ipynb`, `notebook.py`, `check_evidence.py` | Executed reading of the stored tables and its regression checks. |
| `SOURCE-MAP.csv` | Repo path ↔ kit path ↔ SHA-256 for every file; `tests/test_round5.py` checks it, so the delivered evidence cannot drift. |
| `rerun-linux-2026-12-14/` | This integration's rerun of every research script on Linux x86-64, Python 3.13.18 (see below). |

The Slope Lab page itself is `site/Slope-Lab.html` (byte-identical to the kit), linked from Methods and loaded only on click.

## Methods in one place (from report B; read B for intervals and caveats)

- **Matched north/south pairs.** `pairs.py` solves a rectangular assignment per merged 2 km block × severity stratum
  (maximise pair count, then minimise caliper-scaled distance). Sentinel-2 + pre-fire history design: **542 pairs, 58 blocks**.
  Recovery ratio = (NBR₂₀₂₆ − NBR₂₀₂₄)/(NBR₂₀₂₃ − NBR₂₀₂₄); Landsat needs an initial drop > .10.
- **Second sensor.** `landsat.py` reads the L2 clips (scale .0000275, offset −.2; QA_PIXEL bits 0–5 and QA_RADSAT
  rejected; ≥6 valid pixels in the 3×3 window). `rematch.py` rematches on Landsat measurements: **894 pairs, 66 blocks**.
- **Both weighting schemes are reported.** Each pair equally vs each spatial block equally (2,000 block resamples, seed 42).
  History design, Landsat: +.0562 [.0242, .0882] per pair, **+.0161 [−.0101, .0394] per block** (interval crosses zero).
- **Same-pair placebo.** Pre-fire NDVI change on the same pairs: +.00712 [.00434, .00955] for the history design;
  +.00723 on the 708 clear-view pairs. Do not borrow the weaker 1,044-pair placebo.
- **Failed correction, kept on record.** The SCS+C illumination trial inflated the estimate to +.1515 and the initial
  N–S drop imbalance from .0250 to .1289, because several regressions lacked a positive C. Rejected (`illumination.csv`).
- **Heat load.** McCune & Keon **Equation 1** (folded aspect, latitude, slope; flat-slope exception). The 8 Dec PDF's
  "Eq. 3" label is wrong; the calculation is unchanged.
- **Seed distance.** The ratio coefficient decomposes exactly into scaled gain + remainder; the start term accounts for
  ~92% of the gain coefficient and conditioning on post-fire state removes it (.0017, SE .0059). No seedling benefit is shown.
- **Transfer.** Raw-logit shift to a mean of .25 (intercept-only benchmark) recovers almost the whole Brier gain of
  within-fire z-scores while keeping every rank; the change is calibration, not ordering. The z-score row uses all 3,922
  issue-eligible Chetamon rows (PR #4 patch).
- **Eight visits.** No policy beats severity on the seven positives; always predicting zero has MAE .052. No benefit is claimed.

These results are **development evidence**: intervals condition on two fires, fixed score functions and selected pairs.
Nothing here was registered as a new claim (`release/claims.json` still has 24 entries on main).

## Rerun on Linux (this integration, 14 Dec 2026)

All ten research scripts were rerun from inputs (`transfer, outcomes, controls, pairs, landsat inputs/landsat_crops,
rematch, forecast, monitor, uncertainty, viewer`) against an unmodified `eecbe11` checkout. **89 of 106 result files
are byte-identical** to the kit; 16 differ only by float noise ≤ 3×10⁻¹⁶ to 2.7×10⁻⁷; `alternative_control.csv`
differs by up to 3.7×10⁻⁴ per cell (median shift 6.7×10⁻⁵ vs 2.4×10⁻⁵ on macOS) while its reported facts
(47,126 / 46,682 / 45,570 controls, max |Δdeficit| .02944, 92 labels switched) reproduce exactly. The regenerated
`Slope-Lab.html` is byte-identical. `check_evidence.py`: 6 passed. Independent recomputation (not using the kit code)
of one pair (N #21983 / S #21792: Sentinel −.0833259036, Landsat −.1209770758) and one score (issue-z Brier .180771,
AUC .69941, 24.30% flagged at .383685881) matches exactly. `preflight_geo.py` reproduces the three exclusion masks
pixel for pixel, but the GeoTIFF **file** digests differ by platform (see the ledger: a mask digest must name the bytes
actually archived). The kit's own `results/` are kept unchanged; the Linux outputs are summarised in
`rerun-linux-2026-12-14/`.
