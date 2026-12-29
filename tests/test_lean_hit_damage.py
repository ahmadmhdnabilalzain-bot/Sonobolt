"""Low hits of the song that a build lost or doubled (DJAI-538, 662)."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np

from djai.lean import SAMPLE_RATE as R
from djai.lean import bar_mend, hit_damage
from test_lean_grid_view import BARS, BEAT1, BPM, _drums

RATE = 22050


def drums(times, seconds=32):
    x = np.zeros(RATE * seconds, np.float32)
    n = int(0.06 * RATE)
    stroke = (np.sin(2 * np.pi * 60 * np.arange(n) / RATE) + 0.3 * np.sin(2 * np.pi * 3000 * np.arange(n) / RATE)) * np.exp(
        -np.arange(n) / (0.015 * RATE))
    for t in times:
        x[int(t * RATE) : int(t * RATE) + n] += stroke
    return x


def test_a_second_hit_and_a_lost_hit_are_counted_and_a_faithful_file_is_clean():
    times = 1.0 + 0.5 * np.arange(60)
    source = drums(times)
    same = np.array([0.0, 32.0])
    clean = hit_damage.read(source, source, source, RATE, same, same)
    assert clean.compared == 60 and clean.total == 0
    doubled = hit_damage.read(drums(np.sort(np.r_[times, times[10:14] + 0.07])), source, source, RATE, same, same)
    assert doubled.doubled == 4 and doubled.missing == 0
    lost = hit_damage.read(drums(np.delete(times, [20, 30])), source, source, RATE, same, same)
    assert lost.missing == 2 and lost.doubled == 0


def test_the_finished_files_own_drift_readings_past_their_limits_count():
    for shift, over in ((lambda bar: 0.0, False), (lambda bar: 30 * bar / BARS - 15, True)):
        x = _drums(shift)
        song = SimpleNamespace(mix=x, stems={"drums": x}, bpm=BPM, beat0=int(BEAT1 * R), rate=R)
        found = bar_mend.drift_over(song)
        assert (found["song_drift"] > 0 and found["grid_drift"] > 0) is over, found


def test_a_song_whose_first_bars_sit_off_the_grid_is_read_and_counted():
    for late in (0.0, 20.0):
        x = _drums(lambda bar: late if bar < 16 else 0.0)
        song = SimpleNamespace(mix=x, stems={"drums": x}, bpm=BPM, beat0=int(BEAT1 * R), rate=R)
        assert abs(bar_mend.start_offset_ms(song) - late) < 3
        assert bar_mend.drift_over(song)["grid_start"] == (0 if late == 0 else int(np.ceil(bar_mend.start_offset_ms(song) - 8)))
