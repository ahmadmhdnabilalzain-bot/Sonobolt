"""An answer out of form is repaired here, never paid for with a turn of its own (DJAI-683; the lead after the first paid run:
a field in the wrong place cost US$0.80). Only form is touched: where a thing stands, how a number or a flag is written,
commas and comments. What he says about the music is never changed; what cannot be read is left for the check to say."""
from __future__ import annotations

import json
import re

from . import score as remix_score, styles

# the answer's own fields: found inside "score" (or "plan"), they are moved out to where they belong
FIELDS = ("steps", "decisions", "needs", "content", "said", "on_last", "on_base", "plan", "tools", "rehearse")
FLAGS = ("content", "on_last", "on_base")
NUMBERS = ("bars", "bpm", "cents", "from", "to", "at", "energy", "level", "pitch", "stretch", "swing", "groove", "pan", "nudge_ms",
           "octave", "velocity")
PROSE = ("comment", "comments", "note_to_self", "description", "reason", "because")      # a sentence beside a field

_STRING = r'("(?:\\.|[^"\\])*")'
_NUMBER = re.compile(r"\s*-?\d+(\.\d+)?\s*")


def loose(text: str) -> str:
    """JSON with comments and trailing commas taken out, strings untouched."""
    text = re.sub(_STRING + r"|//[^\n]*|/\*.*?\*/", lambda m: m.group(1) or "", text, flags=re.S)
    return re.sub(_STRING + r"|,(?=\s*[}\]])", lambda m: m.group(1) or "", text)


def _json(value):
    """A value written as a string of JSON, read; anything else as it is."""
    if isinstance(value, str) and value.strip()[:1] in "{[":
        try:
            return json.loads(loose(value))
        except ValueError:
            return value
    return value


def _number(value):
    if isinstance(value, str) and _NUMBER.fullmatch(value):
        value = float(value)
    return int(value) if isinstance(value, float) and value.is_integer() else value


def answer(said: dict) -> dict:
    """The answer with every field where it belongs and written as the form writes it."""
    out = dict(said)
    if not {"score", "rehearse", "tools", "plan"} & set(out) and "tracks" in out and {"bars", "sections"} & set(out):
        out = {"score": {k: v for k, v in out.items() if k not in FIELDS}, **{k: v for k, v in out.items() if k in FIELDS}}
    for key in ("score", "plan", "rehearse", "tools"):
        if key in out:
            out[key] = _json(out[key])
    while isinstance(out.get("score"), dict) and set(out["score"]) - set(FIELDS) == {"score"}:       # wrapped twice
        inner = out["score"]
        out = {**{k: v for k, v in inner.items() if k != "score"}, **out, "score": _json(inner["score"])}
    for holder in ("score", "plan"):
        if isinstance(inner := out.get(holder), dict):
            for key in FIELDS:
                if key in inner and key != holder:
                    out.setdefault(key, inner[key])
            out[holder] = {k: v for k, v in inner.items() if k not in FIELDS}
    for key in FLAGS:
        if isinstance(out.get(key), str) and out[key].strip().lower() in ("true", "false"):
            out[key] = out[key].strip().lower() == "true"
    if isinstance(out.get("tools"), dict):
        out["tools"] = [out["tools"]]
    if isinstance(out.get("decisions"), list):
        out["decisions"] = [{"what": d} if isinstance(d, str) else d for d in out["decisions"]]
    if isinstance(wish := out.get("rehearse"), dict):
        wish = dict(wish)
        if isinstance(ways := wish.get("ways"), list) and all(isinstance(w, dict) for w in ways):
            wish["ways"] = {str(w.get("name") or f"way {k}"): {key: v for key, v in w.items() if key != "name"} for k, w in enumerate(ways, 1)}
        for key in ("from", "to"):
            if key in wish:
                wish[key] = _number(wish[key])
        out["rehearse"] = wish
    return out


def _written(item):
    """Numbers written as strings read as numbers, and prose beside a field dropped, wherever they stand."""
    if isinstance(item, list):
        return [_written(x) for x in item]
    if not isinstance(item, dict):
        return item
    out = {}
    for key, value in item.items():
        if key in PROSE:
            continue
        if key in NUMBERS:
            value = _number(value)
        elif key == "take" and isinstance(value, list):
            value = [_number(x) for x in value]
        out[key] = _written(value)
    return out


def _track(track, number: int):
    """A track with its play and its strip as lists, and a name: its sound or part, numbered, where it has none."""
    if not isinstance(track, dict):
        return track
    out = {key: [value] if key in ("play", "strip") and isinstance(value, dict) else value for key, value in track.items()}
    if not str(out.get("name") or "").strip() and (what := out.get("sound") or out.get("part")):
        out = {"name": f"{what} {number}", **{k: v for k, v in out.items() if k != "name"}}
    return out


def _same(name: str, known) -> str:
    """``name`` as ``known`` writes it, where only capitals, spaces or hyphens differ."""
    plain = re.sub(r"[\s\-]+", "_", name.strip().lower())
    return next((k for k in known if k == plain), name)


def score(s: dict) -> dict:
    """The score, or a patch of one, written as the form writes it."""
    out = _written(s)
    if isinstance(tracks := out.get("tracks"), dict) and all(isinstance(t, dict) for t in tracks.values()):
        out["tracks"] = [{"name": name, **t} for name, t in tracks.items()]
    if isinstance(out.get("tracks"), list):
        out["tracks"] = [_track(t, k) for k, t in enumerate(out["tracks"], 1)]
    if isinstance(out.get("style"), str):
        out["style"] = _same(out["style"], styles.names())
    if isinstance(out.get("sections"), list):
        out["sections"] = [{**x, "kind": _same(x["kind"], remix_score.KINDS)} if isinstance(x, dict) and isinstance(x.get("kind"), str)
                           else x for x in out["sections"]]
    for key in ("master", "fx", "buses", "chops", "chords"):
        if key in out and out[key] is None:
            del out[key]
    return out


def plan(said: dict, leads: str) -> dict:
    """A plan with its spans and line places as numbers, a reason left out said to be left out, and the song's own hook
    (``leads``: its name in "lead") moved to the front where he names it, as the rule has it. One that leaves it out is not
    mended: that is his choice, and the check says so."""
    out = dict(said)
    for key in ("tune", "loop"):
        if isinstance(out.get(key), list):
            out[key] = [_number(x) for x in out[key]]
    if isinstance(out.get("lines"), dict):
        out["lines"] = [[key, value] for key, value in out["lines"].items()]
    if isinstance(out.get("lines"), list):
        out["lines"] = [[_number(x) for x in e] if isinstance(e, list) else e for e in out["lines"]]
    if not str(out.get("lead_why") or "").strip():
        out["lead_why"] = "ask: the producer did not say why"
    if isinstance(lead := out.get("lead"), list):
        rest = [x for x in lead if x != leads]
        out["lead"] = rest if out.get("tune") is None else [leads, *rest] if leads in lead else lead
    return out
