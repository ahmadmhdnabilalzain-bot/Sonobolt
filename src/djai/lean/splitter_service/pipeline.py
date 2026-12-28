"""A whole song, or windows of it, to 24-bit 44.1 kHz WAV parts (the recipe's) and a report of numbers (no names)."""
from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import soundfile as sf

from .. import SAMPLE_RATE, ModelError
from . import cleaning as C

CONTEXT_S = 10.0          # extra audio split on each side of a window and cut off again (the model's chunk is 10 s)
SEGMENT_S = 120.0         # longer audio is split in pieces: all heads of a whole long song would not fit in memory
FADE_S = 1.0              # neighbouring pieces cross-fade; weights add to 1, so the parts still add up to the song


def split_span(sep, mix: np.ndarray, window: tuple | None = None, measuring: bool = False,
               tick=lambda f: None) -> dict:
    """The recipe's parts of ``mix`` (n, 2), or of ``window`` = (start_s, end_s) of it, sample-exact. With
    ``measuring``, the recipe's measuring heads too, under ``measuring/<head>``. ``tick(fraction)`` after each batch of
    the model and after each piece is cleaned; what it raises ends the split."""
    n = len(mix)
    a, b = (0, n) if window is None else (round(window[0] * SAMPLE_RATE), min(n, round(window[1] * SAMPLE_RATE)))
    if not 0 <= a < b:
        raise ModelError("window is outside the song")
    step, fade = round(SEGMENT_S * SAMPLE_RATE), round(FADE_S * SAMPLE_RATE)
    if b - a <= step + fade:
        return _piece(sep, mix, a, b, measuring, tick)
    got: dict = {}
    for start in range(a, b, step):
        lo, hi = max(a, start - (fade if start > a else 0)), min(b, start + step)
        if b - hi < fade:                                  # the last piece takes a short tail with it
            hi = b
        piece = _piece(sep, mix, lo, hi, measuring,
                       lambda f, lo=lo, hi=hi: tick((lo - a + f * (hi - lo)) / (b - a)))
        ramp = np.linspace(0, 1, start - lo, dtype=np.float32)[:, None]
        for k, v in piece.items():
            out = got.setdefault(k, np.zeros((b - a, 2), np.float32))
            at = lo - a
            out[at:at + len(ramp)] *= 1 - ramp
            v[:len(ramp)] *= ramp
            out[at:at + len(v)] += v
        if hi == b:
            break
    return got


def _piece(sep, mix: np.ndarray, a: int, b: int, measuring: bool, tick) -> dict:
    pad = round(CONTEXT_S * SAMPLE_RATE)
    lo, hi = max(0, a - pad), min(len(mix), b + pad)
    x = mix[lo:hi]
    heads = sep.heads(x, lambda f: tick(0.9 * f))             # the last tenth of a piece is the cleaning
    got = sep.recipe.split(x, heads, SAMPLE_RATE)
    tick(1.0)
    if measuring:
        got |= {f"measuring/{h}": heads[h] for h in sep.recipe.measure}
    return {k: np.array(v[a - lo:b - lo], np.float32) for k, v in got.items()}


DELIVERED = ("instrumental", "beat_bass")


def delivered(got: dict) -> dict:
    """What the service returns (DJAI-626): ``instrumental`` = the song less the vocal head, and ``beat_bass``. With the
    upload itself (never changed) that is three per song: song - instrumental = vocals, instrumental - beat_bass = melody."""
    return {"instrumental": got["beat_bass"] + got["melody"], "beat_bass": got["beat_bass"]}


def vocals_error_db(mix: np.ndarray, vocals: np.ndarray, instrumental: Path, gain_db: float) -> float:
    """Energy of (song x gain - written instrumental - vocals x gain), in dB under the song: under -80 means taking the
    instrumental from the song gives the vocals to within 24-bit rounding."""
    g = 10 ** (gain_db / 20)
    got = sf.read(str(instrumental), dtype="float32", always_2d=True)[0]
    return float(10 * np.log10((np.sum((mix * g - got - vocals * g) ** 2) + 1e-20) / (np.sum((mix * g) ** 2) + 1e-20)))


def four_files(got: dict) -> dict:
    """For players that keep drums and bass apart: ``drums`` = beat_bass less the bass head, ``bass`` = the bass head,
    melody and vocals as they are. The four add up to the song, and drums + bass = beat_bass. ``got`` needs the
    measuring heads; the raw drums head stays under ``measuring/`` and is never one of the four."""
    bass = got["measuring/bass"]
    return {"drums": got["beat_bass"] - bass, "bass": bass, "melody": got["melody"], "vocals": got["vocals"]}


def write_parts(stems: dict, out: Path, subtype: str = "PCM_24", ext: str = "wav") -> None:
    for k, v in stems.items():
        (out / k).parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(out / f"{k}.{ext}"), v, SAMPLE_RATE, subtype=subtype)


def sum_error_db(mix: np.ndarray, out: Path, gain_db: float, parts: tuple, ext: str = "wav") -> float:
    """Energy of (song at the parts' gain) - (sum of the written parts), in dB under the song. Under -80 is exact
    to 24-bit rounding."""
    want = mix * 10 ** (gain_db / 20)
    got = sum(sf.read(str(out / f"{k}.{ext}"), dtype="float32", always_2d=True)[0] for k in parts)
    return float(10 * np.log10((np.sum((want - got) ** 2) + 1e-20) / (np.sum(want ** 2) + 1e-20)))


def measuring_files(got: dict) -> dict:
    """What our own engine reads besides the delivered files: vocals, melody and the raw drums and bass heads."""
    return {f"measuring/{k}": got[k] for k in ("vocals", "melody")} | {k: v for k, v in got.items() if k.startswith("measuring/")}


def split_job(sep, mix: np.ndarray, out: Path, windows: list | None = None, stems: bool = False) -> dict:
    """``instrumental`` and ``beat_bass`` of the whole song (``whole/``) or of each window (``window1/`` ...), all at ONE
    gain (the one in the report), so levels stay comparable and subtracting stays exact."""
    started = time.perf_counter()
    spans = [("whole", None)] if not windows else [(f"window{i}", w) for i, w in enumerate(windows, 1)]
    got = {name: split_span(sep, mix, w, measuring=stems) for name, w in spans}
    flat = {f"{name}/{k}": v for name, parts in got.items()
            for k, v in (delivered(parts) | (measuring_files(parts) if stems else {})).items()}
    levelled, gain_db, peak_db = C.common_gain(flat)
    write_parts(levelled, out)
    rows = []
    for name, w in spans:
        vocals = got[name]["vocals"]
        span = mix if w is None else mix[round(w[0] * SAMPLE_RATE):][:len(vocals)]
        rows.append({"name": name, "audio_s": round(len(vocals) / SAMPLE_RATE, 2),
                     "sum_error_db": round(vocals_error_db(span, vocals, out / name / "instrumental.wav", gain_db), 1)})
    return {"seconds": round(time.perf_counter() - started, 2), "gain_db": round(gain_db, 6),
            "peak_dbtp_before_gain": round(peak_db, 2), "parts": rows}


def split(sep, mix: np.ndarray, out: Path, window: tuple | None = None) -> dict:
    started = time.perf_counter()
    got = split_span(sep, mix, window)
    files, gain_db, peak_db = C.common_gain(delivered(got))
    write_parts(files, out)
    seconds = time.perf_counter() - started
    vocals = got["vocals"]
    span = mix if window is None else mix[round(window[0] * SAMPLE_RATE):][:len(vocals)]
    return {"audio_s": round(len(vocals) / SAMPLE_RATE, 2), "seconds": round(seconds, 2),
            "peak_dbtp_before_gain": round(peak_db, 2), "gain_db": round(gain_db, 6),
            "sum_error_db": round(vocals_error_db(span, vocals, out / "instrumental.wav", gain_db), 1)}
