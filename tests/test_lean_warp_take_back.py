"""A correction that moves finished audio stays only where the drums' own struck hits do not read worse for it
(``one_tempo.take_back``). Synthetic drums at 120 BPM: a beat is 0.5 s, a bar 2 s."""

from __future__ import annotations

import numpy as np

from djai.lean import one_tempo as ot
from test_lean_one_tempo import RATE, drums, song, tracked

BEAT = 0.5


def hump(now, centre_s: float, half_s: float, late_s: float) -> np.ndarray:
    """``late_s`` at ``centre_s``, eased to nothing ``half_s`` on either side."""
    u = np.clip((np.asarray(now, float) - centre_s) / half_s, -1.0, 1.0)
    return late_s * 0.5 * (1.0 + np.cos(np.pi * u))


def warp(x: np.ndarray, late) -> tuple[np.ndarray, np.ndarray]:
    now = np.arange(len(x)) / RATE
    return np.arange(len(x), dtype=float), (now + late(now)) * RATE


def beside_the_line(x: np.ndarray, rate: int, start_s: float) -> np.ndarray:
    """Seconds every struck hit on a beat stands from the middle of them."""
    off = (ot.struck_times(x, rate) - start_s + BEAT / 2) % BEAT - BEAT / 2
    off = off[np.abs(off) < 0.08]
    return np.abs(off - np.median(off))


def test_a_true_line_keeps_its_place_under_one_false_reading_of_17_ms():
    x = drums(np.arange(96) * BEAT)                                    # every hit on the line
    now, pos = warp(x, lambda t: hump(t, 22.0, 6.0, 0.017))            # bars 9 to 14 asked for up to 17 ms
    got, runs = ot.take_back(pos, x, RATE, 0.0, BEAT)
    assert len(runs) == 1 and 16.0 <= runs[0][0] <= 20.0 and 24.0 <= runs[0][1] <= 28.0
    inside = (now >= runs[0][0] * RATE) & (now < runs[0][1] * RATE)
    assert np.array_equal(got[inside], now[inside])                    # taken out to the last sample
    clear = (now < (runs[0][0] - 4 * BEAT) * RATE) | (now >= (runs[0][1] + 4 * BEAT) * RATE)
    assert np.array_equal(got[clear], pos[clear])                      # more than a bar away: untouched
    assert np.diff(got).min() > 0                                      # eased, never run backwards
    assert np.abs(np.diff(got - now)).max() < 0.02                     # ... nor faster than 2 % against the file


def test_a_correction_that_reads_true_stays_whole():
    beats = np.arange(96) * BEAT
    x = drums(beats + hump(beats, 22.0, 6.0, 0.017))                   # the drums really are late there
    _, pos = warp(x, lambda t: hump(t, 22.0, 6.0, 0.017))             # ... and the correction takes it out
    got, runs = ot.take_back(pos, x, RATE, 0.0, BEAT)
    assert runs == [] and np.array_equal(got, pos)


def test_a_reading_inside_the_noise_takes_nothing_back():
    x = drums(np.arange(96) * BEAT)
    _, pos = warp(x, lambda t: hump(t, 22.0, 6.0, 0.002))
    got, runs = ot.take_back(pos, x, RATE, 0.0, BEAT)
    assert runs == [] and np.array_equal(got, pos)


def test_two_struck_hits_are_not_enough_to_take_a_bar_back():
    x = drums(np.arange(96) * BEAT)
    for at in (20.5, 21.5):                                            # bar 11 holds two hits: on its first and third beat
        x[int((at - 0.25) * RATE) : int((at + 0.25) * RATE)] = 0.0
    _, pos = warp(x, lambda t: hump(t, 21.0, 1.0, 0.017))              # only the bar with two hits is moved
    got, runs = ot.take_back(pos, x, RATE, 0.0, BEAT)
    assert runs == [] and np.array_equal(got, pos)


def test_bars_with_no_struck_hit_to_judge_them_are_not_moved_by_more_than_the_noise():
    x = drums(np.arange(96) * BEAT)
    x[int(16.0 * RATE) : int(28.0 * RATE)] = 0.0                       # bars 9 to 14: nothing struck, so nothing to judge by
    now, pos = warp(x, lambda t: hump(t, 22.0, 6.0, 0.017))
    got, runs = ot.take_back(pos, x, RATE, 0.0, BEAT)
    assert len(runs) == 1 and runs[0][0] <= 20.0 and runs[0][1] >= 24.0
    inside = (now >= 16.0 * RATE) & (now < 28.0 * RATE)
    assert np.abs(got - now)[inside].max() <= ot.TAKE_BACK_S * RATE
    clear = (now < 12.0 * RATE) | (now >= 32.0 * RATE)
    assert np.array_equal(got[clear], pos[clear])
    _, small = warp(x, lambda t: hump(t, 22.0, 6.0, 0.002))            # a move inside the noise needs no witness
    got, runs = ot.take_back(small, x, RATE, 0.0, BEAT)
    assert runs == [] and np.array_equal(got, small)


def test_a_false_second_reading_of_the_stretched_drums_is_not_followed(monkeypatch):
    beats = 0.3 + np.arange(256) * BEAT
    mix, stems = song(beats)
    real, calls = ot.drift_correction, []

    def second_lies(hits, out_t):
        calls.append(1)
        if len(calls) < 2:
            return real(hits, out_t)
        return hump(out_t, 40.0, 6.0, 0.017), {"applied": True}

    monkeypatch.setattr(ot, "drift_correction", second_lies)
    s = ot.remake(mix, stems, tracked(beats), tracked(beats)[::4], RATE)
    back = s.report["drift_correction"]["second_pass"]["taken_back_s"]
    assert len(back) == 1 and back[0][0] < 40.0 < back[0][1]
    assert beside_the_line(s.stems["drums"], s.rate, s.beat0 / s.rate).max() < 0.006     # every hit still where it was


def test_a_false_window_reading_is_not_warped_into_the_polish(monkeypatch):
    x = drums(np.arange(192) * BEAT)
    windows = [{"bar": 1 + 8 * i, "bars": 16} for i in range(5)]
    asked = iter([{"drift_ms": 17.0, "windows": windows}, {"drift_ms": 1.0, "windows": windows}])
    monkeypatch.setattr(ot.grid_view, "measure", lambda *a, **kw: next(asked))
    monkeypatch.setattr(ot, "own_drift", lambda *a: 1.0)
    monkeypatch.setattr(ot, "drum_readings", lambda *a: [[0.0, 17.0, 0.0, 0.0, 0.0]] * 3)
    moved, info = ot.polish({"drums": x.copy(), "mix": x.copy()}, RATE, 120.0, 0)
    assert info["taken_back_s"] and info["applied"]
    assert beside_the_line(moved["drums"], RATE, 0.0).max() < 0.005
