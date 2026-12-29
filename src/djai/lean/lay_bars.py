"""Named bars of a remade song laid again from the untouched recording, each run at one speed (DJAI-660, the repair the DJ asked for most).

``lay`` takes a run of bars whose timing the tempo map spoilt. The recording is cut from where our bar line before the run lies in it to where the line after it lies,
played at one speed so that it fills exactly our bars (nothing is bent inside), and crossfaded over ``FADE_S`` just inside the two lines. Not a sample outside the run changes.

A run is refused, with the reason, when

* one of its two lines cannot be found in the recording (the bars beside it do not match);
* it would need more than ``MOST_SPEED`` of speed;
* its kicks are no better than before, counted as the DJ's sheet counts them: missing, weaker, thinner, doubled (``song_check.plain``).

``Laid.drift_ms`` says how far the worst bar inside the run lies from our beats, by the middle one of its low hits: a player who breathes over a long run is not on the grid inside it, and shorter runs help.

Limits: up to ``one_tempo.VARISPEED_MAX`` the speed also moves the pitch (1.2 % is 21 cents), above it Rubber Band keeps the pitch where it is installed. The kicks are compared by
their low end and stroke, not by ear. 4/4.
"""
from __future__ import annotations

import shutil
from dataclasses import asdict, dataclass, replace
from typing import TYPE_CHECKING

import numpy as np

from .groove_types import BEATS, Edit, Song

MOST_SPEED = 0.02
FADE_S = 0.005
EDGE_S, EDGE_REACH_S, EDGE_LIKE = 0.12, 0.03, 0.5        # sound beside a line that is looked for in the recording


@dataclass(frozen=True)
class Laid:
    bars: tuple[int, int]                 # song bars from 1, both included
    done: bool
    why: str
    speed_pct: float | None = None        # the recording is played this much faster
    before: int | None = None             # kicks that were wrong in the run
    after: int | None = None
    drift_ms: float | None = None


ORDER = "lay_bars"
MOST_RUNS = 8


def name(runs: list[tuple[int, int]]) -> str:
    """The order as the build takes it: ``lay_bars_55-59_34-34``, song bars from 1."""
    return "_".join([ORDER, *(f"{a}-{b}" for a, b in runs)])


def runs_of(action: str) -> list[tuple[int, int]] | None:
    """The runs of such an order, None for any other action."""
    if not action.startswith(ORDER + "_"):
        return None
    return [tuple(int(x) for x in part.split("-")) for part in action[len(ORDER) + 1:].split("_")]


if TYPE_CHECKING:
    from .song_check import plain          # the comparison is loaded when bars are laid (below), not by every build that only reads what was ordered


def _mono(x: np.ndarray) -> np.ndarray:
    return np.asarray(x.mean(axis=1) if x.ndim == 2 else x, np.float32)


def _edge(ours: np.ndarray, theirs: np.ndarray, line: int, about: int, rate: int, after: bool) -> int | None:
    """The frame of the recording that plays at our frame ``line``, read from the sound just outside the run, sample for sample; None when it is not found."""
    size, reach = int(EDGE_S * rate), int(EDGE_REACH_S * rate)
    a, b = (line, about) if after else (line - size, about - size)
    piece, lo = ours[max(a, 0):a + size], b - reach
    if len(piece) < size or a < 0 or lo < 0 or lo + size + 2 * reach > len(theirs) or np.sqrt(np.mean(piece ** 2)) < 1e-4:
        return None
    field = theirs[lo:lo + size + 2 * reach].astype(np.float64)
    match = np.correlate(field, piece.astype(np.float64), "valid")
    power = np.convolve(field ** 2, np.ones(size), "valid")
    fits = match / np.sqrt(np.maximum(power, 1e-12) * float(piece.astype(np.float64) @ piece))
    k = int(np.argmax(fits))
    return None if fits[k] < EDGE_LIKE else lo + k + (0 if after else size)


def _at_one_speed(x: np.ndarray, start: int, end: int, frames: int, rate: int) -> np.ndarray:
    """``x`` from ``start`` to ``end`` in exactly ``frames``, with a little more read on both sides so that no filter edge is heard."""
    from .one_tempo import VARISPEED_MAX, keyframe_stretch, one_ratio      # when bars are laid, not for every build that only asks what was ordered

    speed, pad = (end - start) / frames, min(int(0.05 * rate), start, len(x) - end)
    piece = x[start - pad:end + pad]
    out, lead = int(round(len(piece) / speed)), int(round(pad / speed))
    pins = [(a, b) for a, b in ((pad, lead), (len(piece) - pad, lead + frames)) if 0 < a < len(piece)]      # a pin on the first sample makes Rubber Band stretch nothing
    if abs(speed - 1) > VARISPEED_MAX and shutil.which("rubberband"):
        made = keyframe_stretch(piece, pins, rate, out) if np.any(piece) else np.zeros((out, 2), np.float32)
    else:
        made = one_ratio(piece, speed, rate, out)
    return made[lead:lead + frames]


def _put(ours: np.ndarray, new: np.ndarray, at: int, fade: int) -> np.ndarray:
    out, ramp = ours.copy(), np.linspace(0, 1, fade, dtype=np.float32)[:, None]
    new = new.copy()
    new[:fade] = ours[at:at + fade] * (1 - ramp) + new[:fade] * ramp
    new[-fade:] = new[-fade:] * (1 - ramp) + ours[at + len(new) - fade:at + len(new)] * ramp
    out[at:at + len(new)] = new
    return out


def _wrong(found: plain.Kicks, first: int, last: int) -> int:
    return sum(first <= bar <= last for bars in (found.gone, found.weak, found.thin, found.extra) for bar in bars)


def _drift_ms(song: Song, first: int, last: int) -> float | None:
    """How far the bar of the run that lies worst is from our beats: the middle one of its low hits near a beat, against where the song's low hits lie on its beats.
    One stray hit is not a drift."""
    from .song_check import plain

    times, _ = plain.low_hits(_mono(song.stems["drums"]) if "drums" in song.stems else _mono(song.mix))
    beats = np.array([song.grid.bar_at(t) * BEATS for t in times])
    away = beats - np.round(beats)
    on, bar = np.abs(away) < plain.ON_LINE, np.floor((beats + 0.5) / BEATS)
    inside = on & (bar >= first) & (bar <= last)
    if not (on & ~inside).any():
        return None
    usual = float(np.median(away[on & ~inside]))
    bars = [abs(float(np.median(away[inside & (bar == k)])) - usual) for k in range(first, last + 1) if (inside & (bar == k)).sum() >= 2]
    return round(max(bars) * 60000.0 / song.grid.of_bar(first).bpm, 1) if bars else None


def played(laid: list[dict], bars: list[int]) -> list[int]:
    """The song bars (from 1) among ``bars`` (from 0) that were laid again."""
    done = {bar for x in laid if x["done"] for bar in range(x["bars"][0], x["bars"][1] + 1)}
    return sorted({bar + 1 for bar in bars} & done)


def into(edit: Edit, before: Song, after: Song, entry_bar: int) -> Edit:
    """``edit``, made from ``before``, with what ``after`` changed put in at the level the file plays the song at. Every other sample stays. ``entry_bar``: from 0."""
    span = np.flatnonzero((after.mix != before.mix).any(axis=1))
    if not len(span):
        return edit
    a, b, shift = int(span[0]), int(span[-1]) + 1, before.at(entry_bar) - edit.entry            # file frame + shift = song frame
    a, b = max(a, before.at(entry_bar)), min(b, len(edit.audio) + shift)
    if b <= a:
        return edit
    change, there = after.mix[a:b] - before.mix[a:b], edit.audio[edit.entry:].astype(np.float64)
    song = before.mix[before.at(entry_bar):][:len(there)].astype(np.float64)
    gain = float((there[:len(song)] * song).sum() / max((song ** 2).sum(), 1e-12))
    audio = edit.audio.copy()
    audio[a - shift:b - shift] += np.float32(gain) * change
    plan = edit.plan
    if plan is not None and (n := min(b - shift - edit.beat0, len(plan)) - (a - shift - edit.beat0)) > 0:        # the intro and the first bars after it
        plan = plan.copy()
        plan[a - shift - edit.beat0:][:n] += change[:n].mean(axis=1).astype(plan.dtype)
    return replace(edit, audio=audio, plan=plan)


def lay(song: Song, mix: np.ndarray, stems: dict[str, np.ndarray], runs: list[tuple[int, int]]) -> Song:
    """``song`` with ``runs`` (song bars from 1, both included) laid again from the recording ``mix`` and its ``stems``. ``report["laid_bars"]`` holds a ``Laid`` for each."""
    from .song_check import plain

    from .new_phase import seams

    rate, source = song.rate, _mono(mix)
    drums = _mono(stems["drums"]) if "drums" in stems else None
    native = float(song.report.get("native_bpm") or song.bpm)
    grid = song.grid
    natives = [native, *(float((song.report.get("second_part") or {}).get("native_bpm") or a.bpm) for a in grid.anchors[1:])]

    at = song.source_at(song.beat0 / rate)
    later = [there for a in grid.anchors[1:] if (there := song.source_at(a.at_s)) is not None]

    def kicks(of: Song) -> plain.Kicks:
        return plain.compare_song(_mono(of.mix), source, drums, grid=grid, from_bar=0, natives=natives, about_s=of.beat0 / rate * song.bpm / native if at is None else at, placed=at is not None, later_s=later, seams=seams(of.report))
    told, now = [], kicks(song)
    for first, last in runs:
        def no(why: str, **more) -> None:
            told.append(Laid((first, last), False, why, **more))
        if not 1 <= first <= last <= song.bars:
            no(f"the song has bars 1 to {song.bars}")
            continue
        a, b = song.at(first - 1), song.at(last)
        if grid.of_bar(first - 1) != grid.of_bar(last - 1):
            no(f"the song changes its tempo inside it: {grid.told()}")
            continue
        walk = {int(round(grid.bar_at(row[0]))) + 1: row for row in now.walk}
        before, after = walk.get(first - 1) or walk.get(first), walk.get(last + 1)
        if before is None or (first > 1 and before[3] < plain.MIN_LIKE) or (after is not None and after[3] < plain.MIN_LIKE):
            no("the bars beside it do not match the recording, so its lines cannot be found there")
            continue
        ours = _mono(song.mix)
        about = before[1] + before[2] if first > 1 else before[1]
        start = _edge(ours, source, a, int(round(about * rate)), rate, after=False)
        start = int(round(about * rate)) if start is None else start
        guess = after[1] if after is not None else walk[last][1] + walk[last][2]
        end = _edge(ours, source, b, int(round(guess * rate)), rate, after=True)
        end = int(round(guess * rate)) if end is None else end
        if not 0 <= start < end <= len(source) or b > len(song.mix):
            no("the recording does not reach that far")
            continue
        speed = (end - start) / (b - a) - 1
        if abs(speed) > MOST_SPEED:
            no(f"it would need {100 * speed:+.1f} % of speed, {100 * MOST_SPEED:.0f} % is the most", speed_pct=round(100 * speed, 2))
            continue
        fade = int(FADE_S * rate)

        def again(ours_x: np.ndarray, theirs_x: np.ndarray) -> np.ndarray:
            return _put(ours_x, _at_one_speed(theirs_x, start, end, b - a, rate), a, fade)
        tried = replace(song, mix=again(song.mix, mix), stems={k: again(v, stems[k]) if k in stems else v for k, v in song.stems.items()})
        found = kicks(tried)
        was, left = _wrong(now, first, last), _wrong(found, first, last)
        facts = {"speed_pct": round(100 * speed, 2), "before": was, "after": left, "drift_ms": _drift_ms(tried, first - 1, last - 1)}
        if left >= was:
            no(f"its kicks are no better: {was} wrong before, {left} after", **facts)
            continue
        told.append(Laid((first, last), True, "laid again from the recording at one speed", **facts))
        song, now = tried, found
    return replace(song, report={**song.report, "laid_bars": [*(song.report.get("laid_bars") or []), *map(asdict, told)]})
