"""Measured PCM evidence for reviewer findings; no production quality verdict.

RMS here measures digital amplitude, not perceived loudness, groove or musical
energy. Findings and uncertainty remain model observations. Conservative silence
contradictions only apply to explicit interval-wide claims, never a brief gap
described within a broader timestamp range. No HTTP, credentials or activation.
"""
import copy
import math
import re

import numpy as np


def _number(value):
    return isinstance(value, (int, float, np.integer, np.floating)) and not isinstance(value, (bool, np.bool_)) and math.isfinite(value)


def _audio(audio, sample_rate):
    if not isinstance(audio, np.ndarray) or audio.ndim not in (1, 2) or len(audio) == 0:
        raise ValueError("Nonempty mono or multichannel PCM ndarray required.")
    if audio.ndim == 2 and audio.shape[1] == 0:
        raise ValueError("PCM must have at least one channel.")
    if audio.dtype.kind not in "fiu" or not np.isfinite(audio).all():
        raise ValueError("PCM must contain finite real amplitudes.")
    if not _number(sample_rate) or sample_rate <= 0 or int(sample_rate) != sample_rate:
        raise ValueError("Positive integer sample rate required.")
    return int(sample_rate)


def _db(amplitude, floor):
    return max(floor, 20 * math.log10(amplitude)) if amplitude > 0 else floor


def measure_interval(audio, sample_rate, start, end, *, nearzero_threshold=1e-4, dbfs_floor=-160.0, rolling_seconds=.05):
    """Measure the half-open interval's touched sample frames without clipping.

    Channels are squared separately, avoiding stereo phase cancellation. dBFS
    uses amplitude 1.0 as reference; zero/below-floor values use an explicit
    finite floor for JSON reports. Nearzero is a fraction of channel samples.
    Rolling windows include every possible whole window, or the whole interval
    when shorter than the configured window. No perceptual inference is made.
    """
    rate = _audio(audio, sample_rate)
    if not _number(start) or not _number(end) or not 0 <= start < end <= len(audio) / rate:
        raise ValueError("Timestamp interval must be finite and wholly inside PCM.")
    if not _number(nearzero_threshold) or nearzero_threshold <= 0 or not _number(dbfs_floor) or dbfs_floor >= 0:
        raise ValueError("Positive nearzero threshold and negative dBFS floor required.")
    if not _number(rolling_seconds) or rolling_seconds <= 0:
        raise ValueError("Positive finite rolling window required.")
    first, last = math.floor(start * rate), math.ceil(end * rate)
    selected = audio[first:last].astype(np.float64, copy=False)
    squared = selected * selected
    if not np.isfinite(squared).all():
        raise ValueError("PCM magnitude overflows squared amplitude measurement.")
    rms = math.sqrt(float(np.mean(squared)))
    peak = float(np.max(np.abs(selected)))
    energy = squared if selected.ndim == 1 else np.mean(squared, axis=1)
    window = min(len(energy), max(1, round(rate * rolling_seconds)))
    cumulative = np.concatenate(([0.0], np.cumsum(energy, dtype=np.float64)))
    rolling_energy = np.maximum(0, (cumulative[window:] - cumulative[:-window]) / window)
    return {
        "start_frame": first, "end_frame": last, "frames": last - first,
        "rms_dbfs": _db(rms, dbfs_floor), "peak_dbfs": _db(peak, dbfs_floor),
        "nearzero_fraction": float(np.mean(np.abs(selected) < nearzero_threshold)),
        "dbfs_floor_applied": rms <= 10 ** (dbfs_floor / 20) or peak <= 10 ** (dbfs_floor / 20),
        "rolling_min_rms_dbfs": _db(math.sqrt(float(np.min(rolling_energy))), dbfs_floor),
        "rolling_max_rms_dbfs": _db(math.sqrt(float(np.max(rolling_energy))), dbfs_floor),
        "definitions": {
            "quantity": "digital amplitude, not perceived loudness or musical energy",
            "frame_selection": "floor(start * rate) through ceil(end * rate), exclusive end",
            "rms_channels": "mean squared channel samples; no channel cancellation",
            "nearzero_threshold": float(nearzero_threshold), "nearzero_comparison": "absolute sample < threshold",
            "dbfs_reference_amplitude": 1.0, "dbfs_floor": float(dbfs_floor),
            "rolling_seconds": float(rolling_seconds), "rolling_window_frames": window,
        },
    }


def _absolute_silence(description):
    if not isinstance(description, str):
        return False
    text = description.lower()
    # A wide finding range is not necessarily the claimed duration of a gap.
    if re.search(r"\b(brief|short|momentary|intermittent|possible|possibly|may|might|not|no silence)\b", text):
        return False
    return bool(re.search(
        r"\b(complete|total|absolute|sustained|pure)\s+silence\b|"
        r"\b(completely|totally|entirely)\s+silent\b|"
        r"\b(silence|silent)\s+(throughout|the whole|for the entire)\b|\bdead air\b", text
    ))


def annotate_report(report, audio, sample_rate, *, silence_rms_threshold_dbfs=-50.0, silence_nearzero_fraction=.9, nearzero_threshold=1e-4):
    """Copy findings and append evidence, without changing text or uncertainty.

    Contradiction is not a verdict that an edit is good, nor proof that no local
    gap exists. Malformed/out-of-range finding timestamps remain unmeasurable.
    Caller must select the correct clip PCM for each report; no A/B selection is
    inferred here. Thresholds are conservative technical definitions, not
    calibrated professional acceptance criteria.
    """
    _audio(audio, sample_rate)
    if not isinstance(report, dict) or not isinstance(report.get("findings"), list) or any(not isinstance(f, dict) for f in report["findings"]):
        raise ValueError("Report requires a list of finding objects.")
    if not _number(silence_rms_threshold_dbfs) or not _number(silence_nearzero_fraction) or not 0 <= silence_nearzero_fraction <= 1:
        raise ValueError("Finite RMS threshold and fraction in [0, 1] required.")
    output = copy.deepcopy(report)
    for finding in output["findings"]:
        evidence = {
            "status": "measurement_only", "silence_claim_contradicted": None,
            "scope": "signal amplitude only; no professional or musical verdict",
            "contradiction_rule": {
                "requires": "explicit interval-wide silence claim on timing_gap finding",
                "rms_greater_than_dbfs": float(silence_rms_threshold_dbfs),
                "nearzero_fraction_less_than": float(silence_nearzero_fraction),
            },
        }
        try:
            measurement = measure_interval(audio, sample_rate, finding.get("start_seconds"), finding.get("end_seconds"), nearzero_threshold=nearzero_threshold)
        except ValueError as error:
            evidence.update(status="unmeasurable", reason=str(error))
        else:
            evidence["measurement"] = measurement
            if finding.get("issue_type") == "timing_gap" and _absolute_silence(finding.get("description")):
                evidence["silence_claim_contradicted"] = bool(
                    measurement["rms_dbfs"] > silence_rms_threshold_dbfs
                    and measurement["nearzero_fraction"] < silence_nearzero_fraction
                )
        finding["technical_evidence"] = evidence
    return output
