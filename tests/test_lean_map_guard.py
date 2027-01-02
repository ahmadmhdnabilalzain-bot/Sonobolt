"""``lean/map_guard.py``: a later step of the build may not lay bars beside what is played (DJAI-538)."""

from __future__ import annotations

import numpy as np
import pytest
from scipy.signal import butter, sosfiltfilt

from djai.lean import map_guard
from test_lean_one_tempo import RATE, song

BEAT = 0.5
DRUMS = 1.0 + np.arange(128) * BEAT       # drums on an exact 120 BPM grid from 1 s
BEATS = 1.0 + np.arange(-8, 136) * BEAT   # the followed map: right, and like a real one it runs past both ends


def guard(followed, moved):
    _, stems = song(DRUMS)
    return map_guard.keep_where_played(stems, RATE, DRUMS, followed, moved, BEAT)


def as_a_slide_would():
    """Bars 9-12 laid a quarter beat late, as following a slide that was not there."""
    moved = BEATS.copy()
    moved[40:56] += 0.25 * BEAT
    return moved


def as_a_straight_line_would():
    """An intro laid off by a lead that runs out over its first eight bars."""
    moved = BEATS.copy()
    moved[:40] += 0.3 * BEAT
    return moved


@pytest.mark.parametrize("step, bars", [(as_a_slide_would, range(10, 14)), (as_a_straight_line_would, range(2, 10))])
def test_the_followed_map_is_kept_where_a_step_leaves_what_is_played(step, bars):
    kept_map, kept = guard(BEATS, step())
    assert kept and 4 * bars[0] - 3 <= kept[0] <= 4 * bars[0]          # read from every beat, not only bar lines
    for bar in bars:
        assert np.abs(kept_map[4 * bar : 4 * bar + 4] - BEATS[4 * bar : 4 * bar + 4]).max() < 0.005
    assert np.all(np.diff(kept_map) > 0)


def test_a_stretch_that_starts_between_bar_lines_is_kept_from_where_it_starts():
    moved = BEATS.copy()
    moved[41:55] += 0.25 * BEAT
    kept_map, kept = guard(BEATS, moved)
    assert kept and kept[0] <= 41
    assert np.abs(kept_map[41:55] - BEATS[41:55]).max() < 0.005


def test_a_section_the_tracker_sits_beside_is_moved_onto_the_hits():
    moved = BEATS.copy()
    moved[40:72] += 0.035          # eight bars laid 35 ms late: too little for the followed map to be kept instead
    _, stems = song(DRUMS)
    low = sosfiltfilt(butter(4, 800, "low", fs=RATE, output="sos"), stems["drums"], axis=0).astype(np.float32)
    both = {**stems, "bass": low}          # a second witness hears the same hits, without the hats
    out = map_guard.centre_sections(both, RATE, moved, BEAT)
    assert np.abs(out[44:68] - BEATS[44:68]).max() < 0.010
    assert np.abs(out[:32] - BEATS[:32]).max() < 0.005
    assert np.abs(map_guard.centre_sections(both, RATE, BEATS, BEAT) - BEATS).max() < 0.001


def test_a_half_beat_is_left_to_the_edit_step_that_comes_after_the_map():
    moved = BEATS.copy()
    moved[60:] += 0.5 * BEAT          # an extra half beat after a break: it reads off until the edit cuts it out
    kept_map, kept = guard(BEATS, moved)
    assert np.abs(kept_map[62:] - moved[62:]).max() < 0.005
    assert all(at < 60 for at in kept)


def test_a_step_that_puts_bars_right_is_left_alone():
    wrong = as_a_slide_would()
    kept_map, kept = guard(wrong, BEATS)
    assert kept == [] and np.array_equal(kept_map, BEATS)


STEP_AT = 69                                          # the map beat from which the recording lies ``STEP`` later: no bar line
STEP = 0.3 * BEAT
LINE, LATE = BEATS, BEATS + STEP                      # the map of before the step and the map of after it


def stepped(monkeypatch, mute=(), middle=(), guard_joins=73):
    """A recording that steps at ``STEP_AT``; no drums on the map beats of ``mute``; on those of ``middle`` the drums lie between both maps."""
    played = np.where(np.arange(128) >= STEP_AT - 8, DRUMS + STEP, DRUMS)
    struck = played.copy()
    for j in middle:
        struck[j - 8] = BEATS[j] + STEP / 2
    _, stems = song(struck)
    for j in mute:
        stems["drums"][int((struck[j - 8] - 0.03) * RATE) : int((struck[j - 8] + 0.4) * RATE)] = 0.0
    def read(heard, tracked, beat_t, phase, beat_s):                  # the guard's own reading, four beats late with the join
        off = beat_t is LINE
        return [{"state": "off", "off_ms": 150.0} if off and phase + 4 * bar >= guard_joins else {"state": "ok", "off_ms": 0.0}
                for bar in range((len(beat_t) - phase) // 4)]
    monkeypatch.setattr(map_guard, "_states", read)
    return map_guard.keep_where_played(stems, RATE, played, LATE, LINE, BEAT)


def joined_at(out):
    """The first beat of the kept stretch that lies on the later map."""
    return int(np.flatnonzero((np.abs(out - LATE) < 0.005) & (np.arange(len(out)) >= 40))[0])


def unmoved(monkeypatch, **kw):
    monkeypatch.setattr(map_guard, "_join", lambda hits, earlier, later, edge, low, high: (edge, False))
    out, _ = stepped(monkeypatch, **kw)
    monkeypatch.undo()
    return out


def test_the_join_goes_to_the_beat_where_the_hits_change_maps(monkeypatch):
    assert joined_at(unmoved(monkeypatch)) == 73
    out, kept = stepped(monkeypatch)
    assert joined_at(out) == STEP_AT and STEP_AT in kept
    assert np.abs(out[STEP_AT - 12 : STEP_AT - 2] - LINE[STEP_AT - 12 : STEP_AT - 2]).max() < 0.005


@pytest.mark.parametrize("kw", [{"mute": range(STEP_AT - 12, STEP_AT + 12)}, {"middle": range(STEP_AT - 12, STEP_AT + 12)},
                                {"mute": range(STEP_AT, STEP_AT + 16)}], ids=["silent", "undecided", "only the earlier map is struck"])
def test_the_join_stays_where_the_hits_do_not_say(kw, monkeypatch):
    before = unmoved(monkeypatch, **kw)
    assert np.array_equal(stepped(monkeypatch, **kw)[0], before)


def test_hits_on_the_later_side_alone_move_the_join_and_ease_it_over_four_quiet_beats(monkeypatch):
    out, _ = stepped(monkeypatch, mute=range(STEP_AT - 16, STEP_AT))
    assert joined_at(out) == STEP_AT
    assert np.abs(out[STEP_AT - 4 : STEP_AT] - (LINE[STEP_AT - 4 : STEP_AT] + STEP * np.array([0.2, 0.4, 0.6, 0.8]))).max() < 0.005


def test_drums_playing_off_both_maps_keep_the_join_short(monkeypatch):
    out, _ = stepped(monkeypatch, middle=range(STEP_AT - 16, STEP_AT))        # only the later side speaks, and it is not quiet before it
    assert joined_at(out) == STEP_AT
    assert np.abs(out[STEP_AT - 4 : STEP_AT] - (LINE[STEP_AT - 4 : STEP_AT] + STEP * np.array([0.0, 0.0, 1 / 3, 2 / 3]))).max() < 0.005
