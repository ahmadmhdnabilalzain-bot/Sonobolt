"""Scratch sampler prototype (``scratch_ttm``): synthetic sources only. These show the position curve, reading, gate and patterns do
what they say; they say nothing about whether it sounds like a turntablist."""
import numpy as np
import pytest

from djai.lean import scratch_ttm as S

SR = S.SR
BPM = 96.0
T16 = 60.0 / BPM / 4


def sine(hz, seconds, level=0.5):
    return level * np.sin(2 * np.pi * hz * np.arange(int(seconds * SR)) / SR)


def noise(seconds, seed=0):
    return np.random.default_rng(seed).standard_normal(int(seconds * SR)) * 0.3


def line(start_deg, end_deg, steps=16):
    return S.Pattern("line", steps, (S.Move(0, steps, end_deg, "linear"),), (), start_deg, "open")


def peak_hz(y):
    w = np.hanning(len(y))
    spec = np.abs(np.fft.rfft(y * w))
    k = int(np.argmax(spec))
    a, b, c = np.log(spec[k - 1:k + 2])
    return (k + 0.5 * (a - c) / (a - 2 * b + c)) * SR / len(y)


def test_forward_at_normal_speed_reproduces_the_sample():
    x = noise(4.0)
    deg = 16 * T16 * S.NOMINAL_DEG_S
    r = S.render(line(0.0, deg), BPM, x)
    m = slice(int(0.01 * SR), len(r.audio) - int(0.01 * SR))
    assert np.max(np.abs(r.audio[m] - x[m])) < 1e-5
    assert np.allclose(r.speed[m], 1.0, atol=1e-9)


def test_twice_the_speed_is_an_octave_up():
    x = sine(440.0, 8.0)
    r = S.render(line(0.0, 2 * 16 * T16 * S.NOMINAL_DEG_S), BPM, x)
    mid = r.audio[int(0.5 * SR):int(2.0 * SR)]
    assert peak_hz(mid) == pytest.approx(880.0, rel=0.003)
    half = S.render(line(0.0, 0.5 * 16 * T16 * S.NOMINAL_DEG_S), BPM, x)
    assert peak_hz(half.audio[int(0.5 * SR):int(2.0 * SR)]) == pytest.approx(220.0, rel=0.003)


def test_a_pull_plays_the_sound_reversed():
    x = noise(4.0, seed=3)
    deg = 16 * T16 * S.NOMINAL_DEG_S
    start = deg + 20.0
    r = S.render(line(start, 20.0), BPM, x)
    i0 = int(start / S.NOMINAL_DEG_S * SR)
    k = np.arange(int(0.01 * SR), len(r.audio) - int(0.01 * SR))
    assert np.max(np.abs(r.audio[k] - x[i0 - k])) < 1e-5
    assert np.all(r.speed[k] < 0)


def test_high_speed_reading_is_band_limited():
    x = sine(15000.0, 10.0)
    r = S.render(line(0.0, 2.5 * 16 * T16 * S.NOMINAL_DEG_S), BPM, x, velocity=False)
    mid = r.audio[int(0.2 * SR):int(2.0 * SR)]
    assert 20 * np.log10(np.sqrt(np.mean(mid ** 2)) / np.sqrt(np.mean(x ** 2))) < -60


def test_fader_edges_have_the_set_length_and_closed_is_silent():
    x = sine(1000.0, 4.0)
    deg = 16 * T16 * S.NOMINAL_DEG_S
    fd = (S.Fader(2, "closed"), S.Fader(4, "open", edge_ms=3.0), S.Fader(8, "click", hold_ms=30.0), S.Fader(12, "closed"))
    p = S.Pattern("g", 16, (S.Move(0, 16, deg, "linear"),), fd, 0.0, "open")
    r = S.render(p, BPM, x)
    ramps = np.flatnonzero((r.gate > 0) & (r.gate < 1))
    runs = np.split(ramps, np.flatnonzero(np.diff(ramps) > 1) + 1)
    lengths = [len(q) for q in runs]
    assert S.EDGE_MS == 4.0
    assert lengths[0] == pytest.approx(0.004 * SR, abs=2)
    assert lengths[1] == pytest.approx(0.003 * SR, abs=2)
    assert all(q == pytest.approx(0.004 * SR, abs=2) for q in lengths[2:])
    assert len(lengths) == 5
    assert np.max(np.abs(r.audio[r.gate == 0])) == 0.0
    closed = r.gate[int((8 * T16 - 0.03 + 0.003) * SR):int((8 * T16 - 0.003) * SR)]
    assert closed.max() == 0.0


def _audible_onset(y, t):
    i0 = max(int((t - 0.005) * SR), 0)
    seg = np.abs(y[i0:int((t + 0.012) * SR)])
    return (i0 + int(np.argmax(seg > 0.3 * seg.max()))) / SR


@pytest.mark.parametrize("bpm", [96.0, 123.0])
@pytest.mark.parametrize("name", ["transform", "forward_cut", "baby", "stab", "flare_1click"])
def test_audible_onsets_land_on_the_grid(name, bpm):
    x = sine(1000.0, 1.5)
    r = S.render(S.TECHNIQUES[name](16, bpm), bpm, x)
    clk = S.clock(bpm, 16)
    grid = clk(np.arange(0, 16.01, 0.5))
    assert r.onsets
    for t in r.onsets:
        assert np.min(np.abs(grid - t)) < 1e-9
        assert abs(_audible_onset(r.audio, t) - t) <= 0.001


def test_lead_strokes_cross_the_sticker_on_the_grid_line():
    r = S.render(S.baby(16), BPM, S.synth_ahh())
    for k in range(0, 16, 2):
        i = int(round(k * T16 * SR))
        assert abs(r.position_deg[i]) < 0.05
        assert r.position_deg[i - int(0.01 * SR)] < 0 < r.position_deg[i + int(0.01 * SR)]


def test_humanise_is_deterministic_with_a_seed():
    p, ahh = S.flare(16, clicks=2), S.synth_ahh()
    a = S.render(p, BPM, ahh, humanise=S.Humanise(seed=4))
    b = S.render(p, BPM, ahh, humanise=S.Humanise(seed=4))
    c = S.render(p, BPM, ahh, humanise=S.Humanise(seed=5))
    plain = S.render(p, BPM, ahh)
    assert np.array_equal(a.audio, b.audio)
    assert not np.array_equal(a.audio, c.audio)
    assert not np.array_equal(a.audio, plain.audio)
    for t in a.onsets:      # timing SD 3 ms clipped at 2.5 SD; fader SD 1.5 ms
        assert np.min(np.abs(np.array(plain.onsets) - t)) < 0.008


BAD = [
    S.Pattern("shape", 4, (S.Move(0, 2, 10, "wobble"),)),
    S.Pattern("overlap", 4, (S.Move(0, 2, 10), S.Move(1, 2, 0))),
    S.Pattern("outside", 4, (S.Move(3, 2, 10),)),
    S.Pattern("zero", 4, (S.Move(0, 0, 10),)),
    S.Pattern("click closed", 4, (S.Move(0, 4, 10),), (S.Fader(1, "click"),), 0.0, "closed"),
    S.Pattern("redundant", 4, (S.Move(0, 4, 10),), (S.Fader(1, "open"),), 0.0, "open"),
    S.Pattern("edge", 4, (S.Move(0, 4, 10),), (S.Fader(1, "closed", edge_ms=0.0),)),
    S.Pattern("state", 4, (S.Move(0, 4, 10),), (S.Fader(1, "half"),)),
    S.Pattern("release target", 4, (S.Move(0, 4, 10, "release"),)),
    S.Pattern("no target", 4, (S.Move(0, 4, None, "linear"),)),
    S.Pattern("order", 4, (S.Move(0, 4, 10),), (S.Fader(2, "closed"), S.Fader(1, "open"))),
    S.Pattern("start", 4, (S.Move(0, 4, 10),), (), None, "ajar"),
    S.Pattern("cue lead", 4, (S.Move(0, 4, S.CUE, lead_ms=20),)),
]


@pytest.mark.parametrize("p", BAD, ids=[p.name for p in BAD])
def test_validation_rejects_bad_patterns(p):
    with pytest.raises(ValueError):
        S.validate(p, BPM)


def test_validation_rejects_timing_that_cannot_be_played():
    fast = S.Pattern("fast", 4, (S.Move(0, 1, 400.0, "s-curve"),), (), 0.0)
    with pytest.raises(ValueError, match="peak speed"):
        S.validate(fast, BPM)
    S.validate(fast, 20.0)      # slow enough at 20 bpm
    clash = S.Pattern("lead", 4, (S.Move(0, 1, 20.0), S.Move(1, 1, 40.0, lead_ms=51)), (), 0.0)
    with pytest.raises(ValueError, match="lead"):
        S.validate(clash, BPM)
    fader = S.Pattern("edges", 4, (S.Move(0, 4, 10),), (S.Fader(1, "closed", edge_ms=20), S.Fader(1.05, "open", edge_ms=20)))
    with pytest.raises(ValueError, match="overlap"):
        S.validate(fader, BPM)
    with pytest.raises(ValueError):
        S.validate(fast, 500.0)


@pytest.mark.parametrize("name", sorted(S.TECHNIQUES))
@pytest.mark.parametrize("bpm", [90.0, 96.0, 100.0])
def test_every_technique_validates_and_renders(name, bpm):
    p = S.TECHNIQUES[name](32, bpm)
    S.validate(p, bpm)
    assert p.ttm and p.source
    r = S.render(p, bpm, S.synth_ahh())
    assert len(r.audio) == int(round(32 * 60 / bpm / 4 * SR))
    assert np.isfinite(r.audio).all() and np.abs(r.speed).max() <= S.MAX_SPEED


def test_techniques_make_the_sounds_ttm_describes():
    ahh = S.synth_ahh()
    count = {name: len(S.render(S.TECHNIQUES[name](16), BPM, ahh).windows) for name in S.TECHNIQUES}
    assert count["flare_1click"] == 16      # 4 sounds per beat (TTM L3)
    assert count["flare_2click"] == 13      # 6 per cycle (P1: n-click = n + 1 onsets per stroke), twice, plus the release
    assert count["tear"] == 16              # 4 sounds per beat (TTM L2)
    assert count["chirp"] == 16             # two snippets per chirp (P1 p.11)
    assert count["baby"] == 16              # one per 16th stroke
    assert count["forward_cut"] == 8        # the pull is silent
    assert count["transform"] == 16         # a tap on every 16th; the turns fall in the closed gaps
    assert S.transform().fader_start == "closed" and S.flare().fader_start == "open"
    assert not S.baby().fader


def test_forward_cut_pulls_are_silent():
    r = S.render(S.forward_cut(16), BPM, S.synth_ahh())
    pulling = r.speed < -0.05
    assert pulling.any() and np.max(np.abs(r.audio[pulling])) < 1e-9


def test_synthetic_ahh_is_a_voiced_vowel_not_noise():
    s = S.synth_ahh()
    assert s.synthetic and "synthetic" in s.label
    assert len(s.audio) == int(0.7 * SR)
    assert S.hnr_db(s.audio) > 20.0                     # v1's noise band: about 2 dB
    assert S.spectral_flatness(s.audio) < 0.01          # v1: 0.02; white noise: about 0.56
    noise = np.random.default_rng(0).standard_normal(SR)
    assert S.spectral_flatness(noise) > 0.4 and S.hnr_db(noise) < 0.0
    seg = s.audio[int(0.1 * SR):int(0.2 * SR)].astype(float)
    assert peak_hz(seg) == pytest.approx(140.0, rel=0.08) or peak_hz(seg) == pytest.approx(280.0, rel=0.08) or \
        abs(peak_hz(seg) - 750) < 120                    # strongest component: f0, its octave or a harmonic under F1
    f = np.fft.rfftfreq(len(s.audio), 1 / SR)
    p = np.abs(np.fft.rfft(s.audio)) ** 2
    band = (f > 300) & (f < 3000)
    assert 600 < np.sum(f[band] * p[band]) / np.sum(p[band]) < 1600
    assert np.argmax(np.abs(s.audio) > 0.01) < 0.002 * SR     # sharp onset
    with pytest.raises(ValueError):
        S.synth_ahh(breath_db=-20.0)
    assert S.synth_kick().synthetic


def test_joined_turnarounds_do_not_stop_and_are_smooth():
    for name in ("baby", "transform", "flare_1click", "flare_2click"):
        r = S.render(S.TECHNIQUES[name](16), BPM, S.synth_ahh())
        v = np.gradient(r.position_deg) * SR                 # deg/s
        acc = np.gradient(v) * SR
        turns = np.flatnonzero(np.sign(v[:-1]) * np.sign(v[1:]) < 0)
        releases = [S.clock(BPM, 16)(m.step) for m in S.TECHNIQUES[name](16).moves if m.shape == "release"]
        turns = [i for i in turns if not any(0 <= t - i / SR < 0.06 for t in releases)]   # held, then let go: a real stop
        assert len(turns) >= 2
        for i in turns:                                       # through zero with real acceleration: no dwell
            assert abs(acc[i]) > 500.0
            around = np.abs(v[max(i - int(0.025 * SR), 0):i + int(0.025 * SR)])
            assert np.sum(around < 5.0) < 0.010 * SR          # under 5 deg/s for < 10 ms (a stop between strokes: > 30 ms)
        jerk = np.abs(np.diff(acc))                           # no acceleration jumps outside the release catch
        assert np.percentile(jerk, 99.9) < 0.05 * np.abs(acc).max()


def test_min_jerk_is_the_default_stroke():
    assert S.Move(0, 1, 10).shape == "min-jerk"
    p = S.Pattern("mj", 16, (S.Move(0, 16, 100.0),), (), 0.0)
    r = S.render(p, BPM, S.synth_ahh())
    u = np.arange(len(r.position_deg)) / len(r.position_deg)
    expect = 100 * (10 * u ** 3 - 15 * u ** 4 + 6 * u ** 5)
    assert np.max(np.abs(r.position_deg - expect)[int(0.01 * SR):-int(0.01 * SR)]) < 0.05


def test_flare_clicks_sit_where_the_record_is_fastest():
    r = S.render(S.flare(16, clicks=1), BPM, S.synth_ahh())
    v = np.abs(np.gradient(r.position_deg) * SR)
    closed = np.flatnonzero(r.gate < 0.5)
    runs = np.split(closed, np.flatnonzero(np.diff(closed) > 1) + 1)
    for q in runs:
        mid = q[len(q) // 2]
        stroke_peak = v[max(mid - int(0.12 * SR), 0):mid + int(0.12 * SR)].max()
        assert v[mid] > 0.6 * stroke_peak                     # in the fast part of the stroke, away from the turns


def test_transform_turns_fall_in_closed_gaps():
    r = S.render(S.transform(16), BPM, S.synth_ahh())
    v = np.gradient(r.position_deg)
    turns = np.flatnonzero(np.sign(v[:-1]) * np.sign(v[1:]) < 0)
    assert len(turns) >= 2 and all(r.gate[i] == 0.0 for i in turns)


def test_slices_are_trimmed_to_their_transient():
    x = np.concatenate([np.zeros(1000), sine(200.0, 0.2)])
    y = S.trim_to_transient(x)
    assert y[0] == 0.0 and abs(y[int(0.001 * SR) + 20]) > 0.01          # 1 ms fade-in from the transient
    assert len(x) - 1000 - 5 <= len(y) <= len(x) - 1000
    src = S.from_slice(np.stack([x, x], 1), 0.0, 0.15, "slice")
    assert not src.synthetic and src.audio.shape[1] == 2


def test_end_before_leaves_the_gap_silent():
    p = S.end_before(S.baby(16), BPM, 60.0)
    r = S.render(p, BPM, S.synth_ahh())
    assert np.max(np.abs(r.audio[-int(0.060 * SR):])) == 0.0
    assert np.max(np.abs(r.audio[-int(0.1 * SR):-int(0.065 * SR)])) > 0


def test_tempo_ramp_places_the_grid_by_the_integrated_tempo():
    p = S.transform(16, 125.0)
    r = S.render(p, (96.0, 125.0), S.synth_ahh(1.0))
    k = (125.0 - 96.0) / 16
    expect = [15.0 / k * np.log((96.0 + k * s) / 96.0) for s in (0, 1, 2, 3)]
    assert r.onsets[:4] == pytest.approx(expect, abs=1e-6)
    assert len(r.audio) == int(round(15.0 / k * np.log(125.0 / 96.0) * SR))


def test_concat_carries_the_fader_state_across_seams():
    p = S.concat([S.baby(4), S.forward_cut(4), S.flare(4)])
    S.validate(p, BPM)
    assert p.steps == 12
    assert not [f for f in p.fader if f.step == 4]          # baby leaves it open; the cut's own opening is redundant
    assert S.Fader(5, "closed") in p.fader and S.Fader(8, "open") in p.fader
