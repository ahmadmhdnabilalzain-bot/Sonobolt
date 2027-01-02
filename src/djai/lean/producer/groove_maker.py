"""The groove maker (DJAI-683): beats with the feel of played drums, made from recorded drummers' bars.

**Where the feel comes from.** ``groove_gmd.json`` holds bars cut out of the Groove MIDI Dataset (Google Magenta, CC BY 4.0;
drummers on an electronic kit to a click): each hit's role, its place in sixteenths and its loudness against that drummer's
usual for the role. Numbers only, no audio. ``python -m djai.lean.producer.groove_maker build ZIP`` makes it from the
dataset's "midionly" download, which is not kept in the repository.

**What it does.** ``played`` lays a real bar's timing and accents over a written pattern. ``groove`` draws hat, open hat and
percussion lines out of real bars, with a knob for how busy and one for how unlike the usual, and picks the one that leaves
the singer room and hits with the melody. ``drum_fill`` takes the end of a played fill. ``poly`` writes a cross-rhythm. The
kick and the clap stay the style's: ``groove`` never writes them, and ``played`` moves a kick by a quarter of what the
drummer did.

Limits: the drummers played funk, rock, Latin, Afrobeat, hip-hop and pop on one e-kit; none of it is club, house or Gulf
music as such, and which of their styles stands for which of ours (``FAMILIES``) is our judgement. A drummer's habits at a
sixteenth carry over; their sound does not. Nobody has heard a beat made here.
"""
from __future__ import annotations

import io
import json
import math
import re
import zipfile
from functools import lru_cache
from pathlib import Path
from statistics import median

import numpy as np

from .drum_kits import levels      # the level to write with each style's kit
from .score import hits as pattern_hits

DATA = Path(__file__).with_name("groove_gmd.json")
CREDIT = "played feel and lines from the Groove MIDI Dataset (Google Magenta, CC BY 4.0), cut into bars and reduced to numbers"
# our style -> the drummers' styles that stand for it (our judgement; the dataset has no club, house, amapiano or Gulf)
FAMILIES = {"club": ("dance", "pop", "funk"), "house": ("dance", "funk", "soul"), "afro_house": ("afrobeat", "highlife", "afrocuban"),
            "amapiano": ("hiphop", "afrobeat"), "reggaeton": ("latin", "reggae"), "khaleeji": ("afrocuban", "latin")}


def _bar(**lines) -> dict:
    """A written bar: ``hh``, ``oh``, ``perc``, ``tom``, ``snare`` as ``{sixteenth: loudness % of that line's usual}``."""
    codes = {"hh": "H", "oh": "O", "perc": "R", "tom": "T", "snare": "S"}
    return {"b": 126, "h": sorted([[codes[k], p, v] for k, places in lines.items() for p, v in places.items()], key=lambda h: (h[1], h[0]))}


def _at_(places, loud=100) -> dict:
    return dict.fromkeys(places, loud)


# A style no drummer in the library played has rows of its own, written here, straight and sparse. Future rave: the released
# example's drop carries kick and backbeat, the kick's own top, and no running hats (the lead's reading, S5 of the style);
# its second drop is brighter (S0); a published breakdown adds drums in a drop's second half (S3). Our own writing from those.
_QUARTERS, _OFF = (0, 4, 8, 12), (2, 6, 10, 14)
OWN = {"future_rave": {
    "beats": [
        _bar(hh=_at_(_QUARTERS, 70)),
        _bar(hh=_at_(_QUARTERS, 60), oh=_at_(_OFF)),
        _bar(hh={p: 100 if p % 4 == 0 else 60 for p in range(0, 16, 2)}),
        _bar(hh=_at_(_OFF, 85)),
        _bar(hh={**_at_(_QUARTERS, 80), 14: 55, 15: 70}),
        _bar(hh={p: 90 if p % 4 == 0 else 55 for p in range(0, 16, 2)}, oh={14: 90}),
        _bar(hh=_at_(_OFF, 80), perc={3: 70, 15: 60}),
        _bar(hh=_at_(_QUARTERS, 65), oh=_at_(_OFF, 85), perc={3: 70, 9: 55, 15: 65}),
        _bar(hh={**_at_(_QUARTERS, 85), **_at_(_OFF, 60), 7: 45, 15: 55}, perc={9: 60}),
    ],
    "fills": [
        _bar(tom={12: 70, 13: 80, 14: 90, 15: 100}),
        _bar(snare={p: 40 + 5 * (p - 8) for p in range(8, 16)}),
        _bar(snare={12: 60, 13: 70, 14: 85, 15: 100}),
        _bar(tom={10: 70, 12: 85, 14: 100}, snare={15: 90}),
        _bar(oh={14: 100}, tom={12: 80}, snare={15: 70}),
        _bar(snare={8: 60, 10: 70, 12: 80, 14: 90, 15: 100}),
    ],
}}
KITS = {"afro_house": "afro", "future_rave": "club"}     # a style whose kit goes by another name, or that has none of its own
# the dataset's notes (a Roland TD-11) -> K kick, S snare, R rim, H closed hat, P pedal, O open hat, D ride, C crash, T tom
PITCHES = {36: "K", 38: "S", 40: "S", 37: "R", 42: "H", 22: "H", 44: "P", 46: "O", 26: "O", 51: "D", 53: "D", 59: "D",
           49: "C", 52: "C", 55: "C", 57: "C", 43: "T", 45: "T", 47: "T", 48: "T", 50: "T", 58: "T"}
ROLES = {"kick": "K", "snare": "SR", "clap": "SR", "hats": "HD", "shaker": "HP", "open": "O", "perc": "RT"}
# how much of a drummer's timing and of their loudness each role takes: the kick holds the grid for the singer and the DJ
TIMING = {"kick": 0.25, "snare": 0.5, "clap": 0.5, "hats": 1.0, "shaker": 1.0, "open": 1.0, "perc": 1.0}
ACCENT = {"kick": 0.3, "snare": 0.6, "clap": 0.6, "hats": 1.0, "shaker": 1.0, "open": 1.0, "perc": 1.0}
STEPS, NEAR, GHOST = 16, 0.25, 45               # a hit within NEAR sixteenths of one is on it; a snare under GHOST % is a ghost


# ---- the library ---------------------------------------------------------------------------------------------------------

@lru_cache(maxsize=1)
def _data() -> dict:
    return json.loads(DATA.read_text(encoding="utf-8"))


def _style(style: str) -> tuple:
    if style not in FAMILIES:
        raise ValueError(f"style is one of {', '.join([*FAMILIES, *OWN])}, not {style!r}")
    return FAMILIES[style]


def bars_of(style: str, fills: bool = False) -> list[dict]:
    """The played bars behind a style: ``{"b": the drummer's tempo, "h": [[role, place from 0, loudness %], ...]}``; a
    style in ``OWN`` has written ones."""
    if style in OWN:
        return OWN[style]["fills" if fills else "beats"]
    kind = _data()["fills" if fills else "beats"]
    return [bar for family in _style(style) for bar in kind.get(family, [])]


def _at(bar: dict, codes: str) -> dict[int, tuple[float, int]]:
    """``{sixteenth: (how far off it, loudness %)}`` of a bar's hits of these roles, the loudest where two share one."""
    out: dict[int, tuple[float, int]] = {}
    for code, place, rel in bar["h"]:
        if code in codes:
            k = int(round(place))
            if 0 <= k < STEPS and (k not in out or rel > out[k][1]):
                out[k] = (place - k, rel)
    return out


@lru_cache(maxsize=64)
def _typical(style: str, codes: str) -> tuple:
    """For each sixteenth: ``(middle distance off it, middle loudness %, share of bars that play it)``."""
    every = [_at(bar, codes) for bar in bars_of(style)]
    every = [x for x in every if x]
    out = []
    for k in range(STEPS):
        got = [x[k] for x in every if k in x]
        out.append((median(d for d, _ in got), median(v for _, v in got), len(got) / len(every)) if got else (0.0, 100, 0.0))
    return tuple(out)


# ---- played feel ---------------------------------------------------------------------------------------------------------

def _written(clip: str | dict) -> tuple[list[list[float]], int]:
    """``([[place in sixteenths, semitones, velocity]], bars)`` of a pattern or a clip of hits."""
    if isinstance(clip, str):
        return [[b * STEPS + s, 0, v] for b, s, v in pattern_hits(clip)], len(clip.split("|"))
    if "hits" not in clip or "bars" not in clip:
        raise ValueError("a pattern, or a clip with \"hits\" and \"bars\"")
    return [[(h[0] - 1) * STEPS + h[1] - 1, h[3] if len(h) > 3 else 0, h[2]] for h in clip["hits"]], clip["bars"]


def _clip(events: list, bars: int) -> dict:
    rows = []
    for place, semitones, velocity in sorted(events):
        place = min(max(float(place), 0.0), bars * STEPS - 0.01)
        bar = int(place // STEPS)
        step = min(round(place - bar * STEPS + 1, 3), 16.99)
        row = [bar + 1, int(step) if step == int(step) else step, round(min(max(float(velocity), 0.05), 1.0), 3)]
        rows.append(row + ([semitones] if semitones else []))
    return {"bars": bars, "hits": rows}


def played(clip: str | dict, role: str, style: str, bpm: float, amount: float = 1.0, seed: int = 0) -> dict:
    """A pattern (or clip of hits) with the timing and accents of a real drummer's bar laid over it, as a clip of hits. role:
    kick, snare, clap, hats, shaker, open or perc; the kick and clap move little. amount 0 to 1: how much of the drummer
    (0: as written). Hits between sixteenths (rolls) keep their place. Do not lay it over a figure already timed by hand."""
    if role not in ROLES or not 0 <= amount <= 1:
        raise ValueError(f"role is one of {', '.join(ROLES)}, amount 0 to 1")
    events, bars = _written(clip)
    codes, typical = ROLES[role], _typical(style, ROLES[role])
    rng = np.random.default_rng([seed & 0xFFFFFFFF, *map(ord, role + style)])
    pool = [(bar, _at(bar, codes)) for bar in bars_of(style)]
    near = [x for x in pool if abs(x[0]["b"] - bpm) <= 25]
    pool = near if len(near) >= 24 else pool
    out = []
    for b in range(bars):
        here = [e for e in events if int(e[0] // STEPS) == b]
        if not here:
            continue
        steps = {int(round(e[0])) % STEPS for e in here}
        order = rng.permutation(len(pool))                  # among bars that play as many of our steps, by seed
        best = sorted(order, key=lambda i: -len(steps & set(pool[i][1])))[:24]
        donor = pool[int(best[rng.integers(len(best))])][1]
        for place, semitones, velocity in here:
            k = int(round(place))
            off, rel = donor.get(k % STEPS) or typical[k % STEPS][:2]
            if abs(place - k) <= NEAR:
                place += amount * TIMING[role] * off
            out.append([place, semitones, velocity * (1 + amount * ACCENT[role] * (rel / 100 - 1))])
    return {**_clip(out, bars), "why": CREDIT}


# ---- grooves -------------------------------------------------------------------------------------------------------------

# line -> (roles taken from the donor bar, loudest written velocity, kit sound, extra track fields)
LINES = {"hats": ("HD", 0.75, "hat", {"pan": 0.15, "choke": "groove hats"}), "open": ("O", 0.7, "openhat", {"pan": 0.15, "choke": "groove hats"}),
         "perc": ("RT", 0.6, "perc", {"pan": -0.25}), "ghosts": ("S", 0.8, "perc", {"pan": -0.1})}
UNDER = {"ghosts": 6}        # dB under the kit piece's suggested level



def _places(bar: dict, line: str) -> list[tuple[float, float]]:
    """``(place, velocity)`` of one line of a donor bar, with the drummer's timing."""
    codes, top = LINES[line][:2]
    return [(place, min(rel / 100, 1.3) / 1.3 * top) for code, place, rel in bar["h"]
            if code in codes and (line != "ghosts" or rel < GHOST)]


def _weights(steps: list | dict | None) -> np.ndarray:
    """How much happens on each sixteenth of a bar: from [[bar, step], ...] or a clip of notes, 0 to 1."""
    rows = steps.get("notes", []) if isinstance(steps, dict) else steps or []
    out = np.zeros(STEPS)
    for row in rows:
        out[int(round(row[1] - 1)) % STEPS] += 1
    return out / out.max() if out.any() else out


def _score(hits: list[tuple[float, float]], melody: np.ndarray, voice: np.ndarray) -> float:
    """How well hits sit with a tune and a singer: loud ones on the melody's steps, quiet while the voice is busy."""
    if not hits:
        return 0.0
    weight = sum(v for _, v in hits)
    on = sum(v * (melody[int(round(p)) % STEPS] - 0.6 * voice[int(round(p)) % STEPS]) for p, v in hits) / weight
    loud = {int(round(p)) % STEPS for p, v in hits if v >= 0.5 * max(v for _, v in hits)}
    wanted = [k for k in range(STEPS) if melody[k] > 0]
    return on + (0.3 * sum(k in loud for k in wanted) / len(wanted) if wanted else 0.0)


def fit(tracks: list[dict], melody: list | dict, voice: list | dict | None = None) -> float:
    """How well a groove's tracks sit with a melody and a singer, higher is better: its loud hits on the melody's steps and few
    while the voice is busy. melody, voice: [[bar, step], ...] or a clip of notes. A number to compare grooves by, no more."""
    hits = [((h[0] - 1) * STEPS + h[1] - 1, h[2]) for t in tracks for p in t["play"] for h in p["hits"]]
    return round(float(_score(hits, _weights(melody), _weights(voice))), 4)


# What a released remix's hats do, read on split drum stems (the lead's reading, 2 January 2027): club the same beat on
# every beat (after a beat .93), Afro house the same bar every bar (after a bar .80, after a beat .13), practically on the
# grid (0.6 to 4 ms), the "and" of the beat as strong as the beat, the sixteenths beside it weaker.
PHRASE = 4                                      # bars of a clip: its end is the drummer's own
OWN_CELLS = ("amapiano", "reggaeton")           # the log drum's and the dembow's bar: left as drummed
BAR_CELL = ("afro_house",)                      # all sixteenths spoken: the cell is a bar, not a beat
OFF_MOST = 0.03                                 # sixteenths off the grid, about 3.5 ms at 124 BPM
AND_AT = 0.7                                    # the open hat on every "and": the line's loudest
BESIDE_AT = {"beat": 0.3, "bar": 0.45}          # the most an "e" or an "a" is written at
OPEN_UNDER = 3                                  # dB under the kit's open hat: at its own level the "and" read over the beat
BAR_HATS_UP = 4                                 # dB over the kit's hat for a bar cell: its "e" and "a" read a third of the
                                                # beat at the kit's level, a release's three quarters


def _tight(place: float) -> float:
    k = math.floor(place + 0.5)
    return k + min(max(place - k, -OFF_MOST), OFF_MOST)


def _cell(events: list[tuple[float, float]], beats: int) -> list[tuple[float, float]]:
    """A drummer's line made one beat, ``(place in the beat in sixteenths, strength)``: the sixteenths that at least half
    of its ``beats`` play (none does: the one played in most), each at its middle place off the grid and middle strength."""
    at: dict[int, dict[int, tuple[float, float]]] = {}
    for place, velocity in events:
        k = math.floor(place + 0.5)
        at.setdefault(k % 4, {})[k // 4 % beats] = (place - k, velocity)
    keep = {q: x for q, x in at.items() if 2 * len(x) >= beats} or dict(sorted(at.items(), key=lambda x: -len(x[1]))[:1])
    return [(q + median(d for d, _ in x.values()), median(v for _, v in x.values())) for q, x in sorted(keep.items())]


def _hats(events: list[tuple[float, float]], bars: int, bar_cell: bool) -> list[tuple[float, float]]:
    """A drummer's ``bars`` of hats as a phrase of ``PHRASE`` bars: the same beat throughout (``bar_cell``: his first bar,
    every bar), nothing on the "and" (the open hat's), the "e" and "a" weaker, his own last beat at the end."""
    most = BESIDE_AT["bar" if bar_cell else "beat"]
    events = [(_tight(p), v) for p, v in events]
    own = [(p - (bars - 1) * STEPS, v) for p, v in events if 0 <= p - (bars * STEPS - 4.5) < 4]
    cell = _cell(events, 4 * bars)
    beside = [v for p, v in cell if math.floor(p + 0.5) % 2]
    cell = [(p, median(beside) if math.floor(p + 0.5) % 2 else v) for p, v in cell]        # "e" and "a" alike
    if bar_cell:            # every sixteenth is spoken: an "e" or "a" he played too seldom stands where it belongs
        there = {math.floor(p + 0.5) for p, _ in cell}
        cell = sorted(cell + [(float(q), median(beside) if beside else most) for q in (1, 3) if q not in there])
    his = {math.floor(p + 0.5): v for p, v in events if -0.5 <= p < STEPS - 0.5} if bar_cell else {}
    bar = []    # the beat's places on every beat; in a bar cell the weaker hits lean half way to what he played there
    for k in range(4):
        for p, v in cell:
            at = 4 * k + math.floor(p + 0.5)
            bar.append((4 * k + p, (v + his.get(at, v)) / 2 if at % 2 else v))
    out = [(b * STEPS + p, v) for b in range(PHRASE) for p, v in bar]
    last = PHRASE * STEPS - 4.5
    out = [x for x in out if x[0] < last] + [((PHRASE - 1) * STEPS + p, v) for p, v in own]
    return [(p % (PHRASE * STEPS), min(v, most) if math.floor(p + 0.5) % 2 else v)
            for p, v in out if math.floor(p + 0.5) % 4 != 2]


def _phrase(lines: dict[str, list], style: str, bars: int) -> tuple[dict[str, list], int]:
    """The drummer's ``bars`` as the lines of a groove and the bars they run: hats one cell, an open hat on every "and",
    percussion and ghosts his own bars over again, a quieter layer; all practically on the grid."""
    if style in OWN_CELLS:
        return lines, bars
    length = max(PHRASE, bars)
    out = {line: [((r * bars * STEPS + _tight(p)) % (length * STEPS), v) for r in range(-(-length // bars)) for p, v in events
                  if r * bars * STEPS + p < length * STEPS - 0.5] for line, events in lines.items() if line in ("perc", "ghosts")}
    if lines.get("hats"):
        out["hats"] = _hats(lines["hats"], bars, style in BAR_CELL)
    out["open"] = [(k + 2.0, AND_AT) for k in range(0, PHRASE * STEPS, 4)]
    return out, PHRASE


def _tracks(lines: dict[str, list], style: str, bars: int, from_bar: float, to_bar: float, name: str) -> list[dict]:
    kit = KITS.get(style, style)
    return [{"name": f"{name} {line}", "sound": f"kit.{kit}_{LINES[line][2]}", "why": CREDIT, **LINES[line][3],
             "level": levels(kit)[LINES[line][2]] - UNDER.get(line, 0),
             "play": [{**_clip([[p, 0, v] for p, v in events], bars), "from": from_bar, "to": to_bar}]}
            for line, events in lines.items() if events]


def groove(style: str, from_bar: float, to_bar: float, bars: int = 2, busy: float = 0.5, different: float = 0.3,
           melody: list | dict | None = None, voice: list | dict | None = None, seed: int = 0) -> list[dict]:
    """Hats, open hat and percussion of a style from bars a drummer played, as score tracks from from_bar to to_bar. Club,
    house and future rave: one beat of hats on every beat; Afro house: one bar of hats in every bar; both with an open hat on
    every "and", practically on the grid, percussion over them in his own bars, the drummer's own end every 4 bars. Amapiano
    and reggaeton: his bars as played, repeating every ``bars`` bars. busy 0 to 1: more sixteenths, and percussion from 0.3
    up. different 0 to 1: how unlike the style's usual hat steps. melody, voice ([[bar, step], ...] or a clip of notes):
    the groove that hits with the tune and leaves the singer room is taken. Another seed, another of the family. Kick and
    clap are not in it: those are the style's own (give them played())."""
    if not (0 <= busy <= 1 and 0 <= different <= 1 and 1 <= bars <= 8):
        raise ValueError("busy and different are 0 to 1, bars 1 to 8")
    usual = {k for k, (_, _, share) in enumerate(_typical(style, "HD")) if share > 0.5}
    want, target = 4 + 12 * busy, 0.6 * different
    found = []
    for i, bar in enumerate(bars_of(style)):
        steps = set(_at(bar, "HD"))
        if len(steps) >= 2:
            far = len(steps ^ usual) / STEPS
            found.append((abs(len(steps) - want) / 8 + abs(far - target), i, bar))
    rng = np.random.default_rng([seed & 0xFFFFFFFF, *map(ord, style)])
    pool = [bar for _, _, bar in sorted(found, key=lambda x: x[:2])[:40]]
    tune, sings = _weights(melody), _weights(voice)
    if melody or voice:
        scored = sorted(range(len(pool)), key=lambda i: -_score(_places(pool[i], "hats"), tune, sings))
        pool = [pool[i] for i in scored[:max(bars + 2, 6)]]
    chosen = [pool[i] for i in rng.permutation(len(pool))[:bars]]
    names = ["hats", "open"] + (["perc", "ghosts"] if busy >= 0.3 else [])
    lines = {line: [((b * STEPS + p) % (bars * STEPS), v) for b in range(bars) for p, v in _places(chosen[b % len(chosen)], line)]
             for line in names}
    lines, length = _phrase({line: events for line, events in lines.items() if events}, style, bars)
    tracks = _tracks({line: lines[line] for line in ("hats", "open", "perc", "ghosts") if lines.get(line)}, style, length,
                     from_bar, to_bar, "groove")
    if style not in OWN_CELLS:
        up = BAR_HATS_UP if style in BAR_CELL else 0
        by = {"open": -OPEN_UNDER, "hats": up}
        tracks = [{**x, "level": x["level"] + by.get(x["name"].rsplit(" ", 1)[-1], 0)} for x in tracks]
    return tracks


def drum_fill(style: str, bar: float, beats: int = 1, energy: float = 0.7, seed: int = 0) -> list[dict]:
    """The end of a fill a drummer played, as score tracks for the one bar ``bar``: its last ``beats`` beats (1 to 4), growing
    into the next downbeat. energy 0 to 1: sparse to dense. Snare strokes play on the style's clap, toms on its percussion."""
    if not (1 <= beats <= 4 and 0 <= energy <= 1):
        raise ValueError("beats is 1 to 4, energy 0 to 1")
    start = STEPS - 4 * beats
    found = []
    for i, donor in enumerate(bars_of(style, fills=True)):
        hits = [(code, place, rel) for code, place, rel in donor["h"] if place >= start - 0.4 and code in "SRTHDO"]
        if hits:
            found.append((len(hits), i, hits))
    found.sort(key=lambda x: x[:2])
    rng = np.random.default_rng([seed & 0xFFFFFFFF, *map(ord, style)])
    mid = int(energy * (len(found) - 1))
    near = found[max(mid - 6, 0):mid + 7]
    hits = near[int(rng.integers(len(near)))][2]
    loudest = max(rel for _, _, rel in hits)
    lines = {"clap": [], "perc": [], "hats": []}
    for code, place, rel in hits:
        grow = 0.65 + 0.35 * min(max((place - start) / (4 * beats), 0), 1)
        lines["clap" if code == "S" else "perc" if code in "RT" else "hats"].append((max(place, start - 0.4), 0.95 * rel / loudest * grow))
    kit = KITS.get(style, style)
    pieces = {"clap": "clap", "perc": "perc", "hats": "hat"}
    return [{"name": f"fill {bar:g} {line}", "sound": f"kit.{kit}_{pieces[line]}", "why": CREDIT, "level": levels(kit)[pieces[line]],
             "play": [{**_clip([[p, 0, v] for p, v in events], 1), "from": bar, "to": bar + 1}]}
            for line, events in lines.items() if events]


def poly(pulses: int, beats: float = 4, bars: int = 1, accent: float = 1.0, soft: float = 0.6) -> dict:
    """A cross-rhythm as a clip of hits: ``pulses`` evenly over ``beats`` beats, round and round for ``bars`` bars, the first
    of each round louder. poly(3) is three against four, poly(5) five against four; poly(1, beats=0.75, bars=3) is a hit
    every three sixteenths that walks across the beat."""
    if not (1 <= pulses <= 32 and 0.25 <= beats <= 16 and 1 <= bars <= 16):
        raise ValueError("pulses 1 to 32, beats 0.25 to 16, bars 1 to 16")
    cycle, out = beats * 4, []
    for k in range(int(np.ceil(bars * STEPS / cycle))):
        out += [[k * cycle + j * cycle / pulses, 0, accent if j == 0 else soft] for j in range(pulses)]
    return _clip([e for e in out if e[0] < bars * STEPS - 1e-6], bars)


# ---- building the library from the dataset --------------------------------------------------------------------------------

def read_midi(data: bytes) -> tuple[int, list[tuple[int, int, int]]]:
    """``(ticks a beat, [(tick, note, velocity)])`` of a standard MIDI file's note-ons."""
    if data[:4] != b"MThd":
        raise ValueError("not a MIDI file")
    tracks, ticks = int.from_bytes(data[10:12], "big"), int.from_bytes(data[12:14], "big")
    at, out = 14, []

    def number():
        nonlocal at
        n = 0
        while True:
            byte = data[at]
            at += 1
            n = n << 7 | byte & 0x7F
            if byte < 0x80:
                return n

    for _ in range(tracks):
        end = at + 8 + int.from_bytes(data[at + 4:at + 8], "big")
        at += 8
        tick, status = 0, 0
        while at < end:
            tick += number()
            if data[at] >= 0x80:
                status = data[at]
                at += 1
            if status == 0xFF:
                at += 1
                length = number()          # (moves ``at``: read it before adding to it)
                at += length
            elif status in (0xF0, 0xF7):
                length = number()
                at += length
            else:
                size = 1 if status >> 4 in (0xC, 0xD) else 2
                if status >> 4 == 9 and data[at + 1]:
                    out.append((tick, data[at], data[at + 1]))
                at += size
        at = end
    return ticks, sorted(out)


def _take_bars(data: bytes) -> list[list]:
    """The bars of one 4/4 take: ``[[role, place, loudness % of this take's usual for the role], ...]`` each."""
    ticks, notes = read_midi(data)
    hits = [(PITCHES[n], tick / (ticks / 4), v) for tick, n, v in notes if n in PITCHES]
    if not hits:
        return []
    anchor = [p - round(p) for c, p, _ in hits if c in "KS"] or [p - round(p) for _, p, _ in hits]
    late = median(anchor)                       # the take's own lateness against the click (the kit's too) is no feel
    usual = {c: median(v for code, _, v in hits if code == c) for c in {code for code, _, _ in hits}}
    bars: dict[int, list] = {}
    for code, place, v in hits:
        place -= late
        bar = int(round(place)) // STEPS
        bars.setdefault(bar, []).append([code, round(place - bar * STEPS, 2), int(round(100 * v / usual[code]))])
    return [sorted(b, key=lambda h: (h[1], h[0])) for _, b in sorted(bars.items()) if len(b) >= 4]


def build(zip_path: str | Path, out: Path = DATA, most: int = 90) -> dict:
    """The library from the dataset's "midionly" zip: up to ``most`` beat bars and half as many fill bars a style, taken
    evenly through every take so that all drummers are in."""
    import hashlib

    raw = Path(zip_path).read_bytes()
    z = zipfile.ZipFile(io.BytesIO(raw))
    wanted = {f for families in FAMILIES.values() for f in families}
    found: dict[tuple[str, str], list] = {}
    for name in sorted(z.namelist()):
        m = re.match(r"\d+_([a-z]+)[^_]*_(\d+)_(beat|fill)_4-4\.mid$", name.rsplit("/", 1)[-1])
        if m and m[1] in wanted:
            found.setdefault((m[3], m[1]), []).extend({"b": int(m[2]), "h": bar} for bar in _take_bars(z.read(name)))
    data = {"source": "Groove MIDI Dataset v1.0.0, midionly (Google Magenta), CC BY 4.0, https://creativecommons.org/licenses/by/4.0/ ; "
                      "Gillick, Roberts, Engel, Eck, Bamman: Learning to Groove with Inverse Sequence Transformations, ICML 2019",
            "changed": "cut into bars; each hit reduced to its role, its place in sixteenths and its loudness against that take's "
                       "usual; the take's own lateness removed; a share of the bars kept",
            "sha256": hashlib.sha256(raw).hexdigest(), "beats": {}, "fills": {}}
    for (kind, family), bars in sorted(found.items()):
        cap = most if kind == "beat" else most // 2
        keep = [bars[int(i)] for i in np.linspace(0, len(bars) - 1, min(cap, len(bars)))]
        data["beats" if kind == "beat" else "fills"][family] = keep
    out.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    _data.cache_clear()
    _typical.cache_clear()
    return data


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] != "build":
        print("python -m djai.lean.producer.groove_maker build GROOVE-MIDIONLY.zip")
        return 2
    data = build(argv[1])
    for kind in ("beats", "fills"):
        print(kind, {f: len(b) for f, b in data[kind].items()})
    print(DATA.stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    import sys

    raise SystemExit(main(sys.argv[1:]))
