# Upstream corrections (data version v2)

The data package (`Jasper_Project_Package/data/`, scripts in `data/scripts/`) is the source of
`data/raw/`. It is never edited here. These scripts read it and write a new derived version,
`data/derived/v2/`, which the pipeline applies on top of `data/raw/` (v1) and verifies by
checksum (`VERSION.json`).

```bash
export JASPER_PACKAGE=/path/to/Jasper_Project_Package   # holds data/, sources/, viewer/
python -m upstream.build /tmp/jasper_upstream_v2        # rasters go to that folder; tables to data/derived/v2/
python -m upstream.source_sample check                  # offline: rebuild two cells from archived scene windows
python -m upstream.source_sample fetch 3483 2024         # optional, needs network: refetch a fixture
```

| Script | Ticket | Parent inputs | Output |
|---|---|---|---|
| `heat_load.py` | 2 | `terrain/slope_deg`, `terrain/aspect_deg` (30 m, both fires) | corrected 30 m heat load and difference rasters; `<fire>_heat_load_cells.csv` (legacy and corrected cell means, aggregated 30 m → 20 m bilinear → 5×5 mean, as `grid2.py`) |
| `chetamon_initial.py` | 3 | `s2_dnbr_initial_2022`, `s2_dnbr_extended_2022to2023`, WorldCover 2021, October 2022 NDVI/NBR | `chetamon_100m_cells_v2.csv`: initial and extended seed distance, NDVI/NBR valid-pixel support, clear days, `eligible_at_issue`, `outcome_available_2024` |
| `biodiversity.py` | 5 | iNaturalist and GBIF plant CSVs | `inat_postfire_research_cells.csv`, `biodiversity_sources.json` |
| `issue_time.py` | 7 (partial) | `jasper_100m_cells_all.csv` | the 22 forest cells knowable in fall 2024 but dropped by the 2025–2026 image rule |
| `source_sample.py` | 6 | Earth Search STAC items listed in `s2_scenes_<year>.txt` | `tests/fixtures/source_sample/*.npz` |

Heat load: the package implements McCune and Keon (2002) Equation 1 (the coefficients
−1.467, 1.582, −1.5, −0.262, 0.607 with latitude and slope), not Equation 3 as its comment
says, and folds aspect as `180 − |aspect − 225|` without the outer absolute value, so aspects
below 45° fold to negative angles. v2 keeps Equation 1 and the package latitudes and folds on
the circular distance from 45°. Moving to Equation 3 would be a separate, named change. The
author's correction note on the folding formula could not be fetched from this build machine
(the host is not on its network allowlist); the team should check the citation wording against
McCune's published errata before the manuscript cites it.
