"""Which beat of the bar is beat one, from all of a song's evidence together (DJAI-538).

Read once for the whole song: where harmony changes and bass notes start, how the low and the high hits share the four
beats (a kick on one and three against a clap on two and four tells which pair holds beat one), where sung lines start,
and a tracker's downbeats. Each evidence gives every beat of the bar a share; the beat with the most in all is beat one.
A small margin, or only one evidence for it, is "not known".
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, sosfiltfilt

from .one_tempo import attacks
from .slips import readers

BEATS = 4
MARGIN = 0.12              # the best beat must lead the next by this much of the evidence
BACKERS = 2                # ... and be the first choice of this many evidences
SILENCE_BEATS = 1.5        # a sung line starts after this much silence of the voice


@dataclass(frozen=True)
class BeatOne:
    shift: int                       # beats after the present bar line at which beat one is heard (0: it is there)
    margin: float
    known: bool
    first_choices: dict[str, int]
    leads: dict[str, float]          # how far above an even share each of those choices stands


def _shares(weights: np.ndarray) -> np.ndarray:
    """Each beat's share of an evidence, less an even share: nothing said adds nothing."""
    total = weights.sum()
    return weights / total - 1 / BEATS if total > 0 else np.zeros(BEATS)


def _by_beat(times: np.ndarray, weights: np.ndarray, beat0: float, beat: float) -> np.ndarray:
    u = (np.asarray(times, float) - beat0) / beat
    at = np.round(u)
    near = (np.abs(u - at) < 0.25) & (at >= 0)
    return np.bincount(at[near].astype(int) % BEATS, weights=np.asarray(weights, float)[near], minlength=BEATS)


def read(parts: dict[str, np.ndarray], rate: int, beat0: float, beat: float, bars: int,
         downbeats: np.ndarray | None = None) -> BeatOne:
    """``parts``: stereo at ``rate`` (``beat_bass`` or ``drums``, ``bass``, ``other``, ``vocals``)."""
    rows = readers(parts, rate, beat0, beat, bars)
    evidence: dict[str, np.ndarray] = {}
    harmony = rows["harmony"][:, ::2].sum(axis=0)
    evidence["harmony"] = _shares(np.maximum(harmony - harmony.min(), 0))
    low, high = rows["low"][:, ::2].sum(axis=0), rows["high"][:, ::2].sum(axis=0)
    pair = _shares(low) - _shares(high)                       # kicked, not clapped: a one or a three
    evidence["kick_and_clap"] = np.tile(pair[:2] + pair[2:], 2) / 4
    if "bass" in parts:
        times, strengths = attacks(parts["bass"], rate)
        evidence["bass"] = _shares(_by_beat(times, strengths, beat0, beat))
    if "vocals" in parts:
        mono = np.abs(sosfiltfilt(butter(2, 20, "low", fs=rate, output="sos"), np.abs(parts["vocals"]).mean(axis=1)))
        sung = mono > 0.1 * (np.percentile(mono, 95) + 1e-9)
        quiet = int(SILENCE_BEATS * beat * rate)
        starts = np.flatnonzero(sung[1:] & ~sung[:-1]) + 1
        fresh = np.array([s for s in starts if s > quiet and not sung[s - quiet : s].any()])
        if len(fresh) >= 4:
            evidence["voice"] = _shares(_by_beat(fresh / rate, np.ones(len(fresh)), beat0, beat))
    if downbeats is not None and len(downbeats):
        evidence["tracker"] = _shares(_by_beat(downbeats, np.ones(len(downbeats)), beat0, beat))
    total = sum(evidence.values()) / max(len(evidence), 1)
    order = np.argsort(total)[::-1]
    best = int(order[0])
    margin = float(total[order[0]] - total[order[1]])
    chosen = {name: int(np.argmax(v)) for name, v in evidence.items() if v.max() > 0.02}
    backers = sum(k == best or (name == "kick_and_clap" and k % 2 == best % 2) for name, k in chosen.items())
    return BeatOne(best, round(margin, 3), margin >= MARGIN and backers >= BACKERS, chosen,
                   {name: round(float(evidence[name].max()), 3) for name in chosen})
