"""Record block `waveform` (PR-5, docs/analysis/ANALYSIS-SPEC.md, section 3 row 3).

"High resolution" is defined here as the spec does: the standard ``detail`` level is 150 columns per second
(6.7 ms, DJ-software detail); the optional finer level ``detail_hi`` is 300 per second (3.3 ms). Both sit beside
the 1,200-column ``overview``. Each column is three bands (low <150 Hz, mid 150-2500 Hz, high >2500 Hz) x
(rms, peak) as uint8 against one scale for the track. Band levels are physical filter output, not loudness.

Size cap (``waveform.size_cap_bytes``): 6 B x (1,200 + 150 x seconds [+ 300 x seconds]) raw. The finer level is
only built for tracks up to ``HIGH_RES_MAX_S`` (10 min). The record block points at the file and states
levels, bytes and cap; the column data stays in that file, which the API serves separately.
"""
from __future__ import annotations

import numpy as np

from .. import waveform as W
from .schema import status_block

FILE = "waveform_v2.json"      # the work-folder file written by upgrade; served by the API as the waveform response
BAND_LABELS = ["low<150Hz", "mid150-2500Hz", "high>2500Hz"]
PER_COLUMN = ["low_rms", "low_peak", "mid_rms", "mid_peak", "high_rms", "high_peak"]
ENCODING = "uint8 base64, one scale per track"


def make(x: np.ndarray, rate: int, *, high_res: bool = False, **to_json_kw) -> dict:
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
    return rec


def describe(rec: dict, file: str = FILE) -> dict:
    """The record block for an exported waveform record."""
    levels = [{"name": name, "columns": int(lvl["columns"]), "cols_per_s": float(lvl["cols_per_s"])}
              for name, lvl in rec["levels"].items()]
    hi = W.HIGH_RES_LEVEL in rec["levels"]
    cap = W.size_cap_bytes(float(rec["duration_s"]), hi)
    return {"file": file, "bands": list(BAND_LABELS), "levels": levels, "per_column": list(PER_COLUMN),
            "encoding": ENCODING, "bytes": W.payload_bytes(rec), "size_cap_bytes": cap, "high_res": hi,
            "gamma": float(rec.get("gamma", 0.6)), "scale": float(rec.get("scale", 1.0))}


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
