"""One deck through the mixer: bass knob, band split and the master ride over a handover (DJAI-055, 068)."""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfiltfilt

from .buffer import STREAM_CHUNK

CROSSOVER_HZ = 150.0
CUT_FADE_IN_S = 0.003     # tempo cut: incoming de-click
BASS_KNOB_MIN_DB = -12.0  # incoming bass knob at minimum during overlap bars 1-4 (DJAI-055)
INTRO_TARGET_DB = -5.0    # incoming intro as played (bars 1-4: bass knob down) vs the outgoing song
INTRO_BOOST_MAX_DB = 15.0 # intro fader boost cap (highs only), also capped by the outgoing peaks
RIDE_ALLOW_DB = 1.0     # an overlap may sit at most this much above the solo song
RIDE_PEAK_HEADROOM_DB = 2.0   # leave at most this much for the brickwall in overlaps


def _smooth(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def _active(v: np.ndarray, rate: int, floor_db: float = -40.0) -> float:
    if len(v) == 0:
        return 0.0
    win = int(0.05 * rate)
    m = v.mean(axis=1) if v.ndim == 2 else v
    n = len(m) // win
    if n == 0:
        return 0.0
    db = 10 * np.log10(np.mean(m[:n * win].reshape(n, win) ** 2, axis=1) + 1e-12)
    return float(np.mean(db > floor_db))


def _deck_mix(m, v, low_gain, rel, ride, vrel, trim, rate: int, mid_cut=None, ride_lo=None):
    """One deck's output (float32) from its warped mix/vocals and gain curves, in
    chunks: (y, 50 ms low-band dB, 50 ms full-band dB, mono vocal).

    Per chunk (+0.5 s context each side, so the zero-phase filters match the
    whole-array result): instruments and vocals are split at ``CROSSOVER_HZ``; the
    bass knob (``low_gain``), outgoing release (``rel``/``vrel``) and intro fader
    (``ride``; ``ride_lo`` on the instrument bass, default ``ride``) are applied; ``mid_cut`` = (a, e, depth) subtracts a 300 Hz-3 kHz
    band of the instruments over [a, e) (key rule)."""
    from scipy.signal import sosfiltfilt
    L = len(m)
    w = int(0.05 * rate)
    C = max(w, (STREAM_CHUNK // w) * w)
    P = int(0.5 * rate)
    sos_lo = butter(4, CROSSOVER_HZ, btype="low", fs=rate, output="sos")
    sos_mid = butter(2, [300.0, 3000.0], "bandpass", fs=rate, output="sos") if mid_cut else None
    y = np.empty((L, 2), np.float32)
    vv = np.empty(L, np.float32)
    low_db, full_db = [], []
    for a in range(0, L, C):
        b = min(L, a + C)
        a0, b0 = max(0, a - P), min(L, b + P)
        s = slice(a - a0, b - a0)
        vc = np.asarray(v[a0:b0], np.float64)
        inst = np.asarray(m[a0:b0], np.float64) - vc
        lo_i = sosfiltfilt(sos_lo, inst, axis=0)
        hi_i = inst - lo_i
        if mid_cut is not None:
            am, em, depth = mid_cut
            c0, c1 = max(a, am), min(b, em)
            if c1 > c0:
                mid = sosfiltfilt(sos_mid, hi_i, axis=0)
                hi_i[c0 - a0:c1 - a0] -= mid[c0 - a0:c1 - a0] * depth[c0 - am:c1 - am, None]
        lo_v = sosfiltfilt(sos_lo, vc, axis=0)
        hi_v = vc - lo_v
        g_lo = (low_gain[a:b] * rel[a:b] * (ride if ride_lo is None else ride_lo)[a:b])[:, None]
        g_hi = (rel[a:b] * ride[a:b])[:, None]
        g_v = vrel[a:b, None]
        lo_c = (lo_i[s] * g_lo + lo_v[s] * (low_gain[a:b, None] * g_v)) * trim
        yc = (lo_i[s] * g_lo + hi_i[s] * g_hi + (lo_v[s] * low_gain[a:b, None] + hi_v[s]) * g_v) * trim
        y[a:b] = yc
        vv[a:b] = ((vc[s] * g_v).mean(axis=1) * trim)
        k = (b - a) // w
        if k:
            low_db.append(10 * np.log10(np.mean(lo_c[:k * w].reshape(k, w, 2) ** 2, axis=(1, 2)) + 1e-12))
            full_db.append(10 * np.log10(np.mean(yc[:k * w].reshape(k, w, 2) ** 2, axis=(1, 2)) + 1e-12))
    cat = (lambda x: np.concatenate(x).astype(np.float32) if x else np.zeros(0, np.float32))
    return y, cat(low_db), cat(full_db), vv


def split_bands(pcm: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
    sos = butter(4, CROSSOVER_HZ, btype="low", fs=rate, output="sos")
    low = sosfiltfilt(sos, pcm.astype(np.float64), axis=0)
    return low.astype(np.float32), (pcm - low).astype(np.float32)


def overlap_ride(out: np.ndarray, a: int, b: int, ref_a: int, rate: int,
                 ceiling_dbtp: float = -3.0) -> dict:
    """Constant-energy master fader ride over one handover (DJAI-068 "play smart").

    Two songs at -3 dBTP sum louder than either; a DJ rides the faders so the
    room level stays put. Short-term RMS (400 ms) of the summed overlap is held
    to the outgoing song's solo level (the 2 bars before the overlap) + 1 dB with a
    slow (1/4 s smoothed) gain, so the true-peak limiter only catches transients.
    Applied in place; returns what it did.
    """
    if b <= a or a - ref_a < rate // 2:
        return {"applied": False}
    ref = float(np.sqrt(np.mean(np.square(out[ref_a:a], dtype=np.float64)) + 1e-12))
    win, hop = int(0.4 * rate), int(0.1 * rate)
    seg = out[a:b]
    starts = np.arange(0, max(1, len(seg) - win + 1), hop)
    rms = np.array([np.sqrt(np.mean(np.square(seg[k:k + win], dtype=np.float64)) + 1e-12)
                    for k in starts])
    allow = ref * 10 ** (RIDE_ALLOW_DB / 20)
    g = np.minimum(1.0, allow / rms)
    # two beat-matched kicks sum: keep the overlap's peaks within a couple of dB
    # of the ceiling so the brickwall only shaves, never squashes
    pk = np.array([float(np.abs(seg[k:k + win]).max(initial=0.0)) for k in starts])
    pk_allow = 10 ** ((ceiling_dbtp + RIDE_PEAK_HEADROOM_DB) / 20)
    g = np.minimum(g, np.minimum(1.0, pk_allow / np.maximum(pk, 1e-9)))
    from scipy.ndimage import minimum_filter1d, uniform_filter1d
    g = minimum_filter1d(g, size=5, mode="nearest")
    g = uniform_filter1d(g, size=5, mode="nearest")
    g[0] = g[-1] = 1.0                            # start and end of the window at unity
    centres = starts + win // 2
    gf = np.interp(np.arange(len(seg)), np.concatenate(([0], centres, [len(seg) - 1])),
                   np.concatenate(([1.0], g, [1.0]))).astype(np.float32)
    seg *= gf[:, None]
    return {"applied": True, "start_s": round(a / rate, 2), "end_s": round(b / rate, 2),
            "max_cut_db": round(float(-20 * np.log10(gf.min())), 2)}
