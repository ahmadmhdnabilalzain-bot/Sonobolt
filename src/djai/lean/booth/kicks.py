"""Two decks' kicks against each other (DJAI-574): which hits are one hit heard twice, which are hits of their own, and what
to do about the gap. Used by the rehearsal and by the findings of a whole mix.

A kick is read from the low band of one deck's drums against that deck's own level, on the beat or off it; both decks are
read the same way, so what the method adds to a place cancels in the gap between them.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfiltfilt

PAIR_MS = 70.0              # nearer than this is heard as one hit, as ``check``'s flam reading has it
KICK_HZ, KICK_UNDER_DB, KICK_RISE_DB = 180.0, 25.0, 6.0        # a kick: the low band climbs this much, this near its loud ones
MIN_KICKS = 4
TOGETHER_MS = 5.0           # a median gap under this needs no nudge
DRIFT_MS, SCATTER_MS = 15.0, 10.0      # over these the gap is not one gap, and one nudge does not cure it


def times(drums: np.ndarray, rate: int) -> np.ndarray:
    """Frames of the kicks of one mono drum part."""
    if np.abs(drums).max(initial=0.0) < 1e-4:
        return np.zeros(0, int)
    low = sosfiltfilt(butter(4, KICK_HZ, "low", fs=rate, output="sos"), np.asarray(drums, np.float64))
    hop, win = max(int(0.002 * rate), 1), int(0.012 * rate)
    total = np.concatenate(([0.0], np.cumsum(low ** 2)))
    at = np.arange(0, max(len(low) - win, 0), hop)
    level = np.sqrt((total[at + win] - total[at]) / win)
    db = 20 * np.log10(level + 1e-7)
    if not len(db):
        return np.zeros(0, int)
    loud = np.percentile(db, 98)
    back = 15                                                       # 30 ms
    rise = np.zeros(len(db))
    rise[back:] = db[back:] - db[:-back]
    out, last = [], -10 ** 9
    for i in np.flatnonzero((rise >= KICK_RISE_DB) & (db > loud - KICK_UNDER_DB)):
        if i - last > 50:                                           # 100 ms since the kick before was still rising
            a, b = max(i - back, 0), min(i + 20, len(level) - 1)
            steep = a + int(np.argmax(np.diff(level[a:b + 1])))      # where it climbs fastest
            out.append(int(at[steep] + win // 2))
        last = i
    return np.asarray(out, int)


def pairs(one: np.ndarray, two: np.ndarray, rate: int) -> tuple[list[tuple[int, float]], np.ndarray, np.ndarray]:
    """``(pairs, own of one, own of two)``: a pair is ``(frame of the first deck's kick, ms the second's is later)``, each
    kick the other's nearest and under ``PAIR_MS`` away."""
    found, used = [], set()
    for k in one:
        if not len(two):
            break
        j = int(np.argmin(np.abs(two - k)))
        if abs(two[j] - k) < PAIR_MS / 1000 * rate and int(np.argmin(np.abs(one - two[j]))) == int(np.flatnonzero(one == k)[0]):
            found.append((int(k), 1000 * float(two[j] - k) / rate))
            used.add(j)
    paired = {k for k, _ in found}
    return found, np.array([k for k in one if k not in paired], int), np.array([k for i, k in enumerate(two) if i not in used], int)


def own_words(hit: int, other: np.ndarray, sixteenth: float, name: str, against: str) -> str:
    """"b has a hit of its own 2 sixteenths before a's"."""
    if not len(other):
        return f"{name} has a hit of its own"
    d = float(hit - other[np.argmin(np.abs(other - hit))])
    n = max(int(round(abs(d) / sixteenth)), 1)
    return f"{name} has a hit of its own {n} sixteenth{'s' * (n > 1)} {'before' if d < 0 else 'after'} {against}'s"


def summary(found: list[float], names: tuple[str, str], nudge_now: float = 0.0) -> str:
    """Median, worst and drift of the gaps of the pairs, and what to do. ``found``: ms in the order of the pairs."""
    first, second = names
    if len(found) < MIN_KICKS:
        return f"only {len(found)} kicks of {first} and {second} fall together: nothing to measure a gap from"
    values = np.asarray(found)
    quarter = max(len(values) // 4, 1)
    median = float(np.median(values))
    drift = float(np.median(values[-quarter:]) - np.median(values[:quarter]))
    scatter = float(np.median(np.abs(values - median)))
    if abs(drift) > DRIFT_MS:
        act = "the grid drifts, fix it (one nudge cannot)"
    elif scatter > SCATTER_MS:
        act = "the gap jumps about, no nudge cures it"
    elif abs(median) < TOGETHER_MS:
        act = "they sit together, no nudge needed"
    else:
        act = f"nudge {second} by {-median:+.0f} ms (nudge_ms {nudge_now - median:+.0f})"
    return (f"{second} against {first}, + is later: median {median:+.0f} ms, worst {values[np.argmax(np.abs(values))]:+.0f} ms, "
            f"drift {drift:+.0f} ms, {len(values)} pairs -> {act}")
