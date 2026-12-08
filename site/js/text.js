// Glossary entries: technical terms appear only behind these tap-to-define buttons.
export const GLOSSARY = {
  ndvi: ["Greenness (NDVI)", "A satellite measure of how much living green plant cover there is. It runs from about 0 for bare ground to about 0.9 for thick, healthy forest. We use the late-summer value from Sentinel-2 satellite images."],
  nbr: ["Burn index (NBR)", "A satellite measure that drops sharply when a forest burns. It compares near-infrared light, which healthy leaves reflect, with shortwave infrared light, which bare and burned ground reflects."],
  dnbr: ["Burn severity (dNBR)", "How much the burn index fell from the summer before the fire to just after it. Bigger drops mean the fire burned harder."],
  ratio: ["Recovery ratio", "How much of the fire's drop in the burn index a spot had won back by summer 2026. 0 means no recovery and 1 means back to where it was before the fire."],
  slow: ["Slow to recover", "A spot is called slow to recover if its recovery ratio in 2026 was in the bottom 25% of spots that burned just as hard. Comparing within the same burn severity keeps the label fair."],
  control: ["Unburned comparison forest", "Forest at least 300 m outside the fire, matched to each burned spot by elevation and slope direction. Its greenness rises and falls with each year's weather. Subtracting it removes the weather and leaves the effect of the fire."],
  shap: ["Factor contributions (SHAP)", "A way to split one prediction into the part each factor added or took away, starting from the average risk. The parts add up to the cell's predicted risk."],
  band: ["Likely range", "The forecast's 10th to 90th percentile. In tests, about 8 out of 10 real values one year ahead fell inside it, and about 9 out of 10 two years ahead."],
  auc: ["AUC", "How often a model ranks a slow spot above a normal one. A score of 0.5 is no better than a coin flip, and 1.0 is perfect."],
  r2: ["R²", "The share of the differences between spots that a model explains: 0 is no better than guessing the average, and 1 is perfect."],
  blockcv: ["Spatial block cross-validation", "The map is cut into 91 blocks about 2 km across. The model is trained on most blocks and tested on blocks it never saw, so nearby spots can't give away the answer."],
  cell: ["Cell", "A 100 m by 100 m square of forest, about the size of two football fields."],
};

export const TOUR = [
  ["Welcome", "This map shows how the forest is growing back after the July 2024 wildfire near Jasper, Alberta. Each small square is 100 m across."],
  ["Pick what to see", "Use the panel to switch between greenness, how far each spot still is from unburned forest, the chance it is slow to recover, and a forecast to 2030."],
  ["Tap a square", "Tap any square to see its numbers, the factors that raised or lowered its risk, and its forecast."],
  ["Forecasts come with a range", "Every forecast comes with a likely range around its middle estimate. Because it rests on only three summers since the fire, that range is wide."],
  ["What the warning knows", "The chance of slow recovery uses what was known in fall 2024 plus how dry the first summer was. You can ask what a drier or wetter summer would have changed."],
  ["How it works", "The Methods page explains the model, how well it did, and what it can't tell you."],
];
