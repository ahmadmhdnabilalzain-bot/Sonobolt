"""Comparison programs of the scoreboard. A program that is not installed here is skipped."""
from __future__ import annotations

import json
import math
import random
import struct
import subprocess
import sys
import wave
from pathlib import Path

import pytest

from tools.analysis import comparators
from tools.analysis.cases import PREDICTION_KEYS

ROOT = Path(__file__).resolve().parents[1]
BPM = 120.0


def _click_track(path: Path, seconds: float = 20.0, sr: int = 44100) -> Path:
    rng = random.Random(0)
    # A quiet noise floor: aubio drops any beat that falls on digital silence (its default silence gate).
    samples = [rng.gauss(0, 1e-3) for _ in range(int(seconds * sr))]
    for beat in range(int(seconds * BPM / 60)):
        start = int(beat * 60 / BPM * sr)
        for i in range(min(int(0.03 * sr), len(samples) - start)):
            samples[start + i] += 0.8 * math.exp(-i / (0.005 * sr)) * rng.uniform(-1, 1)
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(sr)
        f.writeframes(struct.pack(f"<{len(samples)}h", *(int(s * 32767) for s in samples)))
    return path


def test_import_needs_no_program():
    code = ("import sys, tools.analysis.comparators; "
            "print([m for m in ('librosa', 'essentia', 'aubio', 'numpy') if m in sys.modules])")
    run = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
    assert run.stdout.strip() == "[]"


def test_unknown_program():
    assert not comparators.available("nothing")
    with pytest.raises(ValueError):
        comparators.predict("nothing", "x.wav")


def test_cli_reports_a_failed_file_on_its_own_line(tmp_path):
    missing = str(tmp_path / "missing.wav")
    run = subprocess.run([sys.executable, "-m", "tools.analysis.comparators", "--program", "aubio", missing, missing],
                         cwd=ROOT, capture_output=True, text=True, check=False)
    lines = [json.loads(line) for line in run.stdout.splitlines()]
    assert run.returncode == 1
    assert [line["audio"] for line in lines] == [missing, missing]
    assert all(line["error"] and set(line["prediction"]) == set(PREDICTION_KEYS) for line in lines)
    assert all(v is None for line in lines for v in line["prediction"].values())


@pytest.mark.parametrize("program", comparators.PROGRAMS)
def test_click_track_tempo(program, tmp_path):
    if not comparators.available(program):
        pytest.skip(f"{program} or ffmpeg is not installed")
    pred = comparators.predict(program, _click_track(tmp_path / "click.wav"))
    assert set(pred) == set(PREDICTION_KEYS)
    assert pred["bpm"] == pytest.approx(BPM, rel=0.03)
    period = 60 / BPM
    gaps = sorted(b - a for a, b in zip(pred["beats"], pred["beats"][1:]))
    assert len(pred["beats"]) >= 30
    assert gaps[len(gaps) // 2] == pytest.approx(period, rel=0.05)
    assert pred["downbeats"] is None and pred["sections"] is None and pred["vocal_spans"] is None
    assert (pred["key"] is not None) == (program == "essentia")
