"""Level rules (DJAI-068) -- the *working* levels before mastering.

Since 3 Dec 2026 the delivered Mix and Intros files are mastered by ``mastering.py`` to a -6 dBTP ceiling and a PLR
band (it replaced DJAI-068's -3 dBTP ceiling). The -3 dBTP values below are the pre-master working level the
engine builds the mix at (song peak matching, the gain ride); ``MASTER_CEILING_DBTP`` here is that working ceiling,
not the delivered one (``mastering.MASTER_CEILING_DBTP``).

* Every song is gained so its own true peak (on the part that is played) sits at
  ``SONG_PEAK_DBTP`` (-3 dBTP): a song peaking at -6 gets +3 dB, one peaking at
  -0.3 gets -2.7 dB.  Static gain only.
* The finished mix is held under ``MASTER_CEILING_DBTP`` (-3 dBTP) by the gain ride
  (``gainride``): a gradual dip in the loud stretches, not a limiter.  The true-peak
  brickwall here (``master_limit`` / ``block_gains``) is the last-resort clamp after
  the ride, and the offline DAW renderer's master.

True peak is measured on a 4x oversampled signal (ITU-R BS.1770 style), in
chunks so hour-long sets stay within memory.
"""
from __future__ import annotations

import numpy as np
from scipy.ndimage import maximum_filter1d
from scipy.signal import resample_poly

SONG_PEAK_DBTP = -3.0
MASTER_CEILING_DBTP = -3.0     # working ceiling before mastering; the delivered ceiling is mastering.MASTER_CEILING_DBTP
OVERSAMPLE = 4
BLOCK = 32
CHUNK = 1 << 20          # frames per processing chunk
PAD = 64                 # filter context around each chunk


def _db(x: float) -> float:
    return 20.0 * np.log10(max(float(x), 1e-12))


def _chunk_tp(pcm: np.ndarray, a: int, b: int) -> np.ndarray:
    """Per-frame true-peak magnitude (max over channels) for frames a..b."""
    lo, hi = max(0, a - PAD), min(len(pcm), b + PAD)
    seg = np.asarray(pcm[lo:hi], np.float32)
    up = resample_poly(seg, OVERSAMPLE, 1, axis=0)
    mag = np.abs(up).max(axis=1)
    n = hi - lo
    mag = mag[:n * OVERSAMPLE].reshape(n, OVERSAMPLE).max(axis=1)
    return np.maximum(mag, np.abs(seg).max(axis=1))[a - lo:a - lo + (b - a)]


def true_peak(pcm: np.ndarray) -> float:
    """True peak (linear, max over channels) of the whole signal."""
    best = 0.0
    for a in range(0, len(pcm), CHUNK):
        best = max(best, float(_chunk_tp(pcm, a, min(len(pcm), a + CHUNK)).max(initial=0.0)))
    return best


def true_peak_db(pcm: np.ndarray) -> float:
    return _db(true_peak(pcm))


def peak_trim_db(pcm: np.ndarray, target_dbtp: float = SONG_PEAK_DBTP) -> float:
    """Static gain (dB) that puts this audio's true peak at ``target_dbtp``."""
    return float(target_dbtp - true_peak_db(pcm))


def block_peaks(pcm: np.ndarray) -> np.ndarray:
    nb = -(-len(pcm) // BLOCK)
    out = np.zeros(nb, np.float32)
    for a in range(0, len(pcm), CHUNK):           # CHUNK is a multiple of BLOCK
        b = min(len(pcm), a + CHUNK)
        tp = _chunk_tp(pcm, a, b)
        k = -(-len(tp) // BLOCK)
        pad = np.zeros(k * BLOCK, np.float32)
        pad[:len(tp)] = tp
        out[a // BLOCK:a // BLOCK + k] = pad.reshape(k, BLOCK).max(axis=1)
    return out


def block_gains(peaks: np.ndarray, ceiling: float, rate: int, *, lookahead_ms: float = 3.0,
                release_ms: float = 120.0) -> np.ndarray:
    """Gain per block (<= 1): look-ahead (instant) attack, exponential release."""
    la = max(1, int(round(lookahead_ms * rate / 1000 / BLOCK)))
    env = maximum_filter1d(peaks, size=2 * la + 1, mode="nearest")
    target = np.minimum(1.0, ceiling / np.maximum(env, 1e-9)).astype(np.float32)
    if target.min() >= 1.0:
        return target
    rel = float(np.exp(-BLOCK / (release_ms * rate / 1000)))
    g = np.empty_like(target)
    cur = 1.0
    for k in range(len(target)):
        t = float(target[k])
        cur = t if t < cur else t + (cur - t) * rel
        g[k] = cur
    return g


def master_limit(out: np.ndarray, rate: int, ceiling_dbtp: float = MASTER_CEILING_DBTP,
                 margin_db: float = 0.1, verify: bool = True) -> dict:
    """True-peak brickwall in place on ``out`` (frames x channels).

    ``verify=False`` skips the second oversampled pass (callers that re-measure
    the written file anyway, e.g. ``mix.render``, use this: it halves the cost).
    """
    ceiling = float(10 ** ((ceiling_dbtp - margin_db) / 20))
    peaks = block_peaks(out)
    before = _db(peaks.max(initial=0.0))
    g = block_gains(peaks, ceiling, rate)
    limited = float(np.mean(g < 0.999))
    if limited > 0:
        nb = len(g)
        for a in range(0, len(out), CHUNK):
            b = min(len(out), a + CHUNK)
            x = (np.arange(a, b) + 0.5) / BLOCK - 0.5
            gf = np.interp(x, np.arange(nb), g).astype(np.float32)
            seg = out[a:b]
            # interpolation between blocks may overshoot: enforce on samples too
            pk = np.abs(seg).max(axis=1)
            over = pk * gf > ceiling
            gf[over] = ceiling / pk[over]
            seg *= gf[:, None]
    if not verify:
        est = _db(float((peaks * g).max(initial=0.0)))
        return {"ceiling_dbtp": ceiling_dbtp, "input_true_peak_dbtp": round(before, 2),
                "output_true_peak_dbtp_estimate": round(est, 2),
                "max_gain_reduction_db": round(-_db(float(g.min(initial=1.0))), 2),
                "fraction_limited": round(limited, 5)}
    after = true_peak_db(out)
    if after > ceiling_dbtp:                      # residual inter-sample overshoot
        trim = float(10 ** ((ceiling_dbtp - margin_db - after) / 20))
        out *= np.float32(trim)
        after = true_peak_db(out)
    return {"ceiling_dbtp": ceiling_dbtp, "input_true_peak_dbtp": round(before, 2),
            "output_true_peak_dbtp": round(after, 2),
            "max_gain_reduction_db": round(-_db(float(g.min(initial=1.0))), 2),
            "fraction_limited": round(limited, 5)}


LOUDNESS_TOL_LU = 1.0
MAX_LIFT_DB = 6.0


def song_peak_trims(decks, rate: int, target_dbtp: float = SONG_PEAK_DBTP, *,
                    match_loudness: bool = True) -> list[dict]:
    """Per-deck static trim putting each song's played-part true peak at ``target_dbtp``.

    Sets ``deck.trim_db`` and records peak/loudness facts in ``deck.info``.  The
    loudness (LUFS) is reported, not matched: the DJ's rule is peak matching
    (DJAI-068); songs far from the median loudness are flagged.
    """
    import pyloudnorm     # deferred: pyloudnorm is heavy, only the loudness report needs it
    meter = pyloudnorm.Meter(rate)
    rows = []
    for d in decks:
        end = d.bar_frames[d.exit_bar] if d.exit_bar is not None else len(d.mix)
        played = d.mix[:end]
        tp = true_peak_db(played)
        lufs = float(meter.integrated_loudness(np.asarray(played, np.float32)))
        trim = float(np.clip(target_dbtp - tp, -18.0, 18.0))
        d.trim_db = trim
        d.info.update({"source_true_peak_dbtp": round(tp, 2), "trim_db": round(trim, 2),
                       "source_lufs": round(lufs, 2), "peak_target_dbtp": target_dbtp})
        rows.append({"name": d.name, "true_peak_dbtp": tp, "lufs": lufs, "trim_db": trim,
                     "lufs_after_trim": lufs + trim})
    med = float(np.median([r["lufs_after_trim"] for r in rows])) if rows else 0.0
    for d, r in zip(decks, rows):
        r["lufs_vs_median"] = r["lufs_after_trim"] - med
        r["lift_db"] = 0.0
        if match_loudness:
            # peak matching alone leaves dense masters louder than dynamic ones
            # (measured: 3+ LU steps at seams). Keep every peak <= -3 dBTP and
            # bring songs to the median: louder ones down (peak then sits below
            # -3), quieter ones up by at most MAX_LIFT_DB through the per-song
            # limiter (DJAI-066), which keeps their peaks at -3.
            dev = r["lufs_vs_median"]
            if dev > LOUDNESS_TOL_LU:
                r["trim_db"] -= dev
            elif dev < -LOUDNESS_TOL_LU:
                r["lift_db"] = float(min(-dev, MAX_LIFT_DB))
                r["trim_db"] += r["lift_db"]
            d.trim_db = r["trim_db"]
            d.info["trim_db"] = round(r["trim_db"], 2)
            d.info["loudness_lift_db"] = round(r["lift_db"], 2)
        d.info["lufs_after_trim"] = round(r["lufs_after_trim"], 2)
        if abs(r["lufs_vs_median"]) > 4.0:
            d.info.setdefault("warnings", []).append(
                f"loudness {r['lufs_vs_median']:+.1f} LU vs set median after peak matching")
    return rows
