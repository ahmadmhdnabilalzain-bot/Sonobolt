"""What the versions of a remix are made from (step 49 of the fifty, DJAI-699). The delivery writes the files; here are the
calls it needs.

* ``stem(score, material, "voice")`` the singer and the chops of the singer alone; ``"instrumental"`` everything else. Both at
  the mix's own levels: the same balance, ducks, section levels and gain, no glue or clipper of their own. The singer alone
  has none of the remix's effects.
* ``extended(score)`` the score with 16 bars more of the beat before it and after it, for a DJ: drums only, without their moves.
* ``radio(score)`` the bars of the mix with at most 4 bars of intro before the first other section and 4 of outro after the
  last: ``render(score, material, bars=radio(score))``, or that cut of the whole mix.

Limits: the two stems add up to the mix only as far as its bus compressors, glue, clipper and limiter leave it alone; the
radio edit is a cut, not a new arrangement, so a long remix stays long; the extended beat is the first and the last 8 bars in
which the kick runs, whatever drums those had; nobody has listened to any of them.
"""
from __future__ import annotations

import copy

from . import score as sc
from . import sound_registry
from .render import VOICE_PARTS, Cache, Rendered, RenderError, Stem, render

EXTRA_BARS = 16
BLOCK = 8                       # the beat is copied in blocks of this many bars
RADIO_ENDS = 4
STEMS = ("voice", "instrumental")
DRUM_ROLES = ("kick", "snare", "hats", "percussion")


def voices(score: dict) -> set[str]:
    """The names of the tracks that are the singer: takes of a voice part, and chops of one."""
    chops = score.get("chops") or {}
    return {t["name"] for t in score["tracks"]
            if t.get("part") in VOICE_PARTS
            or (str(t.get("sound", "")).startswith("chop.") and chops.get(t["sound"][5:], {}).get("part") in VOICE_PARTS)}


def stem(score: dict, material, which: str, full: Rendered | None = None, *, cache: Cache | None = None,
         workers: int | None = None) -> Rendered:
    """``which``: "voice" or "instrumental". ``full``: the whole mix of this very score, when it is there already."""
    if which not in STEMS:
        raise RenderError(f"a stem is {' or '.join(STEMS)}, not {which!r}")
    singer = voices(score)
    if not singer:
        raise RenderError("no voice track in this score: there is no stem of the singer to take out or keep")
    heard = singer if which == "voice" else {t["name"] for t in score["tracks"]} - singer
    if full is None:
        full = render(score, material, cache=cache, workers=workers)
    return render(score, material, cache=cache, workers=workers,
                  stem=Stem(frozenset(heard), full.report["master"], which == "instrumental"))


def _role(track: dict) -> str | None:
    if track.get("role"):
        return track["role"]
    sound = sound_registry.sounds().get(track.get("sound", ""))
    return sound.role if sound else None


def _covers(clip: dict, bar: int) -> bool:
    return clip.get("from", 0) <= bar and clip.get("to", 0) >= bar + 1


def _donors(score: dict, drums: list[dict]) -> tuple[int, int]:
    """The first bars of the first and of the last ``BLOCK`` bars in which the kick (else any drum) runs."""
    bars = score["bars"]
    for tracks in ([t for t in drums if _role(t) == "kick"], drums):
        runs = [d for d in range(1, bars - BLOCK + 2)
                if all(any(_covers(c, b) for t in tracks for c in t.get("play") or []) for b in range(d, d + BLOCK))]
        if runs:
            return runs[0], runs[-1]
    raise RenderError("no drums run for 8 bars anywhere in this score: there is no beat to mix in and out on")


def _cut(clip: dict, donor: int, to: int) -> dict | None:
    """What of a drum clip sounds in the ``BLOCK`` bars from ``donor``, put at bar ``to``, its repeats in step."""
    a, b = max(float(clip["from"]), donor), min(float(clip["to"]), donor + BLOCK)
    if b <= a:
        return None
    out = {**copy.deepcopy(clip), "from": to + a - donor, "to": to + b - donor}
    late = int(round(a - float(clip["from"])))          # bars of the clip already gone by at ``a``
    if "pattern" in out:
        bars = out["pattern"].split("|")
        out["pattern"] = "|".join(bars[(late + k) % len(bars)] for k in range(len(bars)))
    else:
        rows = "hits" if "hits" in out else "notes"
        out[rows] = [[(row[0] - 1 - late) % out["bars"] + 1, *row[1:]] for row in out[rows]]
    return out


def _later(score: dict, by: int) -> None:
    """Every place in remix bars ``by`` bars later; the song bars (takes, chops) stay."""
    for item in [*score.get("sections", []), *(p for t in score["tracks"] for p in t.get("play") or []),
                 *(f for t in score["tracks"] for f in t.get("fx") or []), *(score.get("fx") or [])]:
        for key in ("from", "to", "at"):
            if key in item:
                item[key] += by
    score["chords"] = [[bar + by, chord] for bar, chord in score.get("chords") or []]
    for t in score["tracks"]:
        for points in (t.get("moves") or {}).values():
            for point in points:
                point[0] += by


def extended(score: dict) -> dict:
    out = copy.deepcopy(score)
    bars = out["bars"]
    extra = min(EXTRA_BARS, (sc.BARS[1] - bars) // (2 * BLOCK) * BLOCK)
    if extra <= 0:
        raise RenderError(f"{bars} bars: there is no room under {sc.BARS[1]} for a longer mix")
    drums = [t for t in out["tracks"] if "sound" in t and not t["sound"].startswith("chop.") and _role(t) in DRUM_ROLES]
    first, last = _donors(out, drums)
    beat = {}
    for t in drums:
        clips = [cut for donor, at in ((first, 1), (last, bars + extra + 1)) for k in range(extra // BLOCK)
                 for c in t.get("play") or [] if "from" in c and "tune" not in c and (cut := _cut(c, donor, at + k * BLOCK))]
        if clips:
            copied = {k: copy.deepcopy(v) for k, v in t.items() if k not in ("name", "play", "moves", "fx")}
            beat[t["name"]] = {"name": f"{t['name']} mix", **copied, "play": clips}
    for t in beat.values():                    # a duck follows the copy of what it followed, if that was copied
        if by := (t.get("duck") or {}).get("by"):
            if by in beat:
                t["duck"]["by"] = beat[by]["name"]
            else:
                del t["duck"]
    _later(out, extra)
    out["tracks"] += beat.values()
    for bus in (out.get("buses") or {}).values():
        bus["tracks"] += [t["name"] for original, t in beat.items() if original in bus["tracks"]]
    end = bars + extra + 1
    out["sections"] = [{"name": "mix in", "kind": "intro", "from": 1, "to": extra + 1, "energy": 0.5}, *out.get("sections", []),
                       {"name": "mix out", "kind": "outro", "from": end, "to": end + extra, "energy": 0.5}]
    out["bars"] = bars + 2 * extra
    return out


def radio(score: dict) -> tuple[float, float]:
    """The remix bars of the radio edit, the second not included."""
    rows = score.get("sections") or []
    a, b = 1.0, score["bars"] + 1.0
    head = next((s["from"] for s in rows if s["kind"] != "intro"), None)
    tail = next((s["to"] for s in reversed(rows) if s["kind"] != "outro"), None)
    if head is not None:
        a, b = max(a, head - RADIO_ENDS), min(b, tail + RADIO_ENDS)
    return float(a), float(b)
