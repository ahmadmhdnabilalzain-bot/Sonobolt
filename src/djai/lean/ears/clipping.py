"""Source quality: clipping, including masters that were clipped and then turned down.

A clipped signal piles samples up at one level: runs of consecutive samples with the same value at the track's top.
``detect`` finds those runs (at least ``MIN_RUN`` samples equal to within ``FLAT_TOL``, at most ``MAX_RUN_S`` long,
so a held DC level is not one) whose level is within ``TOP_RATIO`` of the track's peak, and reports their share of
all samples. Two flags, both heuristics and not probabilities:

* ``clipped``: the peak is at full scale (|x| >= ``FULL_SCALE``) and more than ``MIN_SHARE`` of samples sit in such runs;
* ``scaled``: the same pile-up where the peak is below full scale, which is how a clipped master that was
  turned down looks (hard clip, then -3 dB). A pile-up at the peak that is not flat runs (a pure sine's rounded top)
  does not count.

Limits: a clip that went through a lossy encoder is no longer flat, so this reads decoded-from-lossless or
uncompressed input best; a deliberate flat-topped waveform (square wave) reads as clipped; a short input returns
a status, not a guess. Not measured on our songs yet.
"""
from __future__ import annotations

import numpy as np

from ..analysis.spectrum import to_channels

FULL_SCALE = 0.9999
TOP_RATIO = 0.9999            # a run counts when its level is at least this share of the peak
MIN_RUN = 3
MAX_RUN_S = 0.05
FLAT_TOL = 1e-6
MIN_SHARE = 1e-4              # 0.01 % of samples
MIN_SAMPLES = 1024


def _flat_run_samples(a: np.ndarray, level: float, max_run: int) -> tuple[int, int]:
    """(samples, runs) in flat runs at |x| >= ``level``: consecutive samples of one sign equal to within ``FLAT_TOL``,
    at least ``MIN_RUN`` and at most ``max_run`` long."""
    top = np.abs(a) >= level
    if not top.any():
        return 0, 0
    joined = top[1:] & top[:-1] & (np.abs(np.diff(a)) <= FLAT_TOL) & (np.sign(a[1:]) == np.sign(a[:-1]))
    group = np.concatenate(([0], np.cumsum(~joined)))           # a new group starts wherever a sample is not joined
    length = np.bincount(group[top])
    ok = (length >= MIN_RUN) & (length <= max_run)
    return int(length[ok].sum()), int(ok.sum())


def detect(x, rate: int) -> dict:
    """Clipping flags for a mono or (frames, channels) signal."""
    chans = to_channels(x)
    n = len(chans[0])
    empty = {"clipped": None, "scaled": None, "clip_share": None, "clip_runs": None, "peak_dbfs": None,
             "score_kind": "heuristic"}
    if n < MIN_SAMPLES:
        return {**empty, "status": "insufficient_audio", "reason": f"need at least {MIN_SAMPLES} samples"}
    peak = max(float(np.max(np.abs(c))) for c in chans)
    if peak <= 0.0:
        return {**empty, "status": "silent", "reason": "no signal"}
    max_run = max(MIN_RUN, int(MAX_RUN_S * rate))
    samples = runs = 0
    for c in chans:
        s, r = _flat_run_samples(c, TOP_RATIO * peak, max_run)
        samples, runs = samples + s, runs + r
    share = samples / (n * len(chans))
    piled = share > MIN_SHARE
    full = peak >= FULL_SCALE
    return {**empty, "status": "ok", "clipped": bool(piled and full), "scaled": bool(piled and not full),
            "clip_share": round(share, 6), "clip_runs": int(runs), "peak_dbfs": round(float(20 * np.log10(peak)), 2)}
