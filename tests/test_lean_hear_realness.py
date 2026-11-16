"""Realness: the four added readings (room tail, noise texture, pitch wobble, codec traces) and the fitted score.

Synthetic audio only. The "recording proxy" is a made-up stand-in (wobbling played notes, a noisy room tail, drifting
timing, wide stereo); it is not a real recording and the tests say nothing about real ones: the held-out figures are in
``realness_weights.json``.
"""
import json

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

from djai.lean.hear import realness, texture
from djai.lean.hear.audio import Clip, load_clip

SR = 44100


def clip_of(x, sr=SR):
    return load_clip(np.asarray(x, np.float32), sr)


def tone(freq, sec, vib_cents=0.0, vib_hz=5.0, sr=SR):
    t = np.arange(int(sec * sr)) / sr
    f = freq * 2 ** (vib_cents * np.sin(2 * np.pi * vib_hz * t) / 1200)
    return np.sin(2 * np.pi * np.cumsum(f) / sr)


def code_made(sec=12.0, bpm=124.0, seed=0):
    """A grid-locked loop: identical-ish stereo, clean saw chord stabs, kicks exactly on the beat, constant level."""
    rng = np.random.default_rng(seed)
    n = int(sec * SR)
    beat = int(60 / bpm * SR)
    x = np.zeros(n)
    for b in range(0, n - beat, beat):
        k = np.arange(int(0.18 * SR)) / SR
        x[b:b + len(k)] += 0.7 * np.sin(2 * np.pi * (50 + 90 * np.exp(-k * 30)) * k) * np.exp(-k * 14)
    hat = sosfilt(butter(4, 7000, "highpass", fs=SR, output="sos"), rng.standard_normal(int(0.05 * SR)))
    for b in range(beat // 2, n - len(hat), beat):
        x[b:b + len(hat)] += 0.6 * hat * np.exp(-np.arange(len(hat)) / SR * 70)
    saw = np.zeros(n)
    t = np.arange(n) / SR
    for f in (440.0, 554.4, 659.3, 880.0):
        saw += 0.12 * (2 * ((t * f) % 1.0) - 1)
    x += saw * 0.8
    step = beat // 4
    for i, a in enumerate(range(0, n - step, step)):
        f = (440.0, 523.3, 659.3, 784.0)[(i * 3) % 4]
        k = np.arange(step) / SR
        x[a:a + step] += 0.3 * np.sin(2 * np.pi * f * k) * np.exp(-k * 12)
    side = 0.01 * rng.standard_normal(n)
    return np.stack([x + side, x - side], axis=1)


def recording_proxy(sec=12.0, seed=1):
    """Played notes with drifting pitch and level, a noisy decaying room, uneven timing, wide stereo, a tilted floor."""
    rng = np.random.default_rng(seed)
    n = int(sec * SR)
    dry = np.zeros(n)
    t = 0.0
    while t < sec - 1.0:
        f = 110 * 2 ** (rng.integers(0, 12) / 12)
        note = tone(f, 0.9, vib_cents=rng.uniform(8, 25), vib_hz=rng.uniform(4, 6.5))
        note += 0.4 * tone(2 * f, 0.9, vib_cents=rng.uniform(8, 25), vib_hz=rng.uniform(4, 6.5))
        env = np.exp(-np.arange(len(note)) / SR * rng.uniform(1.5, 4.0)) * rng.uniform(0.2, 0.8)
        a = int(t * SR)
        dry[a:a + len(note)] += note * env
        t += rng.uniform(0.38, 0.62)
    out = []
    for _ in range(2):
        ir = rng.standard_normal(int(0.6 * SR)) * np.exp(-np.arange(int(0.6 * SR)) / SR * 7.0)
        ir[0] = 1.0
        wet = fftconvolve(dry, ir * 0.05)[:n]
        pink = sosfilt(butter(2, 2000, fs=SR, output="sos"), rng.standard_normal(n)) * 0.01
        out.append(0.5 * dry + wet + pink + 0.002 * rng.standard_normal(n))
    return np.stack(out, axis=1).astype(np.float32)


# ------------------------------------------------------------------------------------------------ the new readings
def test_pitch_wobble_separates_a_steady_oscillator_from_a_wobbling_note():
    steady = np.concatenate([tone(220, 1.2), tone(330, 1.2), tone(247, 1.2), tone(392, 1.2)])
    wobbly = np.concatenate([tone(f, 1.2, vib_cents=20.0) for f in (220, 330, 247, 392)])
    a = texture.pitch_wobble(clip_of(steady))["wobble_cents"]
    b = texture.pitch_wobble(clip_of(wobbly))["wobble_cents"]
    assert a is not None and b is not None
    assert a < 1.5 and b > 5.0 and b > 4 * a


def test_pitch_wobble_is_none_without_held_tones():
    rng = np.random.default_rng(0)
    assert texture.pitch_wobble(clip_of(rng.standard_normal(SR * 4) * 0.1))["wobble_cents"] is None


def _hits(tail_tau, gap=1.0, n=6, sr=SR):
    x = np.zeros(int(sr * gap * (n + 1)))
    rng = np.random.default_rng(3)
    for i in range(n):
        a = int(sr * gap * (i + 0.5))
        k = int(sr * 0.9)
        x[a:a + k] += rng.standard_normal(k) * np.exp(-np.arange(k) / sr / tail_tau)
    return x * 0.3


def test_room_tail_reads_a_gated_hit_and_a_long_tail_differently():
    gated = texture.reverb_tail(clip_of(_hits(0.02)))
    roomy = texture.reverb_tail(clip_of(_hits(0.25)))
    assert gated["n"] >= 3 and roomy["n"] >= 3
    assert gated["tail_db"] < -30 and gated["gated_share"] == 1.0
    assert roomy["tail_db"] > gated["tail_db"] + 15 and roomy["gated_share"] == 0.0


def test_room_tail_has_nothing_to_read_in_a_steady_tone():
    assert texture.reverb_tail(clip_of(tone(220, 8.0)))["tail_db"] is None


def test_noise_texture_reads_tilt_and_reports_a_floor():
    rng = np.random.default_rng(2)
    white = rng.standard_normal(SR * 6) * 0.01
    pink = sosfilt(butter(2, 1500, fs=SR, output="sos"), white) * 3
    w, p = texture.noise_texture(clip_of(white)), texture.noise_texture(clip_of(pink))
    assert abs(w["slope_db_oct"]) < 1.5 and p["slope_db_oct"] < w["slope_db_oct"] - 3
    assert abs(w["kurtosis"]) < 1.0 and w["floor_dbfs"] < -30


def test_codec_traces_find_a_lowpass_cliff_and_the_16_bit_grid():
    rng = np.random.default_rng(4)
    white = rng.standard_normal(SR * 6) * 0.1
    spec = np.fft.rfft(white)
    spec[np.fft.rfftfreq(len(white), 1 / SR) > 16000] = 0          # a brick wall, as lossy encoders leave
    cut = np.fft.irfft(spec, len(white))
    assert 14500 <= texture.codec_traces(clip_of(cut))["cutoff_hz"] <= 17000
    assert texture.codec_traces(clip_of(white))["cutoff_hz"] is None
    q = np.round(white * 32768) / 32768
    assert texture.codec_traces(clip_of(q))["grid_16bit"] > 0.99
    assert texture.codec_traces(clip_of(white))["grid_16bit"] < 0.1


# -------------------------------------------------------------------------------------------------- the fitted score
def test_weights_file_is_labelled_and_states_its_limits():
    w = realness.weights()
    assert "HEURISTIC" in w["label"] and "not probabilit" in w["label"]
    assert "ONE synthesiser" in w["limits"] and w["heldout"]["sources"] >= 20
    h = w["heldout"]["by_variant"]
    assert all({"tp", "fn", "tn", "fp"} <= set(v) for v in h.values())
    assert [f["name"] for f in w["features"]] and all(f["sd"] > 0 for f in w["features"])
    json.dumps(w)


def test_a_clearly_code_made_loop_reads_as_code_made():
    r = realness.realness(code_made(), rate=SR)
    assert r["verdict"] == "reads as code-made", r["summary"]
    assert "probability" not in r and "not a probability" in r["summary"]


def test_a_noisy_room_like_recording_proxy_reads_as_recorded():
    r = realness.realness(recording_proxy(), rate=SR)
    assert r["verdict"] == "reads as recorded", (r["summary"], [(i["name"], i["value"], i["vote"]) for i in r["indicators"]])
    assert r["synthetic_likeness"] <= realness.RECORDED_AT


def test_the_proxy_scores_far_below_the_loop():
    a = realness.realness(code_made(), rate=SR)["synthetic_likeness"]
    b = realness.realness(recording_proxy(), rate=SR)["synthetic_likeness"]
    assert a - b > 0.5


def test_descriptive_indicators_do_not_move_the_index():
    r = realness.realness(recording_proxy(), rate=SR)
    desc = [i for i in r["indicators"] if i["weight"] == 0]
    assert {"codec_traces"} <= {i["name"] for i in desc}
    assert all(i["fitted"] is False for i in desc)


def test_a_stereo_clip_without_features_still_scores_by_imputing_the_average():
    f = realness.raw_features(Clip(np.zeros((SR * 2, 2), np.float32) + 1e-3))
    z, inds = realness.score_features({k: None for k in f})
    assert np.isfinite(z) and all(i["vote"] in (None, 0.0) for i in inds if i["fitted"])
