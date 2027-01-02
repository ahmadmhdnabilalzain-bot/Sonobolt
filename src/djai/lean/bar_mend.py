"""Puts the bars ``bar_check`` finds off back on what is played (DJAI-538).

The file is checked; each bar two witnesses agree is off gives its own distance, the song is remade from the source with
its time map moved by that much there, and the new file is checked again. A remake is kept only when it has fewer bars
off, less distance off in all and no fewer bars proven right, so where the evidence does not hold, the simpler first build stays. What is still off
lowers the confidence and is named; the bars no verdict could be given for are listed beside it
(``report["bar_check"]``).
"""
from __future__ import annotations

import logging
import tempfile
from collections.abc import Callable
from dataclasses import asdict
from functools import partial
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

from .bar_check import BEATS, FAR_S, check_bars, pattern_drift
from . import beat_one, file_check, grid_view, half_beat, hit_damage, line_fit, pulse, quantise, smooth_map, two_tempo
from .map_guard import keep_where_played
from .groove_types import Check
from .one_tempo import CHECK_TOL_MS, Song, drum_hits, measure_grid, remake

ROUNDS = 3
LOW_READABLE = 1 / 3         # fewer bars judged from the low drum than this share: its drift is not a number
LEFT_BARS, LEFT_PCT = 8, 3.0   # this many bars this far from the tempo before them: the song has changed its tempo
ORDER = ("line", "line_other", "smooth", "eased", "mended", "quantised", "followed", "stretches", "trimmed", "fitted")    # the newest map last: it
# takes a song only from maps that break something, so that approved songs keep theirs
START_BARS, MIN_TIMED_S = 16, 30.0    # a slip read this early is the start's own; shorter files are not timed
SHIFT_MS, START_MS = 5.0, 8.0    # the seam's limits (switch_timing, grid_switch): a start further off is moved, counted
DRUMS_OFF = "the drums are off the grid in "     # ``one_tempo``'s own words
HALF_NEAR = 0.15             # a song this near half way between whole tempos is built at both
BENT_PCT = 1.0               # a map changing speed by more than this bends within bars: a smooth one is tried
MAX_BUILDS = 8               # remakes of one song in all, every map and repair round counted: minutes each
TRACKER_NEAR_MS = 60.0                   # a tracker this close to the patterns' distance confirms a far move
REPEATS_AT_LEAST = 0.8                   # ``pulse`` score of a finished file at its own tempo: lower, the grid is wrong
USUAL_BPM = (70.0, 180.0)                # a pulse outside this is counted double or half
WRONG_BEATS = 0.25                         # a bar further off is a wrong bar, not a loose one: the DJ's next beat falls nearer to the eighth
#                                            than to the beat. Reasoned, not measured on listeners
MAX_SPEED_PCT = 12.0                     # a local speed change above this damages hits (made-up kicks: whole up to
#                                          12 %, lost from 18 %): the song fails, and a steady one takes the line
DRIFT_MS = 10.0                            # the kicks against a plain grid: more is said, and more is damage
PROVEN_SHARE = 0.95                      # of a song's bars confirmed, with none off or disputed, to call its grid proven
BRIDGE_BARS, BRIDGE_BEATS = 2, 0.1      # unjudged bars between two off bars this close in distance are moved with them

SLIDE_PACE = (0.05, 0.12)     # beats a bar: readings climbing this much alike are one other pace, 3 % at most
SLIDE_SAME = 0.05             # beats: a step this near the others is the same pace
SLIDE_BARS = 6                # bars that climb alike before it is called a slide
SLIDE_LINE = 4                # bars right in a row: the line a slide comes to
SIDE_OK = 3                   # bars right in a row that show a line beside a correction
SLIDE_HIT = 0.2               # beats: a drum hit this near the beat the slide leads to is that beat's hit
SLIDE_HITS = 2                # of them in a bar say where the bar lies; the tracker does not
WITNESS_S = 0.030             # a second witness this near the slide carries it over silent drums

Nudge = tuple[np.ndarray, np.ndarray]


def _to_move(v: dict) -> bool:
    """A bar that is off, and by so little or so well confirmed that the map may be moved there: a far jump only the
    patterns see may be a bar played off the beat on purpose, so the simpler grid stays (and the bar is still named)."""
    if v["state"] != "off":
        return False
    tracker = v.get("lags_ms", {}).get("tracker")
    return abs(v["off_ms"]) <= 1000 * FAR_S or (tracker is not None and abs(tracker - v["off_ms"]) <= TRACKER_NEAR_MS)


def _reading(v: dict, beat_s: float) -> float:
    """Beats one bar sits late, known to a whole beat; nan where nothing says."""
    if _to_move(v):
        return v["off_ms"] / 1000 / beat_s
    tracker = v.get("lags_ms", {}).get("tracker")
    if tracker is not None:
        return tracker / 1000 / beat_s
    return 0.0 if v["state"] == "ok" else np.nan


def _witnessed(v: dict, late: float, beat_s: float) -> bool:
    """Do the note onsets of the other parts, or the beat tracker, read this bar where the slide puts it?"""
    return any(abs((v["lags_ms"][n] / 1000 / beat_s - late + 0.5) % 1.0 - 0.5) <= WITNESS_S / beat_s for n in ("notes", "tracker") if n in v.get("lags_ms", {}))


def _by_hits(late: np.ndarray, line: float, pace: float, struck: np.ndarray, verdicts: list[dict], beat_s: float) -> np.ndarray:
    """A slide's beats late, read from the drums where they strike (``struck``: beats of the file): the tracker only says which beat is meant.
    Between struck bars, and from the last to the line, the map runs straight. Before the first struck bar it goes on at the pace the struck bars
    show only as far as a second witness reads it there too, in three of every four bars; from there on it is held."""
    found = np.full(len(late), np.nan)
    for i in range(len(late)):
        off = (struck[(struck >= BEATS * i - 0.5) & (struck < BEATS * (i + 1) - 0.5)] - late[i] + 0.5) % 1.0 - 0.5
        off = off[np.abs(off) <= SLIDE_HIT]
        if len(off) >= SLIDE_HITS:
            found[i] = late[i] + float(np.median(off))
    known = np.flatnonzero(~np.isnan(found))
    if not len(known):
        return late
    # a few hits a bar read a hundredth of a second loose: each bar by its neighbours too, each brought to it at the slide's pace
    steadied = [np.median(found[near] + pace * (i - near)) for i in known for near in [known[np.abs(known - i) <= 2]]]
    places, values = np.append(known, len(late)), np.append(steadied, line)
    out = np.interp(np.arange(len(late)), places, values)
    first = known[0]
    if first:
        paces = np.diff(values) / np.diff(places)
        step = float(np.median(paces[:SLIDE_BARS])) if len(known) > 1 else pace
        back = values[0] - step * (first - np.arange(first))
        agreed = [_witnessed(v, b, beat_s) for v, b in zip(verdicts, back)] + [True] * 3      # the struck bars after them agree
        carried = first
        for i in range(first - 1, -1, -1):
            if sum(agreed[i : i + 4]) < 3:
                break
            if agreed[i]:
                carried = i
        out[:first] = np.where(np.arange(first) >= carried, back, back[carried] if carried < first else values[0])
    return out


def _slide_in(verdicts: list[dict], beat_s: float, struck: np.ndarray | None = None) -> np.ndarray | None:
    """A song that runs in at another pace: from its first bars the readings climb by about the same step a bar, past half a beat, and come
    to a line of right bars. The beats late of every bar before that line, each read as the one its neighbour's pace leads to and never each
    against 0. None where no such slide is."""
    x = np.array([_reading(v, beat_s) for v in verdicts])
    known = np.flatnonzero(~np.isnan(x))
    gaps = np.diff(known)
    steps = ((np.diff(x[known]) + 0.5) % 1.0 - 0.5) / gaps                  # the climb a bar, over a bar or two that nothing reads
    core: list[float] = []
    begun = end = 0
    for first in range(min(SLIDE_BARS, len(steps))):      # the first bars may read oddly, or hold what does not slide
        run: list[float] = []
        for gap, step in zip(gaps[first:], steps[first:]):
            if gap > 3 or not (abs(step - np.median(run)) <= SLIDE_SAME if run else SLIDE_PACE[0] <= abs(step) <= SLIDE_PACE[1]):
                break
            run.append(float(step))
        if run and known[first + len(run)] - known[first] > end - begun:
            core, begun, end = run, int(known[first]), int(known[first + len(run)])
    if end - begun < SLIDE_BARS - 1 or begun > SLIDE_BARS:
        return None
    pace = float(np.median(core))
    if not SLIDE_PACE[0] <= abs(pace) <= SLIDE_PACE[1] or abs(pace) * (end - begun) <= 0.5:
        return None
    line = next((a for a in range(end + 1, min(end + 2 * SLIDE_BARS, len(verdicts)))
                 if abs(x[a]) <= SLIDE_PACE[1] and all(v["state"] == "ok" for v in verdicts[a : a + SLIDE_LINE])), None)
    if line is None:
        return None
    late = np.full(line, np.nan)
    ahead = float(x[line])
    for i in range(line - 1, -1, -1):
        if not np.isnan(x[i]):
            ahead = late[i] = float(x[i] + np.round(ahead - pace - x[i]))
    known = np.flatnonzero(~np.isnan(late))
    late = np.interp(np.arange(line), known, late[known])
    return late if struck is None else _by_hits(late, float(x[line]), pace, struck, verdicts, beat_s)


def _slides(verdicts: list[dict], beat_s: float, struck: np.ndarray | None = None) -> list[tuple[slice, int, np.ndarray]]:
    """The slide at the start of the song and the one at its end: ``(bars, the first bar of the line beside them, beats late)``."""
    n, found = len(verdicts), []
    if (late := _slide_in(verdicts, beat_s, struck)) is not None:
        found.append((slice(0, len(late)), len(late), late))
    # the song's end read backwards: its bars turned round, each hit at the same place in its bar
    back = None if struck is None else np.sort(struck + BEATS * (n - 1 - 2 * np.floor((struck + 0.5) / BEATS)))
    if (late := _slide_in(verdicts[::-1], beat_s, back)) is not None:
        found.append((slice(n - len(late), n), n - len(late) - 1, late[::-1]))
    return found


def bar_shifts(verdicts: list[dict], beat_s: float, struck: np.ndarray | None = None) -> np.ndarray:
    """Beats each bar sits late (0 where it is not moved). A distance is only known to a whole beat: it is read as the
    one nearest the neighbouring bar, starting from a bar that is right, so a slow drift past half a beat is followed.
    ``struck``: where the drums of the file strike, in its beats; a slide takes its place from them."""
    return _shifts(verdicts, beat_s, struck)[0]


def _shifts(verdicts: list[dict], beat_s: float, struck: np.ndarray | None = None) -> tuple[np.ndarray, list[int]]:
    n = len(verdicts)
    late = np.zeros(n)
    off = [_to_move(v) for v in verdicts]
    start = 0
    while start < n:
        if not off[start]:
            start += 1
            continue
        end = start
        while end < n and off[end]:
            end += 1
        forward = start > 0 and verdicts[start - 1]["state"] == "ok" or end == n
        near = 0.0
        for i in range(start, end) if forward else range(end - 1, start - 1, -1):
            x = verdicts[i]["off_ms"] / 1000 / beat_s
            near = late[i] = x + float(np.round(near - x))
        start = end
    marked = np.flatnonzero(off)
    for a, b in zip(marked, marked[1:]):
        between = [verdicts[i]["state"] for i in range(a + 1, b)]
        if 0 < len(between) <= BRIDGE_BARS and "ok" not in between and abs(late[a] - late[b]) <= BRIDGE_BEATS:
            late[a + 1 : b] = np.interp(np.arange(a + 1, b), (a, b), (late[a], late[b]))
            off[a + 1 : b] = [True] * len(between)
    for bars, line, slid in _slides(verdicts, beat_s, struck):
        late[bars] = slid
        late[line] = 1e-9                   # the ease ends on the line: no step there
        off[bars], off[line] = [True] * len(slid), False
    unknown = _leave_offbeat_weight(verdicts, off, late)
    return late, unknown


def _leave_offbeat_weight(verdicts: list[dict], off: list[bool], late: np.ndarray) -> list[int]:
    """Take back a correction of more than ``WRONG_BEATS`` that no change of line stands behind. Where the bars before and after a run lie on one
    line, the recording went on as it was and what was read between is weight off the beat. A single bar is moved only where both sides can be read
    and lie on different lines. A side's line is read from ``SIDE_OK`` or more bars that are right in a row, or from two or more moved together. Returns the numbers of the
    single bars left because a side's line is not known."""
    marked = np.flatnonzero(off)
    runs = np.split(marked, np.flatnonzero(np.diff(marked) > 1) + 1) if len(marked) else []
    right = np.flatnonzero([v["state"] == "ok" for v in verdicts])
    rows = np.split(right, np.flatnonzero(np.diff(right) > 1) + 1) if len(right) else []
    line = {int(i): 0.0 for row in rows if len(row) >= SIDE_OK for i in row}       # one alone may be a slide crossing the beat
    line |= {int(i): float(late[i]) for run in runs if len(run) > 1 for i in run}
    unknown: list[int] = []
    for run in runs:
        if np.max(np.abs(late[run])) <= WRONG_BEATS:
            continue
        before = next((line[i] for i in range(run[0] - 1, -1, -1) if i in line), None)
        after = next((line[i] for i in range(run[-1] + 1, len(verdicts)) if i in line), None)
        both = before is not None and after is not None
        if len(run) == 1 and not both:
            unknown.append(verdicts[run[0]]["bar"])
        if both and abs(before - after) <= WRONG_BEATS or len(run) == 1 and not both:
            late[run] = 0.0
    return unknown


def nudge(verdicts: list[dict], source_s: list[float], beat_s: float, struck: np.ndarray | None = None) -> Nudge:
    """``(source times, beats late)`` for ``remake``: each beat of a run of moved bars gets the distance read between
    the middles of its bars; every other beat stays."""
    late = bar_shifts(verdicts, beat_s, struck)
    per_beat = np.zeros(BEATS * len(late))
    moved = np.flatnonzero(late)
    runs = np.split(moved, np.flatnonzero(np.diff(moved) > 1) + 1) if len(moved) else []
    for run in runs:
        beats = np.arange(BEATS * run[0], BEATS * (run[-1] + 1))
        per_beat[beats] = np.interp(beats, BEATS * run + (BEATS - 1) / 2, late[run])
    slid = bool(_slides(verdicts, beat_s))
    if slid:
        # read where the content lay, asked where it will play: far into a slide those are a good part of a bar apart
        read, j = per_beat, np.arange(len(per_beat))
        for _ in range(8):
            per_beat = np.interp(j + per_beat, j, read)
    at = np.asarray(source_s[: len(per_beat)], float)
    order = np.argsort(at, kind="stable")
    at, per_beat = at[order], per_beat[order]
    if slid:                             # a slide runs on past the file's first or last beat: no step there
        at, per_beat = np.concatenate([[-1e9], at, [1e9]]), np.pad(per_beat, 1, mode="edge")
    return at, per_beat


def _struck_beats(song) -> np.ndarray | None:
    """Where the drums of a build strike, in beats of the file."""
    drums = getattr(song, "stems", {}).get("drums")
    if drums is None:
        return None
    return (drum_hits(drums, song.rate) - song.beat0 / song.rate) * song.bpm / 60.0


def _count(verdicts: list[dict], state: str) -> int:
    return sum(v["state"] == state for v in verdicts)


def _better(new: list[dict], old: list[dict]) -> bool:
    """Fewer bars off, less distance off in all, and no fewer bars proven right."""
    def far(verdicts: list[dict]) -> float:
        return sum(abs(v["off_ms"]) for v in verdicts if v["state"] == "off")

    return _count(new, "off") < _count(old, "off") and far(new) < far(old) and _count(new, "ok") >= _count(old, "ok")


def song_verdict(verdicts: list[dict]) -> str:
    """``off``; ``steady, beat one not proven`` when nearly every bar is confirmed with none off or disputed; else
    ``not proven``. Never ``proven``: the check reads each bar against the song's own pattern, so a whole song half a
    beat or some beats beside its bar lines passes it (DJAI-538, shown on a made-up song)."""
    if _count(verdicts, "off"):
        return "off"
    steady = verdicts and not _count(verdicts, "disputed") and _count(verdicts, "ok") >= PROVEN_SHARE * len(verdicts)
    return "steady, beat one not proven" if steady else "not proven"


def summary(verdicts: list[dict], rounds: int) -> dict:
    """What the report keeps: the bars off with their distance, and those no verdict could be given for."""
    return {
        "verdict": song_verdict(verdicts),
        "bars": len(verdicts),
        "off": [{"bar": v["bar"], "off_ms": v["off_ms"]} for v in verdicts if v["state"] == "off"],
        "disputed": [v["bar"] for v in verdicts if v["state"] == "disputed"],
        "not_judged": [v["bar"] for v in verdicts if v["state"] == "not judged"],
        "mended_rounds": rounds,
    }


def bar_names(bars: list[int]) -> str:
    """``[3, 4, 5, 9]`` as "bars 3-5, 9"."""
    spans: list[list[int]] = []
    for bar in sorted(bars):
        if spans and bar == spans[-1][1] + 1:
            spans[-1][1] = bar
        else:
            spans.append([bar, bar])
    return "bars " + ", ".join(f"{a}-{b}" if b > a else f"{a}" for a, b in spans)


def checked(song: Song, track: Callable[[str], tuple] | None = None) -> list[dict]:
    """``bar_check``'s verdicts on a built song; ``track(path) -> (beats, downbeats)`` adds a tracker on its mix."""
    tracked = None
    if track is not None:
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "mix.wav")
            sf.write(path, song.mix, song.rate, subtype="FLOAT")
            try:
                tracked, downs = (np.asarray(x, float) for x in track(path))
                song.report["tracked_downbeats"] = downs.tolist()      # read again for beat one, then taken off
            except Exception as exc:      # no tracker is one witness fewer, not a reason for no song
                logging.getLogger(__name__).warning("no tracker on the finished mix: %s: %s", type(exc).__name__, exc)
                missed = f"no beat tracker on the finished file ({type(exc).__name__}): one witness fewer"
                if missed not in song.report["reasons"]:
                    song.report["reasons"].append(missed)
    verdicts = check_bars(song.stems, song.rate, song.bpm, song.beat0 / song.rate, song.bars, tracked)
    song.report["pattern_drift_ms"] = pattern_drift(verdicts)
    song.report["low_drum_judged"] = sum("low" in v.get("lags_ms", {}) for v in verdicts) / max(len(verdicts), 1)
    return verdicts


def mend(build: Callable[[tuple[Nudge, ...]], Song], check: Callable[[Song], list[dict]], rounds: int = ROUNDS,
         keep_source: bool = False) -> Song:
    """``build(nudges)`` remakes the song with ``clock=True``; ``check(song)`` gives ``bar_check``'s verdicts."""
    nudges: tuple[Nudge, ...] = ()
    song = build(nudges)
    verdicts = check(song)
    done = 0
    while done < rounds and any(_to_move(v) for v in verdicts):
        tried = (*nudges, nudge(verdicts, song.report["source_s"], 60.0 / song.bpm, _struck_beats(song)))
        new = build(tried)
        seen = check(new)
        if not _better(seen, verdicts):
            break
        song, verdicts, nudges, done = new, seen, tried, done + 1
    report = song.report
    if not keep_source:                       # ``quantised`` reads it too
        report.pop("source_s", None)
    found = report["bar_check"] = summary(verdicts, done)
    if unknown := _shifts(verdicts, 60.0 / song.bpm)[1]:
        report["reasons"].append(f"per-bar check: not known whether {bar_names(unknown)} sit on another line: nothing was moved there")
    if found["off"]:
        worst = max(abs(v["off_ms"]) for v in found["off"])
        report["reasons"].append(f"per-bar check: off the grid in {bar_names([v['bar'] for v in found['off']])}"
                                 f" (worst {worst} ms)")
        report["confidence"] = "low"
    return song


def remake_mended(mix: np.ndarray, stems: dict[str, np.ndarray], beats_s, downbeats_s, rate: int, *,
                  extra: dict[str, np.ndarray] | None = None, track: Callable[[str], tuple] | None = None,
                  keep_source: bool = False, split: bool = True, others: list | None = None, bpm: float | None = None) -> Song:
    """``one_tempo.remake`` with the per-bar check and repair; ``track`` as in ``checked``. Where the raw drums and
    bass hold one clear pulse and the tracker counted another, the pulse sets the tempo; where they count alike, a
    straight line at the pulse is built too and the one that reads better kept (``report["pulse"]["map"]``). The finished file must repeat at
    its own tempo (``report["pulse"]``). A pulse grid is built as one straight line: no step bends it. A song that changes
    its tempo and keeps each one is built part by part (``two_tempo``), unless ``split`` is off: a part is never cut
    again. ``bpm``: build at this tempo whatever the song's own rounds to. ``keep_source``: leave ``report["source_s"]``.
    ``others``: a list that gets ``(name, make)`` for every other candidate map, best first; ``make()`` finishes that one
    without building it again (``map_retry``). Where the played hits ask for another tempo than the straight line's, or
    show where the recording was cut (``line_fit``), ``fitted`` stands first in that list: it is built only when ``make()``
    is called, so the first build is the same with or without it."""
    if two_tempo.switched_on() and split and (tempos := two_tempo.plan(stems.get("drums"), stems.get("bass"), rate, beats_s, downbeats_s)):
        return two_tempo.make(remake_mended, mix, stems, beats_s, downbeats_s, rate, tempos, extra=extra, track=track, others=others)
    steady_beats, steady_downs, heard = steadied(stems, rate, beats_s, downbeats_s)

    builders: dict[int, Callable] = {}
    builds = 0

    def made(beats: np.ndarray, downs: np.ndarray, line: bool, other: float | None = None, held: tuple[Nudge, ...] = ()) -> Song:
        def build(nudges: tuple[Nudge, ...]) -> Song:
            nonlocal builds
            builds += 1
            forced = {"bpm": other or bpm} if other or bpm else {}
            song = remake(mix, stems, beats, downs, rate, extra=extra, nudges=(*held, *nudges), clock=True, **forced,
                          guard=None if line else keep_where_played, one_line=line, wanders=not heard["steady"],
                          **({"splice": True} if held and line and not nudges else {}))     # splices alone: cut, not stretched
            song.report["nudges"] = nudges           # what this build was bent by, for one more correction on top
            return song

        rounds = min(ROUNDS, max(MAX_BUILDS - builds - 1, 0))
        built = mend(build, lambda song_: checked(song_, track), rounds, keep_source=True)
        builders[id(built)] = build
        return built

    first = made(steady_beats, steady_downs, heard["used"])
    line_grid = steady_beats, steady_downs      # where the line map's beats lie in the recording
    built: dict[str, Song] = {"line" if heard["used"] else "followed": first}
    line = first if heard["used"] else None
    tracked = heard["tracked_bpm"]

    def straight() -> Song:
        nonlocal line_grid
        pulsed = min((heard["bpm"] * f for f in (0.5, 1.0, 2.0)), key=lambda t: abs(t / tracked - 1))
        line_grid = lined(stems, rate, pulsed, beats_s, downbeats_s)
        return made(*line_grid, True)

    def seen(song: Song) -> tuple[int, int]:
        return damage(song, mix, stems["drums"])

    if line is None and heard["steady"] and heard["score"] >= pulse.CLEAR and tracked:
        line = built["line"] = straight()
    native = line.report.get("native_bpm") if line is not None else None
    if native and not bpm and abs(native % 1.0 - 0.5) <= HALF_NEAR and builds < MAX_BUILDS:     # half way between two tempos: both
        other = float(np.floor(native) if line.bpm > native else np.ceil(native))
        tempo = min((heard["bpm"] * f for f in (0.5, 1.0, 2.0)), key=lambda t: abs(t / tracked - 1))
        built["line_other"] = made(*lined(stems, rate, tempo, beats_s, downbeats_s), True, other)
    name = _fewest(built, seen, heard["steady"])
    if _drift(built[name]) > DRIFT_MS:     # a wandering player: from the straight line, which no other step bends
        if line is None and tracked:
            line = built["line"] = straight()
        if line is not None:
            held = quantised(line, builders[id(line)], lambda done: checked(done, track))
            if held.report["quantised"]["rounds"]:
                built["quantised"] = held
    name = _fewest(built, seen, heard["steady"])
    if line is not None and builds < MAX_BUILDS and any(seen(line)) and (_drift(built[name]) > DRIFT_MS or _speed(built[name]) > BENT_PCT):
        built.update(smoothed(line, builders[id(line)], lambda done: checked(done, track), MAX_BUILDS - builds))
    name = _fewest(built, seen, heard["steady"])
    if name == "line" and builds < MAX_BUILDS and seen(built[name])[1]:
        if eased := eased_start(line, builders[id(line)], lambda done: checked(done, track)):
            built["eased"] = eased
            name = _fewest(built, seen, heard["steady"])
    best = built[name]
    # built as that map was: the straight line's builder made the smooth, eased and stretch maps
    remade = builders.get(id(best)) or (builders.get(id(line)) if line is not None else None)
    if builds < MAX_BUILDS and remade and seen(best) and (best.report.get("drift_over") or {}).get("song_drift"):
        if bent := trimmed(best, remade, lambda done: checked(done, track)):
            built["trimmed"] = bent
            name = _fewest(built, seen, heard["steady"])
    counts = {n: seen(s) for n, s in built.items()}
    heard_first = dict(heard)

    def finish(name: str) -> Song:
        heard = dict(heard_first)                # each candidate tells its own story
        song, heard["map"] = built[name], name
        song.report["damage"] = dict(counts)
        song.report.pop("nudges", None)
        say_where_drums_lie(song)
        song.report["builds"] = {"made": builds, "bound_hit": builds >= MAX_BUILDS}
        source = song.report.get("source_s", []) if keep_source else song.report.pop("source_s", [])
        # where every bar line of the song lies in the recording, ``[seconds of the song, seconds of the recording]``: whoever compares the two reads it here
        song.report["source_map"] = [[round(song.beat0 / song.rate + k * 60.0 / song.bpm, 4), round(float(at), 4)] for k, at in enumerate(source) if k % BEATS == 0]
        cuts = song.report.get("cut_beats", []) if keep_source else song.report.pop("cut_beats", [])
        jumps = fast_bars(source, cuts)
        if not heard["steady"] and (bar := tempo_leaves(source)):
            song.report["reasons"].append(f"the song changes its tempo: one tempo until bar {bar}, leave before it")
            song.report["one_tempo_until_bar"] = bar
            song.report["confidence"] = "low"
        if unsized := [v["bar"] for v in song.report["bar_check"]["off"] if v.get("off_ms") is None]:
            song.report["reasons"].append(f"how far {bar_names(unsized)} lie off the grid is not known: counted as no wrong bar when the map was chosen")
        if _speed(song) > MAX_SPEED_PCT and any(_speed(other) <= MAX_SPEED_PCT for other in built.values()):
            song.report["reasons"].append(f"every build within {MAX_SPEED_PCT:g} % of speed change has a bar more than a quarter beat off: one without was kept")
        if _speed(song) > MAX_SPEED_PCT:
            where = f" in {bar_names(jumps)}" if jumps else ""
            song.report["reasons"].append(f"the speed changes by {_speed(song):.0f} %{where}: hits can be lost there")
            song.report["confidence"] = "low"
            song.report["bar_check"]["verdict"] = "off"
        kicks = quantise.read(song.stems["drums"], song.rate, song.bpm, song.beat0 / song.rate)
        heard["kick_p95_ms"], heard["kick_missed_bars"] = kicks.p95_ms, list(kicks.missed_bars)
        heard["kick_drift_ms"] = round(_drift(song), 1)
        if heard["steady"] and heard["kick_drift_ms"] > DRIFT_MS:
            readable = song.report.get("low_drum_judged", 1.0) >= LOW_READABLE
            song.report["reasons"].append(f"the kicks move {heard['kick_drift_ms']:g} ms against a plain grid" if readable
                                          else "the kick drift is not readable on this low drum")
            song.report["confidence"] = "low"
        repeats = pulse.score_at(song.stems["drums"], song.rate, song.bpm, song.stems.get("bass"))
        song.report["pulse"] = {**heard, "finished_score": round(repeats, 2)}
        one = beat_one.read(song.stems, song.rate, song.beat0 / song.rate, 60.0 / song.bpm, song.bars,
                            song.report.get("tracked_downbeats"))       # kept: a move of the 1 reads with them again
        song.report["beat_one"] = {"shift_beats": one.shift, "margin": one.margin, "known": one.known,
                                   "first_choices": one.first_choices}
        side = half_beat.read(song.stems, song.rate, song.beat0 / song.rate, 60.0 / song.bpm, song.bars)
        song.report["half_beat"] = {"verdict": side.verdict, "leans": side.leans}
        if side.verdict == "off":
            song.report["reasons"].append(f"the {heard['map']} map sits between the beats, half a beat off")
            song.report["confidence"] = "low"
            song.report["bar_check"]["verdict"] = "off"      # the song fails by name, so that the DJ sees it
        another = heard["score"] >= pulse.CLEAR and heard["steady"] and not pulse.same_tempo(song.bpm, heard["bpm"])
        if repeats < REPEATS_AT_LEAST or another:
            song.report["reasons"].append(f"the finished file does not repeat at its own tempo (score {repeats:.2f}, raw "
                                          f"pulse {heard['bpm']:g} BPM): the grid is wrong")
            song.report["confidence"] = "low"
            song.report["bar_check"]["verdict"] = "off"
        return song

    if others is not None:
        ranked = sorted(sorted(built, key=ORDER.index), key=counts.__getitem__)
        others.extend((n, partial(finish, n)) for n in ranked if n != name)
        found = None if line is None else line_fit.fitted(line_fit.heard(stems, rate), line_grid[0])
        if found is not None:
            bent, cuts = found
            ones = [int(np.argmin(np.abs(line_grid[0] - at))) for at in line_grid[1]]

            def fitted() -> Song:
                built["fitted"] = made(bent, bent[ones], True, held=() if cuts is None else (cuts,))
                built["fitted"].report["fitted_line"] = line_fit.told(bent, cuts)
                counts["fitted"] = seen(built["fitted"])
                return finish("fitted")

            others.insert(0, ("fitted", fitted))
    return finish(name)


def _standing(song: Song) -> tuple[int, int]:
    """Lower is better: bars off, then bars not confirmed."""
    found = song.report["bar_check"]
    return len(found["off"]), len(found["disputed"]) + len(found["not_judged"])


def damage(song: Song, mix: np.ndarray, drums: np.ndarray) -> tuple[int, int]:
    """What is wrong with a build against the untouched song, counted: bars off, low hits missing, weaker or doubled, and
    each started millisecond the finished file drifts past its limits (``drift_over``). ``(readings not known, count)``: a
    build that could not be read never beats one that was."""
    found = song.report["bar_check"]
    if "hit_damage" not in song.report:
        source = np.asarray(song.report["source_s"], float)
        at = song.beat0 / song.rate + 60.0 / song.bpm * np.arange(len(source))
        song.report["hit_damage"] = asdict(hit_damage.read(song.mix, mix, drums, song.rate, source, at))
    if "drift_over" not in song.report:
        song.report["drift_over"] = drift_over(song)
    hits, over = song.report["hit_damage"], song.report["drift_over"]
    known = [v for v in over.values() if v is not None]
    return (len(over) - len(known), len(found["off"]) + hits["missing"] + hits["weaker"] + hits["doubled"] + sum(known))


def drift_over(song: Song) -> dict[str, int | None]:
    """Milliseconds past the limit, rounded up, of the two drift readings the finished file is judged by
    (``grid_view.verdict``): on the song's own drums (``song_drift``) and on the whole file (``grid_drift``), the start
    (``grid_start``) and ``one_tempo``. None where a reading cannot be taken: not known, never 0."""
    start = start_offset_ms(song)
    over = {"grid_start": None if start is None else max(int(np.ceil(abs(start) - START_MS)), 0)}
    for name, drums in (("song_drift", song.stems["drums"]), ("grid_drift", None)):
        over[name] = None
        try:
            measured = grid_view.measure(song.mix, bpm=song.bpm, beat1_s=song.beat0 / song.rate, intro_bars=0,
                                         drums=drums, rate=song.rate)
            found = next(c for c in grid_view.verdict(measured) if c.name == "grid_drift")
        except ValueError as exc:
            logging.getLogger(__name__).warning("%s not read: %s", name, exc)
            continue
        if found.judged and found.value is not None:
            over[name] = max(int(np.ceil(found.value - found.limit)), 0)
    slip = tempo_reading(song)
    over["one_tempo"] = None if not slip.judged else max(int(np.ceil(slip.value - slip.limit)), 0) if _in_ms(slip) else 0
    return over


def tempo_reading(song: Song) -> Check:
    """``file_check``'s ``one_tempo`` on the finished audio, as the one-tempo stage reads it."""
    if len(song.mix) <= MIN_TIMED_S * song.rate:
        return Check("one_tempo", True, None, None, "Not judged: too short.", judged=False)
    mono = resample_poly(np.asarray(song.mix, float).reshape(len(song.mix), -1).mean(axis=1), 1, song.rate // 22050)
    return file_check.check_tempo(mono, song.bpm)[0]


def _in_ms(check: Check) -> bool:
    """A failed reading of a slip or a jump (its other failures are in other units, or have no size)."""
    return (check.judged and not check.passed and check.value is not None
            and check.limit in (file_check.DRIFT_LIMIT_MS, file_check.STEP_LIMIT_MS))


def eased_start(line: Song, build: Callable[[tuple[Nudge, ...]], Song], check: Callable[[Song], list[dict]]) -> Song | None:
    """The straight or smooth map with its first bars moved where ``one_tempo`` reads them slipped early in the song: the bars up to the
    reading get the slip, and a ramp no steeper than the smooth curve's leaves them. None where nothing slips there."""
    slip = tempo_reading(line)
    source = np.asarray(line.report.get("source_s", []), float)
    if not (_in_ms(slip) and slip.limit == file_check.DRIFT_LIMIT_MS and slip.bar and slip.bar <= START_BARS and len(source)):
        return None
    late = 1.0 if "ms late" in slip.why else -1.0
    move = np.zeros(len(source))
    move[: BEATS * slip.bar] = late * slip.value / 1000 * line.bpm / 60.0
    order = np.argsort(source, kind="stable")
    at, move = source[order], smooth_map.eased(move)[order]
    song = build(((np.concatenate([[-1e9], at, [1e9]]), np.pad(move, 1, mode="edge")),))
    song.report["bar_check"] = summary(check(song), 0)
    return song


def _wrong_bar(song: Song) -> bool:
    """Is a bar of the build further off than ``WRONG_BEATS`` of its beat, by the bar check's own reading? A bar without a size counts as none."""
    return any(v.get("off_ms") is not None and abs(v["off_ms"]) > WRONG_BEATS * 60000.0 / song.bpm
               for v in song.report["bar_check"]["off"] if isinstance(v, dict))


def _fewest(built: dict[str, Song], counted: Callable[[Song], tuple[int, int]], steady: bool = True) -> str:
    """The build to keep: of those with no wrong bar (``WRONG_BEATS``) where any is, of those within the speed limit where any is. ``counted`` is what a
    build breaks (0: nothing):
    of the builds that break nothing the earliest of ``ORDER``, the straight line first as it is what a DJ program draws;
    where every build breaks something, the one that breaks least. Where the song holds no one pulse (``steady`` False),
    a map other than the followed one is taken only where every drift reading of it could be: a straight line stretches
    nothing and so damages no hit, which says nothing of a song that wanders."""
    pool = {n: s for n, s in built.items() if not _wrong_bar(s)} or built       # a build with a wrong bar never beats one with none
    fit = {n: s for n, s in pool.items() if _speed(s) <= MAX_SPEED_PCT} or pool
    if not steady and "followed" in fit:
        fit = {n: s for n, s in fit.items() if n == "followed" or not counted(s)[0]}
    if len(fit) == 1:
        return next(iter(fit))
    return min(sorted(fit, key=ORDER.index), key=lambda n: counted(fit[n]))


def quantised(song: Song, build: Callable[[tuple[Nudge, ...]], Song], check: Callable[[Song], list[dict]],
              rounds: int = ROUNDS) -> Song:
    """The song with its kicks' slow wander taken out of the map (``quantise``), a round kept only when the wander
    shrinks, the single hits come no further off and no more bars are off. ``report["quantised"]`` says the rounds kept and the largest stretch of a beat."""
    nudges: tuple[Nudge, ...] = ()
    base_off, kept, largest = len(song.report["bar_check"]["off"]), 0, 0.0
    now = quantise.read(song.stems["drums"], song.rate, song.bpm, song.beat0 / song.rate)
    for _ in range(rounds):
        move = quantise.wander(now.late_ms, song.bpm)
        source = np.asarray(song.report["source_s"][: len(move)], float)
        if not len(source) or not np.any(np.abs(move) > 0.005):
            break
        move = move[: len(source)]
        order = np.argsort(source, kind="stable")
        tried = (*nudges, (source[order], move[order]))
        new = build(tried)
        new.report["bar_check"] = summary(verdicts := check(new), 0)
        seen = quantise.read(new.stems["drums"], new.rate, new.bpm, new.beat0 / new.rate)
        # closer by the slow wander, the single hits no further off
        if _drift(new) >= _drift(song) - 1.0 or seen.p95_ms > now.p95_ms + 2.0 or _count(verdicts, "off") > base_off:
            break
        song, now, nudges, kept = new, seen, tried, kept + 1
        largest = max(largest, float(np.max(np.abs(np.diff(move)), initial=0.0)))
    song.report["quantised"] = {"rounds": kept, "largest_stretch_pct": round(100 * largest, 2)}
    return song


def start_offset_ms(song: Song) -> float | None:
    """Milliseconds the drums of the first stretch (``grid_view``'s, where an intro meets the song) sit after the grid
    lines; None where they cannot be timed."""
    try:
        windows = grid_view.measure(song.stems["drums"], bpm=song.bpm, beat1_s=song.beat0 / song.rate, intro_bars=0,
                                    drums=song.stems["drums"], rate=song.rate)["windows"]
    except ValueError:
        return None
    first = windows[0]["offset_ms"] if windows else None
    return None if first is None else float(first)


def trimmed(song: Song, build: Callable[[tuple[Nudge, ...]], Song], check: Callable[[Song], list[dict]]) -> Song | None:
    """``song`` with each stretch's offset on its own drums, as ``song_drift`` reads it, taken out of its own map. None
    where too few stretches can be read, or they all agree."""
    source = np.asarray(song.report.get("source_s", []), float)
    try:
        windows = grid_view.measure(song.stems["drums"], bpm=song.bpm, beat1_s=song.beat0 / song.rate, intro_bars=0,
                                    drums=song.stems["drums"], rate=song.rate)["windows"]
    except ValueError:
        return None
    read = [(w["bar"], w["offset_ms"]) for w in windows if w["offset_ms"] is not None]
    late = smooth_map.trim([b for b, _ in read], [o for _, o in read], grid_view.WIN_BARS, song.bpm, len(source))
    if not np.any(np.abs(late) > 0.005):
        return None
    order = np.argsort(source, kind="stable")
    ends = np.concatenate([[-1e9], source[order], [1e9]]), np.pad(late[order], 1, mode="edge")
    done = build((*song.report.get("nudges", ()), ends))
    done.report["bar_check"] = summary(check(done), 0)
    return done


def smoothed(line: Song, build: Callable[[tuple[Nudge, ...]], Song], check: Callable[[Song], list[dict]],
             spare: int = 1) -> dict[str, Song]:
    """``smooth``: the straight line bent along the slow course of its own hits (``smooth_map``), with the line's bar
    starts, so beat one is the same played beat. ``mended``: where that leaves bars off and a build is ``spare``, those bars
    moved by ramps no steeper than the curve's own. Nothing where the hits keep the line."""
    source = np.asarray(line.report.get("source_s", []), float)
    if not len(source):
        return {}
    curve = pulse.onsets(line.stems["drums"], line.rate, line.stems.get("bass"))
    late = smooth_map.course(curve, pulse.FRAME_HZ, line.beat0 / line.rate, line.bpm, len(source))
    if not np.any(np.abs(late) > 0.005):
        return {}
    order = np.argsort(source, kind="stable")
    at, late = source[order], late[order]
    held = (np.concatenate([[-1e9], at, [1e9]]), np.concatenate([late[:1], late, late[-1:]]))    # no step at the ends

    def checked_build(nudges: tuple[Nudge, ...]) -> tuple[Song, list[dict]]:
        song = build(nudges)
        verdicts = check(song)
        song.report["bar_check"] = summary(verdicts, 0)
        return song, verdicts

    bent, verdicts = checked_build((held,))
    shift = start_offset_ms(bent) or 0.0
    if abs(shift) > SHIFT_MS:     # one constant, so that the curve's start sits on the written grid as the intro does
        held = (held[0], held[1] + shift / 1000 * bent.bpm / 60.0)
        bent, verdicts = checked_build((held,))
        spare -= 1
    maps = {"smooth": bent}
    steps = smooth_map.stretches(curve, pulse.FRAME_HZ, line.beat0 / line.rate, line.bpm, len(source))[order]
    if spare > 1 and np.any(np.abs(steps) > 0.005):      # one straight line per stretch of the recording
        ends = np.concatenate([[-1e9], at, [1e9]]), np.pad(steps, 1, mode="edge")
        maps["stretches"] = checked_build((ends,))[0]
        spare -= 1
    if spare > 1 and (early := eased_start(bent, lambda more: build((held, *more)), check)):
        maps["eased"] = early
        spare -= 1
    if spare > 1 and any(_to_move(v) for v in verdicts):
        where, move = nudge(verdicts, bent.report["source_s"], 60.0 / bent.bpm, _struck_beats(bent))
        if len(where):
            ends = np.concatenate([[-1e9], where, [1e9]]), np.pad(smooth_map.eased(move), 1, mode="edge")
            maps["mended"] = checked_build((held, ends))[0]
    return maps


def _speed(song) -> float:
    return float(song.report.get("max_speed_change_pct", 0.0))


def say_where_drums_lie(song: Song) -> None:
    """Where the drum stem reads off the grid but the beat with bass does not, the reason says so in words: the grid
    follows the bass and the DJ judges the strokes. The reading itself and the confidence stay as they are."""
    said = next((r for r in song.report["reasons"] if r.startswith(DRUMS_OFF)), None)
    if said is None or "beat_bass" not in song.stems:
        return
    with_bass = measure_grid(song.stems["beat_bass"], song.rate, song.bpm, song.beat0, song.bars)
    if with_bass["measured"] and not with_bass["lost"] and with_bass["worst_ms"] <= CHECK_TOL_MS:
        bars, worst = said[len(DRUMS_OFF) :].removesuffix(" ms)").split(" (worst ")
        song.report["reasons"][song.report["reasons"].index(said)] = (
            f"in {bars} the drum strokes lie {worst} ms beside the bass; the beat with bass is within "
            f"{with_bass['worst_ms']:g} ms, and the grid follows it")


def tempo_leaves(source_s: list[float]) -> int | None:
    """The first bar from which the recording itself runs at another tempo and stays there: ``LEFT_BARS`` bars whose
    usual length in the source differs from that of the bars before by more than ``LEFT_PCT``. None where it never does."""
    bars = np.diff(np.asarray(source_s, float)[::BEATS])
    for i in range(LEFT_BARS, len(bars) - LEFT_BARS + 1):
        before, after = np.median(bars[:i]), bars[i : i + LEFT_BARS]
        if np.all(np.abs(after / before - 1.0) > LEFT_PCT / 100):
            return i + 1
    return None


def fast_bars(source_s: list[float], cuts: list[int] = ()) -> list[int]:
    """Bars holding a beat that runs more than ``MAX_SPEED_PCT`` beside the song's usual beat. ``cuts``: beats in which the recording
    was cut (``one_tempo.cut_beats``): the source time leaps there and nothing runs fast."""
    spans = np.diff(np.asarray(source_s, float))
    whole = np.ones(len(spans), bool)
    whole[[k for k in cuts if k < len(spans)]] = False
    if not whole.any():
        return []
    off = whole & (np.abs(spans / np.median(spans[whole]) - 1.0) > MAX_SPEED_PCT / 100)
    return sorted({int(i) // BEATS + 1 for i in np.flatnonzero(off)})


def _drift(song: Song) -> float:
    return pulse.kick_drift(song.stems["drums"], song.rate, song.bpm, song.beat0 / song.rate)


def lined(stems: dict[str, np.ndarray], rate: int, bpm: float, tracked_s, downbeats_s) -> tuple[np.ndarray, np.ndarray]:
    """``pulse.grid``, moved half a beat where the witnesses say its loudest hits are the off-beat (``half_beat``)."""
    beats, downs = pulse.grid(stems["drums"], rate, bpm, stems.get("bass"), downbeats_s=np.asarray(downbeats_s, float))
    if len(beats) < 8:
        return beats, downs
    beat = float(beats[1] - beats[0])
    said = half_beat.read(stems, rate, float(beats[0]), beat, len(beats) // BEATS, np.asarray(tracked_s, float))
    if said.verdict != "off":
        return beats, downs
    first = int(np.argmin(np.abs(beats - downs[0])))
    beats = beats + beat / 2
    named = pulse.named_one(beats, np.asarray(downbeats_s, float))
    return beats, beats[(first if named is None else named) :: BEATS]


def steadied(stems: dict[str, np.ndarray], rate: int, beats_s, downbeats_s) -> tuple[np.ndarray, np.ndarray, dict]:
    """The beats to build on: the tracker's, or a steady grid at the raw pulse where that is clear and the tracker
    counts something else."""
    beats, downs = np.asarray(beats_s, float), np.asarray(downbeats_s, float)
    found = pulse.read(stems["drums"], rate, stems.get("bass"))
    tracked = 60.0 / float(np.median(np.diff(beats))) if len(beats) > 8 else 0.0
    told = {"bpm": found.bpm, "score": round(found.score, 2), "steady": found.steady, "tracked_bpm": round(tracked, 1),
            "used": False}
    if not found.clear or (tracked and pulse.same_tempo(tracked, found.bpm)):
        return beats, downs, told
    bpm = found.bpm * (2.0 if found.bpm < USUAL_BPM[0] else 0.5 if found.bpm > USUAL_BPM[1] else 1.0)
    beats, downs = lined(stems, rate, bpm, beats, downs)
    return beats, downs, {**told, "used": True}
