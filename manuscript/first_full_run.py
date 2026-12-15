"""Rerun the 8 Dec 2026 "first full run" and compare every number with the methods report.

The methods report ("Jasper 2024 wildfire recovery: methods and results so far") labels Q2, Q3,
Q4 and the Chetamon transfer test "First full run": full dataset and planned method, run once on
8 December, to be rerun in the team's notebook before submission. Those numbers come from the
legacy scripts in manuscript/legacy (q2.py, q4.py, q45.py). This module

1. stages the two package tables those scripts read (committed byte-identical in data/raw/,
   checked by SHA-256 against the package),
2. runs the scripts unchanged,
3. compares each quoted number with the report at the precision the report prints it, and the
   whole logs with the archived 10 Dec rerun (manuscript/legacy/outputs), and the saved
   predictions and SHAP table with the 8 Dec originals.

Usage:  python -m manuscript.first_full_run OUT_DIR [--package PKG_DATA_DIR] [--with-q1]

--package uses the package's data/ folder instead of data/raw (needed only for --with-q1, which
also needs jasper_100m_control_cells.csv; Q1 is labelled Final in the report, not first full run).
"""
from __future__ import annotations

import argparse
import ast
import csv
import difflib
import gzip
import hashlib
import io
import json
import os
import platform
import re
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
LEGACY = REPO / "manuscript" / "legacy"
ARCHIVE_LOGS = LEGACY / "outputs"
ARCHIVE_8DEC = LEGACY / "outputs" / "archive_2026-12-08"

# Package files the scripts read, with their SHA-256 in Jasper_Project_Package/data.
TABLES = {
    "jasper_100m_forest_cells_analysis.csv": (
        "data/raw/jasper_100m_forest_cells_analysis.csv",
        "bc5b378c8dd0fa395f9acd653f3601ce163dd1182d635d8d89e181c5a30aef53",
    ),
    "transfer_test/transfer_test_cells_jasper2024_chetamon2022.csv": (
        "data/raw/transfer_test_cells_jasper2024_chetamon2022.csv",
        "bcc44f9e7104f557df0c66f20e80a8fc1260a46d18c51859706b950f583035c4",
    ),
}

# (id, question, what, value as printed in the methods report, decimals printed, log key)
# Values are the 8 Dec report's own figures (percentages as fractions).
EXPECTED = [
    # Q2: recovery regression (OLS, block bootstrap)
    ("Q2-n", "Q2", "Cells in the regression", 27448, 0, "q2.n"),
    ("Q2-HLI", "Q2", "Heat load effect on RR, per SD", -0.028, 3, "q2.rr.heat_load_index.beta"),
    ("Q2-HLI-lo", "Q2", "  95% block-bootstrap CI, low", -0.042, 3, "q2.rr.heat_load_index.lo"),
    ("Q2-HLI-hi", "Q2", "  95% block-bootstrap CI, high", -0.013, 3, "q2.rr.heat_load_index.hi"),
    ("Q2-R2", "Q2", "Adjusted R² (RR)", 0.197, 3, "q2.rr.adjR2"),
    ("Q2-MORAN", "Q2", "Moran's I of residuals (RR)", 0.70, 2, "q2.rr.moran"),
    ("Q2-NDVI", "Q2", "Pre-fire NDVI effect on RR, per SD", -0.050, 3, "q2.rr.ndvi_2023.beta"),
    ("Q2-SLOPE", "Q2", "Slope effect on RR, per SD", 0.020, 3, "q2.rr.slope_deg.beta"),
    ("Q2-SEED", "Q2", "Seed-source distance effect on RR, per SD", 0.079, 3, "q2.rr.log_seed.beta"),
    ("Q2-DEF-R2", "Q2", "Adjusted R² (adjusted deficit)", 0.218, 3, "q2.def.adjR2"),
    ("Q2-DEF-HLI", "Q2", "Heat load effect on adjusted deficit", 0.012, 3, "q2.def.heat_load_index.beta"),
    ("Q2-DEF-HLI-lo", "Q2", "  CI low", 0.003, 3, "q2.def.heat_load_index.lo"),
    ("Q2-DEF-HLI-hi", "Q2", "  CI high", 0.019, 3, "q2.def.heat_load_index.hi"),
    ("Q2-DEF-TWI", "Q2", "Wetness (TWI) effect on adjusted deficit", -0.015, 3, "q2.def.topographic_wetness_index.beta"),
    ("Q2-DEF-TWI-lo", "Q2", "  CI low", -0.019, 3, "q2.def.topographic_wetness_index.lo"),
    ("Q2-DEF-TWI-hi", "Q2", "  CI high", -0.011, 3, "q2.def.topographic_wetness_index.hi"),
    ("Q2-DEF-DNBR", "Q2", "Severity (dNBR) effect on adjusted deficit", 0.034, 3, "q2.def.dnbr_x1000.beta"),
    ("Q2-DEF-ELEV", "Q2", "Elevation effect on adjusted deficit", -0.017, 3, "q2.def.elevation_m.beta"),
    ("Q2-NS", "Q2 (Final)", "North minus south RR, all burned", 0.070, 3, "q2.ns.rr.All.diff"),
    ("Q2-NS-lo", "Q2 (Final)", "  CI low", 0.025, 3, "q2.ns.rr.All.lo"),
    ("Q2-NS-hi", "Q2 (Final)", "  CI high", 0.131, 3, "q2.ns.rr.All.hi"),
    ("Q2-NS-p", "Q2 (Final)", "  bootstrap p", 0.006, 3, "q2.ns.rr.All.p"),
    # Q3: climate add-on
    ("Q3-R2", "Q3", "Adjusted R² with 2025 CMI anomaly (RR)", 0.245, 3, "q2.rr.q3_adjR2"),
    ("Q3-DEF-R2", "Q3", "Adjusted R² with 2025 CMI anomaly (deficit)", 0.247, 3, "q2.def.q3_adjR2"),
    ("Q3-BETA", "Q3", "2025 CMI anomaly effect on RR, per SD", 0.087, 3, "q2.rr.q3_beta"),
    ("Q3-lo", "Q3", "  CI low", 0.055, 3, "q2.rr.q3_lo"),
    ("Q3-hi", "Q3", "  CI high", 0.118, 3, "q2.rr.q3_hi"),
    ("Q3-R-ELEV", "Q3", "Correlation of 2025 CMI anomaly with elevation", 0.84, 2, "q2.corr_cmi_elev"),
    # Q4: early warning
    ("Q4-n", "Q4", "Cells with complete inputs", 27448, 0, "q4.n"),
    ("Q4-POS", "Q4", "Share lagging", 0.250, 3, "q4.pos"),
    ("Q4-RF-AUC", "Q4", "Random forest AUC (block CV)", 0.881, 3, "q4.rf.auc"),
    ("Q4-RF-MIN", "Q4", "  fold AUC low", 0.850, 3, "q4.rf.fold_auc_min"),
    ("Q4-RF-MAX", "Q4", "  fold AUC high", 0.912, 3, "q4.rf.fold_auc_max"),
    ("Q4-RF-REC", "Q4", "  recall", 0.726, 3, "q4.rf.recall"),
    ("Q4-RF-PREC", "Q4", "  precision", 0.612, 3, "q4.rf.precision"),
    ("Q4-RF-F1", "Q4", "  F1", 0.664, 3, "q4.rf.f1"),
    ("Q4-RF-FLAG", "Q4", "  share flagged", 0.296, 3, "q4.rf.flagged"),
    ("Q4-RF-TOP25", "Q4", "  lagging cells found in top 25%", 0.66, 2, "q4.rf.recall_top25"),
    ("Q4-LR-AUC", "Q4", "Logistic regression AUC (block CV)", 0.812, 3, "q4.lr.auc"),
    ("Q4-LR-MIN", "Q4", "  fold AUC low", 0.788, 3, "q4.lr.fold_auc_min"),
    ("Q4-LR-MAX", "Q4", "  fold AUC high", 0.852, 3, "q4.lr.fold_auc_max"),
    ("Q4-LR-REC", "Q4", "  recall", 0.730, 3, "q4.lr.recall"),
    ("Q4-LR-PREC", "Q4", "  precision", 0.507, 3, "q4.lr.precision"),
    ("Q4-LR-F1", "Q4", "  F1", 0.599, 3, "q4.lr.f1"),
    ("Q4-LR-FLAG", "Q4", "  share flagged", 0.360, 3, "q4.lr.flagged"),
    ("Q4-LR-TOP25", "Q4", "  lagging cells found in top 25%", 0.58, 2, "q4.lr.recall_top25"),
    ("Q4-RANDOM", "Q4", "RF AUC with a random (non-spatial) split", 0.918, 3, "q4.random_split"),
    ("Q4-Q20-RF", "Q4", "RF AUC, 20% cut-off", 0.887, 3, "q4.q20.rf"),
    ("Q4-Q33-RF", "Q4", "RF AUC, 33% cut-off", 0.873, 3, "q4.q33.rf"),
    ("Q4-Q20-LR", "Q4", "LR AUC, 20% cut-off", 0.829, 3, "q4.q20.lr"),
    ("Q4-Q33-LR", "Q4", "LR AUC, 33% cut-off", 0.792, 3, "q4.q33.lr"),
    ("Q4-NONBR-RF", "Q4", "RF AUC without NBR 2023/2024 inputs", 0.863, 3, "q45.nonbr.rf"),
    ("Q4-NONBR-LR", "Q4", "LR AUC without NBR 2023/2024 inputs", 0.756, 3, "q45.nonbr.lr"),
    ("Q4-R2-DEF-RF", "Q4", "RF R² for adjusted deficit", 0.58, 2, "q4.reg.deficit_2026_adj.rf"),
    ("Q4-R2-DEF-LIN", "Q4", "Linear R² for adjusted deficit", 0.40, 2, "q4.reg.deficit_2026_adj.lin"),
    ("Q4-R2-RR-RF", "Q4", "RF R² for RR", 0.58, 2, "q4.reg.nbr_recovery_ratio_2026.rf"),
    ("Q4-R2-RR-LIN", "Q4", "Linear R² for RR", 0.32, 2, "q4.reg.nbr_recovery_ratio_2026.lin"),
    ("Q4-SHAP-HLI", "Q4", "Heat load rank in SHAP importance (of 15)", 11, 0, "q4.shap_rank.heat_load_index"),
    ("Q4-SHAP-TOP", "Q4", "Top SHAP input is pre-fire NBR (1 = yes)", 1, 0, "q4.shap_top_is_nbr_pre"),
    # Transfer to Chetamon
    ("TR-n", "Transfer", "Chetamon cells", 4797, 0, "q45.C_n"),
    ("TR-J-RF", "Transfer", "Jasper block-CV RF AUC (10 inputs)", 0.854, 3, "q45.J_RF.auc"),
    ("TR-J-LR", "Transfer", "Jasper block-CV LR AUC (10 inputs)", 0.716, 3, "q45.J_LR.auc"),
    ("TR-C-RF", "Transfer", "Chetamon RF AUC", 0.595, 3, "q45.C_RF.auc"),
    ("TR-C-RF-REC", "Transfer", "  recall", 0.759, 3, "q45.C_RF.recall"),
    ("TR-C-RF-PREC", "Transfer", "  precision", 0.279, 3, "q45.C_RF.precision"),
    ("TR-C-RF-F1", "Transfer", "  F1", 0.408, 3, "q45.C_RF.f1"),
    ("TR-C-RF-FLAG", "Transfer", "  share flagged", 0.68, 2, "q45.C_RF.flagged"),
    ("TR-C-LR", "Transfer", "Chetamon LR AUC", 0.568, 3, "q45.C_LR.auc"),
    ("TR-C-LR-REC", "Transfer", "  recall", 0.828, 3, "q45.C_LR.recall"),
    ("TR-C-LR-PREC", "Transfer", "  precision", 0.272, 3, "q45.C_LR.precision"),
    ("TR-C-LR-F1", "Transfer", "  F1", 0.410, 3, "q45.C_LR.f1"),
    ("TR-C-LR-FLAG", "Transfer", "  share flagged", 0.76, 2, "q45.C_LR.flagged"),
    ("TR-DEF-r", "Transfer", "Deficit model, predicted vs observed r", 0.57, 2, "q45.def_r"),
    ("TR-DEF-R2", "Transfer", "Deficit model R² on Chetamon", -0.20, 2, "q45.def_R2"),
    ("TR-DEF-BIAS", "Transfer", "Deficit model mean bias", -0.06, 2, "q45.def_bias"),
    ("TR-C-RR", "Transfer", "Chetamon median RR two summers out", 0.23, 2, "q45.C_med.nbr_recovery_ratio_y2"),
    ("TR-C-DNBR", "Transfer", "Chetamon median dNBR", 589, 0, "q45.C_med.dnbr_x1000"),
    ("TR-C-SEED", "Transfer", "Chetamon median seed distance (m)", 120, 0, "q45.C_med.seed_source_dist_m"),
    # Q5 spot check (same script; status "Spot check" in the report)
    ("Q5-CELLS", "Q5 (spot check)", "Cells with records", 311, 0, "q45.q5_cells"),
    ("Q5-REC", "Q5 (spot check)", "Records", 930, 0, "q45.q5_records"),
    ("Q5-INTRO-LAG", "Q5 (spot check)", "Introduced share, lagging cells", 0.152, 3, "q45.q5.True.intro"),
    ("Q5-INTRO-OTH", "Q5 (spot check)", "Introduced share, other cells", 0.091, 3, "q45.q5.False.intro"),
    ("Q5-INTRO-p", "Q5 (spot check)", "  chi-square p", 0.017, 3, "q45.q5_intro_p"),
    ("Q5-TREE-LAG", "Q5 (spot check)", "Tree share, lagging cells", 0.025, 3, "q45.q5.True.tree"),
    ("Q5-TREE-OTH", "Q5 (spot check)", "Tree share, other cells", 0.044, 3, "q45.q5.False.tree"),
    ("Q5-TREE-p", "Q5 (spot check)", "  chi-square p", 0.29, 2, "q45.q5_tree_p"),
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def stage(out: Path, package: Path | None) -> Path:
    """Folder laid out like the package's data/ with only the tables the scripts read."""
    data = out / "data"
    for rel, (repo_rel, digest) in TABLES.items():
        src = (package / rel) if package else (REPO / repo_rel)
        got = sha256(src)
        if got != digest:
            sys.exit(f"{src}: SHA-256 {got} is not the package's {digest}")
        dst = data / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.is_symlink() or dst.exists():
            dst.unlink()
        dst.symlink_to(src.resolve())
        print(f"ok  {rel}  sha256 {digest[:12]}…  (from {src})")
    if package and (package / "jasper_100m_control_cells.csv").exists():
        dst = data / "jasper_100m_control_cells.csv"
        if not dst.exists():
            dst.symlink_to((package / "jasper_100m_control_cells.csv").resolve())
    return data


def run_scripts(out: Path, data: Path, names: list[str]) -> dict:
    env = dict(os.environ, JASPER_LEGACY_DATA=str(data))
    timings = {}
    for name in names:
        t0 = time.time()
        print(f"running {name}.py …", flush=True)
        with open(out / f"{name}.log", "w") as log:
            subprocess.run([sys.executable, "-I", str(LEGACY / f"{name}.py")], cwd=out, env=env,
                           stdout=log, stderr=subprocess.PIPE, text=True, check=True)
        timings[name] = round(time.time() - t0, 1)
        print(f"    done in {timings[name]} s")
    return timings


NUM = r"-?\d+(?:\.\d+)?(?:e-?\d+)?"


def parse(out: Path) -> dict:
    v: dict = {}
    q2 = (out / "q2.log").read_text()
    v["q2.n"] = int(re.search(r"^n (\d+)", q2, re.M).group(1))
    m = re.search(r"^elevation_m\s+((?:" + NUM + r"\s+){8}(" + NUM + r"))\s+" + NUM + r"\s*$", q2, re.M)
    v["q2.corr_cmi_elev"] = float(m.group(2))
    for key, yname in (("rr", "nbr_recovery_ratio_2026"), ("def", "deficit_2026_adj")):
        block = q2.split(f"== {yname}")[1].split("\n\n")[0]
        head = re.search(r"adjR2 (" + NUM + r").*Moran I resid (" + NUM + ")", block)
        v[f"q2.{key}.adjR2"] = float(head.group(1))
        v[f"q2.{key}.moran"] = float(head.group(2))
        for line in block.splitlines()[2:]:
            parts = line.split()
            if len(parts) == 5 and not line.startswith("Q3"):
                v[f"q2.{key}.{parts[0]}.beta"] = float(parts[1])
                v[f"q2.{key}.{parts[0]}.lo"] = float(parts[3])
                v[f"q2.{key}.{parts[0]}.hi"] = float(parts[4])
        q3 = re.search(r"Q3 \+CMI anom: adjR2 (" + NUM + r").*beta (" + NUM + r") CI \[\s*(" + NUM + r")\s+(" + NUM + r")\s*\]", block)
        v[f"q2.{key}.q3_adjR2"] = float(q3.group(1))
        v[f"q2.{key}.q3_beta"] = float(q3.group(2))
        v[f"q2.{key}.q3_lo"] = float(q3.group(3))
        v[f"q2.{key}.q3_hi"] = float(q3.group(4))
    for key, yname in (("rr", "nbr_recovery_ratio_2026"),):
        block = q2.split("== aspect")[1].split(yname)[1].split("\n")[1:4]
        for line in block:
            m = re.search(r"(\w+): .*diff (" + NUM + r") CI (" + NUM + r")\.\.(" + NUM + r") boot p (" + NUM + ")", line)
            s = m.group(1)
            v[f"q2.ns.{key}.{s}.diff"], v[f"q2.ns.{key}.{s}.lo"], v[f"q2.ns.{key}.{s}.hi"], v[f"q2.ns.{key}.{s}.p"] = map(float, m.groups()[1:])

    q4 = (out / "q4.log").read_text()
    m = re.search(r"^n (\d+) pos rate (" + NUM + ")", q4, re.M)
    v["q4.n"], v["q4.pos"] = int(m.group(1)), float(m.group(2))
    for stat in ("auc", "recall", "precision", "f1", "flagged", "recall_top25", "prec_top25", "fold_auc_min", "fold_auc_max"):
        m = re.search(rf"^{stat}\s+({NUM})\s+({NUM})\s*$", q4, re.M)
        v[f"q4.rf.{stat}"], v[f"q4.lr.{stat}"] = float(m.group(1)), float(m.group(2))
    v["q4.random_split"] = float(re.search(r"RF random-split AUC (" + NUM + ")", q4).group(1))
    shap_block = q4.split("SHAP mean|.|\n")[1].splitlines()[:15]
    order = [line.split()[0] for line in shap_block]
    v["q4.shap_order"] = order
    v["q4.shap_rank.heat_load_index"] = order.index("heat_load_index") + 1
    v["q4.shap_top_is_nbr_pre"] = int(order[0] == "nbr_pre")
    for yn in ("deficit_2026_adj", "nbr_recovery_ratio_2026"):
        m = re.search(rf"^{yn} RF R2 ({NUM}) MAE ({NUM}) \| linear R2 ({NUM}) MAE ({NUM})", q4, re.M)
        v[f"q4.reg.{yn}.rf"], v[f"q4.reg.{yn}.lin"] = float(m.group(1)), float(m.group(3))
    for q in ("q20", "q33"):
        m = re.search(rf"^lagging_{q} RF AUC ({NUM}) LR AUC ({NUM})", q4, re.M)
        v[f"q4.{q}.rf"], v[f"q4.{q}.lr"] = float(m.group(1)), float(m.group(2))

    q45 = (out / "q45.log").read_text()
    m = re.search(r"no NBR pre/post: RF AUC (" + NUM + ") LR (" + NUM + ")", q45)
    v["q45.nonbr.rf"], v["q45.nonbr.lr"] = float(m.group(1)), float(m.group(2))
    v["q45.C_n"] = int(re.search(r"^J \d+ C (\d+)", q45, re.M).group(1))
    for tag, label in (("J_RF", "Jasper CV RF"), ("J_LR", "Jasper CV LR"), ("C_RF", "Chetamon RF"), ("C_LR", "Chetamon LR")):
        line = re.search(rf"^{label} (\{{.*\}})", q45, re.M).group(1)
        d = ast.literal_eval(re.sub(r"np\.float64\((" + NUM + r")\)", r"\1", line))
        for k, x in d.items():
            v[f"q45.{tag}.{k}"] = float(x)
    m = re.search(r"transfer R2 (" + NUM + ") r (" + NUM + ") mean bias (" + NUM + ")", q45)
    v["q45.def_R2"], v["q45.def_r"], v["q45.def_bias"] = map(float, m.groups())
    for col in ("dnbr_x1000", "nbr_recovery_ratio_y2", "seed_source_dist_m"):
        v[f"q45.C_med.{col}"] = float(re.search(rf"^{col}\s+({NUM})", q45, re.M).group(1))
    m = re.search(r"cells with records (\d+) records (\d+)", q45)
    v["q45.q5_cells"], v["q45.q5_records"] = int(m.group(1)), int(m.group(2))
    for flag in ("True", "False"):
        m = re.search(rf"^{flag} \d+ records \d+ tree share ({NUM}) introduced share ({NUM})", q45, re.M)
        v[f"q45.q5.{flag}.tree"], v[f"q45.q5.{flag}.intro"] = float(m.group(1)), float(m.group(2))
    v["q45.q5_tree_p"] = float(re.search(r"inat_tree_records_postfire .* chi2 p (" + NUM + ")", q45).group(1))
    v["q45.q5_intro_p"] = float(re.search(r"inat_introduced_records_postfire .* chi2 p (" + NUM + ")", q45).group(1))
    return v


def compare(out: Path, v: dict, names: list[str]) -> dict:
    rows = []
    for cid, q, what, report, dec, key in EXPECTED:
        rerun = v[key]
        shown = round(rerun, dec) if dec else round(rerun)
        rows.append(dict(id=cid, question=q, what=what, report_8dec=report, rerun=rerun,
                         rerun_rounded=shown, match=abs(shown - report) < 0.5 * 10 ** -dec + 1e-12))
    with open(out / "comparison.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    # Whole logs against the archived rerun (10 Dec, same scripts and data).
    logs = {}
    for name in names:
        old = (ARCHIVE_LOGS / f"{name}.log").read_text().splitlines()
        new = (out / f"{name}.log").read_text().splitlines()
        diff = [line for line in difflib.unified_diff(old, new, "archived", "rerun", lineterm="", n=0)
                if line[:1] in "+-" and not line.startswith(("+++", "---"))]
        logs[name] = dict(identical=old == new, changed_lines=diff[:40])

    # Saved outputs against the 8 Dec originals.
    files = {}
    if (out / "shap_imp.csv").exists():
        files["shap_imp.csv"] = dict(byte_identical=(out / "shap_imp.csv").read_bytes() == (ARCHIVE_8DEC.parent / "shap_imp.csv").read_bytes())
    if (out / "q4_preds.csv").exists():
        with gzip.open(ARCHIVE_8DEC / "q4_preds.csv.gz", "rt") as f:
            old = list(csv.DictReader(f))
        with open(out / "q4_preds.csv") as f:
            new = list(csv.DictReader(f))
        same_ids = len(old) == len(new) and all(a["cell_id"] == b["cell_id"] for a, b in zip(old, new))
        maxdiff = max(abs(float(a[c]) - float(b[c])) for a, b in zip(old, new) for c in ("p_rf", "p_lr")) if same_ids else None
        files["q4_preds.csv"] = dict(rows=len(new), same_cells_in_same_order=same_ids, max_abs_prob_difference=maxdiff)

    summary = dict(
        rows=len(rows), matches=sum(r["match"] for r in rows),
        all_match=all(r["match"] for r in rows),
        mismatches=[r for r in rows if not r["match"]],
        logs_vs_archived_10dec=logs, saved_outputs_vs_8dec=files,
        shap_order=v["q4.shap_order"],
        environment=dict(python=platform.python_version(), platform=platform.platform(),
                         cpus=os.cpu_count(), packages=_versions()),
    )
    (out / "summary.json").write_text(json.dumps(summary, indent=2, default=str))
    return summary


def _versions() -> dict:
    out = {}
    for mod in ("numpy", "pandas", "sklearn", "scipy", "statsmodels", "shap"):
        try:
            out[mod] = __import__(mod).__version__
        except Exception:  # noqa: BLE001
            out[mod] = None
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--package", type=Path, help="the package's data/ folder (default: data/raw in this repo)")
    ap.add_argument("--with-q1", action="store_true", help="also run q1.py (Final, needs --package)")
    ap.add_argument("--compare-only", action="store_true", help="reuse logs already in OUT")
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    names = ["q2", "q4", "q45"] + (["q1"] if a.with_q1 else [])
    if a.with_q1 and not a.package:
        sys.exit("--with-q1 needs --package (q1.py reads jasper_100m_control_cells.csv, which is not in the repo)")
    timings = {}
    if not a.compare_only:
        data = stage(a.out, a.package)
        timings = run_scripts(a.out, data, names)
    s = compare(a.out.resolve(), parse(a.out), names)
    s["seconds"] = timings
    (a.out / "summary.json").write_text(json.dumps(s, indent=2, default=str))
    print(f"\n{s['matches']} of {s['rows']} report numbers match at the precision the report prints them.")
    for name, info in s["logs_vs_archived_10dec"].items():
        print(f"{name}.log identical to archived rerun: {info['identical']}")
    for name, info in s["saved_outputs_vs_8dec"].items():
        print(f"{name} vs 8 Dec original: {info}")
    return 0 if s["all_match"] else 1


if __name__ == "__main__":
    sys.exit(main())
