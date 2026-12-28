"""One crossfader line between two plays (DJ wish list 17): what it is written into, and what the booth then plays."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean.booth import crossfader, engine
from djai.lean.booth.song import DeckSong

RATE, BAR = 44100, 2.0


def _tone(no, hz):
    t = np.arange(int(12 * BAR * RATE)) / RATE
    x = np.stack([0.2 * np.sin(2 * np.pi * hz * t)] * 2, 1).astype(np.float32)
    silent = np.zeros_like(x)
    return DeckSong(no, 120.0, 0, 12, {"mix": x, "drums": silent, "bass": silent, "vocals": silent, "other": x, "instrumental": x, "beat_bass": silent},
                    fixed_trim=0.0)


SONGS = {"01": _tone("01", 440.0), "02": _tone("02", 1000.0)}


def _score(points, curve="cut", **extra):
    plays = [{"id": i, "song": no, "from": 1, "at": 1, "bars": 8} for i, no in (("a", "01"), ("b", "02"))]
    line = {"a": "a", "b": "b", "points": points, "curve": curve}
    return {"bars": 8, "tempo": [[1, 120]], "plays": plays, "crossfader": [line], **extra}


def _heard(audio, bar, hz):
    x = audio[int((bar - 1) * BAR * RATE):int((bar - 0.75) * BAR * RATE)].mean(1)
    t = np.arange(len(x)) / RATE
    return 2 * abs(np.mean(x * np.exp(-2j * np.pi * hz * t)))


def test_a_juggle_is_one_line_and_each_side_is_heard_alone():
    flips = [[1 + k * 0.5, k % 2] for k in range(16)]
    out = engine.render(_score(flips), SONGS, limit=False).audio
    for bar, loud, quiet in ((1.1, 440, 1000), (1.6, 1000, 440), (3.1, 440, 1000), (8.6, 1000, 440)):
        assert _heard(out, bar, loud) > 0.15 and _heard(out, bar, quiet) < 0.002, bar
    both = engine.render(_score([[1, 0.5]]), SONGS, limit=False).audio
    assert _heard(both, 4, 440) > 0.15 and _heard(both, 4, 1000) > 0.15


def test_a_blend_holds_the_power():
    out = engine.render(_score([[3, 0], [5, 1]], "blend"), SONGS, limit=False).audio
    a, b = _heard(out, 4, 440), _heard(out, 4, 1000)
    assert 0.6 < a / 0.2 < 0.8 and abs((a * a + b * b) ** 0.5 - 0.2) < 0.015
    assert _heard(out, 2, 1000) < 0.002 and _heard(out, 6, 440) < 0.002


def test_expanding_writes_level_moves_and_leaves_the_rest():
    score = _score([[1, 0], [2, 1]])
    done = crossfader.expand(score)
    assert "crossfader" not in done and crossfader.expand(done) is done and "moves" not in score["plays"][0]
    assert done["plays"][0]["moves"]["level"] == [[1, 0.0], [2, 0.0], [2, -60.0]]
    assert done["plays"][1]["moves"]["level"] == [[1, -60.0], [2, -60.0], [2, 0.0]]


@pytest.mark.parametrize("change, says", [
    ({"b": "a"}, "two different"), ({"b": "nobody"}, "two different"), ({"points": []}, "points"),
    ({"points": [[1, 2]]}, "points"), ({"points": [[2, 0], [1, 1]]}, "points"), ({"points": [[1, 0, 1]]}, "points"),
    ({"curve": "s"}, "curve"), ({"speed": 2}, "takes a, b")])
def test_a_line_that_cannot_be_played_is_refused(change, says):
    score = _score([[1, 0]])
    score["crossfader"][0].update(change)
    assert any(says in p for p in crossfader.problems(score))
    with pytest.raises(ValueError):
        engine.render(score, SONGS)


def test_a_play_on_the_crossfader_takes_no_level_moves_of_its_own():
    score = _score([[1, 0]])
    score["plays"][0]["moves"] = {"level": [[1, -6]]}
    assert any("level moves" in p for p in crossfader.problems(score))
    twice = _score([[1, 0]])
    twice["crossfader"].append(dict(twice["crossfader"][0]))
    assert any("another crossfader" in p for p in crossfader.problems(twice))
