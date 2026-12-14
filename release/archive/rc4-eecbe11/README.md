# Archived release: main eecbe11 (Round 4, data v3, release id `rc4-candidate`)

Immutable comparison inputs, copied on 14 Dec 2026 before the Round 5 hardening was integrated.
Do **not** regenerate or edit anything in this folder. Later releases compare against it.

- Git: `eecbe11136442d0ef8fb4d3b7966fac09ec85e91`, tree `7f64b9a6184f052d22cdfd02dc021ec105e999de`
  (squash of PR #5, head `0e24546`). Previous main `5cdd039` is archived in `../rc3-5cdd039/`.
- Deployed: GitHub Pages run 49307640259, 14 Dec 2026. On 14 Dec 2026 (23:40 UTC) all 29 public assets were
  fetched again and matched `site-SHA256SUMS` (and the Round 5 kit's `results/versions.json`) byte for byte.
- Eight-visit seal: `4a5ffe1990fb50472dc5fd3d95d835970be2e347554bb9d82d0fd60fb383d35e`
  (proposed 0 of 8, severity-only 2 of 8; constrained K8/500 m: severity 1, proposed 0, feasible oracle 3).
- `eight_visits/budget.csv` here is the **pre-canonical** oracle output. Round 5 replaced the tiny score
  penalty with exact binary tie resolution (`experiments/visit_budget.py::canonical_oracle`): 22 of the 24
  `feasible_oracle` witness lists (patch IDs and their mean road distance) change, no hit count changes,
  no other row changes. The new witnesses are in `experiments/results/eight_visits/budget.csv`.
- `site-data/` holds the JSON files from `site/data` (binary packs are recorded by digest in
  `site-SHA256SUMS` and are retrievable from git at the commit above).
- `ARCHIVE-SHA256SUMS` lists every file copied here; `tests/test_round5.py` checks it.
