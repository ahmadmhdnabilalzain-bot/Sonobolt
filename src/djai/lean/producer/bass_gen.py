"""The sub, 808 and bass generator (DJAI-683): one voice made of a tuned sub, harmonics a small speaker can play, a click
on the strike and a little width above the low end, in nine families. All our own synthesis; registered by ``sounds_bass``.

* **Sub.** A sine on the note, mono. It falls into the note from above at the start and starts at phase 0 on every strike,
  so a kick and this bass add up the same way each time. Quarter tones and slides are exact.
* **Harmonics.** For the driven families the drive is worked out on one cycle and the fundamental taken out, so the
  sub under it stays a clean sine, nothing can alias and nothing beats: tape (soft), tube (lopsided, even harmonics),
  clip (hard) and fold. Reese, donk, log drum and Latin pluck make their upper part their own way.
* **Click.** A few fixed sine waves between 1.5 and 5.5 kHz, gone in milliseconds.

The knobs: ``weight`` (sub against the rest), ``grit`` (drive and how much of the upper part), ``punch`` (pitch fall,
snap and click), ``length`` (seconds to fall 20 dB), ``slide`` (seconds from one note into an overlapping one), ``width``.
Ducking under the kick is the score's ``duck``; this voice does not know where the kick is.

Limits: the drive is worked out at one level, so it does not clean up as the note dies as a real one would (two drive
amounts are blended instead); nothing here was matched to a record or heard.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, sosfilt

from .bass_dsp import Line, high_pass, hz, osc, sine

TOP_HZ = 6000.0                 # no harmonic of the driven part above this
DONK_TOP_HZ = 290.0                # the club finish saturates the bass: the knock is cut this low so it stays unboxed after it
OCTAVES_AND_FIFTHS = (2, 3, 4, 6, 8, 12, 16)     # the harmonics that are no third and no seventh over the note
CYCLE = 4096
_TABLES: dict[tuple, np.ndarray] = {}


@dataclass(frozen=True)
class Family:
    name: str
    words: str
    upper: str                  # "drive", "reese", "donk", "log" or "pluck"
    shape: str                  # the drive's curve
    drop: float                 # semitones it falls from at punch 1
    fall: float                 # seconds of that fall
    release: float
    again: bool                 # a slid note is struck again
    low: float
    high: float
    weight: float = 0.6         # the knobs' usual settings
    grit: float = 0.35
    punch: float = 0.4
    length: float = 2.0
    slide: float = 0.08
    width: float = 0.2
    trim: float = 0.0           # dB off the common level, for a sound so short that level would take it far over full scale


FAMILIES = (
    Family("808_long", "Long 808: a tuned booming sine that falls into the note and rings, warm tape grit; trap, reggaeton and drops that need weight.",
           "drive", "tape", 12, 0.03, 0.05, False, 24, 55, grit=0.3, punch=0.5, length=2.5, slide=0.1),
    Family("808_punch", "Short punchy 808: a hard fall and a click into a short note, tube warmth; bouncing lines that must leave room between hits.",
           "drive", "tube", 24, 0.016, 0.04, False, 24, 55, grit=0.4, punch=0.8, length=0.45, slide=0.05, trim=-1.5),
    Family("808_drill", "Distorted 808 for trap and drill: clipped hard so the line is heard on a phone, long slides between notes.",
           "drive", "clip", 12, 0.025, 0.04, False, 24, 55, weight=0.82, grit=0.75, punch=0.45, length=1.6, slide=0.16),
    Family("sub_club", "Club sub: a steady deep sine with a soft fall and a little tape colour, held while the key is; house and club floors.",
           "drive", "tape", 5, 0.02, 0.03, False, 24, 55, weight=0.8, grit=0.25, punch=0.25, length=8.0, slide=0.06, width=0.1),
    Family("reese_wide", "Wide reese: two saws moving against each other high above a clean steady sub; long dark lines and breaks.",
           "reese", "tape", 4, 0.02, 0.05, False, 28, 55, weight=0.55, grit=0.5, punch=0.2, length=8.0, width=0.6),
    Family("donk", "FM donk: a short hollow knock that drops into the note and stops; bouncing off-beat house and hard house lines.",
           "donk", "tape", 14, 0.022, 0.03, True, 28, 60, weight=0.5, grit=0.55, punch=0.7, length=0.22, slide=0.03, trim=-9),
    Family("log_drum", "Amapiano log drum: a wooden knock falling onto a deep sine that rings; overlapping notes knock again and slide.",
           "log", "tape", 11, 0.014, 0.08, True, 28, 55, grit=0.45, punch=0.6, length=0.9, slide=0.07),
    Family("latin_pluck", "Plucked Latin bass: a round finger pluck whose top closes fast over a short sine; tumbao and dembow lines.",
           "pluck", "tape", 3, 0.012, 0.04, True, 28, 60, grit=0.5, punch=0.4, length=0.35, slide=0.02, trim=-1),
    Family("khaleeji", "Khaleeji bass line: a round sliding bass with a nasal middle, quarter tones in tune; Gulf pop and shaabi-like grooves.",
           "drive", "tube", 5, 0.02, 0.05, False, 28, 57, weight=0.65, grit=0.45, punch=0.35, length=1.2, slide=0.09),
)


def curve(shape: str, x: np.ndarray, amount: float) -> np.ndarray:
    if shape == "tape":
        gain = 1.0 + 6.0 * amount
        return np.tanh(gain * x) / np.tanh(gain)
    if shape == "tube":
        gain = 1.0 + 5.0 * amount
        return np.tanh(gain * x + 0.4) - np.tanh(0.4)
    if shape == "clip":
        return np.clip((1.0 + 7.0 * amount) * x, -1.0, 1.0)
    if shape == "fold":
        return np.sin((1.0 + 2.5 * amount) * np.pi / 2 * x)
    raise ValueError(f"no curve {shape!r}")


def harmonics(shape: str, amount: float, top: int, nasal: bool = False, hollow: float = 0.0) -> np.ndarray:
    """One cycle of the upper part of a sine on the note, harmonics 2 to ``top``, scaled so that the second harmonic's
    amplitude is 1: the driven sine's own beside a
    saw's (a symmetric curve alone makes only the odd ones, and the second and fourth are what a bass is heard by on a
    small speaker), softened above about 1 kHz (more grit, later)."""
    key = (shape, round(amount, 2), top, nasal, round(hollow, 2))
    if key not in _TABLES:
        angle = 2 * np.pi * np.arange(4 * CYCLE) / (4 * CYCLE)
        spec = np.fft.rfft(curve(shape, np.sin(angle), round(amount, 2)))[:CYCLE // 2 + 1] / 4
        k = np.arange(len(spec), dtype=np.float64)
        spec[:2] = 0
        spec[top + 1:] = 0
        saw = np.zeros_like(spec)
        saw[2:top + 1] = -0.5j * CYCLE / k[2:top + 1]
        spec = 0.5 * spec / max(float(np.linalg.norm(spec)), 1e-9) + saw / max(float(np.linalg.norm(saw)), 1e-9)
        spec[~np.isin(k, OCTAVES_AND_FIFTHS)] *= 1.0 - round(hollow, 2)
        pitch = TOP_HZ / max(top, 1)                                   # about the highest note these harmonics serve
        spec *= 1.0 / np.sqrt(1.0 + (k * pitch / (900.0 + 1800.0 * amount)) ** 4)
        if nasal:
            spec *= 1.0 + 0.6 * np.exp(-np.log2(np.maximum(k * pitch, 1) / 300.0) ** 2 / 0.35)
            spec *= 1.0 / np.sqrt(1.0 + (k * pitch / 500.0) ** 4)      # warm: 400 to 900 Hz stays down, or it is boxy
        cycle = np.fft.irfft(spec, CYCLE) * (CYCLE / 2) / max(float(np.abs(spec[2])), 1e-9) if top >= 2 else np.zeros(CYCLE)
        _TABLES[key] = np.append(cycle, cycle[0])
    return _TABLES[key]


def _read(cycle: np.ndarray, phase: np.ndarray) -> np.ndarray:
    at = (phase % 1.0) * CYCLE
    i = np.minimum(at.astype(np.int64), CYCLE - 1)
    return cycle[i] + (at - i) * (cycle[i + 1] - cycle[i])


def click(since: np.ndarray) -> np.ndarray:
    """The tick of a strike, peak about 1: the same fixed waves at every strike and at every sample rate."""
    n = int(np.searchsorted(since[:1 << 16], 0.02)) if len(since) else 0
    out = np.zeros(len(since))
    waves = np.random.default_rng(5)
    freqs, phases = waves.uniform(1500, 5500, 14), waves.uniform(0, 2 * np.pi, 14)
    starts = np.flatnonzero(np.concatenate(([True], np.diff(since) < 0))) if len(since) else []
    for a in starts:
        t = since[a:a + n]
        out[a:a + len(t)] = np.sin(2 * np.pi * freqs[:, None] * t + phases[:, None]).sum(axis=0) / 5.0 * np.exp(-t / 0.0035) * np.clip(t / 0.0004, 0, 1)
    return out


def voice(family: Family, line: Line, v: dict):
    rate, weight, grit, punch = line.rate, v["weight"], v["grit"], v["punch"]
    since = line.since_strike() if family.again else line.t
    settled = line.pitch(v["slide"])
    freq = hz(settled + punch * family.drop * np.exp(-since / family.fall))
    phase = line.phase(freq)
    fall = lambda t: np.exp(-t * np.log(10) / v["length"])
    ring = line.struck(fall) if family.again else fall(line.t)

    def burst(seconds: float) -> np.ndarray:           # 1 at a strike and gone; eased back in over 3 ms when struck again
        shape = lambda t: np.exp(-t / seconds)
        return line.struck(shape) if family.again else shape(line.t)

    snap = 1.0 + 0.8 * punch * burst(0.012)
    env = ring * line.gate(0.003, family.release) * snap
    note_top = float(hz(settled.max()))
    top = max(1, int(TOP_HZ / note_top))
    if top >= 8:
        top = int(2.0 ** (np.floor(4 * np.log2(top)) / 4))          # a few sizes, so the cycles are shared

    amount, nasal = 0.45 + 0.55 * grit, family.name == "khaleeji"
    level = 0.2 + 0.85 * grit                         # the second harmonic's amplitude; the sub's is about 0.8

    def locked(q: np.ndarray) -> np.ndarray:           # the upper part locked to the sub: harder at the strike
        soft, hard = (_read(harmonics(family.shape, a, top, nasal, v.get("hollow", 0.0)), q) for a in (0.5 * amount, amount))
        return soft + (hard - soft) * ring

    def upper(p: np.ndarray, detune: float = 1.0) -> np.ndarray:
        q = p * detune
        if family.upper == "drive":
            return level * locked(q)
        if family.upper == "reese":
            cut = (220 + 1100 * grit) / freq
            saws = (osc(q * 1.006, cut, "saw-", note_top * 1.5, rate, q=1.0)
                    + osc(q * 0.994 + 0.31, cut, "saw-", note_top * 1.5, rate, q=1.0))
            return (0.25 + 0.9 * grit) * high_pass(saws, 130, rate, 4) + 0.6 * level * locked(p)
        if family.upper == "pluck":
            cut = (180 + (500 + 2500 * grit) * burst(0.05)) / freq
            return (0.15 + 0.8 * grit) * high_pass(osc(q, cut, "saw-", note_top * 1.3, rate, q=1.4), 100, rate) + 0.5 * level * locked(p)
        sharp, slow, floor = (3.2, 0.05, 1.1) if family.upper == "donk" else (2.6, 0.03, 1.2)       # enough to keep a fifth harmonic
        index = floor + sharp * (0.3 + 0.7 * grit) * burst(slow)
        knock = np.sin(2 * np.pi * (q % 1.0) + index * sine(2 * q)) - sine(q)
        knock = high_pass(knock, 110, rate, 4)
        if family.upper == "donk":
            knock = sosfilt(butter(2, DONK_TOP_HZ, "lowpass", fs=rate, output="sos"), knock)      # hollow, not boxy
        return (0.25 + 0.9 * grit) * knock + 0.55 * level * locked(p)

    top_part = upper(phase)
    body = ((0.2 + 1.05 * weight) * sine(phase) + top_part) * env + 0.22 * punch * click(since) * line.gate(0.0005, family.release)
    side = None
    if v["width"] > 0:
        side = high_pass(v["width"] * 0.6 * (upper(phase + 0.13, 1.004) - top_part) * env, 200, rate, 8)
    level_now = line.level()
    return body * level_now, None if side is None else side * level_now
