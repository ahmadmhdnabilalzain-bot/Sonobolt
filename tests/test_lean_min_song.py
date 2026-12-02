"""DJAI-321: a recording shorter than a minute is not a song; the system refuses it at the very start of analysis,
before stem separation, lyrics or any other cost. One constant serves the engine and the web app.
Synthetic audio only; separation is replaced by a probe that proves whether the gate was passed."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from djai.lean import MIN_SONG_SECONDS, SongTooShort, analyze, intros
from djai.lean.audio_io import save_wav
from djai.lean.web import pipeline

RATE = 44100


class GatePassed(Exception):
    """Raised by the stand-in for stem separation: reaching it means the length gate let the song through."""


@pytest.fixture
def gate_probe(monkeypatch):
    def reached(*_a, **_k):
        raise GatePassed()
    monkeypatch.setattr(analyze, "separate", reached)
    return reached


def tone(path: Path, seconds: float) -> Path:
    t = np.arange(int(seconds * RATE)) / RATE
    x = (0.2 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    save_wav(path, np.stack([x, x], axis=1), RATE)
    return path


def test_the_rule_is_one_minute_and_shared_with_the_web_app():
    assert MIN_SONG_SECONDS == 60.0
    assert pipeline.MIN_SONG_SECONDS == MIN_SONG_SECONDS          # the web pipeline re-exports the engine's constant


def test_a_30_second_file_is_refused_before_any_separation(tmp_path, gate_probe):
    song = tone(tmp_path / "clip.wav", 30)
    with pytest.raises(SongTooShort) as err:
        analyze.analyze(song, tmp_path / "work")
    assert "not a song" in str(err.value) and "30 s" in str(err.value)
    assert isinstance(err.value, ValueError)          # existing callers that catch ValueError still see a refusal


def test_just_under_a_minute_is_refused_and_a_minute_passes_the_gate(tmp_path, gate_probe):
    with pytest.raises(SongTooShort):
        analyze.analyze(tone(tmp_path / "a.wav", 59.0), tmp_path / "wa")
    with pytest.raises(GatePassed):          # 60 s is a song: the work carries on to separation
        analyze.analyze(tone(tmp_path / "b.wav", 60.0), tmp_path / "wb")


def test_the_intros_command_reports_a_short_file_as_refused_and_still_runs_the_rest(tmp_path, gate_probe):
    short = tone(tmp_path / "short.wav", 20)
    rows = intros.run_intros([short], tmp_path / "work", tmp_path / "out")
    assert len(rows) == 1 and rows[0]["status"] == "refused"
    assert "not a song" in rows[0]["reason"]
    assert not list((tmp_path / "out").glob("*.mp3"))
