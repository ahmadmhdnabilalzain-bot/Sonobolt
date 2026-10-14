"""Prospective spectral concentration only; no onset, beat or clock inference."""
from fractions import Fraction
import json

import numpy as np


RATE = 44100
WINDOWS = (256, 512)
HOP = 22
RADIUS = 1024
MAX_WIDTH = 44
MAX_BYTES = 8388608


def _rational(value):
    value = Fraction(value)
    return [value.numerator, value.denominator]


def _exact(value):
    if type(value) is int or type(value) is Fraction:
        return Fraction(value)
    raise ValueError("Original coordinates must be exact integers or Fraction values.")


def _window(size):
    k = np.arange(size, dtype=np.float64)
    values = (1 - np.cos(2 * np.pi * k / (size - 1))) / 2
    return values / np.sqrt(np.sum(values * values))


def _median(values, axis=0):
    ordered = np.sort(values, axis=axis)
    size = ordered.shape[axis]
    if size % 2:
        return np.take(ordered, size // 2, axis=axis)
    lower = np.take(ordered, size // 2 - 1, axis=axis)
    upper = np.take(ordered, size // 2, axis=axis)
    # Algebraic arithmetic mean; avoid overflow of lower+upper for powers.
    return lower + (upper - lower) / 2


def _spectral_curve(pcm, center, size, window):
    half = Fraction(size - 1, 2)
    lo, hi = Fraction(center - RADIUS), Fraction(center + RADIUS)
    first = max(0, -(-(lo - half) // HOP))
    last = (hi - half) // HOP
    starts = [i * HOP for i in range(first, last + 1)
              if i * HOP + size <= len(pcm)]
    if len(starts) < 3:
        return None
    with np.errstate(over="ignore", invalid="ignore"):
        blocks = np.stack([pcm[start:start + size] for start in starts])
        spectrum = np.fft.rfft(blocks * window[None, :, None], axis=1, norm="backward")[:, 1:, :]
        powers = spectrum.real * spectrum.real + spectrum.imag * spectrum.imag
        baseline = _median(powers, axis=0)
        excess = np.maximum(powers - baseline[None, :, :], 0).sum(axis=(1, 2))
    if not np.isfinite(powers).all() or not np.isfinite(baseline).all() or not np.isfinite(excess).all():
        return None
    return {
        "window_frames": size, "hop_frames": HOP,
        "window_energy": float(np.sum(window * window)),
        "bin_indices": list(range(1, size // 2 + 1)),
        "bin_baseline_by_channel": baseline.T.tolist(),
        "curve": [{"start_frame": start, "last_frame": start + size - 1,
                   "center_frame": _rational(start + half), "excess": float(value)}
                  for start, value in zip(starts, excess)],
    }


def plateau_candidates(curve):
    """All strict local maxima and clipped edge runs, including rejected ties."""
    if len(curve) < 3:
        raise ValueError("At least three original curve rows are required.")
    values = np.asarray([row["excess"] for row in curve], dtype=np.float64)
    if not np.isfinite(values).all() or (values < 0).any():
        raise ValueError("Curve values must be finite and nonnegative.")
    centers = [Fraction(*row["center_frame"]) for row in curve]
    if any(b <= a for a, b in zip(centers, centers[1:])):
        raise ValueError("Original curve centers must be strictly ordered.")
    baseline = float(_median(values))
    rows = []
    start = 0
    while start < len(values):
        end = start
        while end + 1 < len(values) and values[end + 1] == values[start]:
            end += 1
        left = float(values[start - 1]) if start else None
        right = float(values[end + 1]) if end + 1 < len(values) else None
        peak = float(values[start])
        two_sided = left is not None and right is not None
        maximum = two_sided and left < peak and right < peak
        if maximum or not two_sided:
            excess = peak - baseline
            admitted = (maximum and peak > 0 and excess > 0
                        and 4 * Fraction(excess) >= Fraction(peak))
            rows.append({"first_frame": _rational(centers[start]),
                         "last_frame": _rational(centers[end]),
                         "peak_excess": peak, "scalar_baseline": baseline,
                         "absolute_excess": excess,
                         "left_excess": left, "right_excess": right,
                         "two_sided_strict_maximum": bool(maximum),
                         "admitted": bool(admitted), "retained": False,
                         "rejection": None if admitted else "edge_or_nonpositive_or_weak_support"})
        start = end + 1
    admitted_excess = [row["absolute_excess"] for row in rows if row["admitted"]]
    maximum = max(admitted_excess) if admitted_excess else None
    for row in rows:
        if row["admitted"]:
            row["retained"] = 10 * Fraction(row["absolute_excess"]) >= 9 * Fraction(maximum)
            row["rejection"] = None if row["retained"] else "below_fixed_top_excess"
    return {"scalar_baseline": baseline, "maximum_admitted_excess": maximum, "candidates": rows}


def summarize_candidates(scales):
    if [row["window_frames"] for row in scales] != list(WINDOWS):
        raise ValueError("Both original resolutions must be present in order.")
    retained = [[row for row in scale["candidates"] if row["retained"]] for scale in scales]
    counts = [len(rows) for rows in retained]
    if any(not rows for rows in retained):
        return {"status": "missing_scale_candidates_unknown", "location_interval": None,
                "retained_plateau_counts": counts}
    lo = min(Fraction(*row["first_frame"]) for rows in retained for row in rows)
    hi = max(Fraction(*row["last_frame"]) for rows in retained for row in rows)
    return {"status": "narrow_spectral_concentration" if hi - lo <= MAX_WIDTH else "broad_location_unknown",
            "location_interval": [_rational(lo), _rational(hi)],
            "location_width_frames": _rational(hi - lo),
            "retained_plateau_counts": counts, "unique_attack": "unknown",
            "calibrated_error_bound": False}


def observe_locations(pcm, reported_native_frames, sample_rate_hz=RATE):
    """Return complete observations; reference envelope centers are not inputs."""
    if type(sample_rate_hz) is not int or sample_rate_hz != RATE:
        raise ValueError("Only native44100 observations are admitted.")
    pcm = np.asarray(pcm)
    if pcm.ndim != 2 or pcm.shape[1] != 2 or not len(pcm) or pcm.dtype.kind != "f":
        raise ValueError("Nonempty floating stereo PCM is required.")
    if not isinstance(reported_native_frames, (list, tuple)) or not reported_native_frames:
        raise ValueError("A complete original reported coordinate list is required.")
    points = [_exact(point) for point in reported_native_frames]
    if points[0] < 0 or any(b <= a for a, b in zip(points, points[1:])):
        raise ValueError("Reported coordinates must be nonnegative and strictly ordered.")
    pcm = pcm.astype(np.float64, copy=False)
    finite = bool(np.isfinite(pcm).all())
    windows = {size: _window(size) for size in WINDOWS}
    events = []
    half = Fraction(WINDOWS[-1] - 1, 2)
    for index, point in enumerate(points):
        center = round(point)
        event = {"index": index, "reported_native_frame": _rational(point),
                 "rounded_report_center": center,
                 "rounding_residual": _rational(Fraction(center) - point),
                 "neighborhood": [center - RADIUS, center + RADIUS],
                 "scales": [], "location_interval": None}
        lo, hi = center - RADIUS - half, center + RADIUS + half
        if lo < 0 or hi > len(pcm) - 1:
            event["status"] = "source_support_outside_unknown"
        elif lo == 0 or hi == len(pcm) - 1:
            event["status"] = "source_boundary_touch_unknown"
        elif not finite:
            event["status"] = "nonfinite_source_unknown"
        else:
            scales = []
            for size in WINDOWS:
                scale = _spectral_curve(pcm, center, size, windows[size])
                if scale is None:
                    break
                scales.append({**scale, **plateau_candidates(scale["curve"])})
            if len(scales) != len(WINDOWS):
                event["status"] = "incomplete_or_nonfinite_spectrum_unknown"
            else:
                event.update(scales=scales, **summarize_candidates(scales))
        events.append(event)
    record = {"schema": "spectral-excess-location-observation-v1",
              "status": "measured_not_a_clock", "sample_rate_hz": RATE, "channels": 2,
              "native_frames": len(pcm), "reported_event_count": len(points), "events": events,
              "all_events_narrow": all(e["status"] == "narrow_spectral_concentration" for e in events),
              "clock_activation": False, "beat_truth": "unknown", "metrical_unit": "unknown",
              "onset_time": "unknown", "phrase": "unknown", "calibrated_error_bound": False}
    encoded = json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    if len(encoded) > MAX_BYTES:
        raise ValueError("Complete observation exceeds fixed metadata budget; nothing accepted.")
    return record
