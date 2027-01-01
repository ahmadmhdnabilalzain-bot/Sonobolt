"""What of the taste work (board row 12, DJAI-703) stands after the listener failed its exams.

* ``know(material, ask)``: before the plan, the original heard passage by passage: family, region, what carries the tune, where
  an instrumental figure returns. Leads from a listening model, never verdicts.
* ``candidates(score, material)``: the scores to try for a drop's lead, without anyone listening: the song's own recorded hook
  first, then each recorded instrument that fits laid under it, then the score as written.

There is no listening gate. On 1 January 2027 the listener was examined twice on released remixes, refused ones and traps and
could neither pass nor refuse a remix (docs/handover/20270101-producer-ears.md). A remix is held back by measured rules and the
owner's own rules, not here. The gate as built is at commit c03eb263.

    python -m djai.lean.producer.taste know SONG_FOLDER --out DIR
"""
from __future__ import annotations

import argparse
import copy
from collections import Counter
from pathlib import Path

import numpy as np

from ..loudness import rms_db
from . import hearing

try:
    from . import instrument_fit                  # the instruments builder's choice of recorded instruments for the song's tune
except ImportError:
    instrument_fit = None

MOST_S, LEAST_S = 15.0, 5.0        # one clip of the original
QUIET_DB = -50.0
KNOW = (hearing.HEAD + '{"family": "the family of music, e.g. Arabic pop", "region": "the region or tradition", "carrier": "what carries the tune '
        'here: the singer, or which instrument", "own_hook": "yes or no: does an instrumental figure return here"}')
KNOW_KEYS = ("family", "region", "carrier", "own_hook")
NOT_JUDGED = "The remix was not judged by ear: the listening model cannot judge a whole remix."


# -------------------------------------------------------------------------------------------- the song
def know(material, ask) -> dict:
    """The original passage by passage, before the plan: ``{"family", "region", "own_hook_bars", "passages", "text"}``. An answer
    is kept only where something repeats it: family, region and a returning figure need a second passage; what carries the tune
    must agree with whether singing is measured there. It is not asked what people would sing back: it said so of everything."""
    rate, n, rows = material.rate, hearing.cut_bars(material.bpm), []
    for a in range(1, material.bars + 1, n):
        clip = hearing._recording(material, a, min(a + n, material.bars + 1))[:int(MOST_S * rate)] if ask is not None else np.zeros(0)
        if not (LEAST_S <= len(clip) / rate <= MOST_S + 0.01 and rms_db(clip) > QUIET_DB):        # silence, or a wrong rate
            continue
        got = hearing._ask(ask, clip, rate, KNOW, *KNOW_KEYS)
        if got is None:
            continue
        carrier = hearing._words(got["carrier"], 60)
        sung = hearing._sung(material, a, min(n, material.bars + 1 - a))
        if sung is None or sung != any(word in carrier.lower() for word in ("sing", "voice", "vocal")):
            carrier = None
        rows.append({"from": a, "carrier": carrier, "family": hearing._words(got["family"], 60), "region": hearing._words(got["region"], 60),
                     "own_hook": hearing._yes(got["own_hook"])})
    if not rows:
        why = "no ears were given" if ask is None else ask.off or "the listener gave no usable answer"
        return {"family": None, "region": None, "own_hook_bars": [], "passages": [], "text": f"NOT HEARD: {why}. Nobody has listened to the original."}
    most = {key: Counter(r[key] for r in rows).most_common(1)[0] for key in ("family", "region")}
    named = {key: word if count > 1 else None for key, (word, count) in most.items()}
    hooks = [r["from"] for r in rows if r["own_hook"]]
    hooks = hooks if len(hooks) > 1 else []
    said = "; ".join(f"{key}: {named[key]} ({most[key][1]} of {len(rows)} passages)" if named[key] else f"{key}: not agreed" for key in most)
    text = "\n".join([
        "THE ORIGINAL, HEARD PASSAGE BY PASSAGE (a lead from a listening model, not a verdict; measured facts outrank it)",
        said,
        f"an instrumental figure returns around song bars: {', '.join(map(str, hooks)) or 'none agreed'}",
        *(f"song bar {r['from']}: carried by {r['carrier']}" for r in rows if r["carrier"])])
    return {**named, "own_hook_bars": hooks, "passages": rows, "text": text}


# ------------------------------------------------------------------------------------------ candidates
def _drops(score: dict) -> list[tuple[float, float]]:
    found = [(s["from"], s["to"]) for s in score.get("sections") or [] if s.get("kind") == "drop"]
    if found:
        return found
    loudest = max(score.get("sections") or [{"from": 1, "to": score["bars"] + 1}], key=lambda s: s.get("energy", 0))
    return [(loudest["from"], loudest["to"])]


def _is_lead(track: dict) -> bool:
    return (str(track.get("sound", "")).startswith("lead.") or track.get("role") == "lead" or track.get("part") in ("melody", "lead", "music")
            or any("tune" in p for p in track.get("play") or []))


def _outside(play: dict, drops: list) -> list[dict]:
    """What is left of one play when the drops are taken out of it."""
    if "take" in play:
        return [] if any(a <= play["at"] < b for a, b in drops) else [play]
    pieces = [(play["from"], play["to"])]
    for a, b in drops:
        pieces = [piece for lo, hi in pieces for piece in ((lo, min(hi, a)), (max(lo, b), hi)) if piece[0] < piece[1]]
    return [{**play, "from": lo, "to": hi} for lo, hi in pieces]


def _without_lead(score: dict, drops: list) -> dict:
    out = copy.deepcopy(score)
    for track in out["tracks"]:
        if _is_lead(track):
            track["play"] = [left for play in track["play"] for left in _outside(play, drops)]
    gone = {t["name"] for t in out["tracks"] if not t["play"]}
    out["tracks"] = [t for t in out["tracks"] if t["name"] not in gone]
    for bus in (out.get("buses") or {}).values():
        bus["tracks"] = [n for n in bus["tracks"] if n not in gone]
    out["buses"] = {k: v for k, v in (out.get("buses") or {}).items() if v["tracks"]}
    if not out["buses"]:
        del out["buses"]
    return out


def _tune(material, *names) -> tuple[str, dict] | None:
    return next(((n, material.tunes[n]) for n in names if n in (material.tunes or {})), None)


def _takes(bar: float, bars: float, drops: list) -> list[dict]:
    """The song's bars ``bar`` on, round and round over every drop."""
    out = []
    for a, b in drops:
        at = a
        while at < b:
            n = min(bars, b - at)
            out.append({"take": [bar, bar + n], "at": at})
            at += n
    return out


def _voice_in(score: dict, drops: list) -> bool:
    return any(t.get("part") in ("voice", "backing") and "take" in p and any(p["at"] < b and p["at"] + p["take"][1] - p["take"][0] > a for a, b in drops)
               for t in score["tracks"] for p in t["play"])


def _figure(material) -> tuple[float, float] | None:
    """``(song bar, bars)`` of the song's instrumental figure; None where the material holds none."""
    figure = getattr(material, "figure", None)
    if figure and figure.get("part") == "melody" and figure.get("take"):
        return figure["take"][0], figure["take"][1] - figure["take"][0]
    tune = _tune(material, "riff", "hook")
    return None if tune is None else (tune[1]["from"], tune[1]["bars"])


def own_hook(score: dict, material) -> dict | None:
    """The score with the drops led by the song's own recording: its instrument where there is one, a loop of the singer where
    the written score has none there."""
    drops = _drops(score)
    out = _without_lead(score, drops)
    figure = _figure(material) if "melody" in material.parts else None
    sung = _tune(material, "sung", "hook", "verse")
    added = []
    if figure:
        added.append({"name": "own_hook", "part": "melody", "role": "lead", "play": _takes(*figure, drops)})
    if "voice" in material.parts and sung and not _voice_in(out, drops):
        added.append({"name": "own_voice_loop", "part": "voice", "play": _takes(sung[1]["from"], sung[1]["bars"], drops)})
    if not added:
        return None
    out["tracks"] += added
    return out


def candidates(score: dict, material, originals: tuple[str, ...] = ()) -> list[tuple[str, dict]]:
    """``(name, score)`` in the order of preference: the recorded hook alone, then with each recorded instrument that fits it
    laid under, then the score as written. ``originals``: the instruments heard in the song."""
    out = []
    own = own_hook(score, material)
    if own:
        out.append(("the song's own hook", own))
        fits = instrument_fit.best(material, originals) if instrument_fit else []
        for fit in fits:
            under = copy.deepcopy(own)
            under["tracks"].append({"name": "under_hook", "sound": fit["sound"], "values": fit["values"],
                                    "play": [{**fit["play"], "from": a, "to": b} for a, b in _drops(score)]})
            out.append((f"the song's own hook with {fit['sound']} under it", under))
    return [*out, ("as written", score)]


# ----------------------------------------------------------------------------------- the gate that was
def gate(out: str | Path, folder: str | Path, ask, **_ignored) -> dict:
    """Says "not listened" and asks nothing, so that a run which still calls it is neither passed nor refused by ear. To go
    when the producer stops calling it."""
    return {"ok": False, "verdict": "not listened", "why": "the listening model does not judge a whole remix", "text": "", "chosen": None,
            "rows": [], "requests": 0, "usd": 0.0}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.producer.taste")
    ap.add_argument("what", choices=("know",))
    ap.add_argument("song", help="the song's booth folder")
    ap.add_argument("--out", required=True, help="a folder outside the repository for the answers and the spending record")
    ap.add_argument("--cap-usd", type=float, default=5.0, help="a stop against a runaway loop; the real cost is printed")
    args = ap.parse_args(argv)
    keep = Path(args.out)
    if any((p / ".git").exists() for p in (keep.resolve(), *keep.resolve().parents)):
        ap.error("answers are not kept inside a Git repository: give a place outside it")
    from . import material

    ask = hearing.from_environment(keep, args.cap_usd)
    print(know(material.load(args.song), ask)["text"])
    print(ask.account())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
