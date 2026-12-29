"""Does a steady grid sit on the beats or half way between them? (DJAI-538, 662)

A line's place in the beat is set by the loudest hits, and in patterns with strong strokes between the beats that is the
off-beat. Here each witness says how much of what it hears falls on the grid's beats against the half way places: the low
drum, the high drum, where harmony changes, where bass notes start, where sung lines start, and a tracker's beats. A
witness speaks only when it leans clearly, and the grid is moved only when clearly more witnesses say so.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, sosfiltfilt

from .one_tempo import attacks
from .slips import readers

LEAN = 0.2                 # a witness speaks when one side holds this much more, as a share of both
SPEAKERS = 2               # witnesses needed for a side, and more than twice those for the other
SILENCE_BEATS = 1.5        # a sung line starts after this much silence of the voice


@dataclass(frozen=True)
class HalfBeat:
    verdict: str                       # "on", "off" (half a beat beside) or "not known"
    leans: dict[str, float]            # per witness: 1 all on the beats, -1 all half way


def _lean(on: float, off: float) -> float:
    return (on - off) / (on + off) if on + off > 0 else 0.0


def _near(times: np.ndarray, weights: np.ndarray, beat0: float, beat: float) -> float:
    half = ((np.asarray(times, float) - beat0) / beat) % 1.0
    on, off = (half < 0.2) | (half > 0.8), np.abs(half - 0.5) < 0.2
    return _lean(float(np.sum(weights[on])), float(np.sum(weights[off])))


def judge(leans: dict[str, float]) -> str:
    on = sum(v >= LEAN for v in leans.values())
    off = sum(v <= -LEAN for v in leans.values())
    if off >= SPEAKERS and off > 2 * on:
        return "off"
    return "on" if on >= SPEAKERS and on > 2 * off else "not known"


def read(parts: dict[str, np.ndarray], rate: int, beat0: float, beat: float, bars: int,
         tracked: np.ndarray | None = None) -> HalfBeat:
    """``parts``: stereo at ``rate`` (``beat_bass`` or ``drums``, ``bass``, ``other``, ``vocals``); ``beat0`` and ``beat``
    in seconds; ``tracked``: a tracker's beat times."""
    rows = readers(parts, rate, beat0, beat, bars)
    leans = {}
    for name in ("low", "high"):
        leans[name] = _lean(float(rows[name][:, ::2].sum()), float(rows[name][:, 1::2].sum()))
    change = rows["harmony"] - rows["harmony"].min()
    leans["harmony"] = _lean(float(change[:, ::2].sum()), float(change[:, 1::2].sum()))
    if "bass" in parts:
        leans["bass"] = _near(*attacks(parts["bass"], rate), beat0, beat)
    if "vocals" in parts:
        mono = np.abs(sosfiltfilt(butter(2, 20, "low", fs=rate, output="sos"), np.abs(parts["vocals"]).mean(axis=1)))
        sung = mono > 0.1 * (np.percentile(mono, 95) + 1e-9)
        quiet = int(SILENCE_BEATS * beat * rate)
        starts = np.flatnonzero(sung[1:] & ~sung[:-1]) + 1
        fresh = np.array([s for s in starts if s > quiet and not sung[s - quiet : s].any()])
        if len(fresh) >= 4:
            leans["voice"] = _near(fresh / rate, np.ones(len(fresh)), beat0, beat)
    if tracked is not None and len(tracked):
        leans["tracker"] = _near(tracked, np.ones(len(tracked)), beat0, beat)
    leans = {k: round(float(v), 3) for k, v in leans.items()}
    return HalfBeat(judge(leans), leans)
