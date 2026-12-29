"""A song that jumps to a second tempo and stays there: two straight grids joined on a bar line (DJAI-538, 662).

One tempo for the whole file would stretch the second part by the ratio of the two. Instead the recording is cut on the
downbeat where it changes, each part is built at its own tempo, and the finished parts are joined on the bar line, so that
nothing is stretched across the change. The file keeps the first tempo as its tempo; the report names the bar and the
second tempo. A slow slide is not a jump and is left to the one-tempo maps.
"""
from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass, replace

import numpy as np

from .one_tempo import Song

SWITCH = "DJAI_TWO_TEMPOS"
BEATS = 4
JUMP = 0.06                # tempos further apart than this are two tempos, not a drift
HELD = 0.02                # each part keeps its own tempo this closely (the middle half of its beats)
HELD_BEATS = 16
LONE = 4                   # beats on each side a missed or doubled beat is told from
LEAST_BEATS = 32           # eight bars: a shorter part is an ending, not a second tempo to lay a grid on
JOIN_S = 0.005
TAIL_BEATS = 8             # of the second part given to the first build, so that its last bar is whole


def switched_on() -> bool:
    """``DJAI_TWO_TEMPOS=1``. Off by default until a jump is found on every song it is there; off, such a song is built at one tempo as before."""
    return os.environ.get(SWITCH, "0").strip() == "1"


@dataclass(frozen=True)
class Change:
    at_s: float            # the downbeat in the recording where the second tempo starts
    bpm: float
    then_bpm: float


def _whole(spans: np.ndarray) -> np.ndarray:
    """``spans`` with a lone missed or doubled beat read as its neighbours: one such would spoil every window it is in."""
    near = np.array([np.median(spans[max(i - LONE, 0) : i + LONE + 1]) for i in range(len(spans))])
    return np.where((spans > 1.5 * near) | (spans < 0.6 * near), near, spans)


def find(beats_s: np.ndarray, downbeats_s: np.ndarray) -> Change | None:
    """Where a tracker's beats go over to another tempo for good; None where they do not."""
    beats, downs = np.asarray(beats_s, float), np.asarray(downbeats_s, float)
    if len(beats) < 2 * LEAST_BEATS or not len(downs):
        return None
    spans = _whole(np.diff(beats))
    # read over ``HELD_BEATS``: a tracker's beats are a frame early or late, which one beat alone would show as change
    over = np.convolve(spans, np.ones(HELD_BEATS) / HELD_BEATS, mode="valid")      # over[i]: spans i .. i+HELD_BEATS-1

    def held(part: np.ndarray) -> bool:
        low, high = np.percentile(part, [25, 75])
        return (high - low) / np.median(part) <= HELD

    def tempo(part: np.ndarray) -> float:
        near = part[np.abs(part / np.median(part) - 1.0) <= 2 * JUMP]
        return float(60.0 / (np.mean(near) if len(near) else np.median(part)))      # even halves: the median lies between

    best, found = 0.0, None
    for i in range(LEAST_BEATS, len(spans) - LEAST_BEATS + 1):
        first, then = over[: i - HELD_BEATS + 1], over[i:]          # windows wholly on one side
        if abs(tempo(spans[:i]) / tempo(spans[i:]) - 1.0) <= JUMP or not held(first) or not held(then) \
                or np.mean(np.abs(then / np.median(then) - 1.0) > JUMP / 2) > 0.1:
            continue
        fit = -sum(float(np.sum(np.minimum(np.abs(part / (60.0 / tempo(part)) - 1.0), 0.1))) for part in (spans[:i], spans[i:]))
        if found is None or fit > best:
            best, found = fit, i
    if found is None:
        return None
    at = float(downs[int(np.argmin(np.abs(downs - beats[found])))])
    return Change(at, tempo(spans[:found]), tempo(spans[found:]))


def make(build: Callable[..., Song], mix: np.ndarray, stems: dict[str, np.ndarray], beats_s: np.ndarray,
         downbeats_s: np.ndarray, rate: int, change: Change, *, extra: dict[str, np.ndarray] | None = None, **kwargs) -> Song:
    """Both parts built by ``build`` (``bar_mend.remake_mended``, reporting ``source_s``) and joined on the bar line."""
    beats, downs = np.asarray(beats_s, float), np.asarray(downbeats_s, float)
    cut = int(round(change.at_s * rate))
    reach = min(len(mix), cut + int(TAIL_BEATS * 60.0 / change.bpm * rate))

    def part(a: int, b: int, from_s: float, to_s: float) -> Song:
        sliced = lambda arrays: {name: x[a:b] for name, x in arrays.items()}      # noqa: E731
        inside = lambda t: t[(t >= from_s - 0.05) & (t < to_s)] - a / rate         # noqa: E731
        return build(mix[a:b], sliced(stems), inside(beats), inside(downs), rate,
                     extra=sliced(extra) if extra else None, keep_source=True, **kwargs)

    one = part(0, reach, 0.0, reach / rate)
    start = max(cut - int(0.05 * rate), 0)
    two = part(start, len(mix), change.at_s, len(mix) / rate)
    source = np.asarray(one.report["source_s"], float)
    lines = np.arange(0, len(source), BEATS)
    bar = int(np.argmin(np.abs(source[lines] - change.at_s)))                      # bars of the first part
    end = one.beat0 + int(round(bar * BEATS * 60.0 / one.bpm * one.rate))
    fade = int(JOIN_S * one.rate)

    def joined(a: np.ndarray, b: np.ndarray) -> np.ndarray:
        ramp = np.linspace(0.0, 1.0, fade, dtype=a.dtype)
        ramp = ramp[:, None] if a.ndim == 2 else ramp
        out = np.concatenate([a[:end], b[two.beat0 :]])
        before = b[two.beat0 - fade : two.beat0] if two.beat0 >= fade else b[: fade] * 0
        out[end - fade : end] = a[end - fade : end] * (1 - ramp) + before * ramp
        return out

    report = dict(one.report)
    report.pop("source_s", None)
    report["tempo_after"] = {"bar": bar + 1, "bpm": two.bpm, "at_s": round(end / one.rate, 3)}
    report["reasons"] = [*one.report["reasons"], *(f"from bar {bar + 1}: {r}" for r in two.report["reasons"]),
                         f"{one.bpm:g} BPM until bar {bar + 1}, then {two.bpm:g}: leave before it"]
    report["source_map"] = [*((report.get("source_map") or [])[:bar]),
                            *([round(s + (end - two.beat0) / one.rate, 4), round(t + start / rate, 4)] for s, t in two.report.get("source_map") or [])]
    report["second_part"] = {k: v for k, v in two.report.items() if k not in ("source_s", "source_map")}
    if two.report.get("confidence") == "low":
        report["confidence"] = "low"
    return replace(one, mix=joined(one.mix, two.mix), stems={n: joined(one.stems[n], two.stems[n]) for n in one.stems},
                   bars=bar + two.bars, report=report)
