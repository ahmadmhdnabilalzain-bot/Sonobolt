"""The producer's writing tools (DJAI-683): our own versions of what a DAW's piano roll and step sequencer do for a remixer.

Pure functions over the score's notation (``score``): a CLIP is a play of notes, ``{"notes": [[bar, step, length, pitch,
velocity], ...], "bars": n, ...}`` (whatever else the play holds, as "from" and "to", is kept; a Tune's bars and notes are a
clip too), a PATTERN is a drum's string of 16 characters a bar, and CHORDS are the score's ``[[remix bar, name], ...]``.
Same input, same output: what is random takes a ``seed``. ``manual()`` is what the producer reads; ``TOOLS`` is what he may
call.

Limits: these follow music rules and have not been judged by ear. A drum pattern has only sixteenths, so a roll or a ratchet
on a drum cannot be faster than that.
"""
from __future__ import annotations

import inspect
import math
import re
import zlib

import numpy as np

from ..booth.mode import HIJAZ_SCALE, QUARTER_SCALES
from ..generative.leadsheet import QUALITY_INTERVALS
from ..music.chords import ROOTS
from .score import HITS, STEPS, midi

NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
CHORD_KINDS = {**QUALITY_INTERVALS, "6": (0, 4, 7, 9), "m6": (0, 3, 7, 9), "9": (0, 4, 7, 10, 14), "m9": (0, 3, 7, 10, 14),
               "maj9": (0, 4, 7, 11, 14), "add9": (0, 4, 7, 14), "madd9": (0, 3, 7, 14), "m7b5": (0, 3, 6, 10),
               "dim7": (0, 3, 6, 9), "7sus4": (0, 5, 7, 10), "11": (0, 7, 10, 14, 17), "m11": (0, 3, 7, 10, 14, 17),
               "13": (0, 4, 10, 14, 21)}
_ALIASES = {"min": "m", "-": "m", "maj": "", "M7": "maj7", "min7": "m7", "sus": "sus4"}
VOICINGS = ("close", "open", "drop2", "spread")
RANGE, WIDE_RANGE = ("C3", "E5"), ("C2", "A5")      # where a chord may lie when not told: "spread" needs the wide one
MAJOR, MINOR = (0, 200, 400, 500, 700, 900, 1100), (0, 200, 300, 500, 700, 800, 1000)
PHRYGIAN = (0, 100, 300, 500, 700, 800, 1000)
SCALES = {"major": MAJOR, "minor": MINOR, "harmonic minor": (0, 200, 300, 500, 700, 800, 1100),
          "melodic minor": (0, 200, 300, 500, 700, 900, 1100), "dorian": (0, 200, 300, 500, 700, 900, 1000), "phrygian": PHRYGIAN,
          "lydian": (0, 200, 400, 600, 700, 900, 1100), "mixolydian": (0, 200, 400, 500, 700, 900, 1000),
          "locrian": (0, 100, 300, 500, 600, 800, 1000), "minor pentatonic": (0, 300, 500, 700, 1000),
          "major pentatonic": (0, 200, 400, 700, 900), "blues": (0, 300, 500, 600, 700, 1000),
          "hijaz": HIJAZ_SCALE, "phrygian dominant": HIJAZ_SCALE, **QUARTER_SCALES, "ajam": MAJOR, "nahawand": MINOR,
          "kurd": PHRYGIAN, "nikriz": (0, 200, 300, 600, 700, 900, 1000), "sikah": (0, 150, 350, 550, 700, 850, 1050)}
ACCENTS = ".goxX"               # softest to hardest
_SAME_NOTE = 24                 # cents a note may lie under its degree and still be it; a quarter tone is 50


def name(pitch: float) -> str:
    """A MIDI number as the score writes it: 60 -> "C4", 63.5 -> "E4-50"."""
    cents = int(round(pitch * 100))
    note = (cents + 50) // 100
    off = cents - note * 100
    return f"{NAMES[note % 12]}{note // 12 - 1}" + (f"{off:+d}" if off else "")


# ---- time ----------------------------------------------------------------------------------------------------------------
# Inside, a note is [sixteenths from the clip's start, length, MIDI number, velocity].

def _read(clip: dict) -> list[list[float]]:
    if "notes" not in clip or "bars" not in clip:
        raise ValueError("this needs a clip with \"notes\" and \"bars\" (a pattern, take or tune play is not one)")
    return [[(n[0] - 1) * STEPS + n[1] - 1, n[2], midi(n[3]), n[4] if len(n) > 4 else 0.8] for n in clip["notes"]]


def _write(clip: dict, events: list, bars: int) -> dict:
    notes = []
    for at, length, pitch, velocity in sorted(events, key=lambda e: (e[0], e[2])):
        at = min(max(float(at), 0.0), bars * STEPS - 0.01)
        bar = int(at // STEPS)
        step = min(round(at - bar * STEPS + 1, 3), 16.99)
        notes.append([bar + 1, int(step) if step == int(step) else step, round(max(float(length), 0.1), 3), name(pitch),
                      round(min(max(float(velocity), 0.0), 1.0), 3)])
    return {**clip, "bars": bars, "notes": notes}


def _unroll(play: dict) -> tuple[list, float]:
    """The clip's notes as often as the play holds them from "from" to "to", and that span in sixteenths."""
    once, length = _read(play), play["bars"] * STEPS
    span = (play["to"] - play["from"]) * STEPS if "to" in play else length
    out = [[at + k * length, min(n, span - at - k * length), p, v]
           for k in range(math.ceil(span / length)) for at, n, p, v in once if at + k * length < span]
    return out, span


def _groups(events: list) -> list[list]:
    """The notes that start together, in time order; inside a group the order in which they were written."""
    out: dict[float, list] = {}
    for e in events:
        out.setdefault(round(e[0], 2), []).append(e)
    return [out[at] for at in sorted(out)]


def _hits(rhythm: str, start: float, stop: float) -> list[tuple[float, float]]:
    """``(sixteenth, velocity factor)`` of a rhythm (X x o g . , "|" ignored) repeated from 0, from ``start`` before ``stop``."""
    cycle = rhythm.replace("|", "")
    if not cycle or set(cycle) - set(ACCENTS) or not set(cycle) - {"."}:
        raise ValueError(f"rhythm {rhythm!r}: X x o g . with at least one hit")
    return [(float(i), HITS[cycle[i % len(cycle)]] / HITS["x"]) for i in range(math.ceil(start), math.ceil(stop))
            if cycle[i % len(cycle)] != "."]


# ---- chords --------------------------------------------------------------------------------------------------------------

def _chord(chord: str) -> tuple[int, tuple, int | None]:
    """``(root, intervals, bass)`` of "Am7", "F#", "C/E" and so on, root and bass as pitch classes; bass only after a /."""
    head, _, over = chord.strip().partition("/")
    m = re.match(r"^([A-G][#b]?)(.*)$", head)
    kind = _ALIASES.get(m[2], m[2]) if m else None
    if kind not in CHORD_KINDS or (over and not re.match(r"^[A-G][#b]?$", over)):
        raise ValueError(f"{chord!r} is no chord we know: a root and one of {', '.join(k or '(major)' for k in CHORD_KINDS)}, or a /bass")
    root = int(midi(m[1] + "4")) % 12
    return root, CHORD_KINDS[kind], int(midi(over + "4")) % 12 if over else None


def _shapes(intervals: tuple, style: str) -> list[list[int]]:
    """The ways a chord can stand in a voicing, in semitones from the root."""
    tones = sorted({i % 12 for i in intervals})
    if style == "spread":
        fifth = next((i for i in tones if i in (7, 6, 8)), 7)
        return [[0, fifth] + sorted(12 + i for i in tones if i not in (0, fifth))]
    out = []
    for k in range(len(tones)):
        shape = tones[k:] + [t + 12 for t in tones[:k]]
        if style == "open":
            shape[1] += 12
        elif style == "drop2":
            shape[-2] -= 12
        out.append(sorted(shape))
    return out


def _voice(chord: str, style: str, low: str | None, high: str | None, prev: list | None) -> list[int]:
    if style not in VOICINGS:
        raise ValueError(f"style is one of {', '.join(VOICINGS)}")
    usual = WIDE_RANGE if style == "spread" else RANGE
    floor, high = midi(low or usual[0]), midi(high or usual[1])
    under = floor if low else midi("C2")            # with no limit given, an added slash bass may lie under the usual floor
    root, intervals, bass = _chord(chord)
    found = []
    for shape in _shapes(intervals, style):
        for octave in range(11):
            notes = [12 * octave + root + i for i in shape]
            added = bass is not None and notes[0] % 12 != bass
            if added:
                notes = [notes[0] - (notes[0] - bass) % 12] + notes
            if under <= notes[0] and floor <= notes[added] and max(notes) <= high:
                found.append(notes)
    if not found:
        raise ValueError(f"no room for {chord} ({style}) between {name(floor)} and {name(high)}")

    def moved(notes):
        if not prev:
            return 0
        a, b = sorted(notes), sorted(prev)
        if len(a) == len(b):
            return sum(abs(x - y) for x, y in zip(a, b))
        return (sum(min(abs(x - y) for y in b) for x in a) + sum(min(abs(x - y) for x in a) for y in b)) / 2

    return min(found, key=lambda n: (moved(n), abs(sum(n) / len(n) - (floor + high) / 2)))


def voice_chord(chord: str, style: str = "close", low: str | None = None, high: str | None = None, prev: list | None = None) -> list[str]:
    """A chord name as pitches, lowest first. style: "close" (within an octave), "open" (the second voice an octave up),
    "drop2" (the second voice from the top an octave down), "spread" (root, fifth, the rest an octave higher: wide, for pads).
    Give ``prev``, the pitches of the chord before, and it takes the inversion that moves the voices least. Nothing goes
    under ``low`` or over ``high`` (usually C3 to E5; C2 to A5 for "spread"). A slash chord ("C/E") keeps its bass at the bottom,
    which may go down to C2 when no ``low`` is given."""
    return [name(p) for p in _voice(chord, style, low, high, [midi(p) for p in prev] if prev else None)]


def _spans(chords: list, start: float, stop: float) -> list[tuple[float, float, str]]:
    """``(from, to, name)`` in sixteenths from ``start`` (a remix bar) of the chords that sound until ``stop``."""
    rows = sorted(chords, key=lambda c: c[0])
    ends = [r[0] for r in rows[1:]] + [math.inf]
    return [((max(a, start) - start) * STEPS, (min(b, stop) - start) * STEPS, c)
            for (a, c), b in zip(rows, ends) if max(a, start) < min(b, stop)]


def chords_clip(chords: list, from_bar: float, to_bar: float, style: str = "close", low: str | None = None, high: str | None = None,
                rhythm: str | None = None, velocity: float = 0.8) -> dict:
    """A play of notes that follows the score's chords from ``from_bar`` to ``to_bar``, voiced with the least movement from
    chord to chord (see voice_chord). Without ``rhythm`` each chord is held until the next; with one ("..x...x." and the
    like, sixteenths counted from from_bar) it is struck on every hit and held to the next hit or chord change. "N" rests."""
    spans = _spans(chords, from_bar, to_bar)
    hits = _hits(rhythm, 0, (to_bar - from_bar) * STEPS) if rhythm else [(a, 1.0) for a, _, _ in spans]
    events, prev = [], None
    for a, b, chord in spans:
        if chord == "N":
            continue
        prev = _voice(chord, style, low, high, prev)
        inside = [(at, f) for at, f in hits if a <= at < b]
        for i, (at, factor) in enumerate(inside):
            end = inside[i + 1][0] if i + 1 < len(inside) else b
            events += [[at, end - at, p, velocity * factor] for p in prev]
    return _write({"from": from_bar, "to": to_bar}, events, math.ceil(to_bar - from_bar))


# ---- piano roll tools ----------------------------------------------------------------------------------------------------

def arpeggio(clip: dict, order: str = "up", step: float = 1, gate: float = 0.9, octaves: int = 1, rhythm: str | None = None) -> dict:
    """Breaks every chord of a clip (notes that start together) into single notes while the chord lasts. order: "up", "down",
    "updown", "played" (as written). step: sixteenths per note (1, 2, 0.5 for thirty-seconds); or give ``rhythm`` (X x o g .,
    sixteenths from the clip's start) and a note plays on each hit with its accent. gate: how much of its place a note fills.
    octaves: how many octaves it climbs."""
    if order not in ("up", "down", "updown", "played") or step <= 0:
        raise ValueError("order is up, down, updown or played, and step is over 0")
    groups, events = _groups(_read(clip)), []
    for g, group in enumerate(groups):
        start = group[0][0]
        stop = min([start + max(e[1] for e in group)] + ([groups[g + 1][0][0]] if g + 1 < len(groups) else []))
        tones = group if order == "played" else sorted(group, key=lambda e: e[2])
        line = [(e[2] + 12 * o, e[3]) for o in range(octaves) for e in tones]
        if order == "down":
            line = line[::-1]
        elif order == "updown":
            line += line[-2:0:-1]
        at = _hits(rhythm, start, stop) if rhythm else [(start + i * step, 1.0) for i in range(math.ceil((stop - start) / step - 1e-9))]
        for i, (t, factor) in enumerate(at):
            end = at[i + 1][0] if i + 1 < len(at) else stop
            pitch, velocity = line[i % len(line)]
            events.append([t, (end - t) * gate, pitch, velocity * factor])
    return _write(clip, events, clip["bars"])


def strum(clip: dict, spread: float = 0.5, order: str = "low_first", fall: float = 0.03) -> dict:
    """Rolls every chord of a clip like a hand over strings: each next voice starts ``spread`` sixteenths later and ``fall``
    softer, and they all still end together. order: "low_first", "high_first" or "alternate" (turn about, chord by chord).
    0.2 to 0.5 is a guitar or a piano; 1 and more is heard as a run."""
    if order not in ("low_first", "high_first", "alternate"):
        raise ValueError("order is low_first, high_first or alternate")
    events = []
    for g, group in enumerate(_groups(_read(clip))):
        down = order == "high_first" or (order == "alternate" and g % 2 == 1)
        for i, (at, length, pitch, velocity) in enumerate(sorted(group, key=lambda e: e[2], reverse=down)):
            events.append([at + i * spread, length - i * spread, pitch, velocity - i * fall])
    return _write(clip, events, clip["bars"])


def _rng(seed: int, what: str) -> np.random.Generator:
    return np.random.default_rng([int(seed) & 0xFFFFFFFF, zlib.crc32(what.encode())])


def humanise(clip: dict | str, seed: int = 0, timing: float = 0.15, velocity: float = 0.08) -> dict | str:
    """Small seeded unevenness, as a player's. A clip: each chord or note moves by up to ``timing`` sixteenths (0.15 is about
    18 ms at 125 BPM) and each velocity by up to ``velocity``. A pattern has no timing (use the track's swing): ``velocity``
    is then the share of its soft hits that move one accent up or down; X hits stay."""
    rng = _rng(seed, "humanise")
    if isinstance(clip, str):
        out = list(clip)
        for i, c in enumerate(out):
            if c in "gox" and rng.random() < velocity:
                up = c == "g" or (c == "o" and rng.random() < 0.5)
                out[i] = ACCENTS[ACCENTS.index(c) + (1 if up else -1)]
        return "".join(out)
    events = []
    for group in _groups(_read(clip)):
        late = rng.uniform(-timing, timing)
        events += [[at + late, length, pitch, v + rng.uniform(-velocity, velocity)] for at, length, pitch, v in group]
    return _write(clip, events, clip["bars"])


# ---- patterns ------------------------------------------------------------------------------------------------------------

def _bars(pattern: str) -> list[str]:
    bars = pattern.split("|")
    if any(len(b) != STEPS or set(b) - set(ACCENTS) for b in bars):
        raise ValueError(f"pattern {pattern!r}: 16 characters of X x o g . a bar, bars apart by |")
    return bars


def _joined(flat: str | list) -> str:
    return "|".join("".join(flat[i:i + STEPS]) for i in range(0, len(flat), STEPS))


def _harder(a: str, b: str) -> str:
    return max(a, b, key=ACCENTS.index)


def _step(at: list, flat: list) -> int:
    """The place in a pattern of [bar, step], both from 1."""
    bar, step = at
    if not (1 <= bar <= len(flat) // STEPS and 1 <= step <= STEPS):
        raise ValueError(f"no bar {bar}, step {step} in a pattern of {len(flat) // STEPS} bars")
    return (int(bar) - 1) * STEPS + int(step) - 1


def fill(pattern: str, every: int = 4, beats: int = 1, kind: str = "roll", seed: int = 0) -> str:
    """A drum pattern with a fill at the end of every ``every`` bars (4, 8, 16), the other bars as they were. The fill takes
    the last ``beats`` beats. kind: "roll" (sixteenths from ghost to hard), "double" (eighths added, or soft sixteenths to a line of eighths), "stop" (silence, so
    the next downbeat lands), "random" (by seed, ending hard)."""
    if not (1 <= beats <= 4 and every >= 1) or kind not in ("roll", "double", "stop", "random"):
        raise ValueError("every is 1 or more, beats 1 to 4, kind roll, double, stop or random")
    bars = _bars(pattern)
    total, n, rng = math.lcm(len(bars), every), beats * 4, _rng(seed, "fill")
    out = bars * (total // len(bars))
    for i in range(every - 1, total, every):
        head, tail = out[i][:STEPS - n], out[i][STEPS - n:]
        if kind == "roll":
            tail = "".join("goxX"[j * 4 // n] for j in range(n))
        elif kind == "double":
            more = "x." if "." in tail[::2] else ".o"        # eighths, or sixteenths when the eighths are already there
            tail = "".join(_harder(c, more[j % 2]) for j, c in enumerate(tail))
        elif kind == "stop":
            tail = "." * n
        else:
            tail = "".join(rng.choice([".", "o", "x"], p=[0.5, 0.25, 0.25]) for _ in range(n - 1)) + "X"
        out[i] = head + tail
    return "|".join(out)


def drop_hits(pattern: str, count: int = 1, seed: int = 0, at: list | None = None) -> str:
    """Takes hits out of a pattern: those at ``at`` ([[bar, step], ...], both from 1), else ``count`` of them chosen by seed.
    The chosen ones never include the very first step, so the one stays."""
    flat = list("".join(_bars(pattern)))
    if at is None:
        there = [i for i, c in enumerate(flat) if c != "." and i]
        gone = _rng(seed, "drop").permutation(there)[:count] if there else []
    else:
        gone = [_step(a, flat) for a in at]
    for i in gone:
        flat[i] = "."
    return _joined(flat)


def ghost_notes(pattern: str, count: int = 2, seed: int = 0) -> str:
    """Adds ``count`` very soft hits (g) to every bar where nothing plays, on the in-between sixteenths first: what makes a
    snare or hat line move without sounding busier."""
    rng, out = _rng(seed, "ghost"), []
    for bar in _bars(pattern):
        free = [[i for i in range(first, STEPS, 2) if bar[i] == "."] for first in (1, 0)]
        pick = [int(i) for part in free for i in rng.permutation(part)][:count]
        out.append("".join("g" if i in pick else c for i, c in enumerate(bar)))
    return "|".join(out)


def ratchet(clip: dict | str, at: list, repeats: int = 3) -> dict | str:
    """Quick repeats on chosen hits. ``at``: [[bar, step], ...], both from 1. A clip: the note there is cut into ``repeats``
    equal ones, growing louder (4 on a sixteenth makes sixty-fourths). A pattern has sixteenths only: the following empty
    steps of that bar get repeats, ghost to normal."""
    if repeats < 2:
        raise ValueError("repeats is 2 or more")
    if isinstance(clip, str):
        flat = list("".join(_bars(clip)))
        for a in at:
            first = _step(a, flat)
            if flat[first] == ".":
                raise ValueError(f"no hit at bar {a[0]}, step {a[1]}")
            for k in range(1, repeats):
                i = first + k
                if i < len(flat) and i // STEPS == first // STEPS and flat[i] == ".":
                    flat[i] = "gox"[min(k - 1, 2)]
        return _joined(flat)
    events = _read(clip)
    for a in at:
        where = (a[0] - 1) * STEPS + a[1] - 1
        there = [e for e in events if abs(e[0] - where) < 0.01]
        if not there:
            raise ValueError(f"no note at bar {a[0]}, step {a[1]}")
        for e in there:
            events.remove(e)
            start, length, pitch, v = e
            events += [[start + k * length / repeats, length / repeats, pitch, v * (0.7 + 0.3 * k / (repeats - 1))] for k in range(repeats)]
    return _write(clip, events, clip["bars"])


def euclid(hits: int, steps: int = 16, rotate: int = 0, level: str = "x") -> str:
    """A pattern of ``hits`` spread as evenly as they can be over ``steps`` sixteenths, repeated until it fills whole bars:
    (3, 8) is the tresillo, (4, 16) four on the floor, (5, 16) and (7, 16) good percussion lines. ``rotate`` starts it that
    many sixteenths later. The first hit is on step 1 before turning."""
    if not (0 <= hits <= steps <= 64 and steps >= 1) or level not in ("X", "x", "o", "g"):
        raise ValueError("hits is 0 to steps, steps 1 to 64, level X, x, o or g")
    cycle = [level if i * hits % steps < hits else "." for i in range(steps)]
    turn = rotate % steps
    cycle = cycle[steps - turn:] + cycle[:steps - turn]
    return _joined(cycle * (math.lcm(steps, STEPS) // steps))


def half_time(clip: dict | str) -> dict | str:
    """A clip or a pattern at half the speed: twice as long, pitches unchanged. The play's "from" and "to" stay, so it now
    gets half as far through itself in the same bars."""
    if isinstance(clip, str):
        return _joined("".join(c + "." for c in "".join(_bars(clip))))
    return _write(clip, [[at * 2, length * 2, p, v] for at, length, p, v in _read(clip)], clip["bars"] * 2)


def double_time(clip: dict | str) -> dict | str:
    """A clip or a pattern at twice the speed, written twice when it would not fill whole bars. In a pattern two neighbouring
    hits fall on one sixteenth and the harder stays."""
    if isinstance(clip, str):
        bars = _bars(clip)
        flat = "".join(bars)
        out = [_harder(flat[i], flat[i + 1]) for i in range(0, len(flat), 2)]
        return _joined(out * 2 if len(bars) % 2 else out)
    events = [[at / 2, length / 2, p, v] for at, length, p, v in _read(clip)]
    bars = clip["bars"]
    if bars % 2:
        events += [[at + bars * STEPS / 2, length, p, v] for at, length, p, v in events]
    return _write(clip, events, bars if bars % 2 else bars // 2)


# ---- scales and maqam ----------------------------------------------------------------------------------------------------

def _scale(key: str) -> tuple[float, tuple]:
    m = re.match(r"^([A-G][#b]?)([+-]\d+)?\s*(.*)$", key.strip())
    kind = (m[3].strip().lower() or "major") if m else None
    kind = "minor" if kind == "m" else kind
    if kind not in SCALES:
        raise ValueError(f"no scale {key!r}: a tonic (C, F#, E-50) and one of {', '.join(SCALES)}")
    return midi(m[1] + "4") + int(m[2] or 0) / 100, SCALES[kind]


def transpose(clip: dict, steps: int = 0, key: str | None = None, semitones: float = 0) -> dict:
    """Moves a clip ``steps`` notes up (or down) the scale or maqam ``key`` ("A minor", "D bayati", "C rast"), quarter tones
    included; a note off the scale keeps its distance from the note below it. ``semitones`` then moves all of it by that
    much, scale or not (12 an octave, 0.5 a quarter tone)."""
    if steps and not key:
        raise ValueError("steps are counted in a scale: give a key")
    tonic, scale = _scale(key) if steps else (0.0, ())
    events = _read(clip)
    for e in events:
        if steps:
            octave, rest = divmod((e[2] - tonic) * 100 + _SAME_NOTE, 1200)
            rest -= _SAME_NOTE
            degree = max(i for i, c in enumerate(scale) if c <= rest + _SAME_NOTE)
            up, new = divmod(degree + steps, len(scale))
            e[2] = tonic + (1200 * (octave + up) + scale[new] + rest - scale[degree]) / 100
        e[2] += semitones
    return _write(clip, events, clip["bars"])


def snap(clip: dict, key: str) -> dict:
    """Puts every note on the nearest note of the scale or maqam ``key`` (the lower one when two are as near): a DAW's scale
    lock."""
    tonic, scale = _scale(key)
    events = _read(clip)
    for e in events:
        base = tonic + 12 * math.floor((e[2] - tonic) / 12)
        near = [base + 12 * o + c / 100 for o in (-1, 0, 1) for c in scale]
        e[2] = min(near, key=lambda p: (round(abs(p - e[2]), 3), p))
    return _write(clip, events, clip["bars"])


# ---- bass, and answering the voice ---------------------------------------------------------------------------------------

def bass_follow(chords: list, from_bar: float, to_bar: float, rhythm: str = "x...x...x...x...", degrees: list | None = None,
                low: str = "E1", gate: float = 0.9, approach: bool = False, velocity: float = 0.8) -> dict:
    """A bass line in your rhythm that follows the score's chords. ``rhythm``: X x o g . in sixteenths from from_bar.
    ``degrees`` is walked hit by hit and starts again at each chord: "1" (the root, or the slash bass), "3", "5", "7", "8";
    just the root when left out. Each root is the first one at or over ``low``. ``approach``: the last hit before a new
    chord plays a semitone beside its root, leading in."""
    wanted = degrees or ["1"]
    if set(wanted) - {"1", "3", "5", "7", "8"}:
        raise ValueError("degrees are \"1\", \"3\", \"5\", \"7\" and \"8\"")
    floor, hits = midi(low), _hits(rhythm, 0, (to_bar - from_bar) * STEPS)
    spans = [(a, b, _chord(c)) for a, b, c in _spans(chords, from_bar, to_bar) if c != "N"]

    def above(pc):
        return floor + (pc - floor) % 12

    events = []
    for s, (a, b, (root, intervals, over)) in enumerate(spans):
        bass = root if over is None else over
        tones = {"8": 12, "3": next((i for i in intervals if i in (3, 4)), next((i for i in intervals if i in (2, 5)), 12)),
                 "5": next((i for i in intervals if i in (6, 7, 8)), 7), "7": next((i for i in intervals if i in (9, 10, 11)), 12)}
        inside = [(at, f) for at, f in hits if a <= at < b]
        for i, (at, factor) in enumerate(inside):
            degree = wanted[i % len(wanted)]
            pitch = above(bass) if degree == "1" else above(root) + tones[degree]
            end = inside[i + 1][0] if i + 1 < len(inside) else b
            if approach and i and i == len(inside) - 1 and s + 1 < len(spans) and spans[s + 1][0] == b:
                after = spans[s + 1][2]
                then = above(after[0] if after[2] is None else after[2])
                if then != above(bass):
                    pitch = then - 1 if pitch < then else then + 1
            events.append([at, (end - at) * gate, pitch, velocity * factor])
    return _write({"from": from_bar, "to": to_bar}, events, math.ceil(to_bar - from_bar))


def _merged(spans: list, join: float) -> list[list[float]]:
    out: list[list[float]] = []
    for a, b in sorted(spans):
        if out and a - out[-1][1] <= join + 1e-9:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [[round(a, 4), round(b, 4)] for a, b in out]


def sung(track: dict, words: list, join: float = 0.5) -> list[list[float]]:
    """Where a voice track is heard singing, in remix bars. ``track``: the score's track with its takes; ``words``: [[from, to],
    ...] of the song's sung words in SONG bars. Words less than ``join`` beats apart become one phrase."""
    out = []
    for play in track.get("play") or []:
        if "take" not in play:
            continue
        (a, b), at, stretch = play["take"], play["at"], play.get("stretch", 1)
        out += [[at + (max(x, a) - a) * stretch, at + (min(y, b) - a) * stretch] for x, y in words if max(x, a) < min(y, b)]
    return _merged(out, join / 4)


def gaps(sung: list, from_bar: float, to_bar: float, least: float = 0.5) -> list[list[float]]:
    """The stretches from ``from_bar`` to ``to_bar`` where nobody sings, [[from, to], ...] in remix bars, at least ``least``
    beats long. ``sung``: phrases in remix bars (see sung)."""
    edges = [from_bar] + [x for p in _merged(sung, 0) for x in p] + [to_bar]
    found = [[max(a, from_bar), min(b, to_bar)] for a, b in zip(edges[::2], edges[1::2])]
    return [[round(a, 4), round(b, 4)] for a, b in found if (b - a) * 4 >= least - 1e-9 and b > a]


def answer(play: dict, sung: list, gap: float = 0.25) -> dict:
    """Keeps a part to the holes in the singing (call and answer). ``play``: a play of notes or of a pattern with "from" and
    "to"; ``sung``: phrases in remix bars. What would start while the voice sings, or within ``gap`` beats of it, is left
    out, and a held note stops before the next phrase. The result is written out over the whole span. Meant for hooks, stabs
    and extra percussion: on three songs the voice sounded in 62 to 85 % of the bars, so a bass or a kick put through this
    is mostly gone."""
    start, stop = play["from"], play["to"]
    busy = _merged([[a - gap / 4, b + gap / 4] for a, b in sung], 0)

    def taken(at):
        return any((a - start) * STEPS - 1e-6 <= at < (b - start) * STEPS - 1e-6 for a, b in busy)

    bars = math.ceil(stop - start)
    if "pattern" in play:
        flat = "".join(_bars(play["pattern"]))
        span = int(round((stop - start) * STEPS))
        out = ["." if i >= span or taken(i) else flat[i % len(flat)] for i in range(bars * STEPS)]
        return {**play, "pattern": _joined(out)}
    events = []
    for at, length, pitch, velocity in _unroll(play)[0]:
        if taken(at):
            continue
        ahead = [(a - start) * STEPS for a, _ in busy if (a - start) * STEPS > at]
        length = min([length] + [a - at for a in ahead])
        if length >= 0.1:
            events.append([at, length, pitch, velocity])
    return _write(play, events, bars)


# ---- checks --------------------------------------------------------------------------------------------------------------

def clashes(play: dict, chords: list, held: float = 2) -> list[tuple[float, str]]:
    """Notes of a play that rub against the chord under them: ``(remix bar, words)`` for every note held ``held`` sixteenths
    or more that lies 20 to 130 cents from the nearest note of the chord (a semitone or a quarter tone). A semitone ABOVE a
    chord note is the harsh one; a semitone below is often colour (a major seventh, a leading note). Passing notes are not
    read. A maqam's own quarter tone over a tempered chord is reported too: it does rub; leave the third out of the chord.
    For the parts you write: on three songs it also reported a quarter to two fifths of the singer's own held notes against
    the chords as read, so it does not judge the voice."""
    start = play.get("from", 1)
    events, span = _unroll(play)
    out = []
    for a, b, chord in _spans(chords, start, start + span / STEPS):
        if chord == "N":
            continue
        root, intervals, bass = _chord(chord)
        tones = {(root + i) % 12 for i in intervals} | ({bass} if bass is not None else set())
        for at, length, pitch, _ in events:
            overlap = min(at + length, b) - max(at, a)
            if overlap < held - 1e-6:
                continue
            off, tone = min(((((pitch - t) * 100 + 600) % 1200 - 600, t) for t in sorted(tones)), key=lambda x: abs(x[0]))
            if 20 < abs(off) <= 130:
                bar = round(start + max(at, a) / STEPS, 3)
                out.append((bar, f"bar {bar:g}: {name(pitch)} held {overlap:g} sixteenths is {abs(off):.0f} cents "
                                 f"{'above' if off > 0 else 'below'} {ROOTS[tone]} of {chord}"))
    return sorted(out)


TOOLS = {f.__name__: f for f in (voice_chord, chords_clip, bass_follow, arpeggio, strum, humanise, fill, drop_hits, ghost_notes,
                                 ratchet, euclid, half_time, double_time, transpose, snap, sung, gaps, answer, clashes)}


def manual() -> str:
    """The tools as the producer reads them."""
    rows = []
    for tool, f in TOOLS.items():
        args = ", ".join(p.name if p.default is p.empty else f"{p.name}={p.default!r}" for p in inspect.signature(f).parameters.values())
        rows.append(f"- {tool}({args}): {' '.join(f.__doc__.split())}")
    return ("THE WRITING TOOLS\nA clip is a play of notes (\"notes\", \"bars\"), a pattern is a drum's string, chords are the score's list.\n"
            f"Scales for \"key\": a tonic and one of {', '.join(SCALES)}.\n" + "\n".join(rows))
