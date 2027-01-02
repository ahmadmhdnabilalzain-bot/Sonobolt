"""Unevenness that we made: the recording's own drum hits in the recording and in the finished file (DJAI-662)."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean import uneven

RATE, BEAT, BARS = 22050, 0.5, 12
GRID = 1.0 + BEAT * np.arange(4 * BARS).reshape(BARS, 4)          # the straight beats of the finished file
BASE = GRID + 3.0                                                 # where the recording has them: three seconds later


def audio(hits):
    x = np.zeros(int((1.0 + BEAT * 4 * BARS + 6.0) * RATE), np.float32)
    t = np.arange(int(0.06 * RATE)) / RATE
    burst = (np.sin(2 * np.pi * 120 * t) * np.exp(-t * 60)).astype(np.float32)
    for at in np.ravel(hits):
        if np.isfinite(at):
            x[int(round(at * RATE)):int(round(at * RATE)) + len(burst)] += burst
    return x


def read(rec_hits, file_hits):
    places = [(bar + 9, bar, BASE[bar], GRID[bar]) for bar in range(BARS)]
    return uneven.read(audio(rec_hits), audio(rec_hits), audio(file_hits), RATE, places)


def moved(hits, bar, beats, seconds):
    out = hits.copy()
    out[bar, list(beats)] += seconds
    return out


def test_hits_left_where_they_were_are_even():
    found = read(BASE, GRID)
    assert (found["verdict"], found["off"], found["unknown"]) == ("ok", [], []) and found["worst_ms"] < 3


@pytest.mark.parametrize("beats, seconds, least", [((1, 2), 0.04, 25), ((3,), -0.03, 18), ((0, 1, 2, 3), 0.1, 60)])
def test_hits_we_moved_are_one_fault_with_the_bar(beats, seconds, least):
    found = read(BASE, moved(GRID, 5, beats, seconds))
    assert found["verdict"] == "fault" and [row["bar"] for row in found["off"]] == [14], found
    assert found["worst_ms"] > least and set(found["off"][0]["around"]) <= set(range(9, 21)) - {14}, found


def test_a_step_handed_back_over_five_bars_is_found_by_the_long_window(monkeypatch):
    rec, file = BASE.copy(), GRID.copy()
    rec[8:] += 0.12                                                   # the recording steps at a bar line
    file[3:8] -= np.linspace(0.0, 0.12, 20).reshape(5, 4)             # and the map hands it back over the five bars before
    found = read(rec, file)
    assert found["verdict"] == "fault" and all(12 <= row["bar"] <= 17 for row in found["off"]), found
    monkeypatch.setattr(uneven, "WINDOWS", (3,))                      # inside three bars a ramp is only another tempo
    assert read(rec, file)["worst_ms"] < found["worst_ms"]


def test_a_slow_honest_drift_that_the_map_straightens_is_no_fault():
    n = np.arange(BASE.size).reshape(BASE.shape)
    found = read(BASE + 0.0002 * n**2, GRID)
    assert (found["verdict"], found["off"]) == ("ok", []), found


@pytest.mark.parametrize("by, verdict", [(0.025, "not known"), (0.007, "ok"), (0.002, "ok")])
def test_a_players_loose_line_carried_through_is_no_fault(by, verdict):
    loose = np.random.default_rng(3).uniform(-by, by, BASE.shape)
    found = read(BASE + loose, GRID + loose)
    assert (found["verdict"], found["off"]) == (verdict, []), found
    assert bool(found["uneven"]) == (verdict == "not known")


def test_a_loose_player_made_straighter_is_no_fault():
    loose = np.random.default_rng(3).uniform(-0.025, 0.025, BASE.shape)
    assert read(BASE + loose, GRID)["off"] == []


def test_a_move_over_a_silent_beat_is_no_fault_and_a_bar_with_too_few_hits_is_not_known():
    rec, file = BASE.copy(), GRID.copy()
    rec[4, 2] = file[4, 2] = np.nan                         # nothing is struck there: a step handed over it is not heard
    rec[7, 1:] = file[7, 1:] = np.nan                       # one hit in the bar
    found = read(rec, file)
    assert found["verdict"] == "ok" and found["unknown"] == [{"bar": 16, "song_bar": 8, "hits": 1}], found


def test_without_a_hit_nothing_is_claimed():
    none = np.full(BASE.shape, np.nan)
    assert read(none, none)["verdict"] == "not known"


def test_a_hit_a_sixteenth_beside_a_beat_is_not_that_beat_struck():
    rec, file = BASE.copy(), GRID.copy()
    for bar, beat in ((5, 3), (6, 3)):                        # nothing on the beat, a stroke a sixteenth before it
        rec[bar, beat] -= BEAT / 4
        file[bar, beat] -= BEAT / 4
    found = read(rec, file)
    assert (found["verdict"], found["off"]) == ("ok", []), found


def test_a_looped_intro_is_read_run_by_run_and_a_move_after_it_is_still_found():
    order = [2, 3, 4, 5, 2, 3, 4, 5, 6, 7, 8, 9]                    # four bars twice, then on: where each bar of the file comes from
    rec = BASE[order]
    places = [(k + 1, source, rec[k], GRID[k]) for k, source in enumerate(order)]
    heard = audio(BASE)
    even = uneven.read(heard, heard, audio(GRID), RATE, places)
    assert (even["verdict"], even["uneven"], even["judged"]) == ("ok", [], 12), even
    found = uneven.read(heard, heard, audio(moved(GRID, 2, (1, 2), 0.05)), RATE, places)
    assert [(row["bar"], row["song_bar"]) for row in found["off"]] == [(3, 5)], found


def _followed(seed, moved_bars=()):
    """A loose player (a spread of 15 to 25 ms) who also speeds up and slows down, rendered bar by bar onto the grid by the
    true map of those bars. ``moved_bars``: ``(bar, seconds)`` we then move in the file. Returns what ``read`` says."""
    rng = np.random.default_rng(seed)
    long = 4 * BEAT * (1 + rng.uniform(-0.03, 0.03, BARS))          # the player's own bar lengths
    starts = 4.0 + np.r_[0.0, np.cumsum(long)[:-1]]
    rec_beats = starts[:, None] + long[:, None] * np.arange(4) / 4   # the map: where his bars and beats truly are
    spread = rng.uniform(0.015, 0.025)
    rec = rec_beats + rng.uniform(-spread, spread, BASE.shape)
    out = GRID[:, :1] + (rec - starts[:, None]) * (4 * BEAT / long[:, None])
    for bar, seconds in moved_bars:
        out[bar] += seconds
    places = [(bar + 9, bar, rec_beats[bar], GRID[bar]) for bar in range(BARS)]
    heard = audio(rec)
    return uneven.read(heard, heard, audio(out), RATE, places)


def _names(found, bar):
    return any(bar + 9 in (row["bar"], *row["around"]) for row in found["off"])


def test_a_loose_player_under_a_true_map_change_is_no_fault():
    assert [seed for seed in range(10) if _followed(seed)["off"]] == []


@pytest.mark.parametrize("shift", [(0.064, 0.128, 0.192), (0.192, 0.192, 0.192)])
def test_bar_lines_the_map_has_in_the_wrong_place_are_found_though_file_and_count_moved_together(shift):
    true_lines, grid_lines = 4.0 + 4 * BEAT * np.arange(BARS + 1), 1.0 + 4 * BEAT * np.arange(BARS + 1)
    wrong = true_lines.copy()
    wrong[5:8] += shift                                               # the hits near these lines are no longer at the mapped beats
    out = np.interp(BASE, wrong, grid_lines)                          # the render follows the wrong map
    places = [(b + 9, b, np.interp(grid_lines[b] + BEAT * np.arange(4), grid_lines, wrong), GRID[b]) for b in range(BARS)]
    found = uneven.read(audio(BASE), audio(BASE), audio(out), RATE, places)
    assert found["verdict"] == "fault" and all(5 <= row["song_bar"] <= 10 for row in found["off"]), found
    assert found["unknown"] == [], found


LINES = 4.0 + 4 * BEAT * np.arange(25)                          # 24 bars of the recording, four beats each


def moved_map(hits, moved=()):
    """``uneven.moves`` on a drummer playing ``hits`` and a map of his bar lines, ``moved``: ``(line, seconds)``."""
    wrong = LINES.copy()
    for line, seconds in moved:
        wrong[line] += seconds
    clock = [[float(1.0 + 4 * BEAT * k), float(at)] for k, at in enumerate(wrong)]
    t = np.arange(int(0.06 * RATE)) / RATE
    burst = (np.sin(2 * np.pi * 120 * t) * np.exp(-t * 60)).astype(np.float32)
    x = np.zeros(int((LINES[-1] + 2) * RATE), np.float32)
    for at in np.ravel(hits):
        if np.isfinite(at):
            x[int(round(at * RATE)):int(round(at * RATE)) + len(burst)] += burst
    return uneven.moves(x, RATE, clock)


def beats_on(lines):
    return np.concatenate([np.linspace(a, b, 4, endpoint=False) for a, b in zip(lines[:-1], lines[1:])])


def test_a_map_on_the_drummers_bar_lines_moves_nowhere():
    found = moved_map(beats_on(LINES))
    assert (found["verdict"], found["off"]) == ("ok", []), found


def test_three_lines_the_map_moves_and_the_drummer_does_not_are_one_fault():
    found = moved_map(beats_on(LINES), [(8, -0.192), (9, -0.121), (10, -0.05)])
    assert [(row["song_bar"], round(row["map_ms"], -1), row["around"]) for row in found["off"]] == [(9, -190, [10])], found


def test_a_step_or_a_drift_the_drummer_plays_and_the_map_follows_is_no_move():
    step, drift = LINES.copy(), LINES + 0.0006 * np.arange(25) ** 2
    step[12:] += 0.12
    for lines in (step, drift):
        found = moved_map(beats_on(lines), [(k, lines[k] - LINES[k]) for k in range(25)])
        assert found["off"] == [], found


def test_a_loose_drummer_is_no_move_and_does_not_hide_one():
    loose = beats_on(LINES) + np.random.default_rng(5).uniform(-0.025, 0.025, 96)
    assert moved_map(loose)["off"] == []
    assert [row["song_bar"] for row in moved_map(loose, [(8, -0.192), (9, -0.121)])["off"]] == [9]


def test_where_nothing_is_struck_a_moved_line_is_not_known():
    hits = beats_on(LINES)
    hits[4 * 6:4 * 12] = np.nan
    found = moved_map(hits, [(8, -0.192), (9, -0.121)])
    assert found["off"] == [] and {9, 10} <= set(found["unknown"]), found
