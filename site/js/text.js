// Glossary entries: technical terms appear only behind these tap-to-define buttons.
export const GLOSSARY = {
  ndvi: ["Greenness (NDVI)", "A satellite measure of how green the ground looks from above. It runs from about 0 for bare ground to about 0.9 for dense green cover. High greenness means green plants, not necessarily healthy or recovered forest: grasses, shrubs and young aspen can be as green as mature conifers. We use the late-summer value from Sentinel-2 satellite images."],
  nbr: ["Burn index (NBR)", "A satellite measure that drops sharply when a forest burns. It compares near-infrared light, which healthy leaves reflect, with shortwave infrared light, which bare and burned ground reflects."],
  dnbr: ["Burn severity (dNBR)", "How much the burn index fell from the summer before the fire to just after it. Bigger drops mean the fire burned harder."],
  ratio: ["Recovery ratio", "How much of the fire's drop in the burn index a spot had won back by summer 2026. 0 means no recovery and 1 means back to where it was before the fire."],
  slow: ["Slow to recover", "A spot is called slow to recover if its recovery ratio in 2026 was in the bottom 25% of spots that burned just as hard. Comparing within the same burn severity keeps the label fair."],
  control: ["Unburned comparison forest", "Forest at least 300 m outside the fire, matched to each burned spot by elevation and slope direction. Its greenness rises and falls with each year's weather. Subtracting its change removes much of the year-to-year weather effect, though the comparison forest sits higher on average and is matched only by elevation band and slope direction."],
  shap: ["Factor contributions (SHAP)", "A way to split one prediction into the part each factor added or took away. It starts from the model's starting point (its risk at an average score, which is lower than the average square's risk) and the bars, including one for all other factors, add up to the square's predicted risk. The split is exact on the model's internal scale and converted to percentage points approximately."],
  band: ["Likely range", "The forecast's 10th to 90th percentile for one square. It aims to hold 8 out of 10 real values, but in backtests it held fewer one year ahead and more two years ahead (see Methods). Years further ahead could not be tested. Each year's range is for that year alone: the low and high paths are not a range for the whole path."],
  auc: ["AUC", "How often a model ranks a slow spot above a normal one. A score of 0.5 is no better than a coin flip, and 1.0 is perfect."],
  r2: ["R²", "The share of the differences between spots that a model explains: 0 is no better than guessing the average, and 1 is perfect."],
  retro: ["Rebuilt after the fact", "The model uses some inputs that were published after the fire: forest maps from 2026, summer weather records from 2025 and 2026, the 2026 fire outline, and satellite views up to 2026 to choose which squares to study. So it shows what this fire can teach. The Methods page scores a version with only inputs that existed in fall 2024."],
  blockcv: ["Spatial block cross-validation", "The map is cut into 91 blocks about 2 km across. The model is trained on most blocks and tested on blocks it never saw, so the test is fairer. Squares just across a block edge can still look like training squares, so Methods also reports a version with a gap between them."],
  cell: ["Cell", "A 100 m by 100 m square of forest, about the size of two football fields."],
};

export const TOUR = [
  ["Welcome", "This map shows how the forest is growing back after the July 2024 wildfire near Jasper, Alberta. Each small square is 100 m across."],
  ["Pick what to see", "Use the panel to switch between greenness, how far each spot still is from unburned forest, the chance it is slow to recover, and a forecast to 2030."],
  ["Tap a square", "Tap any square to see its numbers, the factors that raised or lowered its risk, and its forecast."],
  ["Forecasts come with a range", "Every forecast comes with a likely range around its middle estimate. Because it rests on only three summers since the fire, that range is wide."],
  ["What the risk map is", "The chance of slow recovery is rebuilt after the fact from burn severity, terrain, the forest before the fire and summer moisture. The Methods page shows how much of its skill would have been available in fall 2024."],
  ["How it works", "The Methods page explains the model, how well it did, and what it can't tell you."],
];
