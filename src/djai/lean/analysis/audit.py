"""Upload silence audit (bpm-detectors study C4/A11, via the coordinator).

``silence_report(x, rate)`` reports where the audio is silent, in short frames, with a **convention** floor of
-70 dBFS RMS (a chosen threshold, not a measurement; -90 dBFS dither counts as silence, -50 dBFS does not):

* ``lead_s``: silence before the first content frame; ``tail_s``: silence after the last;
* ``gaps``: internal silent spans of at least ``MIN_GAP_S`` (1 s), each ``{start_s, end_s}``; ``longest_gap_s``;
* ``digital_zero_share``: share of samples that are exactly zero;
* ``valid``: per-frame flag (frame RMS above the floor) and ``frame_s``, so tempo windows can skip silence;
  ``window_valid(report, start_s, end_s)`` answers for one window.

Pure functions of the samples (full scale 1.0, mono or multi-channel mean), no I/O. Frames are non-overlapping
``FRAME_S`` (100 ms); span edges are therefore accurate to one frame. A silent file has ``lead_s`` equal to its
duration and ``tail_s`` 0. Heuristic report, not a judgement of quality; ``timeline.is_hot_start`` already treats
a silent start as not hot, ``lead_s`` tells the caller how far to look for the first content.
"""
from __future__ import annotations

import numpy as np

FLOOR_DBFS = -70.0
FRAME_S = 0.1
MIN_GAP_S = 1.0
MIN_VALID_SHARE = 0.5          # a window is valid if at least this share of its frames is above the floor


def frame_valid(x: np.ndarray, rate: int, *, floor_db: float = FLOOR_DBFS, frame_s: float = FRAME_S) -> np.ndarray:
    """Boolean per frame: RMS above ``floor_db`` dBFS. The last partial frame is judged on its own samples."""
    y = np.asarray(x, np.float64)
    y = y.mean(axis=1) if y.ndim == 2 else y
    n = max(1, int(round(frame_s * rate)))
    if not len(y):
        return np.zeros(0, bool)
    edges = np.arange(0, len(y), n)
    ss = np.add.reduceat(y * y, edges)
    cnt = np.diff(np.append(edges, len(y)))
    return 10 * np.log10(ss / cnt + 1e-20) > floor_db


AUDIBLE_FLOOR_DBFS = -50.0     # owner's recipe, DJAI-371: first audible sample
AUDIBLE_WIN_S = 0.010
AUDIBLE_HOP_S = 0.005


def first_audible_s(x: np.ndarray, rate: int, *, floor_db: float = AUDIBLE_FLOOR_DBFS,
                    win_s: float = AUDIBLE_WIN_S, hop_s: float = AUDIBLE_HOP_S) -> float | None:
    """Time (s) of the first sample that is audible: inside the first ``win_s`` window (hop ``hop_s``, mono mean)
    whose RMS is above ``floor_db`` dBFS, the first sample whose absolute value is at least the floor.
    ``None`` when no window qualifies (digital silence or everything under the floor). The -70 dBFS floor of
    ``silence_report`` is a different job (tempo-window validity) and is not used here."""
    y = np.asarray(x, np.float64)
    y = y.mean(axis=1) if y.ndim == 2 else y
    n, hop = max(1, int(round(win_s * rate))), max(1, int(round(hop_s * rate)))
    if len(y) < n:
        return None
    floor = 10.0 ** (floor_db / 20.0)
    starts = np.arange(0, len(y) - n + 1, hop)
    csum = np.concatenate([[0.0], np.cumsum(y * y)])
    rms = np.sqrt((csum[starts + n] - csum[starts]) / n)
    hit = np.flatnonzero(rms > floor)
    if not len(hit):
        return None
    a = int(starts[hit[0]])
    j = np.flatnonzero(np.abs(y[a:a + n]) >= floor)
    return (a + (int(j[0]) if len(j) else 0)) / rate


def silence_report(x: np.ndarray, rate: int, *, floor_db: float = FLOOR_DBFS, frame_s: float = FRAME_S,
                   min_gap_s: float = MIN_GAP_S) -> dict:
    y = np.asarray(x)
    flat = y.mean(axis=1) if y.ndim == 2 else y
    dur = len(flat) / rate if rate else 0.0
    ok = frame_valid(x, rate, floor_db=floor_db, frame_s=frame_s)
    out = {"duration_s": round(dur, 3), "rms_floor_dbfs": floor_db, "frame_s": frame_s, "lead_s": round(dur, 3),
           "tail_s": 0.0, "gaps": [], "longest_gap_s": 0.0,
           "digital_zero_share": round(float((flat == 0).mean()), 6) if len(flat) else 0.0,
           "valid": ok.tolist(), "valid_share": round(float(ok.mean()), 4) if len(ok) else 0.0,
           "kind": "convention: fixed -70 dBFS RMS floor, 100 ms frames"}
    if not ok.any():
        return out
    first, last = int(np.argmax(ok)), int(len(ok) - 1 - np.argmax(ok[::-1]))
    t = lambda i: min(i * frame_s, dur)
    out["lead_s"] = round(t(first), 3)
    out["tail_s"] = round(dur - t(last + 1), 3)
    gaps, i = [], first
    while i <= last:
        if ok[i]:
            i += 1
            continue
        j = i
        while j <= last and not ok[j]:
            j += 1
        if (j - i) * frame_s >= min_gap_s - 1e-9:
            gaps.append({"start_s": round(t(i), 3), "end_s": round(t(j), 3)})
        i = j
    out["gaps"] = gaps
    out["longest_gap_s"] = round(max((g["end_s"] - g["start_s"] for g in gaps), default=0.0), 3)
    return out


def window_valid(report: dict, start_s: float, end_s: float, *, min_share: float = MIN_VALID_SHARE) -> bool:
    """True if at least ``min_share`` of the frames overlapping [start_s, end_s) are above the floor."""
    fs = report["frame_s"]
    v = np.asarray(report["valid"], bool)
    a, b = max(0, int(start_s // fs)), min(len(v), int(np.ceil(end_s / fs)))
    return bool(b > a and v[a:b].mean() >= min_share)


def summary(report: dict) -> dict:
    """The record form: the report without the per-frame ``valid`` list (one flag per 100 ms is too long for a
    multi-hour upload)."""
    return {k: v for k, v in report.items() if k != "valid"}


def build(ctx) -> dict:
    """Record block ``audit``: ``{"silence": summary}`` for the delivered file, or a status block without audio."""
    from .. import audio_io
    from .schema import status_block
    path = getattr(ctx, "audio_path", None)
    if path is None or not path.is_file():
        return status_block("not_run", "no audio file given to audit")
    try:
        x = audio_io.load(path)
    except Exception as exc:                       # decode failure: marked, not raised
        return status_block("failed", f"{type(exc).__name__} decoding the file")
    return {"silence": summary(silence_report(x, audio_io.SAMPLE_RATE))}
