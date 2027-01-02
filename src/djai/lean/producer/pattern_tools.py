"""The producer's writing tools (DJAI-683): our own versions of what a DAW's piano roll and step sequencer do for a remixer.

Pure functions over the score's notation (``score``): a CLIP is a play of notes, ``{"notes": [[bar, step, length, pitch,
velocity], ...], "bars": n, ...}`` (whatever else the play holds, as "from" and "to", is kept; a Tune's bars and notes are a
clip too) or a play of hits, ``{"hits": [[bar, step, velocity, semitones], ...], "bars": n}``; a PATTERN is a drum's string of
16 characters a bar (or 12, 24, 32); CHORDS are the score's ``[[remix bar, name], ...]``.
Same input, same output: what is random takes a ``seed``. ``manual()`` is what the producer reads; ``TOOLS`` is what he may
call.

Limits: these follow music rules and have not been judged by ear.
"""
from __future__ import annotations

import inspect
import json
import math
import re
import zlib

import numpy as np

from ..booth.mode import HIJAZ_SCALE, QUARTER_SCALES
from ..generative.leadsheet import QUALITY_INTERVALS
from ..music.chords import ROOTS
from .score import BAR_OF, HITS, STEPS, midi
from .score import hits as pattern_hits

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

def _read(clip: dict, hits_too: bool = False) -> list[list[float]]:
    if "bars" in clip and "notes" in clip:
        return [[(n[0] - 1) * STEPS + n[1] - 1, n[2], midi(n[3]), n[4] if len(n) > 4 else 0.8] for n in clip["notes"]]
    if "bars" in clip and "hits" in clip and hits_too:      # a hit has no length, and its "pitch" is its semitones
        return [[(h[0] - 1) * STEPS + h[1] - 1, 0, h[3] if len(h) > 3 else 0, h[2]] for h in clip["hits"]]
    raise ValueError("this needs a clip with \"notes\"" + (" or \"hits\"" if hits_too else "") + " and \"bars\"")


def _write(clip: dict, events: list, bars: int) -> dict:
    rows, drum = [], "hits" in clip
    for at, length, pitch, velocity in sorted(events, key=lambda e: (e[0], e[2])):
        at = min(max(float(at), 0.0), bars * STEPS - 0.01)
        bar = int(at // STEPS)
        step = min(round(at - bar * STEPS + 1, 3), 16.99)
        step = int(step) if step == int(step) else step
        velocity = round(min(max(float(velocity), 0.0), 1.0), 3)
        if drum:
            semitones = round(min(max(float(pitch), -24), 24), 3)
            rows.append([bar + 1, step, velocity] + ([int(semitones) if semitones == int(semitones) else semitones] if semitones else []))
        else:
            rows.append([bar + 1, step, round(max(float(length), 0.1), 3), name(pitch), velocity])
    return {**clip, "bars": bars, "hits" if drum else "notes": rows}


def _unroll(play: dict, hits_too: bool = False) -> tuple[list, float]:
    """The clip as often as the play holds it from "from" to "to", and that span in sixteenths."""
    once, length = _read(play, hits_too), play["bars"] * STEPS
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
    """``(sixteenth, velocity factor)`` of a rhythm repeated from 0, from ``start`` before ``stop``: bars as a pattern's (16,
    12, 24 or 32 characters, apart by "|"), or any other length read as a cycle of sixteenths."""
    bars = rhythm.split("|")
    marks = "".join(bars)
    if set(marks) - set(ACCENTS) or not set(marks) - {"."} or (len(bars) > 1 and any(len(b) not in BAR_OF for b in bars)):
        raise ValueError(f"rhythm {rhythm!r}: X x o g . with at least one hit")
    if all(len(b) in BAR_OF for b in bars):
        once, length = [(b * STEPS + at, v) for b, at, v in pattern_hits(rhythm)], len(bars) * STEPS
    else:
        once, length = [(i, HITS[c]) for i, c in enumerate(marks) if c != "."], len(marks)
    return [(k * length + at, v / HITS["x"]) for k in range(math.floor(start / length), math.ceil(stop / length))
            for at, v in once if start <= k * length + at < stop]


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
    """Small seeded unevenness, as a player's. A clip (notes or hits): each chord, note or hit moves by up to ``timing`` sixteenths (0.15 is about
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
    for group in _groups(_read(clip, hits_too=True)):
        late = rng.uniform(-timing, timing)
        events += [[at + late, length, pitch, v + rng.uniform(-velocity, velocity)] for at, length, pitch, v in group]
    return _write(clip, events, clip["bars"])


# ---- patterns ------------------------------------------------------------------------------------------------------------

def _bars(pattern: str) -> list[str]:
    bars = pattern.split("|")
    if any(len(b) not in BAR_OF or set(b) - set(ACCENTS) for b in bars):
        raise ValueError(f"pattern {pattern!r}: 16 characters (or 12, 24, 32) of X x o g . a bar, bars apart by |")
    return bars


def _joined(flat: str | list) -> str:
    return "|".join("".join(flat[i:i + STEPS]) for i in range(0, len(flat), STEPS))


def _harder(a: str, b: str) -> str:
    return max(a, b, key=ACCENTS.index)


def _finer(bar: str, places: int) -> str:
    """The same bar written with more places."""
    return "".join(c + "." * (places // len(bar) - 1) for c in bar)


def _simplest(bar: str) -> str:
    while len(bar) // 2 in BAR_OF and set(bar[1::2]) <= {"."}:
        bar = bar[::2]
    return bar


def _place(bars: list[str], at: list) -> tuple[int, int]:
    """``(bar, character)`` from 0 of [bar, step], both from 1."""
    bar, step = at
    if 1 <= bar <= len(bars):
        places = len(bars[int(bar) - 1])
        i = round((step - 1) * places / STEPS)
        if 0 <= i < places and abs(i * STEPS / places - (step - 1)) < 0.05:
            return int(bar) - 1, i
    raise ValueError(f"no bar {bar}, step {step}: the pattern has {len(bars)} bars"
                     + (f", and a bar of {len(bars[int(bar) - 1])} places has none at that step" if 1 <= bar <= len(bars) else ""))


def _triplets(bar: str, beats: int) -> str:
    """The bar in 24 places; what lies before the fill keeps its hits where they are."""
    out = ["."] * 24
    for i, c in enumerate(bar[:len(bar) - beats * len(bar) // 4]):
        if c != ".":
            if i * 24 % len(bar):
                raise ValueError(f"bar {bar!r} has hits a triplet bar cannot hold: put the roll on a track of its own (roll)")
            out[i * 24 // len(bar)] = c
    return "".join(out)


def fill(pattern: str, every: int = 4, beats: int = 1, kind: str = "roll", seed: int = 0) -> str:
    """A drum pattern with a fill at the end of every ``every`` bars (4, 8, 16), the other bars as they were. The fill takes
    the last ``beats`` beats. kind: "roll" (from ghost to hard on the bar's own places), "fast" (the same in thirty-seconds),
    "triplet" (the same in sixteenth triplets; what comes before must lie on eighths), "double" (eighths added, or soft
    sixteenths to a line of eighths), "stop" (silence, so the next downbeat lands), "random" (by seed, ending hard)."""
    if not (1 <= beats <= 4 and every >= 1) or kind not in ("roll", "fast", "triplet", "double", "stop", "random"):
        raise ValueError("every is 1 or more, beats 1 to 4, kind roll, fast, triplet, double, stop or random")
    bars = _bars(pattern)
    total, rng = math.lcm(len(bars), every), _rng(seed, "fill")
    out = bars * (total // len(bars))
    for i in range(every - 1, total, every):
        bar = _finer(out[i], 32) if kind == "fast" and len(out[i]) == STEPS else out[i]
        if kind == "triplet":
            bar = _triplets(bar, beats)
        n = beats * len(bar) // 4
        head, tail = bar[:-n], bar[-n:]
        if kind in ("roll", "fast", "triplet"):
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


def drop_hits(clip: str | dict, count: int = 1, seed: int = 0, at: list | None = None) -> str | dict:
    """Takes hits out of a pattern or a clip of hits: those at ``at`` ([[bar, step], ...], both from 1), else ``count`` of them
    chosen by seed. The chosen ones never include the very first step, so the one stays."""
    if isinstance(clip, str):
        bars = [list(b) for b in _bars(clip)]
        if at is None:
            there = [(b, i) for b, bar in enumerate(bars) for i, c in enumerate(bar) if c != "." and (b or i)]
        gone = [there[k] for k in _rng(seed, "drop").permutation(len(there))[:count]] if at is None else [_place(clip.split("|"), a) for a in at]
        for b, i in gone:
            bars[b][i] = "."
        return "|".join("".join(bar) for bar in bars)
    events = _read(clip, hits_too=True)
    if at is None:
        there = [i for i, e in enumerate(events) if e[0] > 0]
        gone = {there[k] for k in _rng(seed, "drop").permutation(len(there))[:count]}
    else:
        places = [(a[0] - 1) * STEPS + a[1] - 1 for a in at]
        gone = {i for i, e in enumerate(events) if any(abs(e[0] - p) < 0.05 for p in places)}
    return _write(clip, [e for i, e in enumerate(events) if i not in gone], clip["bars"])


def ghost_notes(pattern: str, count: int = 2, seed: int = 0) -> str:
    """Adds ``count`` very soft hits (g) to every bar where nothing plays, on the in-between places first: what makes a
    snare or hat line move without sounding busier."""
    rng, out = _rng(seed, "ghost"), []
    for bar in _bars(pattern):
        free = [[i for i in range(first, len(bar), 2) if bar[i] == "."] for first in (1, 0)]
        pick = [int(i) for part in free for i in rng.permutation(part)][:count]
        out.append("".join("g" if i in pick else c for i, c in enumerate(bar)))
    return "|".join(out)


def ratchet(clip: dict | str, at: list, repeats: int = 3, over: float | None = None, climb: float = 0) -> dict:
    """Quick repeats on chosen hits or notes, growing louder: ``repeats`` of them at any speed. ``at``: [[bar, step], ...],
    both from 1. ``over``: how many sixteenths they fill (a note: its own length; a hit: 1). ``climb``: semitones the last
    one lies over the first. A clip comes back as it came; a pattern comes back as a clip of hits."""
    if repeats < 2 or (over is not None and over <= 0):
        raise ValueError("repeats is 2 or more, over is more than 0")
    if isinstance(clip, str):
        clip = {"bars": len(_bars(clip)), "hits": [[b + 1, s + 1, v] for b, s, v in pattern_hits(clip)]}
    events = _read(clip, hits_too=True)
    for a in at:
        where = (a[0] - 1) * STEPS + a[1] - 1
        there = [e for e in events if abs(e[0] - where) < 0.05]
        if not there:
            raise ValueError(f"nothing at bar {a[0]}, step {a[1]}")
        for e in there:
            events.remove(e)
            start, length, pitch, v = e
            each = (over or length or 1) / repeats
            events += [[start + k * each, each, pitch + climb * k / (repeats - 1), v * (0.7 + 0.3 * k / (repeats - 1))]
                       for k in range(repeats)]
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


def roll(beats: int = 4, per_beat: int | list = 4, bars: int = 1, climb: float = 0, level: tuple = (0.4, 1.0)) -> dict:
    """A drum roll over the last ``beats`` beats of a clip of ``bars`` bars, as a clip of hits. ``per_beat``: hits in a beat
    (2 eighths, 4 sixteenths, 6 triplets, 8 thirty-seconds), or a list with one number a beat to speed up ([4, 4, 6, 8]).
    ``climb``: semitones the last hit lies over the first. ``level``: velocity of the first and the last."""
    speeds = [per_beat] * beats if isinstance(per_beat, int) else list(per_beat)
    if not (1 <= beats <= bars * 4 and len(speeds) == beats and all(1 <= n <= 16 for n in speeds)):
        raise ValueError("beats fit in the bars, per_beat is 1 to 16, one number or one a beat")
    start = bars * STEPS - beats * 4
    places = [start + b * 4 + k * 4 / n for b, n in enumerate(speeds) for k in range(n)]
    last = max(len(places) - 1, 1)
    events = [[at, 0, climb * k / last, level[0] + (level[1] - level[0]) * k / last] for k, at in enumerate(places)]
    return _write({"hits": []}, events, bars)


def flam(clip: dict | str, at: list, gap: float = 0.3, softer: float = 0.5) -> dict:
    """A grace hit ``gap`` sixteenths before each chosen hit, ``softer`` times as loud: a flam, or with a gap of 1 a pick-up.
    ``at``: [[bar, step], ...], both from 1. A clip of hits comes back (a pattern too); before the very first step it wraps
    to the end of the clip, which repeats."""
    if isinstance(clip, str):
        clip = {"bars": len(_bars(clip)), "hits": [[b + 1, s + 1, v] for b, s, v in pattern_hits(clip)]}
    events = _read(clip, hits_too=True)
    for a in at:
        there = [e for e in events if abs(e[0] - ((a[0] - 1) * STEPS + a[1] - 1)) < 0.05]
        if not there:
            raise ValueError(f"nothing at bar {a[0]}, step {a[1]}")
        events += [[(e[0] - gap) % (clip["bars"] * STEPS), 0, e[2], e[3] * softer] for e in there]
    return _write(clip, events, clip["bars"])


def open_hats(pattern: str, open_at: list) -> str:
    """A hat line for the sound "hat.groove" (one track): the sixteenths ``open_at`` (1 to 16, in every bar) become the open
    hat (X), every other hit stays closed, and each stroke shuts the one before."""
    bars = [list(b) for b in _bars(pattern)]
    for bar in bars:
        bar[:] = [c.replace("X", "x") for c in bar]
    for b in range(len(bars)):
        for step in open_at:
            bars[b][_place(pattern.split("|"), [b + 1, step])[1]] = "X"
    return "|".join("".join(bar) for bar in bars)


def hat_tracks(pattern: str, open_at: list, from_bar: float, to_bar: float, closed: str = "hat.closed", opened: str = "hat.open") -> list[dict]:
    """A hat line as two tracks in one choke group, ready for the score's "tracks": the open hat takes the sixteenths
    ``open_at`` (1 to 16, in every bar) and the next closed hit cuts it, as on a real hi-hat. Use it when the two should be
    different sounds or have their own level; else open_hats."""
    shut = [list(b) for b in _bars(pattern)]
    ring = [["."] * len(b) for b in shut]
    for b in range(len(shut)):
        for step in open_at:
            i = _place(pattern.split("|"), [b + 1, step])[1]
            ring[b][i], shut[b][i] = shut[b][i] if shut[b][i] != "." else "x", "."
    return [{"name": name, "sound": sound, "choke": "hat", "play": [{"pattern": "|".join("".join(b) for b in bars), "from": from_bar, "to": to_bar}]}
            for name, sound, bars in (("hat closed", closed, shut), ("hat open", opened, ring))]


def half_time(clip: dict | str) -> dict | str:
    """A clip or a pattern at half the speed: twice as long, pitches unchanged. The play's "from" and "to" stay, so it now
    gets half as far through itself in the same bars."""
    if isinstance(clip, str):
        spread = [("".join(c + "." for c in bar), len(bar)) for bar in _bars(clip)]
        return "|".join(_simplest(part) for both, n in spread for part in (both[:n], both[n:]))
    return _write(clip, [[at * 2, length * 2, p, v] for at, length, p, v in _read(clip, hits_too=True)], clip["bars"] * 2)


def double_time(clip: dict | str) -> dict | str:
    """A clip or a pattern at twice the speed, written twice when it would not fill whole bars. A pattern keeps every hit,
    going to thirty-seconds where it must; only a bar already that fine loses the softer of two neighbours."""
    if isinstance(clip, str):
        bars = _bars(clip)
        bars = bars * 2 if len(bars) % 2 else bars
        out = []
        for a, b in zip(bars[::2], bars[1::2]):
            places = math.lcm(len(a), len(b))
            both = _finer(a, places) + _finer(b, places) if places in BAR_OF else ""
            if not both:
                raise ValueError("bars of sixteenths and of triplets cannot share one bar: double them apart")
            if len(both) not in BAR_OF:
                both = "".join(_harder(both[i], both[i + 1]) for i in range(0, len(both), 2))
            out.append(_simplest(both))
        return "|".join(out)
    events = [[at / 2, length / 2, p, v] for at, length, p, v in _read(clip, hits_too=True)]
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
    if not words:
        raise ValueError("no words were read for this song: where the voice sings is not known from them; give the voice's "
                         "phrases, [[from, to], ...] in song bars, in their place")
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
    """Keeps a part to the holes in the singing (call and answer). ``play``: a play of notes, hits or a pattern with "from"
    and "to"; ``sung``: phrases in remix bars. What would start while the voice sings, or within ``gap`` beats of it, is
    left out, and a held note stops before the next phrase. The result is written out over the whole span. Meant for hooks,
    stabs and extra percussion: on three songs the voice sounded in 62 to 85 % of the bars, so a bass or a kick put through
    this is mostly gone."""
    start, stop = play["from"], play["to"]
    busy = _merged([[a - gap / 4, b + gap / 4] for a, b in sung], 0)

    def taken(at):
        return any((a - start) * STEPS - 1e-6 <= at < (b - start) * STEPS - 1e-6 for a, b in busy)

    bars = math.ceil(stop - start)
    if "pattern" in play:
        once, span, out = _bars(play["pattern"]), (stop - start) * STEPS, []
        for k in range(bars):
            bar = once[k % len(once)]
            at = [k * STEPS + i * STEPS / len(bar) for i in range(len(bar))]
            out.append("".join("." if a >= span - 1e-6 or taken(a) else c for a, c in zip(at, bar)))
        return {**play, "pattern": "|".join(out)}
    events = []
    for at, length, pitch, velocity in _unroll(play, hits_too=True)[0]:
        if taken(at):
            continue
        if "notes" in play:
            length = min([length] + [(a - start) * STEPS - at for a, _ in busy if (a - start) * STEPS > at])
            if length < 0.1:
                continue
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


SHOWN_CHARS = 5750          # under what the agent shows of one tool (agent.TOOL_CHARS), its heading counted


def build_up(from_bar: float, bars: int = 8, style: str = "club", key: str = "A minor", kind: str | None = None,
             voice_bar: float | None = None, tune: str | None = None, chords: list | None = None, not_like: list | None = None,
             seed: int = 0, voice_line: list | None = None, music_bar: float | None = None, piece: int = 1, lows: str | None = None, reason: str | None = None, beat: list | None = None) -> dict:
    """A whole build-up of 4, 8 or 16 bars into a drop at from_bar + bars, to add to your score (its tracks, fx and chops).
    End your own kick, clap, hats and bass at from_bar. beat: those drum tracks as your score has them (sound, level, values,
    swing, pattern or play): the build carries them on, the kick's lows leaving step by step, then a hole, and rolls on your
    clap; without it the style's kit plays a plain beat. It writes no bass (released remixes take it out before the drop):
    write the answer's "section_why" into the build section's "why". A club build writes its last beat silent (fx "silence"):
    name your voice track in that silence's "but" if the singer carries into the drop.
    kind: snare, hand_drums, toms, chord_pulse, swell, riff (needs tune "hook" or "riff"), tease, and loop or held_word,
    which need the singer's line: voice_line [from, to] in song bars (take one the loops tool offers), or voice_bar. The line
    comes back every 2 bars, then 1, a half, a quarter, opening and wetter toward the hole. widen_then_alone (needs the line too)
    has no beat: the music widens, then closes for a last bar where the line stands alone; chosen for a second build when
    not_like is a driving one. music_bar: the song bar from which its own "music" part runs under the build (give it where the
    song has one). lows: how the low end goes: "early" (out for the whole build, the usual), "late" (the last two bars, for a
    short or a second build) or "stays" (needs a reason). reason: why this shape or length; a build under 8 bars needs one too.
    A long build comes in pieces: where the answer says "of": 2, ask again with piece=2, and add the plays of a
    track named as one you already have to that track. chords: the SONG's own chords at those bars, [[remix bar, name]] from the chords tool, never new ones; without
    them and without music_bar a build writes no chord, and chord_pulse and swell are not to be had. Left out, a kind is chosen. For the second build of a remix give not_like, the
    first one's "ingredients". Start your drop at "drop_at", louder than the build."""
    from . import buildups      # deferred: it is written with the tools here

    if bars < 8 and style == "club":
        raise ValueError("a club build is 8 bars or more (the owner): ask for 8, and free the bars for it in your form")
    if bars < 8 and not (reason or "").strip():
        raise ValueError("a build under 8 bars needs a reason: give reason=\"why this one is short\", or ask for 8")
    if lows == "stays" and not (reason or "").strip():
        raise ValueError("released remixes take the bass out before every drop: give reason=\"why it stays here\"")
    made = buildups.build(kind, from_bar, bars, style, key, seed, voice_bar, tune, chords, not_like, voice_line, music_bar, lows,
                          beat)
    if reason:
        made["why"] = reason.strip()[:200]
    pieces = _pieces(made)
    if not 1 <= piece <= len(pieces):
        raise ValueError(f"this build comes in {len(pieces)} piece(s): piece is 1 to {len(pieces)}")
    if len(pieces) == 1:
        return made
    head = {k: v for k, v in made.items() if k != "tracks"} if piece == 1 else {}
    return {"piece": piece, "of": len(pieces), **head, "tracks": pieces[piece - 1]}


def _pieces(made: dict) -> list[list[dict]]:
    """A build's tracks cut to what the agent shows of one answer. A track carried over comes as its name and more plays."""
    size = lambda x: len(json.dumps(x, ensure_ascii=False)) + 2
    pieces, room = [[]], SHOWN_CHARS - size({k: v for k, v in made.items() if k != "tracks"}) - 40
    for track in made["tracks"]:
        bare, chunk = {k: v for k, v in track.items() if k != "play"}, None
        for play in track["play"]:
            cost = size(play) + (size({**bare, "play": []}) if chunk is None else 0)
            if cost > room and pieces[-1]:
                chunk = None if chunk is None else {"name": track["name"], "play": []}
                pieces.append([] if chunk is None else [chunk])
                room = SHOWN_CHARS - 80
                cost = size(play) + (size({**bare, "play": []}) if chunk is None else size(chunk))
            if chunk is None:
                chunk = {**bare, "play": []}
                pieces[-1].append(chunk)
            chunk["play"].append(play)
            room -= cost
    return pieces


def section_turns(sections: list, sung: list | None = None, style: str = "club", seed: int = 0,
                  voice_tracks: list | None = None) -> dict:
    """A small turn for every border between two of your sections (the build into a drop keeps its build): a fill, a falling
    sweep, a reverse hit, an echo on the last word or one beat left empty, never the same twice in a row and never over a sung
    word. sections: your score's list. sung: where the voice is heard, in remix bars (the sung tool's answer). Add its tracks
    and fx to your score, and its voice_fx to the "fx" of your voice track; voice_tracks: the names an empty beat leaves on.
    bass_out: bars where the bass leaves for one bar (every 32 bars of long singing, and half way through a long drop, where
    the voice loops' "turn" line belongs): put bass_highpass into the "highpass" moves of your bass and kick tracks."""
    from . import turns

    return turns.turns(sections, sung, style, seed, voice_tracks)


def drum_groove(style: str, from_bar: float, to_bar: float, bars: int = 2, busy: float = 0.5, different: float = 0.3,
                melody: list | dict | None = None, voice: list | dict | None = None, seed: int = 0) -> list:
    """Hats, open hat and percussion as a real drummer played them, as score tracks ready for "tracks". busy 0 to 1 (how many
    hits), different 0 to 1 (how unlike the style's usual). Give melody and voice ([[bar, step], ...] or the notes clip of a
    tune) and it takes the groove that hits with the tune and leaves the singer room. Another seed, another of the family.
    Kick and clap are yours, from the style."""
    from . import groove_maker      # deferred: it builds on the tools here

    return groove_maker.groove(style, from_bar, to_bar, bars, busy, different, melody, voice, seed)


def drum_feel(clip: str | dict, role: str, style: str, bpm: float, amount: float = 1.0, seed: int = 0) -> dict:
    """Your own pattern or clip of hits with a real drummer's timing and accents, as a clip of hits. role: kick, snare, clap,
    hats, shaker, open or perc (the kick and clap move little). amount 0 to 1. Not for a figure already timed by hand."""
    from . import groove_maker

    return groove_maker.played(clip, role, style, bpm, amount, seed)


def drum_fill(style: str, bar: float, beats: int = 1, energy: float = 0.7, seed: int = 0) -> list:
    """The end of a fill a drummer played, as score tracks for the one bar ``bar``: its last ``beats`` beats, growing into the
    next downbeat, to lead into a new section. energy 0 to 1: sparse to dense."""
    from . import groove_maker

    return groove_maker.drum_fill(style, bar, beats, energy, seed)


def cross_rhythm(pulses: int, beats: float = 4, bars: int = 1) -> dict:
    """A cross-rhythm as a clip of hits: pulses evenly over beats beats, round and round: (3) is three against four, (5) five
    against four, (1, beats=0.75, bars=3) a hit every three sixteenths walking across the beat. For hats and percussion."""
    from . import groove_maker

    return groove_maker.poly(pulses, beats, bars)


TOOLS = {f.__name__: f for f in (voice_chord, chords_clip, bass_follow, arpeggio, strum, humanise, fill, drop_hits, ghost_notes,
                                 ratchet, roll, flam, open_hats, hat_tracks, euclid, half_time, double_time, transpose, snap, sung, gaps, answer, clashes, build_up, section_turns, drum_groove, drum_feel,
                                 drum_fill, cross_rhythm)}


def manual() -> str:
    """The tools as the producer reads them."""
    rows = []
    for tool, f in TOOLS.items():
        args = ", ".join(p.name if p.default is p.empty else f"{p.name}={p.default!r}" for p in inspect.signature(f).parameters.values())
        rows.append(f"- {tool}({args}): {' '.join(f.__doc__.split())}")
    return ("THE WRITING TOOLS\nA clip is a play of notes (\"notes\", \"bars\") or of hits (\"hits\", \"bars\"), a pattern is a drum's "
            "string, chords are the score's list.\n"
            f"Scales for \"key\": a tonic and one of {', '.join(SCALES)}.\n" + "\n".join(rows))
