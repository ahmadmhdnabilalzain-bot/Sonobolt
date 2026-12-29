"""Bars laid again from the untouched song (DJAI-660). Made-up sound; the damage is made on purpose."""
from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("librosa")

from djai.lean import lay_bars  # noqa: E402
from djai.lean.groove_types import Edit, Song  # noqa: E402
from djai.lean.one_tempo import one_ratio  # noqa: E402
from made_songs import SONGS, make  # noqa: E402

RATE = 44100


@pytest.fixture(scope="module")
def source():
    parts = {k: v[:int(24 * 4 * 60 / 122 * RATE)] for k, v in make(SONGS["c09"]).items()}
    return parts.pop("mix"), parts


def _song(source):
    mix, stems = source
    return Song(mix.copy(), {k: v.copy() for k, v in stems.items()}, 122.0, 0, 23, RATE, {"native_bpm": 122.0})


def _spoilt(source, first=10, last=12, late_s=0.045):
    """Bars ``first`` to ``last`` play twice, the second time late and softer: doubled kicks, as a bad join leaves them."""
    song = _song(source)
    a, b, by = song.at(first - 1), song.at(last), int(late_s * RATE)
    for x in (song.mix, *song.stems.values()):
        x[a + by:b] += 0.9 * x[a:b - by].copy()
    return song, a, b


def test_spoilt_bars_are_laid_again_and_nothing_else_moves(source):
    song, a, b = _spoilt(source)
    done = lay_bars.lay(song, *source, [(10, 12)])
    [told] = done.report["laid_bars"]
    assert told["done"] and told["before"] > 5 and told["after"] == 0 and abs(told["speed_pct"]) < 0.05 and told["drift_ms"] < 10
    for mine, was, true in ((done.mix, song.mix, source[0]), *((done.stems[k], song.stems[k], source[1][k]) for k in song.stems)):
        assert np.array_equal(mine[:a], was[:a]) and np.array_equal(mine[b:], was[b:])
        fade = int(lay_bars.FADE_S * RATE)
        assert np.abs(mine[a + fade:b - fade] - true[a + fade:b - fade]).max() < 0.02
    assert np.abs(np.diff(done.mix[a - 50:a + 400, 0])).max() <= 1.1 * np.abs(np.diff(source[0][a - 50:a + 400, 0])).max()      # no click at the line


def test_a_player_who_breathed_is_put_on_the_lines_at_one_speed(source):
    """The untouched song plays the run 1 % slower than ours; before and after it runs as ours does."""
    mix, stems = source
    song, a, b = _spoilt(source)
    n = int(round((b - a) * 1.01))
    slow = {k: np.concatenate((x[:a], one_ratio(x[a:b], (b - a) / n, RATE, n), x[b:])) for k, x in {"mix": mix, **stems}.items()}
    done = lay_bars.lay(song, slow.pop("mix"), slow, [(10, 12)])
    [told] = done.report["laid_bars"]
    assert told["done"] and told["speed_pct"] == pytest.approx(1.0, abs=0.15) and told["after"] == 0 and told["drift_ms"] < 12


def test_too_much_speed_is_refused_and_says_so(source):
    mix, stems = source
    song, a, b = _spoilt(source)
    n = int(round((b - a) * 1.035))
    slow = {k: np.concatenate((x[:a], one_ratio(x[a:b], (b - a) / n, RATE, n), x[b:])) for k, x in {"mix": mix, **stems}.items()}
    done = lay_bars.lay(song, slow.pop("mix"), slow, [(10, 12)])
    [told] = done.report["laid_bars"]
    assert not told["done"] and "of speed" in told["why"] and done.mix is song.mix


def test_good_bars_are_left_alone(source):
    song = _song(source)
    done = lay_bars.lay(song, *source, [(10, 12), (22, 40)])
    assert [t["done"] for t in done.report["laid_bars"]] == [False, False] and done.mix is song.mix
    assert "no better" in done.report["laid_bars"][0]["why"] and "bars 1 to 23" in done.report["laid_bars"][1]["why"]


def test_drift_inside_a_long_run_is_told(source):
    """One speed cannot follow a player who pushes and then drags: the lines are right, the middle is not, and it says by how much."""
    mix, stems = source
    song, a, b = _spoilt(source, 8, 15)
    t = np.arange(b - a) / (b - a)
    read = a + (b - a) * t + 0.03 * RATE * np.sin(2 * np.pi * t) * np.minimum(1, np.minimum(t, 1 - t) * 20)
    bent = {k: x.copy() for k, x in {"mix": mix, **stems}.items()}
    for x in bent.values():
        x[a:b] = np.stack([np.interp(read, np.arange(len(x)), x[:, c]) for c in range(2)], axis=1)
    done = lay_bars.lay(song, bent.pop("mix"), bent, [(8, 15)])
    [told] = done.report["laid_bars"]
    assert told["done"] and 20 <= told["drift_ms"] <= 40


def test_the_file_takes_the_laid_bars_and_nothing_else(source):
    song, a, b = _spoilt(source)
    after = lay_bars.lay(song, *source, [(10, 12)])
    intro = np.random.default_rng(2).normal(0, 0.1, (int(8 * song.bar) + 500, 2)).astype(np.float32)
    file = np.concatenate((intro, 0.5 * song.mix[song.at(4):]))                      # the song from its fifth bar, at half its level
    edit = Edit(file, 122.0, 500, len(intro), 8, RATE, {}, np.concatenate((intro[500:], song.mix[song.at(4):song.at(12)])).mean(axis=1))
    made = lay_bars.into(edit, song, after, 4)
    shift = len(intro) - song.at(4)
    assert np.array_equal(made.audio[:a + shift], file[:a + shift]) and np.array_equal(made.audio[b + shift:], file[b + shift:])
    assert np.abs(made.audio[a + shift:b + shift] - 0.5 * after.mix[a:b]).max() < 1e-3
    assert np.abs(made.plan[a + shift - 500:] - after.mix[a:song.at(12)].mean(axis=1)).max() < 1e-3 and np.array_equal(edit.audio, file)
    assert lay_bars.into(edit, song, song, 4) is edit


def test_an_intro_that_plays_laid_bars_is_known():
    laid = [{"bars": [10, 12], "done": True}, {"bars": [3, 3], "done": False}]
    assert lay_bars.played(laid, [0, 1, 2, 3, 9, 10]) == [10, 11] and lay_bars.played(laid, [2]) == []
