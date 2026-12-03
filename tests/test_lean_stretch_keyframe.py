"""Package D (stretch): keyframe single pass, anchors, profiles, copy-as-native rule, warp validator.

Everything here uses synthetic signals with known truth. "Measured" figures are the tolerances asserted below;
nothing was listened to."""
from __future__ import annotations

import shutil
import subprocess

import numpy as np
import pytest
from scipy.signal import butter, find_peaks, sosfilt

from djai.lean import stretch
from djai.lean.stretch import (COPY_TOL, PROFILES, TempoEvent, build_anchors, check_anchors, check_warp,
                               sanitise_anchors, warp, warp_keyframes)

RATE = 44100


def _need_rb():
    if shutil.which("ffmpeg") is None or not stretch.keyframe_available():
        pytest.skip("needs ffmpeg with rubberband and asendcmd")


def _stereo(x):
    return np.stack([x, x], axis=1).astype(np.float32)


def _clicks(times_s, n_s, rate=RATE, amp=0.9):
    x = np.zeros((int(n_s * rate), 2), np.float32)
    win = np.hanning(60)[30:].astype(np.float32) * amp
    for t in times_s:
        i = int(round(t * rate))
        x[i:i + 30] = win[:, None]
    return x


def _onsets(y, rate=RATE):
    env = np.abs(y[:, 0])
    pk, _ = find_peaks(env, height=0.3 * env.max(), distance=rate // 10)
    return pk / rate


# ---- validators ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("bounds,lens,n_src,bar", [
    ([0, 100, 100, 300], [100, 100, 100], None, 1),            # zero-length source bar
    ([0, 100, 90, 300], [100, 100, 100], None, 1),             # bounds go backwards
    ([0, 100, 200, 300], [100, 0, 100], None, 1),              # zero output length
    ([0, 100, 200, 300], [100, 100, -5], None, 2),
    ([0, 100, 200, 300], [100, 100, 100], 250, 2),             # past the source end
    ([-5, 100, 200], [100, 100], None, 0),
])
def test_check_warp_names_the_first_bad_bar(bounds, lens, n_src, bar):
    with pytest.raises(ValueError, match=rf"bar {bar}\b"):
        check_warp(bounds, lens, n_src)


def test_check_warp_rejects_length_mismatch_and_accepts_good_maps():
    with pytest.raises(ValueError):
        check_warp([0, 10, 20], [10], None)
    check_warp([0, 100, 200, 300], [100, 90, 110], 300)


def test_warp_calls_the_validator_before_touching_audio():
    x = np.zeros((1000, 2), np.float32)
    with pytest.raises(ValueError, match="bar 1"):
        warp(x, [0, 500, 400], [500, 500], RATE)


@pytest.mark.parametrize("anchors,msg", [
    ([(0, 0)], "at least two"),
    ([(1, 0), (10, 10)], "must be \\(0, 0\\)"),
    ([(0, 0), (10, 10), (10, 20)], "anchor 2"),
    ([(0, 0), (10, 10), (20, 10)], "anchor 2"),
])
def test_check_anchors_rejects_bad_maps(anchors, msg):
    with pytest.raises(ValueError, match=msg):
        check_anchors(anchors)


def test_check_anchors_checks_the_terminal_lengths():
    check_anchors([(0, 0), (10, 12)], 10, 12)
    with pytest.raises(ValueError, match="source length"):
        check_anchors([(0, 0), (10, 12)], 11, 12)
    with pytest.raises(ValueError, match="output length"):
        check_anchors([(0, 0), (10, 12)], 10, 13)


def test_sanitise_drops_non_increasing_but_always_keeps_the_terminal():
    a = sanitise_anchors([(10, 10), (5, 5), (10, 12), (20, 18), (30, 18), (40, 40)])
    assert a[0] == (0, 0) and a[-1] == (40, 40)
    assert all(s2 > s1 and o2 > o1 for (s1, o1), (s2, o2) in zip(a, a[1:]))
    # terminal conflicts with a kept interior anchor: the interior one goes, the terminal stays
    assert sanitise_anchors([(0, 0), (30, 50), (40, 50)])[-1] == (40, 50)
    assert sanitise_anchors([(0, 0), (30, 50), (40, 50)]) == [(0, 0), (40, 50)]


# ---- build_anchors ------------------------------------------------------------------------------------------

def _closed_form_seconds(beats, events, start):
    """Reference: trapezoid integral of 60/bpm over a fine beat grid (independent of build_anchors' algebra)."""
    ev = sorted(events, key=lambda e: e.beat)
    bs = np.linspace(start, float(np.max(beats)), 400001)
    bpm = np.full_like(bs, ev[0].bpm)
    for i, e in enumerate(ev):
        hi = ev[i + 1].beat if i + 1 < len(ev) else np.inf
        m = (bs >= e.beat) & (bs < hi)
        bpm[m] = e.bpm + ((bs[m] - e.beat) / (hi - e.beat) * (ev[i + 1].bpm - e.bpm) if e.ramp and i + 1 < len(ev) else 0.0)
    y = 60.0 / bpm
    cum = np.concatenate(([0.0], np.cumsum((y[1:] + y[:-1]) * 0.5 * np.diff(bs))))
    return np.interp(beats, bs, cum)


@pytest.mark.parametrize("rate", [44100, 48000])
def test_ramp_anchors_follow_the_closed_form_within_one_sample(rate):
    ev = [TempoEvent(0, 120, True), TempoEvent(16, 126, False)]
    a = build_anchors(ev, 120.0, 0, 16, rate)
    check_anchors(a)
    assert a[0] == (0, 0) and a[-1][0] == round(16 * 60 / 120 * rate)
    # dense anchors every ~50 ms of source time
    assert max(np.diff([s for s, _ in a])) <= 0.0501 * rate
    # linear lookup between anchors vs numeric integral of 60/bpm at 200 probe beats
    src = np.array([s for s, _ in a], float)
    out = np.array([o for _, o in a], float)
    beats = np.linspace(0.1, 15.9, 200)
    got = np.interp(beats * 0.5 * rate, src, out)
    ref = _closed_form_seconds(beats, ev, 0) * rate
    assert np.max(np.abs(got - ref)) <= 1.0


def test_constant_tempo_gives_two_anchors_with_the_plain_ratio():
    a = build_anchors([(0, 100.0)], 120.0, 0, 8, RATE)
    assert a == [(0, 0), (round(8 * 0.5 * RATE), round(8 * 0.6 * RATE))]


def test_anchors_have_exact_points_at_events_and_hold_the_tempo_before_the_first_event():
    ev = [TempoEvent(4, 90.0), TempoEvent(8, 100.0)]
    a = build_anchors(ev, 100.0, 0, 12, RATE)
    srcs = {s for s, _ in a}
    assert round(4 * 0.6 * RATE) in srcs and round(8 * 0.6 * RATE) in srcs
    # beats 0-4 at 90 bpm (the first event's tempo): 4 beats of 0.6667 s
    o4 = dict(a)[round(4 * 0.6 * RATE)]
    assert o4 == round(4 * 60 / 90 * RATE)


def test_random_tempo_maps_always_produce_valid_anchors():
    rng = np.random.default_rng(3)
    for _ in range(40):
        n = int(rng.integers(1, 6))
        beats = np.sort(rng.uniform(0, 30, n))
        ev = [TempoEvent(float(b), float(rng.uniform(60, 200)), bool(rng.integers(0, 2))) for b in beats]
        start = float(rng.uniform(0, 10))
        length = float(rng.uniform(1, 30))
        src_bpm = float(rng.uniform(70, 180))
        a = build_anchors(ev, src_bpm, start, length, RATE)
        check_anchors(a)
        assert abs(a[-1][0] - round(length * 60 / src_bpm * RATE)) <= 1


# ---- profiles -----------------------------------------------------------------------------------------------

class _FakeRun:
    def __init__(self):
        self.cmds = []

    def __call__(self, cmd, **kw):
        self.cmds.append(cmd)
        n = len(kw["input"]) // 8
        return subprocess.CompletedProcess(cmd, 0, stdout=np.zeros(n * 2, "<f4").tobytes())


def test_default_profile_reproduces_the_old_command_line(monkeypatch):
    fake = _FakeRun()
    monkeypatch.setattr(stretch.subprocess, "run", fake)
    stretch.rubberband(np.zeros((10, 2), np.float32), 1.05, RATE, pitch=1.1)
    af = fake.cmds[0][fake.cmds[0].index("-af") + 1]
    assert af == "rubberband=tempo=1.050000000:pitch=1.100000000:pitchq=quality:transients=mixed"


def test_profiles_map_to_the_documented_options(monkeypatch):
    fake = _FakeRun()
    monkeypatch.setattr(stretch.subprocess, "run", fake)
    for name in ("drums", "vocals", "bass", "full"):
        stretch.rubberband(np.zeros((10, 2), np.float32), 1.0, RATE, profile=name)
    afs = [c[c.index("-af") + 1] for c in fake.cmds]
    assert "transients=crisp" in afs[0] and "detector=percussive" in afs[0] and "formant" not in afs[0]
    assert "formant=preserved" in afs[1] and "transients=smooth" in afs[1]
    assert "window=long" in afs[2]
    assert "detector=compound" in afs[3]
    assert set(PROFILES) == {"default", "full", "drums", "vocals", "bass"}
    with pytest.raises(ValueError, match="unknown stretch profile"):
        stretch.rubberband(np.zeros((10, 2), np.float32), 1.0, RATE, profile="piano")


def _drum_hits(times_s, n_s, rate=RATE):
    """Noise bursts with a 10 ms decay: a snare-like hit train."""
    rng = np.random.default_rng(0)
    x = np.zeros((int(n_s * rate), 2), np.float32)
    m = int(0.05 * rate)
    hit = (rng.standard_normal(m) * np.exp(-np.arange(m) / (0.01 * rate)) * 0.5).astype(np.float32)
    for t in times_s:
        i = int(round(t * rate))
        x[i:i + m] = hit[:, None]
    return x


def _peak_to_mean(y):
    env = np.abs(y[:, 0])
    return float(env.max() / max(env.mean(), 1e-12))


def test_drums_profile_keeps_hits_sharper_than_the_full_profile():
    _need_rb()
    x = _drum_hits(np.arange(0.5, 5.6, 0.25), 6)
    tempo = 0.9
    ref = _peak_to_mean(x)
    # the mean falls with the longer output, so a perfectly kept hit has peak/mean = ref / tempo: normalise that out
    keep = {p: _peak_to_mean(stretch.rubberband(x, tempo, RATE, profile=p)) / ref * tempo for p in ("drums", "full")}
    # measured on this signal: drums ~0.77, full ~0.54 of the input's peak-to-mean (the 90 % in the study is not reached)
    assert keep["drums"] >= 0.65, keep
    assert keep["drums"] > keep["full"] + 0.1, keep


def _vowel(f0, formants, secs, rate=RATE):
    """Harmonic source (1/h amplitudes) through parallel two-pole resonators at the formant frequencies."""
    from scipy.signal import lfilter
    n = int(secs * rate)
    t = np.arange(n) / rate
    src = sum(np.sin(2 * np.pi * f0 * h * t) / h for h in range(1, int(5000 / f0)))
    out = np.zeros(n)
    for fc, bw in formants:
        r = np.exp(-np.pi * bw / rate)
        out += lfilter([1 - r], [1, -2 * r * np.cos(2 * np.pi * fc / rate), r * r], src)
    return (out / np.max(np.abs(out)) * 0.6).astype(np.float32)


def _band_centroids(x, rate=RATE, bands=((350, 1300), (1300, 3200))):
    """Power-weighted mean frequency in the F1 and F2 bands of one second of signal."""
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    f = np.fft.rfftfreq(len(x), 1 / rate)
    return np.array([(f[m] * spec[m]).sum() / spec[m].sum() for m in ((f > lo) & (f < hi) for lo, hi in bands)])


def test_vocals_profile_keeps_formants_when_the_pitch_moves_up_three_semitones():
    _need_rb()
    v = _vowel(150.0, [(700, 120), (1900, 160)], 3.0)
    ratio = 2 ** (3 / 12)
    mid = slice(RATE, 2 * RATE)
    ref = _band_centroids(v[mid])
    shifted = {p: _band_centroids(stretch.rubberband(_stereo(v), 1.0, RATE, pitch=ratio, profile=p)[:, 0][mid])
               for p in ("vocals", "default")}
    move = {p: np.abs(c / ref - 1) for p, c in shifted.items()}
    # measured: vocals moves F1/F2 band centroids by ~10 %/9 %; the old settings move F2 by ~17.5 % (a semitone ratio is 18.9 %)
    assert move["vocals"].max() <= 0.15, move
    assert move["default"][1] >= 0.15, move
    assert move["vocals"][1] <= move["default"][1] - 0.05, move


# ---- copy as native (2-frame rule) ---------------------------------------------------------------------------

def test_bars_within_two_frames_are_copied_without_any_stretcher(monkeypatch):
    rng = np.random.default_rng(1)
    n = 4000
    src = rng.standard_normal((n * 3 + 10, 2)).astype(np.float32) * 0.1
    calls = []
    monkeypatch.setattr(stretch, "varispeed", lambda *a, **k: calls.append("soxr") or a[0])
    monkeypatch.setattr(stretch, "rubberband", lambda *a, **k: calls.append("rb") or a[0])
    for d in (-2, -1, 1, 2):
        bounds = [0, n, 2 * n, 3 * n]
        lens = [n + d, n, n - d]
        y = stretch.warp(src, bounds, lens, RATE)
        assert len(y) == sum(lens)
        # each bar is bit-identical to the source slice where the run starts (frame 0 on; drift never beyond COPY_TOL)
        assert np.array_equal(y[:n], src[:n])
    assert calls == []


def test_a_run_of_off_by_one_bars_cannot_drift_more_than_the_tolerance(monkeypatch):
    n = 1000
    src = np.random.default_rng(2).standard_normal((n * 12 + 50, 2)).astype(np.float32)
    monkeypatch.setattr(stretch, "varispeed", lambda *a, **k: (_ for _ in ()).throw(AssertionError("stretched")))
    monkeypatch.setattr(stretch, "rubberband", lambda *a, **k: (_ for _ in ()).throw(AssertionError("stretched")))
    lens = [n + 1] * 12                                # each bar 1 frame long: 12 frames of drift if joined into one copy
    bounds = [i * n for i in range(13)]
    y = stretch.warp(src, bounds, lens, RATE)
    assert len(y) == sum(lens)
    # bar 11 sits at output 11*(n+1) for source 11*n: copy runs are cut so the read-ahead stays within COPY_TOL (a joined copy: 11)
    k = 11
    seg = y[k * (n + 1) + 50:k * (n + 1) + 400]
    offs = [d for d in range(0, 13) if np.array_equal(seg, src[k * n + 50 + d:k * n + 400 + d])]
    assert offs and offs[0] <= COPY_TOL, offs


def test_three_frames_off_still_stretches(monkeypatch):
    calls = []
    real = stretch.varispeed
    monkeypatch.setattr(stretch, "varispeed", lambda *a, **k: calls.append(1) or real(*a, **k))
    n = 20000
    src = np.random.default_rng(1).standard_normal((n * 2, 2)).astype(np.float32) * 0.1
    y = stretch.warp(src, [0, n, 2 * n], [n + 3, n], RATE)
    assert len(y) == 2 * n + 3
    assert calls, "a +3 frame bar should go through the resampler"


# ---- keyframe single pass ------------------------------------------------------------------------------------

def test_all_native_map_returns_the_input_bit_for_bit_without_calling_ffmpeg(monkeypatch):
    monkeypatch.setattr(stretch.subprocess, "run", lambda *a, **k: (_ for _ in ()).throw(AssertionError("ffmpeg")))
    src = np.random.default_rng(0).standard_normal((9000, 2)).astype(np.float32)
    y = warp_keyframes(src, [(0, 0), (4000, 4001), (9000, 9000)], RATE)
    assert np.array_equal(y, src)


def test_output_length_is_exactly_the_last_anchor():
    _need_rb()
    x = _clicks(np.arange(0.5, 5, 0.5), 6)
    anchors = [(0, 0), (3 * RATE, int(3 * RATE / 0.8)), (6 * RATE, int(3 * RATE / 0.8) + int(3 * RATE / 1.25))]
    y = warp_keyframes(x, anchors, RATE, "drums")
    assert y.shape == (anchors[-1][1], 2) and y.dtype == np.float32


def test_stretched_click_train_lands_on_the_target_times_across_a_tempo_step():
    _need_rb()
    src_t = np.arange(0.5, 9.9, 0.25)
    x = _clicks(src_t, 10)
    t_step, ratio = 5.0, 0.8                                   # from 5 s on, play at 0.8x speed
    anchors = [(0, 0), (int(t_step * RATE), int(t_step * RATE)), (10 * RATE, int(t_step * RATE + 5 * RATE / ratio))]
    anchors = sanitise_anchors(anchors)
    y = warp_keyframes(x, anchors, RATE, "drums")
    want = np.where(src_t < t_step, src_t, t_step + (src_t - t_step) / ratio)
    got = _onsets(y)
    assert len(got) == len(want)
    err = np.abs(got - want)
    assert err.max() <= 0.010, err.max()                       # 10 ms: one stretcher window around the step


def test_stretched_click_train_follows_a_gentle_tempo_ramp_within_four_ms():
    _need_rb()
    ev = [TempoEvent(0, 120.0, True), TempoEvent(16, 132.0)]
    anchors = build_anchors(ev, 120.0, 0, 16, RATE)
    src_beats = np.arange(0.5, 15.9, 0.5)
    x = _clicks(src_beats * 0.5, 8.0)                          # clicks every half beat of a 120 bpm source
    y = warp_keyframes(x, anchors, RATE, "drums")
    s = np.array([a for a, _ in anchors], float)
    o = np.array([b for _, b in anchors], float)
    want = np.interp(src_beats * 0.5 * RATE, s, o) / RATE
    got = _onsets(y)
    assert len(got) == len(want)
    assert np.abs(got - want).max() <= 0.004


def _seam_residual(y, centre, f=220.0, half_s=0.009):
    """Relative RMS left after fitting one 220 Hz sinusoid (free amplitude and phase) in a +-9 ms window."""
    w = int(half_s * RATE)
    seg = y[centre - w:centre + w].astype(np.float64)
    tt = np.arange(-w, w) / RATE
    A = np.stack([np.sin(2 * np.pi * f * tt), np.cos(2 * np.pi * f * tt)], 1)
    co, *_ = np.linalg.lstsq(A, seg, rcond=None)
    return float(np.sqrt(np.mean((seg - A @ co) ** 2)) / np.sqrt(np.mean(seg ** 2)))


def test_keyframe_path_leaves_no_discontinuity_at_former_chunk_seams_and_is_no_worse_than_chunked():
    _need_rb()
    t = np.arange(RATE * 8) / RATE
    x = _stereo(0.5 * np.sin(2 * np.pi * 220 * t))
    bounds = [i * 2 * RATE for i in range(5)]
    lens = [int(round(2 * RATE / r)) for r in (0.9, 1.1, 0.9, 1.1)]
    seams = np.cumsum(lens)[:-1]
    chunked = warp(x, bounds, lens, RATE, keep_pitch=True, engine="chunked")[:, 0]
    single = warp(x, bounds, lens, RATE, keep_pitch=True, engine="keyframe")[:, 0]
    r_chunked = max(_seam_residual(chunked, s) for s in seams)
    r_single = max(_seam_residual(single, s) for s in seams)
    # a continuous sinusoid fits to a few percent; a phase jump at a seam does not
    assert r_single <= 0.05, r_single
    assert r_single <= r_chunked, (r_single, r_chunked)
    # high-pass (>3 kHz) energy around the seams stays at the floor of the rest of the signal
    sos = butter(4, 3000, "hp", fs=RATE, output="sos")
    h = sosfilt(sos, single.astype(np.float64))
    w = int(0.003 * RATE)
    near = max(float(np.sqrt(np.mean(h[s - w:s + w] ** 2))) for s in seams)
    assert near <= 1e-3 * 0.5


def test_keyframe_engine_keeps_the_resampling_path_for_small_moves(monkeypatch):
    calls = []
    real = stretch.warp_keyframes
    monkeypatch.setattr(stretch, "warp_keyframes", lambda *a, **k: calls.append(1) or real(*a, **k))
    n = RATE
    src = np.random.default_rng(1).standard_normal((n * 2, 2)).astype(np.float32) * 0.1
    y = warp(src, [0, n, 2 * n], [int(n * 1.01), int(n * 1.01)], RATE, engine="keyframe")
    assert len(y) == 2 * int(n * 1.01) and not calls            # 1 % is varispeed territory
    with pytest.raises(ValueError, match="engine"):
        warp(src, [0, n, 2 * n], [n, n], RATE, engine="nope")
