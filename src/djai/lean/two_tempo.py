"""A song that changes its tempo and keeps each one: every part straight at its own, joined bar line on bar line (DJAI-538, 662).

One tempo for the whole file would stretch a part by the ratio of the two. Instead the parts are read from the drum and bass
hits, never from a tracker's word (it counts other things over the very passages that matter): windows of the recording say
which pulse each stretch holds, and a part counts when it holds one clear pulse for eight bars or more. Each part is built
at its own tempo, and each is cut on its own bar line, so that nothing runs across a change at the wrong speed.

What lies between two parts:
- a bar or less: the next part begins on its own bar line and what does not fit a bar is left out, named with its length
  (so too a break of up to a bar of each that holds no count);
- more, every beat of it within ``SPEED`` of one of the two tempos (a ramp): each beat is re-timed to that tempo, whole
  bars at the first and then whole bars at the second, the beats that fill no bar left out;
- anything else: the passage holds no beat a grid could be laid on. It is carried as it is in the earlier part, and the song
  says that its grid there is not known.

The file keeps the first tempo as its tempo; the report names every bar at which another begins (``tempo_grid``). A slow
slide or a wander is not a change and is left to the one-tempo maps. A DJ program shows such a file right only where it
follows tempo changes (dynamic or variable analysis), which is not tested here.

It is off unless ``DJAI_TWO_TEMPOS=1`` (2 January 2027). Of the songs in the parts release two change tempo. One (71, four
tempos) still breaks a grid limit built in parts: one part's drums lie on their lines while the rest of the record lies
about 20 ms after them, and no place for the line is right for both. The other (73) is not yet proven. Until both are
clean every song is built at one tempo.
"""
from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass, replace

import numpy as np
import soxr

from . import pulse, tempo_grid
from .one_tempo import Song, attacks, render

SWITCH = "DJAI_TWO_TEMPOS"   # "1": a song that changes its tempo is built in parts; else every song is built at one tempo
BEATS = 4
JUMP = 0.06                  # tempos further apart than this are two tempos, not a drift
WIN_S, HOP_S = 10.0, 1.0     # the windows the hits are read over
LEAVES = 0.5                 # a window keeps the song's tempo where that tempo scores this share of the window's best
SAME_RUN = 0.015             # windows this close in tempo are one run
LOOSE_BARS = 16              # a last stretch of another tempo shorter than this plays as recorded (2 January 2027)
LEAST_BEATS = 32             # eight bars: a shorter run is an ending or a passage, not a tempo to lay a grid on
ALIKE, ALIKE_TOL = (2 / 3, 3 / 4, 4 / 3, 3 / 2), 0.015      # the same pulse counted otherwise: not another tempo
SPEED = 0.12                 # no beat of a ramp is played faster or slower than this (``bar_mend.MAX_SPEED_PCT``)
MOVE_LEAST_S, MOVE_MOST_S = 0.005, 0.040
MOVE_GAIN_S = 0.00245        # the reader's own noise: a move it does not read as nearer by more than this is not made     # a part's lines are moved onto its kick by more than the first, never by more than the second
KICK_BARS, KICK_HELD_S = 8, 0.010            # a steady kick: on the lines of this many bars, half of them this near their middle
KICK_SHARE, KICK_SAME_S = 0.1, 0.030         # a part with less of its level in the low end has no kick; a low hit's attack is this near it
PATTERN = 0.6                # a bar holds a part's pattern at this share of the usual bar of its core
HOLDS = 0.5                  # a bar lies on a part's grid at this share of the usual bar of its core
ON_GRID_S = 0.030
ARRIVED = 0.03               # a ramp is over where a tracker's beats of a bar run this close to the next tempo
SNAP_S = 0.040               # a tracker's beat is put on the drum attack this near
JOIN_S = 0.005
TAIL_BEATS = 8               # of what follows given to a part's build, so that its last bar is whole
MARGIN_S = 0.5               # of audio each side of a re-timed passage
SEAM_BARS, SIDE_BARS, SEAM_GAIN = 2, 8, 1.02   # an ordered bar is looked around this far; another must read clearly better


def switched_on() -> bool:
    """Only ``DJAI_TWO_TEMPOS=1`` builds a song that changes its tempo in parts."""
    return os.environ.get(SWITCH, "").strip() == "1"


@dataclass(frozen=True)
class Run:
    """A stretch of the recording that holds one pulse. ``from_s``/``to_s``: the middles of its first and last window."""

    bpm: float
    from_s: float
    to_s: float
    grid: tuple[float, float] = (0.0, 0.0)      # (a bar line s, seconds a beat) of its own straight grid


@dataclass(frozen=True)
class Step:
    """Where one part gives way to the next, in seconds of the recording."""

    leaves_s: float                  # where the first part's bars stop lying on its grid
    end_s: float                     # its last bar line in the song built
    start_s: float                   # the next part's first bar line
    beats: tuple[float, ...] = ()    # a ramp: its beats from ``end_s`` to ``start_s``, both ends included
    counts: tuple[int, int] = (0, 0)   # beats of it counted at the first tempo; from which beat on at the second
    read: bool = True                # False: the passage holds no beat, carried as it is by the first part


@dataclass(frozen=True)
class Plan:
    runs: tuple[Run, ...]
    steps: tuple[Step, ...]


def _fold(bpm: float) -> float:
    while bpm < 70.0:
        bpm *= 2
    while bpm > 180.0:
        bpm /= 2
    return float(bpm)


def _apart(a: float, b: float) -> bool:
    """Two tempos, and not one pulse counted two ways."""
    return not pulse.same_tempo(a, b, JUMP) and not any(pulse.same_tempo(a, b * f, ALIKE_TOL) for f in ALIKE)


def _windows(drums: np.ndarray, rate: int, bass: np.ndarray | None) -> list[tuple[float, float]]:
    """``(middle s, pulse)`` of every window that has one: the tempo most windows read, wherever that still reads well too."""
    curve = pulse.onsets(drums, rate, bass)
    size, hop = int(WIN_S * pulse.FRAME_HZ), int(HOP_S * pulse.FRAME_HZ)
    bpms = np.arange(pulse.BPM_SPAN[0], pulse.BPM_SPAN[1] + pulse.BPM_STEP / 2, pulse.BPM_STEP)
    read = []
    for a in range(0, len(curve) - size + 1, hop):
        found = pulse.scores(curve[a : a + size], bpms)
        if found.max() >= pulse.CLEAR:
            read.append((a / pulse.FRAME_HZ + WIN_S / 2, _fold(float(bpms[int(found.argmax())])), found))
    if not read:
        return []
    bests = np.array([bpm for _, bpm, _ in read])
    main = float(bests[int(np.argmax((np.abs(bests[:, None] / bests[None, :] - 1.0) <= SAME_RUN).sum(axis=1)))])
    near = np.zeros(len(bpms), bool)
    for f in (0.5, 1.0, 2.0):
        near |= np.abs(bpms / (main * f) - 1.0) <= 0.01
    return [(at, main if float(found[near].max()) >= LEAVES * float(found.max()) else bpm) for at, bpm, found in read]


def runs(drums: np.ndarray, rate: int, bass: np.ndarray | None = None) -> list[Run]:
    """The parts of a song that changes its tempo; empty where it does not, or where a part does not read cleanly."""
    if len(drums) < 2 * WIN_S * rate:
        return []
    groups: list[list[tuple[float, float]]] = []
    for at, bpm in _windows(drums, rate, bass):
        if groups and pulse.same_tempo(bpm, float(np.median([b for _, b in groups[-1]])), SAME_RUN):
            groups[-1].append((at, bpm))
        else:
            groups.append([(at, bpm)])
    long = [Run(float(np.median([b for _, b in g])), g[0][0], g[-1][0]) for g in groups]
    long = [r for r in long if (r.to_s - r.from_s + WIN_S / 2) * r.bpm / 60.0 >= LEAST_BEATS]
    joined: list[Run] = []
    last = 0.0
    for run in long:                   # neighbours that are no jump apart are one part: a slide chains into one
        if joined and not _apart(run.bpm, last):
            had = joined[-1]
            longer = had.bpm if had.to_s - had.from_s >= run.to_s - run.from_s else run.bpm
            joined[-1] = Run(longer, had.from_s, run.to_s)
        else:
            joined.append(run)
        last = run.bpm
    if len(joined) < 2:
        return []
    out = []
    for run in joined:
        a, b = int(run.from_s * rate), int(run.to_s * rate)
        found = pulse.read(drums[a:b], rate, None if bass is None else bass[a:b])
        if not (found.clear and pulse.same_tempo(found.bpm, run.bpm)):
            return []                  # a part that wanders is no second tempo: the one-tempo maps have it
        out.append(replace(run, bpm=_fold(found.bpm)))
    return out


def loose_end(drums: np.ndarray, rate: int, bass: np.ndarray | None = None, downbeats_s=()) -> float | None:
    """The second from which the end of a song is to play as recorded: where its drums leave the grid of its tempo and do not come back to
    it. None where they hold it to the end or only fall silent (the grid runs on by itself), and where what follows holds one other tempo
    for ``LOOSE_BARS`` bars or more (that is a second part)."""
    if len(drums) < 2 * WIN_S * rate:
        return None
    windows = _windows(drums, rate, bass)
    if not windows:
        return None
    bpms = np.array([bpm for _, bpm in windows])
    main = float(bpms[int(np.argmax((np.abs(bpms[:, None] / bpms[None, :] - 1.0) <= SAME_RUN).sum(axis=1)))])
    held = [at for at, bpm in windows if pulse.same_tempo(bpm, main, SAME_RUN)]
    run = _on_grid(drums, rate, bass, Run(main, held[0], held[-1]), np.asarray(downbeats_s, float))
    curve = pulse.onsets(drums, rate, bass)
    fits, bar_s = _fits(curve, run), BEATS * run.grid[1]
    end_s = len(drums) / rate
    lines = _lines(run, run.from_s, end_s - bar_s)
    on = [fits(s) for s in lines]
    # the last BEATS bars in a row that lie on the grid: one bar of scattered hits does so by chance, and a break before them changes nothing
    holding = [i for i in range(len(on) - BEATS + 1) if all(on[i : i + BEATS])]
    if not holding:
        return None
    leaves = float(lines[holding[-1] + BEATS - 1]) + bar_s
    if end_s - leaves < bar_s:
        return None
    strength = lambda a, b: float(curve[int(a * pulse.FRAME_HZ) : int(b * pulse.FRAME_HZ)].mean())
    usual = float(np.median([strength(s, s + bar_s) for s in _lines(run, run.from_s, run.to_s - bar_s)]))
    if max(strength(s, min(s + bar_s, end_s)) for s in np.arange(leaves, end_s - 0.5 * bar_s, bar_s)) < HOLDS * usual:
        return None                                              # silence, or a fade: nothing to follow or to bend
    after = [bpm for at, bpm in windows if at - WIN_S / 2 >= leaves]
    if after and all(pulse.same_tempo(bpm, after[0], SAME_RUN) and not pulse.same_tempo(bpm, main, SAME_RUN) for bpm in after) \
            and (end_s - leaves) * after[0] / 60.0 >= BEATS * LOOSE_BARS:
        return None                                              # another tempo, long enough to be a part of its own
    return leaves


def _on_grid(drums: np.ndarray, rate: int, bass: np.ndarray | None, run: Run, downbeats_s: np.ndarray) -> Run:
    """``run`` with its own straight grid, its bar lines on the beat of four a tracker's downbeats name."""
    a, b = int(run.from_s * rate), int(run.to_s * rate)
    inside = downbeats_s[(downbeats_s >= run.from_s) & (downbeats_s < run.to_s)] - run.from_s
    beats, downs = pulse.grid(drums[a:b], rate, run.bpm, None if bass is None else bass[a:b], downbeats_s=inside)
    period = float(np.median(np.diff(beats)))
    return replace(run, bpm=60.0 / period, grid=(run.from_s + float(downs[0]), period))


def _lines(run: Run, a: float, b: float) -> np.ndarray:
    """The bar lines of ``run``'s grid from ``a`` to ``b`` seconds."""
    t0, beat = run.grid
    bar = BEATS * beat
    return t0 + bar * np.arange(np.ceil((a - t0) / bar), np.floor((b - t0) / bar) + 1)


def _bar(curve: np.ndarray, start_s: float, bar_s: float) -> np.ndarray | None:
    """A bar of the onset curve at 64 places, its middle taken out; None past the ends of the song."""
    at = (start_s + np.arange(64) * bar_s / 64) * pulse.FRAME_HZ
    if at[0] < 0 or at[-1] >= len(curve) - 1:
        return None
    x = np.interp(at, np.arange(len(curve)), curve)
    return x - x.mean()


def _pattern(curve: np.ndarray, run: Run) -> Callable[[float], float]:
    """How like the usual bar of ``run`` the bar at a second is (-1 to 1), its threshold taken from the core's own bars."""
    bar_s = BEATS * run.grid[1]
    core = [x for s in _lines(run, run.from_s, run.to_s - bar_s) if (x := _bar(curve, s, bar_s)) is not None]
    usual = np.mean(core, axis=0)

    def like(start_s: float) -> float:
        x = _bar(curve, start_s, bar_s)
        return -1.0 if x is None else float(x @ usual / (np.linalg.norm(x) * np.linalg.norm(usual) + 1e-12))

    least = PATTERN * float(np.median([float(x @ usual / (np.linalg.norm(x) * np.linalg.norm(usual) + 1e-12)) for x in core]))
    return lambda start_s: like(start_s) - least


def _share(curve: np.ndarray, run: Run, start_s: float) -> float:
    """How much more of the hits of the bar at a second lie on ``run``'s eighth notes than would by chance."""
    t0, beat = run.grid
    step = beat / 2
    a, b = int(max(start_s, 0) * pulse.FRAME_HZ), int((start_s + BEATS * beat) * pulse.FRAME_HZ)
    seg = curve[a:b]
    if seg.sum() <= 0:
        return 0.0
    late = (np.arange(a, a + len(seg)) / pulse.FRAME_HZ - t0 + step / 2) % step - step / 2
    on = np.abs(late) <= ON_GRID_S
    return float(seg[on].sum() / seg.sum() - on.mean())


def _fits(curve: np.ndarray, run: Run) -> Callable[[float], bool]:
    """Whether the hits of the bar at a second lie on ``run``'s grid, as those of its core do."""
    bar_s = BEATS * run.grid[1]
    least = HOLDS * float(np.median([_share(curve, run, s) for s in _lines(run, run.from_s, run.to_s - bar_s)]))
    return lambda start_s: _share(curve, run, start_s) >= least


def count(beats: tuple[float, ...], first: float, then: float) -> tuple[int, int] | None:
    """A ramp's beats counted on whole bars at ``first`` seconds a beat and then at ``then``: ``(beats of the first, the
    beat the second begins at)``, the split that plays no beat further from its tempo than any other would. None where every
    split plays one more than ``SPEED`` off it, or where a beat of the ramp is near neither tempo."""
    spans = np.diff(np.asarray(beats, float))
    if not len(spans) or np.any(np.minimum(np.abs(spans / first - 1), np.abs(spans / then - 1)) > SPEED):
        return None
    left = len(spans) % BEATS
    best = None
    for keep in range(0, len(spans) - left + 1, BEATS):
        speed = np.concatenate((np.abs(spans[:keep] / first - 1), np.abs(spans[keep + left :] / then - 1)))
        worst = float(speed.max()) if len(speed) else 0.0
        if worst <= SPEED and (best is None or worst < best[0]):
            best = worst, keep, keep + left
    return None if best is None else best[1:]


def _arrived(entry: float, q: Run, beats_s: np.ndarray) -> float:
    """``entry`` moved on, bar by bar, to where a tracker's beats run at ``q``'s tempo: the last beats of a ramp fit the grid
    they are nearing by chance. ``entry`` itself where the tracker never says so."""
    bar_s = BEATS * q.grid[1]
    for s in np.arange(entry, q.from_s + WIN_S, bar_s):
        spans = np.diff(beats_s[(beats_s >= s - SNAP_S) & (beats_s <= s + bar_s + SNAP_S)])
        spans = spans / np.maximum(np.round(spans / q.grid[1]), 1.0)           # a beat the tracker missed counts as two
        if len(spans) >= BEATS - 1 and abs(float(np.mean(spans)) / q.grid[1] - 1.0) <= ARRIVED:
            return float(s)
    return entry


def _step(curve: np.ndarray, p: Run, q: Run, beats_s: np.ndarray, hits_s: np.ndarray) -> Step | None:
    """Where ``p`` gives way to ``q``."""
    holds_q = _pattern(curve, q)
    bar_q = BEATS * q.grid[1]
    entry = next((float(s) for s in _lines(q, max(p.from_s, p.to_s - WIN_S), q.from_s + WIN_S)
                  if holds_q(s) >= 0 and holds_q(s + bar_q) >= 0 and _share(curve, q, s) > _share(curve, p, s)), None)
    if entry is None:
        return None
    fits_p = _fits(curve, p)
    bar_p = BEATS * p.grid[1]
    leaves, missed = None, 0
    for s in _lines(p, max(p.from_s, p.to_s - WIN_S), entry + ON_GRID_S - bar_p):
        if fits_p(s):
            leaves, missed = float(s) + bar_p, 0
        elif (missed := missed + 1) == 2:
            break
    if leaves is None:
        return None

    def on_a_bar_line() -> Step:
        """The next part begins on the first of its bar lines after the first part's last."""
        start = float(_lines(q, leaves - ON_GRID_S, entry + bar_q)[0])
        if _share(curve, p, start) > _share(curve, q, start):       # the bar there is still the first part's
            start = entry
        return Step(leaves, leaves, start)

    if entry - leaves <= bar_p + ON_GRID_S:
        return on_a_bar_line()
    later = _arrived(entry, q, beats_s)
    short = min(p.grid[1], q.grid[1])
    ramp = beats_s[(beats_s > leaves + 0.5 * short) & (beats_s < later - 0.5 * short)]
    snapped = []
    for t in ramp:
        near = hits_s[np.abs(hits_s - t) <= SNAP_S] if len(hits_s) else hits_s
        snapped.append(float(near[np.argmin(np.abs(near - t))]) if len(near) else float(t))
    beats = (leaves, *snapped, later)
    if counts := count(beats, p.grid[1], q.grid[1]):
        return Step(leaves, leaves, later, beats, counts)
    if entry - leaves <= bar_p + bar_q + ON_GRID_S:               # a break of a bar or so that holds no count: left out
        return on_a_bar_line()
    return Step(leaves, float(_lines(p, leaves - ON_GRID_S, entry + ON_GRID_S)[-1]), entry, read=False)


def plan(drums: np.ndarray, bass: np.ndarray | None, rate: int, beats_s, downbeats_s) -> Plan | None:
    """The parts of a song of more than one tempo and what lies between them; None for a song of one."""
    if drums is None:
        return None
    beats, downs = np.asarray(beats_s, float), np.asarray(downbeats_s, float)
    found = runs(drums, rate, bass)
    if not found:
        return None
    found = [_on_grid(drums, rate, bass, run, downs) for run in found]
    curve = pulse.onsets(drums, rate, bass)
    hits, strength = attacks(drums, rate)
    hits = hits[strength > np.median(strength)] if len(hits) else hits
    steps = [_step(curve, p, q, beats, hits) for p, q in zip(found, found[1:])]
    return None if any(s is None for s in steps) else Plan(tuple(found), tuple(steps))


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


# ------------------------------------------------------------------ building and joining
def _retimed(arrays: dict[str, np.ndarray], rate: int, beats_s: np.ndarray, period: float, apart: tuple[str, ...]) -> tuple[dict, int]:
    """The recording from the first of ``beats_s`` to the last, each beat played in ``period`` seconds, by the engine's own
    stretching: ``(arrays with a little before and after, frame of the first beat)``."""
    a = max(int((beats_s[0] - MARGIN_S) * rate), 0)
    b = min(int((beats_s[-1] + MARGIN_S) * rate), len(arrays["mix"]))
    src = beats_s - a / rate
    first, last = np.diff(beats_s)[[0, -1]]
    lead = src[0] * period / first
    out = lead + period * np.arange(len(beats_s))
    tail = (b - a) / rate - src[-1]
    src_t = np.concatenate(([0.0], src, [src[-1] + tail]))
    out_t = np.concatenate(([0.0], out, [out[-1] + tail * period / last]))
    keep = np.concatenate(([True], np.diff(src_t) > 1e-6))
    done, _ = render({name: x[a:b] for name, x in arrays.items()}, out_t[keep], src_t[keep], rate, False, apart)
    return done, int(round(lead * rate))


def _late_on_lines(x: np.ndarray, t0: float, period: float, rate: int) -> float | None:
    """How long after the lines ``t0 + k * period`` the low hits of ``x`` beside them start, s: the middle bar's middle hit.
    None where there is no low end to speak of, fewer than ``KICK_BARS`` bars have a hit, or the bars do not hold one place.
    Which hits: the sheet's finder of low hits. When each starts: the attack finder the map itself is placed by."""
    from .song_check import plain          # deferred: its finder of low hits reads a kick well among other drums
    mono = x.mean(axis=1) if x.ndim == 2 else x
    if rate != plain.RATE:
        mono = soxr.resample(np.ascontiguousarray(mono, np.float32), rate, plain.RATE)
    loud = np.percentile(np.abs(mono), 99.9) / np.sqrt(2)
    if not loud or np.percentile(plain.level(mono), 99) < KICK_SHARE * loud:
        return None                        # what moves in the low end of such a part is what leaks from its other hits
    hits, _ = plain.low_hits(mono)
    starts, _ = attacks(np.stack([mono, mono], axis=1), plain.RATE)
    if len(starts):
        near_start = starts[np.argmin(np.abs(starts[None, :] - hits[:, None]), axis=1)]
        hits = np.where(np.abs(near_start - hits) <= KICK_SAME_S, near_start, hits)
    n = np.round((hits - t0) / period)
    late = hits - t0 - n * period
    near = (np.abs(late) < period / 8) & (n >= 0)                  # nearer a line than the sixteenth beside it
    bar = n[near] // BEATS
    bars = np.array([np.median(late[near][bar == b]) for b in np.unique(bar)])
    if len(bars) < KICK_BARS or np.median(np.abs(bars - np.median(bars))) > KICK_HELD_S:
        return None
    return float(np.median(bars))


def _read_line(drums: np.ndarray, beat0: int, bpm: float, rate: int) -> tuple[float, dict[str, float]] | None:
    """``(middle offset, each band's own)`` of a part's drums from lines starting at sample ``beat0``, s, as the sheet's own reader
    takes them; None where it cannot read. A band's own: the middle of its solid readings over the stretches."""
    from . import SAMPLE_RATE, grid_view, waveform
    at = beat0 / rate
    if rate != SAMPLE_RATE:                              # its windows are counted in samples of that rate
        drums, rate = soxr.resample(np.ascontiguousarray(drums, np.float32), rate, SAMPLE_RATE), SAMPLE_RATE
    try:
        found = grid_view.measure(drums, bpm=bpm, beat1_s=at, intro_bars=0, drums=drums, rate=rate)
    except ValueError:
        return None
    line = next(c for c in grid_view.verdict(found) if c.name == "grid_offset")
    if not line.judged or line.value is None:
        return None
    mono = grid_view._mono(drums, rate)
    grid = grid_view._Grid(waveform.split_bands(mono, rate), rate, bpm, at, len(mono) / rate)
    reads = [grid.readings(a, b) for a, b in grid_view._window_starts(grid.beats)]
    return line.value / 1000, {k: float(np.median([r[k][0] for r in reads if k in r])) for k in grid.curves if any(k in r for r in reads)}


def on_the_kick(song: Song) -> tuple[Song, float, str | None]:
    """``(song, s its lines were moved later, "kick", "bass" or None: what placed them)``. Only the lines move, and with them
    what is read on each: the sound stays. For the parts of a song of more than one, where one part's lines lying beside its
    kick and the next one's on it is a jump a DJ hears."""
    period = 60.0 / song.bpm
    for what, name in (("kick", "drums"), ("bass", "bass")):
        late = None if name not in song.stems else _late_on_lines(song.stems[name], song.beat0 / song.rate, period, song.rate)
        if late is not None:
            break
    else:
        return song, 0.0, None
    if abs(late) <= MOVE_LEAST_S:
        return song, 0.0, what
    shift = int(round(float(np.clip(late, -MOVE_MOST_S, MOVE_MOST_S)) * song.rate))
    by, beat0 = shift / song.rate, song.beat0 + shift
    # the low hits alone can be a late group beside the beat: what the sheet's reader reads on the old lines must agree. Moving a line
    # moves no sound, so the same hit reads ``by`` less from the moved one; nothing is read again there, where the reader's fixed look
    # around a line can take in another sound
    drums = song.stems.get("drums")
    read = None if drums is None else _read_line(drums, song.beat0, song.bpm, song.rate)
    if read is None:
        return song, 0.0, what
    was, bands = read
    if abs(was) - abs(was - by) <= MOVE_GAIN_S or any(abs(v - by) > abs(v) for v in bands.values()):       # no band may end farther
        return song, 0.0, what
    source = np.asarray(song.report["source_s"], float)            # second of the recording on every line
    lines = song.beat0 / song.rate + period * np.arange(len(source))
    wide = np.concatenate(([lines[0] - period], lines, [lines[-1] + period]))
    held = np.concatenate(([2 * source[0] - source[1]], source, [2 * source[-1] - source[-2]]))
    report = {**song.report, "source_s": [float(v) for v in np.interp(lines + by, wide, held)]}
    if abs(late) > MOVE_MOST_S:                                     # the part is not clean: the whole figure stays written
        report["reasons"] = [*(report.get("reasons") or []), f"the {what} lies {1000 * late:+.0f} ms after the lines: they were moved "
                             f"{1000 * abs(by):.0f} ms, {1000 * abs(late - by):.0f} ms are left"]
    mix, stems = song.mix, song.stems
    if beat0 < 0:                                                  # a line cannot lie before the file: silence in front instead
        pad = np.zeros((-beat0, *mix.shape[1:]), mix.dtype)
        mix, stems, beat0 = np.concatenate((pad, mix)), {n: np.concatenate((pad, x)) for n, x in stems.items()}, 0
    return replace(song, mix=mix, stems=stems, beat0=beat0, report=report), by, what


def make(build: Callable[..., Song], mix: np.ndarray, stems: dict[str, np.ndarray], beats_s, downbeats_s, rate: int,
         found: Plan, *, extra: dict[str, np.ndarray] | None = None, others: list | None = None, **kwargs) -> Song:
    """Every part of ``found`` built by ``build`` (``bar_mend.remake_mended``, reporting ``source_s``) and joined on bar
    lines. ``report["tempo_after"]`` names each change, ``report["tempo_joins"]`` what happened at it. ``others``: a list that
    gets ``(name, make)`` for every other map of the first part, ``make()`` the whole song joined with it (``map_retry``)."""
    beats, downs = np.asarray(beats_s, float), np.asarray(downbeats_s, float)
    parts: list[Song] = []
    offsets: list[float] = []             # second of the recording at which each part's slice begins
    first_maps: list = []                 # the first part's other candidates

    def part(k: int, bpm: float | None, **more) -> Song:
        run = found.runs[k]
        lo = found.steps[k - 1].start_s if k else 0.0
        step = found.steps[k] if k < len(found.steps) else None
        a = max(int((lo - 0.05) * rate), 0) if k else 0
        b = min(len(mix), int((step.end_s + TAIL_BEATS * run.grid[1]) * rate)) if step else len(mix)
        t0, period = run.grid
        grid = t0 + period * np.arange(np.ceil((a / rate - t0) / period), np.ceil((b / rate - t0) / period))
        bars = grid[np.abs((grid - t0) / period - BEATS * np.round((grid - t0) / period / BEATS)) < 0.5]
        if k == 0:                        # the first part as any song, from the tracker; past its bars its own straight grid
            upto = step.leaves_s - 0.5 * period
            part_beats = np.concatenate((beats[beats < upto], grid[grid >= upto]))
            part_downs = np.concatenate((downs[downs < upto], bars[bars >= upto]))
        else:
            part_beats, part_downs = grid[grid >= lo - 0.02], bars[bars >= lo - 0.02]
        sliced = lambda arrays: {name: x[a:b] for name, x in arrays.items()}      # noqa: E731
        return build(mix[a:b], sliced(stems), part_beats - a / rate, part_downs - a / rate, rate, extra=sliced(extra) if extra else None,
                     keep_source=True, split=False, **({"bpm": bpm} if bpm else {}), **more, **kwargs)

    def returns(k: int, earlier: int) -> bool:
        return pulse.same_tempo(found.runs[earlier].bpm, found.runs[k].bpm)

    for k, run in enumerate(found.runs):
        # a tempo the song comes back to is built at the number it was built at before
        again = next((parts[j].bpm for j in range(k) if returns(k, j)), None)
        parts.append(part(k, again, **({"others": first_maps} if others is not None and k == 0 else {})))
        offsets.append(max(int((found.steps[k - 1].start_s - 0.05) * rate), 0) / rate if k else 0.0)

    def whole(built: list[Song]) -> Song:
        placed = [on_the_kick(part) for part in built]
        song = _joined([p[0] for p in placed], offsets, found, {"mix": mix, **stems, **(extra or {})}, rate, tuple(extra or ()))
        song.report["lines_moved_ms"] = [round(1000 * by, 1) for _, by, _ in placed]
        return song

    def other(make_first: Callable[[], Song]) -> Song:
        first = make_first()              # it may read another number: the parts that return to its tempo take that one
        return whole([first, *(part(k, first.bpm) if returns(k, 0) and parts[k].bpm != first.bpm else parts[k]
                               for k in range(1, len(parts)))])

    if others is not None:
        others.extend((name, lambda made=made: other(made)) for name, made in first_maps)
    return whole(parts)


def _joined(parts: list[Song], offsets: list[float], found: Plan, arrays: dict[str, np.ndarray], rate: int, apart: tuple[str, ...]) -> Song:
    """The built parts as one song: each cut on its bar lines, the ramps re-timed, the report of every part in one."""
    names = list(parts[0].stems)
    fade = int(JOIN_S * rate)
    pieces: list[tuple[dict, int, int]] = []      # (arrays, from frame, to frame)
    clock: list[list[float]] = []                 # [second of the song, second of the recording] of every bar line
    changes, joins = [], []
    offs: dict[str, list] = {"off": [], "disputed": [], "not_judged": []}
    frames = bars_done = 0
    first = 0                                     # the first bar of the part at hand
    for k, song in enumerate(parts):
        step = found.steps[k] if k < len(found.steps) else None
        period = 60.0 / song.bpm
        bar_frames = BEATS * period * rate
        lines = np.asarray(song.report["source_s"], float)[::BEATS] + offsets[k]
        last = int(np.argmin(np.abs(lines - step.end_s))) if step else song.bars
        begin = 0 if k == 0 else int(round(song.beat0 + first * bar_frames))
        end = int(round(song.beat0 + last * bar_frames)) if step else len(song.mix)
        pieces.append(({"mix": song.mix, **song.stems}, begin, end))
        shift = (frames - begin) / rate
        clock += [[round((song.beat0 + i * bar_frames) / rate + shift, 4), round(float(lines[i]), 4)] for i in range(first, min(last, len(lines)))]
        check = song.report.get("bar_check") or {}
        for key, into in offs.items():
            for entry in check.get(key) or []:
                bar = entry["bar"] if isinstance(entry, dict) else entry
                if first < bar <= last:
                    moved = bar - first + bars_done
                    into.append({**entry, "bar": moved} if isinstance(entry, dict) else moved)
        frames += end - begin
        bars_done += last - first
        if step is None:
            break
        after, then = parts[k + 1], 60.0 / parts[k + 1].bpm
        entries = np.asarray(after.report["source_s"], float)[::BEATS] + offsets[k + 1]
        first = int(np.argmin(np.abs(entries - step.start_s)))
        end_s = float(lines[last]) if last < len(lines) else step.end_s
        start_s = float(entries[first])
        join = {"left_out_s": round(start_s - end_s, 3), "beats_retimed": 0, "read": step.read}
        change = None
        if step.beats:
            ramp = np.array([end_s, *(t for t in step.beats[1:-1] if end_s < t < start_s), start_s])
            counts = count(tuple(ramp), period, then)
            if counts is None:                    # the parts' own bar lines do not count it: as planned
                ramp, counts = np.asarray(step.beats), step.counts
            keep, drop = counts
            join.update(left_out_s=round(float(ramp[drop] - ramp[keep]), 3), beats_retimed=keep + len(ramp) - 1 - drop)
            for side, per, beats_n in ((ramp[: keep + 1], period, keep), (ramp[drop:], then, len(ramp) - 1 - drop)):
                if side is not None and per == then and change is None:
                    change = bars_done, frames
                if beats_n:
                    made, at = _retimed(arrays, rate, side, per, apart)
                    pieces.append((made, at, at + int(round(beats_n * per * rate))))
                    clock += [[round(frames / rate + i * per, 4), round(float(side[i]), 4)] for i in range(0, beats_n, BEATS)]
                    frames += int(round(beats_n * per * rate))
                    bars_done += beats_n // BEATS
        change = change or (bars_done, frames)
        changes.append({"bar": change[0] + 1, "bpm": parts[k + 1].bpm, "at_s": round(change[1] / rate, 3)})
        joins.append({"bar": change[0] + 1, **join})

    def joined(name: str) -> np.ndarray:
        out = np.concatenate([made[name][a:b] for made, a, b in pieces])
        ramp = np.linspace(0.0, 1.0, fade, dtype=np.float32)
        ramp = ramp[:, None] if out.ndim == 2 else ramp
        at = 0
        for (_, a, b), (made, c, _) in zip(pieces, pieces[1:]):
            at += b - a
            before = made[name][c - fade : c] if c >= fade else np.zeros_like(out[:fade])
            out[at - fade : at] = out[at - fade : at] * (1 - ramp) + before * ramp
        return out

    one = parts[0]
    report = dict(one.report)
    report.pop("source_s", None)
    report["tempo_after"] = tempo_grid.as_after(changes)
    report["tempo_joins"] = joins
    report["source_map"] = clock
    rest = [{k: v for k, v in p.report.items() if k not in ("source_s", "source_map")} for p in parts[1:]]
    report["second_part"] = rest[0]
    if len(rest) > 1:
        report["more_parts"] = rest[1:]
    reasons = list(one.report.get("reasons") or [])
    for change, later, join in zip(changes, parts[1:], joins):
        reasons += [f"from bar {change['bar']}: {r}" for r in later.report.get("reasons") or []]
    bpm = one.bpm
    for change, join in zip(changes, joins):
        reasons.append(f"{bpm:g} BPM until bar {change['bar']}, then {change['bpm']:g}: leave before it")
        bpm = change["bpm"]
        if abs(join["left_out_s"]) >= 0.05:
            what = f"{join['left_out_s']:.2f} s left out" if join["left_out_s"] > 0 else f"{-join['left_out_s']:.2f} s played twice"
            reasons.append(f"before bar {change['bar']}: {what}, so that the next tempo starts on a bar line")
    unread = [(change, step) for change, step in zip(changes, found.steps) if not step.read]
    for change, step in unread:
        reasons.append(f"before bar {change['bar']} a passage of {step.start_s - step.leaves_s:.0f} s of the recording "
                       f"(from {step.leaves_s:.1f} s) holds neither tempo and no beat of its own: its grid is not known")
    report["reasons"] = reasons
    check = one.report.get("bar_check") or {}
    wrong = bool(unread) or any((p.report.get("bar_check") or {}).get("verdict") == "off" for p in parts)
    report["bar_check"] = {**check, **offs, "bars": bars_done,
                           **({"verdict": "off"} if wrong else {})}
    if unread or any(p.report.get("confidence") == "low" for p in parts):
        report["confidence"] = "low"
    return replace(one, mix=joined("mix"), stems={name: joined(name) for name in names}, bars=bars_done, report=report)
