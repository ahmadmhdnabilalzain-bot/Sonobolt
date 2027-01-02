"""The signal tools the made basses are built of (``sounds_bass``): band-limited oscillators with their filter built in,
a drive without fold-back, and the one voice model for notes that glide into each other.

**Oscillators.** A saw or square is read from single cycles made by an inverse FFT, so no harmonic lies above ``TOP_HZ``.
The low-pass is not run over the signal: each harmonic is weighted (gain and phase) with the response of an analogue
low-pass prototype, once for each of 12 cutoff positions an octave, and a moving cutoff blends the two nearest cycles.
A cutoff is therefore given as a harmonic number (cutoff in Hz / the note's frequency).

**Drive** is the one thing that makes new harmonics, so it alone runs at four times the rate and is filtered on the way down.

**Voices.** A ``Line`` is one note, or several slid into each other: one phase that never jumps, one pitch track.

Limits: the filter has no memory of its own (it follows its envelope, it cannot ring on or self-oscillate), and inside one
line the highest note decides how many harmonics there are.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, firwin, resample_poly, sosfilt

TOP_HZ = 18000.0
SIZE = 4096                          # samples of one stored cycle
LOWEST, STEPS, ROWS = 0.5, 12, 133   # cutoff positions: harmonic 0.5 to 1024
CUT_S = 0.004                        # a note is faded out over this before the next one starts
CLOSE_S = 0.04                       # a note that ends by itself settles to exactly 0 over this, what the filters hold and all

_AA = firwin(193, 20500, fs=4 * 44100, window=("kaiser", 9.0))      # the way up and down round the drive
_CYCLES: dict[tuple, tuple[np.ndarray, np.ndarray]] = {}


def hz(midi):
    return 440.0 * 2.0 ** ((np.asarray(midi, np.float64) - 69.0) / 12.0)


# ---- oscillator -------------------------------------------------------------------------------------------------------

def _spectrum(shape: str, k: np.ndarray) -> np.ndarray:
    """Sine-series amplitudes of the harmonics ``k``. A trailing "-" leaves the fundamental out (a clean sub carries it)."""
    base = shape.rstrip("-")
    if base == "saw":
        a = (2 / np.pi) / k
    elif base == "square":
        a = (4 / np.pi) / k * (k % 2)
    else:
        raise ValueError(f"no shape {shape!r}")
    if shape.endswith("-"):
        a = np.where(k == 1, 0.0, a)
    return a


def _low_pass(x: np.ndarray, poles: int, q: float) -> np.ndarray:
    """Complex response at ``x`` = frequency / cutoff: 2 poles resonant, 3 with a plain pole after, 4 with a flat pair."""
    h = 1.0 / (1.0 - x * x + 1j * x / q)
    if poles == 3:
        h = h / (1.0 + 1j * x / 1.5)
    elif poles == 4:
        h = h / (1.0 - x * x + 1j * x / 0.6)
    return h


def _cycles(shape: str, poles: int, q: float, top: int, rows: np.ndarray) -> np.ndarray:
    """The stored cycles of one filtered wave, a row a cutoff position; the rows asked for are made on first use."""
    key = (shape, poles, q, top)
    if key not in _CYCLES:
        _CYCLES[key] = (np.zeros((ROWS, SIZE + 1), np.float32), np.zeros(ROWS, bool))
    table, made = _CYCLES[key]
    new = rows[~made[rows]]
    if len(new):
        k = np.arange(1, top + 1, dtype=np.float64)
        x = k[None, :] / (LOWEST * 2.0 ** (new[:, None] / STEPS))
        spec = np.zeros((len(new), SIZE // 2 + 1), complex)
        spec[:, 1:top + 1] = -0.5j * SIZE * _spectrum(shape, k) * _low_pass(x, poles, q)
        table[new, :SIZE] = np.fft.irfft(spec, SIZE, axis=1)
        table[new, SIZE] = table[new, 0]
        made[new] = True
    return table


def osc(phase: np.ndarray, cutoff, shape: str, fmax: float, rate: int, poles: int = 4, q: float = 1.3) -> np.ndarray:
    """``phase`` in cycles, ``cutoff`` as a harmonic number (a number or one a sample), ``fmax`` the highest frequency the
    phase runs at."""
    if not len(phase):
        return np.zeros(0)
    top = max(1, int(min(TOP_HZ, 0.45 * rate) / fmax))
    if top >= 8:
        top = int(2.0 ** (np.floor(4 * np.log2(top)) / 4))      # a few sizes, so the cycles are shared
    top = min(top, SIZE // 4)
    at = np.clip(np.log2(np.maximum(cutoff, LOWEST) / LOWEST) * STEPS, 0, ROWS - 1.001)
    at = np.broadcast_to(at, phase.shape)
    row = at.astype(np.int32)
    blend = (at - row).astype(np.float32)
    table = _cycles(shape, poles, round(float(q), 2), top, np.arange(int(row.min()), int(row.max()) + 2))
    pos = (phase % 1.0) * SIZE
    i = pos.astype(np.int64)
    f = (pos - i).astype(np.float32)
    i = np.minimum(i, SIZE - 1) + row * np.int64(SIZE + 1)
    flat = table.reshape(-1)
    a = flat[i] + f * (flat[i + 1] - flat[i])
    i += SIZE + 1
    b = flat[i] + f * (flat[i + 1] - flat[i])
    return (a + blend * (b - a)).astype(np.float64)


def sine(phase: np.ndarray) -> np.ndarray:
    return np.sin(2 * np.pi * (phase % 1.0))


# ---- drive and filters ------------------------------------------------------------------------------------------------

def high_pass(x: np.ndarray, corner: float, rate: int, order: int = 2) -> np.ndarray:
    return sosfilt(butter(order, corner, "high", fs=rate, output="sos"), x) if len(x) else x


def drive(x: np.ndarray, amount: float, rate: int, bias: float = 0.0, push: float = 6.0) -> np.ndarray:
    """Soft clipping of a signal whose peak is about 1; ``amount`` 0 leaves it as it is. ``bias`` adds even harmonics."""
    if amount <= 0 or not len(x):
        return x
    gain = 1.0 + push * amount
    up = resample_poly(x, 4, 1, window=_AA)
    y = (np.tanh(gain * up + bias) - np.tanh(bias)) / np.tanh(gain)
    wet = resample_poly(y, 1, 4, window=_AA)[:len(x)]
    if bias:
        wet = high_pass(wet, 12.0, rate, 1)
    share = min(1.0, 4 * amount)
    return x + share * (wet - x)


# ---- voices -----------------------------------------------------------------------------------------------------------

@dataclass
class Line:
    rate: int
    at: int                                       # first frame in the part
    n: int                                        # frames, release tail included
    notes: tuple                                  # (start, key up, pitch, velocity), frames from ``at``
    close: float = CUT_S                          # seconds of the fade that ends it

    def __post_init__(self):
        self.t = np.arange(self.n) / self.rate
        self.off = max(n[1] for n in self.notes)

    def segments(self):
        """``(first frame, frame after the last)`` from each note's start to the next one's. Every track is built a
        segment at a time, so that a long slid line costs no more than its length."""
        starts = [min(n[0], self.n) for n in self.notes] + [self.n]
        return zip(starts[:-1], starts[1:])

    def slide(self, values: list[float], seconds: float) -> np.ndarray:
        """A value a note as one track: each note after the first is reached in ``seconds``, fast at first, and then held
        exactly."""
        out = np.empty(self.n)
        span = max(int(max(seconds, 0.004) * self.rate), 2)
        tail = np.exp(-3.0)

        def left(frames):                          # share of the old value still there, ``frames`` after a note starts
            return (np.exp(-3.0 * np.minimum(frames, span) / span) - tail) / (1 - tail)

        before = values[0]
        for (a, b), value in zip(self.segments(), values):
            ramp = min(span, b - a)
            out[a:b] = value
            out[a:a + ramp] += (before - value) * left(np.arange(ramp))
            before = value + (before - value) * left(b - a)
        return out

    def pitch(self, glide: float) -> np.ndarray:
        return self.slide([n[2] for n in self.notes], glide)

    def level(self, glide: float = 0.01) -> np.ndarray:
        return self.slide([(n[3] / 0.8) ** 1.5 for n in self.notes], glide)

    def phase(self, freq: np.ndarray) -> np.ndarray:
        """Cycles; 0 at the line's start, so every note struck on its own starts alike. Summed by the trapezoid rule, so that
        a fast fall of pitch ends at the same phase at any rate."""
        out = np.zeros(len(freq))
        np.cumsum((freq[1:] + freq[:-1]) / (2 * self.rate), out=out[1:])
        return out

    def attack(self, seconds: float) -> np.ndarray:
        return 0.5 - 0.5 * np.cos(np.pi * np.clip(self.t / seconds, 0, 1))

    def release(self, seconds: float) -> np.ndarray:
        """1 while the key is held, then down to exactly 0 in ``seconds``."""
        return 0.5 + 0.5 * np.cos(np.pi * np.clip((self.t - self.off / self.rate) / seconds, 0, 1))

    def gate(self, attack: float, release: float) -> np.ndarray:
        return self.attack(attack) * self.release(release)

    def since_strike(self) -> np.ndarray:
        """Seconds since the last note start, for sounds that are struck again by a slid note."""
        out = np.empty(self.n)
        for a, b in self.segments():
            out[a:b] = self.t[:b - a]
        return out

    def struck(self, shape, blend: float = 0.003) -> np.ndarray:
        """``shape(seconds)`` begun again at every note, from the level it is at."""
        out, before = np.empty(self.n), None
        for a, b in self.segments():
            t = self.t[:b - a]
            part = shape(t)
            if before is not None:
                rise = np.clip(t / blend, 0, 1)
                part = part + (before[0] - part) * (1 - rise)
            out[a:b] = part
            if b > a:                              # the level where the next note finds it
                end = np.array([(b - a) / self.rate])
                now = shape(end)
                if before is not None:
                    now = now + (before[0] - now) * (1 - np.clip(end / blend, 0, 1))
                before = now
        return out


def lines(events, rate: int, tail: float, glides: bool) -> list[Line]:
    """The events as one-voice lines. A note that starts while the one before is held joins it when the sound glides;
    otherwise the one before is cut where the new one starts. Notes that start together all play."""
    notes = sorted((int(round(e.start * rate)), int(round((e.start + e.length) * rate)), float(e.pitch), float(e.velocity)) for e in events)
    groups: list[list[tuple]] = []
    for note in notes:
        if glides and groups:
            held = max(n[1] for n in groups[-1])
            if groups[-1][-1][0] < note[0] < held - int(0.002 * rate):
                groups[-1].append(note)
                continue
        groups.append([note])
    starts = [g[0][0] for g in groups]
    out, after = [], None
    for i in range(len(groups) - 1, -1, -1):
        group, at = groups[i], starts[i]
        if i + 1 < len(groups) and starts[i + 1] > at:
            after = starts[i + 1]
        end = max(n[1] for n in group) + int(round((tail + CLOSE_S) * rate))
        cut = after is not None and after < end                            # never past the next note's start
        n = max((after if cut else end) - at, 1)
        out.append(Line(rate, at, n, tuple((s - at, e - at, p, v) for s, e, p, v in group), CUT_S if cut else CLOSE_S))
    return out[::-1]
