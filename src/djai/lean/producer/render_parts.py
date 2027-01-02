"""What a score asks of each track, as frames: hits and notes with their sample, takes of the song, lanes of the moves.

A place in the remix is a bar (from 1, fractions allowed); its frame is ``round`` of its time, each place on its own, so
nothing drifts. The shape of a move's point says how the way TO it goes (``score``'s example: a high-pass sweeps up, holds,
and is gone on the 1).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, replace

import numpy as np

from . import doubling, score as sc

JUMP_S = 0.005                  # a jump of a move takes this long and ends on its place
SHAPES = {"linear": lambda u: u, "scurve": lambda u: u * u * (3 - 2 * u), "slow": lambda u: u * u,
          "fast": lambda u: u * (2 - u), "hold": lambda u: np.zeros_like(u)}


class RenderError(ValueError):
    """The score cannot be rendered; the message names the track or the effect."""


@dataclass(frozen=True)
class Clock:
    bpm: float
    rate: int = 44100

    def frame(self, bar: float) -> int:
        return int(round((bar - 1) * 240.0 * self.rate / self.bpm))

    def frames_of_beats(self, beats: float) -> int:
        return int(round(beats * 60.0 * self.rate / self.bpm))

    def bar_of(self, frame: int) -> float:
        return 1 + frame * self.bpm / (240.0 * self.rate)


@dataclass(frozen=True)
class Note:
    start: int                  # frame
    length: float               # seconds the key is held
    pitch: float                # MIDI; 0 for a drum
    velocity: float
    semis: float = 0.0          # a single hit played this many semitones higher or lower


def swung(pos: float, swing: float, groove: tuple = ()) -> float:
    """``pos`` (bars from 0) moved late by ``swing`` sixteenths when it is the second of two sixteenths, and by the
    ``groove`` offset of its sixteenth (16 numbers, in sixteenths)."""
    step = pos * sc.STEPS
    near = round(step)
    if abs(step - near) > 1e-6:
        return pos
    late = (swing if near % 2 else 0.0) + (groove[near % sc.STEPS] if groove else 0.0)
    return pos + late / sc.STEPS


def _clip(clock: Clock, rows: list, bars: int, first: float, until: float, swing: float, groove: tuple) -> list[tuple]:
    """``rows``: (bar, step, length in sixteenths, pitch, velocity, semitones) of a clip ``bars`` long, repeated from
    ``first`` to ``until`` (bars from 0): ``(note, written start, written end)``, the last two in bars."""
    out = []
    for r in range(int(math.ceil((until - first) / bars - 1e-9))):
        for bar, step, length, pitch, velocity, semis in rows:
            pos = first + r * bars + (bar - 1) + (step - 1) / sc.STEPS
            if pos >= until - 1e-9:
                continue
            held = min(length / sc.STEPS, until - pos)
            seconds = (clock.frame(pos + held + 1) - clock.frame(pos + 1)) / clock.rate
            # a drummer who is early on the first beat cannot be early on the remix's first sample
            note = Note(max(clock.frame(swung(pos, swing, groove) + 1), 0), seconds, pitch, velocity, semis)
            out.append((note, pos, pos + held))
    return out


def _field(note, name: str, index: int, default=None):
    """A tune's note may be a list as the score writes it, a dict or an object."""
    if isinstance(note, dict):
        return note.get(name, default)
    if hasattr(note, name):
        return getattr(note, name)
    return note[index] if index < len(note) else default


def tune_rows(tune) -> list[tuple]:
    return [(float(_field(n, "bar", 0)), float(_field(n, "step", 1)), float(_field(n, "length", 2)),
             sc.midi(_field(n, "pitch", 3)), float(_field(n, "velocity", 4, 0.8))) for n in tune.notes]


def simplified(rows: list[tuple]) -> list[tuple]:
    """The long and strong notes: at least half the median of length x velocity, a note on a beat counting half as much again."""
    if not rows:
        return rows
    weight = [length * velocity * (1.5 if (step - 1) % 4 < 1e-6 else 1.0) for _, step, length, _, velocity in rows]
    half = float(np.median(weight))
    return [r for r, w in zip(rows, weight) if w >= half - 1e-9]


_KEY = re.compile(r"^\s*([A-G])([#b]?)\s*(.*)$")


def signature(key: str | None) -> int | None:
    """The pitch class of the major scale with the same notes as ``key`` ("A minor" -> 0, "8A" -> 0); None when unread."""
    if not isinstance(key, str) or not key.strip():
        return None
    if m := re.match(r"^\s*(\d{1,2})([AB])\b", key):             # Camelot: 8B is C major, one step is a fifth
        return ((int(m[1]) - 8) * 7) % 12
    if not (m := _KEY.match(key)):
        return None
    pc = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[m[1]] + {"#": 1, "b": -1, "": 0}[m[2]]
    mode = m[3].strip().lower()
    minor = mode.startswith("min") or mode == "m" or any(w in mode for w in ("kurd", "nahawand", "aeolian"))
    return (pc + (3 if minor else 0)) % 12


def transposition(song_key: str | None, new_key: str | None) -> int:
    """Semitones from the song's key to the remix's, -6 to 5; 0 when either is not read."""
    a, b = signature(song_key), signature(new_key)
    return 0 if a is None or b is None else (b - a + 6) % 12 - 6


def notes_of(track: dict, sound, score: dict, material, clock: Clock, *, tuned: bool = True, groove: tuple = ()) -> list[Note]:
    """Every hit or note of a sound's track in the order they start. ``tuned``: the sound is new and takes the score's
    ``cents``; a chop of the song already has the singer's tuning. ``groove``: where the song's drummer puts each
    sixteenth (in sixteenths), taken as far as the track's ``groove`` says."""
    swing = float(track.get("swing", 0))
    groove = tuple(float(track.get("groove", 0)) * g for g in groove) if track.get("groove") else ()
    cents = float(score.get("cents", 0)) / 100 if tuned else 0.0
    out: list[tuple] = []
    for play in track.get("play") or []:
        first, until = float(play["from"]) - 1, float(play["to"]) - 1
        if "pattern" in play:
            length = str(play["pattern"]).count("|") + 1
            rows = [(bar + 1, step + 1, 1, 0.0, velocity, 0.0) for bar, step, velocity in sc.hits(play["pattern"])]
        elif "hits" in play:
            length = play["bars"]
            rows = [(h[0], h[1], 1, 0.0, h[2], float(h[3]) if len(h) > 3 else 0.0) for h in play["hits"] if h[2] > 0]
        elif "notes" in play:
            length = play["bars"]
            rows = [(n[0], n[1], n[2], sc.midi(n[3]) + cents, n[4] if len(n) > 4 else 0.8, 0.0) for n in play["notes"]]
        elif "hook" in play:
            from . import instrument_fit           # deferred: it reads every instrument

            if instrument_fit.hook_of(material) is None:
                raise RenderError(f"track {track['name']!r}: the song has no sung hook")
            how = {"octave": int(play.get("octave", 0))}
            shift = float(play.get("pitch", 0))
            made = (instrument_fit.gaps(material, how, play["song"], play["from"], semitones=shift) if play["hook"] == "gaps"
                    else instrument_fit.lead(material, how, play["from"], play["to"], semitones=shift))
            length = made["bars"] if made else 1
            rows = [(n[0], n[1], n[2], sc.midi(n[3]) + cents, n[4], 0.0) for n in made["notes"]] if made else []
        elif "under" in play:
            a, b = play["song"]
            length = max(int(math.ceil(b - a - 1e-9)), 1)
            shift = float(play.get("pitch", 0)) + 12 * float(play.get("octave", 0))
            rows = [(*r[:3], r[3] + shift, *r[4:]) for r in doubling.rows(material, a, b)]
            if sound is not None:
                rows = [(*r[:3], _into(r[3], sound.low, sound.high), *r[4:]) for r in rows]
        else:
            tune = material.tunes.get(play["tune"])
            if tune is None:
                raise RenderError(f"track {track['name']!r}: the song has no tune {play['tune']!r}")
            length = max(int(math.ceil(float(tune.bars) - 1e-9)), 1)
            rows = tune_rows(tune)
            if play.get("simple"):
                rows = simplified(rows)
            # a tune's pitches are written against the song's own tuning, as a score's are: the same ``cents`` brings them to it
            shift = transposition(getattr(material, "key", None), score.get("key")) + 12 * float(play.get("octave", 0)) + cents
            rows = [(bar, step, long, pitch + shift, velocity, 0.0) for bar, step, long, pitch, velocity in rows]
            if sound is not None and sound.kind == "notes":
                rows = [(*r[:3], _into(r[3], sound.low, sound.high), *r[4:]) for r in rows]
        out += _clip(clock, rows, length, first, until, swing, groove)
    notes = _no_new_slides(out, clock) if sound is None or sound.kind == "notes" else [note for note, _, _ in out]
    if late := int(round(float(track.get("nudge_ms", 0)) * clock.rate / 1000)):      # the whole track later, or earlier
        notes = [replace(n, start=max(n.start + late, 0)) for n in notes]
    return sorted(notes, key=lambda n: (n.start, n.pitch))


def _no_new_slides(placed: list[tuple], clock: Clock) -> list[Note]:
    """A bass slides where a note begins before the one before it has ended. Swing and groove move starts: a note that
    was written to end by the next one's start still does."""
    placed = sorted(placed, key=lambda p: (p[1], p[0].pitch))
    out, k = [], 0
    for i, (note, start, end) in enumerate(placed):
        k = max(k, i + 1)
        while k < len(placed) and placed[k][1] <= start + 1e-9:       # the next written start after this one's (not its chord)
            k += 1
        if k < len(placed) and end <= placed[k][1] + 1e-9:
            room = (placed[k][0].start - note.start) / clock.rate
            if 0 < room < note.length:
                note = replace(note, length=room)
        out.append(note)
    return out


def drummer(drums: np.ndarray, clock: Clock) -> tuple:
    """Where the drummer of ``drums`` (the song's own drum part, from its bar 1, at the clock's tempo) puts each of the
    sixteen sixteenths: the median distance of the hits from the grid, in sixteenths; 0 where fewer than 8 bars hit
    there. A hit is where the level climbs fastest."""
    hop = max(int(0.001 * clock.rate), 1)
    n = len(drums) // hop
    if n < 2:
        return ()
    level = np.sqrt(np.mean(np.square(drums[:n * hop], dtype=np.float32).reshape(n, -1), axis=1))
    rise = np.maximum(np.diff(level, prepend=level[:1]), 0)
    if rise.max(initial=0) <= 1e-5:
        return ()
    sixteenth = 15.0 * clock.rate / clock.bpm
    far: list[list[float]] = [[] for _ in range(sc.STEPS)]
    threshold = 0.3 * float(np.percentile(rise[rise > 0], 99))
    for i in np.flatnonzero((rise[1:-1] >= rise[:-2]) & (rise[1:-1] > rise[2:]) & (rise[1:-1] > threshold)) + 1:
        at = i * hop / sixteenth
        off = at - round(at)
        if abs(off) <= 0.35:
            far[round(at) % sc.STEPS].append(off)
    return tuple(float(np.median(f)) if len(f) >= 8 else 0.0 for f in far)


def _into(pitch: float, low: float, high: float) -> float:
    """``pitch`` moved by octaves into the sound's range."""
    while pitch < low and pitch + 12 <= high:
        pitch += 12
    while pitch > high and pitch - 12 >= low:
        pitch -= 12
    return pitch


def envelope(points: list, a: int, b: int, clock: Clock, *, hz: bool = False) -> np.ndarray:
    """Values of a move for the frames [a, b): held before the first point and after the last, the way to each point in its
    shape; points on one place and "hold" jump over ``JUMP_S``, ending there. ``hz`` moves evenly in pitch."""
    at = [clock.frame(float(p[0])) for p in points]
    out = np.empty(b - a)
    out[:] = float(points[0][1])
    jump = max(int(JUMP_S * clock.rate), 1)
    for i in range(1, len(points)):
        v0, v1 = float(points[i - 1][1]), float(points[i][1])
        shape = points[i][2] if len(points[i]) > 2 else "linear"
        f0, f1 = at[i - 1], at[i]
        if shape == "hold" or f1 <= f0:                       # stays, then jumps: a short ramp ending on the place
            lo, hi = max(f1 - jump, f0, a), min(f1, b)
            if lo > a:
                out[max(f0, a) - a:lo - a] = v0
        else:
            lo, hi = max(f0, a), min(f1, b)
        if hi > lo:
            ramp = shape == "hold" or f1 <= f0
            start = f1 - jump if ramp else f0
            u = (np.arange(lo, hi) - start) / max((jump if ramp else f1 - f0), 1)
            u = np.clip(u, 0, 1) if ramp else SHAPES[shape](u)
            out[lo - a:hi - a] = v0 * (v1 / v0) ** u if hz and v0 > 0 and v1 > 0 else v0 + (v1 - v0) * u
        if f1 < b:
            out[max(f1, a) - a:] = v1
    return out


def silences(score: dict, name: str | None, clock: Clock, total: int) -> tuple[tuple[int, int], ...]:
    """The frames in which ``name`` (a track, or None: an effect) is silent, in order and joined."""
    spans = sorted((clock.frame(float(f["from"])), min(clock.frame(float(f["to"])), total)) for f in score.get("fx") or []
                   if f.get("kind") == "silence" and (name is None or name not in (f.get("but") or [])))
    out: list[list[int]] = []
    for a, b in spans:
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        elif b > a:
            out.append([a, b])
    return tuple((a, b) for a, b in out)
