"""DJAI-323: facts confirmed from outside the audio (``confirmed.json``) move the engine's first-vocal bar.
Pure functions plus the cache rule of ``analyze``; no models, no real audio."""
from __future__ import annotations

import json

import numpy as np
import pytest

from djai.lean import analyze, confirmed
from djai.lean.audio_io import save_wav

BARS = [0.41 + i * 1.856 for i in range(130)]          # Track06's grid: bar 24 starts at 44.95 s


def write(work, data):
    work.mkdir(parents=True, exist_ok=True)
    (work / confirmed.CONFIRMED_FILE).write_text(json.dumps(data), encoding="utf-8")


def test_no_file_changes_nothing(tmp_path):
    assert confirmed.load_confirmed(tmp_path) is None


def test_a_valid_file_is_returned(tmp_path):
    write(tmp_path, {"first_vocal_s": 45.0, "source": "genius.com + owner", "opens_with": "chorus"})
    got = confirmed.load_confirmed(tmp_path)
    assert got["first_vocal_s"] == 45.0 and got["opens_with"] == "chorus"


@pytest.mark.parametrize("data", [{}, {"first_vocal_s": "45"}, {"first_vocal_s": -1}, {"first_vocal_s": True},
                                  {"first_vocal_s": float("inf")}, [1, 2]])
def test_a_malformed_file_is_an_error_not_ignored(tmp_path, data):
    write(tmp_path, data)
    with pytest.raises(ValueError):
        confirmed.load_confirmed(tmp_path)


def test_invalid_json_is_an_error(tmp_path):
    (tmp_path / confirmed.CONFIRMED_FILE).write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError):
        confirmed.load_confirmed(tmp_path)


def test_the_nearest_bar_start_is_chosen():
    assert confirmed.bar_for_time(BARS, 45.0) == 24
    assert confirmed.bar_for_time(BARS, 44.5) == 24          # within the tolerance of bar 24
    assert confirmed.bar_for_time(BARS, 0.0) == 0


def test_a_time_far_from_every_bar_start_is_not_applied():
    gappy = [0.0, 10.0, 20.0]
    assert confirmed.bar_for_time(gappy, 100.0) is None          # 90 s from the nearest bar start, a bar is 10 s
    assert confirmed.bar_for_time(gappy, 3.0) == 0               # 0.3 bar from bar 0: applies


def test_fewer_than_two_bars_cannot_place_a_time():
    assert confirmed.bar_for_time([0.0], 1.0) is None


def test_analyze_recomputes_when_the_confirmed_file_changed_and_reuses_the_cache_otherwise(tmp_path, monkeypatch):
    song = tmp_path / "s.wav"
    save_wav(song, np.zeros((100, 2), np.float32), 44100)
    work = tmp_path / "work"
    work.mkdir()
    cached = {"confirmed_input": None, "marker": "cached"}
    (work / "analysis.json").write_text(json.dumps(cached), encoding="utf-8")
    monkeypatch.setattr(analyze, "stems_aligned", lambda rec: True)
    monkeypatch.setattr(analyze, "ensure_stem_check", lambda rec, path, w: rec)

    assert analyze.analyze(song, work)["marker"] == "cached"          # no confirmed file, cache valid: reused

    class Recomputed(Exception):
        pass

    def stop(*_a, **_k):
        raise Recomputed()
    monkeypatch.setattr(analyze, "load", stop)                          # reached only when the cache is not reused
    write(work, {"first_vocal_s": 45.0})
    with pytest.raises(Recomputed):
        analyze.analyze(song, work)                                     # the confirmed file appeared: recompute
