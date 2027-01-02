"""``lean/pulse.py``: the tempo read from the drums alone, and what the build does with it (DJAI-538)."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from djai.lean import bar_mend, pulse
from test_lean_one_tempo import RATE, song


def made(bpm, beats=160):
    at = 1.0 + np.arange(beats) * 60.0 / bpm
    return at, song(at)[1]


@pytest.mark.parametrize("bpm", [82.0, 104.3, 125.0])
def test_a_steady_song_reads_its_own_tempo_or_its_half_or_double(bpm):
    _, stems = made(bpm)
    found = pulse.read(stems["drums"], RATE)
    assert found.clear and pulse.same_tempo(found.bpm, bpm, 0.005)
    assert pulse.score_at(stems["drums"], RATE, bpm) > 3 * pulse.score_at(stems["drums"], RATE, bpm * 1.1)


def test_a_tracker_counting_something_else_is_replaced_by_the_pulse():
    at, stems = made(82.0)
    wrong = 1.0 + np.arange(176) * 60.0 / 90.0
    beats, downs, told = bar_mend.steadied(stems, RATE, wrong, wrong[::4])
    assert told["used"] and pulse.same_tempo(60.0 / np.median(np.diff(beats)), 82.0, 0.005)
    hit = np.abs(beats[4:40, None] - at[None, :]).min(axis=1)
    assert np.median(hit) < 0.02 and len(downs) >= len(beats) // 4


def test_a_tracker_under_two_percent_off_does_not_count_as_agreeing():
    assert not pulse.same_tempo(159.0, 80.9) and pulse.same_tempo(161.5, 80.9) and pulse.same_tempo(80.9, 80.9)
    _, stems = made(82.0)
    near = 1.0 + np.arange(176) * 60.0 / (82.0 * 2 * 0.983)
    assert bar_mend.steadied(stems, RATE, near, near[::4])[2]["used"]


def test_a_tracker_that_agrees_is_left_alone():
    at, stems = made(100.0)
    beats, _, told = bar_mend.steadied(stems, RATE, at, at[::4])
    assert not told["used"] and np.array_equal(beats, at)


@pytest.mark.parametrize("maps, wins", [
    ({"followed": (0, 0, 0.3), "smooth": (25, 0, 0.8), "line": (0, 0, 0.9)}, "line"),     # several clean: the line first
    ({"followed": (0, 0, 0.3), "line": (0, 2, 0.0), "smooth": (34, 0, 0.8)}, "followed"),  # clean beats any breach
    ({"quantised": (0, 38, 2.8), "smooth": (1, 0, 0.3)}, "smooth"),                        # all break: the least
    ({"quantised": (0, 1, 2.8), "smooth": (9, 0, 0.3)}, "quantised"),
    ({"line": (9, 0, 0.5), "followed": (0, 0, 30.0)}, "line")])                            # past the speed limit
def test_a_map_that_breaks_nothing_beats_one_that_does_and_the_order_settles_the_rest(maps, wins):
    def built(off, doubled, speed):
        return SimpleNamespace(report={"bar_check": {"off": [0] * off}, "max_speed_change_pct": speed,
                                       "hit_damage": {"missing": 0, "weaker": 0, "doubled": doubled},
                                       "drift_over": {"song_drift": 0, "grid_drift": 0}})

    found = {name: built(*figures) for name, figures in maps.items()}
    assert bar_mend._fewest(found, lambda song: bar_mend.damage(song, None, None)) == wins


@pytest.mark.parametrize("maps, wins", [
    ({"stretches": ([112.0, -294.0, 49.0], 0, 0.8), "line": ([], 0, 47.8), "followed": ([300.0], 0, 48.0)}, "line"),   # a wrong bar never beats none
    ({"stretches": ([40.0, -90.0, 150.0], 0, 0.8), "line": ([], 0, 47.8)}, "stretches"),                              # loose bars: as before
    ({"stretches": ([400.0], 0, 0.8), "line": ([200.0], 0, 47.8)}, "stretches"),                                      # wrong bars in all: as before
    ({"smooth": ([], 2, 5.0), "line": ([], 0, 47.8), "stretches": ([-200.0], 0, 0.5)}, "smooth")])                    # among the rest the limit holds
def test_a_build_with_a_bar_off_by_more_than_a_quarter_beat_never_beats_one_without(maps, wins):
    def built(off_ms, doubled, speed):                                          # at 94 BPM a quarter beat is 160 ms
        return SimpleNamespace(bpm=94.0, report={"bar_check": {"off": [{"bar": k + 1, "off_ms": ms} for k, ms in enumerate(off_ms)]},
                                                 "max_speed_change_pct": speed, "hit_damage": {"missing": 0, "weaker": 0, "doubled": doubled},
                                                 "drift_over": {"song_drift": 0, "grid_drift": 0}})

    found = {name: built(*figures) for name, figures in maps.items()}
    assert bar_mend._fewest(found, lambda song: bar_mend.damage(song, None, None)) == wins


def test_a_bar_that_runs_far_beside_the_usual_beat_is_named():
    source = np.arange(64) * 0.5
    source[21:] += 0.1                  # one beat 20 % long, in bar 6
    assert bar_mend.fast_bars(source.tolist()) == [6]
    assert bar_mend.fast_bars((np.arange(64) * 0.5).tolist()) == []


def test_a_cut_is_no_change_of_speed():
    source = np.arange(64) * 0.5
    source[30:] += 1.0                  # two beats of the recording left out before beat 30
    source[45:] += 0.1                  # and one beat 20 % long, in bar 12
    assert bar_mend.fast_bars(source.tolist()) == [8, 12]
    assert bar_mend.fast_bars(source.tolist(), [29]) == [12]


def test_a_grid_starts_its_bars_on_the_beat_the_tracker_calls_one():
    beats = np.arange(0.2, 60.0, 0.5)
    drums = np.zeros((60 * RATE, 2), np.float32)
    for t in beats[::4]:                       # the low hits alone would say: the first grid beat
        at = int(t * RATE)
        drums[at : at + 400] = np.sin(2 * np.pi * 60 * np.arange(400) / RATE)[:, None]
    assert pulse.named_one(beats, beats[2::4] + 0.03) == 2
    _, downs = pulse.grid(drums, RATE, 120.0, downbeats_s=beats[2::4])
    assert round((downs[0] - beats[0]) / 0.5) % 4 == 2
    assert pulse.named_one(beats, beats[2::4][:3]) is None             # too few to say
    assert pulse.named_one(beats, beats[2::4] + 0.25) is None          # half a beat off every grid beat
    assert pulse.named_one(beats, None) is None


def test_the_bar_where_a_song_leaves_its_tempo_is_named():
    steady = np.arange(0, 400) * 0.5
    faster = np.concatenate([steady[:257], steady[256] + 0.43 * np.arange(1, 144)])      # from bar 65 on, 16 % faster
    assert bar_mend.tempo_leaves(faster) == 65
    assert bar_mend.tempo_leaves(steady) is None
    one_odd_bar = steady.copy()
    one_odd_bar[200:] += 0.3
    assert bar_mend.tempo_leaves(one_odd_bar) is None


@pytest.mark.parametrize("steady, line_unread, wins", [(True, 1, "line"), (False, 1, "followed"), (False, 0, "line")])
def test_a_song_of_no_one_pulse_is_not_laid_on_a_line_that_could_not_be_read(steady, line_unread, wins):
    """A line that stretches nothing damages no hit: where its drift cannot be read, that says nothing of a song that wanders."""
    def built(unread, doubled):
        return SimpleNamespace(report={"bar_check": {"off": []}, "max_speed_change_pct": 0.0,
                                       "hit_damage": {"missing": 0, "weaker": 0, "doubled": doubled},
                                       "drift_over": {"song_drift": None if unread else 0, "grid_drift": 0}})

    found = {"followed": built(1, 1), "line": built(line_unread, 0)}
    assert bar_mend._fewest(found, lambda song: bar_mend.damage(song, None, None), steady) == wins
