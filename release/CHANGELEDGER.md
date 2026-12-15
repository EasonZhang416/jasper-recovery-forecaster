# Change ledger

- **Round 5 candidate** (15 Dec 2026): branch `claude/project-thread-vhlep2` on top of `eecbe11`, pull request #7 for review. **Not merged, not deployed.** Same 14 data files as `eecbe11`. See "Round 5" below.
- **Live release on 14 December 2026**. PR #5 merged as `eecbe11136442d0ef8fb4d3b7966fac09ec85e91` and deployed `rc4-candidate` (data v3) in [Pages run 49307640259](https://github.com/easonzhang416/jasper-recovery-forecaster/actions/runs/49307640259). The comparisons below describe the pre-merge review against PR #3.
- **Previous release `rc3-candidate`**: main `5cdd0399cc6ef87972247178d3f1d4f405c468b7` (squash of PR #3, tree
  `c6659ffe…`, identical to PR #3 head `54b7c14`), deployed to GitHub Pages on 10 Dec 2026 (Pages run 48632530534
  failed, 48633820314 succeeded). That snapshot says `rc3-candidate`; there is no git tag. Its seals, manifests
  and scores are archived unchanged in `release/archive/rc3-5cdd039/`. The Round 3 section below was written before
  that deployment; where it says "not merged, not deployed", read "deployed 10 Dec 2026 as 5cdd039".
- **`rc2-2026-12-10`** (`3a5fa8a`, PR #2): dated snapshot in `release/archive/rc2-2026-12-10/`.

## Round 5: integration of the independent-verification kit (14–15 Dec 2026)

Branch `claude/project-thread-vhlep2` from main `eecbe11` (live `rc4-candidate`). **Not merged, not deployed.**
Kit `Jasper-Round-5-Claude-Code.zip` SHA-256 `70be6da3…e404`: 177 of 177 `MANIFEST.sha256` entries OK. Its
`results/versions.json` matched the repository before anything was touched: main `eecbe11…` (tree `7f64b9a…`),
PR #4 head `cae1eca…`, PR #6 head `2e53f2c…` (merge base `5cdd039`), 24 claims on main, 30 on PR #4. Environment as Round 4
(Python 3.13.18, Linux x86-64, `requirements.txt`, 4 cores, Node 22.23.5, Playwright 1.63.0, Chromium only).

### Package 1: snapshot

| Check | Result |
|---|---|
| Original package, 302 files | 302/302 SHA-256 identical to `experiments/round4/package-inventory.csv` and the kit inventory; no missing or extra files |
| Live site, 29 assets | fetched 14 Dec 23:40 UTC: 29/29 byte-identical to `eecbe11` and to the kit's `versions.json` |
| Previous snapshots | `release/archive/rc2-2026-12-10/`, `rc3-5cdd039/` unchanged (`test_archived_release_is_unchanged`) |
| New snapshot | `release/archive/rc4-eecbe11/`: site JSON, 29 site digests, full `experiments/results/eight_visits/` (SEAL `4a5ffe19…`, pre-canonical `budget.csv`); checked by `tests/test_round5.py`. External copy of `site/data`, eight-visit results, `release/{claims,pins,tolerances}.json`, `release/archive/`, `data/derived/v3` kept outside the repo (56 digests). |
| Baseline tests at `eecbe11` | 135 passed, 1 skipped, 1 deselected; claims OK (24) |

### Package 2: release identity and safeguards (`release.patch`, `hardening.patch`, applied as delivered)

| Change | Files | Evidence |
|---|---|---|
| Release text: rc4 live since 14 Dec, rc3 previous | `README.md`, `manuscript/README.md`, `release/CHANGELEDGER.md` (top), `.github/workflows/rebuild.yml` | text only |
| Visit files checked against the manifest SHA-256 (issue and reveal bytes); stale reveal discarded on reset | `site/js/data.js`, `site/js/visits.js` | Chromium `browser.cjs`: same-seal edited reveal **displayed 1 → 0**; reset during a pending reveal **"could not be loaded" → "0 of 8 picked"**, retry works; valid reveal + GeoJSON 195 features, 4 holes. Detects corruption or mixing, not an origin that replaces manifest and data together. Web Crypto needs HTTPS or localhost. |
| Only solver status 2 (proven infeasible) abstains; other solver failures raise | `experiments/visit_budget.py` | `test_timeout_not_abstention` |
| Canonical oracle: maximise count, then hits, then exact binary preference for earlier sorted IDs (14-bit chunks) | `experiments/visit_budget.py`, `experiments/results/eight_visits/budget.csv` | `oracle_check.py`: 24/24 identical under permutation, all hit counts unchanged, **22 witness lists change** vs the archived CSV (as the kit predicted). `budget.csv` recomputed in a temp dir: only `feasible_oracle` rows, only `patch_ids`/`mean_road_m`; SEAL, scores, patches, outcomes byte-identical. Old file in `release/archive/rc4-eecbe11/`. |
| Freeze schema 2 (typed strict-JSON envelope, synthetic flag, URI/version/evidence, finite measured overlap, Boolean exclusion + mask digest, model training cutoff) | `experiments/confirmation/freeze.py`, `experiments/confirmation/README.md`, `tests/test_round5.py` | 10 new counterexample tests; schema 1 archives untouched |

Full suite after package 2: **145 passed, 1 skipped, 1 deselected** (= the kit's expected count). After packages 3–5 (extra
archive, Slope Lab, evidence-identity and first-full-run tests): see "Final gate".

### Package 3: the two open PRs, each on its own base

**PR #4** (`cae1eca`), `pr4.patch` applied on a separate checkout and committed locally as `round5/pr4-candidate`
(`33bd456`); a git bundle and patch are in the project files. It is **not** pushed to the PR #4 branch: that needs the
owner's go-ahead. Linux rerun of `confirm`, `q2_robust`, `seed`, `transfer_std` before and after, each into a fresh folder:

| Quantity | Before (`cae1eca`) | After (patched) | Kit target |
|---|---|---|---|
| all-z transfer AUC / Brier | .699288 / .180710 | **.699408 / .180771**, 24.3% flagged | .699408 / .180771 / ≈24.30% |
| Normalisation reference | 3,917 verified rows | **3,922 issue-eligible rows**, IDs unique, 3,917 scored | 3,922 → 3,917 |
| TRANSFER-C22-SEVZ-AUC (dnbr_z) | .6871429087 | **.6872151255** | same |
| Q3 "adjusted R² gain" | .048919 (raw gain, mislabelled) | raw .048919; adjusted base .195818, with moisture .244724, **gain .048906** | .195818 / .244724 / .048906 |
| Low-severity near group | 5 `NaN` tokens (invalid JSON) | `null`, `n_near=0`, `estimable=false`; 0 NaN | same |

Patched outputs agree with the committed patched JSON to < 3×10⁻¹¹ (environment fields aside). `tests/test_followups.py`
+ `tests/test_claims.py`: 15 passed before and after; claims check OK. The register was rebuilt on the patched tree:
it differs from the kit's `claims.json` only in `generated_from_commit` and < 2×10⁻¹⁵ in SEED-OLS-J24 and
SEED-OLS-J24-ADJDEFICIT. **Pin review needed:** only TRANSFER-C22-SEVZ-AUC moves (value and vintage wording
"retrospective covariates, initial burn assessment"); the first check failed as intended before the pin moved. The old
value belongs to the verified-only normalisation and stays in `release/pins.json` history at `cae1eca`.

**PR #6** (`2e53f2c`, base `5cdd039`): `pr6.patch` applied to the notebook only (source pinned to `2e53f2c` and asserted,
output in a fresh temp dir); cells parse. Ported onto this branch: the patched notebook, `manuscript/first_full_run.py`,
`manuscript/legacy/outputs/archive_2026-12-08/q4_preds.csv.gz`, `tests/test_first_full_run.py`; `manuscript/README.md`
reconciled. The archived-log test finds 86/86. A **fresh** rerun (`--package … --with-q1`) on Linux matched **86/86**, logs
identical, `shap_imp.csv` byte-identical, `q4_preds.csv` within 3×10⁻¹⁶ (27,448 IDs in order). The kit's macOS rerun was
83/86 (legacy Chetamon RF AUC .595→.596, precision .279→.280, F1 .408→.409); those stay on record, references unedited.
Hosted Colab untested.

### Package 4: scientific evidence (`experiments/round5/`)

Kit scripts, reports A–F, tables, logs, 30 public Landsat L2 clips (research inputs, not web payload) and patches, all
byte-identical to the kit (`SOURCE-MAP.csv`, checked by a test). `experiments/round4/` unchanged. No claim added (still 24
on this branch). Linux rerun of all ten research scripts from inputs: 89/106 result files byte-identical; 16 differ by
float noise only (≤ 2.7×10⁻⁷); `alternative_control.csv` up to 3.7×10⁻⁴ per cell, its reported counts identical
(47,126 / 46,682 / 45,570; max |Δ| .02944; 92 labels). Regenerated `Slope-Lab.html` byte-identical. `check_evidence.py`
6 passed. Independent recomputation outside the kit code: pair N #21983 / S #21792 (Sentinel −.0833259036, Landsat
−.1209770758, all four calipers met) and transfer issue-z (Brier .180771, AUC .69941, 24.30% flagged) match exactly.
Kept as reported: both weightings (Landsat history design +.0562 per pair, +.0161 [−.0101, .0394] per block), the
same-pair placebo (+.00712), the rejected SCS+C trial, Equation 1, the seed decomposition, the intercept-only transfer
benchmark and the null eight-visit result.

### Package 5: Slope Lab and map fallback (`viewer.patch`, `site/Slope-Lab.html`)

Methods link ("opens on demand", 2.1 MB, not requested before the click), satellite-tile failure falls back to local
hillshade terrain with a status message. Chromium: `browser.cjs` lab at 390 and 1200 px (next pair, model-error layer,
keyboard rotation, Landsat design, reversal, no horizontal overflow, 0 script errors); `fallback.cjs` 9 aborted tiles →
terrain + message, hillshade loaded, lab 0 requests before click, 1 after, "542 pairs · 58 blocks". On `eecbe11` the
fallback check times out (no message), as expected. Repo site checks: axe serious/critical 0, console errors 0 (one
external link, s2maps.eu, unreachable from this sandbox: warning only); export checks pass. Tests check the lab's hash,
that it has no network URL, that `index.html` does not load it, and that every pair's N−S value and sign match the
evidence tables by cell ID. **WebKit and Firefox are not installed here: untested.** No human accessibility review.

### Package 6: third fire (stopped at the blind boundary)

Only the kit's development artifacts were reproduced: `preflight_geo.py` (metadata only, no outcome or asset URLs)
regenerates `design.draft.json` byte-identically (`student_approval: null`, status `DRAFT_NO_OUTCOMES`) and the three
exclusion masks pixel for pixel. Two findings for the protocol review: (1) the mask **file** SHA-256 differs between
macOS and Linux although pixels, transform and CRS are identical, so `mask_sha256` must refer to the exact archived file
(or the protocol should digest the decoded array); (2) the draft's evaluation line says "paired S minus N" while every
Round 5 estimate is N minus S. No catalogue refresh, no new-fire outcome access, nothing approved.

### Package 7: final gate (15 Dec 2026, Linux x86-64, Python 3.13.18, the canonical environment)

| Gate | Result |
|---|---|
| Full suite on this branch | **151 passed, 1 skipped, 1 deselected** (145 after package 2, + rc4 archive, oracle-witness scope, Slope Lab hash/self-containment, Slope Lab signs, evidence identity, first-full-run archive test) |
| Claims | `python -m release.claims check` OK; still 24 claims, no pin changed on this branch |
| Strict canonical rebuild | fresh clone of this branch, `JASPER_OUT=… python -m pipeline.run` (19 min alone on 4 cores): **14/14 files identical** to its own committed `site/data` (`compare --strict` exit 0) and **14/14 identical to `eecbe11`** (the previous release) |
| `parity.py` (kit) | exit 0: 0 changed array values in `risk.bin`, 0 changed `report.json` fields |
| Outside the manifest | rebuilt `experiments/results/eight_visits/` byte-identical to the committed files, including the new `budget.csv`; `oracle_check.py` 24/24, 0 production budget rows changed |
| Original data | 302/302 package files unchanged; `upstream.build_v3` regenerates the six v3 products identically (only the kernel build string in `VERSION.json` differs) |
| Visit fingerprints | SEAL `4a5ffe19…`, issue/reveal SHA-256 equal to the manifest; unchanged since `eecbe11` |
| Browser and exports | see package 5 (Chromium only) |

**Native (non-canonical) differences, recorded separately:** the kit's macOS ARM64 rebuild failed strict comparison
(`risk.bin` 5,019 `p_rf` values ≤ .0075; `report.json` 143 RF-only fields: classifier.rf 131, regressor.rf 3,
transfer.class_rf 8, transfer.reg_rf 1) and its oracle witnesses differed in 5 of 144 rows before the canonical
tie-break. None of these reproduce on Linux. `release/tolerances.json` and the comparator are unchanged: no new
tolerance was added. Their low-level cause on macOS is still not isolated.

Path-level diff of this branch against `eecbe11` (no file under `site/data/` changes):
`README.md`, `manuscript/README.md`, `release/CHANGELEDGER.md`, `.github/workflows/rebuild.yml` (release text);
`experiments/confirmation/{freeze.py,README.md}`, `experiments/visit_budget.py`, `experiments/results/eight_visits/budget.csv`,
`site/js/{data,visits}.js`, `tests/test_round5.py` (safeguards); `release/archive/rc4-eecbe11/` (new snapshot);
`manuscript/first_full_run.py`, `notebooks/first_full_run.ipynb`, `manuscript/legacy/outputs/archive_2026-12-08/q4_preds.csv.gz`,
`tests/test_first_full_run.py` (PR #6 port); `experiments/round5/` (evidence); `site/{index.html,css/app.css,js/app.js,Slope-Lab.html}` (lab + fallback).

### Round 5: AI-assistance log

The kit (scripts, reports, patches, Slope Lab) was produced by an AI-assisted audit. This integration (Claude Code,
14–15 Dec 2026) applied the five patches unchanged, wrote the rc4 archive, the extra tests, `experiments/round5/README.md`,
`SOURCE-MAP.csv`, the schema-2 section of `experiments/confirmation/README.md`, the first-full-run section of
`manuscript/README.md` and this ledger, and ran every check listed above. No student approved anything in this round.

### Round 5: still open (team decisions only the group can make)

1. **What the project defends** (primary question and endpoint): matched slopes with geographic sensitivity, the
   predictive model, or field support. Determines the demo, claims and the Slope Lab's place in the story.
2. **PR #4 candidate pin** TRANSFER-C22-SEVZ-AUC .6871429087 → .6872151255 (and vintage wording): accept or reject the
   reviewed change, then decide whether to push `round5/pr4-candidate` to PR #4.
3. **Third fire and custodian**: Sparks Lake (K21001) first, White Rock Lake fallback, or no blind claim; name a student
   custodian; approve estimand (fix "S minus N" vs N minus S), exclusions, missingness, success rule and how the mask is
   digested, before any outcome access.
4. **Meaning of a field visit** (demo, representative survey or rare-patch detection). The eight-visit rule showed no advantage.
5. **Stewardship** of `data/derived/v2/inat_postfire_research_cells.csv` (individual records): keep with verified rights,
   replace with aggregates, or a history review.
6. **Submission ownership and AI use** (§6.2): who reruns and explains which analysis, what is disclosed, and whether
   to ask the organisers in writing about AI-developed tools.
7. Release name/tag, merge and deployment of this branch.

## Round 4: inputs and identities (task 1)

| Input | Identity | Check on 11 Dec 2026 |
|---|---|---|
| Round 4 ZIP | 82 entries, `MANIFEST.sha256` | 81 of 81 listed files OK (`sha256sum -c`) |
| Base | main `5cdd039`, tree `c6659ffe…` | equal to the audited SHA and tree in `provenance.json`; no commits on main since; PR #4 (`a02282c`) open and separate |
| Live site | 29 assets | all 29 fetched from GitHub Pages match `results/deployment.json` and `5cdd039` byte for byte |
| Data version | v3 (`data/derived/v3`) | `python -m upstream.build_v3` from the original package: every output identical except the environment line of `VERSION.json` (kernel build string); that file was restored |
| Original package | 302 files (`package-inventory.csv`) | 302 of 302 SHA-256 identical, no missing or extra files |
| Tracked repo inputs | 23 digests in `provenance.json` | 23 of 23 identical |
| Patch base | `visits.patch` against `5cdd039` | `git apply --check` clean |

Environment (canonical): Python 3.13.18, Linux x86_64, `requirements.txt` (numpy 2.4.6, pandas 3.1.2, scikit-learn
1.9.1, scipy 1.17.1, shapely 2.2.0, pyproj 3.7.2, rasterio 1.4.4), 4 cores; Node 22.23.5, Playwright 1.63.0 with
Chromium (Firefox and WebKit not installed in this environment).

## Round 4: what changed

| # | Change | Files | Kind | Evidence |
|---|---|---|---|---|
| 2a | Patch geometry kept whole in the issue file (`geometry`: Polygon/MultiPolygon, holes), old `ring` kept as display fallback | `pipeline/run.py`, `site/js/visits.js` | E | 195 geometries match the source to < 1e-5°, 4 with holes; MultiPolygon regression test |
| 2b | Canonical polygon order and winding (exterior CCW, holes CW) before serialization | `experiments/eight_visits.py` | E | canonical-geometry digest of `patches.geojson` before and after the patch: `3f435c16…` both; raw bytes differ |
| 2c | Lock file created exclusively; scoring recomputes the lock digest and re-checks membership, spacing and budget | `experiments/dated_replay.py` | E | second lock refused; edited IDs with the original digest refused; valid lock scores (`check_patch.py`, `tests/test_round4.py`) |
| 2d | Road distance north of 53.1 N is an **upper** bound for the same complete network (was "lower") | `experiments/eight_visits.py`, `site/js/visits.js` | W | export property `road_distance_is_upper_bound` replaces `road_distance_is_lower_bound`; export now `export_version: 2` with a change note; archived downloads keep version 1 |
| 2e | Site refuses an outcome file whose seal differs from the issue file | `site/js/visits.js` | E | `browser_patch.cjs`: mixed-release reveal refused; download keeps 4 holes |
| 2f | Column wording: "mean percentile among early-green cells of the same severity"; "Heat, seed-distance and severity rule" for the arithmetic risk heuristic | `site/js/visits.js` | W | |
| 3a | Field rates with separate denominators: requested, selected, verified, hits, misses, unverified, abstentions; `yield_per_requested`, `precision_selected`, `precision_verified` (null when undefined). `precision_at_budget` (it was hits/selected) is retired | `experiments/eight_visits.py`, `dated_replay.py`, `verify_eight_visits.py`, `pipeline/run.py`, `site/js/visits.js` | E | fixture budget 8, 2 selected, 1 useful → 1/8 and 1/2; 0/8 and 2/8 retained; independent verifier recomputes the rates |
| 3b | Constraint-matched comparison: severity, proposed, risk-only and random (200 integer programs per cell) vs the reveal-only feasible oracle and the unconstrained "any K" ceiling, on identical K, spacing, coverage and mean-access cap; abstention when K is infeasible | `experiments/visit_budget.py` (new), `experiments/results/eight_visits/budget.csv` | N | all 54 rows of the package's `budget.csv` reproduced exactly; default (K 8, 500 m, all patches): severity 1, proposed 0, feasible oracle 3, random 0.23, any-K ceiling 7 |
| 4a | Headline transfer model and rows C/D carry one model ID and threshold ID (`jasper_oof_cutoff_main`, alias `jasper_oof_cutoff_corrected_heat`) | `pipeline/transfer.py` | E | values unchanged: 0.3837, 2,551 of 3,917 flagged, IDs `b4385c18…` |
| 4b | Registered headlines and vintages pinned (`release/pins.json`, `python -m release.claims pin`); every claim has an `endpoint_family`; ASPECT-MATCH-J24 is displayed with its quality-adjusted interval; new retired wording (AI early warning, "information available in fall 2024", hot-slope mechanism, inputs "available at the issue date") | `release/claims.py`, `claims.json`, `pins.json`, README block | E/W | moving any headline, vintage, endpoint family or the transfer decision fails CI even after `claims build` |
| 4c | Release identity: `rc4-candidate`, corrects `5cdd039`; README release table; manuscript README; site ASOF sentence says "not a dated replay" | `pipeline/config.py`, `README.md`, `manuscript/README.md`, `site/js/app.js`, `DECISIONS.md` | W | |
| 4d | External report discrepancy list (cover, working title, ecological conclusion, competition-rule passage) | `release/pdf-discrepancies.md`, `release/crosswalk.csv` X21–X24 | W | students decide wording |
| 4e | v2 observation-level plant file `data/derived/v2/inat_postfire_research_cells.csv` (930 records with observer login, licence and cell; SHA-256 `0a300dee…`) **is present in the current main tree (`5cdd039`) and in history since `3a5fa8a`**. Not removed or rewritten; stewardship is a team decision | `README.md` | W | |
| 5 | Round 4 reference package kept as delivered (scripts, results, reports, prototype) + an independent metric check | `experiments/round4/` | N | byte-identical to the ZIP manifest (test); `independent_check.py`: pooled OOF AUC 0.90857 vs 0.9086, fold min/max 0.87695/0.93684 vs 0.8769/0.9368, Chetamon AUC 0.6994 = 0.6994, 2,551 flagged, hash match |
| 6 | Confirmation preflight (`freeze.py`), protocol template, placeholder guard, overlap rule | `experiments/confirmation/` | N | synthetic tests only; refuses outcomes, late assets, immature targets, backdated models, held-out leakage, unexcluded overlap, template values |

## Round 4: seals and release comparison

| | Deployed `5cdd039` | This branch |
|---|---|---|
| Eight-visit issue seal | `3d5877355c7c27911b91df6bebe640fdecbcc04ba0f9f4e8c17f6e1848e6cb9e` | `4a5ffe1990fb50472dc5fd3d95d835970be2e347554bb9d82d0fd60fb383d35e` (equals the seal the audit produced on macOS from the same patch: portable) |
| Pick hash | `dc25c13d…` | `dc25c13d…` (unchanged) |
| Issue cells / patches.csv / outcomes / patch outcomes | | byte-identical |
| Selector hits | proposed 0, risk-only 0, severity 2; random access .32, severity .29 | unchanged |
| `eight_visits_issue.json` size | 88,012 B | 143,357 B (full geometry added beside the ring) |

Full production rebuild (`python -m pipeline.run`, 17 min 21 s on 4 cores) then
`python -m release.compare_build compare site/data --target 5cdd039…`: **11 of 14 files byte-identical**, including
`risk.bin` (no RF drift on the canonical platform), `report.json`, `eight_visits_issue.json` and `eight_visits_reveal.json`
fail as expected. `python -m release.round4_diff` (narrow, allowlisted field comparison; nothing else relaxed) shows every
changed field is one of the intended ones and nothing else moved: report.json 45 fields (release id/corrects, threshold
IDs, eight-visit seal/rates/constrained/wording), issue 195 geometries + 195 rings that start at a different vertex
(identical after normalization) + seal + wording, reveal 20 fields. Evidence: `release/evidence/round4-release-diff.json`.

**Platform differences.** On this Linux host no RF diagnostic moved, so the audit's 143 macOS RF-only report differences
could not be reproduced here. Release generation stays on the canonical Linux environment; no new tolerance was added
and no JSON comparison was relaxed. The new seal matches the audit's macOS seal, so the canonical geometry is portable
across the two platforms tested.

## Round 4: commands

```bash
# inputs
(cd /tmp/r4pkg && sha256sum -c MANIFEST.sha256)
JASPER_PACKAGE=/path/to/Jasper_Project_Package python -m upstream.build_v3      # then git diff data/ (environment line only)
# patch
git apply --check visits.patch && git apply visits.patch
python -c "from pathlib import Path; from pipeline.run import eight_visits; eight_visits(Path('site/data'))"
python -I experiments/round4/reference/check_patch.py .
PLAYWRIGHT_MODULE=$PWD/node_modules/playwright PATCHED_ROOT=$PWD/site node experiments/round4/reference/browser_patch.cjs
# release
python -m pipeline.run
python -m release.claims build && python -m release.claims check      # `pin` only for a deliberate, ledgered change
python -m pytest -q                                                   # 136 passed, 1 skipped, 1 deselected (slow)
python -m release.compare_build verify site/data
python -m release.compare_build compare site/data --target 5cdd0399cc6ef87972247178d3f1d4f405c468b7   # 11/14 identical
python -m release.round4_diff --json release/evidence/round4-release-diff.json                        # ok
python -m experiments.round4.independent_check > release/evidence/round4-independent-check.json
node tests/site/exports.test.mjs && node tests/site/checks.mjs http://127.0.0.1:8000/ tests/check-output --no-links
node tests/site/legacy62.mjs http://127.0.0.1:8000/
```

## Round 4: still open (team decisions)

Manuscript wording and the PDF discrepancies; field protocol (observable footprint, K, spacing, cost, endpoint,
verified fraction); confirmatory fire, custodian and source-availability evidence; stewardship of the v2
observation-level file; which Round 4 experiments and whether the field-evidence prototype to maintain; release name,
tag and deployment; AI-use disclosure under STEM Fellowship §6.2. Branded Safari, Firefox/WebKit (here) and physical
devices untested.

- **Round 3 candidate `rc3-candidate`** (this section, 10 Dec 2026): branch `claude/project-thread-l1t07m`,
  pull request for review. **Not merged, not deployed.**
- **Published release `rc2-2026-12-10`**: public main `3a5fa8a6000943e49f1c2248f3651215034ef5dc` (squash of
  PR #2, tree equal to `5444b3a`). Main had not moved when round 3 started. On 10 Dec the live site's manifest and the 12
  data files it lists were fetched independently and are byte-identical to that commit's `site/data` (`python -m release.compare_build fetch …`
  then `compare /tmp/live --target 3a5fa8a…`: identical).
- The rc2 section further down is the second-audit ledger, written 10 Dec 2026 for rc2. It is kept unchanged.

Kinds of change: **S** = scientific (numbers move because the science changed), **E** = engineering
correction, **W** = wording, **N** = new experiment or check. "Before" values are from the published release
3a5fa8a (reproduced from the Round 3 evidence scripts before any code changed; logs kept outside the repo);
"after" values are from this branch's `site/data/report.json` and `experiments/results/`.

## Round 3: environment and exact commands

Canonical environment (produces the committed bytes): Python 3.13.18, Linux x86_64, `requirements.txt`
(numpy 2.4.6, pandas 3.1.2, scikit-learn 1.9.1, rasterio 1.4.4 / GDAL 3.10.3 / PROJ 9.5.1), 4 cores. CI now
uses Python 3.13. Other platforms: declared tolerances in `release/tolerances.json`.

```bash
pip install -r requirements.txt
# 0. data version v3 (additive; needs the team's unzipped Jasper_Project_Package; about 2 minutes)
JASPER_PACKAGE=/path/to/Jasper_Project_Package python -m upstream.build_v3
# 1. full pipeline (about 20 minutes alone on 4 cores; also runs the sealed eight-visit replay)
python -m pipeline.run
# 2. challengers and ecology checks (about 30 minutes; run it alone, not beside step 1)
python -m experiments.challengers experiments/results
python -m experiments.dated_replay audit > experiments/results/dated_audit.json
# 3. claim register and README block, then all tests
python -m release.claims build && python -m release.claims check
python -m pytest -q                                   # 99 pass, 1 skipped (another-build comparison), slow rebuild deselected
python -m release.compare_build verify site/data
# 4. eight-visit replay by hand (issue never sees outcomes; score verifies the seal)
python -m experiments.dated_replay prepare --issue-dir /tmp/r/issue --outcome-dir /tmp/r/outcome
python -m experiments.dated_replay issue   --issue-dir /tmp/r/issue --run /tmp/r/run
python -m experiments.dated_replay lock    --run /tmp/r/run --judge my_picks.json     # optional: {"name": ..., "picks": [patch IDs]}
python -m experiments.dated_replay score   --run /tmp/r/run --outcome-dir /tmp/r/outcome
python -m experiments.verify_eight_visits /tmp/r/run /tmp/r/outcome                  # independent; exit 1 on mismatch
# 5. legacy manuscript scripts (need statsmodels)
pip install -r manuscript/requirements-manuscript.txt
JASPER_LEGACY_DATA=/path/to/Jasper_Project_Package/data python -I manuscript/legacy/q4.py   # likewise q1, q2, q45
# 6. website (Node 22, Playwright 1.63; set CHROME_PATH to a Chromium if Playwright's is not installed)
npm ci && python3 tests/site/serve_gzip.py 8000 &
node tests/site/exports.test.mjs
node tests/site/checks.mjs http://127.0.0.1:8000/ tests/check-output --no-links
node tests/site/legacy62.mjs http://127.0.0.1:8000/
# 7. compare a rebuild or a published site with an immutable commit
JASPER_OUT=/tmp/rebuilt python -m pipeline.run && python -m release.compare_build compare site/data /tmp/rebuilt --strict --json /tmp/compare.json
python -m release.compare_build fetch https://easonzhang416.github.io/jasper-recovery-forecaster/data/ /tmp/live
python -m release.compare_build compare /tmp/live --target 3a5fa8a6000943e49f1c2248f3651215034ef5dc
```

## Round 3 summary of what moved

| Claim | Published rc2 | Candidate | Kind |
|---|---|---|---|
| Main AUC (RETRO-J24) | 0.9086 | 0.9086 (risk, explain and forecast packs byte-identical) | none |
| Fall-2024-inputs AUC (ASOF-J24) | 0.8948 | 0.8948 | none |
| Chetamon transfer AUC (TRANSFER-C22) | 0.6994 | 0.6994 | none |
| Chetamon flagged share: headline vs row C | 65.13% vs 63.80% (two cutoffs) | 65.13% everywhere, cutoff `jasper_oof_cutoff_main` = 0.3837 | E |
| Row D (initial QA) AUC | 0.7054 (labels re-quantiled) | 0.7062 with row C's labels fixed; 0.7054 kept as a named sensitivity (17 labels switch) | E |
| Locally adapted Brier | inside the transfer row | 0.1722 in its own experiment ADAPT-C22 (constant 0.1877, zero-shot 0.2811) | E/W |
| What-if moisture | flags from 200 m bands over all cells | fold-specific clipping and band support; see WP2 | E |
| Forecast challenger | none | saturating curve, k = 0.2354 (fall-2024 replay) / 0.2984 (all 70,600) | N |
| First-summer AUC 0.9785 | called a warning | UPDATE-J25, "retrospective first-summer update; never issued" | W |
| Eight-visit demo | not built | exploratory Chetamon replay: proposed rule 0 of 8 useful, severity-only 2 of 8, random 0.32 | N |

## WP1: claim register, manuscripts and exports

**Files:** `release/claims.py` (new), `release/claims.json` (generated), `release/crosswalk.csv` (new),
`README.md` (generated block "Headline results"; licence row), `site/js/text.js`, `site/js/app.js`,
`site/js/exports.js` (new), `tests/site/exports.test.mjs` (new), `manuscript/` (new: README,
legacy scripts and outputs), `pipeline/config.py` (release id, experiment IDs).

- **Register.** 24 current claims, each with experiment, fire, protocol, model/features, endpoint and units,
  population, split, prediction vintage, issue status, uncertainty method and artifact pointer; 11 archived
  legacy values with their own definitions (.881, .812, .863, .595, .873, .905, .908, .675, .9785, −.0278,
  +.070). First-summer update (UPDATE-J25) and forecast backtests (FC-*) have distinct IDs.
- **Retired wording** fails `python -m release.claims check` (run in CI): "only data available at the time",
  "thick, healthy forest", "CC0, CC BY or CC BY-NC", "issued … warning", 0.881, 0.595.
  *Before:* the site said the backtests used "only data available at the time", the NDVI glossary said
  "thick, healthy forest", and the About page and README said the plant records were CC0/CC BY/CC BY-NC.
  *After:* replay wording; NDVI described as greenness; mixed licences stated (174 kept records carry no
  open licence) with the distribution decision left to the team.
  *Independent check:* `tests/test_claims.py` plants a stale AUC, an artifact change without a rebuild, a
  mismatched data version, a transfer row scored at a different cutoff (the rc2 63.80% case), a hand-edited
  README number and five retired phrases; each fails `check`, and the clean tree passes.
- **Legacy scripts.** q1, q2, q4 and q45 (8 Dec) rerun from the package unchanged except the data path.
  *Result:* every printed number reproduced (RF .881 / LR .812; R² .577 / .403; heat −.0278 [−.0421, −.0125];
  N−S +.070 [.025, .131]; no-NBR .863; transfer .595; 930 records in 311 cells). `q4_preds.csv` equal to 4e-16,
  `shap_imp.csv` byte-identical. *Independent check:* outputs compared with the files archived on 8 Dec in the
  project folder. Not reproduced: figure images of the 8 Dec PDF (not supplied), F19, F26, F27, F28 and the
  14-item list (kept as unknown in `crosswalk.csv`).
- **Crosswalk.** `release/crosswalk.csv` lists 20 legacy claims with the PDF location from the brief, the
  replacement claim ID and the figure/section that uses it. The 8 Dec PDF itself was not available to round 3;
  page references follow the brief.
- **Exports.** CSV and GeoJSON carry stable ID (`jasper24-c{id}-E{x}N{y}`), CRS and axis order, release, data
  version, model, retrospective status, eligibility, component scores, weights, spacing, requested/selected
  counts, ties and insufficient-candidate flags. *Independent check:* `exports.test.mjs` builds both files for
  four settings (incl. 100,000 requested → 997 selected, ties), parses them and compares IDs, order and metadata.
- **Plant data statement.** The public v2 record table remains in history (not claimed removed). v3 adds
  per-clustering count tables with opaque observer keys; *check:* block, observer and cell bootstraps from the
  counts equal the record-level results exactly (only the source string differs). The tables cannot support
  joint (observer within block) resampling; that needs a governed record table.
- **Team decides:** final wording, which conclusions to submit, plant-record distribution and credits, AI disclosure.

## WP2: transfer threshold, outcome QA and scenario support

**Files:** `upstream/outcome_support.py` (new), `upstream/build_v3.py` (new), `data/derived/v3/` (new),
`pipeline/load.py`, `pipeline/cohorts.py`, `pipeline/transfer.py`, `pipeline/scenarios.py`, `pipeline/run.py`,
`site/js/app.js`, `tests/test_round3.py`.

Reproduced on 3a5fa8a before changing anything (evidence scripts `transfer.py`, `boundaries.py`):
AUC .69940, Brier .28106, constant .18772, adapted .17219; flags 63.80% (row C, in-sample cutoff) vs 65.13%
(headline, out-of-fold .3837); 3,179 seed changes; 393 low-support rows in 3,917; 17 switched labels and
AUC .70623 with old labels fixed; old scenario flags disagreeing with training-fold bands on 618 drier and
116 wetter cells.

- **One declared threshold (E).** Every transfer row stores the threshold name, origin and value beside its
  confusion matrix: `jasper_oof_cutoff_main` 0.3837 (out-of-fold 75th percentile of Jasper block-CV
  probabilities); rows A/B use their own legacy-heat fit's out-of-fold cutoff 0.3807. In-sample cutoffs
  (0.3971 / 0.4000) are printed as diagnostics only. Top-25% budget ranking is reported separately.
  *After:* headline, row C, the map pack and the UI flag the same 2,551 cells (65.13%); flagged-ID SHA-256
  `b4385c18…` stored once. *Independent check:* `test_transfer_threshold_is_one_named_value_everywhere`
  recomputes the hash from `chetamon.bin` (new `flag` and `cell_id` arrays) and compares with the report.
- **Outcome support split (E).** v3 counts finite NBR pixels per Chetamon cell for each summer. The five
  "missing" v2 outcomes have 11/12/16/17/16 valid NBR pixels for 2024 (below 20), so the 3,917 denominator
  stands on NBR support, not on the NDVI gate; initial-image QA (393 rows) is a separate filter used only by
  row D. All 3,922 eligible IDs stay in the issue registry. Exclusion cascade and QA-by-severity/aspect table
  are in `report.transfer.exclusion_cascade`, plus which rows enter each fit. *Independent check:* v3 lattice
  check (cell NBR means equal the package to 5e-6) and `load_chetamon` requires the support IDs to equal the
  eligible set.
- **Fixed endpoint (E).** Row D keeps row C's severity cut-offs: AUC 0.7062, 0 labels switched. The
  re-quantiled version is `D_sensitivity_recomputed_cutoffs`: AUC 0.7054, 17 labels switched (matches .70543
  / .70623 in the evidence). Rows A and B share one Jasper fit (legacy heat); C and D share the corrected fit.
  Each row carries threshold, recall, precision, flag share, ratio R², Brier, constant Brier and prevalence.
- **Adaptation experiment (N).** ADAPT-C22: Platt recalibration on half of Chetamon's blocks, scored on the
  other half both ways: Brier 0.1722 (zero-shot 0.2811, constant 0.1877). Labelled as using Chetamon labels.
- **Scenario fold support (E).** For each held-out fold, moisture is clipped to that fold's training range and
  band support comes from the fold's training cells in the same 200 m band (an unseen band counts as
  unsupported). Requested shift 11.678 mm and applied 11.7 mm (rounded to 0.1) are both reported, with the
  source of the common shift. *After:* drier case: 13,978 of 27,456 cells hit their fold's training bound (requested value below the
  driest training value), 8,537 lack support in their band; wetter: 362 clipped, 3,210 unsupported. Against the
  rc2 flags, 64 drier and 112 wetter cells change their "outside local range" flag; what-if probabilities are
  byte-identical to rc2 (the applied values did not change). Clip bounds include each cell's own observed
  value, so the observed case is exact (`zero_shift_exact: true`, seed zero-shift neighbour difference 0) and a
  what-if never moves a cell opposite to the requested direction; unseen bands: 0 cells; empty-band fallback =
  unsupported. Seed shifts still update the full 300/600 m neighbour means.
  *Independent check:* `test_fold_support_unseen_band_and_zero_shift` (unseen band, zero shift, out-of-range
  both directions); the card sequence below.
- **Card sequence (independent):** `node tests/site/legacy62.mjs` on the candidate, array index 62 (cell ID 88):
  `risk 38% not flagged → drier 57% flagged (as it happened 38%) → forecast 38% not flagged → back to risk 38%
  not flagged`, legend 25% / 28% / none / 25%. Same as the deployed rc2 sequence (the reset holds).

## WP3: release gates on the real data path

**Files:** `release/compare_build.py` (new), `release/tolerances.json` (new), `tests/test_release_gates.py`
(new), `tests/test_manifest_schema.py`, `tests/test_reproducibility.py`, `pipeline/load.py`,
`.github/workflows/rebuild.yml`, `.github/workflows/checks.yml`, `notebooks/rebuild_forecaster_data.ipynb`,
`experiments/README.md`.

- *Before:* the rebuild job compared manifests by checksum; the layout test compared a manifest with itself;
  a missing declared parent was skipped; rebuild triggers ignored `upstream/`, `data/derived/`, tests and the
  notebook; CI used Python 3.11 while the committed bytes came from 3.13.
- *After:* `compare_build verify` checks every listed file's size, SHA-256, array bounds, overlaps, alignment
  and stable-ID uniqueness; `compare` adds layout (file list, feature order, counts, key/dtype/scale/offset/
  nodata/length/unit), decoded values, NaN pattern and stable IDs, classifies each difference as identical,
  tolerated (declared) or failed, and writes JSON. `--target <40-char SHA>` reads an immutable commit with
  `git archive`; `fetch` downloads a published site. Missing declared parents (v1 for v2, v2 for v3, v3 files)
  fail. CI triggers include upstream, data/derived, release, tests and the notebook; checks.yml runs
  `verify`, `claims check` and the export test. The notebook keeps 8cf26f2 as the pinned example and lists
  3a5fa8a as a selectable published release.
- *Independent check:* `tests/test_release_gates.py` (11 tests) makes a scale-only manifest edit, a unit-only
  edit, a flipped byte, a truncated pack, a reversed feature order, a missing v1 parent, a changed v1 parent,
  a changed v2 source and a missing v3 file: each fails its gate; a pristine copy passes; a one-step change to
  the RF comparator is reported as tolerated while the same change to the boosted model fails. Against
  3a5fa8a the candidate reports exactly the intended differences (scenario flags, Chetamon pack, report,
  two new files); risk, explain, forecast, core, recovery and priority packs are byte-identical.
- **Tolerances.** Canonical bytes from Python 3.13.18/Linux. RF comparator ≤ .0075 (macOS evidence: 5,019
  probabilities moved); boosted models: none until downstream effects are checked. Heat-load serialisation
  1e-5 is an upstream tolerance. Heat threshold counts are computed at full precision on the forest subset in
  `data/derived/v2/heat_load_summary.json` (Jasper 6,883 > .001 and 3,117 > .01; the 5-decimal CSV over all
  29,121 rows gives 7,195 / 3,190, which is where the audit's 3,190 came from).
- **Historical logs.** `feature_tests` and `gbm_tuning` outputs are labelled historical in
  `experiments/README.md` (run at e3a1258 before v2; tuned on the reporting folds). Round 3 tunes nothing.
- **Fixtures.** The two optical fixtures are unchanged; no third fixture was added (no specific failure case
  needed one).
- **Browser:** Chromium only (Firefox and WebKit are not installed here). `checks.mjs`: axe serious/critical 0,
  console errors 0, all behaviour checks pass, including the new eight-visit flow.

## WP4: issue-date boundary

**Files:** `experiments/issue_time.py` (new; the brief names `upstream/issue_time.py`, placed with the
experiment driver because it needs no package data), `experiments/dated_replay.py` (new), `pipeline/cohorts.py`.

- Availability inventory for every Chetamon column (product and earliest public date). Late or undated inputs
  raise `LateInputError`; the 2 km block ID is grouping-only (never a predictor or selector).
- Cross-fire time boundary: a transition from another fire enters only if its target summer was public by the
  issue date; the test fire's own transitions never enter. Positive and negative tests in `test_round3.py`
  (incl. an older fire whose 2025 outcome became known after the issue, and the day-before boundary).
- `prepare` splits the archive into an issue directory and an outcome directory with a QA reason for every
  eligible ID; `issue` reads only the issue directory and the road map and writes a sealed manifest (input
  hashes, protocol, patches, picks, random seeds, pick hash); `score` refuses a changed seal.
  *Independent check:* `test_issue_runs_with_outcomes_physically_absent`,
  `test_changed_or_deleted_outcomes_leave_issue_outputs_unchanged` (issue files byte-identical),
  `test_score_refuses_a_tampered_seal`.
- **Portable seal (E, after the PR opened).** The first CI rebuild on PR 3 matched every pack but not the
  eight-visit seal: the sealed CSV/GeoJSON/manifest bytes carried full float precision, and the last digits of
  road distances differ between machines. The sealed files now store floats at 10 significant digits
  (`SEAL_DIGITS` in `dated_replay.py`; `issue_time.py` prepare does the same). Picks, hits, scores and random
  draws are unchanged; mean travel distances move by under 0.001 mm. *Independent check:* the CI rebuild job
  (`compare_build compare --strict`) on the pushed commit, plus `verify_eight_visits.py` (0 mismatches).
- **Historical diagnostic reproduced:** 22 Jasper cells knowable at a fall-2024 issue were omitted; 156
  labelled cells lie within 300 m and 507 within 600 m. All 22 belong in a dated universe (forest 2021, pass
  the 2023/2024 image rule) and in neighbourhood counts, and would carry a missing-outcome reason at scoring
  (no clear 2025/2026 view). The perimeter defining the universe (NBAC 20260513) is itself a later product.
- **What can run today:** only the exploratory Chetamon replay (issue 31 Oct 2023). A confirmatory run needs
  an unopened fire, an archived issue-date perimeter, mature outcomes and the team's locked protocol.

## WP5: eight-visit experiment (EXPLORATORY)

**Files:** `experiments/eight_visits.py`, `experiments/dated_replay.py`, `experiments/verify_eight_visits.py`
(all new), `pipeline/run.py`, `site/js/visits.js` (new), `site/index.html`, `site/js/app.js`,
`site/data/eight_visits_issue.json` and `eight_visits_reveal.json` (new), `tests/site/checks.mjs`.

- Protocol (exploratory default, not approved): Chetamon, issue 31 Oct 2023; green signal = NDVI 2023 ≥ 75th
  percentile within initial severity; 4-connected patches (8-connected as sensitivity); visit at the patch
  medoid; budget 8; 500 m spacing between visit points; endpoint = control-adjusted 2026 NDVI deficit in the
  top quarter within severity (a proxy); useful visit = majority of verified cells; 1,000 seeded random draws.
- Patch audit reproduced: 3,917 cells / 981 early / 38 early-and-later in 11 blocks; 4-connectivity 195
  patches, 21 with any later deficit, 7 majority; 8-connectivity 128 / 17 / 5. Issue universe 3,922 cells,
  2 without a verified outcome (low 2026 support).
- **Result (honest negative):** proposed rule 0 useful visits of 8 (tour 11.2 km); risk-only 0 of 8;
  severity-only 2 of 8; random matched on access 0.32 on average (Monte Carlo SE 0.017; 95% of draws 0–2);
  random stratified 0.29. Block-bootstrap precision interval for severity-only 0–0.6. Examples: one miss and
  a case where a simple strategy won; no success and no abstention occurred, so none is shown. One fire: no
  claim across fires.
- *Independent check:* `verify_eight_visits.py` reconstructs the seal, the eight IDs per selector, random
  draws from saved seeds, outcomes, hits, travel and random distributions without importing the selection
  code: 0 mismatches. Browser: keyboard-only picking, outcomes not requested before the lock, "You" row equal
  to the reveal file, GeoJSON export without outcomes, 1.5 s delayed data, rapid route changes, 390 px phone.
- Not done: named landmarks, paired season-matched images and a north/south transect (no imagery in the site
  data); 99 of 195 patches lie north of the road map's 53.1° N edge, so their travel distance is a lower bound.

## WP6: challengers and ecology (development fire only)

**Files:** `experiments/challengers.py` (new), `experiments/results/challengers.json`,
`challengers_table.csv`, `folds.csv`, `upstream/biodiversity_counts.py`, `pipeline/biodiversity.py`.

Identical rows (27,456) and the same 10 block folds; no tuning, so the CV score is the outer score.

| Endpoint | Boosted | Logistic | No severity/ratio family | Pre/post only | Terrain/stand | Geography | Severity | Arithmetic |
|---|---|---|---|---|---|---|---|---|
| Ratio q25 (historical) | 0.909 | 0.837 | 0.854 | 0.790 | 0.780 | 0.740 | 0.611 | 0.727 / 0.732 |
| Absolute NBR 2026 q25 | 0.889 | 0.797 | 0.849 | 0.732 | 0.802 | 0.730 | 0.564 | |
| Adjusted deficit q75 | 0.912 | 0.834 | 0.830 | 0.810 | 0.774 | 0.735 | 0.617 | |

Paired 91-block differences vs boosted all exclude zero (e.g. no-severity family −0.054 [−0.067, −0.042] on the
ratio endpoint). AP, Brier, calibration, top-10/25% precision/recall/false positives in the CSV.

- **Spatial:** median nearest-training distance 400 m; 98.9% of test cells have a training cell within 1,200 m
  (shared neighbourhood covariates, not shared labels). Buffered AUC 600 m 0.887, 1,000 m 0.872, 1,200 m 0.868;
  northing strips 0.835. Residual Moran's I (rook) 0.367 over 51,312 pairs (reproduced), falling to 0.19
  (100–300 m), 0.08 (300–600 m), 0.03 (600–1,000 m).
- **Ratio edge cases:** 269 negative and 377 above-one ratios kept as computed; no denominator below 0.05;
  no ties at cut-offs.
- **Heat load:** −0.02695 per SD [−0.0404, −0.0133] (200 draws, reproduced); 4,000 draws [−0.0414, −0.0109].
  With moisture −0.029; within High and Extreme negative; pre-fire placebo −0.004 [−0.011, +0.001] (≈ 0, good).
  **Weakened:** controlling clear-view days −0.016 [−0.031, +0.00004]; leaving declining stands out −0.015
  [−0.032, +0.002].
- **Aspect (matched, exploratory):** 1,044 pairs in 70 blocks, +0.0457 [+0.0127, +0.0773] (reproduced; example
  16601/18665 −0.0207). Northern cells had 0.295 fewer clear-view days [−0.429, −0.174]; **matching them exactly
  raises the contrast to +0.066 [+0.036, +0.094]** (708 pairs, imbalance 0). Half calipers +0.057, double +0.036,
  reverse order +0.050; pre-fire placebo +0.004 [−0.0004, +0.008]. **Survived.** Unit: NBR recovery ratio.
- **Seed distance:** far minus near is positive in every severity × pine stratum (e.g. High, pine above median
  +0.137 [+0.101, +0.176]). **Reversed** relative to the seed-limitation hypothesis; likely confounded (far cells
  are interior, uniformly burned stands); not a causal estimate.
- **RBR instead of dNBR:** AUC 0.907 (no change).
- **Plant records:** 930 records, 311 cells, 207 observers; recorded cells median 70 m from a road or trail vs
  904 m for unrecorded. 207 records sit within their positional accuracy of a cell edge; without them the
  introduced share is 16.4% (lagging) vs 8.3%, so edge assignment does not drive the difference. Cluster
  intervals by block, observer and cell are in the report.
- **Open (inputs not available):** late-only or per-scene windows (5 of 11 Jasper 2024 scenes at or before the
  last hotspot; per-scene bands not in the package), season-matched Landsat, controls chosen only from
  pre-fire information, plots or repeat surveys for regeneration/invasion/treatment claims.

## WP7: forecast evidence and release

**Files:** `pipeline/forecast.py`, `pipeline/run.py`, `site/js/charts.js`, `site/js/app.js`, `README.md`.

- **Saturating curve (N):** next NDVI = current + k (pre-fire − current), one k in [0, 1] by least squares on
  each origin's training transitions; fallback to the stage increment if fewer than 200 rows or no spread.
  Fall-2024 Jasper replay: k 0.2354 on 7,844 Chetamon transitions; MAE 2025 forest 0.0913 / stage 0.0927 /
  curve 0.0988; 2026 0.0776 / 0.0762 / 0.0646 (reproduced). Paired 4,000-draw block intervals: forest − stage
  +0.00134 [−0.00271, +0.00539] (spans zero); curve − forest −0.01295 [−0.01588, −0.00997]. The curve beats
  the forest on only that one of eight origin-target rows.
- **Segments:** the cell chart shades 2029–2030 as extrapolation and labels 2027–2028 as tested at that stage
  and horizon (Chetamon fall 2024 → 2025/2026, coverage 0.863 / 0.965). Bands are per-year, not joint.
- **Wording (W):** "backtests trained only on recovery observed before each test's start date … replays, not
  forecasts issued at the time".
- **2030 refit:** 70,600 transitions, median q50 0.5338 (pack 0.534), reproduced.

## Open team decisions (nothing here is decided by this candidate)

1. Survey objective, visit/patch unit, budget, travel constraint, endpoint and an unopened test fire (needed
   before any confirmatory eight-visit run; the current one stays exploratory).
2. Plant-record distribution: keep the v2 record table public, replace it with the v3 count tables, or keep the
   records privately; observer credits.
3. Final manuscript wording and which conclusions to submit (e.g. how to report the weakened heat effect and
   the reversed seed-distance contrast).
4. AI-use disclosure (STEM Fellowship §6.2).
5. Merge, deployment and a release tag (Claude cannot create tags here).

---

# Previous: release candidate rc2-2026-12-10 (ledger written 10 Dec 2026, before round 3)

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
