# C · Ordered integration brief for Claude Code

## Paste this prompt after unzipping the handoff

> Use the attached Jasper Round 5 kit as internal research and engineering evidence. Read C-Claude-Code.md in full, then A-Verification.md, B-Science.md and REPRODUCE.md. Verify MANIFEST.sha256 before running anything. Compare the current main and open PR heads to results/versions.json. Work only in isolated development branches and separate output paths. Follow packages 1–7 below. Apply patches only to the stated bases. Re-run the checks and show the before/after evidence. Preserve original data, archived runs and negative results. Keep new-fire outcomes inaccessible. Do not change the primary endpoint, manufacture student approval, merge, deploy, contact others or draft submission prose. Return a concise change ledger with paths, exact SHAs, test results, numerical deltas, outstanding failures and team decisions. Stop when the sign-off conditions are met.

## 1 · P0 · Snapshot before integration

**Base** main eecbe11136442d0ef8fb4d3b7966fac09ec85e91. Inventory `site/data/`, `experiments/results/eight_visits/`, `release/{claims.json,pins.json,tolerances.json,archive/}` and `data/derived/v3/`. Compare diff paths from `results/paths*.txt`. Preserve immutable external copies of the original scores, candidate list, oracle witnesses, SEAL and manifest. Do not put temporary outputs into production folders. Newer upstream changes require a port with reviewed diffs.

**Accept** all 302 input hashes unchanged, previous rc2 and rc3 snapshots intact, current 29-file site identity recorded, branch parents identified. The claim register currently has 24 entries. A different count must have an explained provenance. See `audit.py` and `results/versions.json`.

## 2 · P0 · Release identity and safeguards

Depends on 1. Check and apply `release.patch` and `hardening.patch` on the main-based branch. First updates `README.md`, `manuscript/README.md`, `release/CHANGELEDGER.md` and `.github/workflows/rebuild.yml`. Second modifies `experiments/confirmation/freeze.py`, `experiments/visit_budget.py`, `site/js/{data,visits}.js` and adds `tests/test_round5.py`.

- Confirm both issue and reveal response bytes against the static manifest. A displayed seal alone accepts mutated payloads. Reproduce delayed reset, same-seal edits, successful retry and GeoJSON download with `browser.cjs`. Keep server delivery HTTPS or localhost for Web Crypto. Preserve four holes, fallback and upper-bound metadata.
- Only solver status 2 justifies abstention. Recompute `experiments/results/eight_visits/budget.csv` in isolation and version the new oracle examples. Binary membership tie resolution is deliberately different from a tiny score penalty. Run `oracle_check.py`. Require 24/24 stable under permutation, all hit counts preserved and identical selected sets on a second canonical build. Expect 22 differing witness lists from the archived Linux CSV on this fixture. No oracle outcome in the pre-reveal page.
- Freeze schema 2 binds types and test mode. Document new requirements in `experiments/confirmation/README.md`. Require URI, version, dated release evidence, measured finite overlap, actual Boolean exclusion and mask digest for positive overlap, and a training cutoff even for earlier models. Keep v1 archives immutable. Check formal evidence and mask bytes separately. Never pass synthetic mode for a real study.

**Tests** `python -m pytest -q`, claims check, export suite, browser checks and strict rebuild. Expected on the audited branch after main patches is 145 passed, one skipped and one deselected on this host. Different test counts need a reason.

## 3 · P0 · Resolve the two open PRs independently

Depends on 1. Never apply these branch patches directly to unmodified main.

**PR #4** base cae1eca78d225d11b7d31612d29873d209be0c75. Use `pr4.patch` on a copy of that head. Affected paths are `experiments/followups.py`, `experiments/results/followups/{README.md,confirm.json,seed_distance.json,transfer_std.json}` and `release/{claims.py,claims.json,pins.json}`. Refit with 3,922 eligible reference rows, only then score 3,917 verified rows. Reject duplicate/missing IDs. Keep the full-ten transform exploratory. Require all-z AUC .699408, Brier .180771 and approximately 24.30% flagged. Distinguish calibration from ordering.

**Review the candidate pin explicitly.** The first check correctly failed after normalization changed. Only TRANSFER-C22-SEVZ-AUC moves, .6871429087 → .6872151255, with its corresponding interval and corrected vintage. The old value belongs to the verified-only distribution. Keep a ledgered snapshot, do not blindly refresh pins. Strict JSON must parse the low-severity empty near group as null, with n_near=0 and estimable=false. Verify raw and adjusted R² separately. Run the three follow-up commands and `tests/test_followups.py tests/test_claims.py`. The isolated updated branch passed 15 tests and claims check. Rebuild the register on the actual integrated SHA and review every diff before acceptance.

**PR #6** base 2e53f2c71fab13a69587fa3f3819017b829ea827, originally split from rc3. Port only the notebook, script, archived predictions and test, reconcile `manuscript/README.md` with package 2. Apply `pr6.patch` to `notebooks/first_full_run.ipynb` on that branch. It pins a source SHA and isolates output, tested for syntax. The local runner was executed. Hosted Colab remains untested. Distinguish `tests/test_first_full_run.py` checking archived logs from a new 83/86 rerun. Retain the three RF discrepancies and the 27,448-ID comparison. Never rewrite historical reference values to force a pass.

## 4 · P1 · Package the scientific evidence

Depends on 1 and branch reconciliation for published numbers. Place the selected Python modules under `experiments/round5/`, tabular evidence under `experiments/round5/results/`, with the kit README, source hashes and methods beside them. Preserve `experiments/round4/`. Keep large public crops as versioned research inputs outside the default web payload. Use `check_evidence.py`, `Evidence.ipynb` and independent checks on at least one pair and one score. Do not train on result tables.

Accept 542 history pairs across 58 blocks, 894 Landsat rematches and the same-pair placebo. Report both weighting schemes. Record the failed illumination trial. State Equation 1, adjust the seed-distance interpretation and retain the simple intercept-only transfer benchmark. Never replace the production ratio target or promise a benefit for the eight-visit rule. Do not inflate the claim count by registering every exploratory comparison.

## 5 · P1 · Make the paired evidence inspectable

Depends on 2 and 4. `viewer.patch` modifies `site/index.html`, `site/css/app.css` and `site/js/app.js`. Copy the separately supplied `Slope-Lab.html` to `site/Slope-Lab.html`. The patch provides the Methods entry and terrain fallback. Regenerate with `viewer.py` plus `viewer.html.in` after reproducing the evidence. Keep the extra file off the initial request path. Do not embed it in the sealed visit flow.

**Accept** three-engine 390/1200 px checks, keyboard controls, no page overflow, explicit missing values, N/S reversal, model-error layer and measured DEM profile. Test main with EOX unavailable using `fallback.cjs`. Require local hillshade, no stranded loading mask and working link. Retest real site navigation, map interaction, accessibility and phone preview. Check the rendered difference sign against stable source IDs. The fixture tests do not substitute for end-to-end production smoke tests.

## 6 · P1 · Prepare, then stop at the blind boundary

Depends on student decisions D. `preflight_geo.py`, `Third-fire.md`, `results/design.draft.json`, `results/exclusion.csv` and mask TIFFs are development artifacts. Metadata exploration is restricted to pre-fire and first-summer windows. Require a separate reviewed protocol, maturity checks and student custody before any new-fire outcome access. Do not turn the draft into an approved plan. If historical evidence is unavailable, leave this track open and finish internal sign-off.

## 7 · P0 · Final gate

After 2–5 run the commands in REPRODUCE.md. Require a strict 14-file canonical comparison, unchanged original data, exact visit fingerprints, valid manifest, verified threshold and claim crosswalk, browser and export passes and the full outside-manifest oracle comparison. `parity.py` propagates failure. No new general JSON tolerance. Record native differences separately. Compare the staged output to its own reviewed release candidate, and separately to the previous release with a path-level explanation. Submit a release diff, source/version manifest, scientific change table, AI assistance log and open decisions. No deployment or historical rewrite.

