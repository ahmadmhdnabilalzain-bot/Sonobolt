"""Stray notes of the singer (DJAI-699, step 14): correct only what is clearly out, and leave them alone when unsure.

``strays``   the held notes of a voice that stand outside the song's scale and between two semitones
``retune``   the voice with exactly those notes moved onto the scale, formants kept (``take(..., tune=True)`` uses both)

A note is touched only when all of this holds. The song reads as plainly major or minor (``booth.mode``: never in a
quarter-tone mode, hijaz, or when not sure). The note is held ``HELD_S`` and steady, so no ornament, slide or run. It lies
over ``OUT`` cents from every note of the scale (the key's, and what ``booth.mode`` finds in use) and over ``SOUR`` cents
from every semitone, so a cleanly sung chromatic or blue note stays. The singer does not make a habit of that pitch
(``HABIT`` times or more stays: that may be a quarter tone, whatever the mode was read as). One scale note is clearly the
nearest. And strays are rare in the song: more than ``MOST`` of the held notes means the reading is wrong, not the singer.

Limits: the pitch is read by autocorrelation on a separated voice; backing voices mislead it. Nothing was judged by ear.
"""
from __future__ import annotations

import numpy as np
from scipy.ndimage import median_filter

from . import voice

HELD_S = 0.3            # shorter is an ornament or a run
STEADY = 0.3            # semitones a held note may wander after the vibrato is smoothed out
OUT = 35.0              # cents from the scale
SOUR = 30.0             # cents from any semitone
HABIT = 3
MOST = 0.05
FEWEST = 24             # held notes in a song: fewer say nothing about the singer
MAJOR, MINOR = (0, 2, 4, 5, 7, 9, 11), (0, 2, 3, 5, 7, 8, 9, 10, 11)


def pitches(x: np.ndarray) -> np.ndarray:
    """The MIDI number (fractions kept) every 10 ms; nan where there is no clear pitch or next to nothing is heard."""
    hop, size = voice._s(0.01), 2048
    mono = x.mean(axis=1).astype(np.float64)
    n = len(mono) // hop
    out = np.full(n, np.nan)
    if not n or not np.abs(mono).max() > 1e-4:
        return out
    heard = ~voice.hush(x)[:n]
    wide = np.concatenate((np.zeros(size // 2), mono, np.zeros(size)))
    low, high = voice.RATE // 900, voice.RATE // 70
    for first in range(0, n, 1024):
        k = np.arange(first, min(n, first + 1024))
        frames = wide[(k * hop + hop // 2)[:, None] + np.arange(size)[None, :]]
        spec = np.fft.rfft(frames - frames.mean(axis=1, keepdims=True), 2 * size, axis=1)
        ac = np.fft.irfft(np.abs(spec) ** 2, axis=1)[:, :high + 2] * (size / (size - np.arange(high + 2)))
        ac /= np.maximum(ac[:, :1], 1e-12)
        span = ac[:, low:high]
        best = span.max(axis=1)
        peak = (span >= ac[:, low - 1:high - 1]) & (span >= ac[:, low + 1:high + 1]) & (span > 0.9 * best[:, None])
        lag = low + np.argmax(peak, axis=1)
        rows = np.arange(len(k))
        a, b, c = ac[rows, lag - 1], ac[rows, lag], ac[rows, lag + 1]
        shift = np.clip(0.5 * (a - c) / (a - 2 * b + c - 1e-12), -0.5, 0.5)
        good = heard[k] & (best > 0.8) & peak.any(axis=1)
        out[k[good]] = 69 + 12 * np.log2(voice.RATE / (lag + shift)[good] / 440)
    return out


def held(x: np.ndarray) -> list[tuple[int, int, float]]:
    """``(first frame, frame after, MIDI number)`` of every note held ``HELD_S`` and steady."""
    hop = voice._s(0.01)
    p = pitches(x)
    out = []
    for a, b in voice._runs(~np.isnan(p)):
        if b - a < HELD_S * 100:
            continue
        smooth = median_filter(p[a:b], 17, mode="nearest")               # a singer's vibrato is not a wandering note
        i = 0
        while i < len(smooth):
            j, total = i + 1, smooth[i]
            while j < len(smooth) and abs(smooth[j] - total / (j - i)) <= STEADY:
                total += smooth[j]
                j += 1
            if j - i >= HELD_S * 100:
                out.append(((a + i) * hop, (a + j) * hop, float(np.median(p[a + i:a + j]))))
            i = j
    return out


def scale_of(song) -> tuple[list[float], float] | None:
    """``(the scale's notes in cents over C, the song's tuning)``; None when the song is not plainly major or minor."""
    mode, key = song.mode, song.key
    if mode.get("kind") != "major or minor" or not key:
        return None
    tuning = float(mode.get("tuning_cents", 0))
    number, letter = int(key[:-1]), key[-1]
    root = ((number - 8) * 7 + (9 if letter == "A" else 0)) % 12
    notes = {(root + step) % 12 * 100.0 for step in (MINOR if letter == "A" else MAJOR)}
    notes |= {float((c - tuning) % 1200) for c in mode.get("notes", [])}
    return sorted(notes), tuning


def _apart(a: float, b: float) -> float:
    return abs((a - b + 600) % 1200 - 600)


def strays_in(notes: list[tuple[int, int, float]], scale: list[float], tuning: float) -> list[tuple[int, int, float]]:
    """``(first frame, frame after, cents to move)`` of the held ``notes`` that are clearly out."""
    if len(notes) < FEWEST:
        return []
    at = [(m * 100 - tuning) % 1200 for _, _, m in notes]                # cents over C, in the song's own tuning
    habit: dict[int, int] = {}
    for c in at:
        habit[int(round(c / 50)) % 24] = habit.get(int(round(c / 50)) % 24, 0) + 1
    out = []
    for (a, b, _), c in zip(notes, at):
        near = sorted((_apart(c, s), s) for s in scale)
        if near[0][0] <= OUT or _apart(c, round(c / 100) * 100) <= SOUR or habit[int(round(c / 50)) % 24] >= HABIT:
            continue
        if near[0][0] > 120 or near[1][0] - near[0][0] < 30:             # two notes as near: which was meant?
            continue
        out.append((a, b, float((near[0][1] - c + 600) % 1200 - 600)))
    return [] if len(out) > max(1, MOST * len(notes)) else out


def _found(song, part: str) -> list[tuple[int, int, float]]:
    cache = song.__dict__.setdefault("_producer_strays", {})
    if part not in cache:
        scale = scale_of(song)
        cache[part] = strays_in(held(voice._kept(song, part)[0]), *scale) if scale else []
    return cache[part]


def strays(song, part: str = "voice") -> list[dict]:
    """``{"from", "to" (song bars), "cents"}`` of every note ``retune`` would move; [] when the singer is to be left alone."""
    bar = 4 * 60.0 * voice.RATE / song.bpm
    return [{"from": round((a - song.beat0) / bar + 1, 3), "to": round((b - song.beat0) / bar + 1, 3), "cents": round(c)}
            for a, b, c in _found(song, part)]


def retune(x: np.ndarray, found: list[tuple[int, int, float]]) -> np.ndarray:
    """``x`` with each ``(first, after, cents)`` moved, formants kept, joined over 30 ms; ``x`` itself when there is none."""
    if not found:
        return x
    out, ramp, pad = x.copy(), voice._s(0.03), voice._s(0.2)
    for a, b, cents in found:
        lo, hi = max(a - ramp, 0), min(b + ramp, len(x))
        first = max(lo - pad, 0)
        piece = x[first:min(hi + pad, len(x))]
        moved = voice.warp(piece, len(piece), cents / 100)[lo - first:hi - first]
        share = voice.fade_edges(np.ones((hi - lo, 2), np.float32), ramp, ramp)
        out[lo:hi] = x[lo:hi] * (1 - share) + moved * share
    return out
