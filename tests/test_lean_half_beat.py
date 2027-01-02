"""Whether a steady grid sits on the beats or between them (DJAI-538, 662)."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean import bar_mend, groove_build, half_beat
from djai.lean.groove_types import Song

RATE, BEAT, BARS = 22050, 0.5, 16


def burst(x, at_s, hz, length=0.05, gain=1.0):
    at, n = int(at_s * RATE), int(length * RATE)
    x[at : at + n] += (gain * np.sin(2 * np.pi * hz * np.arange(n) / RATE) * np.hanning(n))[:, None]


def test_the_grid_between_the_beats_is_told_apart_from_the_grid_on_them():
    drums, bass = (np.zeros((int(BEAT * 4 * (BARS + 1) * RATE), 2), np.float32) for _ in range(2))
    beats = 1.0 + BEAT * np.arange(4 * BARS)
    for k, t in enumerate(beats):
        burst(drums, t, 60.0)
        burst(drums, t + BEAT / 2, 2500.0, gain=0.2)          # a light stroke between
        if k % 2 == 0:
            burst(bass, t, 90.0, 0.2)
    parts = {"drums": drums, "bass": bass}
    on = half_beat.read(parts, RATE, 1.0, BEAT, BARS, beats)
    moved = half_beat.read(parts, RATE, 1.0 + BEAT / 2, BEAT, BARS - 1, beats)
    assert (on.verdict, moved.verdict) == ("on", "off"), (on.leans, moved.leans)


def test_one_witness_or_an_even_split_is_not_enough():
    assert half_beat.judge({"tracker": -1.0}) == "not known"
    assert half_beat.judge({"tracker": -1.0, "low": -0.5, "voice": 1.0, "bass": 0.3}) == "not known"
    assert half_beat.judge({"tracker": -1.0, "high": -0.6, "low": 0.05}) == "off"


def made_groove(hats=True):
    """Kick on every beat, clap on 2 and 4, a loud hat between the beats and a soft one on them, a chord to each bar."""
    n = int(BEAT * 4 * (BARS + 2) * RATE)
    drums, bass, other = (np.zeros((n, 2), np.float32) for _ in range(3))
    beats = 1.0 + BEAT * np.arange(4 * BARS)
    for k, t in enumerate(beats):
        burst(drums, t, 60.0)
        if k % 2 == 1:
            burst(drums, t, 2500.0, gain=0.6)
        if hats:
            burst(drums, t, 8000.0, 0.03, 0.08)
            burst(drums, t + BEAT / 2, 8000.0, 0.03, 0.4)
    for bar in range(BARS):
        t, chord = 1.0 + 4 * BEAT * bar, (261.6, 329.6, 392.0) if bar % 2 == 0 else (349.2, 440.0, 523.3)
        for hz in chord:
            burst(other, t, hz, 4 * BEAT, 0.2)
        burst(bass, t, chord[0] / 4, 4 * BEAT, 0.4)
    return {"drums": drums, "bass": bass, "other": other}, beats


@pytest.mark.parametrize("shift, verdict", [(0.0, "on"), (0.5, "off"), (-0.5, "off")])
def test_the_drum_part_says_whether_the_count_is_half_a_beat_out(shift, verdict):
    parts, beats = made_groove()
    found = half_beat.by_drums(parts, RATE, 1.0 + shift * BEAT, BEAT, BARS - 1, beats)
    says = {name: r["says"] for name, r in found["readings"].items()}
    assert says == dict.fromkeys(("kick_snare", "hat", "tracker", "chords"), verdict), found
    assert found["verdict"] == verdict and found["bars"] >= BARS - 2


def test_without_hats_the_hat_reading_says_nothing():
    parts, beats = made_groove(hats=False)
    found = half_beat.by_drums(parts, RATE, 1.0, BEAT, BARS - 1, beats)
    assert found["readings"]["hat"]["says"] is None and found["verdict"] == "on", found


@pytest.mark.parametrize("tracker, chords, verdict", [
    ("off", "off", "off"), ("on", "on", "on"), ("off", "on", "not known"), ("off", None, "not known"), (None, None, "not known"),
])
def test_the_tracker_and_the_chords_must_both_say_it(tracker, chords, verdict):
    assert half_beat.settle(tracker, chords) == verdict


def test_the_hats_and_the_kick_and_snare_are_told_and_decide_nothing():
    parts, beats = made_groove()
    found = half_beat.by_drums(parts, RATE, 1.0, BEAT, BARS - 1, beats + BEAT / 2)      # the tracker hears it half a beat on
    says = {name: r["says"] for name, r in found["readings"].items()}
    assert (says["kick_snare"], says["hat"], says["tracker"], says["chords"]) == ("on", "on", "off", "on"), found
    assert found["verdict"] == "not known"


def test_the_build_reads_it_with_the_trackers_beats_and_takes_them_off():
    parts, beats = made_groove()
    song = Song(sum(parts.values()), parts, 60 / BEAT, RATE, BARS - 1, RATE, {"tracked_beats": beats.tolist()})
    got = groove_build._half_beat_read(song, song)
    assert got.report["half_beat_drums"]["readings"]["tracker"]["says"] == "on" and "tracked_beats" not in got.report


def test_the_bar_check_keeps_the_trackers_beats_for_it():
    parts, beats = made_groove()
    song = Song(sum(parts.values()), parts, 60 / BEAT, RATE, BARS, RATE, {"reasons": []})
    bar_mend.checked(song, lambda path: (beats, beats[::4]))
    assert song.report["tracked_beats"] == beats.tolist()
