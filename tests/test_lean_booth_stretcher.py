"""The second stretcher for voice and melody (DJAI-579): a choice, never the way unasked; lengths and places stay exact."""
from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("python_stretch")

from djai.lean import stretch  # noqa: E402
from djai.lean.booth import engine  # noqa: E402
from test_lean_booth_controls import BAR, RATE, _level, _score, _tones  # noqa: E402


def test_it_is_a_choice_for_voice_and_melody_and_never_for_the_bass_or_unasked():
    assert stretch.part_lock("voice", 1.1, "signalsmith").signalsmith and stretch.part_lock("melody", 1.0, "signalsmith").signalsmith
    assert stretch.part_lock("bass", 1.1, "signalsmith") == stretch.part_lock("bass", 1.1) and stretch.part_lock("bass").r3
    assert stretch.part_lock("drums", 1.0, "signalsmith") is None
    assert not stretch.part_lock("voice").signalsmith


@pytest.mark.parametrize("tempo, pitch", [(0.94, 1.0), (1.06, 1.0), (1.0, 2 ** (2 / 12)), (1.06, 2 ** (-2 / 12))])
def test_lengths_are_sample_exact_and_a_burst_stays_in_its_place(tempo, pitch):
    x = np.zeros((6 * RATE, 2), np.float32)
    n = int(0.1 * RATE)
    burst = (0.5 * np.sin(2 * np.pi * 880 * np.arange(n) / RATE) * np.hanning(n)).astype(np.float32)
    x[3 * RATE:3 * RATE + n] = burst[:, None]
    bounds, lens = [RATE, 5 * RATE], [int(round(4 * RATE / tempo))]
    out = stretch.warp(x, bounds, lens, RATE, keep_pitch=True, keylock=stretch.part_lock("voice", pitch, "signalsmith"))
    assert len(out) == lens[0]
    centre = np.sum(np.arange(len(out)) * out[:, 0] ** 2) / np.sum(out[:, 0] ** 2)
    assert abs(centre - (2 * RATE + n / 2) / tempo) < 0.005 * RATE
    again = stretch.warp(x, bounds, lens, RATE, keep_pitch=True, keylock=stretch.part_lock("voice", pitch, "signalsmith"))
    assert np.array_equal(out, again)


def test_a_play_takes_it_and_without_it_nothing_changes(tmp_path):
    songs = {"01": _tones()}
    plain = engine.render(_score(key=2), songs, limit=False, cache=tmp_path).audio
    same = engine.render(_score(key=2, stretcher="standard"), songs, limit=False, cache=tmp_path).audio
    other = engine.render(_score(key=2, stretcher="signalsmith"), songs, limit=False, cache=tmp_path).audio
    assert np.array_equal(plain, same) and len(other) == len(plain)
    part = slice(2 * BAR, 3 * BAR)
    assert _level(other[part], 1000 * 2 ** (2 / 12)) > 0.05                       # the voice, two semitones up
    assert np.sqrt(np.mean(other[part] ** 2)) == pytest.approx(np.sqrt(np.mean(plain[part] ** 2)), rel=0.1)
    assert np.abs(other - plain).max() > 1e-4


def test_an_unknown_or_missing_stretcher_is_refused_in_words(monkeypatch):
    songs = {"01": _tones()}
    refused, _ = engine.sc.check(_score(stretcher="magic"), songs, RATE)
    assert refused and "stretcher is one of" in refused[0]
    monkeypatch.setattr(engine.sc, "has_signalsmith", lambda: False)
    refused, _ = engine.sc.check(_score(stretcher="signalsmith"), songs, RATE)
    assert refused and "python-stretch" in refused[0]
