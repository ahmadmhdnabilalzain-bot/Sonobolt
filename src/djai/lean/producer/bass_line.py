"""The bass line tool (DJAI-713): the song's own bass, read from its bass part, placed low and written into the score.

A score that says ``"bass_line": true`` (or ``{"shape": {section name: shape}, "loop": [song bar, song bar after],
"gap": bars, "hold": false, "level": false}``) gets two tracks from ``written_out``: **bass line**, a steady sub on the note,
and **bass line top**, the same notes' overtones from 110 Hz up (under notes from C to Eb also **bass line under**, a quiet sine an octave below), for small speakers and the body of the bass (how loud and
how high by style: ``MID_OF``). Both duck under the kick and are back after 0.3 of a beat. The writer owns the level and
the ducking of these two tracks; the kick chooser only reports on them.

**What is read.** One note class a sixteenth of the song: the strongest harmonic series in the bass part, snapped to the
song's scale (a note out of it takes the one before); where the part sounds but no series stands out, the chord's root;
where the part is quiet, a rest.

**What is written.** Every note's lowest partial lies between E1 and Eb2 (41 to 78 Hz; a quarter tone between Eb and E sits
just over, at 80). A remix bar under a take of the singer or the song's instruments plays the bass of those song bars,
transposed as they are (and on for up to two bars after a take ends); a bar without one loops the song's chorus; where that gives next to nothing, the chords' roots.
Equal neighbours of the song's own rhythm are one held note. A note is held to the next stroke or the next beat, so that
the room before the next kick is full; an eighth or less of quiet before a beat is a note let go, not a rest. Only the
styles that want a short bass ("log", "afro" strokes) keep their own lengths ("hold": false keeps all of them so).
**Builds belong to the build tool:** from where a build takes the lows out (its own high-pass, level cut or silence; the
whole of a build section that says nothing) there is no bass until the drop. Without a build, the last bar before a drop is
left empty ("gap": 0 to 4).
**The level is found, not set**, from one measuring render: in every section with a kick the bass is turned until two
readings are at least met, the 100 ms before a kick as near the section's average below 120 Hz as the gate wants
(``devices_room``: 3 dB under in a drop, 4.5 elsewhere) and the low end (``gate.SUB_HZ``) between the kicks 9.5 dB under the whole (the
released reading), so a room already full is never emptied; never raised past the kick's attack floor or 9 dB of peaks over average, and never left more than 10 dB
under the kick; a section without a kick is read whole. Where a move of 4 dB or more was found, the score is rendered once
more and corrected by what the master made of it. The tracks' "why" says what was found. Each style has its rhythm
shapes: a drop takes the style's moving one, the rest hold the song's own rhythm. A section with a kick, drums or the
singer gets a bass unless its "why" says "no bass".

``python -m djai.lean.producer.bass_line measure BOOTH_FOLDER SCORE.json`` renders a score with its bass line and says, for
every section with a kick, how far the low end between the kicks lies under the whole; exit status 1 when one lies more than
12 dB under.
``python -m djai.lean.producer.bass_line blocks [--bpm B] FILE...`` reads finished files as the gate's ``running_bass`` does
and prints every 16 beats with the blows a bar found.
``python -m djai.lean.producer.bass_line drops [--bpm B] [--drop S ...] FILE...`` prints, for each drop of a finished file,
where the low end and the kicks leave before it and how.

Limits: one note a sixteenth, so slides and ornaments are not kept; the octave of the song's bass is not kept (the range
holds each note once); nothing here was judged by ear.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from scipy.signal import butter, resample_poly, sosfilt

from . import buildups, devices_room, gate, kick_choice, render_loud, sound_registry
from . import score as sc
from .tunes import NOTE_NAMES

LOWEST = 28                       # E1, 41.2 Hz: the range holds each note class once, up to Eb2
DOWN = 8                          # the bass is read at an eighth of the rate
WINDOW_S, NFFT = 0.19, 1 << 15
GRID = np.arange(23.0, 55.25, 0.25)          # MIDI notes a fundamental is sought at
HARMONICS = np.array([1.0, 0.8, 0.64, 0.512])
GAP_BARS = 1                      # left without bass before a drop
CARRY_BARS = 2                    # a take's song goes on in the line this far past its end
GATE_DB, FLOOR_DB = 24.0, -55.0   # a sixteenth sounds when it is at most this far under the loud ones
SURE_SHARE = 0.5                  # of the energy under 800 Hz that the series found must hold
SNAP = 0.5                        # semitones
THIN = 0.2                        # under this share of sounding sixteenths a section takes the chords
MAJOR, MINOR = (0, 2, 4, 5, 7, 9, 11), (0, 2, 3, 5, 7, 8, 10)
SINGERS, TAKEN = ("voice", "lead", "backing"), ("voice", "lead", "backing", "music", "melody")
DRUMS = ("kick", "snare", "hats", "percussion")
OWN = ("bass line", "bass line top", "bass line under")

# (step from 1, sixteenths) in a bar, with a gap between strokes so that a held note stays a rhythm; "held" is the song's own
SHAPES: dict[str, tuple | None] = {
    "held": None,
    "halves": ((1, 6), (9, 6)),
    "offbeat": ((3, 2), (7, 2), (11, 2), (15, 2)),
    "rolling": ((2, 3), (6, 3), (10, 3), (14, 3)),
    "bounce": ((3, 2), (7, 2), (11, 3), (15, 2)),
    "tresillo": ((1, 2), (4, 2), (7, 2), (9, 2), (12, 2), (15, 2)),
    "afro": ((3, 3), (7, 2), (11, 3), (15, 2)),
    "log": ((1, 2), (4, 3), (8, 2), (11, 2), (14, 3))}
SHORT = ("log", "afro")         # their styles want a short bass: strokes keep their own length
# the first is what a drop moves in
SHAPES_OF = {"club": ("rolling", "held", "offbeat"), "house": ("offbeat", "bounce", "held"), "afro_house": ("afro", "held", "offbeat"),
             "amapiano": ("log", "held"), "reggaeton": ("tresillo", "held", "halves")}

DUCK = {"depth_db": 9, "beats": 0.3}
LOW = {"sound": "bass.sub", "level": 1, "values": {"drive": 0.15}}
# under the notes from C2 up (65 to 78 Hz), which leave the 40 Hz third empty: a quiet sine an octave below (33 to 39 Hz). In a
# made drop at this level the 40 Hz third read -23 dB (the measured releases -26 and -21, -32 without it), peaks and the
# kick's first 50 ms unchanged
UNDER_FROM = 36
UNDER = {"sound": "bass.sub", "level": -16, "values": {"drive": 0.0}}
TOP = {"sound": "bass.sub_club", "values": {"weight": 0.0, "grit": 0.6, "punch": 0.2, "hollow": 1.0, "width": 0.0}}
# (level in dB, where the overtones are cut off, Hz, dB an octave) by style: at the bass's own level and up to 450 Hz
# reads like the released drop bass; house rounder; afro_house deep, the overtones well under
MID = (0, 450, 12)
MID_OF = {"house": (0, 400, 24), "afro_house": (-6, 300, 24)}


@dataclass
class Reading:
    slots: list                   # a note class 0 to 12 (over C of the song's tuning) a sixteenth of the song, None: a rest
    source: list                  # "song", "chord" or None


def _root(chord: str) -> float:
    name = chord[:2] if chord[1:2] in ("#", "b") else chord[:1]
    return float(sc.midi(f"{name}2") % 12)


def _chord_at(chords: list, bar: float) -> float | None:
    before = [name for at, name in chords if at <= bar + 1e-6]
    name = before[-1] if before else chords[0][1] if chords else None
    return None if name is None else _root(name)


def allowed(material) -> list[float]:
    """The note classes of the song: its own scale as measured where it is no major or minor, else its key's. The root of
    the chord that sounds is let through beside them."""
    mode = material.mode or {}
    if mode.get("kind") not in (None, "major or minor") and mode.get("notes"):
        scale = [((n - mode.get("tuning_cents", 0)) / 100) % 12 for n in mode["notes"]]
    else:
        tonic = _root(material.key.split()[0])
        scale = [(tonic + d) % 12 for d in (MINOR if material.key.endswith("minor") else MAJOR)]
    return scale


def _nearest(pc: float, scale: list[float]) -> tuple[float, float]:
    """``(the note of the scale nearest pc, how far in semitones)``."""
    best = min(scale, key=lambda d: abs((pc - d + 6) % 12 - 6))
    return float(best), float(abs((pc - best + 6) % 12 - 6))


def _series(mag: np.ndarray, reach: np.ndarray, bin_hz: float) -> float:
    """The fundamental in Hz of the strongest harmonic series of a spectrum."""
    peaks = mag[reach].max(axis=2)                                   # (candidates, harmonics)
    best = int((peaks @ HARMONICS).argmax())
    h = int(np.argmax(peaks[best] >= 0.3 * peaks[best].max()))       # the lowest harmonic that really sounds
    k = int(reach[best, h][mag[reach[best, h]].argmax()])
    a, b, c = np.log(mag[k - 1:k + 2] + 1e-12)
    return (k + 0.5 * (a - c) / (a - 2 * b + c - 1e-12)) * bin_hz / (h + 1)


def _reach(bin_hz: float) -> np.ndarray:
    """For every candidate and harmonic, the spectrum bins within a quarter tone around it."""
    centre = 440 * 2 ** ((GRID[:, None] - 69) / 12) * np.arange(1, len(HARMONICS) + 1)
    low = np.round(centre * 2 ** (-1 / 48) / bin_hz).astype(int)
    high = np.round(centre * 2 ** (1 / 48) / bin_hz).astype(int)
    steps = np.arange((high - low).max() + 1)
    return np.minimum(low[..., None] + steps, high[..., None])


def read(material) -> Reading:
    """The song's bass, one note class a sixteenth."""
    count = material.bars * 16
    if "bass" not in material.parts:
        return Reading([None] * count, [None] * count)
    x = np.asarray(material.take("bass", 1, material.bars + 1, material.bpm), np.float32).mean(axis=1)
    low = resample_poly(x, 1, DOWN).astype(np.float64)
    rate = material.rate / DOWN
    sixteenth = rate * 60.0 / material.bpm / 4
    edges = np.minimum(np.round(np.arange(count + 1) * sixteenth).astype(int), len(low))
    level = np.array([10 * np.log10(np.mean(low[a:b] ** 2) + 1e-12) if b > a else -120.0 for a, b in zip(edges, edges[1:])])
    gate = max(np.percentile(level, 95) - GATE_DB, FLOOR_DB)
    size = int(WINDOW_S * rate)
    window, padded = np.hanning(size), np.pad(low, size)
    bin_hz = rate / NFFT
    reach = _reach(bin_hz)
    freqs = np.arange(NFFT // 2 + 1) * bin_hz
    scale = allowed(material)
    slots, source, last = [None] * count, [None] * count, None
    for k in range(count):
        if level[k] <= gate:
            continue
        a = int(round((k + 0.5) * sixteenth)) + size - size // 2
        mag = np.abs(np.fft.rfft(padded[a:a + size] * window, NFFT))
        f0 = _series(mag, reach, bin_hz)
        power = mag ** 2
        near = np.min(np.abs(freqs[:, None] - f0 * np.arange(1, 5)), axis=1) <= 8.0
        share = power[near].sum() / (power[(freqs >= 25) & (freqs <= 800)].sum() + 1e-20)
        root = _chord_at(material.chords, 1 + k / 16)
        if share < SURE_SHARE:
            if root is None:
                continue
            slots[k], source[k] = root, "chord"
        else:
            heard = (69 + 12 * np.log2(f0 / 440) - material.cents / 100) % 12
            note, away = _nearest(heard, scale if root is None else [*scale, root])
            slots[k], source[k] = note if away <= SNAP or last is None else last, "song"
        last = slots[k]
    for k in range(1, count - 1):                   # one sixteenth alone between two of one note is a misreading
        if slots[k] is not None and slots[k - 1] == slots[k + 1] is not None:
            slots[k] = slots[k - 1]
    return Reading(slots, source)


# ------------------------------------------------------------------------------------------------- the remix's line
def _overlaps(play: dict, a: float, b: float) -> bool:
    if "take" in play:
        start = play["at"]
        end = start + (play["take"][1] - play["take"][0]) * play.get("stretch", 1)
    else:
        start, end = play.get("from", 0), play.get("to", 0)
    silent = "pattern" in play and set(play["pattern"]) <= {".", "|"}
    return start < b and end > a and not silent


def _role(track: dict) -> str | None:
    known = sound_registry.sounds().get(track.get("sound"))
    return track.get("role") or (known.role if known else None)


def _wants(score: dict, a: float, b: float) -> bool:
    """A beat or the singer between remix bars ``a`` and ``b``."""
    return any(_overlaps(p, a, b) for t in score.get("tracks") or [] if _role(t) in DRUMS or t.get("part") in SINGERS
               for p in t.get("play") or [])


def _takes(score: dict) -> list[tuple]:
    """``(rank, remix from, remix to, song bar, stretch, semitones, part)`` of every take, the singer's first."""
    out = []
    for track in score.get("tracks") or []:
        part = track.get("part")
        if part not in TAKEN and part != "bass":
            continue
        rank = -1 if part == "bass" else TAKEN.index(part)
        for p in track.get("play") or []:
            if "take" in p:
                a, b = p["take"]
                stretch = p.get("stretch", 1)
                out.append((rank, p["at"], p["at"] + (b - a) * stretch, a, stretch, p.get("pitch", 0), part))
    return sorted(out)


def _loop(material, reading: Reading) -> tuple[int, int]:
    """The 8 or 4 bars of the song's chorus with the most bass read: ``(first song bar, bars)``."""
    chorus = [s for s in material.sections if s["kind"] == "chorus"] or material.sections
    best, found = -1.0, (1, min(8, material.bars))
    for s in chorus or [{"from": 1, "to": material.bars + 1}]:
        start, end = int(s["from"]), int(min(s["to"], material.bars + 1))
        size = 8 if end - start >= 8 else min(4, material.bars)
        for a in range(start, max(start + 1, end - size + 1), 4):
            size_here = min(size, material.bars + 1 - a)
            share = np.mean([x == "song" for x in reading.source[(a - 1) * 16:(a - 1 + size_here) * 16]] or [0])
            if share > best + 1e-9:
                best, found = float(share), (a, size_here)
    return found


def _mapped(score: dict, material, reading: Reading, a: int, b: int, loop: tuple[int, int]) -> tuple[list, list]:
    """``(note class, song bar)`` for each sixteenth of remix bars ``a`` to ``b``."""
    takes = _takes(score)
    slots, places = [], []
    for k in range((b - a) * 16):
        bar = a + k / 16
        here = next((t for t in takes if t[1] - 1e-6 <= bar < t[2] - 1e-6), None)
        if not here:             # a take that has just ended: the song only pauses, so its bass goes on where it stood
            ended = [t for t in takes if 0 <= bar - t[2] + 1e-6 < CARRY_BARS]
            here = min(ended, key=lambda t: (bar - t[2], t[0])) if ended else None
        if here:
            _, at, _, first, stretch, pitch, part = here
            song_bar = first + (bar - at) / stretch
        else:
            part, pitch = None, 0
            song_bar = loop[0] + (k / 16) % loop[1]
        i = int((song_bar - 1) * 16 + 1e-6)
        pc = reading.slots[i] if 0 <= i < len(reading.slots) else None
        slots.append("theirs" if part == "bass" else None if pc is None else (pc + pitch) % 12)
        places.append((song_bar, pitch))
    return slots, places


def _roots(score: dict, material, a: int, places: list) -> list:
    """The chords' roots instead: the score's chords, else the song's at the bars mapped."""
    written = score.get("chords") or []
    out = []
    for k, (song_bar, pitch) in enumerate(places):
        root = _chord_at(written, a + k / 16) if written else _chord_at(material.chords, song_bar)
        if root is None:
            root = _root(material.key.split()[0])
        out.append(root if written else (root + pitch) % 12)
    return out


def _filled(score: dict, material, slots: list, places: list, a: int, b: int) -> tuple[list, list]:
    """The same rule for each 16 beats of a section (the gate's own, from bar 1 in fours): where the song's bass leaves one
    next to empty while a beat or the singer plays, the chords' roots are held there. ``(slots, [(bar, bar after)])``."""
    out, empty, roots = list(slots), [], None
    for first in range(a - (a - 1) % BLOCK_BARS, b, BLOCK_BARS):
        lo, hi = max(a, first), min(b, first + BLOCK_BARS)
        i, j = (lo - a) * 16, (hi - a) * 16
        if sum(x is not None for x in out[i:j]) >= THIN * (j - i) or not _wants(score, lo, hi):
            continue
        roots = roots or _roots(score, material, a, places)
        out[i:j] = [r if x != "theirs" else x for x, r in zip(out[i:j], roots[i:j])]
        empty.append((lo, hi))
    return out, empty


def _runs(slots: list) -> list[list]:
    """``[start, sixteenths, note class]`` of the runs of one note."""
    out: list[list] = []
    for k, pc in enumerate(slots):
        if pc is None or pc == "theirs":
            continue
        if out and out[-1][0] + out[-1][1] == k and out[-1][2] == pc:
            out[-1][1] += 1
        else:
            out.append([k, 1, pc])
    return out


def _held(slots: list) -> list[list]:
    """The song's own rhythm, none shorter than an eighth: a lone sixteenth goes to the note beside it."""
    out: list[list] = []
    waiting = None
    for start, long, pc in _runs(slots):
        if waiting and waiting[0] + waiting[1] == start:
            start, long = waiting[0], long + waiting[1]
        waiting = None
        if long >= 2:
            out.append([start, long, pc])
        elif out and out[-1][0] + out[-1][1] == start:
            out[-1][1] += long
        else:
            waiting = [start, long, pc]
    return out


def _released(slots: list) -> list:
    """An eighth or less of quiet before a beat is how a note was let go, not a rest: the note is held to the beat."""
    out = list(slots)
    for end in range(4, len(out) + 1, 4):
        if out[end - 1] is None:
            first = end - 1
            while first and out[first - 1] is None and end - first < 3:
                first -= 1
            if end - first <= 2 and first and isinstance(out[first - 1], float):
                out[first:end] = [out[first - 1]] * (end - first)
    return out


def _shaped(slots: list, shape: tuple, hold: bool) -> list[list]:
    """The shape's strokes on the song's notes; ``hold``: each lasts to the next stroke or the next beat."""
    strokes = [(bar * 16 + step - 1, long) for bar in range(len(slots) // 16) for step, long in shape]
    out: list[list] = []
    for i, (first, long) in enumerate(strokes):
        end = first + long
        if hold:
            end = min(-(-end // 4) * 4, strokes[i + 1][0] if i + 1 < len(strokes) else len(slots))
        for start, size, pc in _held_or_short(slots[first:end]):
            if size >= 2:
                out.append([first + start, size, pc])
    return out


def _held_or_short(piece: list) -> list[list]:
    """Inside one stroke of a shape: a change of note is taken where both sides last an eighth, else the first note holds."""
    runs = _runs(piece)
    if len(runs) < 2:
        return runs
    out = [runs[0]]
    for start, long, pc in runs[1:]:
        if start == out[-1][0] + out[-1][1] and (long < 2 or out[-1][1] < 2):
            out[-1][1] += long
        else:
            out.append([start, long, pc])
    return out


def _joined(notes: list[list]) -> list[list]:
    out: list[list] = []
    for start, long, pc in notes:
        if out and out[-1][0] + out[-1][1] == start and out[-1][2] == pc:
            out[-1][1] += long
        else:
            out.append([start, long, pc])
    return out


def _build_from(score: dict, section: dict) -> float | None:
    """The remix bar from which a build in ``section`` has the lows out, read from the build's own items (its high-pass, its
    level cut, its silence); the whole of a build section that says nothing; None where no build stands in the section."""
    a, b = section["from"], section["to"]
    items = [*(score.get("tracks") or []), *(score.get("fx") or [])]
    mine = [x for x in items if (m := buildups._MARK.match(str(x.get("why", "")))) and a - 1e-6 <= float(m[1]) < b]
    if not mine and section.get("kind") != "build":
        return None
    found = [x["from"] for x in mine if x.get("kind") == "silence"]
    for x in mine or score.get("tracks") or []:
        moves = x.get("moves") or {}
        found += [p[0] for p in moves.get("highpass") or [] if p[1] >= LOWS_OUT_HZ and a - 1e-6 <= p[0] < b]
        if mine:
            found += [p[0] for p in moves.get("level") or [] if p[1] <= OFF_DB and a + 1 <= p[0] < b]
    return max(float(a), float(min(found))) if found else float(a)


def place(pc: float) -> float:
    """The MIDI note of a note class whose fundamental lies between E1 and Eb2."""
    return LOWEST + (pc - LOWEST) % 12


def line(score: dict, material, options: dict | None = None) -> tuple[list[dict], list[str]]:
    """``(the two tracks, what was done in words)``; no tracks where no section wants a bass."""
    options = options or {}
    if unknown := set(options) - {"shape", "loop", "gap", "level", "hold"}:
        raise ValueError(f"bass_line takes shape, loop, gap, level and hold, not {', '.join(sorted(map(str, unknown)))}")
    hold = options.get("hold", True) is not False
    gap = options.get("gap", GAP_BARS)
    if gap not in range(0, 5):
        raise ValueError(f"gap {gap!r}: 0 to 4 bars left without bass before a drop")
    shapes = options.get("shape") or {}
    if bad := [x for x in shapes.values() if x not in SHAPES]:
        raise ValueError(f"there is no shape {bad[0]!r}: {', '.join(SHAPES)}")
    style = SHAPES_OF.get(score.get("style"), ("offbeat", "held"))
    reading = read(material)
    if "loop" in options:
        first, end = options["loop"]
        loop = (int(first), int(end) - int(first))
        if not (1 <= loop[0] and loop[1] >= 1 and loop[0] + loop[1] <= material.bars + 1):
            raise ValueError(f"loop {options['loop']!r}: [song bar, song bar after the last] within the song")
    else:
        loop = _loop(material, reading)
    plays, said = [], []
    sections = score.get("sections") or []
    for s in sections:
        name, a, b = s["name"], int(s["from"]), int(s["to"])
        why = str(s.get("why", ""))
        if "no bass" in why.lower():
            said.append(f"{name}: left without bass ({why})")
            continue
        if not _wants(score, a, b):
            continue
        slots, places = _mapped(score, material, reading, a, b, loop)
        sounding = sum(x is not None for x in slots)
        if sounding < THIN * len(slots):
            slots = [r if x != "theirs" else x for x, r in zip(slots, _roots(score, material, a, places))]
            said.append(f"{name}: next to no bass is read there in the song, the chords' roots are held")
        else:
            slots, empty = _filled(score, material, slots, places, a, b)
            said += [f"{name}: bars {x} to {y - 1} have next to no bass in the song, the chords' roots are held" for x, y in empty]
        drop = next((d["name"] for d in sections if d.get("kind") == "drop" and d["from"] == s["to"] and s.get("kind") != "drop"), None)
        shape = shapes.get(name) or (style[0] if s.get("kind") == "drop" or s.get("energy", 0) >= 0.85 else "held")
        if hold and shape not in SHORT:
            slots = _released(slots)
        if (out_from := _build_from(score, s)) is not None:
            k = max(0, int((out_from - a) * 16 + 1e-6))
            slots[k:] = [None] * (len(slots) - k)
            said.append(f"{name}: bars {out_from:g} to {b} left to the build, which takes the lows out")
        elif drop and 0 < gap < b - a:
            slots[-gap * 16:] = [None] * (gap * 16)
            said.append(f"{name}: the last {'bar' if gap == 1 else f'{gap} bars'} without bass, before the drop ({drop})")
        notes = (_joined(_held(slots)) if SHAPES[shape] is None else
                 _shaped(slots, SHAPES[shape], hold and shape not in SHORT))
        if not notes:
            continue
        plays.append({"notes": [[start // 16 + 1, start % 16 + 1, long, place(pc), 0.85] for start, long, pc in notes],
                      "bars": b - a, "from": a, "to": b})
        said.append(f"{name}: {shape}, {len(notes)} notes")
    if not plays:
        return [], said
    kick = next((t["name"] for t in score.get("tracks") or [] if _role(t) == "kick"), None)
    duck = {"duck": {"by": kick, **DUCK}} if kick else {}
    level, cut, slope = MID_OF.get(score.get("style"), MID)
    strip = [{"kind": "eq", "highpass": 110, "highpass_slope": 24, "lowpass": cut, "lowpass_slope": slope}]
    layers = [(LOW, plays), ({**TOP, "level": level, "strip": strip}, plays)]
    under = [{**p, "notes": [[bar, step, long, pitch - 12, v] for bar, step, long, pitch, v in p["notes"] if pitch >= UNDER_FROM]}
             for p in plays]
    if under := [p for p in under if p["notes"]]:
        layers.append((UNDER, under))
    return [{"name": name, **layer, "role": "bass", **duck, "play": play} for name, (layer, play) in zip(OWN, layers)], said


def written_out(score: dict, material) -> dict:
    """The score with its ``bass_line`` written as tracks. ``ValueError`` says what is wrong."""
    wish = score.get("bass_line")
    if not wish:
        return {k: v for k, v in score.items() if k != "bass_line"}
    tracks = [t for t in score.get("tracks") or [] if t.get("name") not in OWN]
    if own := [t.get("name") for t in tracks if t.get("sound") and _role(t) == "bass"]:
        raise ValueError(f"\"bass_line\" writes the bass: take out your own bass track(s) {', '.join(map(repr, own))}")
    rest = {k: v for k, v in score.items() if k != "bass_line"}
    options = wish if isinstance(wish, dict) else {}
    made, _ = line({**rest, "tracks": tracks}, material, options)
    out = {**rest, "tracks": [*tracks, *made]}
    if not made or options.get("level") is False:
        return out
    return _shared_level(out, material, made, options)


# ------------------------------------------------------------------------------------------- one line for every later write
def _line_key(out: dict, material, made: list, options: dict) -> tuple[str, bool]:
    """``(what the line is made of, whether another process can tell it again)``: the song, the line's notes and strips, the
    sections' roles, the kick, the style and what was asked. The rest of the mix may move on: the line that was judged is the
    line that plays."""
    from . import render, render_cache      # deferred: slow

    who = render._identity(material)
    kicks = [[t.get("sound"), t.get("values"), t.get("level"), t.get("play")] for t in out["tracks"] if _role(t) == "kick"]
    told = [who, out.get("bpm"), out.get("style"), out.get("variant"), options, made, kicks,
            [[s.get("name"), s.get("kind"), s.get("from"), s.get("to")] for s in out.get("sections") or []],
            render_cache.fingerprint(), hashlib.sha256(Path(__file__).read_bytes()).hexdigest()]
    said = json.dumps(told, sort_keys=True, default=str)
    return hashlib.sha256(said.encode()).hexdigest(), not who.startswith("object ")


def _shared_level(out: dict, material, made: list, options: dict) -> dict:
    """``out`` with its bass at the level measured the first time this line was written: one measuring render, in memory for
    this process and beside the made tracks on disk (``DJAI_PRODUCER_CACHE``) for the next."""
    from . import render_cache

    key, lasting = _line_key(out, material, made, options)
    kept = getattr(material, "_bass_levels", {})
    where = render_cache.folder()
    file = where / "bass" / f"{key}.json" if where and lasting else None
    found = kept.get(key)
    if found is None and file and file.is_file():
        found = json.loads(file.read_text(encoding="utf-8"))
    if found is None:
        written = levelled(out, material)[0]
        found = {t["name"]: {k: t[k] for k in ("moves", "why") if k in t} for t in written["tracks"] if t.get("name") in OWN}
        if any(str(x.get("why", "")).startswith("bass not levelled") for x in found.values()):
            return written                  # said, and measured again next time
        if file:
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(json.dumps(found), encoding="utf-8")
    kept[key] = found
    object.__setattr__(material, "_bass_levels", kept)
    return {**out, "tracks": [{**t, **found[t["name"]]} if t.get("name") in found else t for t in out["tracks"]]}


# ------------------------------------------------------------------------------------------- the level, from the tool's own measure
def _strokes(score: dict, a: int, b: int) -> float:
    """The drum strokes a bar between remix bars ``a`` and ``b``."""
    count = 0.0
    for track in score.get("tracks") or []:
        if _role(track) not in DRUMS:
            continue
        for p in track.get("play") or []:
            over = min(b, p.get("to", 0)) - max(a, p.get("from", 0))
            if "pattern" in p and over > 0:
                count += over * len(sc.hits(p["pattern"])) / (p["pattern"].count("|") + 1)
            elif "hits" in p and over > 0:
                count += over * len(p["hits"]) / p["bars"]
    return count / (b - a)


MEASURE_ROUNDS = 2              # of the master in a measuring render


def _drum_takes(score: dict, a: float, b: float) -> bool:
    """A take of the song's drums between remix bars ``a`` and ``b``."""
    return any(_overlaps(p, a, b) for t in score.get("tracks") or [] if t.get("part") == "drums" for p in t.get("play") or [])


def _render(score: dict, material):
    from . import agent, render     # deferred: slow, and the agent reads this module

    from . import render_loud

    # its "comp" and "rhythm" plays as notes and strokes. The master is most of a render's time and runs in rounds until the
    # loudness is met; two of them give the readings of the full loop within 0.1 dB in drops (song 66, 85 s to 66 s)
    had = render_loud.ROUNDS
    render_loud.ROUNDS = min(had, MEASURE_ROUNDS)
    try:
        return render.render(agent.written_out(score, material), material)
    finally:
        render_loud.ROUNDS = had


def _kicks(score: dict) -> list[float]:
    """The remix bars (with fractions) of every kick the score's patterns and hit lists strike."""
    out = []
    for track in score.get("tracks") or []:
        if _role(track) != "kick":
            continue
        for p in track.get("play") or []:
            if "pattern" in p:
                once, long = sc.hits(p["pattern"]), p["pattern"].count("|") + 1
                for start in range(0, int(np.ceil(p["to"] - p["from"])), long):
                    out += [x for bar, step, _ in once if (x := p["from"] + start + bar + step / 16) < p["to"]]
            elif "hits" in p:                                       # [bar, step], both counted from 1, played round and round
                for start in range(0, int(np.ceil(p["to"] - p["from"])), int(p["bars"])):
                    out += [x for bar, step, velocity, *_ in p["hits"] if velocity > 0
                            and (x := p["from"] + start + bar - 1 + (step - 1) / 16) < p["to"]]
    return sorted(set(out))


def kick_seconds(score: dict) -> list[float] | None:
    """Seconds of every kick a score's kick tracks strike, for the reading of our own remix: an old drum left in a take of
    the song is no kick of it. None where the score has no kick track; then the audio's blows say where the kicks are."""
    if not any(_role(t) == "kick" for t in score.get("tracks") or []):
        return None
    return [(x - 1) * 240.0 / score["bpm"] for x in _kicks(score)]


def _turned(a: int, b: int, rendered, names: tuple = OWN):
    """``read(db)``: frames a to b of the mix with the bass turned by ``db``, and the bass of them."""
    tracks = rendered.tracks
    bass = sum(np.asarray(tracks[name], np.float64)[a:b] for name in names if name in tracks)
    parts = sum(np.asarray(x, np.float64)[a:b] for x in tracks.values())
    mix = np.asarray(rendered.mix, np.float64)[a:b]
    gain = float(np.vdot(mix, parts) / (np.vdot(parts, parts) + 1e-20))       # what the master did to the parts' level
    return lambda db: mix + (10 ** (db / 20) - 1) * gain * bass, bass


def _halved(low: float, high: float, short: Callable) -> float:
    """The dB between low and high where ``short(db)`` (too little still) turns False."""
    for _ in range(9):
        middle = (low + high) / 2
        low, high = (middle, high) if short(middle) else (low, middle)
    return (low + high) / 2


def _found(score: dict, rendered, section: dict, kicks: list[float], aim: float, names: tuple = OWN) -> tuple[float, str]:
    """``(dB, what was read)`` for a section with kicks. Two readings are wanted at least: the room before the kicks at
    ``aim``, and the gaps between them ``TARGET_DB`` under the whole; the one that needs more bass sets the level, so a room
    already full is never emptied. Raised no further than the kick keeps its attack and the mix its peaks; and never left
    more than ``kick_choice.BASS_UNDER_DB`` under the kick."""
    a, b = rendered.at(section["from"]), min(rendered.at(section["to"]), len(rendered.mix))
    turned, bass = _turned(a, b, rendered, names)
    at = np.array([rendered.at(x) - a for x in kicks if section["from"] - 1e-6 <= x < section["to"]], int)
    seen: dict = {}

    def read(db: float) -> dict:
        if db not in seen:
            seen[db] = devices_room.before_kicks(turned(db), [(0, b - a)], at, rendered.rate)
        return seen[db]

    def gaps(db: float) -> float:
        again = SimpleNamespace(rate=rendered.rate, mix=turned(db), at=lambda bar: rendered.at(bar) - a)
        got = between_kicks({**score, "sections": [section]}, again)
        return got.get(section["name"], TARGET_DB)

    first = read(0.0)
    db = max(_halved(-MOST_DOWN_DB, MOST_UP_DB, lambda x: read(x)["under_120"] < aim),
             _halved(-MOST_DOWN_DB, MOST_UP_DB, lambda x: gaps(x) < TARGET_DB))
    floors = (min(ATTACK_FLOOR_DB, first["attack_db"]), min(CREST_FLOOR_DB, first["peak_over_average_db"]))

    def keeps(x: float) -> bool:
        return read(x)["attack_db"] >= floors[0] and read(x)["peak_over_average_db"] >= floors[1]

    held = ""
    if db > 0 and (first["attack_db"] < ATTACK_FLOOR_DB or first["peak_over_average_db"] < CREST_FLOOR_DB):
        most = max(0.0, _halved(-MOST_DOWN_DB, MOST_UP_DB, lambda x: read(x)["under_120"] < ROOM_LEAST_DB))
        if most < db:
            db, held = most, ", held: the mix is under a floor as written"
    elif db > 0 and not keeps(db):
        db = _halved(0.0, db, keeps)
        held = ", held by the kick's attack" if read(db)["attack_db"] < floors[0] + 0.5 else ", held by the peaks"
    kick = [n for n in (t["name"] for t in score["tracks"] if _role(t) == "kick") if n in rendered.tracks]
    if kick:
        band = butter(4, BESIDE_HZ, "bandpass", fs=rendered.rate, output="sos")
        energy = [float(np.sum(sosfilt(band, x.mean(axis=1)) ** 2))
                  for x in (sum(np.asarray(rendered.tracks[n], np.float64)[a:b] for n in kick), bass)]
        beside = float(10 * np.log10((energy[0] + 1e-20) / (energy[1] + 1e-20))) - kick_choice.BASS_UNDER_DB
        if min(beside, MOST_UP_DB) > db:
            db, held = min(beside, MOST_UP_DB), ", raised to be heard beside the kick"
    got = read(db)
    return db, (f"100 ms before the kicks {got['under_120']:g} dB under below 120 Hz (was {first['under_120']:g}), between them "
                f"the low end {gaps(db):g} dB under the whole (was {gaps(0.0):g}), kick attack "
                f"{got['attack_db']:g} dB, peaks {got['peak_over_average_db']:g} dB over average{held}")


def _readings(score: dict, rendered, section: dict, kicks: list[float]) -> tuple[float, float, float, float]:
    """``(room before the kicks, the low end between them, kick attack, peaks over average)`` of a section as rendered."""
    a, b = rendered.at(section["from"]), min(rendered.at(section["to"]), len(rendered.mix))
    at = np.array([rendered.at(x) - a for x in kicks if section["from"] - 1e-6 <= x < section["to"]], int)
    got = devices_room.before_kicks(np.asarray(rendered.mix, np.float64)[a:b], [(0, b - a)], at, rendered.rate)
    gaps = between_kicks({**score, "sections": [section]}, rendered).get(section["name"], TARGET_DB)
    return got["under_120"], gaps, got["attack_db"], got["peak_over_average_db"]


def _corrected(score: dict, first, again, section: dict, kicks: list[float], aim: float, db: float) -> float:
    """The level a section needs, by what the two renders read (0 dB and ``db``): where a reading falls short, or stands more
    than ``SPARE_DB`` over, the straight line through them is followed to it; the reading that needs more bass decides; and
    no higher than where the line takes the attack or the peaks under their floor."""
    before, after = (_readings(score, x, section, kicks) for x in (first, again))
    needs = []
    for was, now, wanted in zip(before[:2], after[:2], (aim, TARGET_DB)):
        slope = (now - was) / db
        slope = min(slope, 2.0) if slope >= 0.2 else FOLLOWS           # a reading that barely moved says nothing of its slope
        needs.append(db if 0 <= now - wanted <= SPARE_DB else db + (wanted - now) / slope)
    level = float(np.clip(max(needs), -MOST_DOWN_DB, MOST_UP_DB))
    for was, now, floor in zip(before[2:], after[2:], (ATTACK_FLOOR_DB, CREST_FLOOR_DB)):
        floor = min(floor, was)
        if db > 0 and now < floor:
            level = min(level, db * (was - floor) / (was - now))
    return level


def _moved(score: dict, points: list, names: tuple = OWN) -> dict:
    return {**score, "tracks": [{**t, "moves": {"level": points}} if t.get("name") in names else t for t in score["tracks"]]}


def _solved(score: dict, rendered, section: dict, at: float, aim: float, names: tuple = OWN, cut: float = 12.0) -> float:
    """For a section without a kick: the dB of bass that brings its whole reading ``at`` to ``aim``, tried on the parts."""
    tracks = getattr(rendered, "tracks", None) or {}
    if names[0] not in tracks:
        return float(np.clip((aim - at) / FOLLOWS, -cut, MOST_UP_DB))
    a, b = rendered.at(section["from"]), min(rendered.at(section["to"]), len(rendered.mix))
    turned, _ = _turned(a, b, rendered, names)

    def read(db: float) -> float:
        again = SimpleNamespace(rate=rendered.rate, mix=turned(db), at=lambda bar: rendered.at(bar) - a)
        return _whole_section(score, again, section["from"], section["to"])

    if read(MOST_UP_DB) <= aim:
        return MOST_UP_DB
    if read(-cut) >= aim:
        return -cut
    return _halved(-cut, MOST_UP_DB, lambda x: read(x) < aim)


def levelled(score: dict, material, render=None, names: tuple = OWN) -> tuple[dict, list[str]]:
    """The written score with the level of its bass found section by section from one measuring render, and what was set in
    words. A section with kicks: turned until the room before them is as full as the gate wants it (``_found``). One without:
    read whole and turned toward ``HEARD_DB`` where other drums play, ``SINGER_DB`` under a bare voice. A build keeps the level of what led
    into it. A move of ``CHECK_DB`` or more, with or without a kick, is rendered again and corrected by what that reads: the
    buses and the master answer a level in ways the parts cannot tell. Last, every 16 beats in which something sounds is
    read on its own and raised where it is thin (``_by_block``).
    The bass tracks (``names``: the tool's own, or the draft's phrased bass) take the same level moves, and their "why" says
    them."""
    bass = [t for t in score["tracks"] if t.get("name") in names]
    if not bass:
        return score, []
    starts = {p["from"] for p in bass[0]["play"]}
    played = [s for s in score["sections"] if int(s["from"]) in starts]
    try:
        rendered = (render or _render)(score, material)
        kicks = _kicks(score)
        points, said, db, struck, whole = [], [], 0.0, [], []
        for section in played:
            name = section["name"]
            if section.get("kind") == "build":
                how = "a build: as what led into it"
            elif sum(section["from"] - 1e-6 <= x < section["to"] for x in kicks) >= 2:
                aim = ROOM_AIM_DB if section.get("kind") == "drop" else ROOM_OTHER_DB
                db, how = _found(score, rendered, section, kicks, aim, names)
                struck.append((len(points), section, aim))
            else:
                at = _whole_section(score, rendered, section["from"], section["to"])
                beat = _strokes(score, section["from"], section["to"]) >= A_BEAT
                aim, cut = (HEARD_DB, MOST_DOWN_DB) if beat else (SINGER_DB, SINGER_CUT_DB)
                db = _solved(score, rendered, section, at, aim, names, cut)
                how = f"{'drums without a kick' if beat else 'the singer alone'}, read whole {at:g} dB"
                whole.append((len(points), section, beat))
            db = round(float(db), 1) + 0.0
            points.append([int(section["from"]), db, "hold"] if points else [1, db])
            said.append(f"{name}: {db:+.1f} dB ({how})")
        heard, made_at = rendered, []             # the render the 16 beats are read on, and the levels it was made with
        if any(abs(points[row[0]][1]) >= CHECK_DB for row in [*struck, *whole]):
            made_at = [list(p) for p in points]
            again = heard = (render or _render)(_moved(score, made_at, names), material)
            for i, section, beat in whole:
                aim, cut = (HEARD_DB, MOST_DOWN_DB) if beat else (SINGER_DB, SINGER_CUT_DB)
                low, high = (HEARD_DB, HEARD_DB + SPARE_DB) if beat else (SINGER_DB - 1.0, SINGER_TOP_DB)
                db = points[i][1]
                if abs(db) < 0.5:
                    continue
                was, now = (_whole_section(score, x, section["from"], section["to"]) for x in (rendered, again))
                if low <= now <= high:
                    continue
                slope = (now - was) / db
                slope = min(slope, 2.0) if slope >= 0.2 else FOLLOWS
                better = round(float(np.clip(db + (aim - now) / slope, -cut, MOST_UP_DB)), 1) + 0.0
                if abs(better - db) >= 0.5:
                    said[i] += f"; checked on a second render: {better:+.1f} dB"
                    points[i] = [points[i][0], better, *points[i][2:]]
            for i, section, aim in struck:
                if abs(points[i][1]) >= 0.5:
                    better = round(_corrected(score, rendered, again, section, kicks, aim, points[i][1]), 1) + 0.0
                    if abs(better - points[i][1]) >= 0.5:
                        said[i] += f"; checked on a second render: {better:+.1f} dB"
                        points[i] = [points[i][0], better, *points[i][2:]]
        if points:
            points, more = _by_block(score, heard, made_at, points, names)
            said += more
    except Exception as exc:  # noqa: BLE001 - a score that cannot be played is said by whoever plays it; the bass stays as written
        why = f"bass not levelled: {type(exc).__name__}: {exc}"
        return {**score, "tracks": [{**t, "why": why} if t.get("name") in names else t for t in score["tracks"]]}, [why]
    if not points:
        return score, []
    why = (f"level found from the room before the kicks (aim {ROOM_AIM_DB:g} dB in drops, {ROOM_OTHER_DB:g} elsewhere). "
           + "; ".join(said))
    return {**score, "tracks": [{**t, "moves": {"level": points}, "why": why} if t.get("name") in names else t
                                for t in score["tracks"]]}, said


def heard_blocks(song) -> list[tuple[int, bool]]:
    """Where the low end is held to its floor, for this tool and the gate alike: ``(first bar from 0, whether a beat plays)``
    of every 16 beats in which a beat or the singer sounds, that is, all but the first and last 8 bars and the holes (more
    than ``HOLE_DB`` under the loud bars). ``song``: a ``gate.Song``, so both read the same of the same audio."""
    louds = [song.loud(k, k + 1) for k in range(song.bars)]
    top = float(np.percentile(louds, 92)) if louds else 0.0
    return [(a, sum(song.beaten(k) for k in range(a, a + BLOCK_BARS)) >= 3)
            for a in range(EDGE_BARS, song.bars - EDGE_BARS, BLOCK_BARS) if song.loud(a, a + BLOCK_BARS) >= top - HOLE_DB]


def _by_block(score: dict, rendered, made_at: list, points: list, names: tuple) -> tuple[list, list[str]]:
    """``points`` set right for every 16 beats that sound (``heard_blocks``), and what was changed in words. A section's level
    is found over the whole of it, so one stretch in it can stay thin or loud; the gate reads every 16 beats. With a beat:
    raised where under ``TARGET_DB``. Under a bare voice: raised where under ``SINGER_DB``, cut to it where over
    ``SINGER_TOP_DB``. Raised no further than ``MOST_UP_DB`` in all, and where kicks play no further than their attack and
    the peaks bear; cut no further than ``SINGER_CUT_DB``. A build is left as it is, and so is a stretch the bass hardly plays in. ``rendered``: the latest render, made
    with the levels ``made_at`` (none: as written); ``points`` are turned on its parts."""
    from . import gate              # deferred: it reads this module

    tracks = getattr(rendered, "tracks", None) or {}
    if names[0] not in tracks:
        return points, []
    size, bars = len(rendered.mix), int(score.get("bars") or 0)
    if bars < 2 * EDGE_BARS + BLOCK_BARS:
        return points, []
    def by_bar(moves: list) -> list[float]:
        if not moves:
            return [0.0] * bars
        return [next(db for bar, db, *_ in reversed(moves) if bar <= max(b, moves[0][0])) for b in range(1, bars + 1)]

    level, had = by_bar(points), by_bar(made_at)
    turned, bass = _turned(0, size, rendered, names)
    frames = [min(rendered.at(b), size) for b in range(1, bars + 2)]
    as_set = np.zeros(size)                                    # the dB still to turn the rendered bass by
    for k, (db, done) in enumerate(zip(level, had)):
        as_set[frames[k]:frames[k + 1]] = db - done
    mix = turned(as_set[:, None])
    heard = gate.Song(np.asarray(mix, np.float32), bpm=float(score["bpm"]), scored=True, kicks=kick_seconds(score))
    gain = (turned(20 * np.log10(2.0)) - turned(0.0))          # the bass as it stands in the mix, at 0 dB
    builds = [(s["from"], s["to"]) for s in score.get("sections") or [] if s.get("kind") == "build"]
    out, said = list(level), []
    for a, _ in heard_blocks(heard):              # what plays is read from the score: a held bass can pass for blows in audio
        here = range(a, min(a + BLOCK_BARS, bars))
        if any(x < a + 1 + BLOCK_BARS and y > a + 1 for x, y in builds):
            continue
        beat = _strokes(score, a + 1, a + 1 + BLOCK_BARS) >= A_BEAT or _drum_takes(score, a + 1, a + 1 + BLOCK_BARS)
        x, y = frames[here[0]], frames[here[-1] + 1]
        part = mix[x:y]
        low = gain[x:y] * 10 ** (as_set[x:y, None] / 20)
        t0, t1 = a * heard.bar, a * heard.bar + (y - x) / rendered.rate
        # a bare voice has no kick: one stray blow in the audio must not pick the only window that is read
        kicks = [k - t0 for k in heard.kicks if t0 <= k < t1] if beat else []
        block = lambda extra: part + (10 ** (extra / 20) - 1) * low

        def read(extra: float) -> float:
            return gap_db(block(extra).mean(axis=1), rendered.rate, heard.beat, kicks, 0.0, (y - x) / rendered.rate)

        v = read(0.0)
        most = MOST_UP_DB - max(level[k] for k in here)
        aim = TARGET_DB if beat else SINGER_DB
        louder = v is not None and v < aim and most > 0
        if not louder and (beat or v is None or v <= SINGER_TOP_DB):
            continue
        far = most if louder else min(0.0, -SINGER_CUT_DB - min(level[k] for k in here))
        if abs(read(far) - v) < 1.0:                           # the bass hardly plays here: no level mends it
            continue
        if louder:
            extra = most if read(most) < aim else _halved(0.0, most, lambda e: read(e) < aim)
        else:
            extra = far if read(far) > aim else _halved(far, 0.0, lambda e: read(e) < aim)
        held = ""
        if louder and len(kicks) >= 2:
            at = np.array([int(k * rendered.rate) for k in kicks], int)

            def kept(e: float) -> dict:
                return devices_room.before_kicks(block(e), [(0, y - x)], at, rendered.rate)

            first = kept(0.0)
            floors = (min(ATTACK_FLOOR_DB, first["attack_db"] - 0.2), min(CREST_FLOOR_DB, first["peak_over_average_db"] - 0.2))

            def keeps(e: float) -> bool:
                got = kept(e)
                return got["attack_db"] >= floors[0] and got["peak_over_average_db"] >= floors[1]

            if not keeps(extra):
                extra, held = _halved(0.0, extra, keeps), ", held by the kick and the peaks"
        extra = round(float(extra), 1)
        if abs(extra) < 0.5:
            continue
        for k in here:
            out[k] = round(level[k] + extra, 1) + 0.0
        said.append(f"bars {a + 1} to {a + len(here)}: {extra:+.1f} dB for the low end there, {'a beat' if beat else 'a bare voice'} "
                    f"({v:g} dB under the whole{held})")
    if not said:
        return points, []
    return [[1, out[0]], *([k + 1, db, "hold"] for k, db in enumerate(out) if k and db != out[k - 1])], said


def _name(pc: float) -> str:
    whole = int(pc)
    return NOTE_NAMES[whole % 12] + ("+50" if pc - whole > 0.25 else "")


def tool(material, **span) -> str:
    """from, to: the bass line the studio reads from those song bars, a sixteenth a mark; "bass_line": true in your score writes it low, in two layers ducked by the kick."""
    a, b = int(span["from"]), int(span["to"])
    if not (1 <= a < b <= material.bars + 1 and b - a <= 32):
        raise ValueError(f"from {a} to {b} is not 1 to 32 bars inside 1 to {material.bars + 1}")
    reading = read(material)
    rows = [f"bar {bar}: " + " ".join("." if pc is None else _name(pc) for pc in reading.slots[(bar - 1) * 16:bar * 16])
            for bar in range(a, b)]
    unsure = sorted({k // 16 + 1 for k in range((a - 1) * 16, (b - 1) * 16) if reading.source[k] == "chord"})
    loop = _loop(material, reading)
    rows.append(f"bars where the chords' roots stand in for an unclear bass: {', '.join(map(str, unsure)) or 'none'}")
    rows.append(f"a section with no take of the song loops song bars {loop[0]} to {loop[0] + loop[1]} (\"loop\" changes it). "
                f"Shapes by section (\"shape\"): {', '.join(SHAPES)}. A section is left without bass when its \"why\" says \"no bass\".")
    return "\n".join(rows)


# ------------------------------------------------------------------------------------------------- what is left between the kicks
# the room before the kicks as the gate reads it (``devices_room``): 100 ms under 120 Hz against the section's own average
ROOM_AIM_DB, ROOM_OTHER_DB = -3.0, -4.5     # a drop (the gate: 6.5 a remark, 7 a fault, aim about 3); other sections lighter
TARGET_DB = -9.5                            # the low end between the kicks under the whole: 2.5 dB inside the limit of 12
ROOM_LEAST_DB = -6.0                        # where a floor is already broken as written: only out of the gate's fault
ATTACK_FLOOR_DB, CREST_FLOOR_DB = render_loud.LEAST_ATTACK_DB, 9.0      # the bass is not raised past what the kick keeps
BESIDE_HZ = (36.0, 141.0)                   # with the kick: the bass at most ``kick_choice.BASS_UNDER_DB`` under it there
FOLLOWS = 0.85                    # without the parts: a whole section's reading moves this far for 1 dB of bass
CHECK_DB = 4.0                    # a move this large is rendered again: the master answers it, which the parts cannot tell
SPARE_DB = 2.0                    # a reading this little over its aim on the second render is left alone
MOST_UP_DB, MOST_DOWN_DB = 12.0, 12.0
HEARD_DB = -10.0                  # where a beat sounds, a kick or other drums: the lead's aim
SINGER_DB, SINGER_TOP_DB = -14.0, -12.0      # under a bare voice (released: -14 to -19): the aim, and never more bass than this
SINGER_CUT_DB = 24.0              # for which the bass may be cut further than elsewhere
BLOCK_BARS, EDGE_BARS = 4, 8      # the low end is held every 16 beats, not in the first and last 8 bars
HOLE_DB = 12.0                    # sixteen beats this far under the loud bars are a hole: nothing is held there
A_BEAT = 2                        # strokes a bar that make a beat, as the checks count
LOWS_OUT_HZ, OFF_DB = 100.0, -50.0           # a high-pass this high, or a level this low, and a build's bass is gone
AFTER_KICK = 1 / 2                # of a beat: this long after a kick is the kick's and its tail's
BAND = gate.SUB_HZ                # one band for the tool, the check and the gate
ENOUGH_DB = -gate.BASS_DB          # the gate holds what a released remix keeps between the kicks


def _band_share(mix: np.ndarray, rate: int, spans: list, whole_from: int, whole_to: int) -> float | None:
    """dB of the ``BAND`` in ``spans`` (frame pairs, each read on its own under a Hann window) against the whole."""
    gaps = []
    for start, end in spans:
        if end - start < 0.05 * rate:
            continue
        window = np.hanning(end - start)
        nfft = max(1 << 14, end - start)
        power = np.abs(np.fft.rfft(mix[start:end] * window, nfft)) ** 2
        f = np.fft.rfftfreq(nfft, 1 / rate)
        gaps.append(2 * power[(f >= BAND[0]) & (f < BAND[1])].sum() / (nfft * np.sum(window ** 2)))
    if not gaps:
        return None
    whole = np.mean(mix[whole_from:whole_to] ** 2)
    return round(float(10 * np.log10(np.mean(gaps) / (whole + 1e-20) + 1e-20)), 1)


def _whole_section(score: dict, rendered, a: float, b: float) -> float | None:
    """A section without a kick: its low end against the whole of it, read two beats at a time."""
    mix = np.asarray(rendered.mix, np.float64).mean(axis=1)
    first, last = rendered.at(a), min(rendered.at(b), len(mix))
    step = int(2 * 60.0 / score["bpm"] * rendered.rate)
    return _band_share(mix, rendered.rate, [(x, min(x + step, last)) for x in range(first, last, step)], first, last)


def gap_db(mono: np.ndarray, rate: int, beat_s: float, kicks: list, from_s: float, to_s: float) -> float | None:
    """dB of ``BAND`` under the whole of a stretch, kicks and all, in the gaps from ``AFTER_KICK`` of a beat after each kick (seconds)
    to the next one; without a kick in it, read two beats at a time. Fewer than one kick a bar is none: one or two stray
    blows would pick the only windows read. The one reading of the low end: this tool and the checks."""
    first, last = int(from_s * rate), min(int(to_s * rate), len(mono))
    here = [k for k in kicks if from_s - 1e-6 <= k < to_s]
    if len(here) < (to_s - from_s) / (4 * beat_s) - 1e-6:
        here = []
    spans = []
    for kick, after in zip(here, [*here[1:], to_s]):
        start = int(round(kick * rate)) + int(AFTER_KICK * beat_s * rate)
        spans.append((start, min(int(round(after * rate)), start + int(2 * beat_s * rate), len(mono))))          # a long gap: its start
    if not here:
        step = int(2 * beat_s * rate)
        spans = [(x, min(x + step, last)) for x in range(first, last, step)]
    return _band_share(mono, rate, spans, first, last)


def between_kicks(score: dict, rendered) -> dict[str, float]:
    """``{section: dB}`` for each section with a kick: the the ``BAND`` of the mix in the gaps, from half a beat after a kick
    to the next one, against the whole section, kicks and all. Each gap is read on its own (a Hann window and its
    spectrum), so nothing of the kick smears into it. With no bass a section reads 14 dB under or lower (songs 66 and 99);
    a note at 65 Hz or higher (C2 to Eb2) lies over this band and counts little."""
    mix = np.asarray(rendered.mix, np.float64).mean(axis=1)
    beat = 60.0 / score["bpm"]
    kicks = _kicks(score)
    out = {}
    at = lambda bar: rendered.at(bar) / rendered.rate
    for section in score.get("sections") or []:
        a, b = section["from"], section["to"]
        here = [k for k in kicks if a - 1e-6 <= k < b]
        if here and (db := gap_db(mix, rendered.rate, beat, [at(k) for k in here], at(a), at(b))) is not None:
            out[section["name"]] = db
    return out


def blocks(path: str, bpm: float | None = None) -> str:
    """One finished file read as the gate's ``running_bass`` reads it, every 16 beats of it in words: for a proof that a
    change of the reading leaves releases where they were."""
    from pathlib import Path

    from . import gate          # deferred: it reads this module

    song = gate.Song(gate.read(path), bpm=bpm, path=str(path))
    rows = []
    for a, beaten in heard_blocks(song):
        if (v := song.between(a, a + BLOCK_BARS)) is None:
            continue
        t0, t1 = song.t0 + a * song.bar, song.t0 + (a + BLOCK_BARS) * song.bar
        blows = sum(t0 - 0.07 <= k < t1 - 0.07 for k in song.kicks) / BLOCK_BARS
        thin = v - (gate.BASS_DB if beaten else gate.SUNG_BASS_DB) < -3
        rows.append((a, beaten, v, blows, thin))
    rule = gate.running_bass(song)
    count = sum(row[4] for row in rows)
    head = (f"== {Path(path).name}: {song.bpm:.1f} BPM, running_bass {rule.value} ({rule.verdict}), thin share "
            f"{count / max(len(rows), 1):.0%}, blows a bar found {len(song.kicks) / max(song.bars, 1):.1f} over the file")
    return "\n".join([head, *[f"   bars {a + 1}-{a + BLOCK_BARS}: {'beat' if beaten else 'no beat'} {v:.1f} dB, {blows:.1f} blows a bar"
                               f"{'  thin' if thin else ''}" for a, beaten, v, blows, thin in rows]])


BACK_BARS = 32          # how far back from a drop the room without low end is looked for
GONE_DB, AT_ONCE_DB = 5.0, 8.0          # low end gone: this far under the drop's; gone at once: a fall this large in one bar


def drops_read(path: str, bpm: float | None = None, drop: list | None = None) -> str:
    """One finished file's drops, in numbers: how many bars before each the low end (under 120 Hz) and the kicks are gone,
    whether the low end is cut or falls, and what 200 to 2000 Hz does meanwhile (held: a filter; gone too: the part)."""
    from pathlib import Path

    from scipy.signal import butter, sosfiltfilt

    from . import gate          # deferred: it reads this module

    song = gate.Song(gate.read(path), bpm, drop[0] if drop else None, str(path), scored=bool(drop and drop[0] is not None and bpm))
    mid = sosfiltfilt(butter(4, [200.0, 2000.0], "bandpass", fs=gate.RATE, output="sos"), song.mono)
    found = song.drops(drop) if drop else song.drops(None)
    out = [f"== {Path(path).name}: {song.bpm:.1f} BPM, {len(found)} drop(s)"]
    for first, after in found:
        there = {name: float(np.median([song.level(x, k, k + 1) for k in range(first, after)])) for name, x in (("low", song.low), ("mid", mid))}
        back = [k for k in range(first - 1, max(first - 1 - BACK_BARS, -1), -1)]
        low = [song.level(song.low, k, k + 1) - there["low"] for k in back]
        middle = [song.level(mid, k, k + 1) - there["mid"] for k in back]
        blows = [int(((song.kicks >= song.t0 + k * song.bar - 0.07) & (song.kicks < song.t0 + (k + 1) * song.bar - 0.07)).sum()) for k in back]

        def gone(flags: list) -> int:          # bars back from the drop, one bar of a fill allowed
            n = 0
            while n < len(flags) and (flags[n] or n + 1 < len(flags) and flags[n + 1]):
                n += 1
            return n

        lows, kicks = gone([v <= -GONE_DB for v in low]), gone([b < 2 for b in blows])
        how = "-"
        if 0 < lows < len(low):
            how = "at once" if low[lows] - low[lows - 1] >= AT_ONCE_DB else "falling"
        held = float(np.median(middle[:lows])) if lows else 0.0
        show = lambda values: " ".join(f"{v:.0f}" for v in reversed(values[:max(lows, kicks, 4) + 2]))
        out += [f"   drop at bar {first + 1}: lows out {lows} bars, kicks out {kicks} bars, the lows leave {how}, 200-2000 Hz meanwhile "
                f"{held:.0f} dB against the drop", f"      low   {show(low)}", f"      mid   {show(middle)}", f"      blows {show(blows)}"]
    return "\n".join(out)


def main(argv: list[str]) -> int:
    from pathlib import Path

    from . import agent, render

    if argv[:1] == ["drops"]:
        rest, bpm, drop = argv[1:], None, None
        if rest[:1] == ["--bpm"]:
            bpm, rest = float(rest[1]), rest[2:]
        if rest[:1] == ["--drop"]:
            drop, rest = [], rest[1:]
            while rest and rest[0].replace(".", "", 1).isdigit():
                drop, rest = [*drop, float(rest[0])], rest[1:]
        for path in rest:
            print(drops_read(path, bpm, drop))
        return 0 if rest else 2
    if argv[:1] == ["blocks"]:
        rest, bpm = argv[1:], None
        if rest[:1] == ["--bpm"]:
            bpm, rest = float(rest[1]), rest[2:]
        for path in rest:
            print(blocks(path, bpm))
        return 0 if rest else 2
    if len(argv) != 3 or argv[0] != "measure":
        print(__doc__)
        return 2
    material = agent.load(argv[1])
    score = agent.written_out({**json.loads(Path(argv[2]).read_text(encoding="utf-8")), "bass_line": True}, material)
    got = between_kicks(score, render.render(score, material))
    for name, db in got.items():
        print(f"{name}: {db:g} dB{'' if db >= -ENOUGH_DB else '  TOO LOW'}")
    print("\n".join([*line(score, material)[1], *[t["why"] for t in score["tracks"] if t.get("name") == OWN[0] and "why" in t]]))
    return int(any(db < -ENOUGH_DB for db in got.values()))


if __name__ == "__main__":
    import sys

    raise SystemExit(main(sys.argv[1:]))
