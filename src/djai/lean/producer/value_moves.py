"""An instrument's own value moving over bars: a synth filter that opens through a build (DJAI-683).

A sound is ``make(events, rate, values)`` with one number a value, the same samples every time. So the same notes are played
at a few settings along the move ("stops") and crossfaded by the curve: no instrument changes, and nothing in the registry.
Only values of pitched sounds that change the tone may move. Values that change time or pitch (glide, detune, speed, drop, attack, release)
give two different waves, and a blend of them is not the sound in between.

Measured on 12 made basses and 26 made synth sounds (1 January 2027): a half-and-half of two settings a fifth of the range
apart, against the sound set halfway, differs by under -20 dB for 87 of the 90 values that may move; the brightness of
bass.reese (-16) and bass.festival and the vowel of lead.vocal (-19) are kept, as a sweep only passes that place. Drums and
recorded instruments were not measured and do not move. That compares waves; nobody has heard a move. The cost is one render
of the track a setting, 2 to 6.
"""
from __future__ import annotations

import math
from collections.abc import Callable, Sequence

import numpy as np

from .sound_registry import Event, Sound

TONE = ("brightness", "bright", "drive", "width", "movement", "metal", "resonance", "breath", "noise", "vowel")
NOT = {("bass.acid", "brightness"), ("bass.slap", "brightness"), ("bass.wobble", "brightness")}   # measured: -4 to -20 dB
MOST = 6                                                                                          # stops over a whole range


def may_move(sound: Sound, name: str) -> bool:
    return sound.kind == "notes" and sound.licence == "own synth" and name in sound.params and name in TONE and (sound.name, name) not in NOT


def stops(low: float, high: float, span: float, most: int = MOST) -> np.ndarray:
    """The settings to play for a move from ``low`` to ``high`` of a value whose whole range is ``span`` wide."""
    return np.linspace(low, high, 1 + math.ceil((high - low) / span * (most - 1) - 1e-9) if high - low > 1e-9 else 1)


def play(sound: Sound, events: Sequence[Event], rate: int, values: dict, name: str, curve: Callable[[int], np.ndarray],
         low: float, high: float) -> np.ndarray:
    """``sound.make`` with ``values[name]`` moving. ``curve(n)``: the value at each of the first ``n`` frames of the result;
    ``low`` and ``high``: the least and the most it reaches."""
    if not may_move(sound, name):
        can = ", ".join(p for p in sound.params if may_move(sound, p)) or "nothing"
        raise ValueError(f"{sound.name}: {name!r} cannot move; what can: {can}")
    at = stops(low, high, sound.params[name].high - sound.params[name].low)
    out = np.zeros((0, 2), np.float32)
    for value, alone in zip(at, np.eye(len(at))):      # one at a time: a long track at 6 stops is not held 6 times
        x = np.asarray(sound.make(events, rate, {**values, name: float(value)}), np.float32)
        if len(at) > 1:
            x = x * np.interp(curve(len(x)), at, alone).astype(np.float32)[:, None]
        if len(x) > len(out):
            out = np.concatenate((out, np.zeros((len(x) - len(out), 2), np.float32)))
        out[:len(x)] += x
    return out
