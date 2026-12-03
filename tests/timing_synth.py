"""Synthetic signals with known truth for the package A (grid timing) tests. Own code, no audio files."""
from __future__ import annotations

import numpy as np

SR = 22050


def kick(rate=SR, n_s=0.3, attack_ms=1.0, f=55.0, decay_s=0.06, gain=1.0):
    n = int(n_s * rate)
    t = np.arange(n) / rate
    return gain * np.minimum(t / (attack_ms * 1e-3), 1.0) * np.exp(-t / decay_s) * np.sin(2 * np.pi * f * t)


def noise_burst(rate=SR, n_s=0.06, decay_s=0.012, gain=0.3, seed=1, band=None):
    rng = np.random.default_rng(seed)
    n = int(n_s * rate)
    t = np.arange(n) / rate
    w = rng.normal(size=n)
    if band is not None:                       # crude FFT band-limit
        F = np.fft.rfft(w)
        f = np.fft.rfftfreq(n, 1 / rate)
        F[(f < band[0]) | (f > band[1])] = 0
        w = np.fft.irfft(F, n)
        w /= max(np.abs(w).max(), 1e-9)
    return gain * w * np.exp(-t / decay_s)


def place(x, sig, t, rate=SR):
    i = int(round(t * rate))
    m = min(len(sig), len(x) - i)
    if i >= 0 and m > 0:
        x[i:i + m] += sig[:m]


def kick_train(bpm=120.0, dur=20.0, t0=0.237, attack_ms=1.0, rate=SR):
    """(audio, true onset times)."""
    x = np.zeros(int(dur * rate))
    period = 60.0 / bpm
    ons, t = [], t0
    k = kick(rate, attack_ms=attack_ms)
    while t < dur - 0.35:
        place(x, k, t, rate)
        ons.append(int(round(t * rate)) / rate)
        t += period
    return x, np.array(ons)


def groove(bpm=120.0, dur=70.0, t0=0.3, kick_on=True, hats_off=True, clap_on=False, hats_on=False,
           kicks_off=False, rate=SR, kick_from_s=0.0):
    """4/4 groove: kick on beats (or on the half beats), open hat on the half beats, clap on beats 2 and 4.
    Returns (audio, true beat times)."""
    x = np.zeros(int(dur * rate))
    P = 60.0 / bpm
    k, h, c = kick(rate), noise_burst(rate, band=(4500, 9500), seed=2), noise_burst(rate, n_s=0.08, decay_s=0.02,
                                                                                    gain=0.5, band=(700, 3500), seed=3)
    beats, t, i = [], t0, 0
    while t < dur - 0.5:
        beats.append(t)
        if kick_on and t >= kick_from_s:
            place(x, k, t + (P / 2 if kicks_off else 0.0), rate)
        if hats_off:
            place(x, h, t + P / 2, rate)
        if hats_on:
            place(x, h, t, rate)
        if clap_on and i % 2 == 1:
            place(x, c, t, rate)
        t += P
        i += 1
    return x, np.array(beats)


def sectioned(bpm=120.0, bars=40, change_bars=8, rate=SR, seed=0):
    """Kick on every beat; the tonal/noise bed changes every ``change_bars`` bars, always on bar 1.
    Returns (audio, beat period). True bar 1 = beat index 0, 4, 8, ... of ``np.arange(bars*4) * period``."""
    rng = np.random.default_rng(seed)
    P = 60.0 / bpm
    n = int((bars * 4 * P + 1) * rate)
    x = np.zeros(n)
    for b in range(bars):
        blk = (b // change_bars) % 4
        a, e = int(b * 4 * P * rate), int((b + 1) * 4 * P * rate)
        f = [110, 220, 440, 880][blk] * (1 + 0.5 * (blk % 2))
        seg = np.arange(e - a) / rate
        x[a:e] += 0.3 * np.sin(2 * np.pi * f * seg) + 0.05 * (blk + 1) * rng.normal(size=e - a) * (blk % 2)
    k = kick(rate, n_s=0.2, decay_s=0.05, gain=0.8)
    for j in range(bars * 4):
        place(x, k, j * P, rate)
    return x, P
