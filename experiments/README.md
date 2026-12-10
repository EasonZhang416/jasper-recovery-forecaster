# Experiments

## Historical (not rerun for round 3)

`feature_tests.py`, `gbm_tuning.py` and their outputs (`feature_tests_log.txt`, `feature_tests.csv`,
`gbm_tuning_log.txt`, `gbm_tuning.csv`) are **historical**. They were last run on GitHub Actions at
commit `e3a1258` (Python 3.11.18, 9 Dec 2026), before data version v2's heat-load correction and
before round 3's outcome-support data (v3). They chose the predictor set and the boosting settings using
the same 10 spatial block folds that report the headline AUC, so the headline is not an untouched outer
score for that choice. Round 3 does not tune anything: `challengers.py` uses fixed settings and
the same folds for every method, so its table compares methods on equal terms, and the hyperparameter
choice made in December remains a known optimistic bias (listed in `release/CHANGELEDGER.md`).

To rerun them on corrected inputs, add the label `run-experiments` to a pull request (see
`.github/workflows/rebuild.yml`), commit the new logs, and remove this paragraph.

## Round 3

| Command | What it does | Output |
|---|---|---|
| `python -m experiments.challengers experiments/results` | WP6 challenger table on identical rows and folds: three endpoints, simple benchmarks, ablations, buffers, strips, residual Moran's I, aspect matching, heat OLS, seed contrasts, RBR | `results/challengers.json`, `results/challengers_table.csv`, `results/folds.csv` |
| `python -m experiments.dated_replay audit > experiments/results/dated_audit.json` | WP4 historical diagnostics (22/156/507, 981/38/11, patch counts) | JSON on stdout |
| `python -m experiments.dated_replay prepare/issue/lock/score` | WP4/WP5 sealed issue-date replay (see `release/CHANGELEDGER.md` for the full sequence) | run directory |
| `python -m experiments.verify_eight_visits RUN_DIR OUTCOME_DIR` | Independent reconstruction of picks, outcomes, travel and random baselines | exit 1 on any mismatch |

Everything labelled EIGHT-VISIT-C22 is **exploratory**: Chetamon has influenced development, the
survey objective, patch definition and test fire are not yet approved by the team, and the result
must not be reported as confirmatory.
