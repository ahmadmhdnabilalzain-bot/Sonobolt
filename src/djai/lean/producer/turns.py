"""Turns (DJAI-683): a small mark at every border between two sections that has none, not only before a drop.

``turns`` also gives the bars where the bass leaves for one bar, and gives each border one small means that fits its way: up into a bigger section, down into a smaller one, out of a
drop. The means: a drummer's fill, a falling sweep, a reverse hit, an echo on the last sung word, one beat left empty. No two
borders in a row get the same, and none sounds over a sung word. A build into its drop keeps the build.
``bare_borders`` names the borders of a score that have nothing.

It takes only sections, where the voice is heard and a style, so a change between two songs can use it as a remix does.

Limits: "never over a sung word" holds for the phrases it is told of (the reverse hit counts from its last bar, where it is
heard); an echo rings on after its word. Nothing here has been heard.
"""
from __future__ import annotations

from . import groove_maker

RANK = {"outro": 1, "intro": 2, "break": 2, "bridge": 3, "verse": 4, "pre": 5, "build": 6, "chorus": 7, "drop": 8}
MEANS = ("fill", "sweep_down", "reverse_hit", "echo_word", "empty_beat")
FITS = {"up": ("fill", "reverse_hit", "empty_beat", "echo_word"), "down": ("sweep_down", "echo_word", "fill", "empty_beat"),
        "out": ("sweep_down", "echo_word", "empty_beat", "fill"), "level": ("fill", "echo_word", "empty_beat", "sweep_down")}
MOST_ECHOES = 8                              # a track's effect chain holds no more


def _way(one: str, two: str) -> str:
    if one == "drop" and two != "drop":
        return "out"
    up = RANK.get(two, 4) - RANK.get(one, 4)
    return "up" if up > 0 else "down" if up < 0 else "level"


def _clear(sung: list, a: float, b: float) -> bool:
    return not any(x < b - 1e-6 and y > a + 1e-6 for x, y in sung)


def _word_end(sung: list, at: float) -> float | None:
    """Where the phrase ends that an echo could hang on: within a bar before the border, and nobody starts right after."""
    ends = [y for _, y in sung if at - 1 - 1e-6 <= y <= at + 1e-6]
    return max(ends) if ends and _clear(sung, at, at + 0.5) else None


def _bass_out(sections: list[dict], sung: list) -> list[int]:
    """The bars where the bass leaves for one bar, as released remixes do: the 8th bar of a drop of 16 bars or more (between
    its two halves), and every 32nd bar of a stretch of singing that long."""
    bars = [int(s["from"]) + 7 for s in sections if s["kind"] == "drop" and s["to"] - s["from"] >= 16]
    stretches: list[list[float]] = []
    for a, b in sung:
        if stretches and a - stretches[-1][1] < 2:
            stretches[-1][1] = max(stretches[-1][1], b)
        else:
            stretches.append([a, b])
    for a, b in stretches:
        for bar in range(int(a) + 31, int(b), 32):
            if not any(s["kind"] in ("drop", "build") and s["from"] <= bar < s["to"] for s in sections):
                bars.append(bar)
    return sorted(set(bars))


def turns(sections: list[dict], sung: list | None = None, style: str = "club", seed: int = 0,
          voice_tracks: list[str] | None = None) -> dict:
    """``{"tracks", "fx", "voice_fx", "turns"}`` for the borders of ``sections``. ``sung``: where the voice is heard, [[from,
    to], ...] in the bars the sections are in. ``voice_tracks``: the tracks an empty beat leaves sounding (["voice"] when
    ``sung`` is given). ``voice_fx`` goes into the "fx" of the voice's track. ``turns``: what each border got."""
    sung = sorted(sung or [])
    keep = voice_tracks if voice_tracks is not None else (["voice"] if sung else [])
    plan, fx, voice_fx, drums, before = [], [], [], {}, None
    for i, (one, two) in enumerate(zip(sections, sections[1:])):
        at, way = two["from"], _way(one["kind"], two["kind"])
        row = {"at": at, "from": one["kind"], "into": two["kind"], "way": way}
        if one["kind"] == "build" and two["kind"] == "drop":
            plan.append({**row, "means": "build"})
            before = "build"
            continue
        beats = next((b for b in ((2, 1) if way == "up" else (1,)) if _clear(sung, at - b / 4, at)), None)
        end = _word_end(sung, at)
        can = {"fill": beats is not None, "sweep_down": _clear(sung, at, at + 1), "reverse_hit": at > 2 and _clear(sung, at - 1, at),
               "echo_word": end is not None and len(voice_fx) < MOST_ECHOES, "empty_beat": True}
        able = [m for m in FITS[way] if can[m] and m != before]
        means = able[(seed + i) % len(able)] if able else "empty_beat"
        if means == "fill":
            row["beats"] = beats
            for track in groove_maker.drum_fill(style, at - 1, beats, 0.8 if way == "up" else 0.35, seed + i):
                name = f"turn {track['name'].split()[-1]}"
                drums.setdefault(name, {**track, "name": name, "play": []})["play"] += track["play"]
        elif means == "sweep_down":
            fx.append({"kind": "downlifter", "from": at, "to": at + 1, "level": -10})
        elif means == "reverse_hit":
            fx.append({"kind": "reverse", "at": at, "level": -8})
        elif means == "echo_word":
            voice_fx.append({"kind": "delay.dub", "at": round(end - 0.25, 3), "beats": 4, "level": -12})
        else:
            fx.append({"kind": "silence", "from": at - 0.25, "to": at, "but": list(keep)})
        plan.append({**row, "means": means})
        before = means
    out = _bass_out(sections, sung)
    highpass = [p for bar in out for p in ([bar, 20], [bar, 250, "hold"], [bar + 1, 20, "hold"])]
    return {"tracks": list(drums.values()), "fx": fx, "voice_fx": voice_fx, "turns": plan, "bass_out": out,
            "bass_highpass": highpass}


def bare_borders(score: dict) -> list[str]:
    """One line for each border where nothing marks the change: no effect, fill, drop-out or echo in the bar before it."""
    sections, tracks, out = score.get("sections") or [], score.get("tracks") or [], []
    for one, two in zip(sections, sections[1:]):
        at = two["from"]

        def near(x) -> bool:
            return x is not None and at - 1 - 1e-6 <= x <= at + 1e-6

        marked = any(near(f.get("at", f.get("from"))) or near(f.get("to")) for f in score.get("fx") or [])
        for track in tracks:
            marked = marked or any(near(f.get("at")) for f in track.get("fx") or [])
            marked = marked or any(near(p[0]) and p[1] <= -40 for p in (track.get("moves") or {}).get("level") or [])
            marked = marked or any(at - 1 - 1e-6 <= p.get("from", -9) < at or at - 1 < p.get("to", -9) < at      # a fill, a drop-out
                                   for p in track.get("play") or [])
        if not marked:
            out.append(f"nothing marks the border at bar {at:g} ({one['kind']} into {two['kind']}): give it a turn")
    return out
