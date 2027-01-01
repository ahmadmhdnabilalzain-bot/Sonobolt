"""The sounds of a build-up, on Surge XT through ``surge_door`` (DJAI-683, board rows 4 and 21): a riser in key, a falling
sweep, swelling strings, a pulsing chord whose filter opens, a sub drop. Left out where Surge is not installed.

A note's LENGTH is the length of the gesture, and its pitch is the note of the key: a riser ends ON it, a sweep and a drop
start on it. So each note (or chord: notes that start and end together) is rendered by itself, its pitch and filter moving
over just that time. **Nobody has heard any of these sounds.**
"""
from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import replace

import numpy as np

from . import surge_door as door
from . import surge_fx as fx
from .sound_registry import Event, Param, Sound, register
from .sounds_surge import QUICK, _envelope, _filter, _finish, _saw, _sine

CUTOFF = "A Filter 1 Cutoff"


def _gestures(events: Sequence[Event]) -> list[list[Event]]:
    """The notes that start and end together, in the order they start."""
    out: dict = {}
    for e in sorted(events, key=lambda e: (e.start, e.length, e.pitch, e.nth)):
        out.setdefault((round(e.start, 4), round(e.length, 4)), []).append(e)
    return list(out.values())


def _decibels(points: Sequence[tuple[float, float]], frames: int, rate: int) -> np.ndarray:
    """A gain per frame from ``(seconds, dB)`` points, as (frames, 1)."""
    at = np.arange(frames) / rate
    return (10.0 ** (np.interp(at, [p[0] for p in points], [p[1] for p in points]) / 20.0)).astype(np.float32)[:, None]


def _render(gesture: list[Event], rate: int, values: dict, ramps: dict, seed: int = 683) -> np.ndarray:
    notes = [replace(e, start=0.0) for e in gesture]
    return door.play(notes, rate, None, values, ramps=ramps, seed=seed)


HOLD = 0.08          # this share of a gesture sits on the written note: a riser's end, a sweep's and a drop's start


def _moving(length: float, semitones: Callable[[float], float], at_end: bool) -> list[tuple[float, float]]:
    """Bend points: ``semitones(x)`` for x from 0 to 1 over the moving part, the note held for ``HOLD`` at one end."""
    first, last = (0.0, 1.0 - HOLD) if at_end else (HOLD, 1.0)
    points = [(length * (first + (last - first) * x), semitones(x)) for x in np.linspace(0, 1, 9)]
    return [*points, (length, points[-1][1])] if at_end else [(0.0, points[0][1]), *points]


def _stop(y: np.ndarray, rate: int, seconds: float, release: float) -> np.ndarray:
    """``y`` until ``seconds``, then gone over ``release``."""
    end = int((seconds + release) * rate)
    y = y[:end].copy()
    at = int(seconds * rate)
    if len(y) > at:
        y[at:] *= np.linspace(1.0, 0.0, len(y) - at, dtype=np.float32)[:, None] ** 2
    return y


def _place(parts: list[tuple[float, np.ndarray]], rate: int) -> np.ndarray:
    if not parts:
        return np.zeros((0, 2), np.float32)
    frames = max(int(round(start * rate)) + len(y) for start, y in parts)
    mix = np.zeros((frames, 2), np.float32)
    for start, y in parts:
        at = int(round(start * rate))
        mix[at:at + len(y)] += y
    return mix


def _loud(velocity: float) -> float:
    return 10.0 ** ((velocity - 1.0) * 0.5)          # 0.3 is 7 dB under 1


STACK = _saw(1, 7, 0.25) | _saw(2, 4, 0.18, 0.5, octave=1)
NOISE = {"A Osc 1 Mute": 1.0, "A Noise Mute": 0.0, "A Noise Volume": 0.8}
HELD = _envelope("Amp", QUICK, -1, 1.0, -4)


def _riser(gesture, rate, v):
    length = gesture[0].length
    span = v["span"]
    # the pitch climbs faster towards its end, and is on the written note for the last of it
    climb = _moving(length, lambda x: -span * (1.0 - x ** 1.6), at_end=True)
    opening = [(0.0, -4.0 + 24 * (v["brightness"] - 0.5)), (length, 52.0 + 24 * (v["brightness"] - 0.5))]
    tone = _render(gesture, rate, STACK | _filter(0, 0, 0.35) | HELD, {"Bend": climb, CUTOFF: opening})
    air = _render(gesture[:1], rate, NOISE | _filter(0, 0, 0.5) | HELD,
                  {CUTOFF: [(0.0, 5.0), (length, 58.0)]}, seed=684)
    n = max(len(tone), len(air))
    y = np.zeros((n, 2), np.float32)
    y[:len(tone)] += tone
    y[:len(air)] += np.float32(v["noise"]) * air
    y *= _decibels([(0.0, -24.0), (length * 0.5, -12.0), (length, 0.0)], n, rate)
    return _stop(y, rate, length, 0.03)


def _sweep(gesture, rate, v):
    length = gesture[0].length
    fall = _moving(length, lambda x: -v["span"] * x ** 0.6, at_end=False)
    closing = [(0.0, 55.0 + 24 * (v["brightness"] - 0.5)), (length, 0.0)]
    tone = _render(gesture, rate, STACK | _filter(0, 0, 0.3) | HELD, {"Bend": fall, CUTOFF: closing})
    air = _render(gesture[:1], rate, NOISE | _filter(0, 0, 0.4) | HELD, {CUTOFF: [(0.0, 60.0), (length, 8.0)]}, seed=684)
    n = max(len(tone), len(air))
    y = np.zeros((n, 2), np.float32)
    y[:len(tone)] += np.float32(1.0 - 0.5 * v["noise"]) * tone
    y[:len(air)] += np.float32(v["noise"]) * air
    y *= _decibels([(0.0, 0.0), (length * 0.6, -9.0), (length, -30.0)], n, rate)
    return _stop(y, rate, length, 0.2)


def _swell(gesture, rate, v):
    length = gesture[0].length
    opening = [(0.0, 14.0 + 24 * (v["brightness"] - 0.5)), (length, 48.0 + 24 * (v["brightness"] - 0.5))]
    bow = _envelope("Amp", -3, -1, 1.0, -2)
    y = _render(gesture, rate, _saw(1, 8, 0.2) | _saw(2, 4, 0.16, 0.45, octave=1) | _filter(0, 0, 0.05) | bow, {CUTOFF: opening})
    y = y * _decibels([(0.0, -26.0), (length * 0.6, -11.0), (length, 0.0)], len(y), rate)
    return _stop(y, rate, length, 0.12)


def _pulse(gesture, rate, v):
    length = gesture[0].length
    opening = [(0.0, -6.0), (length, 44.0 + 24 * (v["brightness"] - 0.5))]
    y = _render(gesture, rate, STACK | _filter(0, 0, 0.3) | HELD, {CUTOFF: opening})
    # each pulse: 3 ms up, held for half of its time, 12 ms down
    period = 1.0 / v["pulses"]
    t = np.arange(len(y)) / rate
    phase = np.mod(t, period)
    on = np.clip(phase / 0.003, 0, 1) * np.clip((period * 0.55 - phase) / 0.012 + 1, 0, 1)
    y = y * on.astype(np.float32)[:, None] * _decibels([(0.0, -6.0), (length, 0.0)], len(y), rate)
    return _stop(y, rate, length, 0.03)


def _drop(gesture, rate, v):
    length = gesture[0].length
    fall = _moving(length, lambda x: -v["span"] * x ** 0.7, at_end=False)
    y = _render(gesture[:1], rate, _sine(1) | HELD, {"Bend": fall})
    y = y * _decibels([(0.0, 0.0), (length * 0.7, -4.0), (length, -18.0)], len(y), rate)
    return _stop(y, rate, length, 0.06)


def _finished(name: str, y: np.ndarray, rate: int, v: dict) -> np.ndarray:
    if name == "drop.sub":
        mono = fx.saturate(y, 5.0).mean(axis=1, keepdims=True)
        return np.repeat(mono, 2, axis=1).astype(np.float32)
    y = fx.highpass(y, rate, 160)
    y = fx.shelf(y, rate, 4000, 3.0)
    y = fx.chorus(y, rate, 0.4 * v["width"])
    y = fx.widen(y, rate, 0.25 * v["width"])
    seconds, wet = (2.4, -12) if name == "swell.strings" else (1.2, -16)
    return fx.reverb(y, rate, seconds, wet)


def _add(name: str, words: str, one, params: dict, low: float, high: float) -> None:
    def make(events, rate, values):
        full = {k: float(values.get(k, p.default)) for k, p in params.items()}
        parts = [(g[0].start, one(g, rate, full) * np.float32(_loud(max(e.velocity for e in g)))) for g in _gestures(events)]
        if not parts:
            return np.zeros((0, 2), np.float32)
        return _finish(_finished(name, _place(parts, rate), rate, full), rate)

    register(Sound(name=name, kind="notes", role="fx", words=words, make=make, licence="own synth", low=low, high=high,
                   params=params, ready=door.ready, needs="surge"))


def _common(**more) -> dict:
    return {"brightness": Param(0.0, 1.0, 0.5, "darker to brighter"), "width": Param(0.0, 1.0, 0.7, "mono to wide"), **more}


def _span(default: float) -> Param:
    return Param(2.0, 24.0, default, "semitones the pitch moves")


_add("riser.pitched", "pitched riser in key: a detuned stack and noise that climb for as long as the note is held and land on it, "
     "opening and growing; put its note's end on the drop. Measured, nobody has heard it", _riser,
     _common(span=_span(12), noise=Param(0.0, 1.0, 0.5, "how much noise")), 36, 84)
_add("sweep.down", "falling sweep in key: starts on the note and falls while it closes and fades, for the bar after a drop or "
     "into a break. Measured, nobody has heard it", _sweep,
     _common(span=_span(19), noise=Param(0.0, 1.0, 0.5, "tone to noise")), 36, 84)
_add("swell.strings", "strings that swell from almost nothing to full over the note while their filter opens, for the last bars "
     "before a drop; chords welcome. Measured, nobody has heard it", _swell, _common(), 43, 88)
_add("pulse.opening", "a chord that pulses while its filter opens over the note, for build-ups; pulses a second: bpm/30 are "
     "eighths, bpm/15 sixteenths. Measured, nobody has heard it", _pulse,
     _common(pulses=Param(1.0, 16.0, 4.2, "pulses a second")), 43, 84)
_add("drop.sub", "sub drop: a plain mono sine from the note down, for the first beat of a break or a drop. Measured, nobody has "
     "heard it", _drop, {"span": _span(24)}, 28, 60)
