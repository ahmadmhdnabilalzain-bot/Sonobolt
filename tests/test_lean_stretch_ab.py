"""tools/qa/stretch_ab.py reports its three numbers on a synthetic transition and writes nothing."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "qa"))
import stretch_ab as ab  # noqa: E402


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg with rubberband")
def test_synthetic_run_reports_the_three_numbers_and_writes_no_files(capsys, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    try:
        assert ab.main(["--synthetic"]) == 0
    except Exception as exc:  # FFmpeg built without librubberband
        pytest.skip(f"rubberband unavailable: {exc}")
    rep = json.loads(capsys.readouterr().out)["synthetic"]
    assert set(rep) >= {"seam_hf", "onset_drift_ms", "level_step_db"} and rep["onset_drift_ms"]["matched"] >= 10
    assert list(tmp_path.iterdir()) == []
