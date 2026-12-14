# C · Claude Code integration brief

## Copy this prompt into Claude Code

> Use this Round 4 bundle as an internal engineering handoff for Jasper Recovery Forecaster. Start from current main and compare it to audited commit 5cdd0399cc6ef87972247178d3f1d4f405c468b7. Work in a disposable development branch. Follow the numbered tasks below in order, preserve the original datasets, and keep each scientific result attached to its exact population, vintage and endpoint. Integrate the tested repairs before proposing new model changes. Reproduce the acceptance evidence yourself. Keep new-fire outcomes closed. Leave publication, merging, deployment, field protocol and final manuscript language to the team. Return changed paths, commands, results, unresolved decisions and a release diff.

## 1 · Establish the input identities

Unpack the ZIP and verify `MANIFEST.sha256` from its root. Inspect `provenance.json` and `REPRODUCE.md`. Confirm production reports v3 and compare HEAD with the audited SHA. PR #4 was a separate open manuscript branch at inspection. Review any intervening changes before porting this patch. Create a separate output directory for the previous release and preserve its manifests and scores as immutable comparison inputs.

**Acceptance:** identify Git SHA/tree, data version, live asset digest set, base used for the patch and all input differences. Compare actual directory contents and data layout. Preserve old seals and experiment IDs with their original results.

## 2 · Integrate the tested visit fixes together

From a checkout of the audited tree run `git apply --check /absolute/path/to/visits.patch`, then apply on the development branch. It changes four application/experiment files and one regression test.

| Path | Exact change | Reason and check |
|---|---|---|
| experiments/eight_visits.py | Normalize transformed polygon order and enforce exterior counterclockwise/interior clockwise winding before serialization. Fix direction of incomplete-network road distance. | Reordering an equivalent polygon must preserve its canonical digest. Keep each interior ring. Record SHA changes after regeneration. Bound is relative to the same complete network, not to a walking route. |
| experiments/dated_replay.py | Create the prereveal lock exclusively. Recompute the saved pick/issue digest and verify membership, spacing and budget at scoring. | First lock succeeds. A second fails. Editing IDs while retaining original digest fails. A valid lock scores. The static demo remains replayable. |
| pipeline/run.py | Preserve full Polygon/MultiPolygon geometry in issue file while retaining the old ring for earlier clients. | Regenerate the issue and reveal JSONs together. All 195 geometries correspond to source IDs, including four with interior holes. |
| tests/test_round3.py | Permit the geometry field in the exact issue-only schema, validate 2D coordinates and closed Polygon/MultiPolygon rings. | Preserve an explicit outcome-free field allowlist. The shipped fixture now checks every geometry. |
| site/js/visits.js | Render holes with an even–odd SVG path, export full geometries, use upper-bound label, state early-green percentile denominator, label the risk heuristic, and reject an outcome file from another seal. | Download actual GeoJSON in browser. Four holes survive. Mixed-release fixture refuses reveal. Existing cell-ranking exports and keyboard behavior continue to pass. |

Set `JASPER_PACKAGE` to the project package. Rebuild through the normal entry point in a disposable checkout. For a quick test run `python -c "from pathlib import Path; from pipeline.run import eight_visits; eight_visits(Path('site/data'))"`, then `python /path/to/check_patch.py .`. The complete release needs `python -m pipeline.run`, `python -m release.claims build`, `python -m release.claims check`, `python -m pytest -q` and the site/export suites. Use `browser_patch.cjs` against the regenerated directory. Archive both pre- and post-patch seals. Compare Linux and macOS canonical geometry, membership, pick digests and scores before announcing portable seals. Source topology should match; site serialization permits ≤0.00001 degrees coordinate difference in this fixture.

**Compatibility:** the patch retains the previous ring as display fallback. The corrected download property is `road_distance_is_upper_bound`. Version the new export, document replacement of the old boolean, and preserve archived downloads. If an integration changes the geometry schema, retain a regression for MultiPolygon as well as the four observed holes. Never regenerate historical issue snapshots in place.

## 3 · Finish the field metrics deliberately left outside the patch

In `experiments/eight_visits.py`, `dated_replay.py`, `pipeline/run.py` and `site/js/visits.js`, expose requested, selected, verified, hits, misses and abstentions. Use distinct keys for yield per requested visit and precision among selected visits. Add verified-only precision if the team wants it, with a separate denominator. For no selected/verified visits represent undefined rates as null. For a budget of eight with two selected and one useful, the first two rates are 1/8 and 1/2. Add this fixture; retain the existing 0/8 and 2/8 results.

Use `budget.py` as the reference for a maximum feasible hit count at fixed K, spacing, allowed map coverage and cost. Distinguish “any K patches” from a feasible oracle. Label oracle output reveal-only. Compare every deployable strategy to severity and random policies on the **same** cost/coverage constraints. Identify which policy the current access-matched random draws match. Preserve credible abstention when K cannot be selected. At default Chetamon, 500 m mean access cap, severity gets one, proposed zero, feasible oracle three. Add a disconnected or insufficient-candidate fixture and a feasible exact-spacing boundary. Keep unverified outcomes in the counted universe. Never describe this retrospective outcome as observed field success.

## 4 · Reconcile release and scientific claims

Update `release/CHANGELEDGER.md`, `release/claims.*`, `release/crosswalk.csv`, `README.md`, `manuscript/README.md`, public text and release metadata to show PR #3’s actual deployment. Keep a dated historical rc2 snapshot. Join row C and headline to one model and threshold identifier; preserve .3837 and the hash b4385c18… for the 2,551 flagged cells. Distinguish two-year recovery ratio, absolute NBR, control deficit, first-summer update, later forecast, historical RF and exploratory trip policy. Generate a discrepancy list for the external PDF’s cover, working title, ecological conclusion and competition-rule passage; students write and approve their manuscript. Record the presence of the v2 observation-level file in current main and in history until the team decides stewardship.

**Acceptance:** changing any registered headline or vintage fails CI; display supported matched-aspect result and quality-adjusted interval together. Filter-fold-local QA rows retain their correct cutoffs. No release text can claim a retrospectively harmonized feature was actually available at issue date without evidence.

## 5 · Add research evidence in an experimental directory

Keep `coverage.py`, `spatial_figure.py`, `verify_transfer.py`, `common.py`, `endpoints.py`, `headlines.py`, `stability.py`, `terrain.py`, `controls.py`, `windows.py`, `survey.py`, `budget.py` and `forecast.py` as reviewed references. Port only the experiments the team chooses to maintain. Use the accompanying CSVs as comparison evidence, not input labels for a new model. Preserve the ten-feature and 43-feature protocols as separate records. Label Chetamon calibration as using local outcomes. Check stable IDs before comparison. Repeat at least one fold and one external metric independently of either implementation. The 23-row published table matches to <3 × 10⁻⁸ on this host; do not turn that observed difference into an unconditional cross-library guarantee.

Optional field evidence tab: `prototype.py` + `viewer.template.html` produce `Field-evidence.html`. Retain raster provenance, units, date, color scale, a counterexample, accessible controls and a measured DEM transect. Keep it visually distinct from the pre-reveal game. Reference package uses Pillow, rasterio and installed scientific stack. Test at 390/1200 px in three engines; cross-check the selected cell IDs against rasters. Re-run contrast/keyboard tests inside the real application after integration. Additional visual work earns priority only if it helps a judge interpret an observation or a visit decision.

## 6 · Prepare student-controlled confirmation

Port `freeze.py` and `test_reference.py` as a preflight reference. Build a manifest from independently authenticated dataset records with immutable URI/version, availability date, checksum and role. A placeholder in the approval field is for synthetic tests only. Archive the reviewed protocol and digest outside the writable run directory, have a student custodian attest the actual date, then mount held-out outcomes only on a separate authorized scoring run. Code cannot establish that a human genuinely never saw the data. Set mode to historical_replay for a model fitted today with date-eligible records. Use archived_forecast only when the actual model artifact also existed by the historical issue date. Record its real creation date and training-data cutoff; never backdate it. For October 2022, every training target must already be mature at that date. Validate the original perimeter and eligible source product, and exclude geographic overlap. Team picks the fire, endpoint, K, cost, geometry and missingness rule. Any changes after outcome access create another exploratory run.

## 7 · Return integration evidence

Report base/result SHA, changed paths, commands and versions; package inputs versus intermediate fits; regenerated scientific differences, actual old/new seals, regression results, risk/forecast/other pack comparison, and human decisions outstanding. Document failed checks and remaining data gaps. Keep the authorship/provenance log for each AI-assisted experiment. The entire bundle is exploratory AI-assisted work. Submission use depends on the competition rules and the students’ own reasoning and writing. [Organizer terms §6.2](https://www.stemfellowship.org/docs/terms-and-reimbursement)

**Ownership of work:** the independent fits, sensitivity experiments, optimization, new browser checks, prototype, freeze preflight and patch in this ZIP were developed during this audit. The original 23-row challenger table, production pipeline, published baselines, original browser suite and original issue/score design belong to the existing project. Re-execution of those components is verification, not a new original method.


## Final acceptance evidence from the completed rebuild

The unpatched macOS production rebuild took 19:18. Ten of 14 manifest-listed artifacts matched release bytes. The risk pack had a tolerated RF-only difference. Three JSON files failed the existing comparison. Inspect results/full-rebuild-comparison.json and results/full-rebuild.log before integration. Canonicalize the two equivalent ring serializations and verify the new seal across operating systems. Keep the primary model and all forecast/risk/transfer decision checks strict. For the 143 numeric report differences isolated to RF diagnostics, reproduce the platform effect and explicitly define a narrow field-level comparison or retain canonical-platform release generation. Do not relax all JSON comparisons. Re-run both manifests, the issue/reveal seal check, matched selector IDs, original primary scientific metrics and the full release comparator on the patched branch. Report any residual platform-dependent outputs.
