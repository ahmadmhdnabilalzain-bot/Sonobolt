"""tools/qa/stretch_ab.py: the engine A/B reports numbers on a synthetic transition and never writes audio."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "qa"))
import stretch_ab as ab  # noqa: E402

from djai.lean import stretch  # noqa: E402


def _need():
    if shutil.which("ffmpeg") is None or not stretch.keyframe_available():
        pytest.skip("needs ffmpeg with rubberband and asendcmd")


def test_synthetic_run_reports_all_three_numbers_for_both_engines(capsys, tmp_path, monkeypatch):
    _need()
    monkeypatch.chdir(tmp_path)
    assert ab.main(["--synthetic"]) == 0
    rep = json.loads(capsys.readouterr().out)["synthetic"]
    for eng in ("chunked", "keyframe"):
        assert set(rep[eng]) == {"seam_hf", "onset_drift_ms", "level_step_db"}
        assert rep[eng]["onset_drift_ms"]["matched"] >= 12
    assert list(tmp_path.iterdir()) == []                      # numbers only: nothing written


def test_keyframe_has_the_quieter_seams_and_smaller_level_step_on_the_synthetic_transition():
    """Measured gate, two of the three metrics. Onset drift is reported but NOT gated: on this signal keyframe is worse
    than chunked at large per-bar tempo steps (see the PR), so the default engine stays chunked."""
    _need()
    r = ab.compare(ab.synthetic(), 120.0, [0.92, 1.08])
    w = ab.keyframe_wins(r)
    assert w["seam_hf"] and w["level_step"], r
