"""The first-full-run checker parses the archived legacy logs and finds every report number."""
import shutil

from manuscript import first_full_run as ffr


def test_archived_logs_match_report(tmp_path):
    for name in ("q2", "q4", "q45"):
        shutil.copy(ffr.ARCHIVE_LOGS / f"{name}.log", tmp_path)
    summary = ffr.compare(tmp_path, ffr.parse(tmp_path), ["q2", "q4", "q45"])
    assert summary["rows"] == len(ffr.EXPECTED) == 86
    assert summary["all_match"], summary["mismatches"]
    assert all(info["identical"] for info in summary["logs_vs_archived_10dec"].values())
