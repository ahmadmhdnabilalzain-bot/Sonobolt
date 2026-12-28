"""A whole song, or windows of it, to four 24-bit 44.1 kHz WAV parts and a report of numbers (no names)."""
from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import soundfile as sf

from .. import SAMPLE_RATE, ModelError
from . import cleaning as C

CONTEXT_S = 10.0          # extra audio split on each side of a window and cut off again (the model's chunk is 10 s)


def split_span(sep, mix: np.ndarray, window: tuple | None = None) -> dict:
    """The four parts of ``mix`` (n, 2), or of ``window`` = (start_s, end_s) of it, sample-exact."""
    n = len(mix)
    a, b = (0, n) if window is None else (round(window[0] * SAMPLE_RATE), min(n, round(window[1] * SAMPLE_RATE)))
    if not 0 <= a < b:
        raise ModelError("window is outside the song")
    pad = round(CONTEXT_S * SAMPLE_RATE)
    lo, hi = max(0, a - pad), min(n, b + pad)
    x = mix[lo:hi]
    got = C.parts(x, sep.heads(x), SAMPLE_RATE)
    return {k: v[a - lo:b - lo] for k, v in got.items()}


def write_parts(stems: dict, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for k in C.PARTS:
        sf.write(str(out / f"{k}.wav"), stems[k], SAMPLE_RATE, subtype="PCM_24")


def sum_error_db(mix: np.ndarray, out: Path, gain_db: float) -> float:
    """Energy of (song at the parts' gain) - (sum of the written files), in dB under the song. Under -80 is exact
    to 24-bit rounding."""
    want = mix * 10 ** (gain_db / 20)
    got = sum(sf.read(str(out / f"{k}.wav"), dtype="float32", always_2d=True)[0] for k in C.PARTS)
    return float(10 * np.log10((np.sum((want - got) ** 2) + 1e-20) / (np.sum(want ** 2) + 1e-20)))


def split_job(sep, mix: np.ndarray, out: Path, windows: list | None = None) -> dict:
    """The whole song (``whole/``) or each window (``window1/`` ...), all at ONE gain so their levels stay comparable."""
    started = time.perf_counter()
    spans = [("whole", None)] if not windows else [(f"window{i}", w) for i, w in enumerate(windows, 1)]
    got = {name: split_span(sep, mix, w) for name, w in spans}
    flat = {f"{name}/{k}": v for name, stems in got.items() for k, v in stems.items()}
    levelled, gain_db, peak_db = C.common_gain(flat)
    rows = []
    for name, w in spans:
        write_parts({k: levelled[f"{name}/{k}"] for k in C.PARTS}, out / name)
        span = mix if w is None else mix[round(w[0] * SAMPLE_RATE):][:len(got[name]["drums"])]
        rows.append({"name": name, "audio_s": round(len(got[name]["drums"]) / SAMPLE_RATE, 2),
                     "sum_error_db": round(sum_error_db(span, out / name, gain_db), 1)})
    return {"seconds": round(time.perf_counter() - started, 2), "gain_db": round(gain_db, 2),
            "peak_dbtp_before_gain": round(peak_db, 2), "parts": rows}


def split(sep, mix: np.ndarray, out: Path, window: tuple | None = None) -> dict:
    started = time.perf_counter()
    stems, gain_db, peak_db = C.common_gain(split_span(sep, mix, window))
    write_parts(stems, out)
    seconds = time.perf_counter() - started
    span = mix if window is None else mix[round(window[0] * SAMPLE_RATE):][:len(stems["drums"])]
    return {"audio_s": round(len(stems["drums"]) / SAMPLE_RATE, 2), "seconds": round(seconds, 2),
            "peak_dbtp_before_gain": round(peak_db, 2), "gain_db": round(gain_db, 2),
            "sum_error_db": round(sum_error_db(span, out, gain_db), 1)}
