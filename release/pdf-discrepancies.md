# External report: discrepancies with the release (Round 4, task 4)

Generated 11 Dec 2026 for the student team. **The students write, choose and approve every
sentence of their manuscript; this list only points at places where the external report and the
release disagree.** Nothing here was changed in the report itself.

**Source checked.** The PDF the audit read ("Jasper 2024 wildfire recovery full project report (2).pdf",
SHA-256 `b9f31a4629fba754ed4efb8ffccb0b8fb1c3c43a556fc52652a067688710b736`) was not supplied to this
integration. The list below was made from the live source of that report, the Claude Doc
"Jasper 2024 wildfire recovery: full project report" (revision 140, read 11 Dec 2026), plus the page
references in `experiments/round4/reports/A-Verification.md`. Before submission, compare against the
exact PDF version you will cite and record its SHA-256 here.

| # | Where in the report | What it says | What the release supports (claim ID / artifact) | Kind |
|---|---|---|---|---|
| P1 | Cover / opening summary ("Where the project stands"; PDF p.1) | "The results support the central claim that hot, south-facing slopes recover more slowly at equal burn severity." | Two separate results. Heat load: −0.0270 per SD (`HEAT-OLS-J24`), but the interval reaches zero once clear-view days are controlled (`HEAT-OLS-J24-CLEAROBS`). Aspect: matched north − south +0.046 (`ASPECT-MATCH-J24`), +0.066 with clear-view days matched exactly (`ASPECT-MATCH-J24-CLEAROBS`). The defensible lead is the matched aspect contrast with its quality-adjusted interval shown beside it, not a general hot-slope mechanism. | ecological conclusion |
| P2 | Working title ("The challenge and the research question") | "Hot slopes, slow recovery: an AI early warning for forest patches that lag after the 2024 Jasper wildfire." | The main model is a retrospective reconstruction (`RETRO-J24-AUC`, issue status "retrospective reconstruction (not issued)"). No warning was issued. The fall-2024-inputs version (`ASOF-J24-AUC`, 0.895) still uses the 2026 perimeter and cell rule, so it is not a dated replay either. | working title |
| P3 | Main question | "...can an AI model trained on information available in fall 2024 predict..." | Same as P2. Several inputs (SCANFI v2, Daymet 2024, the NBAC perimeter version) were published long after fall 2024. | working title / question |
| P4 | Competition-rule passage ("The challenge and the research question"; PDF p.6 per audit) | "No public rubric, template, page limit or AI-use rule had been posted when this was last checked (2 December)." | Superseded: STEM Fellowship terms §6.2 (https://www.stemfellowship.org/docs/terms-and-reimbursement) limit AI to supporting literature mapping, evidence discovery and data exploration, and require the students' own reasoning and writing plus disclosure. The team should re-read the terms and, where unclear, ask the organizers in writing. | competition rules |
| P5 | "Numbers to remember" and the Q2 aspect paragraph | "north-facing slopes regained 0.07 more of their burn-ratio loss" (median, CI 0.025–0.131) | That is the archived unmatched median `LEGACY-ASPECT-070` (crosswalk X05). Current matched estimate +0.046 [+0.013, +0.077]; quality-adjusted +0.066 [+0.036, +0.094]. | numbers |
| P6 | Q2 verdict table | "Higher heat load, lower 2026 NBR recovery ratio — Supported, small effect that survives the block bootstrap" | Survives in the main OLS only; weakened (interval reaches zero) with clear-view control and without declining stands (`challengers.json → heat_load_ols`). | ecological conclusion |
| P7 | Poster/video storyline | "...hot slopes lagging, the early-warning map..." | Same as P1 and P2: "lag-risk map (retrospective reconstruction)". | wording |
| P8 | Release status (opening, Round 3 section) | "Round 3 ... is now live (commit 5cdd039) ... release name inside the data is still rc3-candidate" | Correct for 10 Dec. Round 4 is a separate candidate (`rc4-candidate`, this branch); it is not merged or deployed. Record which release the manuscript cites. | release status |
| P9 | Eight-visit exploratory demo (Round 3 section) | Counts of useful visits | Unchanged (proposed 0 of 8, severity 2 of 8). Round 4 adds separate denominators (useful per requested vs per selected visit) and a constraint-matched comparison: at 500 m mean access, severity 1, proposed 0, feasible after-the-fact ceiling 3. None of these is an observed field success. | numbers |

Machine checks: `release/claims.py` now fails on "AI early warning", "information available in fall 2024",
"hot, south-facing slopes recover more slowly" and on claims that an input "was available at the issue date",
in the site, README and manuscript README. It cannot read the external report; this list is the bridge.
