"""A small built-in synthesiser: drums, bass, chords, pads, plucks and a lead, written by us. No samples, no weights.

Reuse. The drum primitives (``sounds._kick``, ``_clap``, ``_hat``, ``_noise_hit``, ``_log_drum``, ``_talking_drum``, ``_impact``)
are the engine's own seeded synthesisers (CC0, SOUND-LIBRARY.md: "djai-synth"); the risers and downlifters are
``fx.render_fx`` presets. Everything else (snare, rims, toms, darbuka dum/tak/ka, shaker, crash, the pitched voices) is new here.
The repository holds no audio, so the sample library is not assumed to exist; a sampled voice can replace any entry of
``DRUMS`` later without touching the composer.

Method. Every voice is a function of (rate, parameters, a seeded generator) returning a float64 array. Drum hits are cached
per (style, voice, variant) and replayed with a velocity gain, three round-robin variants each, so repeated hits are not
identical. Pitched voices are additive: a band-limited saw is a sum of harmonics with a spectral tilt, which a fast decaying
second copy brightens at the attack (a cheap filter envelope).

Limits. These are plain subtractive-style sounds, thinner than good samples. Levels are set by ear-free rules (peak and
loudness), not by listening.
"""
from __future__ import annotations

import zlib

import numpy as np

from ...sounds import _clap, _expenv, _hat, _kick, _log_drum, _noise_hit, _talking_drum

ROUND_ROBIN = 3

# kick parameters per style: (f0, f1, pitch tau, duration, click, drive, tail tau)
KICKS = {"house": (230, 52, 0.030, 0.45, 0.35, 1.8, 0.14), "tech_house": (280, 55, 0.022, 0.35, 0.50, 2.5, 0.10),
         "boom_bap": (150, 48, 0.040, 0.60, 0.15, 1.3, 0.20), "pop_dance": (200, 52, 0.030, 0.45, 0.30, 1.6, 0.14),
         "amapiano": (170, 50, 0.035, 0.50, 0.20, 1.4, 0.16), "afro_house": (170, 50, 0.035, 0.50, 0.20, 1.4, 0.16),
         "arabic_pop": (160, 55, 0.035, 0.40, 0.20, 1.4, 0.12)}
PAN = {"hat": 0.25, "ohat": -0.2, "shaker": 0.3, "perc_hi": -0.3, "perc_lo": 0.3, "tak": 0.15, "ka": -0.15, "rim": -0.2,
       "tom_hi": -0.25, "tom_lo": 0.25, "clap": 0.0}


def _rng(*parts) -> np.random.Generator:
    return np.random.default_rng(zlib.crc32("|".join(str(p) for p in parts).encode()))


def hz(midi: float) -> float:
    return 440.0 * 2.0 ** ((midi - 69.0) / 12.0)


# ---- drums -----------------------------------------------------------------------------------------------------------

def _snare(rate, rng, style):
    n = int(0.5 * rate)
    f, tau = (170, 0.12) if style == "boom_bap" else (190, 0.09)
    tone = np.sin(2 * np.pi * f * np.arange(n) / rate) * _expenv(n, rate, 0.07)
    return 0.7 * tone + _noise_hit(rate, n, rng, 1200, 9000, tau)


def _tom(rate, rng, f):
    n = int(0.5 * rate)
    t = np.arange(n) / rate
    return np.sin(2 * np.pi * np.cumsum(f * (1 + 0.6 * np.exp(-t / 0.03))) / rate) * _expenv(n, rate, 0.16, 0.001)


def _dum(rate, rng):
    n = int(0.45 * rate)
    t = np.arange(n) / rate
    body = np.sin(2 * np.pi * np.cumsum(88 * (1 + 0.7 * np.exp(-t / 0.025))) / rate) * _expenv(n, rate, 0.13, 0.001)
    return np.tanh(1.5 * (body + 0.12 * _noise_hit(rate, n, rng, 300, 2500, 0.01))) / 1.1


def _tak(rate, rng, bright=1.0, tau=0.05):
    n = int(0.3 * rate)
    t = np.arange(n) / rate
    ring = np.sin(2 * np.pi * 430 * t) * _expenv(n, rate, 0.04) * 0.5 + np.sin(2 * np.pi * 870 * t) * _expenv(n, rate, 0.025) * 0.3
    return ring + _noise_hit(rate, n, rng, 2500 * bright, 8000, tau, 0.0003)


def _rim(rate, rng):
    n = int(0.2 * rate)
    t = np.arange(n) / rate
    return (np.sin(2 * np.pi * 1000 * t) + 0.5 * np.sin(2 * np.pi * 2300 * t)) * _expenv(n, rate, 0.012) \
        + _noise_hit(rate, n, rng, 2000, 8000, 0.003)


def _bongo(rate, rng, f):
    n = int(0.3 * rate)
    t = np.arange(n) / rate
    return np.sin(2 * np.pi * np.cumsum(f * (1 + 0.25 * np.exp(-t / 0.02))) / rate) * _expenv(n, rate, 0.07, 0.001) \
        + 0.3 * _noise_hit(rate, n, rng, 1500, 6000, 0.01)


def drum_hit(style: str, voice: str, variant: int, rate: int) -> np.ndarray:
    rng = _rng(style, voice, variant)
    if voice == "kick":
        f0, f1, pt, dur, click, drive, tail = KICKS.get(style, KICKS["house"])
        return _kick(rate, f0 * (1 + 0.02 * variant), f1, pt, dur, click, drive, rng, tail)
    if voice == "snare":
        return _snare(rate, rng, style)
    if voice == "clap":
        return _clap(rate, rng, 3 + variant % 2, 0.009 + 0.002 * variant, 0.12 + 0.02 * variant)
    if voice == "rim":
        return _rim(rate, rng)
    if voice == "hat":
        return _hat(rate, rng, 0.25, 0.02 + 0.004 * variant, 1 + 0.03 * variant)
    if voice == "ohat":
        return _hat(rate, rng, 0.8, 0.14 + 0.02 * variant)
    if voice == "shaker":
        return _noise_hit(rate, int(0.3 * rate), rng, 4000 + 300 * variant, 12000, 0.04, 0.008)
    if voice == "tom_lo":
        return _tom(rate, rng, 100 + 4 * variant)
    if voice == "tom_hi":
        return _tom(rate, rng, 160 + 5 * variant)
    if voice == "crash":
        n = int(2.0 * rate)
        return _noise_hit(rate, n, rng, 3000, 15000, 0.7, 0.002) * 0.8
    if voice == "dum":
        return _dum(rate, rng)
    if voice == "tak":
        return _tak(rate, rng, 1.0, 0.05)
    if voice == "ka":
        return 0.6 * _tak(rate, rng, 1.4, 0.03)
    if voice == "perc_hi":
        return _bongo(rate, rng, 380 + 15 * variant)
    if voice == "perc_lo":
        return _talking_drum(rate, rng, 140 + 8 * variant, True, 0.4)
    raise ValueError(f"unknown drum voice {voice!r}")


# ---- pitched voices ----------------------------------------------------------------------------------------------------

def _adsr(n: int, rate: int, attack: float, release: float, body_n: int) -> np.ndarray:
    """Envelope over ``n`` frames: linear attack, flat to ``body_n``, exponential release over the rest."""
    t = np.arange(n)
    env = np.minimum(1.0, t / max(1, attack * rate))
    rel = np.where(t > body_n, np.exp(-(t - body_n) / max(1.0, release * rate / 4.0)), 1.0)
    return env * rel


def _saw(f: float, n: int, rate: int, tilt: float, phase: float = 0.0, detune_cents: float = 0.0) -> np.ndarray:
    """Band-limited saw as a sum of harmonics weighted 1/k * exp(-k/tilt)."""
    f = f * 2 ** (detune_cents / 1200)
    top = int(min(rate / 2.2 / f, 40))
    ph = 2 * np.pi * f * np.arange(n) / rate + phase
    y = np.zeros(n)
    for k in range(1, max(2, top) + 1):
        y += np.sin(k * ph) * np.exp(-k / tilt) / k
    return y * (2 / np.pi) * 1.6


def pitched(voice: str, midi: int, seconds: float, rate: int, variant: int = 0) -> np.ndarray:
    """One note: stereo (frames, 2) float64, including its release tail. ``seconds`` is the written length."""
    f = hz(midi)
    body = int(seconds * rate)
    if voice == "sub":
        n = body + int(0.06 * rate)
        t = np.arange(n) / rate
        y = np.sin(2 * np.pi * f * t) + 0.18 * np.sin(4 * np.pi * f * t) + 0.05 * np.sin(6 * np.pi * f * t)
        y = np.tanh(1.3 * y) * _adsr(n, rate, 0.004, 0.05, body)
        return np.repeat(y[:, None], 2, axis=1) * 0.9
    if voice == "sub808":
        n = body + int(0.1 * rate)
        t = np.arange(n) / rate
        fr = f * (1 + 0.5 * np.exp(-t / 0.02))
        ph = 2 * np.pi * np.cumsum(fr) / rate
        y = np.tanh(1.9 * (np.sin(ph) + 0.12 * np.sin(2 * ph))) * _adsr(n, rate, 0.003, 0.1, body) * np.exp(-t / max(0.5, seconds))
        return np.repeat(y[:, None], 2, axis=1) * 0.9
    if voice == "log":
        y = _log_drum(rate, f, 0.45, 0.12, 3.0, 2.2)
        return np.repeat(y[:, None], 2, axis=1) * 0.9
    if voice in ("stab", "pluck"):
        long = voice == "stab"
        n = body + int((0.12 if long else 0.1) * rate)
        t = np.arange(n) / rate
        dark = _saw(f, n, rate, 3.0)
        bright = _saw(f, n, rate, 14.0, 0.7)
        y = dark + bright * np.exp(-t / (0.09 if long else 0.06)) * 1.2
        y = y * _expenv(n, rate, 0.25 if long else 0.14, 0.002) * _adsr(n, rate, 0.002, 0.06, body)
        return np.stack([y, y * 0.96], axis=1) * 0.6
    if voice == "pad":
        n = body + int(0.4 * rate)
        l_ = _saw(f, n, rate, 4.0, 0.0, -7) + _saw(f, n, rate, 4.0, 1.3, 4)
        r_ = _saw(f, n, rate, 4.0, 2.1, 7) + _saw(f, n, rate, 4.0, 0.4, -4)
        env = _adsr(n, rate, 0.09, 0.4, body)
        return np.stack([l_ * env, r_ * env], axis=1) * 0.3
    if voice in ("ep", "piano"):
        n = body + int(0.3 * rate)
        t = np.arange(n) / rate
        y = np.zeros(n)
        nh = 4 if voice == "ep" else 6
        for h in range(1, nh + 1):
            tau = (0.9 if voice == "ep" else 0.7) / h ** 0.6
            amp = (1.0 / h ** (1.2 if voice == "ep" else 1.5)) * (0.7 if h == 2 and voice == "ep" else 1.0)
            y += amp * np.sin(2 * np.pi * f * h * (1 + 0.0004 * h * h) * t) * np.exp(-t / tau)
        if voice == "piano":
            y += 0.25 * _noise_hit(rate, n, _rng("hammer", midi, variant), 1500, 6000, 0.006)
        y = y * _adsr(n, rate, 0.003, 0.25, body)
        return np.stack([y, y], axis=1) * 0.7
    if voice == "lead":
        n = body + int(0.12 * rate)
        t = np.arange(n) / rate
        vib = 0.18 * np.sin(2 * np.pi * 5.5 * t) * np.minimum(1.0, t / 0.25) / 12.0
        ph = 2 * np.pi * np.cumsum(f * 2 ** vib) / rate
        y = sum(np.sin(k * ph) * np.exp(-k / 5.0) / k for k in range(1, 14)) * 1.1 + 0.25 * np.sin(0.5 * ph)
        y = y * _adsr(n, rate, 0.012, 0.1, body)
        return np.stack([y, y], axis=1) * 0.55
    raise ValueError(f"unknown voice {voice!r}")


def pan_gain(pan: float) -> tuple[float, float]:
    a = (pan + 1) * np.pi / 4
    return float(np.cos(a) * np.sqrt(2)), float(np.sin(a) * np.sqrt(2))


__all__ = ["drum_hit", "pitched", "hz", "pan_gain", "KICKS", "PAN", "ROUND_ROBIN"]
