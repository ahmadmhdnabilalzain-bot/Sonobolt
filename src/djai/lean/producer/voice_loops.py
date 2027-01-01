"""Loops and chops of the singer for drops and builds (DJAI-713, row 10): which line carries a drop, and in what shape.

``lines``    every stretch between two breaths that is short enough to loop, with what speaks for it
``ranked``   the best of them that do not overlap, best first, each with its reasons in words
``shapes``   a line as score fragments (``tracks``, ``chops``): for a drop and for the build into it
``tool``     the agent's one tool: the lines with their reasons, or one line in one shape as JSON he can copy

A line begins and ends where the singer breathes (``voice.cut_points``), so no word is cut; only the shapes that ask for it
(a halved line, chopped syllables, loops of a beat or less) cut inside one, where a syllable begins. Every cut is faded.
The key is the song's own; a lower copy is only ever an effect under the real voice.

Places are song bars for what is taken and remix bars for where it goes; ``drop`` is the remix bar the drop begins on.

Limits: "clear", "strong" and the rest are readings of a separated voice, not a listener's taste; a hook sung once and
plainly can rank under a lesser line that repeats. Nothing here has been heard.
"""
from __future__ import annotations

import json
import math

import numpy as np

from . import sound_registry, voice, voice_tune

SHORTEST, LONGEST = 0.5, 4.25            # a line in song bars
WEIGHTS = {"comes back": 1.5, "hook": 1.5, "strong": 1.0, "clear": 1.0, "clean": 1.0, "short": 1.0, "on the beat": 1.5}
# recorded instruments that may answer the singer, the first one there is; never a synth lead
ANSWERS = ("piano.house", "keys.house_piano", "piano.grand", "guitar.electric", "wind.flute", "mallet.marimba", "brass.stabs")
BUILDS = (4, 8, 16)             # bars
SHAPES = ("whole then halved", "call and answer", "chopped syllables", "held word", "build")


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
    cuts = [int(round(song.beat0 + (bar - 1) * 4 * beat)) for bar in voice.cut_points(song)]
    hooks, out, back = _hooks(material), [], {}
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
            marks["clear"] = float(np.clip((np.mean(~np.isnan(tune[i0:i1][there])) - 0.25) / 0.5, 0, 1)) if there.any() else 0.0
            around = slice(max((a - int(4 * beat)) // hop, 0), (b + int(4 * beat)) // hop)
            gaps = left[around][quiet[around]]
            leak = 20 * math.log10(float(np.median(gaps)) / loud + 1e-9) if len(gaps) else 0.0
            marks["clean"] = float(np.clip((-30 - leak) / 20, 0, 1))
            bars = (e - s) / (4 * beat)
            marks["short"] = 1.0 if 1.5 <= bars <= 2.5 else 0.6 if 0.9 <= bars < 1.5 else 0.5 if bars <= 4 else 0.0
            here = onsets[(onsets >= s - voice._s(0.08)) & (onsets < s + voice._s(0.3))]
            start = float(here[0]) if len(here) else float(s)
            off = ((start - song.beat0) / beat) % 1
            marks["on the beat"] = 1.0 if off < 0.15 or off > 0.65 else 0.0
            # the same search for lines that begin together and are about as long
            key = (i0 // 25, (i1 - i0) // 50)
            if key not in back:
                back[key] = _returns(tune, i0, i1 - i0, beat / hop) if marks["clear"] > 0 else []
            marks["comes back"] = min(len(back[key]) / 2, 1.0) * min(bars / 1.5, 1.0)        # a short scrap comes back by luck
            one, two = _bar(song, a), _bar(song, b)
            marks["hook"] = float(any(min(two, h1) - max(one, h0) > 0.5 * (two - one) for h0, h1 in hooks))
            if back[key]:
                why.append(f"comes back {len(back[key])} more times (bar {', '.join(f'{_bar(song, k * hop):.0f}' for k in back[key][:4])})")
            if marks["hook"]:
                why.append("on the hook or chorus")
            why += [said for mark, least, said in (("strong", 0.7, "sung strongly"), ("clear", 0.6, "clearly pitched"),
                                                   ("clean", 0.6, "no music leaking round it")) if marks[mark] >= least]
            why.append(f"{bars:.1f} bars")
            why.append("starts on or just before a beat" if marks["on the beat"] == 1 else "starts between beats")
            out.append({"from": round(one, 3), "to": round(two, 3), "start": round(_bar(song, start), 3),
                        "score": round(sum(WEIGHTS[k] * v for k, v in marks.items()), 2), "why": why})
    return out


HEARD = "loops_heard.json"     # in the song folder: what a listener made of the candidates


def _ears(song) -> list[dict]:
    path = song.folder / HEARD if song.folder else None
    return json.loads(path.read_text(encoding="utf-8")) if path and path.is_file() else []


def _said(line: dict, ears: list[dict]) -> float:
    return next((e["score"] for e in ears if abs(e["from"] - line["from"]) < 0.1 and abs(e["to"] - line["to"]) < 0.1), 0.0)


def heard(song, scores: list[dict]) -> None:
    """Keep what a listener made of ``ranked``'s lines: ``[{"from", "to", "score"}]``, higher is better, 0 as if unheard.
    From then on ``ranked`` offers them in that order, its own score settling ties."""
    (song.folder / HEARD).write_text(json.dumps([{k: float(s[k]) for k in ("from", "to", "score")} for s in scores]), encoding="utf-8")


def ranked(song, material=None, n: int = 3) -> list[dict]:
    """The ``n`` best lines that share no more than a quarter with a better one, best first: by what a listener made of them
    (``heard``), then by their own score."""
    if "_producer_lines" not in song.__dict__:
        song.__dict__["_producer_lines"] = lines(song, material)
    ears = _ears(song)
    out: list[dict] = []
    for line in sorted(song.__dict__["_producer_lines"], key=lambda found: (-_said(found, ears), -found["score"], found["from"])):
        if all(min(line["to"], o["to"]) - max(line["from"], o["from"]) < 0.25 * (line["to"] - line["from"]) for o in out):
            out.append(line)
        if len(out) == n:
            break
    return out


def _chop(song, bar: float, beats: float) -> dict:
    """The score's chop of the voice from song bar ``bar``, its note read off the cut."""
    a = int(round(song.at(bar)))
    cut = voice._slice(voice._kept(song, "voice")[0], a, a + int(round(beats * 60.0 * voice.RATE / song.bpm)))
    return {"part": "voice", "from": round(bar, 3), "beats": round(beats, 3), "root": round(voice.note_of(cut) or 60.0, 2)}


def _answer(material, drop: float, length: int) -> dict | None:
    """What answers the singer in "call and answer": the song's own hook as it was recorded, else the hook on a recorded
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
    in the drop's bar, so that two drops do not collide. ``bars`` (4, 8, 16) and ``variant`` (0, 1) are the build's."""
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

    begins = [_bar(song, o) for o in onsets if song.at(a) < o < song.at(b)]
    inner = [m for m in voice.cut_points(song) if a + 0.4 < m < b - 0.4] or [m for m in begins if a + 0.4 < m < b - 0.4]
    out: dict = {}

    halves = [takes(drop, a, b), takes(drop + length, a, b)]
    if inner:
        middle = min(inner, key=lambda m: abs(m - (a + b) / 2))
        half = max(math.ceil(middle - down - 0.25), 1)
        halves += [takes(drop + 2 * length + k * half, a, middle) for k in (0, 1)]
    out["whole then halved"] = {"tracks": [{**track, "play": halves}], "chops": {}}

    if answer := _answer(material, drop, length):
        out["call and answer"] = {"tracks": [{**track, "play": [takes(drop + 2 * k * length, a, b) for k in (0, 1)]}, answer], "chops": {}}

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
    "call and answer", "chopped syllables", "held word", "build"): the tracks and chops to put into the score, drop at remix
    bar drop; a build is bars (4, 8, 16) long and comes in variant 0 or 1 (give the second build the other one)."""
    found = ranked(material.song, material, n=max(int(line), 4))
    if not found:
        return "no line of this song can be looped: nobody breathes inside a singable length"
    if not line:
        rows = [f"{k}. song bars {f['from']:g} to {f['to']:g} (score {f['score']:g}): {'; '.join(f['why'])}" for k, f in enumerate(found, 1)]
        return "LINES FOR A DROP, best first (a take of these cuts no word)\n" + "\n".join(rows) + \
            "\nAsk again with line, shape (" + ", ".join(SHAPES) + ") and drop."
    if not 1 <= int(line) <= len(found):
        raise ValueError(f"line is 1 to {len(found)}")
    made = shapes(material.song, found[int(line) - 1], float(drop), material, int(bars), int(variant))
    if shape not in made:
        raise ValueError(f"shape is one of {', '.join(made)} for this line")
    return json.dumps(made[shape], separators=(",", ":"))


QUESTIONS = {"complete": "Does this loop feel complete, or cut off?", "word": "Is any word broken?",
             "drop": "Which of these would you put in the drop?", "voice": "Is the voice clearer in one of these, or damaged?"}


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
    """What a listener needs to order the lines and judge the cleaning, made here from the song: ``{"lines": [{"line", "from",
    "to", "drop", "build"}], "voice": [(untouched, cleaned)], "questions", "rate"}``. Each clip is 8 bars on a plain beat
    at ``bpm``; each voice pair is 8 bars at the song's own tempo at one loudness (ask in both orders)."""
    song = material.song
    lines = []
    for k, line in enumerate(ranked(song, material, n=n), 1):
        made = shapes(song, line, drop=9, material=material)
        row = {"line": k, "from": line["from"], "to": line["to"]}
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
    return {"lines": lines, "voice": pairs, "questions": dict(QUESTIONS), "rate": voice.RATE}
