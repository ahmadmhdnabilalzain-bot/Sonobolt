"""A booth score and its render, put to the independent check (``check.py``, which knows nothing of the booth).

``check_score(score, songs, rendered)`` writes the plan from the score and renders, by itself, only what the checks read:
each deck's parts where two decks sound together, around every exit, and the first bars of every play. Plays that never
sound together share a deck channel, as on a real mixer, so a long mix needs few channels. ``score["stops"]``
(``[[from_bar, to_bar]]``, mix bars) is handed on. Scratches, shots and effects are in the mix that is measured, not in the channels.
A play at half or double time, reversed, or looped under a bar gets no drum pattern, so ``bar_phase`` does not judge it.
"""
from __future__ import annotations

import numpy as np

from . import check, engine

PARTS = {"drums": "drums", "bass": "bass", "voice": "vocals", "melody": "other"}      # the score's name, the checker's
HEAD_BARS = 8           # of every play, for the drum pattern


def check_rate(rendered) -> int:
    return int(getattr(rendered.result, "rate", 44100))


def pattern(play: dict, song) -> list[float] | None:
    """How often the song's own kick falls in each sixteenth of its bar, over the bars the play takes."""
    loop = float(play.get("loop") or 0)
    if float(play.get("time", 1)) != 1 or play.get("reverse") or 0 < loop < 1:
        return None
    a, b = int(song.at(play["from"])), int(song.at(play["from"] + min(loop or play["bars"], HEAD_BARS * 2)))
    pad = song.rate // 2
    drums = song.read("drums", a - pad, b + pad).mean(axis=1)
    hits = check._kicks(drums, song.rate) + a - pad
    hits = hits[(hits >= a - song.rate // 50) & (hits < b - song.rate // 50)]
    if not len(hits):
        return None
    place = (hits - song.at(1)) / (song.at(2) - song.at(1))
    return np.bincount(np.round(place * 16).astype(int) % 16, minlength=16).astype(float).tolist()


def plan_of(score: dict, songs: dict, rendered) -> tuple[dict, dict[str, list[dict]]]:
    """``(plan, plays of each channel)`` for a render of the whole mix."""
    ends: list[float] = []
    channels: dict[str, list[dict]] = {}
    decks = []
    for play in sorted(score.get("plays", []), key=lambda p: p["at"]):
        end = play["at"] + play["bars"]
        free = next((i for i, last in enumerate(ends) if last <= play["at"] - 1), None)       # a bar to change the record
        if free is None:
            free = len(ends)
            ends.append(end)
        ends[free] = end
        channels.setdefault(str(free + 1), []).append(play)
        decks.append({"song": play["song"], "from_bar": play["at"], "to_bar": end, "channel": str(free + 1),
                      "pattern": pattern(play, songs[play["song"]])})
    joins = []
    for one, two in zip(decks, decks[1:]):
        if two["from_bar"] < one["to_bar"]:
            joins.append({"from_bar": two["from_bar"], "to_bar": min(one["to_bar"], two["to_bar"])})
    frames = list(rendered.frames)
    bpm = [60.0 * check_rate(rendered) * 4 / max(b - a, 1) for a, b in zip(frames, frames[1:])]
    return {"bars": frames, "bpm": bpm, "decks": decks, "joins": joins, "stops": list(score.get("stops", [])),
            "partial_channels": True}, channels


def windows(play: dict, others: list[dict], total: float) -> list[tuple[int, int]]:
    """Whole-bar stretches ``[first, last)`` of a play that a check reads, merged."""
    start, end = play["at"], play["at"] + play["bars"]
    want = [(start, min(start + HEAD_BARS, end)), (end - 1, end + 1)]
    for other in others:
        lo, hi = max(start, other["at"]), min(end, other["at"] + other["bars"])
        if other is not play and hi > lo:
            want.append((lo, hi))
    out: list[list[int]] = []
    for lo, hi in sorted((max(int(np.floor(a)), 1), int(min(np.ceil(b), total + 1))) for a, b in want):
        if out and lo <= out[-1][1]:
            out[-1][1] = max(out[-1][1], hi)
        elif hi > lo:
            out.append([lo, hi])
    return [(a, b) for a, b in out]


def alone(score: dict, play: dict, part: str) -> dict:
    """The score with only ``play``, and of it only ``part``."""
    muted = {n: [[play["at"], -60]] for n in PARTS if n != part}
    return {**score, "plays": [{**play, "moves": {**(play.get("moves") or {}), **muted}}], "effects": [], "scratches": [], "shots": [], "master": {}}


def channels_of(score: dict, songs: dict, rendered, channels: dict, *, cache=None) -> dict[str, np.ndarray]:
    plays, total = score.get("plays", []), float(score["bars"])
    heard = {f"{name}.{key}": np.zeros(len(rendered.audio), np.float32) for name in channels for key in PARTS.values()}
    for name, mine in channels.items():
        for play in mine:
            for first, last in windows(play, plays, total):
                at = rendered.frames[first - 1]
                for part, key in PARTS.items():
                    audio = engine.render(alone(score, play, part), songs, first, last, only={play["id"]}, limit=False,
                                          cache=cache).audio
                    piece = np.asarray(audio, np.float32).mean(axis=1)[: len(rendered.audio) - at]
                    heard[f"{name}.{key}"][at:at + len(piece)] = piece
    return heard


def kick_offsets(plan: dict, heard: dict, rate: int) -> list:
    """How far the two decks' kicks land apart at the start and at the end of every overlap (a note, never a fault)."""
    bars = plan["bars"]
    frame = lambda bar: int(np.interp(bar - 1, np.arange(len(bars)), bars))       # noqa: E731
    out = []
    decks = plan["decks"]
    for i, one in enumerate(decks):
        for two in decks[i + 1:]:
            lo, hi = max(one["from_bar"], two["from_bar"]), min(one["to_bar"], two["to_bar"])
            if hi <= lo:
                continue
            said = []
            for name, a, b in (("start", lo, min(lo + 1, hi)), ("end", max(hi - 1, lo), hi)):
                span = (frame(a), frame(b))
                k1, k2 = (check._kicks(heard[f"{d['channel']}.drums"], rate, *span) for d in (one, two))
                apart = [float(x[np.argmin(np.abs(x))]) for x in (k2 - k for k in k1) if len(x)]
                apart = [v for v in apart if abs(v) < 0.12 * rate]
                said.append(f"{name} {1000 * np.median(apart) / rate:+.0f} ms" if apart else f"{name} no kick in both")
            out.append(check.Check("kick_offset", True, None, None,
                                   f"bars {lo:g} to {hi:g}, the second deck's kicks against the first's: {', '.join(said)}.",
                                   None, int(lo), advisory=True))
    return out


def check_score(score: dict, songs: dict, rendered, *, cache=None) -> list:
    plan, channels = plan_of(score, songs, rendered)
    heard = channels_of(score, songs, rendered, channels, cache=cache)
    return [*check.check_mix(rendered.audio, check_rate(rendered), plan, heard),
            *kick_offsets(plan, heard, check_rate(rendered))]
