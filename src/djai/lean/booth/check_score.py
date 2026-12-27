"""A booth score and its render, put to the independent check (``check.py``, which knows nothing of the booth).

``check_score(score, songs, rendered)`` writes the plan from the score and renders each deck's parts by themselves. Plays
that never sound together share a deck channel, as on a real mixer, so a long mix needs few channels. Scratches and effects
are in the mix that is measured, not in the channels.
"""
from __future__ import annotations

import numpy as np

from . import check, engine

PARTS = {"drums": "drums", "bass": "bass", "voice": "vocals", "melody": "other"}      # the score's name, the checker's


def plan_of(score: dict, rendered) -> tuple[dict, dict[str, list[dict]]]:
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
        decks.append({"song": play["song"], "from_bar": play["at"], "to_bar": end, "channel": str(free + 1)})
    joins = []
    for one, two in zip(decks, decks[1:]):
        if two["from_bar"] < one["to_bar"]:
            joins.append({"from_bar": two["from_bar"], "to_bar": min(one["to_bar"], two["to_bar"])})
    frames = list(rendered.frames)
    bpm = [60.0 * check_rate(rendered) * 4 / max(b - a, 1) for a, b in zip(frames, frames[1:])]
    return {"bars": frames, "bpm": bpm, "decks": decks, "joins": joins}, channels


def check_rate(rendered) -> int:
    return int(getattr(rendered.result, "rate", 44100))


def alone(score: dict, plays: list[dict], part: str) -> dict:
    """The score with only ``plays``, and of them only ``part``."""
    muted = [{**p, "moves": {**(p.get("moves") or {}), **{n: [[p["at"], -60]] for n in PARTS if n != part}}} for p in plays]
    return {**score, "plays": muted, "effects": [], "scratches": []}


def check_score(score: dict, songs: dict, rendered, *, cache=None) -> list:
    plan, channels = plan_of(score, rendered)
    heard = {}
    for name, plays in channels.items():
        for part, key in PARTS.items():
            audio = engine.render(alone(score, plays, part), songs, limit=False, cache=cache).audio
            heard[f"{name}.{key}"] = np.asarray(audio, np.float32).mean(axis=1)[: len(rendered.audio)]
    return check.check_mix(rendered.audio, check_rate(rendered), plan, heard)
