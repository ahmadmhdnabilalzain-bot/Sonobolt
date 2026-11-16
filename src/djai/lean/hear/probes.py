"""Test signals with a known content, made by us, for checking descriptions (DJAI-311).

A calibrated description can only be judged against audio whose content is known. Real recordings carry no label we
can trust without listening, so the labels here come from construction: a sine is a sine, a swept filter is a filter
sweep because we swept it, a clipped copy is clipped because we clipped it. Each function takes a mono float array
and the sample rate and returns a new array of the same length; the original is never changed.

These are simple, deterministic stand-ins for the real techniques (a DJ's echo-out is not a plain feedback delay), so
"the description fires on our probe" is evidence that it can see that kind of change, not proof that it recognises
the real thing in a mix. ``tests`` use them offline; ``calibfit`` uses them on real music windows.
"""
from __future__ import annotations

import numpy as np
from scipy import signal


def _norm(x: np.ndarray, peak: float = 0.9) -> np.ndarray:
    m = float(np.abs(x).max())
    return (x * (peak / m)).astype(np.float32) if m > 0 else x.astype(np.float32)


def peaking(x, sr, hz, gain_db, q=1.0):
    """A peaking EQ (RBJ biquad) at ``hz`` with ``gain_db``."""
    a = 10 ** (gain_db / 40)
    w0 = 2 * np.pi * hz / sr
    al = np.sin(w0) / (2 * q)
    b = [1 + al * a, -2 * np.cos(w0), 1 - al * a]
    den = [1 + al / a, -2 * np.cos(w0), 1 - al / a]
    return signal.lfilter(np.array(b) / den[0], np.array(den) / den[0], x)


def clipped(x, sr, drive_db=14.0):
    """Hard clipping after ``drive_db`` of gain (a loud master pushed into a limiter that is not there)."""
    y = np.clip(x * 10 ** (drive_db / 20), -0.6, 0.6)
    return _norm(y)


def muddy(x, sr):
    return _norm(peaking(x, sr, 280.0, 10.0, 0.7))


def thin(x, sr):
    sos = signal.butter(4, 450.0, "highpass", fs=sr, output="sos")
    return _norm(signal.sosfilt(sos, x))


def harsh(x, sr):
    return _norm(peaking(peaking(x, sr, 3500.0, 10.0, 1.2), sr, 6500.0, 5.0, 1.5))


def dull(x, sr):
    sos = signal.butter(4, 2500.0, "lowpass", fs=sr, output="sos")
    return _norm(signal.sosfilt(sos, x))


def pumping(x, sr, bpm=120.0, depth_db=12.0):
    """Gain ducks on every beat and recovers slowly: what heavy sidechain compression sounds like."""
    t = np.arange(len(x)) / sr
    ph = (t * bpm / 60.0) % 1.0
    g = 1.0 - (1.0 - 10 ** (-depth_db / 20)) * np.exp(-ph / 0.18)
    return _norm(x * g)


def watery(x, sr, keep=0.55, seed=0):
    """Musical-noise artefacts of a poor separation: random time-frequency cells knocked out of the spectrogram."""
    f, t, z = signal.stft(x, sr, nperseg=1024, noverlap=768)
    rng = np.random.default_rng(seed)
    mask = (rng.random(z.shape) < keep).astype(float)
    mask = signal.convolve2d(mask, np.ones((3, 3)) / 9.0, mode="same", boundary="symm")
    mask = (mask > 0.45).astype(float)
    _, y = signal.istft(z * mask, sr, nperseg=1024, noverlap=768)
    y = np.pad(y, (0, max(0, len(x) - len(y))))[:len(x)]
    return _norm(y)


def filter_sweep(x, sr, lo=180.0, hi=9000.0, q=2.2):
    """A resonant low-pass whose cut-off rises exponentially over the clip (updated every 20 ms)."""
    n, blk = len(x), int(0.02 * sr)
    out = np.zeros(n)
    zi = None
    for k, i in enumerate(range(0, n, blk)):
        fc = lo * (hi / lo) ** (i / max(n - 1, 1))
        w0 = 2 * np.pi * fc / sr
        al = np.sin(w0) / (2 * q)
        c = np.cos(w0)
        b = np.array([(1 - c) / 2, 1 - c, (1 - c) / 2])
        a = np.array([1 + al, -2 * c, 1 - al])
        seg = x[i:i + blk]
        if zi is None:
            zi = np.zeros(2)
        y, zi = signal.lfilter(b / a[0], a / a[0], seg, zi=zi)
        out[i:i + blk] = y
    return _norm(out)


def echo_out(x, sr, delay_s=0.375, feedback=0.62):
    """The input fades out over the last 40% while a feedback delay keeps ringing."""
    n = len(x)
    fade = np.ones(n)
    s0 = int(n * 0.6)
    fade[s0:] = np.linspace(1.0, 0.0, n - s0) ** 2
    d = int(delay_s * sr)
    y = x * fade
    for k in range(d, n, d):
        y[k:k + d] += feedback * y[k - d:k][:len(y[k:k + d])]
    return _norm(y)


def riser(x, sr, level=0.5):
    """Noise through a rising band-pass with a rising level, mixed over the music (a classic build-up sweep)."""
    n = len(x)
    rng = np.random.default_rng(1)
    noise = rng.standard_normal(n)
    out = np.zeros(n)
    blk = int(0.05 * sr)
    for i in range(0, n, blk):
        fc = 300.0 * (14000.0 / 300.0) ** (i / n)
        sos = signal.butter(2, [fc * 0.7, min(fc * 1.4, sr / 2 - 1)], "bandpass", fs=sr, output="sos")
        out[i:i + blk] = signal.sosfilt(sos, noise[i:i + blk])
    out = _norm(out) * np.linspace(0.0, level, n) ** 1.5
    return _norm(x * 0.7 + out)


def backspin(x, sr):
    """The first part plays; the last 2 s are the same material reversed, slowing down to a stop."""
    n = len(x)
    cut = n - 2 * sr
    tail = x[cut - 2 * sr:cut][::-1]
    m = len(tail)
    pos = np.cumsum(np.linspace(1.6, 0.05, 2 * sr)) / sr * sr
    pos = np.minimum(pos, m - 1)
    spun = np.interp(pos, np.arange(m), tail) * np.linspace(1.0, 0.2, len(pos))
    return _norm(np.concatenate([x[:cut], spun]))


def crossfade(x, y, sr, seconds=4.0):
    """Equal-power crossfade from ``x`` to ``y`` centred in the clip."""
    n = min(len(x), len(y))
    f = int(seconds * sr)
    s = (n - f) // 2
    g = np.zeros(n)
    g[s:s + f] = np.linspace(0, 1, f)
    g[s + f:] = 1.0
    return _norm(x[:n] * np.cos(g * np.pi / 2) + y[:n] * np.sin(g * np.pi / 2))


def chops(x, sr, rate_hz=8.0, duty=0.45):
    """Rapid fader cuts: the sound is gated on and off (20 ms ramps), as in transformer scratching."""
    t = np.arange(len(x)) / sr
    gate = ((t * rate_hz) % 1.0 < duty).astype(float)
    k = int(0.02 * sr)
    gate = np.convolve(gate, np.ones(k) / k, mode="same")
    return _norm(x * gate)


def loop(x, sr, seconds=0.5):
    """One short slice repeated end to end (a stutter or a hot-cue loop)."""
    n = len(x)
    s = x[int(n * 0.3):int(n * 0.3) + int(seconds * sr)]
    return _norm(np.tile(s, n // len(s) + 1)[:n])


def impact(x, sr, at=0.5):
    """A sub boom with a noise burst laid over the music at ``at`` of the clip (an impact before a drop)."""
    n = len(x)
    t = np.arange(n) / sr
    s0 = int(n * at)
    tt = np.maximum(t - t[s0], 0)
    boom = np.sin(2 * np.pi * 48.0 * tt * (1 + 0.5 * np.exp(-tt * 8))) * np.exp(-tt * 3.0) * (t >= t[s0])
    rng = np.random.default_rng(2)
    burst = rng.standard_normal(n) * np.exp(-tt * 14.0) * (t >= t[s0])
    return _norm(x * 0.6 + _norm(boom, 1.0) * 0.9 + burst * 0.4)


def sine(sr, seconds=10.0, hz=440.0):
    t = np.arange(int(seconds * sr)) / sr
    return (0.5 * np.sin(2 * np.pi * hz * t)).astype(np.float32)


def white_noise(sr, seconds=10.0, seed=0):
    return _norm(np.random.default_rng(seed).standard_normal(int(seconds * sr)), 0.5)


def click_track(sr, seconds=10.0, bpm=120.0):
    x = np.zeros(int(seconds * sr), np.float32)
    for i in range(0, len(x), int(sr * 60.0 / bpm)):
        x[i:i + 40] = 0.8
    return x


# probe name -> (function, truth key in vocab.py)
FAULTS = {"clipped": (clipped, "clipping"), "muddy": (muddy, "muddy_low_mids"), "thin": (thin, "thin_no_bass"),
          "harsh": (harsh, "harsh_highs"), "dull": (dull, "dull_muffled"), "pumping": (pumping, "pumping"),
          "watery": (watery, "watery_artefacts")}
TECHNIQUES = {"filter_sweep": (filter_sweep, "filter_sweep"), "echo_out": (echo_out, "echo_out"),
              "riser": (riser, "riser"), "backspin": (backspin, "backspin"), "chops": (chops, "fader_cuts"),
              "loop": (loop, "loop_stutter"), "impact": (impact, "impact")}
