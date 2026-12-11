# Student-controlled confirmation (preflight only)

`freeze.py` checks a confirmatory protocol and its input inventory **before** any held-out outcome
exists on the machine, and prints a digest. Nothing here selects a fire, an endpoint, K, a cost or a
geometry: those are the team's decisions (see `experiments/round4/reports/D-Student-Decisions.md`).

1. The team writes `plan.json` from `plan.template.json`, replacing every `TEAM DECISION` value.
2. Build `inventory.json` from independently authenticated dataset records: immutable URI/version,
   availability date with evidence, SHA-256, role (`training`, `issue`, `model`), and for training rows
   the date each target became observable (`target_mature_on`). For an October 2022 issue every
   training target must already be mature by then. Validate the original perimeter and the eligible
   source product; record and exclude any geographic overlap with the held-out fire.
3. Choose the vintage honestly: `historical_replay` for a model fitted today on date-eligible records
   (record its real creation date and `training_data_cutoff`); `archived_forecast` only when the model
   artifact itself existed by the issue date. Never backdate a model.
4. `python -m experiments.confirmation.freeze plan.json inventory.json` → digest. Archive the plan and
   digest outside the writable run directory; a student custodian attests the actual date.
5. Mount held-out outcomes only on a separate, authorized scoring run. Any change after outcome access
   starts another exploratory run.

The tests in `tests/test_round4.py` use synthetic fixtures (`synthetic=True`). A placeholder approval is
accepted only there.
