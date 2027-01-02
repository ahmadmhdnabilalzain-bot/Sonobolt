"""The second reading of the switch, asked only where the shapes of the hits cannot be compared (DJAI-538, 662): both sides
against one grid. Made-up hits with known times; no recordings."""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfilt

from djai.lean import file_check, switch_place

R, BPM, INTRO = 22050, 120.0, 8
BEAT = 60.0 / BPM
_t = np.arange(int(0.12 * R)) / R
_noise = np.random.default_rng(1).standard_normal(len(_t))
KICK = 0.8 * np.sin(2 * np.pi * (55 * _t + 3 * (1 - np.exp(-30 * _t)))) * np.minimum(_t / 0.001, 1) * np.exp(-_t / 0.07)
CLAP = 0.5 * sosfilt(butter(4, [800, 2500], "bandpass", fs=R, output="sos"), _noise) * np.minimum(_t / 0.001, 1) * np.exp(-_t / 0.03)
SHAKER = 0.4 * sosfilt(butter(4, 6000, "highpass", fs=R, output="sos"), _noise) * np.minimum(_t / 0.002, 1) * np.exp(-_t / 0.015)


def _file(song_late_ms=0.0, intro="shaker"):
    """8 bars of intro and 12 of song: a shaker on the sixteenths, then a kick on every beat with a clap on 2 and 4."""
    x = 0.0005 * np.random.default_rng(2).standard_normal(int((INTRO + 12) * 4 * BEAT * R) + R)

    def put(sound, at):
        a = int(round(at * R))
        x[a:a + len(sound)] += sound[:len(x) - a]
    if intro == "shaker":
        for sixteenth in range(INTRO * 16):
            put(SHAKER, sixteenth * BEAT / 4)
    elif intro == "few":                                       # five hits in the intro's last 4 bars: too few to say
        for beat in (17, 21, 25, 28, 30):
            put(SHAKER, beat * BEAT)
    for beat in range(INTRO * 4, (INTRO + 12) * 4):
        put(KICK, beat * BEAT + song_late_ms / 1000)
        if beat % 2:
            put(CLAP, beat * BEAT + song_late_ms / 1000)
    return x


def _read(x):
    return switch_place.read(x, R, BPM, INTRO)


def test_a_shaker_before_and_a_kick_after_on_one_grid_are_no_step():
    found = _read(_file())
    assert found.passed and abs(found.value) <= 5.0, found


def test_a_song_twenty_ms_late_is_a_fault():
    found = _read(_file(song_late_ms=20.0))
    assert found.passed is False and 16.0 < found.value < 24.0, found
    assert "later" in found.why


def test_a_song_early_is_said_as_earlier():
    found = _read(_file(song_late_ms=-12.0))
    assert found.passed is False and -16.0 < found.value < -8.0 and "earlier" in found.why, found


def test_a_side_without_hits_is_not_known():
    found = _read(_file(intro="none"))
    assert found.passed is None and found.value is None and "intro" in found.why, found


def test_a_side_with_fewer_than_eight_hits_is_not_known():
    found = _read(_file(intro="few"))
    assert found.passed is None and found.value is None, found


def test_the_check_asks_it_where_the_shapes_cannot_be_compared():
    x = _file(song_late_ms=20.0)
    assert file_check.switch_step(x, BPM, INTRO)[0] is None                     # the case this is about
    check = file_check.check_switch_timing(x, BPM, INTRO)
    assert check.judged and not check.passed and 16.0 < check.value < 24.0 and "against one grid" in check.why


def test_where_neither_way_reads_the_check_stays_not_judged_and_says_both():
    check = file_check.check_switch_timing(_file(intro="none"), BPM, INTRO)
    assert not check.judged and check.value is None and "same shape" in check.why and "not known" in check.why


def test_the_loose_reading_judges_by_how_well_the_middle_is_known():
    assert switch_place.judged(3.0, 1.0) == "ok"
    assert switch_place.judged(-4.0, 1.5) == "unsure"          # under the limit, but its error reaches over it
    assert switch_place.judged(5.5, 3.0) == "fault"
    assert switch_place.judged(-6.0, 0.5) == "fault"


def test_the_loose_reading_places_tight_hits_and_finds_a_late_song():
    on = switch_place.read_loose(_file(), R, BPM, INTRO)
    assert on.state == "ok" and abs(on.value) <= 5.0 and on.half_width <= 3.5, on
    late = switch_place.read_loose(_file(song_late_ms=20.0), R, BPM, INTRO)
    assert late.state == "fault" and 16.0 < late.value < 24.0, late


def test_the_loose_reading_says_nothing_of_a_side_without_hits():
    found = switch_place.read_loose(_file(intro="none"), R, BPM, INTRO)
    assert found.state is None and found.value is None and "intro" in found.why, found
