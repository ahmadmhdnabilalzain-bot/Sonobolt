"""Some bars of a score as a score of their own (DJAI-683), so that a tool can hear a drop without rendering the whole remix.

``window(score, a, b)``: remix bars a up to b become bars 1 up to b - a + 1: every play is cut and moved, a pattern or a clip
keeps the bar of its loop it stood at, a take the song bars that sounded there, a move the value in force at a. ``back(plays,
a)``: plays written for a short score, moved to the bars they stand for. The renderer mixes what it is given, so the short
score renders in a fraction of the time (at least 16 bars, the rest silent); its tracks' own audio is what the whole remix's tracks hold there. Write the score
out first (``agent.written_out``) where it holds "comp" or "rhythm" plays; "bass_line" is left out by the caller, since
writing it measures the whole remix."""
from __future__ import annotations

from . import score as sc


def _bar(x: float):
    return int(round(x)) if abs(x - round(x)) < 1e-6 else round(x, 4)


def _cut(play: dict, a: float, b: float) -> dict | None:
    """``play`` between remix bars a and b, moved to bar 1; None where it does not sound there."""
    shift = a - 1
    if "take" in play:
        (x, y), k, at = play["take"], play.get("stretch", 1), play["at"]
        lo, hi = max(at, a), min(at + (y - x) * k, b)
        if hi - lo <= 1e-6:
            return None
        return {**play, "take": [_bar(x + (lo - at) / k), _bar(x + (hi - at) / k)], "at": _bar(lo - shift)}
    start, end = play["from"], play["to"]
    lo, hi = max(start, a), min(end, b)
    if hi - lo <= 1e-6:
        return None
    out = {**play, "from": _bar(lo - shift), "to": _bar(hi - shift)}
    gone = lo - start                                      # the bars of it that lie before the window
    if "pattern" in play:
        rows = play["pattern"].split("|")
        turn = int(gone + 1e-6) % len(rows)
        out["pattern"] = "|".join(rows[turn:] + rows[:turn])
    elif "notes" in play or "hits" in play:
        kind, long = "notes" if "notes" in play else "hits", play["bars"]
        turn = int(gone + 1e-6) % long
        out[kind] = [[(int(n[0]) - 1 - turn) % long + 1, *n[1:]] for n in play[kind]]
    elif "song" in play:
        first, last = play["song"]
        out["song"] = [_bar(first + gone), _bar(min(last, first + gone + (hi - lo)))]
    return out


def _moved(points: list, a: float, b: float) -> list:
    """A move's points between bars a and b, with the value in force at a written at bar 1."""
    before = [p for p in points if p[0] <= a]
    inside = [[_bar(p[0] - a + 1), *p[1:]] for p in points if a < p[0] < b]
    return ([[1, *before[-1][1:]]] if before else []) + inside


def _hearing(item: dict, names: set) -> dict:
    """``item`` without the strip devices that listen to a track the window left out: they would have nothing to hear."""
    if not isinstance(item.get("strip"), list):
        return item

    def kept(devices: list) -> list:
        return [{**d, "steps": kept(d["steps"])} if isinstance(d.get("steps"), list) else d
                for d in devices if not (isinstance(d.get("key"), str) and d["key"] not in names)]

    return {**item, "strip": kept(item["strip"])}


def window(score: dict, a: float, b: float) -> dict:
    """Remix bars a up to b of ``score`` as a score of its own."""
    tracks = []
    for t in score.get("tracks") or []:
        plays = [q for p in t.get("play") or [] if (q := _cut(p, a, b))]
        if not plays:
            continue
        moves = {k: m for k, points in (t.get("moves") or {}).items() if (m := _moved(points, a, b))}
        tracks.append({**{k: v for k, v in t.items() if k != "moves"}, "play": plays, **({"moves": moves} if moves else {})})
    names = {t["name"] for t in tracks}
    tracks = [_hearing({k: v for k, v in t.items() if not (k == "duck" and v.get("by") not in names)}, names) for t in tracks]
    chords = score.get("chords") or []
    now = [c for c in chords if c[0] <= a]
    fx = []
    for x in score.get("fx") or []:
        if "at" in x:
            if a <= x["at"] < b:
                fx.append({**x, "at": _bar(x["at"] - a + 1)})
        elif min(x["to"], b) - max(x["from"], a) > 1e-6:
            fx.append({**x, "from": _bar(max(x["from"], a) - a + 1), "to": _bar(min(x["to"], b) - a + 1)})
    sections = [{**s, "from": _bar(max(s["from"], a) - a + 1), "to": _bar(min(s["to"], b) - a + 1)}
                for s in score.get("sections") or [] if min(s["to"], b) - max(s["from"], a) > 1e-6]
    fx = [{**x, "but": [n for n in x["but"] if n in names]} if x.get("but") else x for x in fx]      # a track left out
    buses = {k: _hearing({**v, "tracks": [n for n in v["tracks"] if n in names]}, names)
             for k, v in (score.get("buses") or {}).items()}
    long = int(round(b - a))
    if long < sc.BARS[0]:                                  # the renderer plays no less: what follows the window is silent
        sections.append({"name": "past the window", "kind": "outro", "from": long + 1, "to": sc.BARS[0] + 1, "energy": 0.0})
        long = sc.BARS[0]
    return {**{k: v for k, v in score.items() if k != "bass_line"}, "bars": long, "tracks": tracks, "fx": fx,
            "sections": sections, "chords": ([[1, now[-1][1]]] if now else []) + [[_bar(c[0] - a + 1), c[1]] for c in chords if a < c[0] < b],
            "buses": {k: v for k, v in buses.items() if v["tracks"]}}


def back(plays: list, a: float) -> list:
    """Plays written for a short score that starts at remix bar a, at the bars of the whole remix."""
    return [{**p, **{k: _bar(p[k] + a - 1) for k in ("at", "from", "to") if k in p}} for p in plays]
