"""The rest of a remade song laid again from a named bar, on its own beat one (DJAI-538, 660): the order ``new_phase_41``.

A recording may be cut so that from one bar on everything is played a part of a beat beside the count before it. One straight grid is then right up to that bar and wrong after it.
``lay`` looks for the seam within two bars of the named one (``two_tempo.seam``), builds the recording from there on as a song of its own, with its own beat one, and joins it to what
was there on the bar line. Not a sample before the seam changes but the ``two_tempo.JOIN_S`` of the crossfade.

Refused, with the reason, when the bar leaves less than eight bars, when the build keeps no clock, when the rest is counted at another tempo (a second
tempo, not a new phase), or when its beat one lies where ours does.

Limits: the bar line of the rest that lies nearest to ours is taken, so up to half a bar of the recording is heard twice or not at all at the seam; ``seam_check``
measures the join against the song's own bar lines.
Whether there is a new phase at all is not decided here: ``moved_beats`` says how far the beat moved.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace

import numpy as np

from . import pulse, seam_check, song_repair, tempo_grid, two_tempo
from .groove_types import BEATS, Song
from .tempo_grid import source_at

ORDER = "new_phase"
SAME_BPM, SAME_S = 0.01, 0.025          # as ``bar_check``: closer than this a hit is on its line
LEAD_S = 0.05                            # sound before the first bar line, for the crossfade
PAST_BARS, STEADY_BARS = 4, 4            # the first bars of a piece may be bent: its line is read back from those after them
LEAST_BARS = two_tempo.LEAST_BEATS // BEATS


def name(bar: int) -> str:
    """The order as the build takes it: the song bar, from 1, the rest is laid again from."""
    return f"{ORDER}_{bar}"


def bar_of(action: str) -> int | None:
    """The bar of such an order, None for any other action."""
    head, _, bar = action.rpartition("_")
    return int(bar) if head == ORDER and bar.isdigit() else None


@dataclass(frozen=True)
class Phased:
    """``before`` and ``after`` are equally long (silence at the end) and share one report; they are the same up to the seam. ``bar``: the seam, None when it was refused."""

    before: Song
    after: Song
    bar: int | None


@dataclass(frozen=True)
class Rest:
    song: Song
    first: int            # its bar line nearest to ours, from 0
    line_s: float         # where that line lies in the recording
    from_s: float         # where the piece it was built from begins in the recording


def _padded(x: np.ndarray, frames: int) -> np.ndarray:
    return x if len(x) >= frames else np.concatenate((x, np.zeros((frames - len(x), *x.shape[1:]), x.dtype)))


def _padded_song(song: Song, frames: int) -> Song:
    return replace(song, mix=_padded(song.mix, frames), stems={k: _padded(v, frames) for k, v in song.stems.items()})


def _at_tempo(rest: Song, bpm: float) -> Song | None:
    """``rest`` counted at ``bpm``, also where it came out at half or double of it; None when it runs at another tempo."""
    for factor in (1.0, 0.5, 2.0):
        if abs(rest.bpm * factor - bpm) <= SAME_BPM:
            return rest if factor == 1.0 else song_repair.recount(rest, factor)
    return None


def _line_near(song: Song, there: float) -> tuple[int, float]:
    """The bar of ``song`` (from 0) whose line lies nearest to second ``there`` of the recording it was built from, and where it lies, by the pace of steady bars after it."""
    at = [song.source_at(song.at(k) / song.rate) for k in range(min(song.bars, PAST_BARS + STEADY_BARS) + 1)]
    a, b = min(PAST_BARS, len(at) - 2), min(PAST_BARS + STEADY_BARS, len(at) - 1)
    long = (at[b] - at[a]) / (b - a)
    k = int(np.clip(round(a - (at[a] - there) / long), 0, a))
    return k, at[a] - (a - k) * long


def _seam(song: Song, bar: int) -> int:
    here = song.grid.of_bar(bar - 1)
    curve = pulse.onsets(song.stems["drums"], song.rate, song.stems.get("bass"))
    return two_tempo.seam(curve, pulse.FRAME_HZ, here.at_s - here.bar * here.bar_s, here.bpm, bar)


def seams(report: dict, shift: int = 0) -> dict[int, float]:
    """Bar (from 0, ``shift`` more in the file) -> second of the recording it goes on at, for every new phase in a song's ``report``."""
    rows = [x for x in report.get("new_phases") or [] if x["done"]]
    return {x["bar"] - 1 + shift: at for x in rows if (at := source_at(report.get("source_map"), float(x["at_s"]))) is not None}


def with_rest(laid: Song, done: Phased) -> dict:
    """``laid`` (the song with bars laid by hand) up to the seam, then what ``done`` put there: its mix and stems."""
    end = int(round(done.before.grid.time_of(done.bar - 1) * laid.rate)) - int(two_tempo.JOIN_S * laid.rate)
    return {"mix": np.concatenate((laid.mix[:end], done.after.mix[end:])), "stems": {k: np.concatenate((x[:end], done.after.stems[k][end:])) for k, x in laid.stems.items()}}


def lay(song: Song, bar: int, build: Callable[..., Song], mix: np.ndarray, stems: dict[str, np.ndarray], beats_s: np.ndarray, downbeats_s: np.ndarray,
        *, extra: dict[str, np.ndarray] | None = None) -> Phased:
    """``song`` (built from the recording ``mix`` and its ``stems``) with everything from ``bar`` (from 1) on laid again by ``build`` (``bar_mend.remake_mended``)."""
    rate = song.rate

    def refused(why: str) -> Phased:
        same = replace(song, report={**song.report, "new_phases": [*(song.report.get("new_phases") or []), {"ordered_bar": bar, "done": False, "why": why}]})
        return Phased(same, same, None)

    last = song.bars - LEAST_BARS + 1
    if not 1 < bar <= last:
        return refused(f"it must begin at a bar from 2 to {last}")
    seam = min(max(_seam(song, bar), 2), last)
    line_s = song.grid.time_of(seam - 1)
    there = song.source_at(line_s)
    if there is None:
        return refused("the build kept no clock of the recording")
    here = song.grid.of_bar(seam - 1)

    def built(from_s: float) -> Rest | str:
        """The recording from ``from_s`` on, as a song; or why there is none."""
        start = max(int(round(from_s * rate)), 0)
        cut = lambda parts: {k: x[start:] for k, x in parts.items()}      # noqa: E731
        inside = lambda t: np.asarray(t, float)[np.asarray(t, float) >= start / rate] - start / rate      # noqa: E731
        beats = inside(beats_s)
        if len(beats) < two_tempo.LEAST_BEATS // 2:
            return "the beat tracker found too few beats after it"
        found = build(mix[start:], cut(stems), beats, inside(downbeats_s), rate, extra=cut(extra) if extra else None)
        made = _at_tempo(found, here.bpm)
        if made is None:
            return f"from there it is counted at {found.bpm:g} BPM and not at {here.bpm:g}: a second tempo, not a new phase"
        if moved_by := song.report.get("moved_count"):                           # the count of the song was moved: the rest is counted the same way
            made = song_repair.move_count(made, moved_by)
        k, at = _line_near(made, there - start / rate)
        return Rest(made, k, at + start / rate, start / rate)
    found = built(there - here.bar_s / 2)                                        # its own bar line may lie before ours
    if isinstance(found, str):
        return refused(found)
    if abs(found.line_s - there) <= SAME_S:
        return refused(f"its beat one lies where ours does (within {1000 * SAME_S:.0f} ms): there is no new phase")
    found = built(found.line_s - LEAD_S)                                                 # without the old count's last beats, which would bend its first bars
    if isinstance(found, str):
        return refused(found)
    rest, first, from_s = found.song, found.first, found.from_s
    moved = (found.line_s - there) / (here.bar_s / BEATS)
    cut, end = rest.at(first), int(round(line_s * rate))
    fade = min(int(two_tempo.JOIN_S * rate), cut, end)

    def joined(a: np.ndarray, b: np.ndarray) -> np.ndarray:
        out = np.concatenate((a[:end], b[cut:]))
        ramp = np.linspace(0.0, 1.0, fade, dtype=np.float32)[:, None]
        out[end - fade:end] = a[end - fade:end] * (1 - ramp) + b[cut - fade:cut] * ramp
        return out

    shift = (end - cut) / rate                                                   # the clock of the rest to the song's
    report = {**song.report, "source_map": [*(row for row in song.report["source_map"] if row[0] < line_s - here.bar_s / 2),
                                            [round(line_s, 4), round(found.line_s, 4)],
                                            *([round(s + shift, 4), round(t + from_s, 4)] for s, t in rest.report["source_map"] if s + shift > line_s + 0.01)]}
    told = [c for c in tempo_grid.changes(report) if int(c["bar"]) <= seam]
    told += [{"bar": int(c["bar"]) - first + seam - 1, "bpm": c["bpm"], "at_s": round(float(c["at_s"]) + shift, 6)} for c in tempo_grid.changes(rest.report)]
    report.pop("tempo_after", None)
    if told:
        report["tempo_after"] = tempo_grid.as_after(told)
    if report.get("laid_bars"):                                                  # bars laid by hand after the seam are gone with it
        report["laid_bars"] = [x for x in report["laid_bars"] if x["bars"][1] < seam]
    report["new_phases"] = [*(x for x in report.get("new_phases") or [] if not x["done"] or x["bar"] < seam),
                            {"ordered_bar": bar, "done": True, "bar": seam, "at_s": round(line_s, 4), "moved_beats": round(moved, 2),
                             "why": f"laid again from bar {seam} on its own beat one, {moved:+.2f} beats from where ours was"}]
    report["reasons"] = [*report.get("reasons", []), f"a new phase from bar {seam}, as ordered", *(f"from bar {seam}: {r}" for r in rest.report.get("reasons", []))]
    if rest.report.get("confidence") == "low":
        report["confidence"] = "low"
    made = replace(song, mix=joined(song.mix, rest.mix), stems={k: joined(x, rest.stems[k]) for k, x in song.stems.items()}, bars=seam - 1 + rest.bars - first, report=report)
    lines = [made.at(k) for k in range(made.bars + 1)]
    report["new_phases"][-1]["seam"] = seam_check.read(made.mix, made.stems, rate, lines, seam - 1, (song.stems, end), (rest.stems, cut)).as_dict()
    frames = max(len(song.mix), len(made.mix))
    return Phased(_padded_song(replace(song, bars=made.bars, report=report), frames), _padded_song(made, frames), seam)
