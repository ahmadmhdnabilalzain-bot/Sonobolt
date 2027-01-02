"""Loops and chops of the singer for drops and builds (DJAI-713, row 10): which line carries a drop, and in what shape.

``lines``    every stretch between two breaths that is short enough to loop, with what speaks for it
``ranked``   the best of them that do not overlap, best first, each with its reasons and its words
``shapes``   a line as score fragments (``tracks``, ``chops``): for a drop and for the build into it
``tool``     the agent's one tool: the lines with their reasons, or one line in one shape as JSON he can copy

A line begins and ends where the singer breathes (``voice.cut_points``), so no word is cut; only the shapes that ask for it
(a halved line, chopped syllables, loops of a beat or less) cut inside one, where a syllable begins. Every cut is faded.
The key is the song's own; a lower copy is only ever an effect under the real voice.

Places are song bars for what is taken and remix bars for where it goes; ``drop`` is the remix bar the drop begins on.

The ranking is by what can be read, in this order of weight: no word cut at an end (a line that cuts one is not offered),
sung again elsewhere in the song, in a chorus or on the hook, little music leaking round it, a steady pitch where it would
be chopped, a length that sits in 1, 2 or 4 bars, a start on a beat or its "and". No listening model orders anything:
it failed as a judge (1 January 2027); the producer chooses among the best five, whose words he can read.

    python -m djai.lean.producer.voice_loops SONG_FOLDER        # the best five of a song folder (--no-words for a log)

Limits: readings of a separated voice, not taste; a hook sung once and plainly can rank under a lesser line that repeats.
Nothing here has been heard.
"""
from __future__ import annotations

import difflib
import json
import math
import re
import sys

import numpy as np

from ..booth import sections as section_file
from . import sound_registry, voice, voice_tune

SHORTEST, LONGEST = 0.5, 4.25            # a line in song bars
# the weights fall in the order the lead gave (1 January 2027); the beat and the strength of the voice settle near ties
TIE = 0.5                          # scores this near are no difference: the hook goes first, then what returns most
WEIGHTS = {"comes back": 3.0, "hook": 2.5, "clean": 2.0, "steady": 1.5, "fits": 1.25, "on the beat": 1.0, "strong": 0.5}
# recorded instruments that may answer the singer, the first one there is; never a synth lead
ANSWERS = ("piano.house", "keys.house_piano", "piano.grand", "guitar.electric", "wind.flute", "mallet.marimba", "brass.stabs")
BUILDS = (8, 16)                # bars: a build is never shorter (the owner: "the buildup loop is very short")
SHAPES = ("whole then halved", "straight", "call and answer", "every 8 bars", "turn", "pickup", "answered by the hook",
          "chopped syllables", "held word", "build")
PIECE = (1.3, 2.25)                # bars: the longest "one bar" piece of the released shapes; 2 where no shorter one exists
STRAIGHT = 16                      # bars the singer sings on in "straight"


def _bar(song, frame: float) -> float:
    return (frame - song.beat0) / (4 * 60.0 * voice.RATE / song.bpm) + 1


def _hooks(material) -> list[tuple[float, float]]:
    """Song bars where the material says the song's hook or chorus is."""
    out = []
    for name in ("sung", "hook"):
        tune = (getattr(material, "tunes", None) or {}).get(name)
        if tune is not None:
            out += [(float(a), float(a) + tune.bars) for a in tune.where]
    return out + [(s["from"], s["to"]) for s in getattr(material, "sections", []) if s.get("kind") == "chorus"]


def _same(one: np.ndarray, two: np.ndarray) -> float:
    """How alike two pitch runs are: of the moments either sings, the share where both sing within 0.8 semitones."""
    n = min(len(one), len(two))
    a, b = one[:n], two[:n]
    either = ~np.isnan(a) | ~np.isnan(b)
    return float(np.sum(np.abs(a - b)[either] < 0.8) / either.sum()) if either.any() else 0.0


def _returns(tune: np.ndarray, first: int, length: int, step: float) -> list[int]:
    """The other places (in 10 ms frames) where the line at ``first`` comes back, looked for a whole number of beats away."""
    line, out = tune[first:first + length], []
    for k in range(int(-first / step), int((len(tune) - first - length) / step) + 1):
        at = first + int(round(k * step))
        if abs(at - first) < length or (out and at - out[-1] < length):
            continue
        near = max(_same(line, tune[max(at + d, 0):max(at + d, 0) + length]) for d in (-6, -3, 0, 3, 6))
        if near > 0.55:
            out.append(at)
    return out


def lines(song, material=None) -> list[dict]:
    """``{"from", "to" (song bars), "score", "why": [...]}`` of every line between breaths that can be looped."""
    x, sung, onsets = voice._kept(song, "voice")
    raw = voice.read_part(song, "voice", 0, len(x))
    tune = voice_tune.pitches(x)
    hop, beat = voice._s(0.01), 60.0 * voice.RATE / song.bpm
    quiet = voice.hush(x)
    level = voice._blocks(x.mean(axis=1), hop)
    left = voice._blocks(raw.mean(axis=1), hop)
    loud = float(np.percentile(level[level > 1e-4], 90)) if (level > 1e-4).any() else 1.0
    usual, marks_ = set(voice.cut_points(song)), voice.breaks(song, LONGEST)                      # every end is in a pause
    cuts = [int(round(song.beat0 + (bar - 1) * 4 * beat)) for bar in marks_]
    short = {cut for cut, bar in zip(cuts, marks_) if bar not in usual}
    hooks, out, back, spoken = _hooks(material), [], {}, sentences(song)
    notes = [(p, q, m) for p, q, m in voice_tune.held(x)]
    for i, a in enumerate(cuts):
        for b in cuts[i + 1:]:
            if (b - a) / (4 * beat) > LONGEST:
                break
            inside = [(max(s, a), min(e, b)) for s, e in sung if e > a and s < b]
            if not inside or inside[-1][1] - inside[0][0] < SHORTEST * 4 * beat:
                continue
            s, e = inside[0][0], inside[-1][1]
            i0, i1 = s // hop, e // hop
            there = ~quiet[i0:i1]
            why, marks = [], {}
            loudness = 20 * math.log10(float(np.percentile(level[i0:i1][there], 75)) / loud + 1e-9) if there.any() else -60
            marks["strong"] = float(np.clip((loudness + 9) / 8, 0, 1))
            clear = float(np.mean(~np.isnan(tune[i0:i1][there]))) if there.any() else 0.0
            steady = sum(max(0, min(q, e) - max(p, s)) for p, q, _ in notes) / max(float(there.sum() * hop), 1.0)
            marks["steady"] = float(np.clip(steady / 0.5, 0, 1))                 # what a chop or a held word is cut from
            around = slice(max((a - int(4 * beat)) // hop, 0), (b + int(4 * beat)) // hop)
            gaps = left[around][quiet[around]]
            leak = 20 * math.log10(float(np.median(gaps)) / loud + 1e-9) if len(gaps) else -90.0
            marks["clean"] = float(np.clip((-30 - leak) / 20, 0, 1))
            bars = (e - s) / (4 * beat)
            fits = next((n for n in (1, 2, 4) if 0.7 * n <= bars <= (1 + voice.WHOLE) * n), None)
            marks["fits"] = 1.0 if fits else 0.0
            here = onsets[(onsets >= s - voice._s(0.08)) & (onsets < s + voice._s(0.3))]
            start = float(here[0]) if len(here) else float(s)
            off = ((start - song.beat0) / beat) % 1
            away = min(off, 1 - off)                                   # beats from the nearest beat; 0.5 is its "and"
            marks["on the beat"] = 1.0 if away < 0.15 else 0.5 if away > 0.35 else 0.0
            # the same search for lines that begin together and are about as long
            key = (i0 // 25, (i1 - i0) // 50)
            if key not in back:
                back[key] = _returns(tune, i0, i1 - i0, beat / hop) if clear > 0.25 else []
            marks["comes back"] = min(len(back[key]) / 2, 1.0) * min(bars / 1.5, 1.0)        # a short scrap comes back by luck
            one, two = _bar(song, a), _bar(song, b)
            marks["hook"] = float(any(min(two, h1) - max(one, h0) > 0.5 * (two - one) for h0, h1 in hooks))
            why.append(f"returns {len(back[key])} more times (bar {', '.join(f'{_bar(song, k * hop):.0f}' for k in back[key][:4])})"
                       if back[key] else "sung once")
            if marks["hook"]:
                why.append("in a chorus or on the hook")
            if piece := _sentence(spoken, one, two):
                why.append(piece)
            why += [said for mark, least, said in (("clean", 0.6, "no music leaking round it"), ("steady", 0.6, "steady notes to chop"),
                                                   ("strong", 0.7, "sung strongly")) if marks[mark] >= least]
            why.append(f"{bars:.1f} bars" + (f", sits in {fits}" if fits else ""))
            if a in short or b in short:
                why.append("an end is at a short breath of a singer who hardly stops: hear that no word is cut")
            why.append({1.0: "starts on the beat", 0.5: "starts on the \"and\" of a beat", 0.0: "starts off the eighths"}[marks["on the beat"]])
            out.append({"from": round(one, 3), "to": round(two, 3), "start": round(_bar(song, start), 3), "words": words_in(song, one, two),
                        "hook": bool(marks["hook"]), "returns": len(back[key]),
                        "score": round(sum(WEIGHTS[k] * v for k, v in marks.items()), 2), "why": why})
    return out


HEARD = "loops_heard.json"     # in the song folder: how many of a line's timed words a listener made out


def sentences(song) -> list[tuple[float, float]]:
    """Where each sentence of the text stands, in song bars: the lyric lines of ``structure.json``; without them the words
    parted at a full stop, a question or exclamation mark, or half a second of quiet; [] where the folder has no words."""
    data = section_file.read(song.folder) if song.folder else None
    found = [(line["start_s"], line["end_s"]) for s in (data or {}).get("sections", []) for line in s["lines"]]
    if not found:
        open_ = False
        for w in voice.words_of(song.folder) or [] if song.folder else []:
            if open_ and w["start"] - found[-1][1] < 0.5:
                found[-1] = (found[-1][0], w["end"])
            else:
                found.append((w["start"], w["end"]))
            open_ = not w.get("word", "").strip().endswith((".", "?", "!"))
    return [(_bar(song, voice._s(a)), _bar(song, voice._s(b))) for a, b in sorted(found)]


def _sentence(spoken: list, a: float, b: float) -> str:
    """Whether song bars ``a`` to ``b`` hold whole sentences; "" where none is known there."""
    inside = [(x, y) for x, y in spoken if min(y, b) - max(x, a) > 0.1]
    if not inside:
        return ""
    return "a piece of a sentence" if any(x < a - 0.1 or y > b + 0.1 for x, y in inside) else "whole sentences" if len(inside) > 1 else "a whole sentence"


def words_in(song, a: float, b: float) -> str:
    """The timed words sung between song bars ``a`` and ``b``; "" where the folder has none."""
    found = voice.words_of(song.folder) if song.folder else None
    return " ".join(w["word"].strip() for w in found or []
                    if a <= _bar(song, voice._s((w["start"] + w["end"]) / 2)) < b and w.get("word", "").strip())


def _plain(text: str) -> list[str]:
    return re.sub(r"[\W_]+", " ", text.lower()).split()


def heard(song, said: list[dict]) -> list[dict]:
    """What a listener made out in ``ranked``'s lines, ``[{"from", "to", "words"}]``: counted against the timed words and kept.
    It only says whether a line is intelligible; it orders nothing."""
    out = []
    for row in said:
        want, got = _plain(words_in(song, row["from"], row["to"])), _plain(row["words"])
        same = sum(m.size for m in difflib.SequenceMatcher(None, want, got, autojunk=False).get_matching_blocks())
        out.append({"from": float(row["from"]), "to": float(row["to"]), "of": len(want), "made_out": same})
    (song.folder / HEARD).write_text(json.dumps(out), encoding="utf-8")
    return out


def _intelligible(song, line: dict) -> str | None:
    path = song.folder / HEARD if song.folder else None
    for row in json.loads(path.read_text(encoding="utf-8")) if path and path.is_file() else []:
        if abs(row["from"] - line["from"]) < 0.1 and abs(row["to"] - line["to"]) < 0.1 and row["of"]:
            return f"a listener made out {row['made_out']} of its {row['of']} words"
    return None


def ranked(song, material=None, n: int = 3) -> list[dict]:
    """The ``n`` best lines that share no more than a quarter with a better one, best first. Among lines within ``TIE`` of
    the best left, one of the hook or chorus goes first, then the one that returns most often."""
    if "_producer_lines" not in song.__dict__:
        song.__dict__["_producer_lines"] = lines(song, material)
    left = sorted(song.__dict__["_producer_lines"], key=lambda found: (-found["score"], found["from"]))
    out: list[dict] = []
    while left and len(out) < n:
        near = [line for line in left if line["score"] >= left[0]["score"] - TIE]
        line = max(near, key=lambda found: (found["hook"], found["returns"], found["score"], -found["from"]))
        higher = left[0]["score"] - line["score"]
        left.remove(line)
        if all(min(line["to"], o["to"]) - max(line["from"], o["from"]) < 0.25 * (line["to"] - line["from"]) for o in out):
            notes = [_intelligible(song, line)]
            if higher > 0:
                notes.append(f"goes before a line scored {higher:.2f} higher: near enough, and this one "
                             + ("is in the hook or chorus" if line["hook"] else "returns more often"))
            out.append({**line, "why": [*line["why"], *filter(None, notes)]})
    return out


ON_BEAT = 0.12                     # beats: a chop's first syllable this near a beat is on it


def on_beat(song, a: float, b: float) -> bool:
    """Does the voice between song bars ``a`` and ``b`` start on a beat (its first syllable within ``ON_BEAT``)? A short
    piece that is played again and again starts on the beat or stays out, else it drags against the kick."""
    lo, hi = song.at(a), song.at(b)
    first = next((o for o in voice._kept(song, "voice")[2] if lo <= o < hi), None)
    if first is None:
        return False
    off = ((first - song.beat0) / (60.0 * voice.RATE / song.bpm)) % 1
    return bool(min(off, 1 - off) <= ON_BEAT)


def pieces(song, line: dict, n: int = 3, material=None) -> list[dict]:
    """Up to ``n`` one-bar pieces: first the best inside ``line``, then the best elsewhere that do not overlap it; two-bar
    ones where the singer never stops within a bar. Only pieces that start on a beat (``on_beat``) and are cut at word edges
    (``voice.cut_clean``)."""
    ranked(song, material, n=1)                                                       # reads the lines once
    every = [p for p in song.__dict__["_producer_lines"] if on_beat(song, p["from"], p["to"]) and voice.cut_clean(song, p["from"], p["to"])]
    longest = next((most for most in PIECE if any(p["to"] - p["from"] <= most for p in every)), 0)
    short = sorted((p for p in every if p["to"] - p["from"] <= longest),
                   key=lambda p: (not p["from"] >= line["from"] - 0.05 or not p["to"] <= line["to"] + 0.05, -p["score"], p["from"]))
    out: list[dict] = []
    for p in short:
        if all(min(p["to"], o["to"]) - max(p["from"], o["from"]) < 0.25 for o in out):
            out.append(p)
        if len(out) == n:
            break
    return out


DRUMS = ("ok", "not read", "unsure", "fault")          # ``take_clean``'s verdicts, best first
STARTS = ("silent", "faded", "through")
ENDS = ("gap", "fall", "between", "through")
SUNG_LEAST = 0.3                   # a piece sung less of its length than this holds no words to loop


def _cuts(song, a: float, b: float) -> dict:
    """How the voice lies at the two cuts of song bars ``a`` to ``b``. ``start``: "silent", else "faded" where a syllable
    begins within ``ON_BEAT`` after the cut (``fade``: those beats, over which the vowel before comes in and is hidden),
    else "through". ``end``: "gap", a vowel's "fall", "between" (sound on one side only), else "through"."""
    lo, hi = song.at(a), song.at(b)
    beat = 60.0 * voice.RATE / song.bpm
    quiet = voice.quiet_of(song, "voice")
    onsets = voice._kept(song, "voice")[2]
    start, fade = "silent", 0.0
    if not voice._quiet(song, lo - voice._s(0.01), lo + voice._s(0.005)):
        first = next((o for o in onsets if lo - voice._s(0.005) <= o <= lo + ON_BEAT * beat), None)
        start, fade = ("through", 0.0) if first is None else ("faded", round(max(float(first - lo), 0.0) / beat, 3))
    if voice._quiet(song, hi - voice._s(0.03), hi):
        end = "gap"
    elif voice._falls(song, int(round(hi))):
        end = "fall"
    else:
        end = "through" if voice.through_singing(quiet, int(round(hi))) else "between"
    return {"start": start, "end": end, "fade": [fade, 0.0]}


def _pauses(song, a: float, b: float) -> list:
    """The singer's last pause at or before song bar ``a`` and first at or after ``b`` (``voice.cut_points``): where a take
    that holds the piece begins and ends in silence. None on a side that has none."""
    spots = voice.cut_points(song)
    return [max((p for p in spots if p <= a + 1 / 64), default=None), min((p for p in spots if p >= b - 1 / 64), default=None)]


def hook_order(material, places: list | None = None) -> list[dict]:
    """Every piece of the hook, each place whole and bar by bar, cleanest first: what a picker tries in this order until
    one serves, never only the first. ``places``: ``(from, to)`` song bars; left out, ``material.hook_places("chop")``.
    ``{"from", "to", "whole", "on_beat", "start", "end", "fade", "drums", "drums_share", "sung", "pause"}``; ``pause``: the
    song bars of the pauses round it, for a take that must begin and end in silence; ``fade`` is the take's
    own ``[in, out]`` in beats, ``sung`` the share of its length the singer sounds. Ordered by: old drums at fault last,
    then pieces sung under ``SUNG_LEAST``; then the song's old drums left in it (``take_clean``, through the hook's
    high-pass), on the beat, the start's cut, the end's, the drums' share, whole before single bars, the earlier. Bars
    where nothing is sung are left out."""
    from . import take_clean

    song = material.song
    quiet = voice.quiet_of(song, "voice")
    out, seen = [], set()
    for a, b in places if places is not None else material.hook_places("chop"):
        a, b = round(float(a), 3), round(float(b), 3)
        singles = [(round(a + k, 3), round(a + k + 1, 3)) for k in range(int(b - a + 1e-6))] if b - a > 1 else []
        for x, y, whole in [(a, b, True), *((x, y, False) for x, y in singles)]:
            span = slice(int(song.at(x)) // voice._s(0.01), int(song.at(y)) // voice._s(0.01))
            if (x, y) in seen or y > song.bars + 1 + 1e-6 or quiet[span].all():
                continue
            seen.add((x, y))
            old = take_clean.take_drums(material, "voice", x, y, take_clean.HOOK_CUT)
            out.append({"from": x, "to": y, "whole": whole, "on_beat": on_beat(song, x, y), **_cuts(song, x, y),
                        "drums": old["state"], "drums_share": max(old.get("share") or 0.0, old.get("quiet_share") or 0.0),
                        "sung": round(float(1 - quiet[span].mean()), 2), "pause": _pauses(song, x, y)})
    return sorted(out, key=lambda p: (p["drums"] == "fault", p["sung"] < SUNG_LEAST, DRUMS.index(p["drums"]), not p["on_beat"], STARTS.index(p["start"]), ENDS.index(p["end"]),
                                      p["drums_share"], not p["whole"], p["from"]))


def _chop(song, bar: float, beats: float) -> dict:
    """The score's chop of the voice from song bar ``bar``, its note read off the cut."""
    a = int(round(song.at(bar)))
    cut = voice._slice(voice._kept(song, "voice")[0], a, a + int(round(beats * 60.0 * voice.RATE / song.bpm)))
    return {"part": "voice", "from": round(bar, 3), "beats": round(beats, 3), "root": round(voice.note_of(cut) or 60.0, 2)}


def _answer(material, drop: float, length: int) -> dict | None:
    """What answers the singer in "answered by the hook": the song's own hook as it was recorded, else the hook on a recorded
    instrument; None when there is neither (a synth lead does not answer)."""
    tune = (getattr(material, "tunes", None) or {}).get("hook")
    spots = [drop + (2 * k + 1) * length for k in (0, 1)]
    if tune is not None and tune.where:
        bars = min(tune.bars, length)
        return {"name": f"answer_{drop:g}", "part": "melody", "play": [{"take": [tune.where[0], tune.where[0] + bars], "at": at} for at in spots]}
    known = sound_registry.sounds()
    name = next((n for n in ANSWERS if n in known and known[n].ready()), None)
    if name is None or tune is None:
        return None
    return {"name": f"answer_{drop:g}", "sound": name, "play": [{"tune": "hook", "from": at, "to": at + length} for at in spots]}


def _build(note: float, drop: float, bars: int, variant: int, name: str) -> dict:
    """The loop's hits into the drop. Variant 0: a bar, a half, a quarter, an eighth, a quarter of the build each. Variant 1:
    halves, three-three-two, eighths, sixteenths, and nothing on the last beat."""
    stages = (((1, 16),), ((1, 8), (9, 8)), tuple((s, 4) for s in (1, 5, 9, 13)), tuple((s, 2) for s in range(1, 17, 2))) if not variant else \
             (((1, 8), (9, 8)), ((1, 6), (7, 6), (13, 4)), tuple((s, 2) for s in range(1, 17, 2)), tuple((s, 1) for s in range(1, 17)))
    rows = []
    for bar in range(1, bars + 1):
        for step, size in stages[min((bar - 1) * 4 // bars, 3)]:
            if variant and bar == bars and step > 12:
                continue
            rows.append([bar, step, size, note, round(0.6 + 0.4 * (bar - 1 + (step - 1) / 16) / bars, 2)])
    return {"name": name, "sound": f"chop.{name}", "choke": "vox", "play": [{"notes": rows, "bars": bars, "from": drop - bars, "to": drop}]}


def shapes(song, line: dict, drop: float = 33, material=None, bars: int = 8, variant: int = 0) -> dict:
    """``{shape: {"tracks": [...], "chops": {...}}}`` for a ``line`` of ``ranked``, into the drop at remix bar ``drop``. A shape
    that cannot be made of this line is left out. The fragments go into a score as they are: every track and chop name ends
    in the drop's bar, so that two drops do not collide. ``bars`` (8, 16) and ``variant`` (0, 1) are the build's."""
    if bars not in BUILDS:
        raise ValueError(f"a build is {', '.join(map(str, BUILDS))} bars, not {bars}")
    x, _, onsets = voice._kept(song, "voice")
    a, b, start = line["from"], line["to"], line["start"]
    down = math.floor(start + 0.25)                                  # the bar the line belongs to; a pickup leads into it
    lead = a - down
    length = max(math.ceil(b - down - 0.25), 1)                      # bars until it can come again
    track = {"name": f"loop_voice_{drop:g}", "part": "voice", "play": []}
    tag = f"_{drop:g}"

    def takes(at: float, one: float, two: float) -> dict:
        return {"take": [round(one, 3), round(two, 3)], "at": round(max(at + lead, 1), 3), "fade": [0.05, 0.25]}

    said = voice.words(song)
    between = [_bar(song, (end + next_) / 2) for (_, end), (next_, _) in zip(said, said[1:]) if next_ > end]
    inner = [m for m in voice.cut_points(song) + between if a + 0.4 < m < b - 0.4]            # a half ends in a pause, or it is not made
    out: dict = {}

    halves = [takes(drop, a, b), takes(drop + length, a, b)]                   # whole, whole; then the first half twice
    if inner:
        middle = min(inner, key=lambda m: abs(m - (a + b) / 2))
        half = max(math.ceil(middle - down - 0.25), 1)
        halves += [takes(drop + 2 * length + k * half, a, middle) for k in (0, 1)]
    out["whole then halved"] = {"tracks": [{**track, "play": halves}], "chops": {}}

    def sung(plays: list) -> dict:
        return {"tracks": [{**track, "play": plays}], "chops": {}}

    marks = voice.breaks(song, LONGEST)
    on = max((m for m in marks if b - 0.05 <= m <= a + STRAIGHT), default=b)          # the singer sings on, in order
    out["straight"] = sung([takes(drop, a, on)])
    if one := pieces(song, line, material=material):

        def piece(at: float, p: dict) -> dict:
            own = math.floor(p["start"] + 0.25)
            return {"take": [p["from"], p["to"]], "at": round(max(at + p["from"] - own, 1), 3), "fade": [0.05, 0.25]}

        every = 2 * max(1, round(one[0]["to"] - one[0]["from"]))                       # one sung, one free: A A B C
        call = [one[0], one[0], one[min(1, len(one) - 1)], one[-1]]
        out["call and answer"] = sung([piece(drop + every * k, p) for k, p in enumerate(call[:8 // every])])
        out["every 8 bars"] = sung([piece(drop + 8 * k, one[0]) for k in (0, 1)])
        out["turn"] = sung([piece(drop + 7, one[0])])                                  # the only voice of an instrumental drop
        if drop >= 2:
            out["pickup"] = sung([piece(drop - 1, one[0])])

    if answer := _answer(material, drop, length):
        out["answered by the hook"] = {"tracks": [{**track, "play": [takes(drop + 2 * k * length, a, b) for k in (0, 1)]}, answer], "chops": {}}

    beat = 60.0 * voice.RATE / song.bpm
    strong = sorted((o for o in onsets if song.at(a) <= o < song.at(b) - beat / 2),
                    key=lambda o: -float(np.abs(x[o:o + int(beat / 2)]).mean()))
    picked: list[int] = []
    for o in strong:
        if all(abs(o - p) > beat / 2 for p in picked):
            picked.append(int(o))
        if len(picked) == 3:
            break
    if picked:
        chops = {f"syl{k + 1}{tag}": _chop(song, _bar(song, o), 0.75) for k, o in enumerate(sorted(picked))}
        grooves = ("x..x......x.....", "......x.......x.", "............x...")
        out["chopped syllables"] = {"chops": chops, "tracks": [
            {"name": name, "sound": f"chop.{name}", "choke": "vox", "play": [{"pattern": grooves[k], "from": drop, "to": drop + 2 * length}]}
            for k, name in enumerate(chops)]}

    held = [(p, q) for p, q, _ in voice_tune.held(x) if p >= song.at(a) and q <= song.at(b)]
    if held:
        p, q = max(held, key=lambda h: h[1] - h[0])
        name = f"held{tag}"
        chops = {name: _chop(song, _bar(song, p), min((q - p) / beat, 4.0))}
        sixteenths = round(chops[name]["beats"] * 4, 2)
        out["held word"] = {"chops": chops, "tracks": [{
            "name": name, "sound": f"chop.{name}", "sends": {"echo": -6, "hall": -12},
            "play": [{"notes": [[length, 9, min(sixteenths, 8), chops[name]["root"], 0.9]], "bars": length, "from": drop, "to": drop + 4 * length}]}]}

    if drop >= bars + 1:
        first = _bar(song, min((o for o in onsets if abs(o - song.at(start)) < beat / 2), default=song.at(start),
                               key=lambda o: abs(o - song.at(start))))
        name = f"loop{tag}"
        chops = {name: _chop(song, first, 4.0)}
        out["build"] = {"chops": chops, "tracks": [_build(chops[name]["root"], drop, bars, variant, name)]}
    return out


def lower(track: dict, semitones: int = -4, level: float = -10.0) -> dict:
    """A copy of a voice track ``semitones`` down (-5 to -3) and ``level`` dB under it: an effect beneath the real one, never
    instead of it."""
    if not -5 <= semitones <= -3:
        raise ValueError(f"the lower copy sits 3 to 5 semitones under, not {semitones}")
    return {**track, "name": f"{track['name']}_low", "level": level, "play": [{**p, "pitch": semitones} for p in track["play"]]}


def tool(material, line: int = 0, shape: str = "", drop: float = 33, bars: int = 8, variant: int = 0) -> str:
    """The song's best lines for a drop, with reasons (no arguments); with line (1, 2, 3...) and shape ("whole then halved",
    "straight", "call and answer", "every 8 bars", "turn", "pickup", "answered by the hook", "chopped syllables", "held
    word", "build"): the tracks and chops to put into the score, drop at remix
    bar drop; a build is bars (8, 16) long and comes in variant 0 or 1 (give the second build the other one)."""
    found = ranked(material.song, material, n=max(int(line), 5))
    if not found:
        return "no line of this song can be looped: nobody breathes inside a singable length"
    if not line:
        return numbering(material.song) + "\n" + table(found) + "\nAsk again with line, shape (" + ", ".join(SHAPES) + ") and drop."
    if not 1 <= int(line) <= len(found):
        raise ValueError(f"line is 1 to {len(found)}")
    made = shapes(material.song, found[int(line) - 1], float(drop), material, int(bars), int(variant))
    if shape not in made:
        raise ValueError(f"shape is one of {', '.join(made)} for this line")
    return json.dumps(made[shape], separators=(",", ":"))


QUESTION = "Which words do you hear in this clip? Write only the words."


def numbering(song) -> str:
    """How this part counts song bars, in one line: others count from 0."""
    return f"Song bars count from 1: bar 1 starts {song.beat0 / voice.RATE:.3f} s into the song's file."


def table(found: list[dict], words: bool = True) -> str:
    """Lines as the producer reads them, the words first; ``words`` False: without them, for a log that others see."""
    return "LINES FOR A DROP, best first (a take of these cuts no word); choose by the words\n" + "\n".join(
        f"{k}. " + (f"\"{f.get('words') or '(no timed words)'}\" " if words else "") + f"song bars {f['from']:g} to {f['to']:g} (score {f['score']:g}): {'; '.join(f['why'])}"
        for k, f in enumerate(found, 1))


def _on_a_beat(material, bpm: float, part: dict, bars: int):
    """The shape's tracks rendered with a plain beat, ``bars`` long."""
    from . import render

    beat = [{"name": "kick", "sound": "kick.house", "play": [{"pattern": "X...x...x...x...", "from": 1, "to": bars + 1}]},
            {"name": "hat", "sound": "hat.closed", "play": [{"pattern": "..x...x...x...x.", "from": 1, "to": bars + 1}]},
            {"name": "clap", "sound": "clap.house", "play": [{"pattern": "....x.......x...", "from": 1, "to": bars + 1}]}]
    made = {"bpm": bpm, "bars": max(bars, 16), "chops": part["chops"], "tracks": part["tracks"] + beat,
            "sections": [{"name": "a", "kind": "drop", "from": 1, "to": max(bars, 16) + 1, "energy": 1}]}
    out = render.render(made, material)
    return out.mix[:out.at(bars + 1)]


def listening(material, bpm: float, n: int = 4) -> dict:
    """Clips for an ear, made here from the song: ``{"lines": [{"line", "from", "to", "words", "drop", "build"}], "voice":
    [(untouched, cleaned)], "question", "rate"}``. Each line clip is 8 bars on a plain beat at ``bpm``; each voice pair is 8
    bars at the song's own tempo at one loudness. ``question`` is the only one a listening model may be asked (what words it
    hears; ``heard`` counts them); preference is the owner's."""
    song = material.song
    lines = []
    for k, line in enumerate(ranked(song, material, n=n), 1):
        made = shapes(song, line, drop=9, material=material)
        row = {"line": k, "from": line["from"], "to": line["to"], "words": line.get("words", "")}
        for kind, shape, start in (("drop", "whole then halved", 9), ("build", "build", 1)):
            part = made.get(shape)
            if not part:
                continue
            moved = [{**t, "play": [{**p, **({"at": max(p["at"] - start + 1, 1)} if "at" in p else {}),
                                     **({"from": max(p["from"] - start + 1, 1), "to": min(p["to"] - start + 1, 9)} if "from" in p else {})}
                                    for p in t["play"] if p.get("at", p.get("from", 0)) < start + 8]} for t in part["tracks"]]
            if moved and moved[0].get("part") == "voice":                      # only the takes that fit the 8 bars
                moved[0]["play"] = [p for p in moved[0]["play"] if p["at"] + p["take"][1] - p["take"][0] <= 9.01] or moved[0]["play"][:1]
            row[kind] = _on_a_beat(material, bpm, {"chops": part["chops"], "tracks": moved}, 8)
        lines.append(row)
    pairs = []
    for row in lines[:2]:
        a = math.floor(row["from"])
        raw, new = (voice.take(song, "voice", a, a + 8, song.bpm, raw=flag) for flag in (True, False))
        level = np.sqrt(np.mean(np.square(raw))) / (np.sqrt(np.mean(np.square(new))) + 1e-12)
        pairs.append((raw, (new * level).astype(np.float32)))
    return {"lines": lines, "voice": pairs, "question": QUESTION, "rate": voice.RATE}


def main(argv: list[str]) -> int:
    words = "--no-words" not in argv
    argv = [a for a in argv if a != "--no-words"]
    if len(argv) != 1:
        print("python -m djai.lean.producer.voice_loops SONG_FOLDER [--no-words]")
        return 2
    from . import material

    m = material.load(argv[0])
    print(numbering(m.song) + "\n" + table(ranked(m.song, m, n=5), words))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
