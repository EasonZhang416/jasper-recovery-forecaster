# Reproducing the Round 4 evidence

This directory is the root of the integration ZIP. The reviewed tree is PR #3 head 54b7c1440b9dbf8aeecd250e836c83ea292aecf3 and its tree-identical main merge 5cdd0399cc6ef87972247178d3f1d4f405c468b7. Use a disposable checkout and a separate copy of this bundle. Some project entry points regenerate files in the current checkout. Keep the downloaded original project data read-only.

## Inputs and environments

- Original package directory containing data/, sources/ and viewer/. The included package-inventory.csv lists 302 parent paths, sizes and reference SHA-256 digests. No raw plant occurrence records are included.
- Repository data/derived/v2 and v3, experiments/results/eight_visits and tests/fixtures/source_sample. Source/artifact and runtime versions are recorded in provenance.json. Public asset verification is in results/deployment.json. Main Linux reproducibility environment is documented in release/CHANGELEDGER.md; use the repository’s pinned requirements. Prototype requires Pillow. Browser tests use the repository’s locked Playwright package and installed engines. Manuscript q2 additionally uses statsmodels and patsy.
- A new species, field response or third-fire outcome is unnecessary. The new data adapter deliberately accepts only jasper and chetamon. Patches and outcome labels use stable IDs; the exploratory survey table uses the medoid cell ID within its named fire and scenario.
- Check archive integrity with `shasum -a 256 -c MANIFEST.sha256`. Local paths and source service release metadata serve different purposes. A current URL alone cannot establish a vintage.

## Research commands

Set environment variables to the absolute paths on your machine. Run the Python commands from this directory inside the experimental virtual environment. The scripts write results under results/. Run prototype.py after survey.py. The other scientific scripts may be run individually. Seed defaults and estimators are in the supplied source. A local project virtual environment based on Python 3.13 is the simplest starting point.

```bash
export JASPER_REPO=/path/to/disposable/jasper-recovery-forecaster
export JASPER_PACKAGE=/path/to/Jasper_Project_Package
export OPENBLAS_NUM_THREADS=1
export OMP_NUM_THREADS=1
python -m pip install -r "$JASPER_REPO/requirements.txt"
python -m pip install Pillow
python -m unittest -v test_reference
python check_boundaries.py --inventory package-inventory.csv
python verify_transfer.py
python headlines.py
python endpoints.py
python stability.py
python spatial_figure.py
python terrain.py
python controls.py
python windows.py
python fire_geography.py results/bc-incident-outlines.geojson
python survey.py
python coverage.py
python budget.py
python forecast.py
python prototype.py
```

## Reproduce the native and archived comparisons

In a second disposable checkout, set JASPER_PACKAGE and run `python -m upstream.build_v3`. For the historic Chetamon replay use `python -m experiments.dated_replay prepare --issue-dir /tmp/jr-issue --outcome-dir /tmp/jr-outcome`, temporarily move the outcome directory away, run `python -m experiments.dated_replay issue --issue-dir /tmp/jr-issue --run /tmp/jr-run`, then restore the outcomes and run `python -m experiments.dated_replay score --run /tmp/jr-run --outcome-dir /tmp/jr-outcome`. Use unused temporary paths. Point `check_boundaries.py --native /path/to/native/checkout --replay /tmp/jr-run --inventory package-inventory.csv` at the resulting checkout and run. The original macOS reproduction differed in pre-canonicalization GeoJSON bytes while the shape comparison passed.

From the audited repo run `python -m experiments.challengers /path/to/new/output` to regenerate the 23-row comparison; `results/candidate-refit.csv` is the actual recomputed output. `results/candidate-challengers.json` contains the cross-check of earlier ecology and spatial results. Repo numerical thresholds and labels differ from our fold-local endpoint protocol. Compare like with like.

## Browser and patch checks

From the disposable repo install its locked browser dependencies using npm ci and install Playwright engines. Set PLAYWRIGHT_MODULE to the absolute installed playwright module directory, PLAYWRIGHT_BROWSERS_PATH as needed, and optionally CHROME_PATH to a system Chrome executable. Run `node browser.cjs` from the bundle. It tests the bundled viewer and, by default, the public site. To check another deployed site set JASPER_SITE to a full URL including the visits hash route. The historical public site may change after this audit.

Follow C-Claude-Code.md for the patch. After regenerating issue/reveal assets in the disposable patched repo run `python check_patch.py /path/to/patched/checkout` and `PATCHED_ROOT=/path/to/patched/checkout/site node browser_patch.cjs`. The latter uses local file-backed browser routes, deliberately substitutes a mismatched seal and parses the resulting real download. A preflight success on synthetic fixtures checks logic, not any team approval or historical fire's availability.

## How to read results/

| File | Unit and interpretation |
|---|---|
| headline_refits.csv, candidate-refit.csv | Jasper grouped out-of-fold metrics with release endpoint conventions. |
| endpoint.csv, inner_choices.csv, noise.csv | Outer geographical stress, target-cutoff policies, separate labelled adaptation and hypothetical noise. |
| cell_stability.csv, stability.csv | External development cell probability ranges/top-quarter membership and conditional spatial intervals. |
| terrain.csv, alternative_control.csv | Coefficients/whole-block intervals and cell-specific alternative control reconstruction. |
| survey.csv, inspect_picks.csv | Policy/budget/geometry sensitivity and medoid-level selected examples; rows labelled random are Monte Carlo draws. |
| coverage.csv, budget.csv | Feasibility, constraint-matched policies and oracle ceilings after reveal. |
| forecast.csv, forecast_paired.csv | Methods by fire, origin, horizon, severity; sev = −1 aggregates severity. Empty intervals mean unavailable calibration. |
| boundaries.log, windows.log | Byte matches, actual support differences and earliest available image-window comparisons. |
| browsers.log, browser-patch.log, patch-tests.log, reference-tests.log | Executed interaction, geometry, version mismatch, historical replay and synthetic protocol tests. |

Reproduction is layered. Correctly recomputing a statistic from a derived cell table verifies that calculation. Recreating a subset of per-pixel inputs or a v3 derivative establishes a different boundary. Neither proves independent ecological ground truth.
