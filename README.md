# Jasper Recovery Forecaster

A public web map of how the forest in Jasper National Park is growing back after the July 2024 wildfire: which patches are slow to recover, what the next few summers may look like, and where replanting would help most. Every forecast shows its uncertainty, and every number on screen comes from a script in this repo.

Built by Eason Zhang's team for the STEM Fellowship National High School Big Data & AI Challenge, 2026-27. The site is still being built.

## What the model can and can't tell you

The models were trained on one fire (Jasper, 2024) and tested on one other (Chetamon, 2022, in the same park). On Chetamon the slow-to-recover model did little better than chance, so treat the maps as a description of the Jasper fire, not a tool that works on any fire. The forecast rests on three post-fire summers in Jasper and four in Chetamon, so its range is wide on purpose.

## Rebuild the data

```bash
python3.11 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m pipeline.run          # about 15 minutes; writes site/data/
python -m pytest -q             # number-agreement checks
python -m pytest -q -m slow     # full rerun, compared with the committed files
```

Or open `notebooks/rebuild_forecaster_data.ipynb` in Google Colab. It calls the same code.

`site/data/manifest.json` lists every output file, the script that made it, its row count, checksum and rounding.

## Check the site

Start a local server with `python tests/site/serve_gzip.py 8000` (it compresses files the way GitHub Pages does), then:

```bash
node tests/site/screens.mjs http://localhost:8000/ tests/screenshots   # every screen, light and dark, phone and laptop
node tests/site/checks.mjs http://localhost:8000/ tests/check-output   # accessibility, console errors, links, numbers on screen
python tests/site/writing.py tests/check-output <path to scan.py>     # writing scan and reading grade
node tests/site/preview.mjs                                              # remake the still map picture phones see first
```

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

- Sentinel-2 surface reflectance (Copernicus, via Element 84 Earth Search): free and open, Copernicus licence.
- Fire perimeters: Canadian National Burned Area Composite (NBAC), Natural Resources Canada, Open Government Licence – Canada.
- Forest inventory: SCANFI 2020, Canadian Forest Service, Open Government Licence – Canada.
- Elevation: Copernicus DEM GLO-30.
- Climate: Daymet V4 (NASA ORNL DAAC) and ERA5-Land (Copernicus Climate Change Service).
- Roads and trails: CanVec 1:50,000 Transport, Natural Resources Canada, Open Government Licence – Canada.
- Land cover: ESA WorldCover 2021, CC BY 4.0.

Code: MIT licence.
