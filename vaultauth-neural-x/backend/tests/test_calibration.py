"""Fixture scores test report generation only, never biometric performance."""

import json
import os
from pathlib import Path
import subprocess
import sys


def test_calibration_reports_and_plots(tmp_path):
    scores = tmp_path / "fixture.csv"
    scores.write_text(
        "label,score\ngenuine,0.9\ngenuine,0.8\nimpostor,0.2\nimpostor,0.3\n"
    )
    script = Path(__file__).resolve().parents[2] / "scripts" / "calibrate_voice.py"
    env = {**os.environ, "MPLCONFIGDIR": str(tmp_path / "mpl-cache")}
    subprocess.run(
        [sys.executable, str(script), str(scores), "--output", str(tmp_path)],
        check=True,
        capture_output=True,
        env=env,
    )
    report = json.loads((tmp_path / "voice-report.json").read_text())
    assert report["genuineCount"] == 2
    assert report["impostorCount"] == 2
    assert report["EERApproximate"] == 0
    assert (tmp_path / "voice-evaluation.png").read_bytes().startswith(b"\x89PNG")
    assert (
        (tmp_path / "voice-thresholds.csv")
        .read_text()
        .startswith("threshold,FAR,FRR,GAR")
    )
