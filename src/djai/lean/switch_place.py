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


def _about(bands: dict, whole: np.ndarray, rate: int, spans: dict, step: float) -> str:
    """For hits that keep to no one place: about how far the sides' middles lie apart and how loose they are, as words to
    read and never as a reading. From the band with the most hits on both sides, else each side's fullest."""
    seen: dict = {}
    for side, (first_s, last_s) in spans.items():
        a, b = (max(int(round((t - EARLY_S) * rate)), 0) for t in (first_s, last_s))
        loud = np.sqrt(np.mean(np.square(whole[a:b], dtype=float))) if b > a else 0.0
        for name, band in bands.items():
            if loud <= 0 or np.sqrt(np.mean(np.square(band[a:b], dtype=float))) < LEVEL * loud:
                continue
            times, strengths = attacks(band[a:b], rate)
            if len(times) < HITS:
                continue
            times, strengths = times[strengths >= np.median(strengths)] + a / rate, strengths[strengths >= np.median(strengths)]
            place = line_fit._place(times, strengths, 0.0, step)
            late = _turn(times - place, step)
            late = late[np.abs(late) < NEAR_S]
            if len(late) >= HITS:
                middle = float(np.median(late))
                seen.setdefault(side, {})[name] = (place + middle, float(np.median(np.abs(late - middle))), len(late))
    if len(seen) < 2:
        return ""
    both = [k for k in seen["intro"] if k in seen["song"]]
    if both:
        name = max(both, key=lambda k: min(seen["intro"][k][2], seen["song"][k][2]))
        intro, song = seen["intro"][name], seen["song"][name]
    else:
        intro, song = (max(seen[side].values(), key=lambda v: v[2]) for side in ("intro", "song"))
    apart = 1000 * float(_turn(song[0] - intro[0], step))
    return (f"; about {abs(apart):.0f} ms {'later' if apart > 0 else 'earlier'}, spread {1000 * max(intro[1], song[1]):.0f} ms, "
            "too loose to judge")


def read(mono: np.ndarray, rate: int, bpm: float, intro_bars: int, beat1_s: float = 0.0) -> Read:
    """``mono``: the finished file. The switch is at the end of its ``intro_bars``."""
    beat = 60.0 / bpm
    step = beat / 4
    switch = beat1_s + intro_bars * 4 * beat
    bands = waveform.split_bands(mono, rate)
    intro = _side(bands, mono, rate, max(switch - INTRO_BARS_READ * 4 * beat, beat1_s), switch, step)
    song = _side(bands, mono, rate, switch, min(switch + SONG_BARS_READ * 4 * beat, len(mono) / rate + EARLY_S), step)
    had, spans = [], {"intro": (max(switch - INTRO_BARS_READ * 4 * beat, beat1_s), switch),
                      "song": (switch, min(switch + SONG_BARS_READ * 4 * beat, len(mono) / rate + EARLY_S))}
    for name, (first, last) in spans.items():
        a, b = (max(int(round((t - EARLY_S) * rate)), 0) for t in (first, last))
        strengths = attacks(mono[a:b], rate)[1] if b > a else np.zeros(0)
        loud = (strengths >= 0.2 * np.percentile(strengths, 95)).sum() if len(strengths) else 0     # no small stirrings
        had.append(f"{name} {loud} hits")
    for name, side in (("intro", intro), ("song", song)):
        if not side:
            return Read(None, None, f"not known: the {name} beside the switch has no {HITS} hits that keep to one place "
                        f"({', '.join(had)}){_about(bands, mono, rate, spans, step)}")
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
