"""Whether a change of song is carried (DJAI-643, 644): the change the owner refused went thin for two bars, 2 to 4 dB under what came
before, and then the new song's drums jumped in. No check named it: each step was under the 6 dB that ``level_jump`` allows.

``problems`` reads the loudness and the low end of every bar of a passage and names a valley near a change: one to ``LONGEST`` bars that lie
``DIP_DB`` under both the bars before and the bars after (the low end: ``LOW_DIP_DB``, two bars or more). Bars declared in ``stops`` or as
``beat_away`` are left out: there it is wanted.

Limits: ``DIP_DB`` is the least that was measured on that one refused change; ``LOW_DIP_DB`` is our own line. A valley that a song has by
itself, a break of its own, is named too when it falls on the change: declare it. What is thin in feeling but not in level is not found.
"""
from __future__ import annotations

import numpy as np

from .. import loudness
from . import score as booth_score

DIP_DB, LOW_DIP_DB = 2.0, 6.0
LONGEST = 4             # bars of a valley
AROUND = 2              # bars before and after it that must be there to compare with
NEAR = 4                # a valley that begins this many bars after the change still belongs to it
LOW_HZ = 150.0


def bars(score: dict, audio: np.ndarray, rate: int, first: int, to: int) -> list[tuple[float, float]]:
    """``(loudness, low end)`` in dB of every bar of mix bars [first, to); ``audio`` is mono and begins at ``first``."""
    tempo = booth_score.tempo_map(score, rate)
    zero, out = booth_score.frame(tempo, first), []
    for bar in range(first, to):
        x = np.asarray(audio[booth_score.frame(tempo, bar) - zero:booth_score.frame(tempo, bar + 1) - zero], np.float32)
        power = np.abs(np.fft.rfft(x)) ** 2 if len(x) else np.zeros(1)
        freq = np.fft.rfftfreq(len(x), 1 / rate) if len(x) else np.zeros(1)
        level = loudness._lufs(x, rate) if len(x) else None
        out.append((-70.0 if level is None else max(float(level), -70.0),
                    max(float(10 * np.log10(power[(freq >= 20) & (freq < LOW_HZ)].sum() / max(len(x), 1) ** 2 + 1e-12)), -90.0)))
    return out


def wanted(score: dict, bar: int) -> bool:
    """Whether the score says that the music falls away in this bar."""
    spans = [tuple(s) for s in score.get("stops", [])] + [(m["from"], m["to"]) for m in score.get("meant", [])
                                                          if m.get("what") == "beat_away" and "from" in m and "to" in m]
    return any(a < bar + 1 and b > bar for a, b in spans)


def valleys(levels: list[float], change: int, dip: float, least: int = 1) -> list[tuple[int, int, float]]:
    """``(first, length, depth)`` of the deepest valley that begins between ``AROUND`` bars before ``change`` and ``NEAR`` after it."""
    found = []
    for a in range(max(change - AROUND, AROUND), min(change + NEAR, len(levels) - AROUND) + 1):
        for n in range(least, LONGEST + 1):
            if a + n + AROUND > len(levels):
                break
            inside = levels[a:a + n]
            edges = min(np.mean(levels[max(a - 4, 0):a]), np.mean(levels[a + n:a + n + AROUND]))
            depth = float(edges - np.mean(inside))
            if depth >= dip and max(inside) < edges - dip / 2:              # every bar of it is low, not one of them very
                found.append((a, n, round(depth, 1)))
    return sorted(found, key=lambda v: -v[2] * v[1])[:1]


def problems(score: dict, audio: np.ndarray, rate: int, first: int, to: int, changes: list[float]) -> list[str]:
    """What does not carry, in words, for each mix bar in ``changes`` where another song comes in."""
    out, read = [], None
    for at in changes:
        change = int(at) - first
        if change < AROUND or to - int(at) < AROUND:
            out.append(f"the change at bar {at:g} needs {AROUND} bars before it and {AROUND} after it in the passage, to hear whether it carries")
            continue
        read = read if read is not None else bars(score, audio, rate, first, to)
        for name, k, dip, least in (("level", 0, DIP_DB, 1), ("low end", 1, LOW_DIP_DB, 2)):
            for a, n, depth in valleys([row[k] for row in read], change, dip, least):
                if not all(wanted(score, first + b) for b in range(a, a + n)):
                    out.append(f"the change at bar {at:g} is not carried: the {name} lies {depth:g} dB lower in bars {first + a} to {first + a + n - 1} "
                               "than before and after. Bring the new song in at full weight or keep the old one up until then")
    return out
