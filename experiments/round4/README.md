# Round 4 reference package (exploratory, AI-assisted)

Status: **reviewed references, not production code.** Nothing in this folder feeds the pipeline,
the site or the claim register. The CSVs in `results/` are comparison evidence from the audit; never
use them as input labels for a new model.

## What it is

An external audit (10–11 Dec 2026) of the deployed release `5cdd039` produced this bundle: a tested
patch (`reference/visits.patch`, integrated in Round 4 task 2), reference implementations of new
experiments, a field-evidence prototype, a confirmatory-run preflight and its reports.

| Folder / file | Contents |
|---|---|
| `C-Claude-Code.md` | The ordered integration brief this branch follows (tasks 1–7). |
| `REPRODUCE.md`, `PACKAGE-README.md` | The package's own reproduction guide and readme. |
| `MANIFEST.sha256` | SHA-256 of every file in the ZIP as delivered (paths relative to the ZIP root; the mapping to this folder is in `tests/test_round4.py::test_round4_package_matches_its_manifest`). |
| `provenance.json` | Audited commits, package inventory digest, macOS environment, tracked-input digests (all 23 re-checked on 11 Dec: identical). |
| `package-inventory.csv` | 302 original package paths with SHA-256 (re-hashed here on 11 Dec: 302 of 302 identical). |
| `requirement-crosswalk.csv` | Round 3 requirement-by-requirement verification. |
| `reports/` | A verification, B completed research, D student decisions, E competition score, F roadmap. |
| `reference/` | Reference scripts as delivered (unchanged). `common.py` needs `JASPER_REPO` and `JASPER_PACKAGE`; scripts write to `reference/results/` (git-ignored). |
| `results/` | The audit's outputs (macOS, Python 3.13.5). |
| `prototype/Field-evidence.html` | Offline field-evidence viewer built by `reference/prototype.py` + `viewer.template.html`. Not part of the site. |

## How each reference relates to the project

| Reference | Experiment | Population / protocol | Ported? |
|---|---|---|---|
| `budget.py` | constraint-matched visit policies and feasible oracle | Chetamon 2022 eight-visit replay, 195 patches | **Yes** → `experiments/visit_budget.py` (adds abstention, constrained random baseline, separate field-rate denominators). All 54 reference rows reproduced exactly. |
| `freeze.py`, `test_reference.py` | confirmatory-run preflight | synthetic fixtures only | **Yes** → `experiments/confirmation/freeze.py` (adds a placeholder-approval guard and a geographic-overlap rule). |
| `replay_integrity.py`, `check_patch.py`, `browser_patch.cjs` | lock and geometry checks | eight-visit issue/reveal | Logic ported into `experiments/dated_replay.py` (patch) and `tests/test_round4.py`; the scripts are re-run as acceptance checks. |
| `headlines.py`, `verify_transfer.py` | independent refits of the four headline fits and the transfer cutoff | Jasper 27,456 labelled cells; Chetamon 3,917 cells | No (verification only). |
| `endpoints.py`, `stability.py`, `terrain.py`, `controls.py`, `windows.py`, `spatial_figure.py`, `forecast.py` | endpoint policies, cell stability, terrain coefficients, alternative controls, image windows, spatial figure, forecast methods | **ten-feature** fold-local protocol (`common.COMMON`), not the release's 43-feature model | No. Team decides which to maintain. |
| `survey.py`, `coverage.py` | survey objectives and covariate coverage | Chetamon calibration **uses Chetamon's own outcomes** (local), Jasper fitted from Chetamon | No. |
| `fire_geography.py` | candidate confirmatory fires (incident outlines only) | BC incident polygons; no recovery data opened | No. The choice of fire is the team's. |
| `prototype.py` | Field-evidence viewer | Jasper/Chetamon rasters | No (optional; see the integration report). |

Keep the **ten-feature** (reference, `common.COMMON`) and **43-feature** (release, `pipeline/config.FEATURES_JASPER`)
protocols as separate records: their AUCs are not comparable. Check stable cell/patch IDs before joining any
reference CSV to a release artifact. The 23-row challenger table matched to < 3 × 10⁻⁸ on the audit's macOS host;
that is an observation on one host, not a cross-library guarantee.

## Ownership

The independent fits, sensitivity experiments, optimization, browser checks, prototype, freeze preflight and patch
were developed during the audit. The original 23-row challenger table, production pipeline, published baselines,
original browser suite and the original issue/score design belong to the existing project; re-running them is
verification, not a new method. The whole bundle is exploratory AI-assisted work: its use in a competition
submission depends on the STEM Fellowship terms (§6.2) and on the students' own reasoning and writing.
