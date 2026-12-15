# E · Competitive assessment

**84/100 on the published project, up from 82.** My independent rubric, carried forward from Round 4. Half points separate a repaired feature from an excellent, finished one. No credit here for new experiments, prototype, open branches or promised approvals. This is not an organizer score or win probability.

| Dimension | Max | R4 audit | Live now | Judgment |
|---|---:|---:|---:|---|
| Originality | 10 | 7 | 7 | Public selection and reveal is unusual. The biggest discovery is buried. |
| Scientific rigor | 12 | 10 | 10 | Transparent failures, remaining placebo and claims issues. |
| Data integrity | 9 | 8 | 8 | Outputs preserved, date proof incomplete. |
| Statistics | 9 | 8 | 8 | Strong geographic stress tests, little independent fire replication. |
| ML validity | 11 | 8 | 8 | Within-fire results robust enough for reconstruction. Cross-fire calibration fragile. |
| Environmental significance | 9 | 8 | 8 | Important monitoring problem, no direct ecological outcome. |
| Engineering | 8 | 7 | 7.5 | Canonical geometry and integrity checks gained ground. Stale responses and solver ambiguity remain. |
| Geospatial visualization | 7 | 6 | 6.5 | Faithful patch holes and exports, still dependent on external background tiles. |
| Interface and explanation | 6 | 5 | 5.5 | Better risk, road and denominator labels. Main scientific story hard to find. |
| Practical utility | 8 | 6 | 6.5 | Honest resource-matched comparison. No evidence the rule improves field outcomes. |
| Reproducibility | 6 | 5 | 5 | Improved seals offset by native drift and stale identity. |
| Differentiation | 5 | 4 | 4 | Strong audit trail. Live experience still resembles an advanced dashboard. |
| **Total** | **100** | **82** | **84** | |

## What a judge sees

The [live site](https://easonzhang416.github.io/jasper-recovery-forecaster/) starts with a guided map of late-summer greenness. Its 100 m grid, selectable years, cell details, alternate risk and gap layers, scenario panel, forecast, field ranking, eight-patch selection and methods tabs give genuine analytical depth. The visual language supports a map-first experience. The initial greenness narrative is easier to follow than the jump among probability, greenness and recovery ratio. The questions in Methods make limitations findable, but the strongest ecological result is missing from the main journey. “What should a crew learn?” and “Which patches score highest?” are different questions.

- `site/js/map.js` renders MapLibre images over satellite or terrain with a grid lookup and simplified display resolution. This is sensible for 27k cells. The satellite background is EOX 2023. Switching analysis year does not date the background. Label those two dates separately. The live browser sweep recorded **32 console failures** associated with network/tile loading. No other recorded failure category, axe finding or link issue in that sweep. These are console entries, not 32 broken features. I could not reproduce a universal clean live run.
- `site/js/app.js` has a phone preview, hash state, error handling and keyboard-aware controls. The first-view data in the rebuild are .71 MB excluding the library, other assets and remote tiles. Real device latency, assistive technology and universal browser compatibility remain unmeasured. The offline lab worked at 390 and 1200 px in all three desktop engines. Visit mutation/reset and actual downloads were tested independently in all three. Two final forced-outage runs in Chrome loaded local terrain after nine aborted requests and opened the lab only on demand. Test the full patched site in CI before publishing.
- The site admits the negative experiment and the limits of weather what-ifs. Retain those. The 2018 road/trail layer is not a route planner. iNaturalist effort and observer coverage constrain any biodiversity interpretation. The v3 aggregates reproduced, with 930 observations in 311 cells across 45 blocks from 207 observers and 160 taxa. Do not infer park-wide recovery or absence from an opportunistic sample.

## Flagship recommendation

Lead with **ecological research**, backed by geospatial inspection and predictive stress tests. Use [Two Slopes](Slope-Lab.html) as the flagship. The competitive advantage is the ability to change sensors, rematch the landscape, show the actual observations and demonstrate how a conclusion depends on spatial weighting. A static leaderboard cannot do that.

A judge should be able to reproduce this sequence without coaching.

1. Read the north–south contrast for 542 pairs. Switch from equal pairs to equal blocks and explain why the Landsat interval crosses zero.
2. Rematch on Landsat. Find a reversal, rotate the relief, inspect the section and compare the observed and modeled ratios. Open the disagreement layer and explain residual shading risk.
3. Show the pre-fire contrast on those same pairs. Deliberately balance it and explain why it can no longer be independent evidence.
4. Finish with the cost-constrained field result. Distinguish a result that helps plan a better study from a demonstrated operational benefit.

This makes the uncertainty visible. A forest digital twin, animated future canopy or another small model gain would add less credible value. Prioritize student explanations and one genuinely external test over an additional dashboard section.

