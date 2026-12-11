# Archived release: main 5cdd039 (Round 3, data v3, release id `rc3-candidate`)

Immutable comparison inputs, copied on 11 Dec 2026 before the Round 4 visit patch was applied.
Do **not** regenerate or edit anything in this folder. Later releases compare against it.

- Git: `5cdd0399cc6ef87972247178d3f1d4f405c468b7`, tree `c6659ffeb97866aad3cbdce2d05233f53e5c0e28`
  (tree-identical to PR #3 head `54b7c1440b9dbf8aeecd250e836c83ea292aecf3`).
- Deployed: GitHub Pages, 10 Dec 2026. On 11 Dec all 29 public assets listed in the Round 4
  `results/deployment.json` were fetched and matched both that file and this commit byte for byte.
- Eight-visit seal (sha256 of the issue manifest): `3d5877355c7c27911b91df6bebe640fdecbcc04ba0f9f4e8c17f6e1848e6cb9e`;
  pick hash `dc25c13d4629f16478cd5e745ce96cc0b936472121b59f4a0b4510ba18c8a34d`.
  Scores at this seal: proposed 0 of 8, risk-only 0 of 8, severity-only 2 of 8 (exploratory replay).
- `site-data/` holds the JSON files from `site/data` (binary packs are recorded by digest in
  `site-SHA256SUMS` and are retrievable from git at the commit above).
- `eight_visits/` holds `experiments/results/eight_visits/` exactly as at this commit.
- `ARCHIVE-SHA256SUMS` lists the digest of every file copied here; `tests/test_round4.py` checks it.
