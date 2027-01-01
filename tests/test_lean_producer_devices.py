"""The producer's desk (DJAI-683): every claim of a device, measured on test signals."""
from __future__ import annotations

import numpy as np
import pytest
from scipy.signal import butter, sosfilt, sosfiltfilt

from djai.lean.limiter import true_peak_dbtp
from djai.lean.producer import devices as d
from djai.lean.producer.score import ROLES

RATE = 44100


def sine(hz, seconds=1.0, amp=0.25):
    t = np.arange(int(seconds * RATE)) / RATE
    return np.repeat((amp * np.sin(2 * np.pi * hz * t))[:, None], 2, axis=1).astype(np.float32)


def noise(seconds=1.0, amp=0.1, seed=0):
    return (amp * np.random.default_rng(seed).standard_normal((int(seconds * RATE), 2))).astype(np.float32)


def db(x):
    return 10 * np.log10(np.mean(np.square(x, dtype=np.float64)) + 1e-20)


def change_db(y, x, a=0.25, b=0.75):
    lo, hi = int(a * len(x)), int(b * len(x))
    return db(y[lo:hi]) - db(x[lo:hi])


def hit(amp=0.5, seconds=0.5):
    """A drum-like hit: sudden, then fading."""
    t = np.arange(int(seconds * RATE)) / RATE
    x = amp * np.sin(2 * np.pi * 180 * t) * np.exp(-t / 0.12)
    return np.repeat(x[:, None], 2, axis=1).astype(np.float32)


# ---- the door ----------------------------------------------------------------------------------------------------

NEUTRAL = {"glue": {"ratio": 1}, "chorus": {}, "doubler": {}, "reverb": {"mix": 0}, "echo": {"mix": 0},
           "deesser": {}, "dynamic_eq": {}, "duck": {"hits": [0.1, 0.5]}}


@pytest.mark.parametrize("kind", sorted(d.KINDS))
def test_neutral_settings_change_nothing(kind):
    x = noise(0.5)
    before = x.copy()
    y = d.run(d.strip(kind, **NEUTRAL.get(kind, {})), x)
    assert np.array_equal(y, x) and np.array_equal(x, before) and y.dtype == np.float32


def test_settings_are_checked():
    for bad in ({"kind": "phaser"}, {"kind": "eq", "gain": 1}, {"kind": "compressor", "ratio": 0.5},
                {"kind": "compressor", "ratio": float("nan")}, {"kind": "reverb", "space": "cave"},
                {"kind": "eq", "bands": [[50000, 3]]}, {"kind": "chain", "steps": ["eq"]}):
        with pytest.raises(ValueError):
            d.strip(**bad)
    with pytest.raises(ValueError):
        d.strip("eq").process(noise(0.1), 100)                     # a strip takes the whole part
    text = d.manual()
    assert all(f'- {{"kind": "{k}"}}' in text or f"- {k} (not in a strip" in text for k in d.KINDS)
    assert '"ratio": 1 to 40' in text and '"pingpong": true/false' in text and '"key"' not in text and "dembow.layback" in text


def test_chain_of_a_scores_strip():
    said = [{"kind": "eq", "highpass": 200, "why": "room"}, {"kind": "compressor", "ratio": 4}]
    x = sine(60) + sine(2000)
    want = d.run(d.chain(("eq", {"highpass": 200}), ("compressor", {"ratio": 4})), x)
    assert np.array_equal(d.run(d.chain_of(said), x), want) and np.array_equal(d.run(d.chain_of([]), x), x)
    with pytest.raises(ValueError, match="no such device"):
        d.chain_of([{"kind": "phaser"}])
    with pytest.raises(ValueError, match="device 1"):
        d.chain_of([("eq", {})])                                   # only what a score can write
    # every line of the manual's notation is a device a score may write
    assert all(d.problems([{"kind": k, **({"bpm": 120} if k == "echo" else {}), **({"steps": []} if "steps" in c.PARAMS else {})}]) == []
               for k, c in d.KINDS.items() if f'- {{"kind": "{k}"}}' in d.manual())


def test_a_scores_strip_is_checked_in_words():
    good = [{"kind": "eq", "highpass": 120, "bands": [[900, -3]], "why": "room"}, {"kind": "compressor", "ratio": 4},
            {"kind": "echo", "bpm": 122, "mix": 0.2},
            {"kind": "parallel", "level_db": -8, "steps": [{"kind": "saturation", "drive_db": 9}]}]
    assert d.problems(good) == [] and d.problems([]) == []
    y = d.run(d.chain(*[(s["kind"], {k: v for k, v in s.items() if k not in ("kind", "why")}) for s in good]), noise(0.5))
    assert y.shape == noise(0.5).shape and np.isfinite(y).all()                       # what passes can be played
    for bad, said in (([{"kind": "phaser"}], "no such device"), ([{"kind": "duck"}], "\"duck\""),
                      ([{"kind": "eq", "gain": 2}], "not gain"), ([{"kind": "eq", "bands": 5}], "device 1"),
                      ([{"kind": "compressor", "key": "kick"}], "signal"), ([{"kind": "echo"}], "bpm"),
                      ([{"kind": "parallel", "steps": [{"kind": "clip", "ceiling_db": 40}]}], "ceiling_db"),
                      ([{"kind": ["eq"]}], "device 1"), ([{"kind": "eq"}] * 13, "at most"), ({"kind": "eq"}, "list")):
        got = d.problems(bad)
        assert got and said in got[0], (bad, got)


def test_every_preset_runs_and_is_deterministic():
    x = noise(0.6) + hit(0.4, 0.6)
    for style in d.STYLES:
        for role in ROLES:
            d.preset(role, style)                                   # the settings of every chain pass the checks
    for role in ROLES:
        y = d.run(d.preset(role, "club"), x)
        assert y.shape == x.shape and np.isfinite(y).all() and np.array_equal(y, d.run(d.preset(role, "club"), x))
    for name in ("drums", "drums.parallel", "music", "voice"):
        assert np.isfinite(d.run(d.bus(name), x)).all()


# ---- tone ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("settings,hz,want", [
    ({"bands": [[1000, 6, 2]]}, 1000, 6.0), ({"bands": [[1000, -9, 2]]}, 1000, -9.0), ({"bands": [[1000, 6, 2]]}, 60, 0.0),
    ({"highpass": 200}, 200, -3.0), ({"lowpass": 4000, "lowpass_slope": 24}, 4000, -3.0),
    ({"highpass": 400, "highpass_slope": 24}, 100, -48.2), ({"low_shelf_hz": 200, "low_shelf_db": 6}, 200, 3.0),
    ({"low_shelf_hz": 200, "low_shelf_db": 6}, 30, 6.0), ({"high_shelf_hz": 5000, "high_shelf_db": -6}, 16000, -6.0)])
def test_eq_has_the_gain_it_says(settings, hz, want):
    x = sine(hz)
    assert change_db(d.run(d.strip("eq", **settings), x), x) == pytest.approx(want, abs=0.25)


def test_tilt():
    for hz, want in ((60, -2.0), (10000, 2.0)):
        x = sine(hz)
        assert change_db(d.run(d.strip("tilt", db=4), x), x) == pytest.approx(want, abs=0.25)


def test_clip_holds_its_ceiling_and_leaves_the_quiet_alone():
    quiet = sine(220, amp=0.2)
    assert np.array_equal(d.run(d.strip("clip", ceiling_db=-6), quiet), quiet)
    loud = sine(220, amp=0.9) + sine(3100, amp=0.3)
    y = d.run(d.strip("clip", ceiling_db=-6), loud)
    assert np.abs(y).max() <= 10 ** (-6 / 20) + 1e-6
    # counted from the part's own level the same part, 20 dB down, is shaved by the same amount
    a = d.run(d.strip("clip", relative=True, ceiling_db=-3), loud)
    b = d.run(d.strip("clip", relative=True, ceiling_db=-3), loud * 0.1)
    assert np.abs(a * 0.1 - b).max() < 1e-4


def test_saturation_keeps_quiet_level_and_adds_harmonics():
    x = sine(1000, amp=0.5)
    y = d.run(d.strip("saturation", drive_db=12), x)
    spec = np.abs(np.fft.rfft(y[:RATE, 0]))
    assert spec[3000] / spec[1000] > 0.05 and spec[2000] / spec[1000] < 1e-3            # odd only
    even = np.abs(np.fft.rfft(d.run(d.strip("saturation", drive_db=12, bias=0.3), x)[:RATE, 0]))
    assert even[2000] / even[1000] > 0.02
    small = sine(1000, amp=0.001)
    assert change_db(d.run(d.strip("saturation", drive_db=12, relative=False), small), small) == pytest.approx(0, abs=0.05)


def test_width():
    x = noise(1.0)
    assert np.allclose(*d.run(d.strip("width", width=0), x).T)
    y = d.run(d.strip("width", mono_below=200), x)
    low = butter(4, 70, "low", fs=RATE, output="sos")
    side = lambda s: sosfilt(low, (s[:, 0] - s[:, 1]) / 2)[RATE // 4:]      # noqa: E731
    assert db(side(y)) - db(side(x)) < -30 and np.allclose(y.mean(1), x.mean(1), atol=1e-6)
    mono = sine(100)
    assert np.array_equal(d.run(d.strip("width", width=1.8), mono), mono)


# ---- dynamics --------------------------------------------------------------------------------------------------

def test_compressor_follows_its_curve():
    x = sine(5000, amp=10 ** (-6 / 20))
    m = d.strip("compressor", threshold_db=-18, relative=False, ratio=4, knee_db=0, attack_ms=1, release_ms=500)
    assert change_db(d.run(m, x), x, 0.5, 0.9) == pytest.approx(-9.0, abs=0.3)          # 12 dB over, 3 left
    assert m.report["max_gain_reduction_db"] == pytest.approx(9.0, abs=0.3)
    # relative: the same answer 20 dB down
    r = d.strip("compressor", threshold_db=-12, ratio=4, knee_db=0, attack_ms=1, release_ms=500)
    assert change_db(d.run(r, x * 0.1), x * 0.1, 0.5, 0.9) == pytest.approx(-9.0, abs=0.3)


def test_compressor_ducks_under_its_key():
    x = sine(5000, 2.0)
    key = np.zeros_like(x)
    key[:RATE] = sine(2000, amp=0.8)
    y = d.run(d.strip("compressor", threshold_db=-20, relative=False, ratio=20, attack_ms=2, release_ms=60, key=key), x)
    assert change_db(y[:RATE], x[:RATE]) < -12
    assert change_db(y[int(1.5 * RATE):], x[int(1.5 * RATE):]) == pytest.approx(0, abs=0.05)


def test_dynamic_eq_moves_only_its_band_and_only_with_its_key():
    voice = np.zeros((2 * RATE, 2), np.float32)
    voice[:RATE] = sine(2500, amp=0.5)
    lead = sine(2500, 2.0) + sine(200, 2.0)
    m = d.strip("dynamic_eq", hz=2500, q=2, range_db=6, ratio=20, threshold_db=-24, attack_ms=2, release_ms=60, key=voice)
    y = d.run(m, lead)
    at = lambda s, hz, a: 20 * np.log10(np.abs(np.fft.rfft(s[a:a + RATE // 2, 0]))[hz // 2])      # noqa: E731
    assert at(y, 2500, RATE // 4) - at(lead, 2500, RATE // 4) == pytest.approx(-6, abs=0.3)
    assert at(y, 200, RATE // 4) - at(lead, 200, RATE // 4) == pytest.approx(0, abs=0.1)
    assert at(y, 2500, 3 * RATE // 2) - at(lead, 2500, 3 * RATE // 2) == pytest.approx(0, abs=0.05)
    # as a low band: the kick's place in the bass
    low = d.run(d.strip("dynamic_eq", **d.clear("kick_over_bass"), key=sine(55, amp=0.5)), sine(40))
    assert change_db(low, sine(40)) == pytest.approx(-7, abs=0.4)


def test_deesser_works_on_the_hiss_only():
    body, hiss = sine(300, 2.0, 0.3), np.zeros((2 * RATE, 2), np.float32)
    hiss[RATE:RATE + RATE // 4] = sine(9000, 0.25, 0.3)
    x = body * np.float32(1.0)
    x[RATE:RATE + RATE // 4] = hiss[RATE:RATE + RATE // 4] + 0.1 * body[RATE:RATE + RATE // 4]
    y = d.run(d.strip("deesser", range_db=8, threshold_db=-18), x)          # the hiss is well over: range_db is the limit
    assert np.abs(y[:RATE - 2000] - x[:RATE - 2000]).max() < 1e-4
    a, b = RATE + 2000, RATE + RATE // 4 - 2000
    assert db(y[a:b]) - db(x[a:b]) == pytest.approx(-8, abs=0.5)


def test_transient_shapes_attack_and_ring_at_any_level():
    x = hit()
    first, late = slice(0, RATE // 200), slice(RATE // 5, RATE // 3)
    up = d.run(d.strip("transient", attack_db=6), x)
    assert db(up[first]) - db(x[first]) == pytest.approx(6, abs=1.5)
    assert db(up[late]) - db(x[late]) == pytest.approx(0, abs=0.5)
    ring = d.run(d.strip("transient", sustain_db=-9), x)
    assert db(ring[late]) - db(x[late]) < -5 and db(ring[first]) - db(x[first]) == pytest.approx(0, abs=0.7)
    assert np.allclose(d.run(d.strip("transient", attack_db=6), x * 0.05), up * 0.05, atol=1e-5)


def gain_of(y, x):
    return 20 * np.log10(np.maximum(np.abs(y[:, 0] / x[:, 0]), 1e-9))


def test_duck_is_at_its_depth_on_the_hit_and_back_when_it_says():
    bpm, beats = 120, 0.5                                                                # back 250 ms after the hit
    x = np.full((2 * RATE, 2), 0.5, np.float32)
    y = d.run(d.strip("duck", hits=[0.5, 1.0], bpm=bpm, depth_db=12, beats=beats, hold=0.1, attack_ms=5), x)
    g = gain_of(y, x)
    for at in (RATE // 2, RATE):
        assert g[at] == pytest.approx(-12, abs=0.5)
        assert g[at - int(0.006 * RATE)] == pytest.approx(0, abs=0.01)
        assert g[at + int(0.04 * RATE)] == pytest.approx(-12, abs=0.5)                   # still held (50 ms)
        assert g[at + int(0.25 * RATE) + 1] == pytest.approx(0, abs=0.01)
        assert g[at + int(0.22 * RATE)] < -0.2                                           # not back early
    assert np.array_equal(y[int(0.8 * RATE):int(0.99 * RATE)], x[int(0.8 * RATE):int(0.99 * RATE)])
    # no click: a smooth 5 ms fall and a smooth way back; no step in the sound and none in its slope
    assert np.abs(np.diff(y[:, 0])).max() < 0.005 and np.abs(np.diff(y[:, 0], 2)).max() < 1e-4


def test_duck_of_the_lows_only():
    x = sine(40, 2.0) + sine(4000, 2.0)
    y = d.run(d.strip("duck", hits=[1.0], depth_db=30, beats=1, hold=0.5, split_hz=200), x)
    part = slice(RATE + 100, RATE + RATE // 5)
    spec = lambda s, hz: np.abs(np.fft.rfft(s[part, 0] * np.hanning(part.stop - part.start)))           # noqa: E731
    bin_ = lambda hz: int(round(hz * (part.stop - part.start) / RATE))                                  # noqa: E731
    assert 20 * np.log10(spec(y, 40)[bin_(40)] / spec(x, 40)[bin_(40)]) < -24
    assert 20 * np.log10(spec(y, 4000)[bin_(4000)] / spec(x, 4000)[bin_(4000)]) == pytest.approx(0, abs=0.05)
    assert np.abs(y[:RATE - 400] - x[:RATE - 400]).max() < 1e-6


# ---- moves -----------------------------------------------------------------------------------------------------

def test_moves_follow_their_curve_without_clicks():
    x = sine(1000, 2.0)
    level = np.r_[np.zeros(RATE), np.full(RATE, -12.0)]                                  # a hard step
    y = d.run(d.strip("move", what="level", curve=level), x)
    assert np.array_equal(y[:RATE - 100], x[:RATE - 100]) and change_db(y, x, 0.6, 0.9) == pytest.approx(-12, abs=0.01)
    assert np.abs(np.diff(y[:, 0])).max() <= np.abs(np.diff(x[:, 0])).max() * 1.01
    open_ = d.strip("move", what="highpass", curve=np.full(100, 10.0))
    assert np.array_equal(d.run(open_, x), x)
    sweep = np.geomspace(30, 8000, 2 * RATE)
    up = d.run(d.strip("move", what="highpass", curve=sweep), x)
    assert change_db(up, x, 0.05, 0.15) == pytest.approx(0, abs=0.1) and change_db(up, x, 0.9, 1.0) < -50
    assert np.abs(np.diff(up[:, 0])).max() < 1.3 * np.abs(np.diff(x[:, 0])).max()
    low = d.run(d.strip("move", what="lowpass", curve=np.r_[np.full(RATE, 20000.0), np.full(RATE, 200.0)]), x)
    assert np.array_equal(low[:RATE - 300], x[:RATE - 300]) and change_db(low, x, 0.7, 0.9) < -40      # glides 10 ms
    assert np.abs(np.diff(low[:, 0])).max() < 1.3 * np.abs(np.diff(x[:, 0])).max()
    right = d.run(d.strip("move", what="pan", curve=np.full(2 * RATE, 1.0)), x)
    assert np.abs(right[:, 0]).max() < 1e-6 and np.allclose(right[:, 1], x[:, 1])
    wide = noise(1.0)
    assert np.allclose(*d.run(d.strip("move", what="width", curve=np.zeros(RATE)), wide).T, atol=1e-6)


@pytest.mark.parametrize("word,attack_ms,hold,rise", [("pump", 4, 0.06, "smooth"), ("soft", 40, 0.0, "smooth"),
                                                      ("gate", 4, 0.5 - 1 / 16, "fast")])
def test_duck_speaks_the_scores_words(word, attack_ms, hold, rise):
    same = {"hits": [1.0], "bpm": 120, "depth_db": 12, "beats": 0.5}
    told = d.strip("duck", curve=word, **same).curve_db(2 * RATE)
    assert np.array_equal(told, d.strip("duck", curve=rise, attack_ms=attack_ms, hold=hold, **same).curve_db(2 * RATE))
    assert told[RATE] == pytest.approx(-12) and told[RATE + RATE // 4 + 1] == 0
    assert told[RATE - int((attack_ms + 1) * RATE / 1000)] == 0 and told[RATE - int(attack_ms * RATE / 2000)] < -2
    assert d.strip("duck", curve=word, attack_ms=9, **same).set["attack_ms"] == 9              # what is written wins


def test_duck_below_ducks_only_the_lows():
    x = sine(60) + sine(5000)
    same = {"hits": [0.5], "depth_db": 20, "beats": 0.5}
    y = d.run(d.strip("duck", below=200, **same), x)
    assert np.array_equal(y, d.run(d.strip("duck", split_hz=200, **same), x))
    assert np.abs(y - x).max() > 0.1 and np.abs((y - x) - d.run(d.strip("duck", below=200, **same), sine(60)) + sine(60)).max() < 1e-4


# ---- space -----------------------------------------------------------------------------------------------------

def test_chorus_and_doubler_widen_a_mono_part():
    x = sine(440)
    for m in (d.strip("chorus", mix=0.6), d.strip("doubler", mix=0.5)):
        y = d.run(m, x)
        assert db((y[:, 0] - y[:, 1]) / 2) > -35 and abs(change_db(y, x)) < 4


def test_reverb_dies_in_its_time():
    click = np.zeros((3 * RATE, 2), np.float32)
    click[0] = 1
    m = d.strip("reverb", space="hall", decay_s=1.5, predelay_ms=20, low_hz=20, high_hz=18000)
    y = d.run(m, click)
    assert np.abs(y[:int(0.019 * RATE)]).max() < 1e-6 and m.tail_s == pytest.approx(1.52, abs=0.01)
    level = lambda t: db(y[int(t * RATE):int((t + 0.1) * RATE)])                                        # noqa: E731
    assert (level(0.2) - level(0.9)) / 0.7 * 1.5 == pytest.approx(60, abs=6)            # dB per decay time


def test_echo_repeats_on_the_beat():
    click = np.zeros((2 * RATE, 2), np.float32)
    click[100] = 1
    y = d.run(d.strip("echo", bpm=120, beats=0.5, feedback=0.5, low_hz=0, high_hz=0, pingpong=True), click)
    step = RATE // 4
    assert [int(np.abs(y[100 + k * step - 50:100 + k * step + 50]).max(axis=1).argmax()) for k in (1, 2, 3)] == [50] * 3
    one, two = y[100 + step], y[100 + 2 * step]
    assert abs(one[0]) > 10 * abs(one[1]) and abs(two[1]) > 10 * abs(two[0])
    assert abs(two[1]) == pytest.approx(0.5 * abs(one[0]), rel=0.01)


def test_echo_gets_out_of_the_way():
    x = np.zeros((3 * RATE, 2), np.float32)
    x[:RATE] = noise(1.0)
    plain = d.run(d.strip("echo", bpm=120, beats=0.5), x)
    ducked = d.run(d.strip("echo", bpm=120, beats=0.5, duck_db=12), x)
    busy, gap = slice(RATE // 2, RATE), slice(int(1.3 * RATE), int(1.9 * RATE))
    assert db(ducked[busy]) - db(plain[busy]) == pytest.approx(-12, abs=1)
    assert db(ducked[gap]) - db(plain[gap]) > -3


# ---- the desk's repair tools, each on a made fault (DJAI-713) ----------------------------------------------------

def band_db(x, lo, hi, a=0, b=None):
    m = x[a:b].mean(axis=1).astype(np.float64)
    spec = np.abs(np.fft.rfft(m)) ** 2
    f = np.fft.rfftfreq(len(m), 1 / RATE)
    return 10 * np.log10(spec[(f >= lo) & (f < hi)].sum() / len(m) + 1e-20)


def test_gate_takes_the_noise_between_the_notes_and_leaves_the_notes():
    x = noise(4.0, 0.0004)                                          # the fault: noise under everything
    for k in range(4):
        x[k * RATE:k * RATE + RATE // 4] += sine(440, 0.25, 0.4)
    y = d.run(d.strip("gate", ratio=8, range_db=30, threshold_db=-30), x)
    gap = slice(int(0.7 * RATE), int(0.95 * RATE))
    assert db(y[gap]) - db(x[gap]) == pytest.approx(-30, abs=0.5)
    for k in range(4):                                              # from the first sample on, and the held tail
        note = slice(k * RATE, k * RATE + RATE // 4 + RATE // 50)
        assert np.abs(y[note] - x[note]).max() < 1e-3


def test_resonance_names_the_ringing_band_and_lowers_it_only_while_it_rings():
    from scipy.signal import iirpeak, lfilter
    clean = noise(4.0, 0.05, 7)
    num, den = iirpeak(2700, 25, fs=RATE)
    ring = lfilter(num, den, clean, axis=0).astype(np.float32) * 12
    ring[3 * RATE:] = 0                                             # it rings for three seconds of four
    x = clean + ring
    found = d.resonances(x)
    assert found and found[0]["hz"] == pytest.approx(2700, abs=30) and found[0]["over_db"] > 12
    assert d.resonances(clean) == [] and np.array_equal(d.run(d.strip("resonance", depth_db=12), clean), clean)
    m = d.strip("resonance", depth_db=12, threshold_db=9)
    y = d.run(m, x)
    assert band_db(y, 2650, 2750, RATE, 2 * RATE) - band_db(x, 2650, 2750, RATE, 2 * RATE) < -8
    for lo, hi in ((200, 1500), (5000, 12000)):
        assert band_db(y, lo, hi) - band_db(x, lo, hi) == pytest.approx(0, abs=0.2)
    after = slice(int(3.3 * RATE), 4 * RATE)
    assert db(y[after] - x[after]) < db(x[after]) - 30                # nothing rings there: nothing is taken
    assert m.report["bands"][0]["max_cut_db"] >= 8


def test_mid_side_and_width_by_band():
    mid = sine(60, 2.0, 0.3) + noise(2.0, 0.03, 1).mean(axis=1, keepdims=True)
    wide = np.stack((sine(80, 2.0, 0.2)[:, 0] + sine(1000, 2.0, 0.2)[:, 0] + sine(9000, 2.0, 0.1)[:, 0], ) * 2, axis=1)
    wide[:, 1] *= -1                                                # a wide bass and a harsh side
    x = (mid + wide).astype(np.float32)
    y = d.run(d.strip("midside", width_low=0, width_high=1.6, side_bands=[[1000, -6, 1]]), x)
    side = lambda s, hz: 20 * np.log10(np.abs(np.fft.rfft((s[:RATE, 0] - s[:RATE, 1]) / 2))[hz] + 1e-9)        # noqa: E731
    assert side(y, 80) - side(x, 80) < -30 and side(y, 1000) - side(x, 1000) == pytest.approx(-6, abs=0.4)
    assert side(y, 9000) - side(x, 9000) == pytest.approx(20 * np.log10(1.6), abs=0.3)
    assert np.allclose(y.mean(axis=1), x.mean(axis=1), atol=1e-6)                                        # the middle is untouched
    out = d.run(d.strip("master", width_low=0, lufs=-16), x)
    assert side(out, 80) - side(out, 1000) < -30                                      # the master takes the same settings


def test_the_singer_makes_room_in_the_music_only_while_singing():
    music = noise(4.0, 0.1, 5)
    voice = np.zeros_like(music)
    voice[RATE:2 * RATE] = sine(2000, 1.0, 0.4)
    y = d.run(d.strip("dynamic_eq", **d.clear("voice_over_music"), key=voice), music)
    sung = (int(1.2 * RATE), int(1.9 * RATE))
    cut = band_db(y, 1200, 3500, *sung) - band_db(music, 1200, 3500, *sung)
    assert -3.0 < cut < -2.0
    assert band_db(y, 60, 500, *sung) - band_db(music, 60, 500, *sung) == pytest.approx(0, abs=0.1)
    alone = slice(int(3.5 * RATE), 4 * RATE)                           # after the release of 200 ms
    assert np.abs(y[alone] - music[alone]).max() < 1e-4 and np.abs(y[:RATE - 1000] - music[:RATE - 1000]).max() < 1e-4


def test_a_score_can_name_the_track_that_is_listened_to():
    said = [{"kind": "dynamic_eq", "shape": "band", "hz": 1000, "top_hz": 4000, "range_db": 3, "key": "voice"}]
    assert "name of a track" in d.problems(said)[0] and d.problems(said, ["voice", "pad"]) == []
    assert d.problems(said, ["pad"]) and d.problems([{"kind": "eq", "key": "voice"}], ["voice"])
    music, voice = noise(1.0), sine(2000, 1.0, 0.4)
    by_name = d.run(d.chain_of(said, {"voice": voice}), music)
    assert np.array_equal(by_name, d.run(d.strip("dynamic_eq", **d.keyed(said, {"voice": voice})[0][1]), music))
    assert not np.array_equal(by_name, music)
    with pytest.raises(ValueError, match="name of a track"):
        d.chain_of(said)


def test_a_bus_loses_its_lows_through_a_build_without_steps():
    beat = song(8.0)
    curve = np.geomspace(35, 600, len(beat))
    y = d.run(d.strip("move", what="highpass", curve=curve), beat)
    quarter = len(beat) // 4
    lows = [band_db(y, 30, 120, k * quarter, (k + 1) * quarter) - band_db(beat, 30, 120, k * quarter, (k + 1) * quarter) for k in range(4)]
    assert all(b < a - 5 for a, b in zip(lows, lows[1:])) and lows[-1] < -30
    assert np.abs(np.diff(y[:, 0])).max() < 1.2 * np.abs(np.diff(beat[:, 0])).max()


def test_the_parallel_bus_brings_up_the_body_of_the_drums():
    t = np.arange(RATE // 2) / RATE
    one = (0.8 * np.exp(-t / 0.004) + 0.03 * np.exp(-t / 0.3)) * np.sin(2 * np.pi * 200 * t)    # all click, no body
    x = np.repeat(np.tile(one, 8)[:, None], 2, axis=1).astype(np.float32)
    y = d.run(d.bus("drums.parallel"), x)
    body = np.concatenate([np.arange(k * len(one) + RATE // 20, k * len(one) + RATE // 4) for k in range(2, 8)])
    assert db(y[body]) - db(x[body]) > 2.0
    assert 0 <= 20 * np.log10(np.abs(y).max() / np.abs(x).max()) < 4.0                          # the hits lose nothing


def test_the_masters_two_depths():
    x = song(8.0)
    crest = lambda y: 20 * np.log10(np.abs(y).max()) - db(y)                                   # noqa: E731
    deep = d.run(d.strip("master", lufs=-10, clip_db=6, max_limit_db=12, **NO_RULE), x)
    shallow = d.run(d.strip("master", lufs=-10, clip_db=0, max_limit_db=12, **NO_RULE), x)
    assert not np.array_equal(deep, shallow) and crest(deep) < crest(shallow) + 0.1
    held = d.strip("master", lufs=-6, clip_db=0, max_limit_db=2, **NO_RULE)
    d.run(held, x)
    assert held.report["max_limiting_db"] <= 2.05 and not held.report["reached"]


# ---- the finish (DJAI-694 to DJAI-696) ---------------------------------------------------------------------------

def cents_off(y, hz):
    """(average, 95 % of the time within) of the pitch against ``hz``, by demodulation: noise beside the tone is ignored."""
    t = np.arange(len(y)) / RATE
    z = y[:, 0].astype(np.float64) * np.exp(-2j * np.pi * hz * t)
    low = butter(4, 40, "low", fs=RATE, output="sos")
    z = sosfiltfilt(low, z.real) + 1j * sosfiltfilt(low, z.imag)
    off = 1200 * np.log2(1 + np.diff(np.unwrap(np.angle(z)))[RATE // 2:-RATE // 2] * RATE / (2 * np.pi) / hz)
    return off.mean(), np.percentile(np.abs(off), 95)


def test_colour_stays_in_tune_keeps_its_level_and_does_not_pump():
    x = sine(440, 6.0, 0.3)
    m = d.strip("colour", amount=1, noise=0.3, wobble=0.5, drive=0.5, crush=0.3, space=0.3, bpm=125)
    y = d.run(m, x)
    mean, most = cents_off(y, 440)
    assert abs(mean) < 0.5 and 3 < most < 8
    assert db(y) - db(x) == pytest.approx(0, abs=0.2)
    steps = [db(y[a:a + RATE // 10]) - db(x[a:a + RATE // 10]) for a in range(RATE, 5 * RATE, RATE // 10)]
    assert max(steps) - min(steps) < 1.0
    assert abs(cents_off(d.run(d.strip("colour", amount=1, wobble=1), x), 440)[0]) < 5


def test_colours_noise_follows_the_sound_and_its_dropouts_are_asked_for():
    x = np.zeros((4 * RATE, 2), np.float32)
    x[:2 * RATE] = sine(440, 2.0, 0.3)
    y = d.run(d.strip("colour", amount=1, noise=1, wobble=0, drive=0, space=0), x)
    assert db(y[int(0.5 * RATE):RATE] - x[int(0.5 * RATE):RATE]) > db(x[:RATE]) - 45       # there, under the sound
    assert db(y[int(3.5 * RATE):]) < -100                                                  # and gone with it
    worn = d.run(d.strip("colour", amount=1, noise=0, wobble=0, drive=0, space=0, dropout=1), sine(440, 8.0, 0.3))
    levels = [db(worn[a:a + RATE // 50]) for a in range(0, 7 * RATE, RATE // 50)]
    assert max(levels) - min(levels) > 8


def test_widen_is_as_wide_as_asked_and_gone_in_mono():
    x = noise(3.0, 0.1, 9).mean(axis=1, keepdims=True).repeat(2, axis=1).astype(np.float32)
    high = butter(4, 1000, "high", fs=RATE, output="sos")
    for side_db in (-2.0, -8.0):
        y = d.run(d.strip("widen", side_db=side_db), x)
        mid, side = (y[:, 0] + y[:, 1]) / 2, (y[:, 0] - y[:, 1]) / 2
        assert db(sosfilt(high, side)) - db(sosfilt(high, mid)) == pytest.approx(side_db, abs=0.2)
        assert np.abs(mid - x[:, 0]).max() < 1e-6
    wide = noise(1.0, 0.1, 9)                                                   # two channels that share nothing
    assert np.array_equal(d.run(d.strip("widen", side_db=-3), wide), wide)
    half = d.run(d.strip("widen", side_db=-6), x)
    again = d.run(d.strip("widen", side_db=-2), half)                            # only what is missing is added
    mid, side = (again[:, 0] + again[:, 1]) / 2, (again[:, 0] - again[:, 1]) / 2
    assert db(sosfilt(high, side)) - db(sosfilt(high, mid)) == pytest.approx(-2, abs=0.3)


def test_every_element_has_a_finish_a_score_can_write():
    x = noise(0.6) + hit(0.4, 0.6)
    for element in d.ELEMENTS:
        steps = d.finish(element, 124)
        assert d.problems(steps) == [], element
        assert np.isfinite(d.run(d.chain_of(steps), x)).all()
    with pytest.raises(ValueError, match="oriental_lead"):
        d.finish("cowbell")


# ---- the master ------------------------------------------------------------------------------------------------

NO_RULE = {"keep_db": 18, "least_crest_db": 0}


def attack_and_crest(x, mix):
    """The median attack of the hits of ``mix`` as they are in ``x``, and the peak over average of ``x``."""
    from djai.lean.mastering import _env_1ms, attack_crest_db, find_onsets
    hits_ = find_onsets(_env_1ms((mix / np.abs(mix).max()).astype(np.float32), RATE))
    assert len(hits_) >= 10
    return float(np.median(attack_crest_db(_env_1ms(x.astype(np.float32), RATE), hits_))), 20 * np.log10(np.abs(x).max()) - db(x)


@pytest.mark.parametrize("asked,clip", [(-8.0, 0.0), (-6.0, 6.0)])
def test_loudness_gives_way_not_the_hits(asked, clip):
    x = song(12.0) * 0.5
    m = d.master("club", lufs=asked, clip_db=clip, max_limit_db=18)                     # whatever depth is asked
    y = d.run(m, x)
    before, after = attack_and_crest(x, x), attack_and_crest(y, x)
    assert before[0] - after[0] <= 1.15 and after[1] >= min(9.0, before[1] - 1.0) - 0.4
    assert m.report["held_by_the_hits"] and not m.report["reached"] and "Loudness gives way" in m.report["said"]
    assert m.report["attack_lost_db"] <= 1.05 and true_peak_dbtp(y)[0] <= d.CEILING_DBTP
    loud = d.master("club", lufs=asked, clip_db=clip, max_limit_db=18, **NO_RULE)
    z = d.run(loud, x)
    unheld = attack_and_crest(z, x)                                                     # and what the rule kept back
    assert loud.report["lufs"] > m.report["lufs"] + 1.0 and before[0] - unheld[0] > 1.05 and unheld[1] < 9.0
    assert m.report["hits_judged"] >= 8                                  # a short part is judged on all its hits
    forced = d.master("club", lufs=asked, fixed_gain_db=30, max_limit_db=18)            # a gain set from outside, too
    v = d.run(forced, x)
    assert forced.report["held_by_the_hits"] and forced.report["gain_held_db"] > 10
    assert "under what was set" in forced.report["said"] and before[0] - attack_and_crest(v, x)[0] <= 1.15
    easy = d.master("club", lufs=-20)                                                   # nothing to hold back
    d.run(easy, x)
    assert easy.report["reached"] and not easy.report["held_by_the_hits"]


def test_a_long_part_is_judged_on_its_loud_stretches_and_holds_there():
    x = np.tile(song(12.0), (5, 1)) * 0.25
    x[len(x) // 2:] *= 2                                                # the loud half is where it is judged
    m = d.master("club", lufs=-6, max_limit_db=18)
    y = d.run(m, x)
    half = slice(len(x) // 2, None)
    before, after = attack_and_crest(x[half], x[half]), attack_and_crest(y[half], x[half])
    assert m.report["held_by_the_hits"] and 8 <= m.report["hits_judged"] < 80
    assert before[0] - after[0] <= 1.2 and after[1] >= 8.9


def test_many_quiet_hits_do_not_hide_what_the_loud_ones_lose():
    def drum(amp, body):                                                # a 3 ms spike on a body: what a limiter cuts
        t = np.arange(RATE // 10) / RATE
        v = body * np.sin(2 * np.pi * 180 * t)
        v[:132] += amp * np.sin(2 * np.pi * 900 * t[:132])
        return np.repeat(v[:, None], 2, axis=1).astype(np.float32)

    x = noise(12.0, 0.003, 3) + sine(55, 12.0, 0.01)
    loud = []
    for k in range(94):                                                 # a hit each eighth; one in four is a kick's size
        a = k * RATE // 8 + 2000
        x[a:a + RATE // 10] += drum(0.9, 0.15) if k % 4 == 0 else drum(0.12, 0.02)
        if k % 4 == 0:
            loud.append(a // round(RATE / 1000))                       # its 1 ms bin, as the meter counts them
    m = d.master("club", lufs=-6, max_limit_db=18, least_crest_db=0)
    y = d.run(m, x)
    from djai.lean.mastering import _env_1ms, attack_crest_db
    before, after = (attack_crest_db(_env_1ms((v / np.abs(x).max()).astype(np.float32), RATE), np.array(loud)) for v in (x, y))
    assert m.report["held_by_the_hits"] and float(np.median(before - after)) <= 1.3


def test_every_device_says_in_one_sentence_what_it_did():
    x = song(2.0)
    idle = d.strip("eq")
    d.run(idle, x)
    assert idle.said().startswith("eq changed nothing")
    squeeze = d.strip("compressor", ratio=4, threshold_db=-18)
    d.run(squeeze, x)
    assert "ratio 4" in squeeze.said() and "took up to" in squeeze.said() and "\n" not in squeeze.said()
    row = d.chain_of([{"kind": "eq"}, {"kind": "compressor", "ratio": 4, "threshold_db": -18}])
    d.run(row, x)
    assert row.said() == row.set["steps"][1].said() and "object at" not in row.said()
    master = d.master("club", lufs=-6)
    d.run(master, x)
    assert master.said() == "master: " + master.report["said"]
    for kind in d.KINDS:
        if kind not in ("move", "chain", "parallel"):
            one = d.strip(kind)
            d.run(one, x)
            assert one.said().startswith(one.kind), kind


def test_a_clip_goes_no_deeper_than_its_hits_bear():
    x = noise(12.0, 0.003, 3) + sine(55, 12.0, 0.01)
    loud = []
    for k in range(48):                                                 # a hit each quarter second: a spike on a body
        a = k * RATE // 4 + 2000
        t = np.arange(RATE // 10) / RATE
        v = 0.15 * np.sin(2 * np.pi * 180 * t)
        v[:132] += 0.8 * np.sin(2 * np.pi * 900 * t[:132])
        x[a:a + len(t)] += v[:, None]
        loud.append(a // round(RATE / 1000))
    from djai.lean.mastering import _env_1ms, attack_crest_db
    attack = lambda v: float(np.median(attack_crest_db(_env_1ms(v.astype(np.float32), RATE), np.array(loud))))
    wish = {"relative": True, "ceiling_db": -8, "knee_db": 4}           # what the club example wishes of its drum bus
    ruled, forced = d.strip("clip", **wish), d.strip("clip", keep_db=18, **wish)
    y, z = d.run(ruled, x), d.run(forced, x)
    assert attack(x) - attack(z) > 4 and 0.3 < attack(x) - attack(y) <= 1.1          # cut, but no deeper than borne
    assert -8 < ruled.report["ceiling_db"] < 1 and "not the -8.0 asked" in ruled.said()
    held = sine(220, 4.0, 0.5)                                          # no hits to speak of: cut as written
    assert np.array_equal(d.run(d.strip("clip", **wish), held), d.run(d.strip("clip", keep_db=18, **wish), held))


def test_the_master_judges_the_kick_and_snare_it_is_told_of():
    def drum(amp, body, seconds):
        t = np.arange(int(seconds * RATE)) / RATE
        v = body * np.sin(2 * np.pi * 180 * t)
        v[:132] += amp * np.sin(2 * np.pi * 900 * t[:132])
        return np.repeat(v[:, None], 2, axis=1).astype(np.float32)

    x = noise(12.0, 0.003, 3) + sine(55, 12.0, 0.01)
    named = []
    for k in range(94):                                 # a loud hat on most eighths: they outvote the kicks
        a = k * RATE // 8 + 2000
        if k % 8 == 0:
            x[a:a + RATE // 10] += drum(0.5, 0.25, 0.1)                     # the kick: less spike, more body
            named.append(a)
        else:
            x[a:a + RATE // 10] += drum(0.75, 0.02, 0.1)
    from djai.lean.mastering import _env_1ms, attack_crest_db
    bins = np.array(named) // round(RATE / 1000)
    attack = lambda v: attack_crest_db(_env_1ms((v / np.abs(x).max()).astype(np.float32), RATE), bins)
    told = d.master("club", lufs=-6, max_limit_db=18, least_crest_db=0, hits=named)
    y = d.run(told, x)
    assert float(np.median(attack(x) - attack(y))) <= 1.1 and told.report["hits_judged"] == len(named)
    with pytest.raises(ValueError):
        d.master("club", hits=[-1])


def test_no_master_preset_carries_a_clip_depth():
    assert all(d.master(style).set["clip_db"] == 0 and d.master(style).set["keep_db"] == 1 for style in d.STYLES)


def test_no_drum_chain_clips():
    from djai.lean.producer.devices_presets import chain_for
    for style in d.STYLES:
        for role in ("kick", "snare", "hats", "percussion"):
            assert not any(kind == "clip" for kind, _ in chain_for(role, style)), (style, role)
    for element in ("kick", "clap", "hats", "hand_percussion"):
        assert not any(step["kind"] == "clip" for step in d.finish(element, 124)), element
    assert "clip" not in str(d.bus("drums.parallel").set["steps"][0].set) and len(d.bus("drums.parallel").set["steps"]) == 1


def song(seconds=12.0):
    x = noise(seconds, 0.03, 3) + sine(55, seconds, 0.2)
    for k in range(int(seconds * 2)):
        x[k * RATE // 2:k * RATE // 2 + RATE // 4] += hit(0.5, 0.25)
    return x


@pytest.mark.parametrize("lufs", [-14.0, -9.0])
def test_master_reaches_its_loudness_under_the_ceiling(lufs):
    pyloudnorm = pytest.importorskip("pyloudnorm")
    m = d.master("club", lufs=lufs, **NO_RULE)                      # the loudness machinery on its own
    y = d.run(m, song())
    assert pyloudnorm.Meter(RATE).integrated_loudness(y.astype(np.float64)) == pytest.approx(lufs, abs=0.3)
    assert true_peak_dbtp(y)[0] <= d.CEILING_DBTP and m.report["reached"]


def test_master_says_when_it_cannot():
    x = noise(8.0, 0.002)
    for k in range(16):
        x[k * RATE // 2:k * RATE // 2 + 40] += 0.9                   # nothing but clicks is loud
    m = d.strip("master", lufs=-8, max_limit_db=3, **NO_RULE)
    y = d.run(m, x)
    assert not m.report["reached"] and m.report["max_limiting_db"] == pytest.approx(3, abs=0.1)
    assert "cannot" not in m.report["said"] and "limiter is at its 3 dB" in m.report["said"]
    assert true_peak_dbtp(y)[0] <= d.CEILING_DBTP


def test_returns_and_the_daw_mixer():
    from djai.lean.daw import ArraySource, Arrangement, AudioClip, Master, TempoMap, render
    x = noise(1.0)
    for name in ("room", "hall", "echo"):
        wet = d.run(d.returns(name, 124), x, tail_s=1.0)
        assert len(wet) == 2 * RATE and db(wet[RATE:RATE + RATE // 2]) > -60
    # as an insert of the daw, in one chunk, the same sound as called by hand
    arr = Arrangement(TempoMap.constant(120), length=RATE)
    arr.master = Master(limiter=None)
    arr.track("t", inserts=[d.strip("eq", highpass=500)]).add(AudioClip(ArraySource(x), 0))
    out = render(arr, chunk=RATE, envelopes=False).audio
    assert np.allclose(out, d.run(d.strip("eq", highpass=500), x), atol=1e-6)


def test_silence_and_a_few_frames_do_no_harm():
    busy = {"compressor": {"ratio": 4}, "dynamic_eq": {"range_db": 6}, "deesser": {"range_db": 6},
            "transient": {"attack_db": 6}, "clip": {"relative": True, "ceiling_db": -3}, "saturation": {"drive_db": 9},
            "width": {"mono_below": 120}, "duck": {"hits": [0.0], "depth_db": 9, "split_hz": 150}, "chorus": {"mix": 0.5},
            "doubler": {"mix": 0.5}, "reverb": {}, "echo": {"duck_db": 6}, "master": {"lufs": -9}, "eq": {"highpass": 100},
            "move": {"what": "highpass", "curve": [100.0]}}
    for x in (np.zeros((RATE, 2), np.float32), noise(1.0)[:7]):
        for kind, settings in busy.items():
            y = d.run(d.strip(kind, **settings), x)
            assert y.shape == x.shape and np.isfinite(y).all(), kind
            assert x.any() or not y.any(), kind


def test_one_stray_spike_does_not_use_up_the_master():
    x = song(8.0) * 0.5
    spiky = x.copy()
    spiky[RATE:RATE + 3] = 0.99                                     # three samples, far over everything else
    plain, with_spike = (d.master("house", lufs=-9, clip_db=2, **NO_RULE) for _ in range(2))      # a score may wish a depth
    d.run(plain, x)
    y = d.run(with_spike, spiky)
    assert with_spike.report["reached"] and plain.report["reached"]
    assert with_spike.report["lufs"] == pytest.approx(plain.report["lufs"], abs=0.2) and true_peak_dbtp(y)[0] <= d.CEILING_DBTP


def test_the_meter_of_the_master_is_the_limiters():
    from djai.lean.producer.devices_master import _true_peak
    x = noise(2.0, 0.2) + sine(9000, 2.0, 0.5)
    assert _true_peak(x, chunk=1000) == pytest.approx(true_peak_dbtp(x)[0], abs=1e-6)


def test_master_without_a_target_only_holds_the_ceiling():
    quiet = sine(220, 2.0, 0.3)
    assert np.array_equal(d.run(d.strip("master"), quiet), quiet)
    hot = sine(11000, 2.0, 1.2)
    assert true_peak_dbtp(d.run(d.strip("master", ceiling_db=-1.5), hot))[0] <= -1.5


# ---- grooves ---------------------------------------------------------------------------------------------------

def test_a_tracks_groove_moves_its_places():
    places = [(0, 0), (0, 1), (1, 15), (2, 4.5)]
    swing = d.grooves()["swing.medium"]
    assert d.grooved(places, swing, 0) == places
    assert d.grooved(places, swing, 0.5) == [(0, 0), (0, 1.08), (1, 15.08), (2, 4.5)]
    drummer = (-0.2,) + (0.0,) * 14 + (1.5,)                          # early on the one, very late on the last
    assert d.grooved([(0, 0), (1, 0), (1, 15)], drummer) == [(-1, 15.8), (0, 15.8), (2, 0.5)]
    assert d.grooved(places, ()) == places
    behind = d.grooves()["claps.behind"]                              # 14 ms is 0.112 of a sixteenth at 120
    assert d.grooved([(0, 4)], behind, 1, bpm=120)[0][1] == pytest.approx(4.112)
    for bad in (lambda: d.grooved(places, behind), lambda: d.grooved(places, swing, 2), lambda: d.grooved(places, (0.1,))):
        with pytest.raises(ValueError):
            bad()

def test_grooves():
    g = d.grooves()
    assert all(len(t.late) == len(t.ms) == len(t.velocity) == 16 and t.source and t.words for t in g.values())
    assert all(g["straight"].shift(s, 123) == 0 and g["straight"].swung(s, 0.8) == 0.8 for s in range(16))
    assert g["swing.medium"].shift(1, 120) == pytest.approx(0.16 * 0.125) and g["swing.medium"].shift(2, 120) == 0
    assert g["swing.light"].shift(5, 100) < g["swing.heavy"].shift(5, 100)
    assert g["claps.behind"].shift(4, 90) == g["claps.behind"].shift(4, 150) == pytest.approx(0.014)
    assert g["afro.lilt"].shift(3, 120) < 0 and g["dembow.layback"].shift(3, 95) > 0
    assert all(abs(t.shift(s, 60)) < 0.125 for t in g.values() for s in range(16))       # never past half a sixteenth
