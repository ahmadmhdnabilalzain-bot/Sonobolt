"""The keyed output mark: reads back through the edits a delivered mix meets, and reads absent where it should.

Signals are synthetic (chords, kick, hats, noise floor), made here; nothing real, nothing downloaded. They say the code does what its
docstring claims, not that a real mix is safe from audible change: that needs ears (DJAI-089).
"""
from __future__ import annotations

import shutil
import subprocess

import numpy as np
import pytest
import soundfile as sf

from djai.lean.generative import watermark as wm

RATE = 44100
KEY = b"test-key-not-a-secret"
JOB = 0xABCDE1 & 0xFFFFFF
needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


def music(seconds: float = 30.0, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(seconds * RATE)
    t = np.arange(n) / RATE
    out = np.zeros((n, 2))
    beat = 60 / 124
    bar = beat * 4
    chords = [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)]
    for b in range(int(seconds / bar) + 1):
        s0, s1 = int(b * bar * RATE), min(n, int((b + 1) * bar * RATE))
        if s0 >= n:
            break
        tt = t[s0:s1] - t[s0]
        env = np.minimum(1, tt * 20) * np.exp(-tt * 0.8)
        sig = np.zeros(len(tt))
        for m in chords[b % 4]:
            f = 440 * 2 ** ((m - 69) / 12)
            for h in range(1, 9):
                sig += env * np.sin(2 * np.pi * f * h * tt + rng.uniform(0, 6)) / h ** 1.2
        out[s0:s1, 0] += 0.12 * sig
        out[s0:s1, 1] += 0.11 * sig
    for k in range(int(seconds / beat)):
        s0 = int(k * beat * RATE)
        d = min(int(0.25 * RATE), n - s0)
        tt = np.arange(d) / RATE
        out[s0:s0 + d] += 0.5 * (np.sin(2 * np.pi * (50 + 100 * np.exp(-tt * 30)) * tt) * np.exp(-tt * 14))[:, None]
        h0 = s0 + int(beat * RATE / 2)
        d2 = min(int(0.05 * RATE), n - h0)
        if d2 > 0:
            out[h0:h0 + d2] += 0.08 * rng.standard_normal((d2, 2)) * np.exp(-np.arange(d2) / RATE * 80)[:, None]
    out += 0.003 * rng.standard_normal(out.shape)
    return (out / np.abs(out).max() * 0.7).astype(np.float32)


def via_mp3(x: np.ndarray, bitrate: str, tmp_path) -> np.ndarray:
    w, m, w2 = tmp_path / "a.wav", tmp_path / "a.mp3", tmp_path / "b.wav"
    sf.write(str(w), x, RATE, subtype="FLOAT")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(w), "-codec:a", "libmp3lame", "-b:a", bitrate, str(m)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(m), "-c:a", "pcm_f32le", str(w2)], check=True)
    return sf.read(str(w2), dtype="float32", always_2d=True)[0]


@pytest.fixture(scope="module")
def host():
    return music(30.0)


@pytest.fixture(scope="module")
def marked(host):
    y, report = wm.embed(host, RATE, KEY, JOB)
    return y, report


def found(d: wm.Detection) -> bool:
    return d.present and d.job == JOB


def test_crc_and_payload_round_trip():
    for job in (0, 1, 0xFFFFFF, 123456):
        bits = wm.payload_bits(job)
        assert len(bits) == wm.N_BITS
        assert wm._bits_to_job(bits) == (job, True)
    flipped = wm.payload_bits(777).copy()
    flipped[3] *= -1
    assert wm._bits_to_job(flipped)[1] is False
    with pytest.raises(ValueError):
        wm.payload_bits(1 << 24)


def test_chips_are_keyed_and_balanced():
    a, b = wm.chips(b"one"), wm.chips(b"two")
    assert a.shape == (wm.N_BITS, wm.PERIOD, wm.N_BINS)
    assert np.array_equal(a, wm.chips(b"one"))
    assert abs(float((a * b).mean())) < 0.01          # different keys, uncorrelated chips
    assert abs(float(a.mean())) < 0.01
    with pytest.raises(ValueError):
        wm.chips(b"")


def test_embedding_keeps_shape_dtype_and_stays_quiet(host, marked):
    y, report = marked
    assert y.shape == host.shape and y.dtype == np.float32
    assert report["signal_to_mark_db"] > 30            # on this synthetic mix: 50 dB
    assert abs(report["peak_change_db"]) < 0.5
    assert np.all(np.isfinite(y))


def test_mono_input_stays_mono(host):
    y, _ = wm.embed(host[:, 0], RATE, KEY, 5)
    assert y.ndim == 1 and len(y) == len(host)


def test_embed_refuses_a_wrong_rate(host):
    with pytest.raises(ValueError, match="44100"):
        wm.embed(host, 48000, KEY, 1)


def test_the_mark_reads_back_with_its_job_number(marked):
    d = wm.detect(marked[0], RATE, KEY)
    assert found(d), d
    assert d.score > 2.0 and d.crc_ok


def test_unmarked_audio_and_the_wrong_key_read_absent(host, marked):
    scores = []
    for seed in range(4):
        d = wm.detect(music(20.0, seed=seed + 10), RATE, KEY)
        assert not d.present
        scores.append(d.score)
    assert max(scores) < 1.2                           # noise alone sits near 0.8
    for key in (b"other-key", b"test-key-not-a-secreT"):
        d = wm.detect(marked[0], RATE, key)
        assert not d.present and d.score < 1.2


def test_a_gain_change_and_polarity_flip_do_not_matter(marked):
    for y in (marked[0] * 0.25, -marked[0]):
        assert found(wm.detect(y, RATE, KEY))


def test_mono_mixdown_still_reads(marked):
    assert found(wm.detect(marked[0].mean(axis=1), RATE, KEY))


def test_a_file_cut_at_an_odd_sample_still_reads(marked):
    assert found(wm.detect(marked[0][12345:], RATE, KEY))


def test_mild_noise_still_reads(marked):
    y = marked[0]
    rng = np.random.default_rng(3)
    noisy = y + (10 ** (-35 / 20) * y.std() * rng.standard_normal(y.shape)).astype(np.float32)
    assert found(wm.detect(noisy, RATE, KEY))


def test_a_16k_lowpass_and_a_48k_round_trip_still_read(marked):
    from scipy.signal import butter, sosfilt
    import soxr
    y = marked[0]
    assert found(wm.detect(sosfilt(butter(8, 16000, fs=RATE, output="sos"), y, axis=0).astype(np.float32), RATE, KEY))
    y48 = soxr.resample(y, RATE, 48000, quality="HQ")
    assert found(wm.detect(y48, 48000, KEY))                    # detected at its own rate: resampled inside
    assert found(wm.detect(soxr.resample(y48, 48000, RATE, quality="HQ").astype(np.float32), RATE, KEY))


@needs_ffmpeg
@pytest.mark.parametrize("bitrate", ["320k", "128k"])
def test_mp3_round_trips_still_read(marked, tmp_path, bitrate):
    assert found(wm.detect(via_mp3(marked[0], bitrate, tmp_path), RATE, KEY))


def test_a_speed_change_destroys_it_and_says_so(marked):
    """A stated limit, kept as a test so it cannot quietly become a claim."""
    import soxr
    sped = soxr.resample(marked[0], RATE * 1.02, RATE, quality="HQ").astype(np.float32)
    assert not wm.detect(sped, RATE, KEY).present


def test_a_very_short_clip_reads_absent_rather_than_wrong(marked):
    d = wm.detect(marked[0][:int(0.5 * RATE)], RATE, KEY)
    assert not d.present
    assert not wm.detect(np.zeros((1000, 2), np.float32), RATE, KEY).present


def test_silence_stays_silent():
    y, _ = wm.embed(np.zeros((RATE * 3, 2), np.float32), RATE, KEY, 9)
    assert float(np.abs(y).max()) == 0.0


def test_a_different_job_number_reads_as_that_number(host):
    y, _ = wm.embed(host, RATE, KEY, 424242)
    d = wm.detect(y, RATE, KEY)
    assert d.present and d.job == 424242


def test_blocks_give_the_same_audio_as_one_pass(host, monkeypatch):
    whole = wm.embed(host[:RATE * 12], RATE, KEY, JOB)[0]
    monkeypatch.setattr(wm, "CORE_FRAMES", 37)               # about 0.9 s blocks: many seams
    blocks = wm.embed(host[:RATE * 12], RATE, KEY, JOB)[0]
    assert float(np.abs(whole - blocks).max()) < 1e-5


def test_detection_reads_only_the_window_it_is_given(marked):
    y = marked[0]
    assert found(wm.detect(y, RATE, KEY, seconds=25.0, start_s=2.0))
    assert not wm.detect(y, RATE, KEY, seconds=0.2).present      # too little audio: absent, not an error
    assert not wm.detect(y, RATE, KEY, start_s=1e6).present
