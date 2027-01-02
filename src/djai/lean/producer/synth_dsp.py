"""The engine under the made melody and chord sounds (``sounds_synth``). Our own code, numpy and scipy only.

Method. Nothing is made by a naive oscillator, so nothing can alias:

* **Tables.** Everything periodic is one period of a sound written as its harmonics up to ``TOP_HZ`` (never more), made by an
  inverse FFT and read with linear interpolation. A ``Bank`` holds several such periods; moving from one to the next while it
  plays is the movement of the sound: a filter opening, an FM index falling, a vowel changing, a string's overtones dying.
  The harmonics of neighbouring rows are in phase, so the crossfade between them is smooth.
* **Partials.** What is not periodic (bell, marimba) is a sum of sine waves, each left out when it would pass ``TOP_HZ``.
* **Levels.** Each note's gain comes from its own spectrum, K-weighted (BS.1770), so that a sound is as loud at one end of its
  range as at the other. Noise layers are not counted.
* **Part.** Notes are added up, the side signal is high-passed (``MONO_HZ``, forwards only, so that nothing is heard before
  its note) so that the low end is mono, and a part that would clip is turned down as a whole.

Limits: a table's filter is a magnitude only (no phase), so it is not a model of an analogue filter; glides and vibrato move a
table made for the highest pitch of the note, so the lowest part of a long glide is a little duller than it could be.
"""
from __future__ import annotations

import zlib
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from scipy.signal import butter, freqz, sosfilt

from ..loudness import k_filters

N = 8192                      # samples of one period in a table
TOP_HZ = 19800.0              # no harmonic or partial is made above this (under 0.45 of 44100)
MONO_HZ = 200.0               # corner of the high-pass on the side signal; at 120 Hz the side is then about 27 dB down
PEAK = 0.97                   # a part louder than this is turned down as a whole
CLICK_DB = 11.5               # a sample at most this far over the loudest 10 ms of its note or chord
CUTS = np.geomspace(60.0, 22000.0, 35)          # the rows of a filtered bank: about a quarter octave apart
_LOG_CUTS = np.log2(CUTS)


def hz(pitch):
    return 440.0 * 2.0 ** ((np.asarray(pitch, np.float64) - 69.0) / 12.0)


def rng(*parts) -> np.random.Generator:
    return np.random.default_rng(zlib.crc32("|".join(str(p) for p in parts).encode()))


def harmonics(top_note_hz: float, rate: int) -> int:
    """How many harmonics a note of this (highest) frequency may have."""
    return max(1, int(min(TOP_HZ, 0.45 * rate) // top_note_hz))


# ---- tables ------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Bank:
    amp: np.ndarray           # (rows, harmonics) size of each harmonic
    tab: np.ndarray           # (rows, N + 1) float32, the last sample repeats the first


def bank(coef: np.ndarray) -> Bank:
    """From ``(rows, K)`` complex harmonic coefficients: row = sum over k of Im(coef[k] * exp(2 pi i k phase))."""
    coef = np.atleast_2d(coef)
    spec = np.zeros((len(coef), N // 2 + 1), np.complex128)
    spec[:, 1:coef.shape[1] + 1] = -0.5j * N * coef
    tab = np.fft.irfft(spec, N, axis=1).astype(np.float32)
    return Bank(np.abs(coef).astype(np.float32), np.concatenate([tab, tab[:, :1]], axis=1))


def lowpass_gain(f: np.ndarray, cut: np.ndarray, q: float, poles: int) -> np.ndarray:
    """Magnitude of a resonant low-pass: ``poles`` 2 or 4, the resonance sitting in the first pair."""
    x = f / cut
    g = 1.0 / np.sqrt((1 - x * x) ** 2 + (x / q) ** 2)
    return g if poles == 2 else g / np.sqrt(1 + x ** 4)


@lru_cache(maxsize=96)          # a row set is about 1 MB
def filtered(wave: Callable[[int], np.ndarray], k: int, f0: float, q: float = 0.707, poles: int = 4) -> Bank:
    """``wave`` (its first ``k`` harmonics) through a low-pass at every cutoff of ``CUTS``."""
    f = np.arange(1, k + 1) * f0
    return bank(wave(k)[None, :] * lowpass_gain(f[None, :], CUTS[:, None], q, poles))


def cut_row(cut) -> np.ndarray:
    """A cutoff in Hz as a place between the rows of a filtered bank."""
    return np.interp(np.log2(np.maximum(cut, 1.0)), _LOG_CUTS, np.arange(len(CUTS)))


class Reader:
    """A bank at a place between its rows (a number, or one per frame): ``read(cycles)`` gives the samples."""

    def __init__(self, b: Bank, row=0.0):
        self.flat = b.tab
        rows = len(b.tab)
        if rows == 1 or np.ndim(row) == 0 or np.ptp(row) < 1e-3:
            r = float(np.clip(row if np.ndim(row) == 0 else row[0], 0, rows - 1))
            j = min(int(r), max(rows - 2, 0))
            g = np.float32(r - j)
            self.one = b.tab[j] if g == 0 else b.tab[j] + g * (b.tab[j + 1] - b.tab[j])
            self.offset = None
        else:
            r = np.clip(row, 0, rows - 1)
            j = np.minimum(r.astype(np.int64), rows - 2)
            self.offset = j * (N + 1)
            self.g = (r - j).astype(np.float32)
            self.flat = b.tab.ravel()

    def read(self, cycles: np.ndarray) -> np.ndarray:
        p = cycles * N
        i = p.astype(np.int64)
        f = (p - i).astype(np.float32)
        i &= N - 1
        if self.offset is None:
            a = self.one.take(i)
            a += f * (self.one.take(i + 1) - a)
            return a
        i += self.offset
        a = self.flat.take(i)
        a += f * (self.flat.take(i + 1) - a)
        i += N + 1
        b = self.flat.take(i)
        b += f * (self.flat.take(i + 1) - b)
        a += self.g * (b - a)
        return a


# ---- envelopes and notes -------------------------------------------------------------------------------------------------

def rise(t: np.ndarray, seconds: float) -> np.ndarray:
    """0 to 1 over ``seconds``, without a corner at either end."""
    return 0.5 - 0.5 * np.cos(np.pi * np.clip(t / seconds, 0.0, 1.0))


def fall(t: np.ndarray, decay: float, sustain: float = 0.0, after: float = 0.0) -> np.ndarray:
    """1 until ``after``, then down towards ``sustain``; 40 dB of the way is gone after ``decay`` seconds."""
    return sustain + (1.0 - sustain) * np.exp(-np.maximum(t - after, 0.0) * (4.6 / decay))


@dataclass
class Note:
    rate: int
    start: float              # seconds in the part
    pitch: float              # MIDI, fractions allowed
    slide_from: float         # the pitch it slides from (itself when it does not)
    glide: float
    hold: float               # seconds the key is down
    release: float
    velocity: float
    rng: np.random.Generator

    def __post_init__(self):
        self.n = int(round((self.hold + self.release) * self.rate)) + 1
        self.t = np.arange(self.n) / self.rate
        self.f0 = float(hz(self.pitch))

    def top_hz(self, vibrato_cents: float = 0.0, detune_cents: float = 0.0) -> float:
        """The highest frequency the note reaches: what its table may carry is set by this."""
        high = max(self.pitch, self.slide_from) if self.glide > 0 else self.pitch
        return float(hz(high + (abs(vibrato_cents) + abs(detune_cents)) / 100.0))

    def cycles(self, vibrato: np.ndarray | None = None) -> np.ndarray:
        """Periods passed at every frame; ``vibrato`` in cents."""
        sliding = self.glide > 0 and self.slide_from != self.pitch
        if not sliding and vibrato is None:
            return self.t * self.f0
        semis = np.full(self.n, self.pitch)
        if sliding:
            semis += (self.slide_from - self.pitch) * (1.0 - rise(self.t, self.glide))
        if vibrato is not None:
            semis += vibrato / 100.0
        f = hz(semis)
        return np.concatenate([[0.0], np.cumsum(f[1:] + f[:-1])]) / (2 * self.rate)          # trapezoids: the same phase at any rate

    def vibrato(self, cents: float, rate_hz: float, after: float = 0.25) -> np.ndarray | None:
        if cents <= 0:
            return None
        return cents * rise(self.t - after, 0.35) * np.sin(2 * np.pi * rate_hz * np.maximum(self.t - after, 0.0))

    def gate(self) -> np.ndarray:
        """1 while the key is down, then to exactly 0 over the release."""
        u = np.clip((self.t - self.hold) / (self.n / self.rate - 1 / self.rate - self.hold + 1e-12), 0.0, 1.0)
        return (1.0 - u) ** 3

    def loud(self) -> float:
        """Velocity as a gain: 1 is 0 dB, 0.5 is 9 dB down."""
        return 10.0 ** ((self.velocity - 1.0) * 0.9)


def pan_gains(pan: float) -> tuple[float, float]:
    a = (np.clip(pan, -1, 1) + 1) * np.pi / 4
    return float(np.cos(a)), float(np.sin(a))


def unison(reader: Reader, cycles: np.ndarray, voices: list, phases: np.ndarray) -> np.ndarray:
    """``voices``: ``(cents off, pan, gain)`` each. Returns (frames, 2) float32."""
    out = np.zeros((len(cycles), 2), np.float32)
    for (cents, pan, gain), phase in zip(voices, phases):
        y = reader.read(cycles * 2.0 ** (cents / 1200.0) + phase)
        left, right = pan_gains(pan)
        out[:, 0] += np.float32(gain * left) * y
        out[:, 1] += np.float32(gain * right) * y
    return out


def noise(note: Note, low: float, high: float, channels: int = 2) -> np.ndarray:
    """Seeded noise between two frequencies, (frames, channels) float32 of about unit strength."""
    x = note.rng.standard_normal((note.n, channels)).astype(np.float32)
    high = min(high, 0.45 * note.rate)
    y = sosfilt(butter(2, [low, high], "band", fs=note.rate, output="sos"), x, axis=0)
    return (y / np.sqrt(2 * (high - low) / note.rate)).astype(np.float32)


# ---- levels ------------------------------------------------------------------------------------------------------------

LEVEL_T = np.linspace(0.003, 0.4, 24)          # the times at which a note's loudness is summed


@lru_cache(maxsize=1)
def _k_curve() -> tuple[np.ndarray, np.ndarray]:
    f = np.geomspace(10.0, 22000.0, 400)
    h = np.ones_like(f)
    for b, a, g in k_filters(44100):
        h *= np.abs(g * freqz(b, a, worN=f, fs=44100)[1])
    return np.log(f), h * h


def k_power(f: np.ndarray) -> np.ndarray:
    x, y = _k_curve()
    return np.interp(np.log(np.maximum(f, 10.0)), x, y)


def partial_gain(target_db: float, freqs: np.ndarray, amps: np.ndarray) -> float:
    """Gain that puts a sum of sines (``amps``: (times, partials), one channel each side) at ``target_db`` K-weighted."""
    p = float(np.mean(np.sum(amps.astype(np.float64) ** 2 / 2 * k_power(freqs)[None, :], axis=1)))
    return 10.0 ** (target_db / 20.0) / np.sqrt(p + 1e-20)


def table_gain(target_db: float, banks: list, f0: float, voices: list, phases: np.ndarray, env: np.ndarray | None = None,
               held: bool = False) -> float:
    """Gain that puts a note at ``target_db`` K-weighted over its first 0.4 s. ``banks``: ``(bank, row at LEVEL_T,
    strength at LEVEL_T)`` of every table layer. The first eight harmonics of the unison voices are added with their phases
    (near-unison voices beat slowly, so their sum is not the sum of their powers). ``held``: a long sound, levelled for what
    it is on average over its beating (the sum of the voices' powers)."""
    k = max(b.amp.shape[1] for b, _, _ in banks)
    amp = np.zeros((len(LEVEL_T), k))
    for b, row, strength in banks:
        row = np.clip(np.broadcast_to(row, LEVEL_T.shape), 0, len(b.amp) - 1)
        j = np.minimum(row.astype(int), max(len(b.amp) - 2, 0))
        g = (row - j)[:, None]
        a = b.amp[j] * (1 - g) + b.amp[np.minimum(j + 1, len(b.amp) - 1)] * g
        amp[:, :a.shape[1]] += a * np.broadcast_to(strength, LEVEL_T.shape)[:, None]
    gains = np.array([pan_gains(pan) for _, pan, _ in voices]) * np.array([g for _, _, g in voices])[:, None]
    ratio = 2.0 ** (np.array([c for c, _, _ in voices]) / 1200.0)
    factor = np.full((len(LEVEL_T), k), float(np.sum(gains ** 2)))
    low = 0 if held else min(8, k)
    turn = 2 * np.pi * np.arange(1, low + 1)[None, :, None] * (f0 * LEVEL_T[:, None, None] * ratio[None, None, :] + np.asarray(phases)[None, None, :])
    factor[:, :low] = (np.abs(np.exp(1j * turn) @ gains) ** 2).sum(axis=2)
    power = (amp ** 2 / 2 * factor) @ k_power(np.arange(1, k + 1) * f0)
    if env is not None:
        power = power * env ** 2
    return 10.0 ** (target_db / 20.0) / np.sqrt(float(np.mean(power)) + 1e-20)


# ---- parts -------------------------------------------------------------------------------------------------------------

def part(events, rate: int, values: dict, voice: Callable, name: str) -> np.ndarray:
    """A whole part: ``voice(note, values) -> (note.n, 2)`` for every event. With a ``glide`` above 0 the sound is played as
    one voice: a note that begins before the one before it has ended slides from its pitch (the score's rule), and a new note
    cuts the one before (notes that start together are a chord and do neither)."""
    glide = float(values.get("glide", 0.0))
    release = max(float(values.get("release", 0.1)), 0.008)
    events = sorted(events, key=lambda e: (e.start, e.pitch, e.nth))
    plan, before = [], None
    for i, e in enumerate(events):
        hold, out, slide_from = max(e.length, 0.01), release, e.pitch
        if glide > 0:
            if before is not None and e.start - before.start > 0.03 and before.start + before.length > e.start + 1e-4:
                slide_from = before.pitch
            after = next((x for x in events[i + 1:] if x.start - e.start > 0.03), None)
            if after is not None and after.start < e.start + hold + 0.02:
                hold, out = after.start - e.start, 0.02
            before = e
        plan.append((e, slide_from, hold, out))
    if not plan:
        return np.zeros((0, 2), np.float32)
    frames = max(int(round(e.start * rate)) + int(round((hold + out) * rate)) + 1 for e, _, hold, out in plan)
    mix = np.zeros((frames, 2), np.float32)
    for e, slide_from, hold, out in plan:
        note = Note(rate, e.start, float(e.pitch), float(slide_from), glide, hold, out, float(np.clip(e.velocity, 0, 1)),
                    rng(name, e.nth, round(float(e.pitch), 3)))
        y = voice(note, values)
        at = int(round(e.start * rate))
        if at < 0:
            y, at = y[-at:], 0
        mix[at:at + len(y)] += y
    return no_click(finish(mix, rate), rate, [e.start for e, _, _, _ in plan])


def no_click(mix: np.ndarray, rate: int, starts, over_db: float = CLICK_DB) -> np.ndarray:
    """Notes struck together may not make a click: no sample more than ``over_db`` over the loudest 10 ms of its own note or
    chord (``starts``: when they are struck, seconds). A sample that would be is turned down over a few milliseconds."""
    wide, half = int(0.01 * rate), int(0.001 * rate)
    edges = [0]
    for at in sorted(max(int(round(s * rate)), 0) for s in starts):
        if at - edges[-1] >= wide:
            edges.append(at)
    energy = np.concatenate([[0.0], np.cumsum((mix.astype(np.float64) ** 2).mean(axis=1))])
    peak = np.abs(mix).max(axis=1)
    need = np.ones(len(mix))
    for a, b in zip(edges, edges[1:] + [len(mix)]):
        if b - a < wide:
            continue
        loud = np.sqrt(max((energy[a + wide:b + 1] - energy[a:b + 1 - wide]).max() / wide, 0.0))
        need[a:b] = np.minimum(1.0, loud * 10 ** (over_db / 20) / np.maximum(peak[a:b], 1e-12))
    if need.min() >= 1.0:
        return mix
    gain = uniform_filter1d(minimum_filter1d(need, 4 * half + 1), 2 * half + 1)       # smooth, and never above ``need``
    return mix * gain.astype(np.float32)[:, None]


def finish(mix: np.ndarray, rate: int) -> np.ndarray:
    """Mono low end, and no clipping."""
    if len(mix) > 64:
        mid = (mix[:, 0] + mix[:, 1]) * 0.5
        side = (mix[:, 0] - mix[:, 1]) * 0.5
        side = sosfilt(butter(6, MONO_HZ, "high", fs=rate, output="sos"), side).astype(np.float32)
        mix = np.stack([mid + side, mid - side], axis=1)
        k = min(int(0.0015 * rate), len(mix))          # the filter may still be ringing where the part is cut off
        mix[-k:] *= rise(np.arange(k)[::-1] / rate, 0.0015).astype(np.float32)[:, None]
    peak = float(np.max(np.abs(mix))) if len(mix) else 0.0
    if peak > PEAK:
        mix = mix * np.float32(PEAK / peak)
    return mix.astype(np.float32)
