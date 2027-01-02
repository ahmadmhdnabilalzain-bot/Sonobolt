"""TAKE AWAY, the step between the producer's extra score and giving up: for a fault a part of the score makes, that part is
silenced in those bars and nothing else is touched. Never the singer, the beat or the bass; a drop keeps its lead or its hook.
No render here: the caller renders, checks and keeps the score only when no fault is left."""
from __future__ import annotations

import copy

from . import recorded, score as sc

BEAT = ("kick", "snare", "hats", "percussion", "bass", "voice")          # never muted
COVERS = ("texture", "chords", "fx", "song", "lead")                      # what is taken from over the singer, in this order
CLASHES = ("texture", "chords")
OLD_DRUMS = ("flam", "old_drums", "old_drums_quiet", "old_drums_trace")
THIN_IN_MONO = ("low_mono", "width")


def _end(play: dict) -> float:
    if "take" in play:
        a, b = play["take"]
        return play.get("at", 0) + (b - a) * play.get("stretch", 1)
    return play.get("to", play.get("at", 0) + 1)


def _plays(track: dict, a: float, b: float) -> list:
    return [p for p in track.get("play") or [] if p.get("from", p.get("at", 0)) < b and _end(p) > a]


def _section(score: dict, bar: float) -> tuple | None:
    return next((s for s in score.get("sections") or [] if s["from"] <= bar < s["to"]), None)


def _num(x: float) -> float:
    x = round(x, 4)
    return int(x) if x == int(x) else x


def _in_step(play: dict, bars_on: float) -> dict:
    """A clip that starts anew ``bars_on`` bars after its start, turned so that it plays what it would have played there. A clip
    the score reads from the song (a tune, a doubling, the sung hook) starts at its beginning."""
    n = len(play["pattern"].split("|")) if "pattern" in play else play.get("bars") if "hits" in play or "notes" in play else None
    turn = int(round(bars_on)) % n if n and abs(bars_on - round(bars_on)) < 1e-6 else 0
    if not turn:
        return play
    if "pattern" in play:
        bars = play["pattern"].split("|")
        return play | {"pattern": "|".join(bars[turn:] + bars[:turn])}
    key = "hits" if "hits" in play else "notes"
    return play | {key: sorted([((row[0] - 1 - turn) % n) + 1, *row[1:]] for row in play[key])}


def _cut(play: dict, a: float, b: float) -> list:
    """What is left of a play with bars ``a`` to ``b`` a rest: none, one or two plays; a take keeps its place in the song."""
    take = "take" in play
    first, end = play.get("at" if take else "from", 0), _end(play)
    if end <= a or first >= b:
        return [play]
    out = []
    if a - first >= 1 / sc.STEPS:
        if take:
            left = play | {"take": [play["take"][0], _num(play["take"][0] + (a - first) / play.get("stretch", 1))]}
            if "fade" in play:
                left["fade"] = [play["fade"][0], 0]
        else:
            left = play | {"to": _num(a)}
        out.append(left)
    if end - b >= 1 / sc.STEPS:
        if take:
            right = play | {"at": _num(b), "take": [_num(play["take"][0] + (b - first) / play.get("stretch", 1)), play["take"][1]]}
            if "fade" in play:
                right["fade"] = [0, (list(play["fade"]) + [0])[1]]
        else:
            right = _in_step(play, b - first) | {"from": _num(b)}
        out.append(right)
    return out


def _mute(score: dict, name: str, a: float, b: float) -> bool:
    """Bars ``a`` to ``b`` of a track made a rest: its plays are cut there, never its level. A track left with no play goes,
    from its bus too."""
    track = next(t for t in score["tracks"] if t["name"] == name)
    plays = [piece for p in track.get("play") or [] for piece in _cut(p, a, b)]
    if plays == track.get("play"):
        return False
    track["play"] = plays
    if not plays:
        score["tracks"].remove(track)
        for bus, said in list((score.get("buses") or {}).items()):
            said["tracks"] = [n for n in said["tracks"] if n != name]
            if not said["tracks"]:
                del score["buses"][bus]
    return True


def _candidates(score: dict, section: dict, kinds: tuple) -> list:
    """The tracks of these roles that sound in ``section`` and may go, in the order of ``kinds``."""
    a, b = section["from"], section["to"]
    here = [t for t in score["tracks"] if _plays(t, a, b) and recorded.role_of(t) not in BEAT]
    if section.get("kind") == "drop" and sum(recorded.role_of(t) == "lead" for t in here) < 2:
        here = [t for t in here if recorded.role_of(t) != "lead"]             # a drop keeps its lead or its hook
    return [t for kind in kinds for t in here if recorded.role_of(t) == kind]


def _old_takes(score: dict, material, line: dict) -> list:
    """The recorded parts' takes that an old-drums line is about. The checks hear the drums in the finished mix, so their word
    counts: the track their line names; else the takes at that bar the song's own read faults; else every take at that bar."""
    bar = line["bar"]
    here = [(t, p) for t in score["tracks"] if t.get("part") in ("melody", "music") for p in _plays(t, bar, bar + 1) if "take" in p]
    named = [(t, p) for t, p in here if f"track '{t['name']}'" in line.get("text", "")]
    return named or [(t, p) for t, p in here if material.take_drums(t["part"], *p["take"])["state"] == "fault"] or here


def take_away(score: dict, material, lines: list) -> dict:
    """``{"score", "out": [{"track", "from", "to", "why"}], "notes"}``. ``lines``: the fault lines ``{"name", "state", "bar",
    "text"}`` of the kept score, written out. ``out`` is empty when no fault has a part that can be taken away."""
    new, out = copy.deepcopy(score), []

    def took(name: str, a: float, b: float, why: str) -> None:
        if not any(o["track"] == name and o["from"] == a for o in out):
            out.append({"track": name, "from": a, "to": b, "why": why})

    for line in lines:
        name, bar = line.get("name"), line.get("bar")
        if line.get("state") != "fault" or bar is None or not (section := _section(new, bar)):
            continue
        a, b = section["from"], section["to"]
        if name in OLD_DRUMS:
            for track, play in _old_takes(new, material, line):
                first, end = play.get("at", 0), min(_end(play), new.get("bars", _end(play)) + 1)
                if _mute(new, track["name"], first, end):
                    took(track["name"], first, end, name)
        elif name in ("voice_masked", "pitch_clash"):
            for track in _candidates(new, section, COVERS if name == "voice_masked" else CLASHES)[:1]:
                if _mute(new, track["name"], a, b):
                    took(track["name"], a, b, name)
        elif name in THIN_IN_MONO:
            gone = [f for f in new.get("fx") or [] if f.get("kind") != "silence" and a <= f.get("from", -1) < b]
            for item in gone:
                new["fx"].remove(item)
                took(f"fx {item['kind']}", item["from"], item.get("to", b), name)
    notes = [f"{o['why']}: {o['track']} silent in bars {o['from']:g} to {o['to']:g}" for o in out]
    return {"score": new if out else copy.deepcopy(score), "out": out, "notes": notes}
