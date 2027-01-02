"""``grid_view`` on synthetic drums with known hit times (no recordings)."""

from __future__ import annotations

import json

import numpy as np
import pytest
from scipy.signal import butter, sosfilt

from djai.lean import SAMPLE_RATE as R
from djai.lean import grid_view, waveform

BPM, BARS, BEAT1 = 120.0, 40, 0.010
T = 60.0 / BPM


def _hit(x, t, sound):
    a = max(int(round(t * R)), 0)
    x[a : a + len(sound)] += sound[: len(x) - a]


def _burst(dur, lo, hi, decay, amp, rng):
    t = np.arange(int(dur * R)) / R
    noise = sosfilt(butter(2, [lo, hi], "bandpass", fs=R, output="sos"), rng.standard_normal(len(t)))
    return amp * noise * np.minimum(t / 0.0005, 1) * np.exp(-t / decay)


def _drums(shift=lambda bar: 0.0, kick_beats=(0, 1, 2, 3), hats=True, voice=True, seed=0):
    """Drum track whose hits in bar ``b`` sit ``shift(b)`` ms after the grid, with a sustained voice and noise."""
    rng = np.random.default_rng(seed)
    x = np.zeros(int((BEAT1 + BARS * 4 * T + 0.5) * R))
    t = np.arange(int(0.25 * R)) / R
    body = np.sin(2 * np.pi * (55 * t + 3 * (1 - np.exp(-30 * t)))) * np.minimum(t / 0.001, 1) * np.exp(-t / 0.07)
    kick = 0.7 * body + _burst(0.25, 1500, 6000, 0.004, 0.2, rng)
    hat = _burst(0.08, 6000, 14000, 0.015, 0.25, rng)
    for beat in range(BARS * 4):
        at = BEAT1 + beat * T + shift(beat // 4) / 1000
        if beat % 4 in kick_beats:
            _hit(x, at, kick)
        if hats:
            _hit(x, at, hat)
            _hit(x, at + T / 2, 0.6 * hat)
    start = 0.3
    while voice and start < BARS * 4 * T - 1:
        length = rng.uniform(0.15, 0.7)
        s = np.arange(int(length * R)) / R
        phase = 2 * np.pi * rng.uniform(180, 420) * s + 3 * np.sin(2 * np.pi * 5.5 * s)
        note = sum(np.sin(m * phase) / m for m in range(1, 7))
        _hit(x, start, 0.2 * note * np.minimum(s / 0.015, 1) * np.minimum((length - s) / 0.05, 1))
        start += length + rng.uniform(0, 0.3)
    return (x + 0.004 * rng.standard_normal(len(x))).astype(np.float32)


def _checks(audio, **kw):
    m = grid_view.measure(audio, bpm=BPM, beat1_s=BEAT1, **kw)
    return m, {c.name: c for c in grid_view.verdict(m)}


def test_hits_on_the_grid_pass_and_are_exact():
    m, checks = _checks(_drums())
    assert abs(m["median_offset_ms"]) < 2 and m["drift_ms"] < 3 and abs(m["switch_step_ms"]) < 2
    assert all(c.passed and c.judged for c in checks.values())
    assert min(m["kick_share_by_beat"]) > 0.9 and m["share_within_10ms"] > 0.9
    first = next(k for k in m["kicks"] if k["bar"] == 2 and k["beat"] == 1)
    assert abs(first["time_s"] - (BEAT1 + 4 * T)) < 0.006
    json.dumps(m)


def test_slow_drift_fails():
    m, checks = _checks(_drums(shift=lambda bar: 30 * bar / BARS - 15))
    assert m["drift_ms"] > grid_view.DRIFT_LIMIT_MS and not checks["grid_drift"].passed
    assert checks["grid_drift"].bar is not None


def test_drums_stem_has_the_tighter_drift_limit():
    audio = _drums(shift=lambda bar: 10 * bar / BARS, voice=False)  # reads about 7 ms after window averaging
    _, from_file = _checks(audio)
    _, from_drums = _checks(audio, drums=audio)
    assert from_file["grid_drift"].passed and from_file["grid_drift"].limit == grid_view.DRIFT_LIMIT_MS
    assert not from_drums["grid_drift"].passed and from_drums["grid_drift"].limit == grid_view.DRUMS_DRIFT_LIMIT_MS
    _, steady = _checks(_drums(voice=False), drums=_drums(voice=False))
    assert steady["grid_drift"].passed and steady["grid_drift"].judged


def test_whole_file_off_the_line_fails_offset_only():
    m, checks = _checks(_drums(shift=lambda bar: 20))
    assert m["median_offset_ms"] == pytest.approx(20, abs=2)
    assert not checks["grid_offset"].passed and checks["grid_drift"].passed and checks["grid_switch"].passed


def test_step_at_the_switch_fails():
    m, checks = _checks(_drums(shift=lambda bar: 0 if bar < 8 else 18))
    assert m["switch_step_ms"] == pytest.approx(18, abs=2)
    assert not checks["grid_switch"].passed and checks["grid_switch"].bar == 9


def test_late_hats_over_drums_on_the_grid_are_not_a_step_at_the_switch():
    late = _drums(kick_beats=(), voice=False, seed=1, shift=lambda bar: 18 if 8 <= bar < 24 else 0)
    kicks = _drums(kick_beats=(0, 2), hats=False)
    kicks[: int((BEAT1 + 8 * 4 * T) * R)] = 0                       # they come in with the song
    m, checks = _checks(kicks + late)
    assert m["switch_step_ms"] is None and "disagree" in m["switch_why_not"]
    assert not checks["grid_switch"].judged


def test_syncopated_kick_is_information_not_a_fault():
    m, checks = _checks(_drums(kick_beats=(0, 2), hats=False, voice=False))
    assert m["kick_share_by_beat"][0] > 0.9 and m["kick_share_by_beat"][1] < 0.1
    assert all(c.passed and c.value is not None for c in checks.values())


def test_without_drums_nothing_is_judged():
    _, checks = _checks(_drums(kick_beats=(), hats=False))
    assert all(not c.judged and c.value is None and c.why.startswith("Not judged") for c in checks.values())


def test_drums_stem_replaces_the_file_for_timing():
    late = _drums(shift=lambda bar: 20, voice=False)
    m = grid_view.measure(_drums(), bpm=BPM, beat1_s=BEAT1, drums=np.stack([late, late], axis=1))
    assert m["source"] == "drums" and m["median_offset_ms"] == pytest.approx(20, abs=2)


def test_picture_is_phone_width_with_an_arabic_title(tmp_path):
    from PIL import Image

    audio = _drums()
    m = grid_view.measure(audio, bpm=BPM, beat1_s=BEAT1)
    png = grid_view.picture(m, audio, tmp_path / "grid.png", title="\u0623\u063a\u0646\u064a\u0629 $1$")
    with Image.open(png) as image:
        assert image.size == (grid_view.WIDTH_PX, grid_view.HEIGHT_PX)


def test_bad_tempo_is_refused():
    with pytest.raises(ValueError):
        grid_view.measure(np.zeros(R * 4, np.float32), bpm=0)


def test_picture_shows_readings_far_off_the_grid(tmp_path, monkeypatch):
    import matplotlib.pyplot as plt

    audio = _drums(shift=lambda bar: 55, voice=False)
    m = grid_view.measure(audio, bpm=BPM, beat1_s=BEAT1)
    assert min(w["offset_ms"] for w in m["windows"]) > 45
    limits = []
    monkeypatch.setattr(plt, "close", lambda fig: limits.append(fig.axes[-1].get_ylim()))
    grid_view.picture(m, audio, tmp_path / "late.png")
    low, high = limits[0]
    assert all(low < w["offset_ms"] < high for w in m["windows"])


def test_a_pass_on_part_of_the_file_says_so():
    audio = _drums(voice=False).copy()
    kept = 3 * len(audio) // 4                                     # three of the four stretches: as few as a band may date from
    audio[kept:] = np.random.default_rng(3).standard_normal(len(audio) - kept).astype(np.float32) * 0.05
    m, checks = _checks(audio)
    got = f"{m['windows_judged']} of {len(m['windows'])}"
    assert m["windows_judged"] < len(m["windows"])
    for name in ("grid_drift", "grid_offset"):
        assert checks[name].passed and checks[name].judged and got in checks[name].why


def test_a_band_whose_floor_is_the_cap_still_counts_its_attacks():
    """Dense clean hits put over 3 % of a band's attack curve at ``MAX_RISE_DB``, so its 97th percentile, the floor, is the
    cap itself; no attack can be over that, and the band fell silent, leaving the others to time the stretch alone."""
    x = np.zeros(int((BEAT1 + BARS * 4 * T + 0.5) * R), np.float32)
    t = np.arange(int(0.03 * R)) / R
    hit = (0.5 * np.random.default_rng(0).standard_normal(len(t)) * np.exp(-t / 0.005)).astype(np.float32)
    for sixteenth in range(BARS * 16):
        _hit(x, BEAT1 + sixteenth * T / 4, hit)
    grid = grid_view._Grid(waveform.split_bands(x.astype(float), R), R, BPM, BEAT1, len(x) / R)
    assert max(grid.floors.values()) == grid_view.MAX_RISE_DB                    # the case this is about
    windows = grid_view.measure(x, bpm=BPM, beat1_s=BEAT1, intro_bars=0, rate=R)["windows"]
    assert all(len(w["bands"]) == 3 for w in windows), [w["bands"] for w in windows]


def _bars_of(x, first, last):
    """``x`` heard from bar ``first`` to bar ``last`` (counted from 1) and silent elsewhere."""
    out = np.zeros_like(x)
    a, b = (int((BEAT1 + (k - 1) * 4 * T) * R) for k in (first, last + 1))
    out[a:b] = x[a:b]
    return out


def _beats_of(sound, first=1, last=BARS, late_ms=0.0):
    """``sound`` on every beat of bars ``first`` to ``last`` (counted from 1), ``late_ms`` after the line, over faint noise."""
    x = 0.0005 * np.random.default_rng(3).standard_normal(int((BEAT1 + BARS * 4 * T + 0.5) * R))
    for beat in range((first - 1) * 4, last * 4):
        _hit(x, BEAT1 + beat * T + late_ms / 1000, sound)
    return x


_t = np.arange(int(0.12 * R)) / R
LOW_HIT = 0.7 * np.sin(2 * np.pi * 60 * _t) * np.minimum(_t / 0.001, 1) * np.exp(-_t / 0.04)          # a kick with no click
HIGH_HIT = 0.4 * sosfilt(butter(8, 9000, "highpass", fs=R, output="sos"), np.random.default_rng(1).standard_normal(len(_t))) * np.exp(-_t / 0.01)


def test_a_band_timed_in_one_stretch_only_dates_nothing():
    """A stretch is read against its own band's place over the file. A band timed once is its own place: it read "no move"
    there wherever it lay, here 30 ms late."""
    x = (_beats_of(LOW_HIT, 1, 16) + _beats_of(LOW_HIT, 33, BARS) + _beats_of(HIGH_HIT, 19, 30, late_ms=30.0)).astype(np.float32)
    windows = grid_view.measure(x, bpm=BPM, beat1_s=BEAT1, intro_bars=0, rate=R)["windows"]
    alone = next(w for w in windows if w["bar"] == 17)
    assert alone["offset_ms"] is None, alone
    assert "timed too seldom" in alone["why_not"]
    assert all(w["offset_ms"] is not None for w in windows if w["bar"] != 17), windows


def test_a_kick_in_every_stretch_dates_them_as_before():
    windows = grid_view.measure(_beats_of(LOW_HIT).astype(np.float32), bpm=BPM, beat1_s=BEAT1, intro_bars=0, rate=R)["windows"]
    assert all(w["offset_ms"] is not None and "low" in w["bands"] for w in windows), windows
