"""The switch read a second way (DJAI-538, 662), asked only where ``file_check.switch_step`` cannot compare the shapes of
the hits: a shaker before and a kick after have no common shape, but each lies somewhere against one grid, and what the DJ
needs is that both lie on the same one.

Each side's single attacks are placed against the sixteenth lines, band by band: the intro's last ``INTRO_BARS_READ`` bars
and the song's first ``SONG_BARS_READ``. The switch's error is the difference between the two. Where both sides have a band,
that band is compared with itself; else the sides' bands are compared as they are, which holds to about 2.5 ms on made hits.
A side with under ``HITS`` hits that keep to one place is not known. Limits: a step of about a sixteenth reads as none
(the other checks' business), and only the place of hits is read, not which of them is a beat.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from . import line_fit, waveform
from .file_check import SWITCH_LIMIT_MS          # today's limit of ``switch_timing``; the reader's noise (2.45 ms) is inside it
from .one_tempo import attacks

INTRO_BARS_READ, SONG_BARS_READ = 4, 8
HITS = 8                        # readable hits a side needs
NEAR_S, TIGHT_S = 0.035, 0.007  # hits this near the side's place count; half of them must lie this near their middle
LEVEL = 0.1                     # a band holding less of the side's sound than this (rms) holds other bands' leakage
EARLY_S = 0.05                  # a side starts this much before its first line, so the hit on it is whole


@dataclass(frozen=True)
class Read:
    passed: bool | None         # None: not known
    value: float | None         # ms the song's hits lie after the intro's (minus: before)
    why: str


def _turn(apart: float, step: float) -> float:
    return (apart + step / 2) % step - step / 2


def _side(bands: dict, whole: np.ndarray, rate: int, first_s: float, last_s: float, step: float) -> dict:
    """``{band: (place_s, hits)}`` of one side: where each band's strong attacks keep inside a sixteenth."""
    a, b = (max(int(round((t - EARLY_S) * rate)), 0) for t in (first_s, last_s))
    loud = np.sqrt(np.mean(np.square(whole[a:b], dtype=float))) if b > a else 0.0
    out = {}
    for name, band in bands.items():
        part = band[a:b]
        if loud <= 0 or np.sqrt(np.mean(np.square(part, dtype=float))) < LEVEL * loud:
            continue
        times, strengths = attacks(part, rate)
        if len(times) < HITS:
            continue
        times = times + a / rate
        strong = strengths >= np.median(strengths)
        times, strengths = times[strong], strengths[strong]
        place = line_fit._place(times, strengths, 0.0, step)
        late = _turn(times - place, step)
        late = late[np.abs(late) < NEAR_S]
        if len(late) >= HITS and np.median(np.abs(late - np.median(late))) <= TIGHT_S:
            out[name] = (place + float(np.median(late)), len(late))
    return out


def read(mono: np.ndarray, rate: int, bpm: float, intro_bars: int, beat1_s: float = 0.0) -> Read:
    """``mono``: the finished file. The switch is at the end of its ``intro_bars``."""
    beat = 60.0 / bpm
    step = beat / 4
    switch = beat1_s + intro_bars * 4 * beat
    bands = waveform.split_bands(mono, rate)
    intro = _side(bands, mono, rate, max(switch - INTRO_BARS_READ * 4 * beat, beat1_s), switch, step)
    song = _side(bands, mono, rate, switch, min(switch + SONG_BARS_READ * 4 * beat, len(mono) / rate + EARLY_S), step)
    for name, side in (("intro", intro), ("song", song)):
        if not side:
            return Read(None, None, f"not known: the {name} beside the switch has no {HITS} hits that keep to one place")
    both = [k for k in intro if k in song]
    if both:
        found = [(1000 * _turn(song[k][0] - intro[k][0], step), min(intro[k][1], song[k][1])) for k in both]
    else:                       # no band in common: each side's bands as one place
        ref = next(iter(intro.values()))[0]
        place = {}
        for name, side in (("intro", intro), ("song", song)):
            turned = [(_turn(p - ref, step), n) for p, n in side.values()]
            place[name] = (np.average([p for p, _ in turned], weights=[n for _, n in turned]), sum(n for _, n in turned))
            if 1000 * (max(p for p, _ in turned) - min(p for p, _ in turned)) > SWITCH_LIMIT_MS:
                return Read(None, None, f"not known: the {name}'s own bands lie more than {SWITCH_LIMIT_MS:g} ms apart")
        found = [(1000 * _turn(place["song"][0] - place["intro"][0], step), min(place["intro"][1], place["song"][1]))]
    if max(v for v, _ in found) - min(v for v, _ in found) > SWITCH_LIMIT_MS:
        return Read(None, None, f"not known: the bands differ by more than {SWITCH_LIMIT_MS:g} ms in what they read")
    step_ms = float(np.average([v for v, _ in found], weights=[n for _, n in found]))
    if abs(step_ms) <= SWITCH_LIMIT_MS:
        return Read(True, round(step_ms, 2), f"the hits before and after the switch lie on one grid (within {abs(step_ms):.1f} ms)")
    side = "later" if step_ms > 0 else "earlier"
    return Read(False, round(step_ms, 2), f"the song's hits lie {abs(step_ms):.0f} ms {side} against the grid than the intro's")


# The loose reading (lead's rule, set before any number): playing need not be tight, but the middle of a side's hits must be
# known. Hits further than ``STRAY_S`` from the middle are no hits of it; the middle's error is its own bootstrap.
LOOSE_BARS = 8                  # of each side
STRAY_S = 0.025
DRAWS = 500
SIDE_HALF_MS, STEP_HALF_MS = 2.5, 3.5       # 95 % half-widths: one side, and both together (root of the squares)


@dataclass(frozen=True)
class Loose:
    state: str | None           # "ok", "unsure", "fault"; None: not known
    value: float | None         # ms, plus: the song later
    half_width: float | None    # ms, 95 %
    why: str


def judged(value: float, half_width: float) -> str:
    """Over today's limit: a fault. Under it, but its error reaching over it: unsure."""
    if abs(value) > SWITCH_LIMIT_MS:
        return "fault"
    return "unsure" if abs(value) + half_width > SWITCH_LIMIT_MS else "ok"


def _middles(draws: np.ndarray) -> np.ndarray:
    """The middle of each row: its median, then the median again of what lies within ``STRAY_S`` of that."""
    first = np.median(draws, axis=1, keepdims=True)
    return np.nanmedian(np.where(np.abs(draws - first) <= STRAY_S, draws, np.nan), axis=1)


def _loose_side(mono: np.ndarray, rate: int, first_s: float, last_s: float, step: float, rng) -> tuple[float, float] | str:
    """``(place_s, half_width_ms)`` of one side's strong attacks inside a sixteenth, or why there is none."""
    a, b = (max(int(round((t - EARLY_S) * rate)), 0) for t in (first_s, last_s))
    times, strengths = attacks(mono[a:b], rate) if b > a else (np.zeros(0), np.zeros(0))
    strong = strengths >= np.median(strengths) if len(strengths) else strengths.astype(bool)
    times, strengths = times[strong] + a / rate, strengths[strong]
    if len(times) < HITS:
        return f"has under {HITS} hits"
    place = line_fit._place(times, strengths, 0.0, step)
    late = _turn(times - place, step)
    middle = float(_middles(late[None])[0])
    if int((np.abs(late - middle) <= STRAY_S).sum()) < HITS:
        return f"has under {HITS} hits near its middle"
    half = 1000 * float(np.subtract(*np.percentile(_middles(late[rng.integers(0, len(late), (DRAWS, len(late)))]), [97.5, 2.5]))) / 2
    if half > SIDE_HALF_MS:
        return f"has a middle known only to {half:.1f} ms"
    return place + middle, half


def read_loose(mono: np.ndarray, rate: int, bpm: float, intro_bars: int, beat1_s: float = 0.0) -> Loose:
    """As ``read``, for playing too loose for it: the intro's last bars and the song's first, up to ``LOOSE_BARS`` each."""
    beat = 60.0 / bpm
    step, switch = beat / 4, beat1_s + intro_bars * 4 * beat
    rng = np.random.default_rng(0)
    sides = {"intro": (max(switch - LOOSE_BARS * 4 * beat, beat1_s), switch),
             "song": (switch, min(switch + LOOSE_BARS * 4 * beat, len(mono) / rate + EARLY_S))}
    found = {}
    for name, (first, last) in sides.items():
        side = _loose_side(mono, rate, first, last, step, rng)
        if isinstance(side, str):
            return Loose(None, None, None, f"not known: the {name} beside the switch {side}")
        found[name] = side
    half = float(np.hypot(found["intro"][1], found["song"][1]))
    if half > STEP_HALF_MS:
        return Loose(None, None, None, f"not known: the step is known only to {half:.1f} ms")
    value = 1000 * float(_turn(found["song"][0] - found["intro"][0], step))
    state = judged(value, half)
    return Loose(state, round(value, 2), round(half, 2),
                 f"the song's hits lie {abs(value):.1f} ms {'later' if value > 0 else 'earlier'} against the grid than the intro's, "
                 f"known to {half:.1f} ms")
