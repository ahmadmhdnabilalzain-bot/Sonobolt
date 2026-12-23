"""Record block ``autogain``: integrated loudness, peaks and the static gain that brings a track to one level.

Method: the file is decoded by ``audio_io.load`` (float stereo at the engine rate; a mono file is heard on both
channels). Integrated loudness is BS.1770 (``loudness``, pyloudnorm), sample peak is the largest absolute sample,
true peak is the 4x oversampled peak of ``levels.true_peak``. ``gain_db`` = target - loudness, lowered when needed
so that true peak + gain stays at or under the ceiling. The target is the engine's -14 LUFS render default
(``generative.compose.render.DEFAULT_LUFS``); the ceiling is its per-song working peak ``levels.SONG_PEAK_DBTP``
(-3 dBTP).

Limits: one static gain per track, no limiting, so a track with high peaks stays under the target
(``peak_limited``). True peak is an estimate from 4x oversampling at the decode rate. Integrated loudness says
nothing about how loud single sections are. Not validated by listening.
"""
from __future__ import annotations

import math

import numpy as np

from .. import SAMPLE_RATE, audio_io, levels, loudness
from .schema import status_block

TARGET_LUFS = -14.0
CEILING_DBTP = levels.SONG_PEAK_DBTP
MIN_SECONDS = 0.4            # one BS.1770 gating block
RELIABLE_SECONDS = 3.0
METHOD = ("BS.1770 integrated loudness, 4x oversampled true peak; static gain to the target, lowered so the true "
          "peak stays at or under the ceiling")


def _db(x: float) -> float | None:
    return round(20.0 * math.log10(x), 2) if x > 0 else None


def _block(status: str, reason: str, *, lufs: float | None = None, sample: float | None = None,
           true: float | None = None, gain: float | None = None, limited: bool = False) -> dict:
    return {"status": status, "reason": reason, "integrated_lufs": lufs, "sample_peak_dbfs": sample,
            "true_peak_dbtp": true, "target_lufs": TARGET_LUFS, "gain_db": gain, "ceiling_dbtp": CEILING_DBTP,
            "peak_limited": limited, "method": METHOD}


def measure(pcm: np.ndarray, rate: int) -> dict:
    """The block for decoded audio, (frames, channels) float."""
    pcm = np.asarray(pcm, np.float32)
    if pcm.ndim == 1:
        pcm = np.repeat(pcm[:, None], 2, axis=1)
    if not len(pcm):
        return status_block("failed", "the audio is empty")
    if not np.isfinite(pcm).all():
        return status_block("failed", "the audio holds non-finite samples")
    sample = float(np.abs(pcm).max())
    if sample == 0.0:
        return _block("uncertain", "the audio is digital silence: no loudness, no gain")
    true = float(levels.true_peak(pcm))
    peaks = {"sample": _db(sample), "true": _db(true)}
    seconds = len(pcm) / rate
    if seconds < MIN_SECONDS:
        return _block("uncertain", f"shorter than {MIN_SECONDS} s: integrated loudness is undefined", **peaks)
    lufs = loudness._lufs(pcm, rate)
    if lufs is None:
        return _block("uncertain", "quieter than the -70 LUFS gate: no usable loudness, no gain", **peaks)
    wanted = TARGET_LUFS - lufs
    room = CEILING_DBTP - 20.0 * math.log10(true)
    limited = wanted > room
    gain = math.floor(min(wanted, room) * 100) / 100 if limited else round(wanted, 2)     # never round over the ceiling
    reason = (f"gain held back by the {CEILING_DBTP:g} dBTP ceiling: {wanted - room:.1f} dB short of "
              f"{TARGET_LUFS:g} LUFS" if limited else f"gain reaches {TARGET_LUFS:g} LUFS within the peak ceiling")
    status = "ok"
    if seconds < RELIABLE_SECONDS:
        status, reason = "uncertain", f"only {seconds:.1f} s of audio; {reason}"
    return _block(status, reason, lufs=round(lufs, 2), gain=gain, limited=limited, **peaks)


def build(ctx) -> dict:
    path = getattr(ctx, "audio_path", None)
    if path is None:
        return status_block("not_run", "no audio file for this track")
    try:
        pcm = audio_io.load(path, SAMPLE_RATE)
    except Exception:                                     # the text can quote a path: not copied
        return status_block("failed", "the audio could not be decoded")
    try:
        return measure(pcm, SAMPLE_RATE)
    except Exception:
        return status_block("failed", "loudness measurement failed")
