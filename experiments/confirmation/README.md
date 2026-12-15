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

## Digest schema 2 (Round 5, 14 Dec 2026)

`freeze.py` now prints a **schema 2** digest. The envelope is `{"schema": 2, "synthetic": <bool>, "plan", "inputs"}`
serialised as strict JSON (`allow_nan=False`), so field *types* are bound (the number `0` and the string `"0"`
give different digests) and a synthetic test digest can never equal a real one. A real (non-synthetic) run now
also requires, for every inventory row:

- non-empty, non-placeholder `fire`, `version`, `uri` and `availability_evidence` (dated release evidence);
- for `model` rows, a `training_data_cutoff`, even when the model was trained on earlier fires;
- for `training` rows, a measured, finite, non-negative `overlap_with_heldout_ha` (write `0` when there is none:
  a missing value is refused). A positive overlap needs `overlap_excluded` to be the Boolean `true` (the string
  `"false"` or any other truthy value is refused) and a 64-hex `mask_sha256` of the exclusion mask;
- a non-blank `student_approval` and other required plan fields (whitespace-only values are refused).

Check the formal evidence (URIs, release dates) and the mask bytes separately: the digest proves only that these
records did not change after the freeze, not that they are true. Schema 1 digests (Round 4 tests and any v1
archive) are not recomputed or rewritten; keep them as they are. Never pass `synthetic=True` for a real study.
