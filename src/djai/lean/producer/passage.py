"""The figures of one passage of finished stereo audio. The same code measures the released recordings the standards
draw their middle and range from (``tools/analysis/producer_releases.py``) and our renders (``standards``), so the two
cannot drift apart in definition.

- third octaves: centres 50 * 2^(k/3), edges 2^(+-1/6), the power of both channels against all the passage's power, dB
- tone slope: a straight line through the third octaves from 100 Hz to 4 kHz, dB per octave (a power spectrum's slope is
  3 dB per octave steeper, because each third is wider than the one below)
- low middle: 112 to 355 Hz (the thirds from 126 to 317 Hz) against all the power, dB: how hollow or thick
- peak over average: the largest sample over the RMS of both channels, dB
- low side: side (L-R)/2 against middle (L+R)/2 under 120 Hz, dB
- correlation of left and right, -1 to 1
- mono loss: the level of (L+R)/2 against the mean level of the two channels, dB (0: nothing lost)
- attack: for each hit the level of the 10 ms from its start less that of the 10 ms before, 30 Hz high-passed mono, dB
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfilt

CENTRES = tuple(50 * 2 ** (k / 3) for k in range(25))          # 50 Hz to 12.8 kHz
LOW_HZ = 120
HEARD_DB = -35          # a third octave this far under the whole is not judged for its loss in mono


def db(power: float) -> float:
    return float(10 * np.log10(power + 1e-12))


def spectrum(x: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
    """Frequencies and the mean square in each bin of one channel, averaged over half-overlapping windows."""
    size = 16384
    if len(x) < size:
        x = np.concatenate((x, np.zeros(size - len(x), np.float32)))
    window = np.hanning(size).astype(np.float32)
    power = np.zeros(size // 2 + 1)
    starts = range(0, len(x) - size + 1, size // 2)
    for a in starts:
        power += np.abs(np.fft.rfft(x[a:a + size] * window)) ** 2
    return np.fft.rfftfreq(size, 1 / rate), power * 2 / (len(starts) * size * float((window ** 2).sum()))


def band(hz: np.ndarray, power: np.ndarray, low: float, high: float) -> float:
    return float(power[(hz >= low) & (hz < high)].sum())


def thirds(hz: np.ndarray, power: np.ndarray, whole: float) -> list[float]:
    return [round(db(band(hz, power, c * 2 ** (-1 / 6), c * 2 ** (1 / 6)) / whole), 1) for c in CENTRES]


def slope(third_db: list[float]) -> float:
    at = [(np.log2(c), v) for c, v in zip(CENTRES, third_db) if 99 <= c <= 4100]
    return round(float(np.polyfit(*zip(*at), 1)[0]), 2)


def figures(x: np.ndarray, rate: int) -> dict:
    """The figures of ``(frames, 2)``; None for silence."""
    left, right = x[:, 0].astype(np.float32), x[:, 1].astype(np.float32)
    ll, rr = float(np.mean(np.square(left, dtype=np.float64))), float(np.mean(np.square(right, dtype=np.float64)))
    square = (ll + rr) / 2
    if square <= 1e-10:
        return None
    hz, pl = spectrum(left, rate)
    pr = spectrum(right, rate)[1]
    mid, side = (left + right) / 2, (left - right) / 2
    pm, ps = spectrum(mid, rate)[1], spectrum(side, rate)[1]
    told = thirds(hz, (pl + pr) / 2, square)
    folded = [round(db(band(hz, pm, a, b)) - db(band(hz, pm + ps, a, b)), 1) if level > HEARD_DB else None
              for (a, b), level in zip(((c * 2 ** (-1 / 6), c * 2 ** (1 / 6)) for c in CENTRES), told)]
    return {"thirds_db": told,
            "mono_thirds_db": folded,           # per third, what is lost when left and right are added; None where it hardly sounds
            "slope_db_oct": slope(told),
            "sub_db": round(db(band(hz, (pl + pr) / 2, 10, 45) / square), 1),
            "low_mid_db": round(db(band(hz, (pl + pr) / 2, 112, 355) / square), 1),
            "peak_over_average_db": round(float(20 * np.log10(np.abs(x).max() + 1e-12)) - db(square), 2),
            "low_side_db": round(db(band(hz, ps, 20, LOW_HZ)) - db(band(hz, pm, 20, LOW_HZ)), 1),
            "correlation": round(float(np.mean(left.astype(np.float64) * right) / (np.sqrt(ll * rr) + 1e-12)), 3),
            "mono_loss_db": round(db(float(np.mean(np.square(mid, dtype=np.float64))) / square), 2)}


def _levels(x: np.ndarray, rate: int) -> np.ndarray:
    """Mean square of ``x`` (mono, high-passed at 30 Hz) in every run of 10 ms, one a millisecond."""
    mono = sosfilt(butter(2, 30, "high", fs=rate, output="sos"), (x[:, 0] + x[:, 1]) / 2)
    run = np.concatenate(([0.0], np.cumsum(np.square(mono, dtype=np.float64))))
    width = rate // 100
    at = np.arange(max((len(mono) - width) * 1000 // rate, 0)) * rate // 1000             # whole milliseconds: 44100 has no exact one
    return (run[at + width] - run[at]) / width


def hits(drums: np.ndarray, rate: int) -> list[int]:
    """Where hits start in ``(frames, 2)`` of drums: the sharpest rise in each 100 ms that climbs 6 dB or more and is not
    far under the loudest, in milliseconds."""
    level = 10 * np.log10(_levels(drums, rate) + 1e-12)
    if len(level) < 20:
        return []
    rise = level[10:] - level[:-10]                                  # the 10 ms from a place less the 10 ms before it
    good = np.flatnonzero((rise >= 6.0) & (level[10:] > level.max() - 30.0))
    found: list[int] = []
    for i in sorted(good, key=lambda i: -rise[i]):
        if all(abs(i + 10 - j) >= 100 for j in found):
            found.append(int(i) + 10)
    return sorted(found)


def attack(x: np.ndarray, at_ms: list[int], rate: int) -> float | None:
    """The middle attack of ``x`` over the hits that start at ``at_ms``; None without hits."""
    level = 10 * np.log10(_levels(x, rate) + 1e-12)
    rises = [level[i] - level[i - 10] for i in at_ms if 10 <= i < len(level)]
    return round(float(np.median(rises)), 2) if rises else None
