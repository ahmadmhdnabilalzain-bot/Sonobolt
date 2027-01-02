"""``lean/one_tempo.py`` on synthetic drums: known tempo, known drift, a clumsy tracker."""

from __future__ import annotations

import shutil

import numpy as np
import pytest
from scipy.signal import butter, find_peaks, sosfiltfilt

from djai.lean import one_tempo as ot

RATE = 22050  # half rate keeps the file fast; the module takes any rate


def drums(beat_times, seed=0, swing=0.0):
    """Kick on 1 and 3 (louder on 1), snare on 2 and 4, a hat on every "and" (``swing`` s late)."""
    rng = np.random.default_rng(seed)
    n = int((beat_times[-1] + 1.0) * RATE)
    x = np.zeros(n, np.float32)
    t = np.arange(int(0.12 * RATE)) / RATE
    kick = (np.sin(2 * np.pi * 60 * t) * np.exp(-t / 0.03)).astype(np.float32)
    snare = (rng.standard_normal(len(t)) * np.exp(-t / 0.02) * 0.3).astype(np.float32)
    hat = (np.diff(rng.standard_normal(len(t) + 1)) * np.exp(-t / 0.008) * 0.08).astype(np.float32)

    def put(at, sound, gain):
        a = int(round(at * RATE))
        if 0 <= a < n:
            x[a : a + len(sound)] += gain * sound[: n - a]

    for i, b in enumerate(beat_times):
        put(b, snare if i % 2 else kick, 1.0 if i % 4 == 0 else 0.7)
        if i + 1 < len(beat_times):
            put(0.5 * (b + beat_times[i + 1]) + swing, hat, 1.0)
    return np.stack((x, x), axis=1)


def song(beat_times, **kw):
    d = drums(beat_times, **kw)
    zero = np.zeros_like(d)
    return d.copy(), {
        "drums": d,
        "bass": zero,
        "vocals": zero.copy(),
        "other": zero.copy(),
    }


def tracked(beat_times, seed=1, offset=0.02):
    """What a tracker reports: 20 ms frames and a constant lag."""
    rng = np.random.default_rng(seed)
    return np.round((beat_times + offset + rng.normal(0, 0.006, len(beat_times))) / 0.02) * 0.02


def worst_offset_ms(s):
    """Independent of the module's own report: each kick/snare peak onset against the exact grid."""
    mono = np.abs(s.stems["drums"][:, 0])
    beat = 60.0 / s.bpm * s.rate
    out = []
    for i in range(s.bars * 4):
        a = int(s.beat0 + i * beat)
        seg = mono[max(0, a - int(0.06 * s.rate)) : a + int(0.06 * s.rate)]
        if len(seg) and seg.max() > 0.1:
            first = np.argmax(seg > 0.3 * seg.max()) + max(0, a - int(0.06 * s.rate))
            out.append((first - (s.beat0 + i * beat)) / s.rate * 1000)
    out = np.asarray(out)
    return float(np.abs(out).max()), float(np.median(out))


def test_straight_song_gets_one_ratio_and_a_whole_bpm():
    beats = 0.3 + np.arange(128) * 60 / 100.4
    mix, stems = song(beats)
    s = ot.remake(mix, stems, tracked(beats), tracked(beats)[::4], RATE)
    assert s.bpm == 100 and s.report["method"] == "one_ratio" and s.report["straight"]
    assert abs(s.report["native_bpm"] - 100.4) < 0.02
    worst, median = worst_offset_ms(s)
    assert worst < 8 and abs(median) < 5
    assert abs(s.beat0 / RATE - 0.3 * 100.4 / 100) < 0.008
    assert s.bars == 31 or s.bars == 32
    assert s.report["check"]["share_within_15ms"] == 1.0
    assert len(s.mix) == len(s.stems["vocals"])


def test_tracker_dropouts_and_double_time_do_not_move_the_grid():
    beats = 0.5 + np.arange(128) * 0.5
    mix, stems = song(beats)
    b = tracked(beats)
    doubled = np.sort(np.concatenate((b[60:76], b[60:76] + 0.26)))
    b = np.concatenate((b[:30], b[46:60], doubled, b[76:]))
    s = ot.remake(mix, stems, b, tracked(beats)[::4], RATE)
    assert s.bpm == 120 and s.report["straight"]
    assert worst_offset_ms(s)[0] < 8


def test_drifting_tempo_is_flattened_and_swing_is_kept():
    bpm = 100 + 0.8 * np.sin(np.arange(128) / 128 * 2 * np.pi)
    beats = 0.4 + np.concatenate(([0.0], np.cumsum(60 / bpm)[:-1]))
    mix, stems = song(beats, swing=0.04)
    s = ot.remake(mix, stems, tracked(beats), tracked(beats)[::4], RATE)
    assert s.bpm == 100 and not s.report["straight"] and s.report["method"] == "varispeed"
    assert worst_offset_ms(s)[0] < 15
    hats, _ = ot.attacks(s.stems["drums"], RATE)
    u = ((hats - s.beat0 / RATE) / 0.6) % 1.0
    assert abs(np.median(u[(u > 0.3) & (u < 0.7)]) - (0.5 + 0.04 / 0.6)) < 0.015


@pytest.mark.skipif(shutil.which("rubberband") is None, reason="rubberband command line not installed")
def test_the_files_to_play_still_fit_together_after_a_stretch():
    """Full song minus instrumental must stay the voice alone when the song's tempo is evened out (DJAI-626)."""
    secs = 12
    t = np.arange(secs * RATE) / RATE
    two = lambda x: np.stack((x, x), axis=1).astype(np.float32)
    voice = two(0.2 * np.sin(2 * np.pi * 440 * t + 3 * np.sin(2 * np.pi * 5 * t)))
    voice[6 * RATE :] = 0  # silent from here: whatever sounds there is a misfit
    music = two(0.2 * np.sin(2 * np.pi * 330 * t) + 0.2 * np.sin(2 * np.pi * 495 * t))
    beat = drums(np.arange(0, secs - 1, 0.5))[: len(t)]
    beat = np.pad(beat, ((0, len(t) - len(beat)), (0, 0)))
    arrays = {"mix": voice + music + beat, "drums": beat, "vocals": voice, "other": music, "bass": np.zeros_like(beat),
              "instrumental": music + beat, "beat_bass": beat}
    out_t = np.arange(0, secs + 1, 1.0)
    src_t = out_t + 0.03 * np.sin(out_t)  # up to 3 % of tempo change: too much for a plain resampling
    done, info = ot.render(arrays, out_t, src_t, RATE, False, ("instrumental", "beat_bass"))
    assert info["method"] == "rubberband_timemap"
    level = lambda x: 20 * np.log10(np.sqrt(np.mean(np.square(x))) + 1e-9)
    left = (done["mix"] - done["instrumental"])
    assert level(left[7 * RATE : 11 * RATE]) < level(done["mix"][7 * RATE : 11 * RATE]) - 40
    assert abs(level(left[RATE : 5 * RATE]) - level(voice[RATE : 5 * RATE])) < 1


@pytest.mark.skipif(shutil.which("rubberband") is None, reason="rubberband command line not installed")
def test_two_layers_with_the_same_click_stay_together_over_a_change_of_pace():
    """A separator splits one kick between two cuts. Stretched in runs of their own, each put its share where it pleased, and adding them up again
    doubled or thinned the kick. The pace changes here as it does where one real song comes in: 1, then 0.88 for four beats, then 1.012."""
    rate, secs = 44100, 24
    t, rng = np.arange(secs * rate) / rate, np.random.default_rng(1)
    kick, at = np.zeros(len(t)), np.arange(0.5, secs - 0.5, 0.5)
    tk = np.arange(int(0.16 * rate)) / rate
    one = 0.5 * np.sin(2 * np.pi * (55 + 60 * np.exp(-tk * 40)) * tk) * np.exp(-tk * 22)
    one[: int(0.004 * rate)] += 0.3 * np.sin(2 * np.pi * 5000 * tk[: int(0.004 * rate)]) * np.hanning(int(0.004 * rate))
    for a in at:
        kick[int(a * rate) : int(a * rate) + len(one)] += one
    pad = sum(0.08 * np.sin(2 * np.pi * f * t + p) for p, f in enumerate((220, 277, 330, 440))) * (1 + 0.5 * np.sin(2 * np.pi * 0.7 * t))
    pad += 0.03 * rng.standard_normal(len(t))
    two = lambda x: np.stack((x, x), axis=1).astype(np.float32)
    most = two(0.7 * kick)
    arrays = {"mix": two(kick + pad), "drums": most, "bass": two(0 * t), "vocals": two(pad), "other": two(0 * t), "instrumental": most, "beat_bass": most}
    steps = np.diff(at) * np.where((at[:-1] >= 10) & (at[:-1] < 12), 1 / 0.882, np.where(at[:-1] >= 12, 1 / 1.012, 1.0))
    src_t = np.concatenate(([0.0], at, [float(secs)]))
    out_t = np.concatenate(([0.0], at[0] + np.concatenate(([0.0], np.cumsum(steps))), [at[0] + steps.sum() + secs - at[-1]]))
    done, info = ot.render(arrays, out_t, src_t, rate, False, ("instrumental", "beat_bass"))
    assert info["method"] == "rubberband_timemap"
    low = lambda x: sosfiltfilt(butter(4, (35, 180), "bandpass", fs=rate, output="sos"), x[:, 0])
    big, small = low(done["beat_bass"]), low(done["mix"] - done["instrumental"])     # the kick's two shares: nothing else of theirs is this low
    wide, reach, lags = int(0.14 * rate), int(0.03 * rate), []
    for o in np.interp(at[1:-1], src_t, out_t):
        i = int((o - 0.02) * rate)
        a = big[i : i + wide]
        match = [np.dot(a, small[i + s : i + s + wide]) / (np.linalg.norm(small[i + s : i + s + wide]) + 1e-12) for s in range(-reach, reach + 1, 11)]
        lags.append(1000 * (int(np.argmax(match)) * 11 - reach) / rate)
    assert np.abs(lags).max() <= 2.0, f"the shares of a kick lie up to {np.abs(lags).max():.1f} ms apart"


@pytest.mark.skipif(shutil.which("rubberband") is None, reason="rubberband command line not installed")
def test_only_the_place_that_needs_it_is_stretched_and_no_click_is_doubled():
    """Eight beats of a song run a tenth slow: they are stretched with their pitch kept, all else is resampled as if there were no such place."""
    rate, secs = 22050, 40
    t = np.arange(secs * rate) / rate
    x = 0.05 * np.sin(2 * np.pi * 220 * t)
    clicks = np.arange(0.75, secs - 1, 0.5)
    for a in clicks:
        n = int(0.004 * rate)
        x[int(a * rate) : int(a * rate) + n] += 0.6 * np.sin(2 * np.pi * 5000 * np.arange(n) / rate) * np.hanning(n)
    mix = np.stack((x, x), axis=1).astype(np.float32)
    src_t = np.arange(0.0, secs + 0.25, 0.5)
    slow = (src_t[:-1] >= 18) & (src_t[:-1] < 22)
    out_t = np.concatenate(([0.0], np.cumsum(np.diff(src_t) * np.where(slow, 1 / 0.9, 1.0))))
    done, info = ot.render({"mix": mix, "drums": mix.copy()}, out_t, src_t, rate, False)
    assert info["method"] == "rubberband_timemap"
    (a, b), = info["stretched_s"]
    assert 16.0 < a <= 18.0 and out_t[np.searchsorted(src_t, 22)] <= b < 27.0
    plain = ot.read_at(mix, np.interp(np.arange(len(done["mix"])) / rate, out_t, src_t) * rate, rate)
    for lo, hi in ((0, int((a - 0.05) * rate)), (int((b + 0.05) * rate), len(plain))):
        assert np.array_equal(done["mix"][lo:hi], plain[lo:hi])
    high = np.abs(sosfiltfilt(butter(4, 3000, "high", fs=rate, output="sos"), done["mix"][:, 0]))
    env = np.convolve(high, np.ones(88) / 88, "same")
    found, _ = find_peaks(env, height=0.25 * float(np.median([env[int(o * rate) - 200 : int(o * rate) + 300].max() for o in np.interp(clicks, src_t, out_t)])), distance=int(0.02 * rate))
    want = np.interp(clicks, src_t, out_t)
    assert len(found) == len(want), f"{len(found)} clicks heard for {len(want)}"
    assert np.abs(found / rate - want).max() < 0.02


def _stepped(at: int, short: float = 0.48, beats: int = 64, beat: float = 0.6):
    """A straight map and the same map with a nudge that asks beat ``at`` to be ``short`` of a beat shorter: all after it comes that much earlier."""
    before = np.arange(beats + 1) * beat
    nudged = before.copy()
    nudged[at + 1 :] -= short * beat
    return before, nudged, beat


def test_a_step_over_the_speed_limit_is_taken_over_the_beats_before_it():
    before, nudged, beat = _stepped(at=42)                      # bar lines on beats 0, 4, 8 ...: this step is on the third beat of a bar
    got = ot.spread_steps(nudged, before, beat, 0.12, 0)
    speed = np.diff(got) / beat
    assert np.abs(speed - 1).max() <= 0.12 + 1e-9
    assert np.array_equal(got[43:], nudged[43:]) and np.array_equal(got[:39], nudged[:39])     # after it and well before it: where they were
    assert np.abs(got - nudged)[::4].max() <= 0.25 * beat                                       # no bar line further than a quarter beat


def test_a_step_that_would_carry_a_bar_line_too_far_is_left_as_it_is():
    before, nudged, beat = _stepped(at=44)                      # the step is a bar's first beat: its line would have to move 0.36 of a beat
    assert np.array_equal(ot.spread_steps(nudged, before, beat, 0.12, 0), nudged)


def test_a_map_within_the_limit_or_fast_already_before_the_nudge_is_not_touched():
    before, nudged, beat = _stepped(at=42, short=0.08)
    assert np.array_equal(ot.spread_steps(nudged, before, beat, 0.12, 0), nudged)
    slid = np.cumsum(np.concatenate(([0.0], np.where(np.arange(64) == 42, 0.5, 0.6))))          # the map before the nudge runs that fast itself
    assert np.array_equal(ot.spread_steps(slid, slid, 0.6, 0.12, 0), slid)


def test_a_spread_moves_no_beat_that_a_drum_strikes():
    before, step, beat = _stepped(at=42)
    free = ot.spread_steps(step, before, beat, 0.12, 0)
    moved = np.flatnonzero(np.abs(free - step) > 1e-9)
    assert len(moved) >= 2
    assert np.array_equal(ot.spread_steps(step, before, beat, 0.12, 0, step), step)          # drums on every beat: the step stays in one
    assert np.array_equal(ot.spread_steps(step, before, beat, 0.12, 0, step[: moved[0]]), free)  # drums only before what it needs: spread as ever
    for k in moved:                                                                          # never a part of it: the whole spread or the step
        assert np.array_equal(ot.spread_steps(step, before, beat, 0.12, 0, step[k : k + 1]), step)


def test_a_struck_beat_may_move_by_two_and_a_half_hundredths_of_a_beat():
    for beat in (0.4615, 0.8):                                                               # 11.5 ms at 130 BPM, scaled with the beat
        before, step, _ = _stepped(at=42, short=0.14, beat=beat)                              # two hundredths over the limit: one beat moves by them
        free = ot.spread_steps(step, before, beat, 0.12, 0)
        assert np.abs(free - step).max() == pytest.approx(0.02 * beat)
        assert np.array_equal(ot.spread_steps(step, before, beat, 0.12, 0, step), free)
        before, step, _ = _stepped(at=42, short=0.15, beat=beat)                              # three hundredths: too much for a struck beat
        assert np.array_equal(ot.spread_steps(step, before, beat, 0.12, 0, step), step)
        assert not np.array_equal(ot.spread_steps(step, before, beat, 0.12, 0), step)


@pytest.mark.skipif(shutil.which("rubberband") is None, reason="rubberband command line not installed")
def test_the_spread_step_loses_and_doubles_no_kick():
    rate = 22050
    before, nudged, beat = _stepped(at=42)
    t = np.arange(int(0.12 * rate)) / rate
    kick = np.sin(2 * np.pi * 60 * t) * np.exp(-t / 0.03)
    x = np.zeros(int((nudged[-1] + 1) * rate))
    for at in nudged[1:-1]:                                     # the recording has its kicks where the nudged map says
        x[int(at * rate) : int(at * rate) + len(kick)] += kick
    mix = np.stack((x, x), axis=1).astype(np.float32)
    got = ot.spread_steps(nudged, before, beat, 0.12, 0)
    done, _ = ot.render({"mix": mix, "drums": mix.copy()}, before, got, rate, False)
    low = np.sqrt(np.convolve(sosfiltfilt(butter(4, (35, 150), "bandpass", fs=rate, output="sos"), done["mix"][:, 0]) ** 2, np.ones(441) / 441, "same"))
    found, _ = find_peaks(low, height=0.35 * low.max(), distance=int(0.2 * rate))
    want = np.interp(nudged[1:-1], got, before)
    want = want[(want > 0.1) & (want < len(low) / rate - 0.2)]
    assert len(found) == len(want), f"{len(found)} kicks for {len(want)}"


@pytest.mark.skipif(shutil.which("rubberband") is None, reason="rubberband command line not installed")
def test_large_drift_keeps_pitch_and_mix_equals_stems():
    bpm = np.linspace(97, 103, 96)
    beats = 0.4 + np.concatenate(([0.0], np.cumsum(60 / bpm)[:-1]))
    mix, stems = song(beats)
    s = ot.remake(mix, stems, tracked(beats), tracked(beats)[::4], RATE)
    assert s.report["method"] == "rubberband_timemap"
    assert ot.stem_residual_db(s.mix, s.stems) < -60
    assert s.report["check"]["worst_ms"] < 15


def test_two_extra_beats_are_cut_only_when_drums_confirm():
    beats = 0.3 + np.arange(162) * 0.5
    order = np.concatenate((np.arange(80), [80, 81], 82 + np.arange(80)))
    mix, stems = song(beats)
    # a bar of 6: from beat 82 the pattern restarts on 1
    pattern = np.concatenate((np.arange(82), np.arange(80)))
    d = np.zeros_like(mix)
    base = drums(beats[:8])
    for t, p in zip(beats, pattern):
        a, src = int(t * RATE), int(beats[p % 4] * RATE)
        d[a : a + 5000] += base[src : src + 5000][: len(d) - a]
    stems["drums"] = d
    downs = beats[order[(np.arange(162) < 80) & (np.arange(162) % 4 == 0)]]
    downs = np.concatenate((downs, beats[82::4]))
    s = ot.remake(d.copy(), stems, tracked(beats), downs, RATE)
    assert [x["applied"] for x in s.report["bar_shifts"]] == [True]
    assert abs(len(s.mix) - (len(d) - RATE)) < 0.02 * RATE
    assert worst_offset_ms(s)[0] < 10


def test_drum_shift_refuses_a_pattern_that_did_not_move():
    feat = np.tile([[1.0, 0.1], [0.1, 1.0], [0.6, 0.1], [0.1, 1.0]], (32, 1))
    assert not ot.drum_shift(feat, 64, 2)


def test_no_usable_beat_still_returns_a_song():
    noise = np.random.default_rng(0).standard_normal((RATE * 12, 2)).astype(np.float32) * 0.01
    zero = np.zeros_like(noise)
    s = ot.remake(
        noise,
        {"drums": zero, "bass": zero, "vocals": zero, "other": noise},
        [],
        [],
        RATE,
    )
    assert s.report["confidence"] == "low" and s.report["reasons"]
    assert 70 <= s.bpm <= 180 and len(s.mix) > RATE * 11


def test_forced_bpm():
    beats = 0.3 + np.arange(64) * 0.5
    mix, stems = song(beats)
    s = ot.remake(mix, stems, tracked(beats), tracked(beats)[::4], RATE, bpm=122)
    assert s.bpm == 122 and worst_offset_ms(s)[0] < 8


@pytest.mark.parametrize("off", [0.03, 0.2, 0.25])
def test_self_check_fails_a_window_that_is_far_off(off):
    beats = 0.02 + np.arange(192) * 0.5
    moved = beats.copy()
    moved[64:128] += off  # bars 17 to 32
    bad = ot.measure_grid(drums(moved), RATE, 120.0, int(0.02 * RATE), 48)
    assert bad["measured"] == 3 and bad["share_within_15ms"] == 0.667
    assert abs(bad["windows"][1]["offset_ms"]) > 15


def test_chord_changes_break_a_tie_between_two_beats():
    n = int(64 * 0.5 * RATE)
    t = np.arange(n) / RATE
    bar = np.floor((t / 0.5 - 2) / 4).astype(int)  # chords change on beat 3 of the count from 0
    tone = (0.3 * np.sin(2 * np.pi * np.where(bar % 2, 220.0, 146.83) * t)).astype(np.float32)
    zero = np.zeros((n, 2), np.float32)
    parts = {"drums": zero, "bass": np.stack((tone, tone), axis=1), "vocals": zero, "other": zero}
    tie = ot.break_tie(parts, RATE, 0.0, 0.5 * RATE, [0, 2])
    assert tie["phase"] == 2
    parts["bass"] = zero
    assert ot.break_tie(parts, RATE, 0.0, 0.5 * RATE, [0, 2])["phase"] is None


def test_slow_drift_inside_the_straight_tolerance_is_taken_out():
    n = 256  # 64 bars at 120
    drift = 0.008 * np.sin(np.arange(n) / n * 2 * np.pi)
    jitter = np.random.default_rng(3).normal(0, 0.002, n)  # hit-to-hit timing: must stay
    beats = 0.3 + np.arange(n) * 0.5 + drift + jitter
    mix, stems = song(beats)
    s = ot.remake(mix, stems, tracked(beats), tracked(beats)[::4], RATE)
    info = s.report["drift_correction"]
    assert info["applied"] and info["worst_window_before_ms"] > 4 and info["worst_window_after_ms"] <= 3
    hits = ot.drum_hits(s.stems["drums"], RATE)
    j = np.round((hits - s.beat0 / RATE) / 0.5)
    off = hits - s.beat0 / RATE - j * 0.5
    on = np.abs(off) < 0.04
    medians = ot.window_medians(j[on].astype(int), off[on] - np.median(off[on]), 64)
    assert len(medians) >= 3 and max(map(abs, medians)) < 0.0035
    assert np.std(off[on]) > 0.0012


def test_a_song_on_its_grid_is_not_corrected():
    beats = 0.3 + np.arange(128) * 0.5
    mix, stems = song(beats)
    s = ot.remake(mix, stems, tracked(beats), tracked(beats)[::4], RATE)
    assert not s.report["drift_correction"]["applied"] and s.report["method"] == "one_ratio"


def test_the_grid_is_moved_onto_drums_that_sit_beside_it():
    d = drums(0.3 + np.arange(128) * 0.5)
    assert abs(ot.grid_offset(d, RATE, 120.0, int(0.34 * RATE)) + 0.04) < 0.006
    assert ot.grid_offset(d, RATE, 120.0, int(0.3 * RATE)) == 0.0


def test_a_faster_last_twenty_bars_are_followed():
    gaps = np.concatenate((np.full(176, 0.5), np.full(80, 0.5 / 1.01)))  # 64 bars, the last 20 1 % faster
    beats = 0.3 + np.concatenate(([0.0], np.cumsum(gaps)[:-1]))
    mix, stems = song(beats)
    steady = 0.3 + np.arange(256) * 0.5  # a tracker that never noticed the change
    s = ot.remake(mix, stems, tracked(np.concatenate((beats[:176], steady[176:]))), tracked(beats)[::4], RATE)
    assert s.bpm == 120 and s.report["check"]["worst_ms"] <= 15 and not s.report["check"]["lost"]
    assert worst_offset_ms(s)[0] < 25
    hits = ot.drum_hits(s.stems["drums"], RATE)
    j = np.round((hits - s.beat0 / RATE) / 0.5)
    off = hits - s.beat0 / RATE - j * 0.5
    assert np.abs(off[(j >= 240) & (np.abs(off) < 0.1)]).max() < 0.02


def test_a_part_that_returns_late_after_a_break_is_put_back():
    beats = 0.3 + np.arange(256) * 0.5
    late = np.where(np.arange(256) >= 192, 0.07, 0.0)  # after the break everything sits 70 ms late
    u = (beats + late - 0.3) / 0.5
    keep = (np.arange(256) < 180) | (np.arange(256) >= 192)
    lag = ot.slide(
        np.concatenate((u[keep], u[keep] + 0.5)), np.concatenate((np.ones(keep.sum()), np.full(keep.sum(), 0.3))), 256
    )
    assert np.abs(lag[:170]).max() < 0.02 and np.allclose(lag[200:], 0.14, atol=0.02)


def test_half_a_beat_extra_after_a_break_is_cut_out():
    first = 0.3 + np.arange(128) * 0.5
    second = first[-1] + 8.25 + np.arange(96) * 0.5  # the music returns half a beat off the old grid
    beats = np.concatenate((first, second))
    mix, stems = song(beats)
    tone = np.zeros_like(mix)
    t = np.arange(int(0.2 * RATE)) / RATE
    for b in beats:  # a bass note on every beat
        a = int(b * RATE)
        tone[a : a + len(t)] += (0.4 * np.sin(2 * np.pi * 80 * t) * np.exp(-t / 0.05))[:, None][: len(tone) - a]
    stems["bass"] = tone
    mix = mix + tone
    done = {"drums": stems["drums"], "bass": tone, "other": stems["other"]}
    edits = ot.half_beat_edits(done, RATE, 0.3, 0.5, np.arange(0, 128, 4.0))
    assert len(edits) == 1 and abs(edits[0][0] - 143.5) <= 1 and abs(edits[0][1]) == 0.5
    assert not ot.half_beat_edits({k: v[: int(60 * RATE)] for k, v in done.items()}, RATE, 0.3, 0.5, np.zeros(0))


def test_kicks_that_agree_place_the_grid():
    kicks = 1.0 + 0.5 * np.arange(64) - 0.06
    assert abs(ot.kick_offset(kicks, 120.0, 1.0) + 0.06) < 0.002
    assert ot.kick_offset(1.0 + np.random.default_rng(0).uniform(0, 30, 64), 120.0, 1.0) == 0.0


def test_a_part_that_returns_a_sixteenth_late_after_a_break_is_found():
    pattern = np.array([0.0, 0.3, 1.0, 1.75, 2.0, 3.0, 3.5])  # not the same a sixteenth over
    u = (pattern[None] + 4 * np.arange(60)[:, None]).ravel()
    strength = np.tile([3.0, 1.0, 2.0, 1.0, 3.0, 2.0, 1.0], 60)
    u = np.where(u >= 128, u + 0.25, u)[(u < 112) | (u >= 128)]
    strength = strength[
        (np.tile(pattern, 60) + np.repeat(4 * np.arange(60), 7) < 112) | (np.repeat(4 * np.arange(60), 7) >= 128)
    ]
    first, behind, info = ot.tail_change(u, strength, 240)
    assert info["kind"] == "step" and 112 <= first <= 136 and abs(behind[-1] - 0.25) < 0.03
    steady = (pattern[None] + 4 * np.arange(60)[:, None]).ravel()
    assert ot.tail_change(steady, np.tile([3.0, 1.0, 2.0, 1.0, 3.0, 2.0, 1.0], 60), 240) is None


def test_two_drum_readings_must_agree_on_exact():
    assert ot.readers_agree(2.9, 4.8) and ot.readers_agree(7.7, 1.0)
    assert not ot.readers_agree(8.3, 1.2) and not ot.readers_agree(5.0, 6.0) and not ot.readers_agree(None, None)


def test_an_ending_at_another_tempo_is_found():
    pattern = np.array([0.0, 0.3, 1.0, 1.75, 2.0, 3.0, 3.5])
    u = (pattern[None] + 4 * np.arange(60)[:, None]).ravel()
    u = np.where(u >= 200, 200 + (u - 200) * 0.98, u)  # the last forty beats run 2 % fast
    first, behind, info = ot.tail_change(u, np.tile([3.0, 1.0, 2.0, 1.0, 3.0, 2.0, 1.0], 60), 236)
    assert info["kind"] == "ramp" and abs(first - 200) <= 8 and abs(info["value"] + 0.02) <= 0.004


def test_a_last_part_six_percent_faster_is_found():
    pattern = np.array([0.0, 0.3, 1.0, 1.75, 2.0, 3.0, 3.5])
    u = (pattern[None] + 4 * np.arange(60)[:, None]).ravel()
    u = np.where(u >= 200, 200 + (u - 200) * 0.945, u)  # the last part is at 110 over a 104 grid
    first, behind, info = ot.tail_change(u, np.tile([3.0, 1.0, 2.0, 1.0, 3.0, 2.0, 1.0], 60), 236)
    assert info["kind"] == "ramp" and abs(first - 200) <= 8 and abs(info["value"] + 0.055) <= 0.006


def test_a_fitted_line_keeps_its_place_in_the_beat(monkeypatch):
    ks = np.arange(200)
    beat_t = 0.5 * ks + 0.2
    calls = []

    def walking(times, strength, line):  # a pattern that reads "40 ms late" while the line is being fitted
        calls.append(1)
        late = 0.04 if len(calls) <= 3 else 0.0
        return np.full(len(line), late), np.full(len(line), 1.0)

    monkeypatch.setattr(ot, "window_lags", walking)
    found = ot.steady_tempo(ks, beat_t, np.ones(200), beat_t.copy(), np.ones(200))
    assert found is not None and abs(found[1] - 0.2) < 0.002 and abs(found[0] - 0.5) < 1e-4


def drifting(late_ms):
    """64 bars of drums at 120 BPM with bars 25-40 ``late_ms`` late."""
    k = np.arange(256)
    inside = ((k >= 96) & (k < 160)).astype(float)
    return drums(0.5 + 0.5 * k + inside * late_ms / 1000)


def test_the_pattern_reading_sees_a_late_section():
    got = ot.pattern_lags(drifting(9.0), RATE, 120.0, int(0.5 * RATE), [(0, 64), (96, 64), (192, 64)])
    assert abs(got[1] - got[0] - 9.0) < 1.5 and abs(got[2] - got[0]) < 1.5


def test_a_real_drift_is_warped_out_and_a_steady_file_is_left_alone():
    beat0 = int(0.5 * RATE)
    moved, info = ot.polish({"drums": drifting(12.0), "mix": drifting(12.0)}, RATE, 120.0, beat0)
    assert info["applied"] and info["after_ms"] < 0.6 * info["before_ms"]
    same = {"drums": drifting(0.0), "mix": drifting(0.0)}
    kept, info = ot.polish(same, RATE, 120.0, beat0)
    assert not info["applied"] and kept is same


def _bars_of(pulses, beat, bars):
    """Drums at ``pulses`` (in beats from the bar line, with a gain) of ``bars`` bars of ``beat`` s."""
    rng = np.random.default_rng(0)
    t = np.arange(int(0.12 * RATE)) / RATE
    x = np.zeros(int(bars * 4 * beat * RATE) + RATE, np.float32)
    sounds = {"kick": np.sin(2 * np.pi * 60 * t) * np.exp(-t / 0.03),
              "snare": rng.standard_normal(len(t)) * np.exp(-t / 0.02) * 0.3}
    for bar in range(bars):
        for at, name, gain in pulses:
            a = int(round((4 * bar + at) * beat * RATE))
            x[a : a + len(t)] += (gain * sounds[name]).astype(np.float32)
    return np.stack((x, x), axis=1)


def test_a_tracker_counting_a_beat_and_a_third_is_counted_again():
    beat = 60.0 / 124
    x = _bars_of([(0, "kick", 1.0), (1, "snare", 1.0), (2, "kick", 0.7), (3, "snare", 1.0)], beat, 24)
    counted = np.arange(0, 24 * 4 * beat, beat * 4 / 3)        # 93 BPM: three of them are one bar
    found = ot.dotted_count(x, RATE, beat * 4 / 3)
    assert found is not None and found["tracked_bpm"] == 93.0 and found["bpm"] == 124.0
    s = ot.remake(x.copy(), {"drums": x, **{n: np.zeros_like(x) for n in ("bass", "vocals", "other")}},
                  counted, counted[::3], RATE)
    assert s.bpm == 124 and s.report["downbeat_votes"].count(0) == 3


@pytest.mark.parametrize("per_bar", [3, 4])
def test_a_beat_the_drums_pulse_on_is_left_as_tracked(per_bar):
    beat = 60.0 / 93
    one = _bars_of([(0, "kick", 1.0), *[(i, "snare", 0.8) for i in range(1, per_bar)]], beat, 1)
    x = np.concatenate([one[: int(round(per_bar * beat * RATE))]] * 24)     # ``per_bar`` beats to the bar
    assert ot.dotted_count(x, RATE, beat) is None


def test_a_beat_two_steady_runs_share_is_counted_once():
    """A slower or faster stretch beside a stretch at the song's usual beat: both are counted runs and meet on one beat."""
    beats = np.concatenate(([0.0], np.cumsum([0.40] * 80 + [0.433] * 100)))
    k, t, _ = ot.number_beats(beats, 0.433, lambda ts: np.ones(len(ts)))
    assert len(np.unique(t)) == len(t) == len(beats)
    assert np.all(np.diff(k) == 1)


def test_a_stretch_a_few_percent_off_the_songs_tempo_is_counted_though_its_beats_are_uneven():
    """A tracker gives beats on its own frames: a stretch a little faster than the song reads as 0.40 to 0.44 beside 0.433,
    one interval in four off by more than a run allows. Its own length holds, so in a song that wanders it is a run and every
    beat of it is counted. A song of one steady pulse is counted as ever."""
    uneven = [0.40, 0.42, 0.44, 0.42] * 8                       # the song itself counts 0.433
    beats = np.concatenate(([0.0], np.cumsum([0.433] * 60 + uneven + [0.433] * 60)))

    def weight(ts):
        return np.ones(len(ts))
    k, t, _ = ot.number_beats(beats, 0.433, weight, wanders=True)
    assert len(t) == len(beats) and np.all(np.diff(k) == 1)
    assert len(ot.number_beats(beats, 0.433, weight)[1]) < len(beats)


@pytest.mark.parametrize("side", ["before", "after"])
def test_the_wandering_count_fills_gaps_and_neither_starts_nor_ends_the_count(side):
    """The same uneven stretch with a stretch every song counts on one side only: nothing on the other side confirms its
    count, so the song is numbered as ever and what lies there is drawn as before."""
    uneven = [0.40, 0.42, 0.44, 0.42] * 8
    steps = uneven + [0.433] * 60 if side == "before" else [0.433] * 60 + uneven
    beats = np.concatenate(([0.0], np.cumsum(steps)))

    def weight(ts):
        return np.ones(len(ts))
    usual = ot.number_beats(beats, 0.433, weight)
    assert len(usual[1]) < len(beats)
    k, t, _ = ot.number_beats(beats, 0.433, weight, wanders=True)
    assert np.array_equal(t, usual[1]) and np.array_equal(k, usual[0])


def test_no_key_frame_is_written_on_the_first_sample(monkeypatch):
    """A pin on frame 0 makes Rubber Band move the whole piece (22 ms on a real drum stem), so a time that rounds there is left out."""
    pins = []
    monkeypatch.setattr(ot, "stretch_each", lambda cuts, keys, rate, n_out: pins.extend(keys) or {n: np.zeros((n_out, 2), np.float32) for n in cuts})
    monkeypatch.setattr(ot.shutil, "which", lambda name: "/usr/bin/" + name)
    rate = 1000
    x = np.ones((10 * rate, 2), np.float32)
    src_t = np.array([0.0, 0.0003, 2.0, 5.0, 10.0])
    out_t = np.array([0.0, 0.9, 2.5, 5.0, 10.0])
    ot.render({"mix": x, "drums": x.copy()}, out_t, src_t, rate, False)
    assert pins and all(a > 0 and b > 0 for a, b in pins)


def test_a_splice_of_a_steady_recording_is_cut_out_again_and_nothing_is_stretched():
    """DJAI-538: sending the whole song through the stretcher for one 25 ms splice cost the low end in 27 bars of a real song."""
    beat, cut = 0.5, 64
    beats = 0.5 + beat * np.arange(128)
    late = np.where(np.arange(128) >= cut, 0.025, 0.0)                      # the recording was joined 25 ms apart
    mix, stems = song(beats + late)
    at = beats[cut] - beat / 2
    nudge = np.array([-1e9, at - beat / 2, at + beat / 2, 1e9]), np.array([0.0, 0.0, 0.025 / beat, 0.025 / beat])
    made = ot.remake(mix, stems, beats, beats[::4], RATE, bpm=120, nudges=(nudge,), one_line=True, splice=True)
    assert made.report["method"] == "one_ratio_spliced" and made.report["splices"] == [[round(made.report["splices"][0][0], 2), 25.0]]
    assert worst_offset_ms(made)[0] < 4
    plain = ot.remake(mix, stems, beats, beats[::4], RATE, bpm=120, one_line=True)
    before = int(25 * RATE)                                                 # well before the splice: the same samples
    assert np.array_equal(made.stems["drums"][:before], plain.stems["drums"][:before])


@pytest.mark.skipif(shutil.which("rubberband") is None, reason="rubberband command line not installed")
def test_a_map_that_starts_before_the_recording_keeps_every_click_in_its_place():
    """A song that runs in at another pace needs a grid that begins before the file does: the start is silence, and what is stretched there
    still lands where the map says."""
    rate, secs = 22050, 30
    x = np.zeros(secs * rate)
    clicks = np.arange(0.75, secs - 1, 0.5)
    for a in clicks:
        n = int(0.004 * rate)
        x[int(a * rate) : int(a * rate) + n] += 0.6 * np.sin(2 * np.pi * 5000 * np.arange(n) / rate) * np.hanning(n)
    mix = np.stack((x, x), axis=1).astype(np.float32)
    out_t = np.arange(-2.0, secs + 1.0, 0.5)
    src_t = out_t - np.interp(out_t, [0.0, 16.0], [0.9, 0.0])        # source second 0 plays 0.84 s in, and the pace differs up to second 16
    done, info = ot.render({"mix": mix, "drums": mix}, out_t, src_t, rate, False)
    assert info["method"] == "rubberband_timemap"
    loud = np.abs(done["mix"][:, 0])
    for a in clicks[:20]:
        at = int(float(np.interp(a, src_t, out_t)) * rate)
        near = loud[at - int(0.04 * rate) : at + int(0.04 * rate)]
        assert near.max() > 0.15, f"no click at {at / rate:.2f} s"
        assert abs(int(np.argmax(near > 0.15)) / rate - 0.04) < 0.012, f"the click at {at / rate:.2f} s is out of place"
