"""The published loudness of a finished file (DJAI-496): -14.0 LUFS integrated, true peak at or under -1 dBTP.

``to_standard(audio, rate)`` puts ONE static gain on the whole file, so the balance between its parts (intro and song)
stays. Only when that gain would take the true peak over the ceiling is a stereo-linked look-ahead limiter used, over
the whole file, and the gain is then raised a few steps to make up what limiting took off. The limiter may take at most
``MAX_LIMIT_DB``, or ``RARE_LIMIT_DB`` when only a few single hits need it; a file that would need more stays quieter and
the report says by how much.

Method: loudness is ``loudness._lufs`` (ITU-R BS.1770-5 integrated, gated), true peak is 4x oversampled
(``limiter.peak_envelope``), the limiter is ``limiter.smooth_gain``. The limiter aims ``CODEC_MARGIN_DB`` under the
ceiling because MP3 encoding moves peaks.

Limits: integrated loudness says nothing about how loud single sections feel. Limiting changes the balance between
parts by at most ``RARE_LIMIT_DB``. With ``hit_cap`` the limiter also takes no more than ``HIT_LIMIT_DB`` off a low drum
hit, and the file stays quieter instead: the finish asks for it only where the sheet's own check says hits were lost. The later MP3 encode can move loudness and peak slightly; the delivered file is
measured again by ``file_check``. A silent or too-short file has no loudness and passes through unchanged.
"""

from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfiltfilt

from . import limiter, loudness

TARGET_LUFS = -14.0
TOLERANCE_LU = 0.5  # a finished file passes this close to the target
MAX_LIMIT_DB = 3.0  # the limiter takes no more than this off a peak
RARE_LIMIT_DB = 5.0  # ... or this much, when the file cannot reach the target without it
RARE_SHARE = 0.001  # ... and no more than this share of the file loses over MAX_LIMIT_DB: a few single hits
HIT_LIMIT_DB = 2.0  # ... and no more than this off any low drum hit, whatever the target
LOW_HIT_HZ = 150.0  # a low hit: the loudest tenth of the ``HIT_WINDOW_S`` windows under this
HIT_WINDOW_S = 0.05
HIT_SHARE = 0.1
HIT_UNDER_PEAK_DB = 18.0  # ... and no further than this under the file's peak, or it is no drum at all
CEILING_DBTP = -1.0  # the acceptance limit
CODEC_MARGIN_DB = 0.3  # aim this far under it: MP3 encoding moved peaks up by as much on measured songs
SETTLED_LU = 0.1  # the gain search stops this close to the target
MAX_STEPS = 8  # ... or after this many tries


def to_standard(audio: np.ndarray, rate: int, *, hit_cap: bool = False) -> tuple[np.ndarray, dict]:
    """``(audio at the published level, report)`` for stereo ``(frames, 2)`` audio; the input is not changed.

    The report holds ``before_lufs``, ``after_lufs``, ``gain_db`` (the static gain), ``max_limiter_reduction_db``,
    ``fraction_limited``, ``true_peak_dbtp``, ``shortfall_lu`` (0 unless the target was missed), ``capped`` (the
    limiter's cap is why) and ``reason`` (None when on target).
    """
    before = loudness._lufs(audio, rate)
    if before is None:
        why = "not levelled: the file is silent or shorter than 0.4 s, so it has no loudness"
        return audio, _report(None, None, 0.0, None, limiter.true_peak_db(audio), why)

    envelope = limiter.peak_envelope(audio)
    hits = _low_hits(audio, rate) if hit_cap else np.zeros(len(audio), bool)
    out, report, reduction = _level(audio, rate, before, envelope, MAX_LIMIT_DB, hits)
    if report["capped"]:
        deeper = _level(audio, rate, before, envelope, RARE_LIMIT_DB, hits)
        if np.mean(deeper[2] < 10 ** (-MAX_LIMIT_DB / 20)) <= RARE_SHARE:
            out, report, reduction = deeper
    return out, report


def _low_hits(audio: np.ndarray, rate: int) -> np.ndarray:
    """The frames of the low drum hits: the loudest ``HIT_SHARE`` of short windows under ``LOW_HIT_HZ``."""
    low = sosfiltfilt(butter(4, LOW_HIT_HZ, "lowpass", fs=rate, output="sos"), audio.mean(axis=1))
    size = max(int(HIT_WINDOW_S * rate), 1)
    peaks = np.maximum.reduceat(np.abs(low), np.arange(0, len(low), size))
    floor = float(np.abs(audio).max()) * 10 ** (-HIT_UNDER_PEAK_DB / 20)
    loud = (peaks >= np.quantile(peaks, 1 - HIT_SHARE)) & (peaks > max(floor, 1e-4))
    return np.repeat(loud, size)[: len(audio)]


def _level(audio: np.ndarray, rate: int, before: float, envelope: np.ndarray, limit_db: float, hits: np.ndarray) -> tuple:
    """``(audio, report, limiter gain or None)`` at the target, or as near as ``limit_db`` of limiting allows."""
    ceiling_db = CEILING_DBTP - CODEC_MARGIN_DB
    ceiling = 10 ** (ceiling_db / 20)
    # above this static gain the loudest peak would need more than limit_db taken off
    max_gain_db = ceiling_db + limit_db - float(20 * np.log10(envelope.max()))

    wanted_db = TARGET_LUFS - before
    held = False                       # the low hits, not the limiter's cap, set the gain
    for _ in range(MAX_STEPS):
        gain_db = min(wanted_db, max_gain_db)
        gain = np.float32(10 ** (gain_db / 20))
        reduction = None
        out = audio * gain
        if envelope.max() * gain > ceiling:
            reduction = limiter.smooth_gain(envelope * gain, ceiling, rate)
            off = -20 * np.log10(float(reduction[hits].min())) if hits.any() else 0.0
            if off > HIT_LIMIT_DB:
                max_gain_db, held = gain_db - (off - HIT_LIMIT_DB) - 0.05, True
                continue
            out *= reduction[:, None]
        after = loudness._lufs(out, rate)
        missing = TARGET_LUFS - after
        if abs(missing) <= SETTLED_LU or (missing > 0 and gain_db >= max_gain_db):
            break
        wanted_db = gain_db + missing

    peak = limiter.true_peak_db(out)
    if peak > ceiling_db:  # the limiter's own movement can shift an inter-sample peak by a hair
        trim = 10 ** ((ceiling_db - peak) / 20)
        out *= np.float32(trim)
        gain_db += ceiling_db - peak
        after = loudness._lufs(out, rate)
        peak = ceiling_db

    reason, capped = None, False
    missing = TARGET_LUFS - after
    if abs(missing) > SETTLED_LU:
        capped = missing > 0 and min(wanted_db, max_gain_db) >= max_gain_db
        cost = f"more than {HIT_LIMIT_DB:.0f} dB off its low drum hits" if held else f"more than {limit_db:.0f} dB of limiting"
        reason = (
            f"stays {missing:.1f} LU under {TARGET_LUFS:.0f} LUFS: its peaks are so far above its loudness that "
            f"reaching it would take {cost}"
            if capped
            else f"missed {TARGET_LUFS:.0f} LUFS by {abs(missing):.1f} LU: the gain search did not settle"
        )
    return out, _report(before, after, gain_db, reduction, peak, reason, capped), reduction


def _report(before, after, gain_db, reduction, peak, reason, capped=False) -> dict:
    """The report block of ``to_standard``; ``reduction`` is the limiter's per-frame gain, or None when unused."""
    used = reduction is not None
    return {
        "before_lufs": None if before is None else round(before, 2),
        "after_lufs": None if after is None else round(after, 2),
        "gain_db": round(float(gain_db), 2),
        "max_limiter_reduction_db": round(float(-20 * np.log10(reduction.min())), 2) if used else 0.0,
        "fraction_limited": round(float(np.mean(reduction < 0.999)), 4) if used else 0.0,
        "true_peak_dbtp": round(float(peak), 2),
        "shortfall_lu": 0.0 if reason is None or after is None else max(0.0, round(float(TARGET_LUFS - after), 2)),
        "capped": bool(capped),
        "reason": reason,
    }
