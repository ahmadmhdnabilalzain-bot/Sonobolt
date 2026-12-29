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
from pathlib import Path

import numpy as np
import soundfile as sf

from .bar_check import BEATS, FAR_S, check_bars, pattern_drift
from . import beat_one, half_beat, pulse, quantise, smooth_map
from .map_guard import keep_where_played
from .one_tempo import Song, remake

ROUNDS = 3
LOW_READABLE = 1 / 3         # fewer bars judged from the low drum than this share: its drift is not a number
BENT_PCT = 1.0               # a map changing speed by more than this bends within bars: a smooth one is tried
MAX_BUILDS = 8               # remakes of one song in all, every map and repair round counted: minutes each
TRACKER_NEAR_MS = 60.0                   # a tracker this close to the patterns' distance confirms a far move
REPEATS_AT_LEAST = 0.8                   # ``pulse`` score of a finished file at its own tempo: lower, the grid is wrong
USUAL_BPM = (70.0, 180.0)                # a pulse outside this is counted double or half
MAX_SPEED_PCT = 12.0                     # a local speed change above this damages hits (made-up kicks: whole up to
#                                          12 %, lost from 18 %): the song fails, and a steady one takes the line
LOST_BARS = 2                            # more bars off than this beyond the followed map: the line is not where the song is
DRIFT_MS, DRIFT_GAIN_MS = 10.0, 3.0      # the kicks against a plain grid: more is said; a map must gain this to win on it
PROVEN_SHARE = 0.95                      # of a song's bars confirmed, with none off or disputed, to call its grid proven
BRIDGE_BARS, BRIDGE_BEATS = 2, 0.1      # unjudged bars between two off bars this close in distance are moved with them

Nudge = tuple[np.ndarray, np.ndarray]


def _to_move(v: dict) -> bool:
    """A bar that is off, and by so little or so well confirmed that the map may be moved there: a far jump only the
    patterns see may be a bar played off the beat on purpose, so the simpler grid stays (and the bar is still named)."""
    if v["state"] != "off":
        return False
    tracker = v.get("lags_ms", {}).get("tracker")
    return abs(v["off_ms"]) <= 1000 * FAR_S or (tracker is not None and abs(tracker - v["off_ms"]) <= TRACKER_NEAR_MS)


def bar_shifts(verdicts: list[dict], beat_s: float) -> np.ndarray:
    """Beats each bar sits late (0 where it is not moved). A distance is only known to a whole beat: it is read as the
    one nearest the neighbouring bar, starting from a bar that is right, so a slow drift past half a beat is followed."""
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
    return late


def nudge(verdicts: list[dict], source_s: list[float], beat_s: float) -> Nudge:
    """``(source times, beats late)`` for ``remake``: each beat of a run of moved bars gets the distance read between
    the middles of its bars; every other beat stays."""
    late = bar_shifts(verdicts, beat_s)
    per_beat = np.zeros(BEATS * len(late))
    moved = np.flatnonzero(late)
    runs = np.split(moved, np.flatnonzero(np.diff(moved) > 1) + 1) if len(moved) else []
    for run in runs:
        beats = np.arange(BEATS * run[0], BEATS * (run[-1] + 1))
        per_beat[beats] = np.interp(beats, BEATS * run + (BEATS - 1) / 2, late[run])
    at = np.asarray(source_s[: len(per_beat)], float)
    order = np.argsort(at, kind="stable")
    return at[order], per_beat[order]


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
        tried = (*nudges, nudge(verdicts, song.report["source_s"], 60.0 / song.bpm))
        new = build(tried)
        seen = check(new)
        if not _better(seen, verdicts):
            break
        song, verdicts, nudges, done = new, seen, tried, done + 1
    report = song.report
    if not keep_source:                       # ``quantised`` reads it too
        report.pop("source_s", None)
    found = report["bar_check"] = summary(verdicts, done)
    if found["off"]:
        worst = max(abs(v["off_ms"]) for v in found["off"])
        report["reasons"].append(f"per-bar check: off the grid in {bar_names([v['bar'] for v in found['off']])}"
                                 f" (worst {worst} ms)")
        report["confidence"] = "low"
    return song


def remake_mended(mix: np.ndarray, stems: dict[str, np.ndarray], beats_s, downbeats_s, rate: int, *,
                  extra: dict[str, np.ndarray] | None = None, track: Callable[[str], tuple] | None = None) -> Song:
    """``one_tempo.remake`` with the per-bar check and repair; ``track`` as in ``checked``. Where the raw drums and
    bass hold one clear pulse and the tracker counted another, the pulse sets the tempo; where they count alike, a
    straight line at the pulse is built too and the one that reads better kept (``report["pulse"]["map"]``). The finished file must repeat at
    its own tempo (``report["pulse"]``). A pulse grid is built as one straight line: no step bends it."""
    steady_beats, steady_downs, heard = steadied(stems, rate, beats_s, downbeats_s)

    builders: dict[int, Callable] = {}
    builds = 0

    def made(beats: np.ndarray, downs: np.ndarray, line: bool) -> Song:
        def build(nudges: tuple[Nudge, ...]) -> Song:
            nonlocal builds
            builds += 1
            return remake(mix, stems, beats, downs, rate, extra=extra, nudges=nudges, clock=True,
                          guard=None if line else keep_where_played, one_line=line)

        rounds = min(ROUNDS, max(MAX_BUILDS - builds - 1, 0))
        built = mend(build, lambda song_: checked(song_, track), rounds, keep_source=True)
        builders[id(built)] = build
        return built

    song, heard["map"] = made(steady_beats, steady_downs, heard["used"]), "line" if heard["used"] else "followed"
    line = song if heard["used"] else None
    tracked = heard["tracked_bpm"]
    if not heard["used"] and heard["steady"] and heard["score"] >= pulse.CLEAR and tracked:
        bpm = min((heard["bpm"] * f for f in (0.5, 1.0, 2.0)), key=lambda t: abs(t / tracked - 1))
        line = made(*lined(stems, rate, bpm, beats_s, downbeats_s), True)
        if _plainer(line, song):
            song, heard["map"] = line, "line"
    if _drift(song) > DRIFT_MS:     # a wandering player: from the straight line, which no other step bends
        if line is None and tracked:
            bpm = min((heard["bpm"] * f for f in (0.5, 1.0, 2.0)), key=lambda t: abs(t / tracked - 1))
            line = made(*lined(stems, rate, bpm, beats_s, downbeats_s), True)
        if line is not None:
            held = quantised(line, builders[id(line)], lambda built: checked(built, track),
                             min(ROUNDS, max(MAX_BUILDS - builds, 0)))
            if held.report["quantised"]["rounds"] and _drift(held) < _drift(song) \
                    and len(held.report["bar_check"]["off"]) <= len(song.report["bar_check"]["off"]):
                song, heard["map"] = held, "quantised"
    if line is not None and builds < MAX_BUILDS and (_drift(song) > DRIFT_MS or _speed(song) > BENT_PCT):
        bent = smoothed(line, builders[id(line)], lambda built: checked(built, track))
        if bent is not None and _gains(bent, song) and _speed(bent) <= MAX_SPEED_PCT \
                and len(bent.report["bar_check"]["off"]) <= len(song.report["bar_check"]["off"]) \
                + (LOST_BARS if _speed(song) > BENT_PCT else 0):      # a bent map loses hits: a named bar costs less
            song, heard["map"] = bent, "smooth"
    song.report["builds"] = {"made": builds, "bound_hit": builds >= MAX_BUILDS}
    jumps = fast_bars(song.report.pop("source_s", []))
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
                        song.report.pop("tracked_downbeats", None))
    song.report["beat_one"] = {"shift_beats": one.shift, "margin": one.margin, "known": one.known,
                               "first_choices": one.first_choices}
    side = half_beat.read(song.stems, song.rate, song.beat0 / song.rate, 60.0 / song.bpm, song.bars)
    song.report["half_beat"] = {"verdict": side.verdict, "leans": side.leans}
    if side.verdict == "off":
        song.report["reasons"].append("the grid may sit between the beats, half a beat off")
        song.report["confidence"] = "low"
    another = heard["score"] >= pulse.CLEAR and heard["steady"] and not pulse.same_tempo(song.bpm, heard["bpm"])
    if repeats < REPEATS_AT_LEAST or another:
        song.report["reasons"].append(f"the finished file does not repeat at its own tempo (score {repeats:.2f}, raw "
                                      f"pulse {heard['bpm']:g} BPM): the grid is wrong")
        song.report["confidence"] = "low"
        song.report["bar_check"]["verdict"] = "off"
    return song


def _standing(song: Song) -> tuple[int, int]:
    """Lower is better: bars off, then bars not confirmed."""
    found = song.report["bar_check"]
    return len(found["off"]), len(found["disputed"]) + len(found["not_judged"])


def _plainer(line: Song, followed: Song) -> bool:
    """Whether a steady song is better on the straight line. A DJ program lays a plain grid, and the pattern readings
    cannot see a slow drift: the smaller kick drift decides first, then the bars off, then the bars not confirmed. A line
    that loses the place (``LOST_BARS`` more bars off) never wins."""
    off, unsure = _standing(line)
    base_off, base_unsure = _standing(followed)
    if off > base_off + LOST_BARS:
        return False
    if _speed(followed) > MAX_SPEED_PCT >= _speed(line):
        return True
    drift, base = _drift(line), _drift(followed)
    if abs(drift - base) > DRIFT_GAIN_MS:
        return drift < base
    return (off, unsure) < (base_off, base_unsure)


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


def smoothed(line: Song, build: Callable[[tuple[Nudge, ...]], Song], check: Callable[[Song], list[dict]]) -> Song | None:
    """The straight line bent along the slow course of its own hits (``smooth_map``), with the line's bar starts, so beat
    one is the same played beat; None where the hits keep the line."""
    source = np.asarray(line.report.get("source_s", []), float)
    if not len(source):
        return None
    curve = pulse.onsets(line.stems["drums"], line.rate, line.stems.get("bass"))
    late = smooth_map.course(curve, pulse.FRAME_HZ, line.beat0 / line.rate, line.bpm, len(source))
    if not np.any(np.abs(late) > 0.005):
        return None
    order = np.argsort(source, kind="stable")
    at, late = source[order], late[order]
    held = (np.concatenate([[-1e9], at, [1e9]]), np.concatenate([late[:1], late, late[-1:]]))    # no step at the ends
    song = build((held,))
    song.report["bar_check"] = summary(check(song), 0)
    return song


def _gains(bent: Song, song: Song) -> bool:
    """Whether the bent map holds the song's patterns closer to the grid. Read from the patterns, as a busy low drum
    misleads the kick reading (seen on real songs); the kicks decide only where the patterns cannot be read."""
    new, old = bent.report.get("pattern_drift_ms"), song.report.get("pattern_drift_ms")
    if new is None or old is None:
        return _drift(bent) < _drift(song) - DRIFT_GAIN_MS
    if _speed(song) > BENT_PCT >= _speed(bent):       # bending bar by bar is the last resort: it doubles hits
        return new <= max(old, DRIFT_MS)
    return new < old - DRIFT_GAIN_MS


def _speed(song) -> float:
    return float(song.report.get("max_speed_change_pct", 0.0))


def fast_bars(source_s: list[float]) -> list[int]:
    """Bars holding a beat that runs more than ``MAX_SPEED_PCT`` beside the song's usual beat."""
    spans = np.diff(np.asarray(source_s, float))
    if not len(spans):
        return []
    off = np.abs(spans / np.median(spans) - 1.0) > MAX_SPEED_PCT / 100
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
