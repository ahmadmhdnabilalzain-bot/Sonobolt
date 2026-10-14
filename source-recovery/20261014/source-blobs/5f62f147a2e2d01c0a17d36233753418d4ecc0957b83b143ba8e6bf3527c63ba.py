"""Pure complete-interval consumer. No acoustic, solver or provider callbacks."""
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
import math


UNKNOWN_STATUSES = {
    "source_support_outside_unknown", "source_boundary_touch_unknown",
    "nonfinite_source_unknown", "incomplete_or_nonfinite_spectrum_unknown",
    "missing_scale_candidates_unknown",
}


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _integer(value):
    _require(type(value) is int, "An original integer field is malformed.")
    return value


def _fraction(pair):
    _require(isinstance(pair, list) and len(pair) == 2, "An original rational field is malformed.")
    numerator, denominator = map(_integer, pair)
    _require(denominator > 0, "A rational denominator must be positive.")
    result = Fraction(numerator, denominator)
    _require(pair == [result.numerator, result.denominator], "Original rational encoding is not canonical.")
    return result


def _number(value):
    _require(type(value) in (int, float) and math.isfinite(value), "A feature field must be finite, not bool.")
    return float(value)


def _encoded(value):
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    except (TypeError, ValueError) as error:
        raise ValueError("Observation must be complete finite JSON metadata.") from error


def _scale(scale, size, neighborhood):
    _require(_integer(scale["window_frames"]) == size and _integer(scale["hop_frames"]) == 22,
             "Wrong fixed spectral resolution.")
    curve = scale["curve"]
    _require(isinstance(curve, list) and len(curve) >= 3, "Complete original curve is unavailable.")
    values, centers = [], []
    half = Fraction(size - 1, 2)
    first = max(0, -(-(neighborhood[0] - half) // 22)) * 22
    last = ((neighborhood[1] - half) // 22) * 22
    _require(curve[0]["start_frame"] == first and curve[-1]["start_frame"] == last,
             "A clipped original curve population was substituted.")
    for index, row in enumerate(curve):
        start = _integer(row["start_frame"])
        center = _fraction(row["center_frame"])
        _require(start >= 0 and start % 22 == 0 and _integer(row["last_frame"]) == start + size - 1,
                 "Original spectral support/grid changed.")
        _require(center == start + Fraction(size - 1, 2) and neighborhood[0] <= center <= neighborhood[1],
                 "Original exact center left its report neighborhood.")
        if index:
            _require(start == curve[index - 1]["start_frame"] + 22, "Original curve row was omitted.")
        value = _number(row["excess"])
        _require(value >= 0, "Negative spectral excess is invalid.")
        values.append(value); centers.append(center)
    sorted_values = sorted(values)
    middle = len(values) // 2
    baseline = (sorted_values[middle] if len(values) % 2 else
                sorted_values[middle - 1] + (sorted_values[middle] - sorted_values[middle - 1]) / 2)
    _require(_number(scale["scalar_baseline"]) == baseline, "Original scalar baseline differs.")
    expected = []
    start = 0
    while start < len(values):
        end = start
        while end + 1 < len(values) and values[end + 1] == values[start]:
            end += 1
        left = values[start - 1] if start else None
        right = values[end + 1] if end + 1 < len(values) else None
        two_sided = left is not None and right is not None
        maximum = two_sided and left < values[start] and right < values[start]
        if maximum or not two_sided:
            excess = values[start] - baseline
            admitted = (maximum and values[start] > 0 and excess > 0
                        and 4 * Fraction(excess) >= Fraction(values[start]))
            expected.append((centers[start], centers[end], values[start], excess, left, right,
                             bool(maximum), bool(admitted)))
        start = end + 1
    rows = scale["candidates"]
    _require(isinstance(rows, list) and len(rows) == len(expected), "An original peak or edge row was omitted.")
    maxima = [entry[3] for entry in expected if entry[7]]
    maximum = max(maxima) if maxima else None
    recorded_maximum = scale["maximum_admitted_excess"]
    _require((recorded_maximum is None if maximum is None else
              recorded_maximum is not None and _number(recorded_maximum) == maximum),
             "Original admitted maximum changed.")
    retained, warnings = [], []
    for row, (lo, hi, peak, excess, left, right, strict, admitted) in zip(rows, expected):
        _require(_fraction(row["first_frame"]) == lo and _fraction(row["last_frame"]) == hi,
                 "Original candidate location changed.")
        _require(_number(row["peak_excess"]) == peak and _number(row["absolute_excess"]) == excess
                 and _number(row["scalar_baseline"]) == baseline, "Original candidate energy changed.")
        recorded_left = None if row["left_excess"] is None else _number(row["left_excess"])
        recorded_right = None if row["right_excess"] is None else _number(row["right_excess"])
        _require(recorded_left == left and recorded_right == right
                 and type(row["two_sided_strict_maximum"]) is bool
                 and row["two_sided_strict_maximum"] is strict, "Original peak neighborhood changed.")
        keep = admitted and 10 * Fraction(excess) >= 9 * Fraction(maximum)
        _require(type(row["admitted"]) is bool and row["admitted"] is admitted
                 and type(row["retained"]) is bool and row["retained"] is keep,
                 "Original peak retention was relabeled.")
        if keep:
            retained.append((lo, hi))
        if (not strict and (left is None or right is None) and maximum is not None
                and peak > 0 and excess > 0 and 4 * Fraction(excess) >= Fraction(peak)
                and 10 * Fraction(excess) >= 9 * Fraction(maximum)):
            warnings.append({"window_frames": size, "reason": "boundary_clipped_competitor_unknown",
                             "original_candidate": deepcopy(row)})
    return retained, warnings


def _consume_observation(observation):
    """Preserve all intervals/unknowns and every maximal usable original run.

    Broad complete intervals remain hypotheses. The wrapper separately invokes
    its genuine pinned solver; this module never chooses or fits a pulse train.
    """
    original = _encoded(observation)
    _require(len(original) <= 8388608, "Original observation exceeds its fixed metadata budget.")
    _require(observation["schema"] == "spectral-excess-location-observation-v1"
             and observation["status"] == "measured_not_a_clock", "Wrong original observation schema.")
    _require(_integer(observation["sample_rate_hz"]) == 44100 and _integer(observation["channels"]) == 2,
             "Wrong native observation geometry.")
    frames = _integer(observation["native_frames"])
    _require(frames > 0 and observation["clock_activation"] is False
             and observation["calibrated_error_bound"] is False, "Observation claims unsupported authority.")
    _require(all(observation[key] == "unknown" for key in ("beat_truth", "metrical_unit", "onset_time", "phrase")),
             "A caller cannot promote unknown musical truth.")
    source_events = observation["events"]
    _require(isinstance(source_events, list) and len(source_events) == _integer(observation["reported_event_count"])
             and source_events, "Original event denominator changed.")
    events = []
    previous_point = None
    for index, event in enumerate(source_events):
        point = _fraction(event["reported_native_frame"])
        center = _integer(event["rounded_report_center"])
        _require(_integer(event["index"]) == index and point >= 0
                 and (previous_point is None or point > previous_point), "Original event order changed.")
        _require(center == round(point) and _fraction(event["rounding_residual"]) == center - point
                 and event["neighborhood"] == [center - 1024, center + 1024], "Original report coordinates changed.")
        previous_point = point
        status = event["status"]
        _require(status in UNKNOWN_STATUSES | {"narrow_spectral_concentration", "broad_location_unknown"},
                 "Unknown feature status was relabeled.")
        warnings, retained, edges = [], [], []
        if event["scales"]:
            _require(center - 1024 - Fraction(511, 2) > 0
                     and center + 1024 + Fraction(511, 2) < frames - 1,
                     "Original complete source-window support is unavailable.")
            _require(len(event["scales"]) == 2, "Both original resolutions are required.")
            for scale, size in zip(event["scales"], (256, 512)):
                intervals, edge_warnings = _scale(scale, size, event["neighborhood"])
                retained.append(intervals); warnings.extend(edge_warnings)
                edges.extend({"window_frames": size, "original_candidate": deepcopy(row)}
                             for row in scale["candidates"]
                             if row["left_excess"] is None or row["right_excess"] is None)
        interval = event["location_interval"]
        if interval is not None:
            _require(len(retained) == 2 and all(retained), "An interval lacks original candidate support.")
            lo, hi = map(_fraction, interval)
            _require(lo == min(a for rows in retained for a, _ in rows)
                     and hi == max(b for rows in retained for _, b in rows), "A competing location was removed.")
            _require(_fraction(event["location_width_frames"]) == hi - lo
                     and status == ("narrow_spectral_concentration" if hi - lo <= 44 else "broad_location_unknown"),
                     "Feature width/status changed.")
            _require(lo >= 0 and hi < frames, "A location interval is outside the original source.")
        else:
            _require(status in UNKNOWN_STATUSES, "A located status has no interval.")
        events.append({"original_index": index, "reported_native_frame_original": deepcopy(event["reported_native_frame"]),
                       "feature_status_original": status, "location_interval_original": deepcopy(interval),
                       "edge_candidates_original": edges, "boundary_warnings": warnings,
                       "consumer_status": "complete_interval_hypothesis" if interval is not None and not warnings else "unavailable",
                       "reasons": (["boundary_clipped_competitor_unknown"] if warnings else
                                   [status] if interval is None else [])})
    # Both participants remain visible and unavailable; never bridge/delete one.
    for left, right in zip(events, events[1:]):
        if left["location_interval_original"] is not None and right["location_interval_original"] is not None:
            if _fraction(left["location_interval_original"][1]) >= _fraction(right["location_interval_original"][0]):
                for event in (left, right):
                    event["consumer_status"] = "unavailable"
                    event["reasons"].append("overlapping_or_reversed_location_intervals_unknown")
    runs, current = [], []
    for event in events + [{"consumer_status": "unavailable"}]:
        if event["consumer_status"] == "complete_interval_hypothesis":
            current.append(event)
        elif current:
            runs.append({"original_indices": [e["original_index"] for e in current],
                         "intervals_original": [deepcopy(e["location_interval_original"]) for e in current],
                         "solver_has_enough_events": len(current) >= 2})
            current = []
    _require(_encoded(observation) == original, "Original observation changed during pure consumption.")
    return {"schema": "spectral-observation-consumption-v1", "status": "observed_hypotheses_only",
            "observation_content_sha256": hashlib.sha256(original).hexdigest(),
            "digest_scope": "canonical_input_JSON_content_not_publication_bytes",
            "original_event_count": len(events), "events": events, "runs": runs,
            "feature_status_counts": {status: sum(e["feature_status_original"] == status for e in events)
                                      for status in sorted({e["feature_status_original"] for e in events})},
            "consumer_status_counts": {status: sum(e["consumer_status"] == status for e in events)
                                       for status in ("complete_interval_hypothesis", "unavailable")},
            "clock_activation": False, "beat_truth": "unknown", "metrical_unit": "unknown",
            "calibrated_error_bound": False, "outside_search_competitors": "unknown"}


def consume_observation(observation):
    _require(type(observation) is dict, "A complete original observation object is required.")
    try:
        return _consume_observation(observation)
    except (KeyError, TypeError, IndexError, OverflowError) as error:
        raise ValueError("Malformed complete original observation metadata.") from error
