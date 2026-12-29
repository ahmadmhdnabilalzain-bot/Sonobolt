"""What each part of a song is called, from how its sung lines return, how loud it is and where it stands (DJAI-569).

A part's numbers are the facts below plus the answer of a few plain rules (the block of words that comes back most is
the chorus, a returning block that leads into it the pre-chorus, unsung ends are intro and outro). A small softmax
regression weighs them; its weights (``naming_weights.json``) were fitted on 16 of the owner's songs, two labellings
each, by ``tools/lyrics/fit_names.py``. Scored with each song left out in turn it named about two thirds of the time
rightly, where two labellers agree with each other four fifths of the time (docs/lyrics/MEASURED.md). The result is a
claim with a chance, not a fact: only a part at ``SURE`` or above with confirmed words may be called sure.
"""
from __future__ import annotations

import difflib
import functools
import json
import os
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

KINDS = ("intro", "verse", "pre_chorus", "chorus", "post_chorus", "bridge", "build", "drop", "breakdown",
         "instrumental", "outro")
SURE, LIKELY = 0.9, 0.5
REPEATED, QUIET_DB = 0.5, 4.0
WEIGHTS_FILE = Path(__file__).with_name("naming_weights.json")
SWITCH = "DJAI_LYRICS_NAMES"                    # "return": also weigh how the words come back (off until judged)
RETURN_WEIGHTS_FILE = Path(__file__).with_name("naming_weights_return.json")
NEAR = 0.75                                     # lines this alike are the same line sung again


@dataclass(frozen=True)
class Heard:
    """One part: the folded words of its lines, its bars, its level and how much of it is sung (0..1)."""

    keys: tuple[str, ...]
    start_bar: int
    end_bar: int
    level_db: float
    voice: float


def _where(parts: Sequence[Heard]) -> dict[str, set[int]]:
    out: dict[str, set[int]] = {}
    for i, part in enumerate(parts):
        for key in part.keys:
            out.setdefault(key, set()).add(i)
    return out


def _returns(parts: Sequence[Heard]) -> list[float]:
    """Share of each part's lines that are sung in another part too."""
    where = _where(parts)
    return [float(np.mean([len(where[k]) > 1 for k in p.keys])) if p.keys else 0.0 for p in parts]


def _chorus(parts: Sequence[Heard], again: Sequence[int], median: float) -> set[int]:
    """The returning parts that are the chorus: the largest group that shares its words, the louder the better."""
    group: dict[int, int] = {}
    for i in again:
        a = set(parts[i].keys)
        group[i] = next((group[j] for j in group
                         if len(a & set(parts[j].keys)) / max(1, min(len(a), len(set(parts[j].keys)))) >= 0.5), i)
    families: dict[int, list[int]] = {}
    for i, g in group.items():
        families.setdefault(g, []).append(i)
    if not families:
        return set()

    def level(members: list[int]) -> float:
        return float(np.mean([parts[i].level_db for i in members]))

    best = max(families.values(), key=lambda m: (len(m) > 1, len(m) + (level(m) - median) / 3.0))
    out = set(best)
    for members in families.values():
        if len(members) > 1 and level(members) >= level(best) - 1.0:
            out |= set(members)
    return out


def rules(parts: Sequence[Heard]) -> list[str]:
    """The plain rules' answer for every part."""
    n = len(parts)
    if not n:
        return []
    returns, median = _returns(parts), float(np.median([p.level_db for p in parts]))
    again = [i for i in range(n) if parts[i].keys and returns[i] >= REPEATED]
    chorus = _chorus(parts, again, median)
    out = ["instrumental" if not p.keys else "chorus" if i in chorus else "verse" for i, p in enumerate(parts)]
    for i in again:
        if i not in chorus and i + 1 in chorus:
            out[i] = "pre_chorus"
    sung = [i for i in range(n) if out[i] == "chorus"]
    if len(sung) >= 2:
        for i in range(sung[1] + 1, sung[-1]):
            if out[i] == "verse" and returns[i] < 0.2 and i - 1 in chorus:
                out[i] = "bridge"
    first = next((i for i in range(n) if out[i] in ("verse", "chorus") and len(parts[i].keys) >= 2
                  and parts[i].level_db >= median - QUIET_DB), 0)
    out[:first] = ["intro"] * first
    if not parts[0].keys:
        out[0] = "intro"
    last = parts[-1]
    if not last.keys or (sung and n - 1 > sung[-1]
                         and (last.level_db < median - 1.0 or last.end_bar - last.start_bar <= 8)):
        out[-1] = "outro"
    return out


@functools.lru_cache(maxsize=65536)
def _near(a: str, b: str) -> bool:
    return a == b or difflib.SequenceMatcher(None, a, b).ratio() >= NEAR


def spread(parts: Sequence[Heard]) -> np.ndarray:
    """How each part's words come back: a chorus returns again and again after other words, across the song; a verse
    sung twice returns once, or close by. ``(parts, 5)``; zeros for a part without words."""
    sung = [j for j, p in enumerate(parts) if p.keys]
    end = max((p.end_bar for p in parts), default=1) or 1
    out = np.zeros((len(parts), 5))
    for i, part in enumerate(parts):
        if not part.keys:
            continue
        again = [np.mean([any(_near(k, m) for m in parts[j].keys) for k in part.keys]) >= 0.5 for j in sung]
        times = sum(x and (n == 0 or not again[n - 1]) for n, x in enumerate(again))     # met again after other words
        where = [j for j, x in zip(sung, again) if x]
        span = (parts[where[-1]].end_bar - parts[where[0]].start_bar) / end if where else 0.0
        out[i] = [min(times, 4) / 4, span, times <= 1, times >= 3, min(sum(again), 6) / 6]
    return out


def features(parts: Sequence[Heard]) -> np.ndarray:
    """``(parts, numbers)``."""
    n = len(parts)
    where, returns, plain = _where(parts), _returns(parts), rules(parts)
    median = float(np.median([p.level_db for p in parts])) if n else 0.0
    end = max((p.end_bar for p in parts), default=1)
    rows = []
    for i, p in enumerate(parts):
        times = float(np.mean([len(where[k]) for k in p.keys])) if p.keys else 0.0
        rows.append([
            bool(p.keys), min(len(p.keys), 12) / 6, returns[i], min(times, 4) / 2, (p.level_db - median) / 6, p.voice,
            (p.level_db - parts[i - 1].level_db) / 6 if i else 0.0,
            (parts[i + 1].level_db - p.level_db) / 6 if i + 1 < n else 0.0,
            p.start_bar / end, i == 0, i == n - 1, min(p.end_bar - p.start_bar, 32) / 16,
            i + 1 < n and any(len(where[k]) > 1 for k in parts[i + 1].keys),
            any(parts[j].keys for j in range(i)), any(parts[j].keys for j in range(i + 1, n)),
            *(plain[i] == kind for kind in KINDS)])
    return np.array(rows, float)


def by_return() -> bool:
    return os.environ.get(SWITCH, "").strip().lower() == "return"


def chances(parts: Sequence[Heard], weights: dict | None = None, *, returns: bool = False) -> np.ndarray:
    """``(parts, KINDS)``: how likely each name is. ``returns``: weigh ``spread`` too, with its own weights."""
    weights = weights or json.loads((RETURN_WEIGHTS_FILE if returns else WEIGHTS_FILE).read_text(encoding="utf-8"))
    x = features(parts)
    if returns:
        x = np.hstack([x, spread(parts)])
    z = x @ np.asarray(weights["weights"]).T + np.asarray(weights["bias"])
    z = z - z.max(axis=1, keepdims=True)
    p = np.exp(z)
    return p / p.sum(axis=1, keepdims=True)
