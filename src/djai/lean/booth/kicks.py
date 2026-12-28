"""Two decks' kicks against each other (DJAI-574): which hits are one hit heard twice, which are hits of their own, and what
to do about the gap. Used by the rehearsal and by the findings of a whole mix.

There is one reader, ``read``, for the flam check, the rehearsal, the nudge and the ride. A kick is a climb of the low band of
one deck's drums, on the beat or off it, and it counts only when it is both
- a real kick of that song: its level is within ``REAL_UNDER_DB`` of the song's own strong kicks, read on its whole drum part
  (not on the bars at hand, where a stretch without drums would make leakage of the other parts look like kicks), and
- audible in the mix: within ``AUDIBLE_UNDER_DB`` of the mix's loud low band.
A kick's time is where its climb passes ``ONSET_SHARE`` of the way from the floor to the peak (``_onset``). On drum
loops with known times made from recorded and synthesized kicks of seven kinds, with hats, snare, bass and noise, also
low-passed and slowed, the median error was 0.5 ms, 90 % within 4.4 ms, and no two kinds more than 1.8 ms apart (on
kinds and settings not used to choose the constants: 0.3, 4.3, 2.6). Real separated drums have no known times: there
it is only compared with another reader. Both decks are read the same way, so what the method adds to a place cancels in
the gap between them. Levels are of 12 ms
of the band under ``KICK_HZ``. The two limits are choices: real kicks far softer than a song's strong ones are left out.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfiltfilt

PAIR_MS = 70.0              # nearer than this is heard as one hit, as ``check``'s flam reading has it
KICK_HZ, KICK_UNDER_DB, KICK_RISE_DB = 180.0, 25.0, 6.0        # a kick: the low band climbs this much, this near its loud ones
REAL_UNDER_DB, AUDIBLE_UNDER_DB = 25.0, 35.0
ONSET_HZ, ONSET_SMOOTH_S = 500.0, 0.003   # where a kick starts is read below this, rectified and smoothed this long
ONSET_SHARE = 0.10          # ... where its climb passes this share of the way from the floor before it to its peak
ONSET_REACH_S, ONSET_HOLD_S = 0.045, 0.006      # searched this far around the climb; a dip this long ends the climb
MIN_KICKS = 4
SURE_MS = 5.0               # a gap is not surer than this: 90 % of single kicks of known time are read within it
TOGETHER_MS = 5.0           # a median gap under this needs no nudge
DRIFT_MS, SCATTER_MS = 15.0, 10.0      # over these the gap is not one gap, and one nudge does not cure it


def _low_db(x: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
    """``(start frame, dB)`` of every 12 ms of the low band, 2 ms apart."""
    hop, win = max(int(0.002 * rate), 1), int(0.012 * rate)
    if len(x) <= win:
        return np.zeros(0, int), np.zeros(0)
    low = sosfiltfilt(butter(4, KICK_HZ, "low", fs=rate, output="sos"), np.asarray(x, np.float64))
    total = np.concatenate(([0.0], np.cumsum(low ** 2)))
    at = np.arange(0, len(low) - win, hop)
    return at, 20 * np.log10(np.sqrt(np.maximum(total[at + win] - total[at], 0.0) / win) + 1e-7)


def low_loud(x: np.ndarray, rate: int) -> float:
    """How loud the low band is where it is loud (99th percentile, dB): of a song's whole drum part that is its strong
    kicks; of the mix, what a kick has to be heard over."""
    db = _low_db(x, rate)[1]
    return float(np.percentile(db, 99)) if len(db) else -140.0


def least(strong_db: float | None, mix_db: float | None) -> float:
    """The level a hit needs to count: real for a song whose strong kicks are at ``strong_db``, audible in a mix whose low
    band is at ``mix_db``. Either may be unknown."""
    return max(-140.0 if strong_db is None else strong_db - REAL_UNDER_DB,
               -140.0 if mix_db is None else mix_db - AUDIBLE_UNDER_DB)


def _envelope(x: np.ndarray, rate: int) -> np.ndarray:
    low = np.abs(sosfiltfilt(butter(4, ONSET_HZ, "low", fs=rate, output="sos"), np.asarray(x, np.float64)))
    n = max(int(ONSET_SMOOTH_S * rate), 1)
    return np.convolve(low, np.ones(n) / n, "same")


def _onset(envelope: np.ndarray, near: int, rate: int) -> int:
    """The frame where the climb to the kick around ``near`` starts: back from its peak to the last stretch that lies
    under ``ONSET_SHARE`` of the way up from the quietest point before it (so a tail still ringing does not move it)."""
    reach = int(ONSET_REACH_S * rate)
    a, b = max(near - reach, 0), min(near + reach, len(envelope))
    w = envelope[a:b]
    if len(w) < 2:
        return near
    peak = int(np.argmax(w))
    floor = float(w[:peak + 1].min())
    under = w[:peak + 1] < floor + ONSET_SHARE * (float(w[peak]) - floor)
    hold, run = int(ONSET_HOLD_S * rate), 0
    for i in range(peak, -1, -1):
        run = run + 1 if under[i] else 0
        if run >= hold:
            return a + i + hold
    last = np.flatnonzero(under)                        # a dip shorter than the hold: the last one
    return a + (int(last[-1]) + 1 if len(last) else 0)


def read(drums: np.ndarray, rate: int, need_db: float = -140.0) -> tuple[np.ndarray, np.ndarray]:
    """``(frames, dB)`` of the kicks of one mono drum part that reach ``need_db`` (see ``least``)."""
    none = np.zeros(0, int), np.zeros(0)
    if np.abs(drums).max(initial=0.0) < 1e-4:
        return none
    at, db = _low_db(drums, rate)
    if not len(db):
        return none
    win = int(0.012 * rate)
    level = 10 ** (db / 20)
    loud = np.percentile(db, 98)
    back = 15                                                       # 30 ms
    rise = np.zeros(len(db))
    rise[back:] = db[back:] - db[:-back]
    envelope = _envelope(drums, rate)
    out, peaks, last = [], [], -10 ** 9
    for i in np.flatnonzero((rise >= KICK_RISE_DB) & (db > loud - KICK_UNDER_DB)):
        if i - last > 50:                                           # 100 ms since the kick before was still rising
            a, b = max(i - back, 0), min(i + 20, len(level) - 1)
            steep = a + int(np.argmax(np.diff(level[a:b + 1])))      # where it climbs fastest
            peak = float(db[i:i + 30].max())
            if peak < need_db:
                continue                                             # leakage, or nobody would hear it
            out.append(_onset(envelope, int(at[steep] + win // 2), rate))
            peaks.append(peak)
        last = i
    return np.asarray(out, int), np.asarray(peaks)


def times(drums: np.ndarray, rate: int, need_db: float = -140.0) -> np.ndarray:
    """Frames of the kicks of one mono drum part that reach ``need_db``."""
    return read(drums, rate, need_db)[0]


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
            f"drift {drift:+.0f} ms, {len(values)} pairs, not surer than {SURE_MS:.0f} ms -> {act}")
