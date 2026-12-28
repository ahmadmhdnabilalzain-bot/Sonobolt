"""When is an intro in phrase by construction: it is the song's own bars that run into the entry, nothing joined.

Then its bar 1 is the song's bar ``entry - n`` and its chord cycle sits where the song's does, whatever the bass line of
the two parts looks like. Taken as proven only when all hold: the loop stage says ``continuous``; the entry is on the
song's phrase line and the intro is whole phrases; and the intro's own drum and bass layers, bar by bar, are the samples
of the song's stems from those very bars (a sample of rounding allowed). Anything else is left to the measurement.

Limit: the phrase line is ``groove_loop.phrase_phase``, a heuristic.
"""
from __future__ import annotations

import numpy as np

from .groove_types import Groove, Song

PHRASE_BARS = 4
SAME_DB = -30.0         # what a bar of the intro may differ from the song's bar, against that bar
EDGE_S = 0.05           # the bar's edges are left out: the joins fade there
LAYERS = ("drums", "bass")


def own_bars(song: Song, groove: Groove) -> tuple[int, int] | None:
    """``(first, last)`` song bar (0-based) of the intro when it is in phrase by construction, else None."""
    report = groove.report
    phase = (report.get("entry") or {}).get("phrase_phase")
    if not report.get("continuous") or phase is None:
        return None
    first = groove.entry_bar - groove.n_bars
    if (groove.source == "beat" or first < 0
            or (groove.entry_bar - phase) % PHRASE_BARS or groove.n_bars % PHRASE_BARS
            or any(name not in groove.layers for name in LAYERS)):
        return None
    mine = sum(groove.layers[name] for name in LAYERS)
    theirs = sum(song.stems[name] for name in LAYERS)
    edge = int(EDGE_S * song.rate)
    for k in range(groove.n_bars):
        a, b = int(round(k * song.bar)) + edge, int(round((k + 1) * song.bar)) - edge
        at = song.at(first) + a
        if b > len(mine) or at + (b - a) + 1 > len(theirs):
            return None
        got = mine[a:b]
        scale = max(float(np.mean(np.square(theirs[at:at + b - a]))), 1e-12)
        off = min(float(np.mean(np.square(got - theirs[at + lag:at + lag + b - a]))) for lag in (0, -1, 1))
        if off > scale * 10 ** (SAME_DB / 10):
            return None
    return first, groove.entry_bar - 1
