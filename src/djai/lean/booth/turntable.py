"""The turntable and crossfader: the DJ writes a scratch as record moves and fader openings, and gets back the audio and what
was really done (DJAI-550, 555, 556). Sound comes from ``scratch.render_curves``.

``perform(spec, audio, rate, bpm)``. ``spec``:

    {"beats": 4, "cue_s": 0.5,            # length of the phrase; the word's or hit's onset in ``audio``
     "moves": [{"at": 1.0, "beats": 0.25, "from_ms": 0, "to_ms": 100, "shape": "hand"}],   # record, ms from the onset
     "fader": [[1.0, 1.125], [2, 2.5, .5]],   # open and close, in beats; a third number holds it part open (0 to 1)
     "human": 0.0, "seed": 0, "lead_ms": 50}
  or {"pattern": "chirp", "beats": 4, "cue_s": 0.5}
  or {"pattern": "chain", "chain": [["chirp", 2], ["tear", 1], ["release", 1]], "beats": 3, "cue_s": 0.5}

Beats are counted from 1: beat 1.0 is the start of the phrase, 5.0 the end of a four-beat one. ``shape``: hand (a reach),
motor (released to the platter and caught), release (released and not caught), stop (held still).

Pass mark, fixed before the first run (rows of ``docs/AGENT-TOOLS.md``, "Turntable"): every note he wrote (a fader opening)
sounds within 5 ms of his time; the record is within 2 ms of source of every written point that is not listed as changed; the
fader opens and closes within 2 ms; no sample step at a turn or fader edge over 1.1 times the largest inside the open sound;
every difference between what was written and what was played is in ``differs``; the same seed gives the same samples and
``human`` 0 plays exactly what was written; a note the record is too still to sound, or any other reading that could not be
taken, is "not judged" and never counts as passed.

Limits: these numbers say the hands did what was written. None says it sounds like a hand, or that the figure suits the song.
The record is ``audio`` as given: what lies before the onset is heard if the fader is open there.
"""
from __future__ import annotations

import hashlib
from dataclasses import asdict, replace

import numpy as np
from scipy.ndimage import maximum_filter1d

from .. import scratch as S
from ..groove_types import Check

SHAPES = ("hand", "motor", "release", "stop")
LEAD_MS = 50.0            # the record starts this long before a note that would otherwise open on a standing record
MAX_BEATS, MAX_MOVES = 64, 512      # sixteen bars; a longer phrase is a mistake, and would take the memory with it
FAST = 3.0                # a speed worth a word to him
MIN_RATE = 40000          # the cartridge's band needs it
START_LIMIT_MS, FADER_LIMIT_MS, POSITION_LIMIT_MS, STEP_LIMIT = 5.0, 2.0, 2.0, 1.1
HUMAN_MS, HUMAN_LENGTH = 15.0, 0.08      # the most a move's end and travel vary at ``human`` 1
# no source gives a spread on the grid (docs/SCRATCH-KNOWLEDGE.md): a chosen small one, for a chain only unless "human" asks
CHAIN_HUMAN = 0.25
SAME_S = 1e-6                            # two times this close are one: a lead moves a start by sums that round
CLOSE_WITH_S = 0.006                     # a close written this near after a move's end belongs to that move


class Refused(ValueError):
    def __init__(self, reason: str, rule: str, nearest: dict | None = None):
        super().__init__(reason)
        self.rule, self.nearest = rule, nearest


def _number(value, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not np.isfinite(value):
        raise Refused(f"{name} must be a number", "format")
    return float(value)


def _read(spec: dict, step: float) -> tuple[float, list[dict], list[tuple[float, float, float]]]:
    """``(beats, moves in seconds and source seconds, fader openings in seconds)``, checked."""
    beats = _number(spec.get("beats"), "beats")
    end = beats * step
    moves = []
    written = spec.get("moves") or []
    openings = spec.get("fader") or []
    if not all(isinstance(x, (list, tuple)) and len(x) <= MAX_MOVES for x in (written, openings)):
        raise Refused(f"moves and fader must be lists of at most {MAX_MOVES}", "format")
    for i, m in enumerate(written):
        where = f"move {i + 1}"
        if not isinstance(m, dict):
            raise Refused(f"{where} must be an object", "format")
        t = (_number(m.get("at"), f"{where} at") - 1.0) * step
        length = _number(m.get("beats"), f"{where} beats") * step
        a, b = _number(m.get("from_ms"), f"{where} from_ms") / 1000, _number(m.get("to_ms"), f"{where} to_ms") / 1000
        shape = m.get("shape", "hand")
        if shape not in SHAPES:
            raise Refused(f"{where}: shape must be one of {', '.join(SHAPES)}", "format")
        if t < -1e-9 or length <= 0 or t + length > end + 1e-9:
            raise Refused(f"{where} does not lie inside beats 1 to {beats + 1:g}", "ends_on_the_one")
        if shape == "stop" and abs(a - b) > 1e-6:
            raise Refused(f"{where}: a stopped record cannot travel from {a * 1000:g} to {b * 1000:g} ms", "format")
        if moves and t < moves[-1]["t"] + moves[-1]["T"] - 1e-9:
            raise Refused(f"{where} starts before move {i} has ended: one hand, one move at a time", "one_hand")
        moves.append({"n": i + 1, "t": t, "T": length, "a": a, "b": b, "shape": shape})
    if not moves:
        raise Refused("no moves", "format")
    fader = []
    for i, pair in enumerate(openings):
        if not isinstance(pair, (list, tuple)) or len(pair) not in (2, 3):
            raise Refused(f"fader {i + 1} must be [open, close] or [open, close, level]", "format")
        a, b = ((_number(x, f"fader {i + 1}") - 1.0) * step for x in pair[:2])
        level = _number(pair[2], f"fader {i + 1} level") if len(pair) == 3 else 1.0
        if not 0 < level <= 1:
            raise Refused(f"fader {i + 1} must be [open, close] or [open, close, level]: a level is over 0 and at most 1",
                          "format")
        if not -1e-9 <= a < b <= end + 1e-9:
            raise Refused(f"fader {i + 1} must open before it closes, inside beats 1 to {beats + 1:g}", "format")
        fader.append((a, b, level))
    if not fader:
        raise Refused("the fader never opens: nothing would be heard", "format")
    return beats, moves, sorted(fader)


def _stroke(shape: str, distance: float, length: float) -> S.Stroke:
    """The engine's stroke that covers ``distance`` seconds of record in ``length`` seconds in this shape."""
    if shape == "stop" or not distance:
        return S.Stroke(0.0, 0.0, "hand")
    unit = S._travel(S.Stroke(0.0, 1.0, shape), length)
    return S.Stroke(0.0, distance / unit, shape)


def _peak(stroke: S.Stroke) -> float:
    return abs(stroke.speed) * (1.875 if stroke.shape == "hand" else 1.0)


def _ms(seconds: float) -> str:
    return f"{seconds * 1000:.0f} ms"


def _humanise(moves: list[dict], fader: list, human: float, seed: int, differs: list[str]):
    """Move ends and far points vary and the fader follows the hand; starts and openings (the accents) stay on the grid.

    A close written where a move ends shuts when the varied move really ends: otherwise the record's way back would be
    heard. A turning point stays as written where the fader is left open over a rest after it, for the same reason."""
    if human <= 0:
        return moves, fader
    rng = np.random.default_rng(seed)
    most_ms = most_len = 0.0
    out, ends = [], []                                       # ends: (as written, as played)
    for k, m in enumerate(moves):
        shorter = min(rng.uniform(0, HUMAN_MS) * human / 1000, 0.25 * m["T"])
        scale = 1.0 + rng.uniform(-HUMAN_LENGTH, HUMAN_LENGTH) * human
        b, end = m["b"], m["t"] + m["T"]
        turns = k + 1 < len(moves) and (moves[k + 1]["b"] - b) * (b - m["a"]) < 0     # only a turning point varies
        if turns and moves[k + 1]["t"] - end > 0.004:
            turns = not any(o < moves[k + 1]["t"] and c > end + CLOSE_WITH_S for o, c, _ in fader)
        if turns:
            b = m["a"] + (b - m["a"]) * scale
            most_len = max(most_len, abs(scale - 1))
        most_ms = max(most_ms, shorter)
        out.append({**m, "T": m["T"] - shorter, "b": b})
        ends.append((end, m["t"] + (m["T"] - shorter)))
    closes, early = [], 0.0
    for a, b, level in fader:
        hand = min((played for written, played in ends if a < played < b <= written + CLOSE_WITH_S), default=b)
        close = max(a + 0.004, hand - rng.uniform(0, 5.0) * human / 1000)
        early = max(early, b - close)
        closes.append((a, close, level))
    differs.append(f"variation (seed {seed}): move ends up to {_ms(most_ms)} early, turning points up to {most_len:.0%} off, "
                   f"closes follow the hand, up to {_ms(early)} early; starts and openings as written")
    return out, closes


def _leads(moves: list[dict], fader: list, lead_s: float, differs: list[str]) -> list[dict]:
    """A forward push that starts on the onset just as the fader opens would sound its attack at standstill, late. It starts
    early instead, as a hand does, so the onset passes the needle on his time."""
    out: list[dict] = []
    for m in moves:
        note = any(abs(a - m["t"]) < 0.002 for a, *_ in fader)
        if not (lead_s > 0 and note and abs(m["a"]) < 0.001 and m["b"] > m["a"] and m["shape"] != "stop"):
            out.append(m)
            continue
        lead = min(lead_s, S.LEAD_MAX_SHARE * m["T"])
        before = out[-1] if out else None
        if before and before["t"] + before["T"] > m["t"] - lead:      # the move before has to end in time
            room = max(m["t"] - lead - before["t"], 0.5 * before["T"])
            out[-1] = {**before, "T": room}
            lead = m["t"] - (before["t"] + room)
            differs.append(f"move {before['n']} is {_ms(before['T'] - room)} shorter, to make room for the record lead")
        distance, longer = m["b"] - m["a"], m["T"] + lead           # earlier start, the same end time and reach
        behind = S._travel(_stroke(m["shape"], distance, longer), longer, lead)
        out.append({**m, "t": m["t"] - lead, "T": longer, "a": -behind, "b": distance - behind, "lead": lead})
        differs.append(f"record lead: move {m['n']} starts {_ms(lead)} early at {-behind * 1000:.0f} ms and ends on time at "
                       f"{(distance - behind) * 1000:.0f} ms, so the onset sounds on beat time")
    return out


def _join(moves: list[dict], fader: list, differs: list[str]) -> list[dict]:
    """One continuous record: silent re-cues where the next move starts elsewhere, the needle's speed limit kept."""
    out: list[dict] = []
    here, at = moves[0]["a"], moves[0]["t"]
    for m in moves:
        a, b, t = m["a"], m["b"], m["t"]
        before = out[-1] if out else None
        joined = before is not None and m["written_t"] - before["written_end"] < 0.004       # written back to back
        if joined and abs(before["written_b"] - m["written_a"]) >= 0.0005:
            raise Refused(f"move {m['n']}: the record cannot jump from {before['written_b'] * 1000:.0f} to "
                          f"{m['written_a'] * 1000:.0f} ms", "no_jump")
        if joined and m.get("lead") and abs(a - here) > 0.0005:      # the move before turns where the lead starts
            out[-1] = {**before, "b": a}
            differs.append(f"move {before['n']} returns to {a * 1000:.0f} ms, not {here * 1000:.0f} ms, where the next starts")
            here = a
        elif joined and (abs(a - here) > 0.0005 or abs(t - at) > 0.001):    # on from where and when the record is
            differs.append(f"move {m['n']} goes on from {here * 1000:.0f} ms, where the move before really ended"
                           + (f", {_ms(t - at)} earlier" if t - at > 0.001 else ""))
            m = {**m, "t": at, "T": t + m["T"] - at}
            a, t = here, at
        gap = t - at
        if abs(a - here) > 0.0005:
            if gap > 0.004:
                if any(o < t - SAME_S and c > at + SAME_S for o, c, _ in fader):   # a close on the move's own end is shut
                    raise Refused(f"move {m['n']} starts at {a * 1000:.0f} ms but the record is at {here * 1000:.0f} ms and the "
                                  "fader is open in between: the way there would be heard", "no_unwritten_sound")
                out.append({"n": 0, "t": at, "T": gap, "a": here, "b": a, "shape": "hand", "written_b": a,
                            "written_end": t})
                differs.append(f"silent re-cue before move {m['n']}: {here * 1000:.0f} to {a * 1000:.0f} ms with the fader shut")
            else:
                differs.append(f"move {m['n']} starts from {here * 1000:.0f} ms, where the record is, not {a * 1000:.0f} ms")
                a = here
        stroke = _stroke(m["shape"], b - a, m["T"])
        if _peak(stroke) > S.MAX_SPEED:
            reach = (b - a) * S.MAX_SPEED / _peak(stroke) * 0.999
            differs.append(f"clipped speed: move {m['n']} needs {_peak(stroke):.1f}x, the needle holds {S.MAX_SPEED:g}x; it "
                           f"reaches {(a + reach) * 1000:.0f} ms, not {b * 1000:.0f} ms")
            b = a + reach
        out.append({**m, "a": a, "b": b})
        here, at = b, t + m["T"]
    return out


def _curves(moves: list[dict], fader: list, end_s: float, rate: int) -> S.Curves:
    pre = int(np.ceil(max(0.0, -min(m["t"] for m in moves)) * rate))
    n = pre + int(round(end_s * rate))
    v = np.zeros(n)
    t = (np.arange(n) - pre + 0.5) / rate
    for m in moves:
        stroke = _stroke(m["shape"], m["b"] - m["a"], m["T"])
        i, j = (max(0, min(n, int(np.ceil(x * rate - 0.5)) + pre)) for x in (m["t"], m["t"] + m["T"]))
        if stroke.speed and j > i:
            v[i:j] += S._velocity(stroke, m["T"], t[i:j] - m["t"])
    position = np.concatenate(([0.0], np.cumsum(v)[:-1])) / rate + moves[0]["a"]
    direction = S._direction(v)
    turns = np.flatnonzero(direction[:-1] * direction[1:] < 0) + 1
    gain, notes = np.zeros(n), []
    for level in sorted({x for _, _, x in fader}):           # one fader: where openings overlap, the higher one counts
        g, opened = S._fader([(a, b, False) for a, b, x in fader if x == level], (turns - pre) / rate, end_s, pre, n, rate)
        gain = np.maximum(gain, level * g)
        notes += opened.tolist()
    notes = np.array(sorted(notes))
    return S.Curves(v, position, gain, pre, turns, notes, rate)


def _pattern(spec: dict, bpm: float, rate: int, differs: list[str]) -> tuple[S.Curves, dict]:
    name, beats = spec["pattern"], _number(spec.get("beats"), "beats")
    if not isinstance(name, str):
        raise Refused("pattern must be a name", "format")
    try:
        if name == "chain":                  # the writer's own row of documented strokes, each with its repeats
            parts = tuple(S.Part(str(p[0]), int(p[1]), float(p[2]) if len(p) > 2 else 1.0) for p in spec.get("chain") or [])
            if not parts or any(p.technique not in S.TECHNIQUES or p.repeats < 1 or p.scale <= 0 for p in parts):
                raise Refused('a chain is "chain": [[stroke, repeats], ...] of ' + ", ".join(S.TECHNIQUES), "format")
        elif name in S.PHRASES:
            parts = S.PHRASES[name]
        elif name in S.TECHNIQUES:
            parts = (S.Part(name),) if beats * 4 == S.TECHNIQUES[name].steps else S.phrase(name, int(beats))
        else:
            raise Refused(f"no pattern {name!r}; there are {', '.join([*S.TECHNIQUES, *S.PHRASES])}", "format")
        length = sum(S.TECHNIQUES[p.technique].steps * p.scale * p.repeats for p in parts) / 4
        if abs(length - beats) > 1e-9:
            raise Refused(f"{name} is {length:g} beats long, not {beats:g}", "pattern_length", {**spec, "beats": length})
        human = float(np.clip(_number(spec.get("human", CHAIN_HUMAN if name == "chain" else 0.0), "human"), 0.0, 1.0))
        seed = int(_number(spec.get("seed", 0), "seed"))
        if not 0 <= seed < 2 ** 63:
            raise Refused("seed must be 0 or more", "format")
        vary = (HUMAN_LENGTH * human, seed)
        c = S.curves(parts, bpm, rate, vary=vary)
    except Refused:
        raise
    except ValueError as exc:
        raise Refused(str(exc), "needle_speed") from exc
    differs.append(f"variation (seed {seed}): each reach of the hand up to {vary[0]:.1%} further or shorter; times as written"
                   if human else "a pattern: its own record lead and fader times, the same every time (no variation)")
    return c, {"pattern": name, "beats": beats, "parts": [asdict(p) for p in parts], "human": human, "seed": seed}


def _measure(y: np.ndarray, c: S.Curves, fader: list, moves: list[dict], rate: int) -> list[Check]:
    """The readings. Note starts and clicks from the audio, fader and record from the curves it was made with."""
    mono = np.abs(y).max(axis=1)
    g = c.gain[c.pre:]
    checks = []

    def crossings(half: float) -> np.ndarray:
        found = np.flatnonzero(np.diff((g > half).astype(int))) + 1
        return np.r_[0, found] if g[0] > half else found

    levels = sorted({x for _, _, x in fader}) or [1.0]      # a pattern has no written fader: it opens fully
    every = np.unique(np.concatenate([crossings(x / 2) for x in levels]))
    for k, (a, b, level) in enumerate(fader):
        edges = crossings(level / 2)
        for what, asked in (("open", a), ("close", b)):
            merged = any(abs(asked - other) < 0.005 for j, pair in enumerate(fader) if j != k for other in pair[:2])
            got = edges[np.argmin(np.abs(edges - asked * rate))] / rate if len(edges) else None
            off = None if got is None else (got - asked) * 1000
            judged = off is not None and not (merged and abs(off) > FADER_LIMIT_MS)
            checks.append(Check(f"fader_{what}_{k + 1}", judged and abs(off) <= FADER_LIMIT_MS, round(off, 2) if judged else None,
                                FADER_LIMIT_MS, f"fader {k + 1} {what}s {off:+.2f} ms from beat time" if judged else
                                f"fader {k + 1} {what}: it touches the next opening, so there is no edge to read", judged=judged,
                                at_s=asked))
        i = int(round(a * rate))
        window = mono[i:int(round(min(b, a + 0.15) * rate))]
        before = mono[max(0, i - int(0.004 * rate)):max(0, i - int(0.001 * rate))]
        peak = float(window.max()) if len(window) else 0.0
        fresh = peak > 1e-4 and (not len(before) or before.max() < 0.1 * peak)
        off = (np.flatnonzero(window > 0.1 * peak)[0] / rate * 1000) if fresh else None
        checks.append(Check(f"note_start_{k + 1}", fresh and off <= START_LIMIT_MS, None if off is None else round(float(off), 2),
                            START_LIMIT_MS, f"note {k + 1} sounds {off:.1f} ms after beat time" if fresh else
                            f"note {k + 1}: sound runs through the opening or the record is silent there", judged=fresh, at_s=a))
    step = np.abs(np.diff(y, axis=0)).max(axis=1) if len(y) > 1 else np.zeros(0)
    marks = [*every.tolist(), *(c.turns - c.pre).tolist()]
    near = np.zeros(len(step), bool)
    for m in marks:
        near[max(0, m - int(0.003 * rate)):m + int(0.003 * rate)] = True
    inside = step[~near & (g[1:] > 0.99 * levels[-1])]
    at_edges = step[near]
    judged = bool(len(inside) and len(at_edges) and inside.max() > 0)
    ratio = float(at_edges.max() / inside.max()) if judged else None
    checks.append(Check("clicks", judged and ratio <= STEP_LIMIT, None if ratio is None else round(ratio, 2), STEP_LIMIT,
                        f"the largest step at a turn or fader edge is {ratio:.2f} x the largest inside the sound" if judged
                        else "too little open sound to compare the edges with", judged=judged))
    speed = float(np.abs(c.speed).max())
    checks.append(Check("peak_speed", speed <= S.MAX_SPEED + 1e-6, round(speed, 2), S.MAX_SPEED,
                        f"the record reaches {speed:.1f}x" + (", which is very fast" if speed > FAST else "")))
    worst = 0.0
    for m in moves:                                  # where each move's end really is, against what was played
        i = c.pre + int(round((m["t"] + m["T"]) * rate))
        if 0 <= i < len(c.position):
            worst = max(worst, abs(float(c.position[i]) - m["b"]) * 1000)
    if moves:
        checks.append(Check("record_position", worst <= POSITION_LIMIT_MS, round(worst, 2), POSITION_LIMIT_MS,
                            f"the record is within {worst:.2f} ms of source of every move's end"))
    return checks


HEARD_SHARE, ON_BEAT_S, MOST_AHEAD_S = 0.1, 0.0015, 0.09       # heard: a tenth of the phrase's peak


def heard_after_s(out: np.ndarray, rate: int) -> float:
    """Seconds into ``out`` at which it is first heard."""
    x = np.abs(out).max(axis=1)
    peak = float(x.max(initial=0.0))
    return float(np.argmax(x > HEARD_SHARE * peak)) / rate if peak > 1e-6 else 0.0


def turn_delay_s(out: np.ndarray, c, rate: int) -> float:
    """How long after a turn the record is heard again (median over the turns the fader leaves open): 0 when none."""
    x = np.abs(out).max(axis=1)
    peak = float(x.max(initial=0.0))
    late = []
    for turn in c.turns - c.pre:
        if not 0 <= turn < len(x) or peak <= 1e-6 or c.gain[c.pre + turn] < 0.99 or x[turn] > HEARD_SHARE * peak:
            continue
        after = np.flatnonzero(x[turn:turn + int(0.08 * rate)] > HEARD_SHARE * peak)
        if len(after):
            late.append(after[0] / rate)
    return float(np.median(late)) if late else 0.0


BODY_SHARES, INTO_SHARE, BODY_LOOK_S, MOST_KNOT_S, GOOD_S = (0.15, 0.3, 0.5), 0.5, 1.0, 0.06, 0.005


def body_s(audio: np.ndarray, cue: int, rate: int, share: float) -> tuple[float, float]:
    """``(into, reach)`` of the sound at ``cue``, seconds of record: where it first reaches half its peak, and where it last
    holds ``share`` of it (the peak of the next ``BODY_LOOK_S``, read in 5 ms)."""
    x = np.abs(audio[cue:cue + int(BODY_LOOK_S * rate)]).max(axis=1)
    hop = int(0.005 * rate)
    env = np.array([x[i:i + hop].max() for i in range(0, max(len(x) - hop, 1), hop)])
    peak = float(env.max(initial=0.0))
    if peak <= 1e-6:
        return 0.0, BODY_LOOK_S
    first = int(np.argmax(x > INTO_SHARE * peak))
    return first / rate, (np.flatnonzero(env > share * peak)[-1] + 1) * hop / rate


def late_at(out: np.ndarray, rate: int, due: list[float]) -> list[float | None]:
    """For each due place (seconds into ``out``): seconds from it to the first sound after the silence there; 0 when the sound
    runs through it, None when nothing sounds (a click on silence)."""
    x = np.abs(out).max(axis=1)
    loud = HEARD_SHARE * float(x.max(initial=0.0))
    hold = maximum_filter1d(x, size=max(int(0.003 * rate), 1), origin=max(int(0.003 * rate), 1) // 2 - 1)
    found: list[float | None] = []
    for t in due:
        i = int(t * rate)
        a, b = max(i - int(0.035 * rate), 0), min(i + int(0.07 * rate), len(x))
        quiet = np.flatnonzero(hold[a:b] <= loud) + a
        if i <= 0:
            found.append(float(np.argmax(x > loud)) / rate)
            continue
        if not len(quiet):
            found.append(0.0)
            continue
        near = quiet[np.argmin(np.abs(quiet - i))]
        after = np.flatnonzero(hold[near:b] > loud)
        found.append((near + after[0]) / rate - t if len(after) else None)
    return found


def due_places(c) -> tuple[list[float], list[float]]:
    """Where notes are due: the fader openings, and the turns the fader leaves open (seconds from the first grid point)."""
    turns = [t for t in ((c.turns - c.pre) / c.rate).tolist() if t > 0 and c.gain[min(c.pre + int(t * c.rate), len(c.gain) - 1)] > 0.99]
    return c.notes.tolist(), turns


def _heard_on_time(parts, bpm: float, sample, c, out: np.ndarray, share: float, did_human: float, did_seed: int):
    """One try with the hand kept to where the sound still holds ``share`` of its peak:
    ``((worst, sum) of lateness, (curves, audio), ahead, first, knots, scale)``."""
    frames = len(out)
    due = float(c.notes[0]) if len(c.notes) else 0.0             # where the fader first opens: what is due there
    notes, turns = due_places(c)
    into, reach = body_s(sample.audio, sample.attack, sample.rate, share)
    open_at = c.position[c.gain > 0.5]                           # where the record is while it is heard
    low, far = (float(open_at.min()), float(open_at.max())) if len(open_at) else (0.0, 0.0)
    scale, fit = 1.0, (1.0, 0.0)                                 # a release runs on by itself
    if len(c.turns) and far > low:                               # the hand works back and forth: keep it under the sound
        scale = min(1.0, max(reach - into, S.BODY_MIN_S) / (far - low))      # no less room than a sample must have
        fit = (scale, max(into - scale * low, 0.0))

    def made(ahead: float, first: float, knots=()):
        try:
            again = S.curves(parts, bpm, sample.rate, ahead_s=ahead, first_s=first, knots=knots, fit=fit,
                             vary=(HUMAN_LENGTH * did_human, did_seed))
        except ValueError:                                       # the hand would be too fast for the needle
            return None
        y = S.render_curves(again, sample).astype(np.float32)
        return again, (y[:frames] if len(y) >= frames else np.pad(y, ((0, frames - len(y)), (0, 0))))

    fitted = made(0.0, 0.0) if fit != (1.0, 0.0) else (c, out)
    ahead = turn_delay_s(fitted[1], fitted[0], sample.rate)
    ahead = ahead if ahead > ON_BEAT_S else 0.0
    best = made(ahead, 0.0) if ahead else fitted
    if best is None:
        ahead, best = 0.0, fitted
    first, late = 0.0, heard_after_s(best[1], sample.rate) - due
    step = late
    for _ in range(8):
        if late <= ON_BEAT_S or step < 0.001:
            break
        tried = made(ahead, min(first + step, MOST_AHEAD_S))
        now = heard_after_s(tried[1], sample.rate) - due if tried else late
        if now < late:
            first, late, best, step = min(first + step, MOST_AHEAD_S), now, tried, max(now, step / 2)
        else:
            step /= 2

    def worst(y) -> tuple[float, float]:
        off = [MOST_KNOT_S if v is None else abs(v) for v in late_at(y, sample.rate, notes + turns)]
        return (max(off, default=0.0), float(np.sum(off)))

    every = [0.0, *(t for t in ((c.turns - c.pre) / c.rate).tolist() if t > 0)]   # silent turns too: a click after one is slow
    knot = dict.fromkeys(every, 0.0)
    score, trial, kept = worst(best[1]), best, dict(knot)
    for round_ in range(8):
        if score[0] <= ON_BEAT_S:
            break
        move: dict[float, float] = {}
        for k, (t, v) in enumerate(zip(notes + turns, late_at(trial[1], sample.rate, notes + turns))):
            v = 0.02 if v is None else v
            before = [x for x in every if (x < t if k < len(notes) else x <= t)] or [0.0]     # the turn this place comes from
            if abs(v) > ON_BEAT_S and abs(v) > abs(move.get(before[-1], 0.0)):
                move[before[-1]] = v
        for t, v in move.items():
            knot[t] = float(np.clip(knot[t] + v * (1.0 if round_ < 4 else 0.5), -MOST_KNOT_S, MOST_KNOT_S))
        trial = made(ahead, first, tuple(knot.items()))
        if trial is None:
            break
        if worst(trial[1]) < score:
            score, best, kept = worst(trial[1]), trial, dict(knot)
    return score, best, ahead, first, kept, scale


def _on_the_beat(did: dict, bpm: float, sample, c, out: np.ndarray, differs: list[str]):
    """A stroke that starts with the record at rest is heard late, and a hand that goes past the end of a short sound plays
    nothing. The hand is kept inside the sound; the record runs ahead of the fader by the delay measured on this sound, its
    first stroke earlier still, and each turn by its own. Where a place is still late, a shorter reach is tried."""
    parts = tuple(S.Part(**p) for p in did["parts"])
    found = None
    for share in BODY_SHARES:
        tried = _heard_on_time(parts, bpm, sample, c, out, share, did["human"], did["seed"])
        if found is None or tried[0] < found[0]:
            found = tried
        if found[0][0] <= GOOD_S:
            break
    _, best, ahead, first, knot, scale = found
    if scale < 1.0:
        differs.append(f"the sound is short: the hand goes {scale:.2f} of the pattern's way along it, so it sounds lower")
    if ahead or first or any(knot.values()):
        differs.append(f'the record runs {_ms(ahead)} ahead of the fader, its first stroke starts {_ms(first)} earlier and its '
                       'turns are moved each by their own delay, so that it is heard on the beat ("raw": true to leave it late)')
    did["ahead_ms"], did["first_ms"], did["reach"] = round(ahead * 1000, 1), round(first * 1000, 1), round(scale, 3)
    return best


def perform(spec: dict, audio: np.ndarray, rate: int, bpm: float) -> tuple[np.ndarray, dict]:
    """``(out, receipt)``: ``out`` is exactly ``beats`` long (silence when refused). The receipt: ``asked``, ``did``,
    ``differs``, ``refused``, ``measured``, ``version``, ``previous``."""
    differs: list[str] = []
    receipt = {"asked": spec, "did": None, "differs": differs, "refused": None, "measured": [], "version": None,
               "previous": None}
    frames = 0
    try:
        if not isinstance(spec, dict):
            raise Refused("spec must be an object", "format")
        bpm = _number(bpm, "bpm")
        if not 40 <= bpm <= 250 or rate < MIN_RATE:
            raise Refused(f"bpm must be 40 to 250 and the rate at least {MIN_RATE}", "format")
        step = 60.0 / bpm
        beats = _number(spec.get("beats"), "beats")
        if not 0 < beats <= MAX_BEATS:
            raise Refused(f"beats must be over 0 and at most {MAX_BEATS}", "format")
        frames = int(round(beats * step * rate))
        audio = np.asarray(audio, np.float64)
        if audio.ndim != 2 or audio.shape[1] != 2 or not len(audio) or not np.isfinite(audio).all():
            raise Refused("audio must be (frames, 2) of finite samples", "format")
        cue = int(round(_number(spec.get("cue_s"), "cue_s") * rate))
        if not 0 <= cue < len(audio):
            raise Refused("cue_s is outside the audio", "format")
        sample = S.Sample(audio, cue, "word", cue / rate, "given by the caller", rate)
        if "pattern" in spec:
            c, did = _pattern(spec, bpm, rate, differs)
            fader, moves = [], []
        else:
            beats, written, fader = _read(spec, step)
            human = float(np.clip(_number(spec.get("human", 0.0), "human"), 0.0, 1.0))
            seed = int(_number(spec.get("seed", 0), "seed"))
            if not 0 <= seed < 2 ** 63:
                raise Refused("seed must be 0 or more", "format")
            lead = float(np.clip(_number(spec.get("lead_ms", LEAD_MS), "lead_ms"), 0.0, 100.0)) / 1000
            written = [{**m, "written_a": m["a"], "written_b": m["b"], "written_t": m["t"], "written_end": m["t"] + m["T"]}
                       for m in written]
            moves, fader = _humanise(written, fader, human, seed, differs)
            moves = _join(_leads(moves, fader, lead, differs), fader, differs)
            c = _curves(moves, fader, beats * step, rate)
            did = {"beats": beats, "cue_s": cue / rate, "human": human, "seed": seed,
                   "moves": [{"at": round(m["t"] / step + 1, 4), "beats": round(m["T"] / step, 4),
                              "from_ms": round(m["a"] * 1000, 2), "to_ms": round(m["b"] * 1000, 2), "shape": m["shape"],
                              "added": m["n"] == 0} for m in moves],
                   "fader": [[round(a / step + 1, 4), round(b / step + 1, 4), *([] if x == 1 else [x])] for a, b, x in fader]}
        out = S.render_curves(c, replace(sample, audio=audio)).astype(np.float32)
        out = out[:frames] if len(out) >= frames else np.pad(out, ((0, frames - len(out)), (0, 0)))
        if "pattern" in spec and not spec.get("raw"):
            c, out = _on_the_beat(did, bpm, replace(sample, audio=audio), c, out, differs)
    except Refused as exc:
        receipt["refused"] = {"reason": str(exc), "rule": exc.rule, "nearest": exc.nearest}
        return np.zeros((frames, 2), np.float32), receipt
    # openings are measured against the written times; a varied close against the hand it follows (said in ``differs``)
    asked_fader = [] if "pattern" in spec else [(a, played, x) for (a, _, x), (_, played, _) in zip(_read(spec, step)[2], fader)]
    receipt.update(did=did, measured=[asdict(x) for x in _measure(out, c, asked_fader, moves, rate)],
                   version=hashlib.sha1(out.tobytes()).hexdigest()[:12])
    return out, receipt
