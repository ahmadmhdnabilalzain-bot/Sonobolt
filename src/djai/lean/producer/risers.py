"""The sounds between the sections, one for every ``fx`` kind of the score (DJAI-683). All synthesised here.

``make(kind, seconds, bpm, rate, key=None, seed=0, cents=0)`` returns ``(frames, 2)`` float32, exactly ``seconds`` long, peak
-3 dBFS. ``peak_at(kind, seconds)`` says where inside it the moment lies: the renderer lays that point on the bar line.

* ``riser``: noise and a two-octave tone; pitch, brightness and level climb to the last sample and stop dead.
* ``snare_roll``: quarters for the first half, then eighths (a quarter of it), sixteenths and thirty-seconds (an eighth each);
  louder, higher and thinner all the way, up an octave.
* ``downlifter``: starts loud on the bar line and falls in level, brightness and pitch.
* ``impact``: a crack, a sub drop and a long dark tail.
* ``crash``: a cymbal.
* ``reverse``: a swell that ends exactly at its end.
* ``silence``: nothing (the renderer does the muting).

``key`` ("A minor", "F# major") tunes the tones to its root; without one they sit on A. ``cents`` shifts them off A440.

Mono: each side is the same sound with a small part of its own (``OWN``), so that adding the sides loses under 1 dB in any
third octave. An "fx" has no width setting: what a sound lost there could not be mended later.

Limits: synthetic; how they sound has not been judged. A crash and an impact die away by themselves within a long ``seconds``.
"""
from __future__ import annotations

import re

import numpy as np
from scipy.signal import istft, stft

from .sounds_drums import CEILING, PEAK, SNARES, _drive, _end, _env, _filter, _modes, _noise, _rng, _snare

OWN = 0.35                 # the part of each side's noise that is its own, against what both share: the width
KINDS = ("riser", "snare_roll", "downlifter", "impact", "crash", "reverse", "silence")
_ENDS_ON_IT = ("riser", "snare_roll", "reverse")


def peak_at(kind: str, seconds: float) -> float:
    """Where the moment of a transition lies inside it, in seconds: its end, or its first sample."""
    if kind not in KINDS:
        raise ValueError(f"fx kind {kind!r}: {', '.join(KINDS)}")
    return seconds if kind in _ENDS_ON_IT else 0.0


def _root(key: str | None, lowest: int, cents: float) -> float:
    """Hz of the key's root in the octave that begins at MIDI ``lowest``."""
    found = re.match(r"\s*([A-Ga-g])([#b]?)", key or "A")
    if not found:
        raise ValueError(f"key {key!r}: begin it with the root, as \"A minor\" or \"F# major\"")
    pitch_class = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[found[1].upper()] + {"#": 1, "b": -1, "": 0}[found[2]]
    midi = lowest + (pitch_class - lowest) % 12 + cents / 100
    return float(440.0 * 2 ** ((midi - 69) / 12))


def _db(x):
    return 10 ** (np.asarray(x) / 20)


def _sides(make) -> list[np.ndarray]:
    """Two sides of a noise: what ``make()`` gives first is in both, and each adds a little of its own."""
    shared = make()
    return [shared + OWN * make() for _ in range(2)]


def _swept_noise(rng, n, rate, top, bottom, ring=2.0):
    """Noise whose pass band moves: ``top`` and ``bottom`` give its edges in Hz from the share of time gone (0 to 1). Its
    level stays the same whatever the band, so that the level curve alone decides the loudness."""
    size = 1024
    hz, at, spec = stft(rng.standard_normal(n + size), rate, nperseg=size, noverlap=size * 3 // 4)
    share = np.clip(at * rate / n, 0, 1)
    high, low = np.minimum(top(share), rate * CEILING), bottom(share)
    f = hz[:, None]
    shape = (1 / np.sqrt(1 + (f / high) ** 8)) * (f ** 2 / (f ** 2 + low ** 2))
    shape *= 1 + ring * np.exp(-0.5 * (np.log2(np.maximum(f, 1) / high) / 0.25) ** 2)          # a resonance riding on the top edge
    shape /= np.sqrt(np.mean(shape ** 2, axis=0, keepdims=True))
    _, y = istft(spec * shape, rate, nperseg=size, noverlap=size * 3 // 4)
    return y[:n]


def _swept_tone(hz, bright, rate):
    """A saw whose pitch follows ``hz`` and which gains overtones as ``bright`` goes from 0 to 1; level held at rms 1."""
    phase = 2 * np.pi * np.cumsum(hz) / rate
    y, power = np.zeros(len(hz)), np.zeros(len(hz))
    for k in range(1, 17):
        amp = np.clip(2 + 14 * bright - k, 0, 1) * np.clip((CEILING * rate - k * hz) / (0.05 * rate), 0, 1) / k
        y += amp * np.sin(k * phase)
        power += amp ** 2 / 2
    return y / np.sqrt(np.maximum(power, 1e-9))


def _sweep(n, rate, rng, up, level_db, root):
    """Noise and tone along ``up`` (share of the climb, 0 to 1, as a function of the share of time gone)."""
    share = np.arange(n) / n
    place = up(share)
    tone = _swept_tone(root * 2 ** (2 * place), place, rate)                  # one tone for both: two detuned ones cancel in mono
    noise = _sides(lambda: _swept_noise(rng, n, rate, lambda s: 350 * (17000 / 350) ** up(s), lambda s: 120 + 700 * up(s) ** 2))
    return np.stack([x + 0.45 * tone for x in noise], axis=1) * _db(level_db(share))[:, None]


def _riser(n, bpm, rate, key, cents, rng):
    y = _sweep(n, rate, rng, lambda s: s, lambda s: -30 + 30 * s, _root(key, 45, cents))
    y *= np.minimum(1.0, np.arange(n) / (0.01 * rate))[:, None]
    return _end(y, rate, 0.003)


def _downlifter(n, bpm, rate, key, cents, rng):
    y = _sweep(n, rate, rng, lambda s: (1 - s) ** 1.3, lambda s: -36 * s, _root(key, 45, cents))
    y *= np.minimum(1.0, np.arange(n) / (0.002 * rate))[:, None]
    return _end(y, rate, min(0.05, 0.1 * n / rate))


def roll_hits(beats: float) -> list[tuple[float, float]]:
    """``(beat it falls on, beats to the next one)`` of a snare roll: 1, 1/2, 1/4, 1/8 of a beat as it goes on."""
    hits, at = [], 0.0
    while at < beats - 1e-6:
        step = 1.0 if at < beats / 2 - 1e-6 else 0.5 if at < beats * 3 / 4 - 1e-6 else 0.25 if at < beats * 7 / 8 - 1e-6 else 0.125
        hits.append((at, min(step, beats - at)))
        at += step
    return hits


def _snare_roll(n, bpm, rate, key, cents, rng):
    beat = 60.0 / bpm
    hits = roll_hits(n / rate / beat)
    tune = 12 * np.log2(_root(key, 50, cents) / SNARES["tight"][3])              # begin on the root, end an octave above it
    out = np.zeros((n, 2))
    seed = int(rng.integers(2 ** 31))
    for i, (at, step) in enumerate(hits):
        share = i / max(1, len(hits) - 1)
        a, b = int(round(at * beat * rate)), min(n, int(round((at + step) * beat * rate)))
        if b - a < 8:
            continue
        values = {"tune": tune + 12 * share, "length": 1.0}
        hit = _snare("tight", values, rate, np.random.default_rng(seed), 0)       # the same noise each time: only the climb changes
        hit = _filter(hit, rate, low=90 * 22 ** share)[:b - a]
        hit = _end(hit, rate, 0.002)
        power = _db(-24 + 24 * (at + step / 2) / (n / rate / beat)) ** 2           # what this stretch of the roll is to weigh
        energy = float(np.sum(hit ** 2)) / 2 / rate
        out[a:a + len(hit)] += hit * np.sqrt(power * step * beat / max(energy, 1e-12))
    return out


def _impact(n, bpm, rate, key, cents, rng):
    t = np.arange(n) / rate
    seconds = n / rate
    low = _root(key, 24, cents)                                                    # 33 to 62 Hz
    hz = low * (1 + 1.6 * np.exp(-t / 0.09))
    sub = _drive(np.sin(2 * np.pi * (np.cumsum(hz) - hz) / rate) * _env(t, min(1.4, seconds / 3.5), 0.002), 0.25)
    boom = _modes(t, rate, [(low * 2, 0.35, min(0.9, seconds / 5)), (low * 3, 0.2, min(0.6, seconds / 7))])
    crack = _noise(rng, t, rate, 180, 9000) * _env(t, 0.045, 0.0003) * 1.1
    mid = 0.85 * sub + boom + crack
    fall = _env(t, max(0.08, seconds / 5), 0.012)
    tail = [x * fall * 0.18 for x in _sides(lambda: _swept_noise(rng, n, rate, lambda s: 7000 * (250 / 7000) ** s, lambda s: 160 + 0 * s, 0.5))]
    return _end(np.stack([mid + tail[0], mid + tail[1]], axis=1), rate, min(0.08, 0.15 * seconds))


def _cymbal(n, rate, key, cents, rng, tau):
    """Metal and noise, struck once and left to ring."""
    t = np.arange(n) / rate
    plate = _rng("crash")                                                         # the same cymbal every time
    partials = [(hz, plate.uniform(0.25, 1.0), tau * plate.uniform(0.25, 0.9)) for hz in np.geomspace(420, 11000, 44) * plate.uniform(0.94, 1.06, 44)]
    partials += [(hz * k, 0.5 / k, tau * 0.5) for hz in (365.0, 538.0, 813.0) for k in (3, 5, 7, 9)]     # the clang at the strike
    if key:                                                                        # a faint ring on the key's root and fifth
        root = _root(key, 81, cents)
        partials += [(root * m, 0.3, tau * 0.7) for m in (1, 1.5, 2, 3, 4)]
    metal = _filter(_modes(t, rate, partials) / 22, rate, low=900)
    fall = _env(t, tau, 0.0015)
    return np.stack([metal + x * fall for x in _sides(lambda: _noise(rng, t, rate, 3000, 16000))], axis=1)


def _crash(n, bpm, rate, key, cents, rng):
    seconds = n / rate
    y = _cymbal(n, rate, key, cents, rng, min(0.9, max(0.08, seconds / 5)))
    return _end(y, rate, min(0.1, 0.2 * seconds))


def _reverse(n, bpm, rate, key, cents, rng):
    seconds = n / rate
    t = np.arange(n) / rate
    back = t[::-1]                                                                # seconds still to go
    y = _cymbal(n, rate, key, cents, rng, max(0.1, seconds / 4))[::-1] * 0.5
    swell = np.exp(-back / max(0.1, seconds / 4))
    root = _root(key, 57, cents)
    chord = _modes(t, rate, [(root * m, amp, np.inf) for m, amp in ((1, 0.5), (1.5, 0.3), (2, 0.25), (3, 0.12))])
    noise = _sides(lambda: _swept_noise(rng, n, rate, lambda s: 600 * (15000 / 600) ** s, lambda s: 200 + 500 * s))
    y += np.stack([(0.25 * noise[0] + 0.35 * chord) * swell, (0.25 * noise[1] + 0.35 * chord) * swell], axis=1)
    y *= np.minimum(1.0, t / min(0.05, 0.1 * seconds))[:, None]
    return _end(y, rate, 0.003)


_MAKERS = {"riser": _riser, "snare_roll": _snare_roll, "downlifter": _downlifter, "impact": _impact, "crash": _crash, "reverse": _reverse}


def make(kind: str, seconds: float, bpm: float, rate: int, key: str | None = None, seed: int = 0, cents: float = 0.0) -> np.ndarray:
    peak_at(kind, seconds)                                                        # refuses an unknown kind
    if not seconds > 0 or not bpm > 0:
        raise ValueError(f"{kind}: seconds and bpm are above zero, not {seconds} and {bpm}")
    n = int(round(seconds * rate))
    if kind == "silence" or n < 2:
        return np.zeros((n, 2), np.float32)
    y = _MAKERS[kind](n, bpm, rate, key, cents, _rng(kind, seed))
    return (y * (PEAK / max(float(np.abs(y).max()), 1e-9))).astype(np.float32)
