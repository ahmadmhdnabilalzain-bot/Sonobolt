"""Sections where the music sits half a beat or more beside the bar lines (DJAI-538).

``bar_check`` reads each bar against the song's own pattern within the beat, so a whole section moved by half a beat or by
whole beats can pass. Here the whole song is solved at once: every bar gets a shift of 0-7 eighths, scored by how well
its low hits, its high hits (claps, snare, hand drums) and its changes of harmony fit the song's own patterns under that
shift, plus a tracker's downbeat; every change of shift costs, less where nearly nothing is played. The patterns are
learned again from the bars as shifted, so a move that lasts to the end is one change. Shifts are counted from the one
most bars hold. A shifted stretch is named only where two readings each prefer it. Not wired into the check: see the
trap results in ``docs/LEAN-PIPELINE.md``.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfiltfilt

from .bar_check import HIGH_HZ, LOW_HZ
from .one_tempo import attacks, beat_harmony

EIGHTHS = 8                  # places in a bar of four beats
FAMILIES = ("low", "high", "harmony")
QUIET = 0.5                  # a bar holding less than this share of a usual bar's attacks says nothing
CHANGE, QUIET_CHANGE = 1.0, 1 / 3     # the cost of a change of shift, in correlation units; this share of it in silence
TRACKER_WEIGHT = 0.5
ROUNDS = 4
SUPPORTERS, MARGIN, HEARD_BARS = 2, 0.1, 2


def places(times: np.ndarray, strengths: np.ndarray, beat0: float, beat: float, bars: int) -> np.ndarray:
    """``(bars, EIGHTHS)``: the attack strength of each bar at each eighth, counted from its bar line."""
    u = (np.asarray(times, float) - beat0) / beat * 2
    at = np.floor(u + 0.5).astype(int)
    out = np.zeros((bars, EIGHTHS))
    ok = (at >= 0) & (at < bars * EIGHTHS)
    np.add.at(out, (at[ok] // EIGHTHS, at[ok] % EIGHTHS), np.asarray(strengths, float)[ok])
    return out


def _unit(x: np.ndarray) -> np.ndarray:
    x = x - x.mean()
    return x / (np.linalg.norm(x) + 1e-12)


def readers(parts: dict[str, np.ndarray], rate: int, beat0: float, beat: float, bars: int) -> dict[str, np.ndarray]:
    """``places`` of the low hits and the high hits of the beat part (``beat_bass``, else drums) and of the changes of
    harmony in bass and other. ``parts``: stereo, at ``rate``; ``beat0`` and ``beat`` in seconds."""
    hits = parts["beat_bass"] if "beat_bass" in parts else parts["drums"]
    out = {}
    for name, sos in (("low", butter(4, LOW_HZ, "low", fs=rate, output="sos")),
                      ("high", butter(4, HIGH_HZ, "bandpass", fs=rate, output="sos"))):
        times, strengths = attacks(sosfiltfilt(sos, hits, axis=0).astype(np.float32), rate)
        out[name] = places(times, strengths, beat0, beat, bars)
    eighth, silent = beat / 2, np.zeros_like(hits)
    tonal = {n: parts.get(n, silent) for n in ("bass", "other", "drums")} | {"vocals": silent}
    chroma = beat_harmony(tonal, rate, beat0 * rate, eighth * rate)[0]
    unit = chroma / (np.linalg.norm(chroma, axis=1, keepdims=True) + 1e-9)
    change = np.r_[0.0, 1.0 - np.sum(unit[1:] * unit[:-1], axis=1)]
    out["harmony"] = places(beat0 + eighth * np.arange(len(change)), change, beat0, beat, bars)
    return out


def _unit(x: np.ndarray) -> np.ndarray:
    x = x - x.mean(axis=-1, keepdims=True)
    return x / (np.linalg.norm(x, axis=-1, keepdims=True) + 1e-12)


def _scores(rows: np.ndarray, heard: np.ndarray, state: np.ndarray) -> np.ndarray:
    """``(bars, shifts)``: each bar's fit to the song's pattern under each shift; the pattern is the median of the heard
    bars as ``state`` aligns them."""
    out = np.zeros((len(rows), EIGHTHS))
    if heard.sum() < 2 * EIGHTHS:
        return out
    aligned = np.stack([np.roll(r, -k) for r, k in zip(rows, state)])
    usual = _unit(np.median(aligned[heard], axis=0))
    out = _unit(rows) @ np.stack([np.roll(usual, k) for k in range(EIGHTHS)]).T
    out[~heard] = 0.0
    return out


def _path(total: np.ndarray, cost: np.ndarray) -> np.ndarray:
    """The shift of every bar with the highest sum of ``total`` less the ``cost`` of each change."""
    best, back = total[0].copy(), np.zeros(total.shape, int)
    for i in range(1, len(total)):
        top = int(np.argmax(best))
        stay = best >= best[top] - cost[i]
        back[i] = np.where(stay, np.arange(EIGHTHS), top)
        best = np.where(stay, best, best[top] - cost[i]) + total[i]
    state = np.zeros(len(total), int)
    state[-1] = int(np.argmax(best))
    for i in range(len(total) - 1, 0, -1):
        state[i - 1] = back[i, state[i]]
    return state


def slips(readings: dict[str, np.ndarray], downbeats: np.ndarray, beat0: float, beat: float,
          bars: int) -> list[tuple[int, int, int]]:
    """``[(first bar, last bar, eighths late)]``, bars counted from 1. ``readings``: ``readers`` of the song."""
    heard = {}
    for name in FAMILIES:
        energy = readings[name].sum(axis=1)
        usual = np.median(energy[energy > 0]) if (energy > 0).any() else 0.0
        heard[name] = energy > QUIET * usual
    track = np.zeros((bars, EIGHTHS))
    for at in np.round((np.asarray(downbeats, float) - beat0) / beat * 2).astype(int):
        if 0 <= at < bars * EIGHTHS:
            track[at // EIGHTHS, at % EIGHTHS] = 1.0
    silent = ~np.any([heard[n] for n in FAMILIES], axis=0)
    cost = np.where(silent | np.r_[True, silent[:-1]], CHANGE * QUIET_CHANGE, CHANGE)
    state, usual_shift = np.zeros(bars, int), 0
    for _ in range(ROUNDS):
        score = {n: _scores(readings[n], heard[n], state) for n in FAMILIES}
        state = _path(sum(score.values()) + TRACKER_WEIGHT * track, cost)
        usual_shift = int(np.bincount(state, minlength=EIGHTHS).argmax())
        state = (state - usual_shift) % EIGHTHS
    edges = [0, *(np.flatnonzero(np.diff(state)) + 1).tolist(), bars]
    out = []
    for a, b in zip(edges, edges[1:]):
        k = int(state[a])
        if not k:
            continue
        there, here = (k + usual_shift) % EIGHTHS, usual_shift
        support = 0
        for name in FAMILIES:
            part = score[name][a:b][heard[name][a:b]]
            support += len(part) >= HEARD_BARS and float((part[:, there] - part[:, here]).mean()) > MARGIN
        downs = track[a:b]
        support += downs.sum() >= (b - a) / 2 and downs[:, there].sum() > 0.7 * downs.sum()
        if support >= SUPPORTERS:
            out.append((a + 1, b, k))
    return out
