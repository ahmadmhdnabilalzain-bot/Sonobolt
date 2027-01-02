"""A lead that is too quiet is never cured by taking away (the lead's word). Three scores to try, in this order: ``lead_level``
once more on the render, keeping only what adds; another instrument on the tune; the singer's line looped in the drop. The
caller renders each, checks it and keeps the first with no fault."""
from __future__ import annotations

import copy
import math

from . import instrument_fit, recorded, score as sc

LOOP_BARS = 2
SINGER_LIFT_DB = 2.0          # the singer leads: one lift, and the check says whether it was enough


def _render(score: dict, material):
    from .render import render            # deferred: the renderer imports much

    return render(score, material)


def _instruments(material) -> list[str]:
    """The sounds that suit the song, best first."""
    return [c["sound"] for c in instrument_fit.best(material)]


def _drops(score: dict, lines: list) -> list[dict]:
    """The drops the fault lines point at; every drop where none names a bar."""
    drops = [s for s in score.get("sections") or [] if s["kind"] == "drop"]
    bars = [x["bar"] for x in lines if x.get("bar") is not None]
    return [s for s in drops if any(s["from"] <= b < s["to"] for b in bars)] or drops


def _plays_in(track: dict, drop: dict) -> bool:
    for p in track.get("play") or []:
        a = p.get("from", p.get("at", 0))
        b = p.get("to", a + (p["take"][1] - p["take"][0] if "take" in p else 1))
        if a < drop["to"] and b > drop["from"]:
            return True
    return False


def _lifted(score: dict, material, drops: list) -> dict | None:
    """``lead_level`` read again on this render: its lifts, boosts, swaps and partners; no cut, nothing lowered."""
    from . import lead_level            # deferred: it imports the engineer, which offers this module

    names = {s.get("name") or s["kind"] for s in drops}
    new = score
    for answer in lead_level.for_render(score, _render(score, material), material):
        if answer["drop"] in names:
            adds = [m for m in answer["moves"]
                    if m.get("add") or "sound" in m or m.get("level_db", 0) > 0 or (m.get("bell") or {}).get("db", 0) > 0]
            if answer.get("leader") == "voice":                  # lead_level leaves the singer alone; a quiet one is lifted
                drop = next(s for s in drops if (s.get("name") or s["kind"]) == answer["drop"])
                adds = [{"step": "level", "track": t["name"], "level_db": SINGER_LIFT_DB}
                        for t in new["tracks"] if t.get("part") == "voice" and _plays_in(t, drop)]
            new = lead_level.apply(new, answer | {"moves": adds})
    return new if new != score else None


def _swapped(score: dict, material, drops: list) -> dict | None:
    """Every lead on a made or played sound in those drops takes the next instrument that suits the song; where only a take
    leads, that instrument plays the song's hook beside it."""
    offered = _instruments(material)
    new = copy.deepcopy(score)
    leads = [t for t in new["tracks"] if "sound" in t and recorded.role_of(t) == "lead" and any(_plays_in(t, d) for d in drops)]
    for track in leads:
        other = next((s for s in offered if s != track["sound"]), None)
        if other:
            track["sound"] = other
            track.pop("values", None)
    if not leads and offered and "hook" in getattr(material, "tunes", {}):
        new["tracks"].append({"name": "hook partner", "sound": offered[0], "role": "lead",
                              "play": [{"tune": "hook", "from": d["from"], "to": d["to"]} for d in drops]})
    return new if new != score else None


def _looped(score: dict, drops: list) -> dict | None:
    """Two bars of a line the singer already sings in the score, round and round through those drops."""
    take = next((p["take"] for t in score["tracks"] if t.get("part") == "voice" for p in t.get("play") or []
                 if "take" in p and p["take"][1] - p["take"][0] >= LOOP_BARS and p.get("stretch", 1) == 1), None)
    if take is None:
        return None
    a = take[0]
    off = a - math.floor(a)                         # a take keeps the song's fraction of a bar
    sung = [(p["at"], p["at"] + p["take"][1] - p["take"][0]) for t in score["tracks"] if t.get("part") == "voice"
            for p in t.get("play") or [] if "take" in p and "at" in p]
    plays = []
    for drop in drops:
        at = drop["from"] + off
        while at + LOOP_BARS <= drop["to"] + 1e-9:
            if not any(at < end - 1e-9 and at + LOOP_BARS > start + 1e-9 for start, end in sung):   # never over the singer
                plays.append({"take": [a, a + LOOP_BARS], "at": int(at) if at == int(at) else at})
            at += LOOP_BARS
    new = copy.deepcopy(score)
    new["tracks"].append({"name": "lead loop", "part": "voice", "role": "lead", "play": plays})
    return new if plays else None


def lead_cures(score: dict, material, lines: list) -> list[dict]:
    """``[{"what", "score"}]`` to try for a ``lead_share`` fault, in order; [] where there is none. ``score``: the kept one,
    written out. Only scores the score check accepts are offered."""
    faults = [x for x in lines if x.get("name") == "lead_share" and x.get("state") == "fault"]
    if not faults:
        return []
    drops = _drops(score, faults)
    said = ", ".join(s.get("name") or s["kind"] for s in drops)
    out = []
    for what, make in (("lead level: the tune lifted in " + said, lambda: _lifted(score, material, drops)),
                       ("another instrument: on the tune in " + said, lambda: _swapped(score, material, drops)),
                       ("the singer looped: two bars of the line through " + said, lambda: _looped(score, drops))):
        new = make()
        if new is not None and not sc.check(new, material.facts()):
            out.append({"what": what, "score": new})
    return out
