"""Put a re-rendered join back into a finished mix without touching anything else.

The re-render (two songs, one join) and the mix play the same decks, so away from the join they agree up to a
time offset and a gain (the master's peak trim differs). The splice goes where they agree: the latest point
before the change and the earliest after it at which the aligned re-render nulls the mix to ``MATCH_DB`` over
``CHECK_S``, each found by cross-correlation. Between those points the re-render plays; at each one a short
linear crossfade (the two sides are the same aligned sound there, so equal power would bump the level).
Everything before the first point and after the second is the mix's own samples, copied, and ``splice`` refuses
to return anything else. If the re-render ends at a different time than the mix (a longer or shorter join),
everything after moves by that many samples, and ``shift_s`` says how far.

Level: the re-render is gained to the mix, and a gain over 1 can lift its peaks over the mix's -3 dBFS ceiling.
``peak_ride`` then dips the re-rendered part around each such peak only, ramping over ``RIDE_S``; nothing else
of the mix is touched.
"""
from __future__ import annotations

import numpy as np

MATCH_DB = -20.0     # residual of mix minus aligned re-render, re the mix, that counts as "the same sound"
CHECK_S = 1.0        # ... held over this long at the splice point
XFADE_S = 0.02       # linear crossfade at each splice point
CEILING_DBFS = -3.0  # the mix's peak ceiling (DJAI-068); sample peak
RIDE_S = 0.05        # a peak dip ramps in and out over about this long
STEP_S = 0.25        # search step
REACH_S = 60.0       # how far from the change a splice point is looked for (a tempo ride can run 16 bars past it)
LAG_S = 0.3          # cross-correlation search around the expected offset


def _mono(x) -> np.ndarray:
    x = np.asarray(x, np.float64)
    return x.mean(axis=1) if x.ndim == 2 else x


def best_lag(orig, alt, at: int, guess: int, n: int, reach: int) -> int:
    """Offset ``lag`` so that ``alt[at + lag:][:n]`` lines up with ``orig[at:][:n]``, searched ``guess +- reach``."""
    o = _mono(orig[at:at + n])
    lo, hi = max(0, at + guess - reach), at + guess + reach + n
    a = _mono(alt[lo:min(len(alt), hi)])
    if len(o) < n or len(a) < n:
        return guess
    from scipy.signal import correlate    # deferred: only splicing needs it
    c = correlate(a, o, mode="valid", method="fft")
    return int(lo + int(np.argmax(c)) - at)


def match_db(orig, alt, at: int, lag: int, n: int) -> tuple[float, float]:
    """(residual dB re the mix, least-squares gain) of ``alt`` at ``lag`` against ``orig`` over ``[at, at + n)``."""
    if at < 0 or at + n > len(orig) or at + lag < 0 or at + lag + n > len(alt):
        return 0.0, 1.0
    o, a = np.asarray(orig[at:at + n], np.float64), np.asarray(alt[at + lag:at + lag + n], np.float64)
    g = float((o * a).sum() / ((a * a).sum() + 1e-12))
    return float(10 * np.log10(((o - g * a) ** 2).sum() / ((o * o).sum() + 1e-12) + 1e-12)), g


def find_point(orig, alt, rate: int, start: int, guess: int, direction: int) -> dict | None:
    """The first point from ``start`` (moving -1 back, +1 forward) where the aligned re-render matches the mix over
    ``CHECK_S`` on the far side of the change. None when there is none within ``REACH_S``."""
    n, step, reach = int(CHECK_S * rate), int(STEP_S * rate), int(LAG_S * rate)
    for k in range(int(REACH_S / STEP_S)):
        p = start + direction * k * step
        at = p - n if direction < 0 else p          # the check window lies outside the change
        if at < 0 or at + n > len(orig):
            return None
        lag = best_lag(orig, alt, at, guess, n, reach)    # around the timeline's offset: inside a tempo ride it drifts
        r, g = match_db(orig, alt, at, lag, n)
        if r <= MATCH_DB:
            return {"at": p, "lag": lag, "residual_db": round(r, 1), "gain": g}
    return None


def peak_ride(x: np.ndarray, rate: int) -> np.ndarray:
    """Per-sample gain that holds ``x`` (frames, or frames x channels) at or under ``CEILING_DBFS``: 1 where it already
    is, a smooth dip around each peak over it. The dip is a moving average of a wider moving minimum of the needed gain,
    so it never rises above what any sample needs."""
    from scipy.ndimage import minimum_filter1d, uniform_filter1d     # deferred: only splicing needs it
    peak = np.abs(x).max(axis=1) if x.ndim == 2 else np.abs(x)
    need = np.minimum(1.0, 10 ** (CEILING_DBFS / 20) / np.maximum(peak, 1e-12))
    if need.min() >= 1.0:
        return need
    w = max(1, int(RIDE_S * rate)) | 1
    return np.minimum(need, uniform_filter1d(minimum_filter1d(need, 2 * w + 1, mode="nearest"), w, mode="nearest"))


def splice(orig: np.ndarray, alt: np.ndarray, s_in: int, s_out: int, lag_in: int, lag_out: int,
           gain: float, rate: int) -> tuple[np.ndarray, float]:
    """(``orig[:s_in]`` + the re-render from ``s_in + lag_in`` to ``s_out + lag_out`` + ``orig[s_out:]``, deepest peak
    dip in dB). The re-render is gained by ``gain``, held under the ceiling by ``peak_ride`` and crossfaded linearly
    into the mix at both ends. Raises when the result would differ from the mix outside the window."""
    xf = max(1, int(XFADE_S * rate))
    mid = gain * np.asarray(alt[s_in + lag_in:s_out + lag_out], np.float64)
    if len(mid) < 2 * xf:
        raise ValueError("splice window shorter than its crossfades")
    ride = peak_ride(mid, rate)
    mid *= ride[:, None] if mid.ndim == 2 else ride
    up = (np.arange(xf) + 0.5) / xf
    up = up[:, None] if mid.ndim == 2 else up
    mid[:xf] = (1 - up) * np.asarray(orig[s_in:s_in + xf], np.float64) + up * mid[:xf]
    mid[-xf:] = (1 - up) * mid[-xf:] + up * np.asarray(orig[s_out - xf:s_out], np.float64)
    o = np.asarray(orig)
    out = np.concatenate([o[:s_in], mid.astype(o.dtype), o[s_out:]])
    if not (np.array_equal(out[:s_in], o[:s_in]) and np.array_equal(out[len(out) - (len(o) - s_out):], o[s_out:])):
        raise RuntimeError("splice changed the mix outside the repaired window")
    return out, round(float(20 * np.log10(ride.min())), 2)


def plan_splice(orig, alt, rate: int, change: tuple[float, float], guess_in: float, guess_out: float) -> dict | None:
    """Splice points around ``change`` (mix seconds) for a re-render whose offset to the mix is about ``guess_in``
    seconds before the join and ``guess_out`` after. None: the re-render never matches the mix on one side."""
    a = find_point(orig, alt, rate, int(change[0] * rate), int(round(guess_in * rate)), -1)
    b = find_point(orig, alt, rate, int(change[1] * rate), int(round(guess_out * rate)), +1)
    if not a or not b or b["at"] - a["at"] < int(2 * XFADE_S * rate):
        return None
    gdb = 20 * np.log10(max(1e-9, b["gain"]) / max(1e-9, a["gain"]))
    return {"in_s": a["at"] / rate, "out_s": b["at"] / rate, "lag_in": a["lag"], "lag_out": b["lag"],
            "gain": 0.5 * (a["gain"] + b["gain"]), "gain_spread_db": round(float(gdb), 2),
            "residual_in_db": a["residual_db"], "residual_out_db": b["residual_db"],
            "shift_s": round((b["lag"] - a["lag"]) / rate, 4)}
