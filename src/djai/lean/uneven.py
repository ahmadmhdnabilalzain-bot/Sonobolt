"""Unevenness that we made: the recording's own drum hits, in the recording and in the finished file (DJAI-662).

It judges what the build did and never the player. A remake that hands a timing step over earlier beats can move the
struck kicks of one bar, and a bar too thin for the other readings then passes unread.

Rule, written before any real song was read:

* A struck beat: the drums part of the recording has a hit within ``NEAR`` of a beat of where the build's map puts that
  beat. The hit is then looked for in the finished file, up to ``SEARCH_S`` from where an unbent map would leave it, by
  how its rise matches the recording's. (The stored map has bar lines only: what was bent inside a bar shows there.)
* In the recording a hit stands off its own straight line through the bar and its two neighbours; in the finished file
  off the grid, less the song's one offset.
* A fault: at a struck beat the file is less even than the recording by more than ``OVER`` of a beat. A map that makes
  loose playing straighter is never a fault.
* A bar with fewer than ``STRUCK`` struck beats is "not known".
"""
from __future__ import annotations

import numpy as np

from .one_tempo import attacks, onset_envelope

NEAR = 0.125               # beats from the mapped beat within which a hit is that beat's: nearer to it than to the sixteenth beside
STRUCK = 3                 # struck beats a bar needs to be judged
OVER = 0.025               # of a beat: 11.5 ms at 130 BPM
SEARCH_S = 0.15
BEFORE_S, AFTER_S = 0.03, 0.08        # the rise of the recording's hit that is matched
MATCH = 0.5                           # correlation below which the hit was not found in the file
FAINT = 0.2                           # a hit weaker than this share of the usual one is not a struck beat


def _found(ours: tuple, theirs: tuple, hit: float, expect: float) -> float | None:
    """Where the finished file rises as the recording does at ``hit``, searched about ``expect``; None where nowhere."""
    (env, times), (source, source_times) = ours, theirs
    step = float(times[1] - times[0])
    wanted = np.interp(hit + np.arange(-BEFORE_S, AFTER_S, step), source_times, source)
    lags = np.arange(-SEARCH_S, SEARCH_S + step / 2, step)
    have = np.stack([np.interp(expect + lag + np.arange(-BEFORE_S, AFTER_S, step), times, env) for lag in lags])
    a, b = have - have.mean(axis=1, keepdims=True), wanted - wanted.mean()
    like = (a @ b) / (np.linalg.norm(a, axis=1) * np.linalg.norm(b) + 1e-12)
    best = int(np.argmax(like))
    return None if like[best] < MATCH else float(expect + lags[best])


def read(source: np.ndarray, drums: np.ndarray, file: np.ndarray, rate: int, places: list) -> dict:
    """``source``, ``drums`` (the recording's drums part) and ``file``: mono at ``rate``. ``places``: consecutive bars of
    the song as ``(bar of the file from 1, bar of the song from 0, recording seconds of its four beats, file seconds)``.

    ``{"verdict": "fault" | "ok" | "not known", "off": [{"bar", "song_bar", "ms"}], "unknown": [{"bar", "song_bar",
    "hits"}], "worst_ms", "judged"}``."""
    times, strengths = attacks(drums, rate)
    theirs, ours = onset_envelope(source, rate), onset_envelope(file, rate)
    usual = float(np.median(strengths)) if len(strengths) else 0.0
    times = times[strengths >= FAINT * usual]
    bars = []                    # per bar: [(beat number, recording second, file second of the hit, file second of the beat)]
    for k, (_, _, rec, out) in enumerate(places):
        rec, out = np.asarray(rec, float), np.asarray(out, float)
        pace = (out[-1] - out[0]) / (rec[-1] - rec[0])                      # file seconds to a recording second
        beat = float(np.diff(rec).mean())
        here = []
        for j in range(len(rec)):
            if not len(times):
                break
            hit = float(times[np.argmin(np.abs(times - rec[j]))])
            if abs(hit - rec[j]) > NEAR * beat:
                continue
            at = _found(ours, theirs, hit, out[j] + (hit - rec[j]) * pace)
            if at is not None:
                here.append((4 * k + j, hit, at, float(out[j]), pace, float(np.diff(out).mean())))
        bars.append(here)
    offs = [at - line for here in bars for _, _, at, line, _, _ in here]
    offset = float(np.median(offs)) if offs else 0.0
    off, unknown, worst, judged = [], [], 0.0, 0
    for k, (number, song_bar, _, _) in enumerate(places):
        here = bars[k]
        if len(here) < STRUCK:
            unknown.append({"bar": number, "song_bar": song_bar + 1, "hits": len(here)})
            continue
        judged += 1
        near = [row for other in bars[max(k - 1, 0):k + 2] for row in other]
        slope, start = np.polyfit([n for n, *_ in near], [hit for _, hit, *_ in near], 1)
        over, beat = 0.0, here[0][5]
        for n, hit, at, line, pace, _ in here:
            played = abs(hit - (start + slope * n)) * pace
            over = max(over, abs(at - line - offset) - played)
        worst = max(worst, over)
        if over > OVER * beat:
            off.append({"bar": number, "song_bar": song_bar + 1, "ms": round(1000 * over, 1)})
    verdict = "fault" if off else "ok" if judged else "not known"
    return {"verdict": verdict, "off": off, "unknown": unknown, "worst_ms": round(1000 * worst, 1), "judged": judged}
