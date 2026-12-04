"""Loudness block and mono-fold / polarity report for a song or a mix (reports only; nothing here gates or changes audio).

``loudness_block``: BS.1770 integrated LUFS, max short-term (3 s), max momentary (400 ms), 4x true peak, PLR, and the
gain that would put the true peak at a ceiling (default -6 dBTP) -- numbers for the analysis record, measured with
``mastering``'s meter (tested against ffmpeg ebur128, +-0.1 LU).

``stereo_report``: mono-fold loss (level of (L+R)/2 against the stereo mix, K-weighted, in LU), L/R correlation,
and a polarity flag (correlation under -0.3 on the whole file, or in a sizeable share of 1 s windows). The flag is a
heuristic, the author's threshold, not validated by listening.
"""
from __future__ import annotations

import numpy as np

from . import mastering as M
from .levels import true_peak_db


def loudness_block(pcm: np.ndarray, rate: int, ceiling_dbtp: float = M.MASTER_CEILING_DBTP) -> dict:
    e = M.hop_energy(pcm, rate)
    integ, st = M.integrated_lufs(e), M.max_short_term_lufs(e)
    mom = M._block_loudness(e, 4)
    tp = float(true_peak_db(pcm))
    r = lambda v: None if v is None else round(float(v), 2)   # noqa: E731
    return {"integrated_lufs": r(integ), "max_short_term_lufs": r(st),
            "max_momentary_lufs": r(mom.max()) if len(mom) else None, "true_peak_dbtp": r(tp),
            "plr_db": r(tp - integ) if integ is not None else None,
            "suggested_gain_db": r(ceiling_dbtp - tp) if tp > -90 else None, "gain_target_dbtp": ceiling_dbtp,
            "method": "BS.1770-4 K-weighting, -70 LUFS and -10 LU gates; 4x oversampled true peak"}


def stereo_report(pcm: np.ndarray, rate: int) -> dict:
    if pcm.ndim != 2 or pcm.shape[1] < 2:
        return {"channels": 1 if pcm.ndim == 1 else pcm.shape[1], "checked": False}
    left, right = np.asarray(pcm[:, 0], np.float64), np.asarray(pcm[:, 1], np.float64)
    denom = float(np.sqrt((left ** 2).sum() * (right ** 2).sum()))
    corr = float((left * right).sum() / denom) if denom > 0 else None
    w = rate
    n = len(left) // w
    wins = []
    for i in range(n):
        a, b = left[i * w:(i + 1) * w], right[i * w:(i + 1) * w]
        d = float(np.sqrt((a ** 2).sum() * (b ** 2).sum()))
        if d > 1e-9 * w:
            wins.append(float((a * b).sum() / d))
    neg_share = float(np.mean(np.asarray(wins) < -0.3)) if wins else 0.0
    st = M.integrated_lufs(M.hop_energy(pcm, rate))
    mono = np.stack([(left + right) / 2] * 2, axis=1).astype(np.float32)
    mn = M.integrated_lufs(M.hop_energy(mono, rate))
    loss = None if st is None or mn is None else round(float(mn - st), 2)
    return {"checked": True, "correlation": None if corr is None else round(corr, 3),
            "mono_fold_loss_lu": loss, "negative_correlation_window_share": round(neg_share, 3),
            "polarity_suspect": bool(corr is not None and (corr < -0.3 or neg_share > 0.25)),
            "method": "whole-file L/R correlation and 1 s windows; mono = (L+R)/2 through the same BS.1770 meter",
            "limits": "report only; thresholds are heuristic"}
