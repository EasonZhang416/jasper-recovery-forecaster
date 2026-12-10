# Jasper Recovery Forecaster

A public web map of how the forest in Jasper National Park is growing back after the July 2024 wildfire: which patches are slow to recover, what the next few summers may look like, and where a field visit would help most. Every forecast shows its uncertainty, and every number on screen comes from a script in this repo (two earlier scores are quoted for history and marked as such in `report.json`).

Built by Eason Zhang's team for the STEM Fellowship National High School Big Data & AI Challenge, 2026-27. The site is still being built.

## What the model can and can't tell you

- **It is a reconstruction, not an early warning.** The main model (named RETRO-J24 in `report.json`) uses inputs published after the fire: SCANFI v2 forest maps (February 2026), Daymet summer weather for 2024 (about September 2025) and 2025, the NBAC perimeter version of May 2026, and a rule that keeps only cells with clear views every summer 2023–2026. Methods reports a version with only inputs public by fall 2024 (`as_of_fall_2024`).
- **Part of the skill is arithmetic.** The label is built from NBR before, just after and two summers after the fire, and the first two are predictors. `report.json → benchmarks` scores a no-model rule and smaller models on the same folds.
- **Neighbours flatter plain block CV.** `report.json → spatial.buffered` repeats the test with training cells at least 600 m and 1 km from test cells. Headline metrics carry 95% block-bootstrap intervals.
- **It transfers weakly.** Trained on Jasper and tested on the 2022 Chetamon fire (stage-matched), the AUC drops to the value in `transfer.class_main.chetamon`. Treat the maps as a description of the Jasper fire.
- **The forecast range is not a calibrated 80% band.** Calendar-clean backtests cover one and two years ahead only; 2029 and 2030 are untested. The what-if on summer moisture shows model sensitivity, not a climate projection.

## Rebuild the data

There are three separate rebuilds, each from a clean environment:

1. **Upstream sample and derived data** (needs the team's data package, `Jasper_Project_Package`): `JASPER_PACKAGE=/path/to/Jasper_Project_Package python -m upstream.build` rewrites `data/derived/v2/` (corrected heat load, the Chetamon initial-assessment cohort, the plant-record join). `python -m upstream.source_sample check` rebuilds two cells from archived Sentinel-2 scene windows with no network. See `upstream/README.md`.
2. **The processed experiment**: `python -m pipeline.run` (below). It reads `data/raw/` (data version v1, the package tables as released) plus `data/derived/v2/`, and refuses to run if a v2 file or its v1 parent has changed.
3. **The candidate website**: serve `site/` and run the browser checks (see "Check the site").

`release/` holds the frozen reference release (`reference-8cf26f2.json`, its fold membership by cell id) and `CHANGELEDGER.md`, which lists every change since then with before and after numbers.

```bash
python3.11 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m pipeline.run          # about 30 minutes on 4 cores; writes site/data/
python -m pytest -q             # data checks: packs against raw data and report.json
python -m pytest -q -m slow     # full rerun, byte-for-byte against the committed files
```

Or open `notebooks/rebuild_forecaster_data.ipynb` in Google Colab (set `REF` to the commit or tag you want). It calls the same code. On GitHub, the **Full rebuild** workflow (`.github/workflows/rebuild.yml`) does the same on every pull request that touches the pipeline, and can rerun the model-selection experiments in `experiments/`.

`site/data/manifest.json` lists every output file, the script that made it, its row count, checksum and rounding.

## Check the site

```bash
npm ci && npx playwright install chromium   # once
python tests/site/serve_gzip.py 8000 &      # compresses files the way GitHub Pages does
npm run checks                              # fails on any finding: accessibility, console errors, numbers, behaviour
node tests/site/screens.mjs http://localhost:8000/ tests/screenshots   # every screen, light and dark, phone and laptop
python tests/site/writing.py tests/check-output <path to scan.py>     # optional writing scan (scan.py is not in this repo)
node tests/site/preview.mjs                                              # remake the still map picture phones see first
```

Set `CHROME_PATH` to use another Chromium. Every pull request runs the data checks and the browser checks (`.github/workflows/checks.yml`); the site deploys from `main` only after both pass. Remake the phone preview picture whenever the 2026 greenness layer or the map drawing changes.

On phones the map first shows a still picture of the default view, and the live map loads on the first touch or control change. The map library is about 1 MB, and loading it straight away made the page slow on phones.

## Layout

| Folder | What's in it |
|---|---|
| `pipeline/` | Load and check the inputs, train the models, forecast, write the app's data |
| `data/raw/` | The input tables the pipeline needs (about 30 MB, from the team's data package) |
| `site/` | The web app served by GitHub Pages; `site/data/` holds the generated files |
| `tests/` | Number-agreement, reproducibility and site checks |
| `notebooks/` | Colab notebook that reruns the pipeline |
| `DECISIONS.md` | Every assumption and choice, dated |

## Data sources and licences

| Data | Where it is used | Source and licence |
|---|---|---|
| Sentinel-2 L2A surface reflectance, 2019–2026 | NDVI/NBR in `data/raw/*cells*.csv`, all maps | Copernicus, via Element 84 Earth Search; free and open (contains modified Copernicus Sentinel data) |
| Fire perimeters (NBAC 2024_451, version 20260513; Chetamon 2022) | `data/raw/*perimeter*.geojson`, cell selection | Natural Resources Canada, Open Government Licence – Canada |
| SCANFI v2, 2020 forest attributes | stand predictors | Canadian Forest Service, Open Government Licence – Canada |
| Copernicus DEM GLO-30 | `data/raw/dem_elevation_m_30m_utm11n.tif`, terrain predictors, `site/data/hillshade.png` | © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018, provided under COPERNICUS by the European Union and ESA; free licence with attribution |
| Daymet V4 R1 | moisture anomalies, `data/raw/daymet_*` | NASA ORNL DAAC; cite Thornton et al., Daymet V4 R1 |
| ERA5-Land | `data/raw/era5land_ee_jja_summary_2000-2026.csv` | Copernicus Climate Change Service; contains modified C3S information |
| ESA WorldCover 2021 | `tree_frac_2021` | ESA, CC BY 4.0 |
| CanVec 1:50,000 Transport (2018) | `data/raw/canvec_roads_trails_jasper.geojson` | Natural Resources Canada, Open Government Licence – Canada |
| iNaturalist / GBIF plant records | `inat_*` columns in the Jasper cell table; per-block, per-cell and per-observer counts in `data/derived/v3/inat_counts_*` (observers numbered, not named) | per record, as set by each observer: mixed CC0, CC BY, CC BY-SA, CC BY-NC, CC BY-NC-ND and no licence (all rights reserved; 174 of the 930 records kept). `data/derived/v2/inat_postfire_research_cells.csv` (one row per record with observer, date, taxon, licence and cell) was published in rc2-2026-12-10 and remains in its history; whether to keep distributing it is a team decision. |
| Sentinel-2 cloudless 2023 basemap | live map tiles and **`site/img/map-preview.webp`** | EOX IT Services GmbH, **CC BY-NC-SA 4.0**. The preview image is a derivative and is shared under CC BY-NC-SA 4.0, not MIT. |
| MapLibre GL JS 5.24.1 | `site/vendor/` | BSD-3-Clause (`site/vendor/maplibre-LICENSE.txt`), byte-identical to the npm release |

Code: MIT licence. Data keep their own licences above; the MIT licence does not cover them.

## How the code was written

The pipeline, site and checks were written with an AI coding assistant (Claude) under the team's direction; the research question, the choices recorded in `DECISIONS.md`, and the interpretation are the team's.
