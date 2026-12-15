# Reproduction guide

Run from a disposable extracted copy. Keep the delivered ZIP unchanged. All commands assume Python 3.13, bash or zsh, and paths supplied by you. No script here approves external scoring. Data and software versions are in `results/versions.json`, `results/inventory.csv`, `results/remote.txt` and `requirements.txt`. The recording host was macOS ARM64 Python 3.13.5. Release reference is Linux x86-64 Python 3.13.18. Native results can differ.

## Quick checks

```sh
cd "$KIT"
shasum -a 256 -c MANIFEST.sha256
python3.13 -m venv ../jasper5-env
source ../jasper5-env/bin/activate
python -m pip install -r requirements.txt
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export JASPER_REPO="/absolute/path/to/disposable-eecbe11"
export JASPER_PACKAGE="/absolute/path/to/Jasper_Project_Package"
python -m pytest -q check_evidence.py
python notebook.py
```

The notebook reads stored results and reruns selected calculations. The full scripts below generate the data. `Slope-Lab.html` opens standalone. The two engines for the legacy and current pipelines are separate checkouts. Do not install this environment over a production one.

## Research from inputs

```sh
python transfer.py
python outcomes.py
python controls.py
python pairs.py
python landsat.py crops
python rematch.py
python forecast.py
python monitor.py
python uncertainty.py
python preflight_geo.py
python viewer.py
python -m pytest -q check_evidence.py
```

Use the included 30 USGS Collection 2 L2 raster clips and 3 reduced metadata files. For a fresh network copy use `python landsat_fetch.py /fresh/empty/directory --container` and then point landsat.py there. The public service rate-limited individual requests during this audit. Confirm six complete scenes and 30 array hashes in scenes.csv. Do not accept a partial download. Full catalog metadata is not required for offline use. `python preflight_geo.py --catalog` optionally refreshes only catalog records through 2022. Retain the downloaded CSV if the service changes. Do not broaden the years for a candidate fire.

Intermediate sources are intentionally distinct. Production tables are ready-made cohort/feature inputs. The v3 builder starts at source-package files. Controls use stored rasters. The terrain layer uses a supplied DEM and Sentinel composites. The cross-sensor check begins at external Landsat L2 bands and QA. The visit exercise starts at the archived candidate table. The notebook and viewer are presentations of calculations. Adapted from the original Round 4 references are common.py, controls.py and the fit, time and gap logic in forecast.py. Other new scripts are AI-assisted exploration for independent student verification.

## Production and branch replication

Only run mutating commands inside fresh disposable checkouts. `JASPER_PACKAGE` points to the package root. Use `$BASE` for the unmodified checkout and `$BUILD` for a separate fresh clone of the very same SHA. Do not run the build over the historical release being compared.

```sh
(cd "$BASE" && python -m pytest -q && python -m release.claims check)
(cd "$BASE" && python -m experiments.round4.independent_check)
(cd "$BUILD" && python -m pipeline.run && python -m release.claims check)
(cd "$BASE" && python -m release.compare_build compare site/data "$BUILD/site/data" --strict --json "$KIT/strict-rerun.json")
python parity.py "$BUILD/site/data"
```

On this host both the strict comparison and parity.py correctly exit nonzero. Keep that evidence. Check the full diff including `experiments/results/eight_visits/budget.csv`. Regenerate the six v3 products separately in a third disposable copy via `python -m upstream.build_v3`. `audit.py` is the capture helper for a local workspace with repo, native, full, pr4, pr6 and reprod4 subdirectories plus locally fetched API records and browser logs. The delivered version record already contains the relevant snapshots. To recreate the capture, stage those folders and raw GitHub API pulls, tags and releases JSON, the 29 live file tuples as deploy.json and the site checks as browser/site-checks.json. Run `python audit.py "$WORK" "$R4ZIP" --full`. It compares the untouched branch run with the committed branch, not the corrected seed JSON. Historical logs have local path prefixes redacted in the handoff.

In the PR #4 checkout before and after patching, use a separate fresh output directory for each revision.

```sh
python -m experiments.followups confirm "$OUT"
python -m experiments.followups q2_robust "$OUT"
python -m experiments.followups seed "$OUT"
python -m experiments.followups transfer_std "$OUT"
python -m pytest -q tests/test_followups.py tests/test_claims.py
python -m release.claims check
```

Original transfer reproduction in this audit was independent via transfer.py. Corrected PR #4 transfer, confirm and seed commands were executed directly. `results/pr4_pins.log` records the first intentional failed comparison before review. `results/pr4_corrected_pins.log` and `results/pr4_updated.log` record the final candidate. The revised pin path and changed output files are inside pr4.patch. Do not silently re-pin.

In PR #6 use `python -m manuscript.first_full_run "$OUT" --package "$JASPER_PACKAGE/data" --with-q1` and `python -m pytest -q tests/test_first_full_run.py`. Archive checks and fresh computations are separate. The staging patch is optional if an independently verified checkout is already in use.

## Integration checks

```sh
cd "$PATCHED"
git apply --check "$KIT/release.patch" "$KIT/hardening.patch" "$KIT/viewer.patch"
git apply "$KIT/release.patch" "$KIT/hardening.patch" "$KIT/viewer.patch"
cp "$KIT/Slope-Lab.html" site/
python -m pytest -q
python -m release.claims check
node tests/site/exports.test.mjs
npm ci
npx playwright install chromium webkit firefox
export PLAYWRIGHT_MODULE="$PATCHED/node_modules/playwright"
export JASPER_REPO="$PATCHED"
cd "$KIT"
python oracle_check.py "$BUILD"
node browser.cjs "$PATCHED/site" "$KIT/Slope-Lab.html"
node fallback.cjs "$PATCHED/site"
```

Chrome may be selected via CHROME_PATH. Browser fixtures simulate a secure static origin. Use OBSERVE=1 only when reproducing the pre-fix failures. Follow the repository’s normal site checks for the real deployment. The main patches were tested in isolation, and both branch patches checked against their own bases. No combined production merge, blind scoring, signed release, human accessibility evaluation or hosted notebook run was performed.

