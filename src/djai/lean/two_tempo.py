"""A song that jumps to a second tempo and stays there: two straight grids joined on a bar line (DJAI-538, 662).

One tempo for the whole file would stretch the second part by the ratio of the two. Instead the recording is cut on the
downbeat where it changes, each part is built at its own tempo, and the finished parts are joined on the bar line, so that
nothing is stretched across the change. The file keeps the first tempo as its tempo; the report names the bar and the
second tempo. A slow slide is not a jump and is left to the one-tempo maps.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace

import numpy as np

from . import pulse
from .one_tempo import Song

BEATS = 4
JUMP = 0.06                # tempos further apart than this are two tempos, not a drift
HELD = 0.02                # each part keeps its own tempo this closely (the middle half of its beats)
HELD_BEATS = 16
STRAY_SHARE, SUSPECT_SHARE = 0.1, 0.4     # of the second part's readings off its tempo: sure up to, suspected up to
HEARD_S, HEARD_STEP_S, NEAR_S = 20.0, 5.0, 6.0      # windows the hits are read over for an ending of its own tempo
REPLACE = 16               # beats each side of the fitted change the cut is looked for
SEAM_BARS, SIDE_BARS, SEAM_GAIN = 2, 8, 1.02   # an ordered bar is looked around this far; another must read clearly better
LONE = 8                   # beats on each side a missed or doubled beat is told from
LEAST_BEATS = 32           # eight bars: a shorter part is an ending, not a second tempo to lay a grid on
JOIN_S = 0.005
TAIL_BEATS = 8             # of the second part given to the first build, so that its last bar is whole


@dataclass(frozen=True)
class Change:
    at_s: float            # the downbeat in the recording where the second tempo starts
    bpm: float
    then_bpm: float
    sure: bool = True      # False: the tempos differ but a part does not read cleanly; built the same way, failed by name
    ordered: bool = False  # a new phase the DJ ordered: the tempo may be the same, the second part finds its own beats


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

    best, found, sure_found = 0.0, None, False
    for i in range(LEAST_BEATS, len(spans) - LEAST_BEATS + 1):
        first, then = over[: i - HELD_BEATS + 1], over[i:]          # windows wholly on one side
        if abs(tempo(spans[:i]) / tempo(spans[i:]) - 1.0) <= JUMP:
            continue
        stray = float(np.mean(np.abs(then / np.median(then) - 1.0) > JUMP / 2))
        if stray > SUSPECT_SHARE or abs(np.median(first) / np.median(then) - 1.0) <= JUMP:
            continue
        sure = held(first) and held(then) and stray <= STRAY_SHARE
        fit = -sum(float(np.sum(np.minimum(np.abs(part / (60.0 / tempo(part)) - 1.0), 0.1))) for part in (spans[:i], spans[i:]))
        if found is None or (sure, fit) > (sure_found, best):
            best, found, sure_found = fit, i, sure
    if found is None:
        return None
    # the fit can place the change a few bars late where the first beats of the new tempo are read unevenly: the cut is
    # the beat near it that leaves the fewest spans on the wrong side, each span counted for the tempo it is nearer
    then_s, first_s = 60.0 / tempo(spans[found:]), 60.0 / tempo(spans[:found])
    second = np.abs(spans - then_s) < np.abs(spans - first_s)
    low, high = max(found - REPLACE, 0), min(found + REPLACE, len(spans))
    wrong = [int(second[low:i].sum()) + int((~second[i:high]).sum()) for i in range(low, high + 1)]
    place = low + int(np.argmin(wrong))
    at = float(downs[int(np.argmin(np.abs(downs - beats[place])))])
    return Change(at, tempo(spans[:found]), tempo(spans[found:]), sure_found)


def heard(drums: np.ndarray, rate: int, bass: np.ndarray | None, downbeats_s: np.ndarray) -> Change | None:
    """The same from the drum and bass hits themselves, for songs a tracker miscounts: an ending that keeps another tempo,
    every reading of it alike, after a song of one clear pulse. The join is put on the tracked downbeat nearest the place
    where the second tempo begins to read better than the first."""
    whole = pulse.read(drums, rate, bass)
    length = len(drums) / rate
    if whole.score < pulse.CLEAR or length < 2 * HEARD_S:
        return None

    def part(x: np.ndarray, a: float, seconds: float) -> np.ndarray:
        return x[int(a * rate) : int((a + seconds) * rate)]

    ending: list[float] = []
    a = length - HEARD_S
    while a > HEARD_S:
        found = pulse.read(part(drums, a, HEARD_S), rate, None if bass is None else part(bass, a, HEARD_S))
        other = found.score >= pulse.CLEAR and not pulse.same_tempo(found.bpm, whole.bpm, JUMP)
        if not other or (ending and abs(found.bpm / ending[0] - 1.0) > pulse.AGREE):
            break
        ending.append(found.bpm)
        a -= HEARD_STEP_S
    if not ending:
        return None
    then = float(np.median(ending))

    def reads(t: float, bpm: float) -> float:
        return pulse.score_at(part(drums, t, NEAR_S), rate, bpm, None if bass is None else part(bass, t, NEAR_S))

    t = a      # the last start whose window did not read the second tempo; walk on from it
    while t < length - NEAR_S and reads(t, then) <= reads(t, whole.bpm):
        t += 0.5
    at = t + NEAR_S / 2
    downs = np.asarray(downbeats_s, float)
    if len(downs) and np.min(np.abs(downs - at)) < NEAR_S / 2:
        at = float(downs[int(np.argmin(np.abs(downs - at)))])
    if (length - at) * then / 60.0 < LEAST_BEATS:
        return None
    return Change(at, float(whole.bpm), then)


def seam(onsets: np.ndarray, frame_hz: float, beat1_s: float, bpm: float, bar: int) -> int:
    """The bar within ``SEAM_BARS`` of the ordered one where the hits' place in the beat changes: each bar's hits give a
    direction round the beat, and the cut is the one that leaves the ``SIDE_BARS`` on each side agreeing best."""
    beat_at = (np.arange(len(onsets)) / frame_hz - beat1_s) * bpm / 60.0
    turn = onsets * np.exp(2j * np.pi * beat_at)
    of_bar = np.floor(beat_at / BEATS).astype(int) + 1                    # bars from 1

    def agree(first: int, last: int) -> float:
        return float(abs(turn[(of_bar >= first) & (of_bar < last)].sum()))

    near = [k for k in range(bar - SEAM_BARS, bar + SEAM_BARS + 1) if k > 1]
    score = {k: agree(k - SIDE_BARS, k) + agree(k, k + SIDE_BARS) for k in near}
    best = max(score, key=lambda k: (score[k], -abs(k - bar)))
    return best if score[best] > score.get(bar, 0.0) * SEAM_GAIN else bar


def at_bar(one: Song, bar: int) -> Change:
    """The change an order names: a new phase from ``bar`` (from 1) of a one-tempo build, at its own tempo. ``one``
    reports ``source_s``, the recording's second of every beat."""
    source = np.asarray(one.report["source_s"], float)
    last = len(source) // BEATS - LEAST_BEATS // BEATS + 1
    if not 1 < bar <= last:
        raise ValueError(f"new_phase must be a bar from 2 to {last}, not {bar}")
    return Change(float(source[(bar - 1) * BEATS]), one.bpm, one.bpm, ordered=True)


def confirmed(change: Change | None, drums: np.ndarray, rate: int, bass: np.ndarray | None = None) -> Change | None:
    """A tracker's change kept only where the hits themselves keep another pulse after it: a tracker that goes over to
    counting differently (double, two against three) on a song of one pulse is not a change of tempo."""
    if change is None:
        return None
    cut = int(change.at_s * rate)
    after = pulse.read(drums[cut:], rate, None if bass is None else bass[cut:])
    before = pulse.read(drums[:cut], rate, None if bass is None else bass[:cut])
    return change if not pulse.same_tempo(before.bpm, after.bpm, JUMP) else None


def make(build: Callable[..., Song], mix: np.ndarray, stems: dict[str, np.ndarray], beats_s: np.ndarray,
         downbeats_s: np.ndarray, rate: int, change: Change, *, extra: dict[str, np.ndarray] | None = None, **kwargs) -> Song:
    """Both parts built by ``build`` (``bar_mend.remake_mended``, reporting ``source_s``) and joined on the bar line."""
    beats, downs = np.asarray(beats_s, float), np.asarray(downbeats_s, float)
    cut = int(round(change.at_s * rate))
    reach = min(len(mix), cut + int(TAIL_BEATS * 60.0 / change.bpm * rate))

    def part(a: int, b: int, from_s: float, to_s: float, split: bool = False, **more) -> Song:
        sliced = lambda arrays: {name: x[a:b] for name, x in arrays.items()}      # noqa: E731
        inside = lambda t: t[(t >= from_s - 0.05) & (t < to_s)] - a / rate         # noqa: E731
        return build(mix[a:b], sliced(stems), inside(beats), inside(downs), rate,
                     extra=sliced(extra) if extra else None, keep_source=True, split=split, **kwargs, **more)

    one = part(0, reach, 0.0, reach / rate)
    start = max(cut - int(0.05 * rate), 0)
    # after an ordered new phase the rest may still jump to a second tempo of its own
    # ... at the first part's whole tempo: a song half way between two would else be rounded one way here, one there
    two = part(start, len(mix), change.at_s, len(mix) / rate, split=change.ordered,
               **({"tempo": one.bpm} if change.ordered else {}))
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
                         f"a new phase from bar {bar + 1}, as ordered: listen to the join" if change.ordered
                         else f"{one.bpm:g} BPM until bar {bar + 1}, then {two.bpm:g}: leave before it"]
    report["second_part"] = {k: v for k, v in two.report.items() if k != "source_s"}
    if change.ordered:
        report["new_phase"] = report.pop("tempo_after") | {"bpm": two.bpm}
        if later := two.report.get("tempo_after"):
            report["tempo_after"] = {"bar": bar + later["bar"], "bpm": later["bpm"],
                                     "at_s": round(end / one.rate + later["at_s"] - two.beat0 / two.rate, 3)}
    if not change.sure:
        report["reasons"].append(f"a change of tempo is suspected at bar {bar + 1} but not sure: listen before using")
        report["confidence"] = "low"
        report["bar_check"] = {**report.get("bar_check", {}), "verdict": "off"}
    if two.report.get("confidence") == "low":
        report["confidence"] = "low"
    return replace(one, mix=joined(one.mix, two.mix), stems={n: joined(one.stems[n], two.stems[n]) for n in one.stems},
                   bars=bar + two.bars, report=report)
