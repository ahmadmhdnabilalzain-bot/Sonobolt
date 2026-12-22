"""Record block `waveform` (PR-5, docs/analysis/ANALYSIS-SPEC.md, section 3 row 3).

"High resolution" is defined here as the spec does: the standard ``detail`` level is 150 columns per second
(6.7 ms, DJ-software detail); the optional finer level ``detail_hi`` is 300 per second (3.3 ms). Both sit beside
the 1,200-column ``overview``. Each column is three bands (low <150 Hz, mid 150-2500 Hz, high >2500 Hz) x
(rms, peak) as uint8 against one scale for the track. Band levels are physical filter output (causal filters, so no band shows
before its sound; see ``waveform``), not loudness.

Size cap (``waveform.size_cap_bytes``): 6 B x (1,200 + 150 x seconds [+ 300 x seconds]) raw. The finer level is
only built for tracks up to ``HIGH_RES_MAX_S`` (10 min). The record block points at the file and states
levels, bytes and cap; the column data stays in that file, which the API serves separately.
"""
from __future__ import annotations

import base64
import hashlib
import math

import numpy as np
from scipy.signal import resample_poly

from .. import waveform as W
from .schema import status_block

FILE = "waveform_v2.json"      # the work-folder file written by upgrade; served by the API as the waveform response
BAND_LABELS = ["low<150Hz", "mid150-2500Hz", "high>2500Hz"]
PER_COLUMN = ["low_rms", "low_peak", "mid_rms", "mid_peak", "high_rms", "high_peak"]
ENCODING = "uint8 base64, one scale per track"


# --- peak pyramid ---------------------------------------------------------------------------------
# Broadband min/max per channel (not the 3-band design, which is kept as is), stored at 1x, 4x, 16x and 64x the
# base column width, in the layout of BBC audiowaveform data v2: signed ints, one (min, max) pair per channel per
# column, channels interleaved. Level k+1 column j is the min of the minima and the max of the maxima of level k
# columns 4j..4j+3, computed on the stored integers, so each level is an exact reduction of the one below.
PYRAMID_FORMAT = "audiowaveform-v2-style min/max"
PYRAMID_FACTOR = 4
PYRAMID_LEVELS = 4                  # base, x4, x16, x64
PYRAMID_VERSION = 2


def pyramid_cap_bytes(duration_s: float, n_channels: int, bits: int = 8) -> int:
    """Raw bytes allowed for the pyramid: 2 values (min, max) x channels x (base columns x 4/3 + a few), i.e.
    about 1,200 B/s for stereo + mix at 8 bits (150 base columns/s). This is *on top of* the 6 B/column
    3-band cap: three channels cannot fit under that cap (1,200 B/s against 900 B/s)."""
    base = W.column_count(duration_s, W.DETAIL_COLS_PER_S) + 1
    cols = sum(math.ceil(base / PYRAMID_FACTOR ** k) for k in range(PYRAMID_LEVELS))
    return (bits // 8) * 2 * n_channels * cols


def _channels(x: np.ndarray) -> tuple[list[str], np.ndarray]:
    """(names, (n_channels, n) float array): each input channel, then the true mix (mean of channels)."""
    x = np.asarray(x, np.float64)
    if x.ndim == 1:
        return ["mix"], x[None, :]
    chans = x.T
    if len(chans) == 1:
        return ["mix"], chans
    names = ["left", "right"] if len(chans) == 2 else [f"ch{i + 1}" for i in range(len(chans))]
    return names + ["mix"], np.vstack([chans, chans.mean(axis=0, keepdims=True)])


def _reduce4(lo: np.ndarray, hi: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    starts = np.arange(0, lo.shape[1], PYRAMID_FACTOR)
    return np.minimum.reduceat(lo, starts, axis=1), np.maximum.reduceat(hi, starts, axis=1)


def pyramid(x: np.ndarray, rate: int, *, bits: int = 8, sha256: str | None = None) -> dict:
    """Min/max peak pyramid with a header (sha256, sample peak, true peak). ``bits`` is 8 or 16. ``sha256`` is the
    source file's hash when the caller has it; otherwise the hash of the float32 sample bytes is given, and
    ``sha256_of`` says which. True peak is the largest absolute value after 4x oversampling (ITU-R BS.1770 style)."""
    if bits not in (8, 16):
        raise ValueError("bits must be 8 or 16")
    x = np.asarray(x)
    n = len(x)
    if n == 0:
        raise ValueError("empty signal")
    names, ch = _channels(x)
    spp = max(1, int(round(rate / W.DETAIL_COLS_PER_S)))
    starts = np.arange(0, n, spp)
    top = 2 ** (bits - 1) - 1
    dt = np.int8 if bits == 8 else np.int16
    # monotone rounding, so min/max commute with quantisation
    lo = np.round(np.clip(np.minimum.reduceat(ch, starts, axis=1), -1, 1) * top).astype(np.int32)
    hi = np.round(np.clip(np.maximum.reduceat(ch, starts, axis=1), -1, 1) * top).astype(np.int32)
    levels = []
    for k in range(PYRAMID_LEVELS):
        pair = np.stack([lo, hi], axis=2).transpose(1, 0, 2).astype(dt)        # (columns, channels, 2)
        levels.append({"scale": PYRAMID_FACTOR ** k, "samples_per_pixel": spp * PYRAMID_FACTOR ** k,
                       "columns": int(lo.shape[1]), "data": base64.b64encode(pair.tobytes()).decode("ascii")})
        if k < PYRAMID_LEVELS - 1:
            lo, hi = _reduce4(lo, hi)
    sample_peak = float(np.abs(ch).max())
    true_peak = float(np.abs(resample_poly(ch, 4, 1, axis=1)).max()) if sample_peak > 0 else 0.0
    own = hashlib.sha256(np.ascontiguousarray(x, dtype=np.float32).tobytes()).hexdigest()
    return {"format": PYRAMID_FORMAT, "version": PYRAMID_VERSION, "bits": bits, "sample_rate": int(rate),
            "samples_per_pixel": spp, "length": levels[0]["columns"], "channels": len(names),
            "channel_names": names, "layout": "per column: per channel: min, max (signed, full scale = %d)" % top,
            "sha256": sha256 or own, "sha256_of": "source file" if sha256 else "float32 samples",
            "sample_peak": round(sample_peak, 6), "true_peak": round(true_peak, 6),
            "true_peak_dbtp": round(20 * math.log10(true_peak), 2) if true_peak > 0 else None,
            "levels": levels}


def decode_pyramid(pyr: dict, level: int) -> tuple[np.ndarray, np.ndarray]:
    """(min, max) integer arrays of shape (channels, columns) for pyramid level index ``level``."""
    lvl = pyr["levels"][level]
    dt = np.int8 if pyr["bits"] == 8 else np.int16
    a = np.frombuffer(base64.b64decode(lvl["data"]), dt).reshape(lvl["columns"], pyr["channels"], 2)
    return a[:, :, 0].T.astype(np.int32), a[:, :, 1].T.astype(np.int32)


def make(x: np.ndarray, rate: int, *, high_res: bool = False, with_pyramid: bool = False, pyramid_bits: int = 8,
         sha256: str | None = None, **to_json_kw) -> dict:
    """Export record (``waveform.to_json`` layout) for a mono or (frames, channels) signal. ``high_res`` adds the
    300/s level when the track is short enough; the result's ``meta.high_res`` says whether it did. Raises
    ``ValueError`` if the payload exceeds ``size_cap_bytes`` (a bug, not bad input)."""
    x = np.asarray(x)
    duration = len(x) / rate
    with_hi = bool(high_res) and duration <= W.HIGH_RES_MAX_S
    wf = W.compute_waveform(x, rate, overview_cols=W.OVERVIEW_COLS, detail_cols_per_s=W.DETAIL_COLS_PER_S,
                            levels={W.HIGH_RES_LEVEL: W.HIGH_RES_COLS_PER_S} if with_hi else None)
    meta = dict(to_json_kw.pop("meta", None) or {})
    meta["high_res"] = with_hi
    rec = W.to_json(wf, meta=meta, **to_json_kw)
    if W.payload_bytes(rec) > W.size_cap_bytes(duration, with_hi):
        raise ValueError("waveform payload over the size cap")
    if with_pyramid:
        rec["pyramid"] = pyramid(x, rate, bits=pyramid_bits, sha256=sha256)
        if pyramid_bytes(rec["pyramid"]) > pyramid_cap_bytes(duration, rec["pyramid"]["channels"], pyramid_bits):
            raise ValueError("pyramid payload over the size cap")
    return rec


def pyramid_bytes(pyr: dict) -> int:
    return (pyr["bits"] // 8) * 2 * pyr["channels"] * sum(int(l["columns"]) for l in pyr["levels"])


def describe(rec: dict, file: str = FILE) -> dict:
    """The record block for an exported waveform record."""
    levels = [{"name": name, "columns": int(lvl["columns"]), "cols_per_s": float(lvl["cols_per_s"])}
              for name, lvl in rec["levels"].items()]
    hi = W.HIGH_RES_LEVEL in rec["levels"]
    cap = W.size_cap_bytes(float(rec["duration_s"]), hi)
    block = {"file": file, "bands": list(BAND_LABELS), "levels": levels, "per_column": list(PER_COLUMN),
            "encoding": ENCODING, "bytes": W.payload_bytes(rec), "size_cap_bytes": cap, "high_res": hi,
            "gamma": float(rec.get("gamma", 0.6)), "scale": float(rec.get("scale", 1.0))}
    pyr = rec.get("pyramid")
    if pyr:
        block["pyramid"] = {
            "format": pyr["format"], "bits": pyr["bits"], "channels": pyr["channel_names"],
            "scales": [l["scale"] for l in pyr["levels"]], "columns": [l["columns"] for l in pyr["levels"]],
            "bytes": pyramid_bytes(pyr), "size_cap_bytes": pyramid_cap_bytes(float(rec["duration_s"]),
                                                                          pyr["channels"], pyr["bits"]),
            "sha256": pyr["sha256"], "sha256_of": pyr["sha256_of"], "true_peak_dbtp": pyr["true_peak_dbtp"]}
    return block


def build(ctx) -> dict:
    rec = (getattr(ctx, "caches", None) or {}).get("waveform")
    if rec is None:
        return status_block("not_run", f"{FILE} not found (PR-5 block; written by upgrade)")
    try:
        if rec.get("format") != "djai-waveform-3band" or not rec.get("levels"):
            return status_block("failed", f"{FILE} is not a djai-waveform-3band record")
        block = describe(rec)
    except (KeyError, TypeError, ValueError):
        return status_block("failed", f"{FILE} is malformed")
    if block["bytes"] > block["size_cap_bytes"]:
        ctx.flags.append("waveform_over_size_cap")
    return block
