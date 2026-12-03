"""Attack-rise beat placement (BUILD-LIST item 1; sources 360 F12, 349 G1, 358 9, 347 8.5).

A beat from a frame-based tracker sits within a frame (about 20 ms) of the drum hit, and the existing drum snap
uses the *peak* of a spectral-flux envelope, which lags the physical attack by a few ms and depends on the sound.
This module places each beat at the point where the signal energy first rises to ``frac`` (default 10 %) of the
way from the pre-hit trough to the peak, searching only within ``search_ms`` (default 15 ms) of the grid beat.

Method (own implementation of the idea):

1. squared mono signal (optionally band-passed), smoothed zero-phase (a one-pole filter run forward then
   backward, ``tau_ms``);
2. per beat: candidate local maxima in ``[beat - search, beat + search + peak_ms]`` above half the window maximum;
   the one closest to the beat is the hit (so a louder off-beat clap far from the beat is never chosen);
3. trough = minimum over the ``rise_ms`` before the peak; the attack time is the interpolated last crossing of
   ``trough + frac * (peak - trough)`` before the peak. An attack more than ``search_ms`` from the beat is refused.

``place_on_attack`` applies the result and keeps it only if it is no worse than the grid it started from, measured
on beats the shift was *not* fitted on (static grids) or by beat-to-beat jitter (per-beat placement).

Limits: this is a signal-level estimate of where energy starts, not a perceptual or "correct" beat. The smoothing
makes the 10 % crossing a little early (up to about ``1.6 * tau_ms`` for a perfect step; measured on the synthetic
kicks in ``tests/test_analysis_attack.py``). Nothing here has been measured on real songs (BUILD-LIST: proposed).
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, lfilter, sosfiltfilt

SEARCH_MS = 15.0       # a beat may move this far (the item's +-15 ms)
PEAK_MS = 40.0         # the energy peak may lie this far after the search window (a slow ramp)
RISE_MS = 80.0         # look back this far from the peak for the trough
TAU_MS = 1.0           # zero-phase smoothing time constant
FRAC = 0.10
MIN_BEATS = 8          # fewer valid beats: refused
MIN_VALID_FRAC = 0.5   # fewer than half the beats with a usable attack: refused
HELDOUT_TOL_S = 0.0005  # held-out median error may rise by this much (measurement noise) and still count as "no worse"
MIN_LEVEL = 1e-3       # a beat window whose peak is below this fraction of the loudest energy has no hit


def _mono(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, np.float64)
    return x.mean(axis=1) if x.ndim == 2 else x


def energy_envelope(x: np.ndarray, rate: int, *, band: tuple[float, float] | None = None,
                    tau_ms: float = TAU_MS) -> np.ndarray:
    """Squared signal smoothed zero-phase (forward then backward one-pole, time constant ``tau_ms``)."""
    y = _mono(x)
    if band is not None:
        lo, hi = band
        hi = min(hi, 0.45 * rate)
        sos = butter(4, [lo, hi], btype="band", fs=rate, output="sos")
        y = sosfiltfilt(sos, y)
    e = y * y
    a = 1.0 - np.exp(-1.0 / max(tau_ms * 1e-3 * rate, 1e-3))
    f = lfilter([a], [1.0, a - 1.0], e)
    return lfilter([a], [1.0, a - 1.0], f[::-1])[::-1]


def _attack_in_window(env: np.ndarray, centre: int, search: int, peak: int, rise: int, frac: float) -> float | None:
    """Attack position (fractional sample) for the hit nearest ``centre``, or None."""
    lo, hi = max(1, centre - search), min(len(env) - 2, centre + search + peak)
    if hi - lo < 4:
        return None
    w = env[lo:hi + 1]
    top = float(w.max())
    if top <= 0:
        return None
    inner = w[1:-1]
    is_max = (inner >= w[:-2]) & (inner > w[2:]) & (inner >= 0.5 * top)
    cand = np.flatnonzero(is_max) + 1 + lo
    if not len(cand):
        return None
    p = int(cand[np.argmin(np.abs(cand - centre))])
    tr = float(env[max(0, p - rise):p + 1].min())
    thr = tr + frac * (float(env[p]) - tr)
    below = np.flatnonzero(env[max(0, p - rise):p + 1] < thr)
    if not len(below):
        return None
    j = int(below[-1]) + max(0, p - rise)
    if j >= p:
        return float(p)
    d = env[j + 1] - env[j]
    return j + (float((thr - env[j]) / d) if d > 0 else 0.0)


def attack_times(x: np.ndarray, rate: int, beats: np.ndarray, *, search_ms: float = SEARCH_MS,
                 frac: float = FRAC, band: tuple[float, float] | None = None,
                 tau_ms: float = TAU_MS) -> np.ndarray:
    """Attack time (s) of the hit nearest each beat; NaN where there is no hit or it is further than ``search_ms``."""
    beats = np.asarray(beats, float)
    env = energy_envelope(x, rate, band=band, tau_ms=tau_ms)
    gmax = float(env.max()) if len(env) else 0.0
    out = np.full(len(beats), np.nan)
    if gmax <= 0:
        return out
    search, peak, rise = (int(round(v * 1e-3 * rate)) for v in (search_ms, PEAK_MS, RISE_MS))
    for i, b in enumerate(beats):
        c = int(round(b * rate))
        if c < 0 or c >= len(env):
            continue
        lo, hi = max(0, c - search), min(len(env), c + search + peak + 1)
        if env[lo:hi].max() < MIN_LEVEL * gmax:
            continue
        a = _attack_in_window(env, c, search, peak, rise, frac)
        if a is None:
            continue
        t = a / rate
        if abs(t - b) <= search_ms * 1e-3:
            out[i] = t
    return out


def _iqr_ms(d: np.ndarray) -> float:
    q1, q3 = np.percentile(d, [25, 75])
    return float((q3 - q1) * 1000)


def attack_offset(x: np.ndarray, rate: int, beats: np.ndarray, *, frac: float = FRAC,
                  search_ms: float = SEARCH_MS, band: tuple[float, float] | None = None) -> dict:
    """Median (attack time - beat time) over the beats with a usable attack, with its spread.

    ``{"offset_ms", "spread_ms" (IQR), "n_beats", "n_valid", "usable", "reason"}``. ``usable`` is False (and
    ``offset_ms`` None) with fewer than ``MIN_BEATS`` valid beats or fewer than half of all beats valid."""
    beats = np.asarray(beats, float)
    t = attack_times(x, rate, beats, search_ms=search_ms, frac=frac, band=band)
    d = (t - beats)[~np.isnan(t)]
    info = {"offset_ms": None, "spread_ms": None, "n_beats": int(len(beats)), "n_valid": int(len(d)),
            "usable": False, "reason": None, "frac": frac, "search_ms": search_ms}
    if len(d) < MIN_BEATS:
        info["reason"] = f"fewer than {MIN_BEATS} beats with a usable attack ({len(d)})"
        return info
    if len(d) < MIN_VALID_FRAC * len(beats):
        info["reason"] = f"only {len(d)} of {len(beats)} beats have a usable attack"
        return info
    info.update(offset_ms=round(float(np.median(d)) * 1000, 3), spread_ms=round(_iqr_ms(d), 3), usable=True,
                reason="ok")
    return info


def _jitter_ms(beats: np.ndarray) -> float:
    """Beat-to-beat jitter: robust sigma of the second differences, divided by sqrt(6) (the variance of a second
    difference of white jitter is 6 sigma^2). Zero for a perfectly regular grid."""
    if len(beats) < 4:
        return 0.0
    s = np.diff(beats, 2)
    return float(1.4826 * np.median(np.abs(s - np.median(s))) / np.sqrt(6) * 1000)


def place_on_attack(x: np.ndarray, rate: int, beats: np.ndarray, *, mode: str = "shift", frac: float = FRAC,
                    search_ms: float = SEARCH_MS, band: tuple[float, float] | None = None
                    ) -> tuple[np.ndarray, dict]:
    """Move ``beats`` onto the 10 % attack rise. Returns ``(beats, info)``; ``beats`` is the input unchanged
    when the estimate is refused or not better, and ``info["accepted"]`` says which.

    ``mode="shift"`` (static grids): every beat moves by the median offset, so the grid stays regular. It is
    accepted if the median |attack - beat| on the *odd* beats, with the shift fitted on the *even* beats, is no
    larger than before the shift (and vice versa; both halves must pass).
    ``mode="per_beat"`` (dynamic grids): each beat with a usable attack moves onto it; accepted if the beat-to-beat
    jitter of the result is no worse than the original's."""
    beats = np.asarray(beats, float)
    t = attack_times(x, rate, beats, search_ms=search_ms, frac=frac, band=band)
    d = t - beats
    ok = ~np.isnan(d)
    info = attack_offset(x, rate, beats, frac=frac, search_ms=search_ms, band=band)
    info.update(mode=mode, accepted=False, method=f"{frac:.0%} attack rise, +-{search_ms:g} ms")
    if not info["usable"]:
        return beats, info
    if mode == "shift":
        idx = np.arange(len(beats))
        worst, before_ms, after_ms = 0.0, [], []
        for fit_par in (0, 1):
            fit, held = ok & (idx % 2 == fit_par), ok & (idx % 2 != fit_par)
            if fit.sum() < 3 or held.sum() < 3:
                info["reason"] = "too few valid beats to hold half out"
                return beats, info
            m = float(np.median(d[fit]))
            before = float(np.median(np.abs(d[held])))
            after = float(np.median(np.abs(d[held] - m)))
            worst = max(worst, after - before)
            before_ms.append(round(before * 1000, 3))
            after_ms.append(round(after * 1000, 3))
        info.update(heldout_before_ms=before_ms, heldout_after_ms=after_ms)
        if worst > HELDOUT_TOL_S:
            info["reason"] = "held-out spread got worse; grid kept"
            return beats, info
        info.update(accepted=True)
        return beats + info["offset_ms"] / 1000.0, info
    if mode == "per_beat":
        new = np.where(ok, t, beats)
        before, after = _jitter_ms(beats), _jitter_ms(new)
        info.update(jitter_before_ms=round(before, 3), jitter_after_ms=round(after, 3))
        if after > before + 1e-9:
            info["reason"] = "beat-to-beat jitter got worse; grid kept"
            return beats, info
        info.update(accepted=True)
        return new, info
    raise ValueError(f"mode must be 'shift' or 'per_beat', not {mode!r}")
