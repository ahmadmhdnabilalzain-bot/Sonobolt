"""Prospective acoustic-location observations; never a replacement beat clock.

The caller admits the original PCM/report before this numerical module is used.
All locations, including unknowns and competing peaks, remain observations.
"""
from fractions import Fraction
from itertools import product
import math

import numpy as np


SAMPLE_RATE = 44100
WINDOWS = (45, 89, 177)
RADIUS = 1024
MAX_LOCATION_WIDTH = 44


def rational(value):
    value = Fraction(value)
    return [value.numerator, value.denominator]


def prepare_power(pcm):
    """Keep channel power, native coordinates and complete centered supports."""
    pcm = np.asarray(pcm)
    if pcm.ndim != 2 or pcm.shape[1] != 2 or pcm.shape[0] == 0:
        raise ValueError('Two nonempty native PCM channels are required.')
    if pcm.dtype.kind != 'f':
        raise ValueError('PCM must have floating sample values.')
    frames = int(pcm.shape[0])
    result = {'frames': frames, 'finite': False, 'means': {}}
    if not np.isfinite(pcm).all():
        return result
    with np.errstate(over='ignore', invalid='ignore'):
        power = np.mean(np.square(pcm.astype(np.float64)), axis=1)
        prefix = np.concatenate((np.zeros(1), np.cumsum(power, dtype=np.float64)))
    if not np.isfinite(power).all() or not np.isfinite(prefix).all():
        return result
    means = {}
    for window in WINDOWS:
        values = np.full(frames, np.nan, dtype=np.float64)
        half = window // 2
        if frames >= window:
            values[half:frames-half] = (prefix[window:] - prefix[:-window]) / window
        means[window] = values
    result.update(finite=True, means=means)
    return result


def plateau_candidates(values, *, first_frame):
    """All maxima/edge plateaus, with two-sided and ranking decisions retained."""
    values = np.asarray(values, dtype=np.float64)
    if values.ndim != 1 or values.size < 3 or not np.isfinite(values).all() or (values < 0).any():
        raise ValueError('A complete finite one-dimensional neighborhood is required.')
    baseline = float(np.median(values))
    rows = []
    start = 0
    while start < len(values):
        end = start
        while end + 1 < len(values) and values[end + 1] == values[start]:
            end += 1
        left = float(values[start-1]) if start else None
        right = float(values[end+1]) if end + 1 < len(values) else None
        peak = float(values[start])
        two_sided = left is not None and right is not None
        maximum = two_sided and left < peak and right < peak
        if maximum or not two_sided:
            excess = peak - baseline
            support = maximum and peak > 0 and excess > 0 and 4 * excess >= peak
            reason = (None if support else 'no_two_in_neighborhood_lower_neighbors'
                      if not two_sided else 'nonpositive_or_weak_normalized_support')
            rows.append({'first_frame': first_frame + start, 'last_frame': first_frame + end,
                         'peak_power': peak, 'baseline_power': baseline,
                         'absolute_excess': excess,
                         'normalized_prominence': excess / peak if peak > 0 else None,
                         'left_power': left, 'right_power': right,
                         'two_sided_strict_maximum': bool(maximum),
                         'admitted': bool(support), 'retained': False, 'rejection': reason})
        start = end + 1
    admitted = [r['absolute_excess'] for r in rows if r['admitted']]
    maximum = max(admitted) if admitted else None
    for row in rows:
        if row['admitted']:
            row['retained'] = 10 * row['absolute_excess'] >= 9 * maximum
            row['rejection'] = None if row['retained'] else 'below_fixed_top_absolute_excess'
    return {'baseline_power': baseline, 'maximum_admitted_excess': maximum, 'candidates': rows}


def summarize_scales(scales):
    """One bounding interval across ALL scales/candidates; no chosen cluster."""
    if [s['window_frames'] for s in scales] != list(WINDOWS):
        raise ValueError('All fixed scales are required in their original order.')
    retained = [[r for r in s['candidates'] if r['retained']] for s in scales]
    if any(not rows for rows in retained):
        return {'status': 'missing_scale_candidates_unknown', 'location_interval': None,
                'descriptive_midpoint': None, 'plateau_counts': [len(r) for r in retained]}
    lo = min(r['first_frame'] for rows in retained for r in rows)
    hi = max(r['last_frame'] for rows in retained for r in rows)
    return {'status': 'narrow_location_observation' if hi-lo <= MAX_LOCATION_WIDTH else 'broad_location_unknown',
            'location_interval': [lo, hi], 'location_width_frames': hi-lo,
            'descriptive_midpoint': rational(Fraction(lo+hi, 2)),
            'plateau_counts': [len(r) for r in retained],
            'unique_physical_attack': 'unknown', 'calibrated_error_bound': False}


def observe_neighborhood(prepared, center):
    if type(center) is not int:
        raise ValueError('Native neighborhood center must be an integer.')
    frames = prepared['frames']
    base = {'center_frame': center, 'neighborhood': [center-RADIUS, center+RADIUS],
            'source_frames': frames, 'scales': [], 'location_interval': None,
            'descriptive_midpoint': None}
    lo, hi = center-RADIUS-WINDOWS[-1]//2, center+RADIUS+WINDOWS[-1]//2
    if lo < 0 or hi >= frames:
        return {**base, 'status': 'source_support_outside_unknown'}
    if lo == 0 or hi == frames-1:
        return {**base, 'status': 'source_boundary_touch_unknown'}
    if not prepared['finite']:
        return {**base, 'status': 'nonfinite_source_power_unknown'}
    scales = []
    for window in WINDOWS:
        values = prepared['means'][window][center-RADIUS:center+RADIUS+1]
        scale = plateau_candidates(values, first_frame=center-RADIUS)
        scales.append({'window_frames': window,
                       'complete_source_support': [center-RADIUS-window//2, center+RADIUS+window//2],
                       **scale})
    return {**base, 'scales': scales, **summarize_scales(scales)}


def midpoint_comparison(left, right, midpoint):
    """Cross-neighborhood comparison uses original power units at each scale."""
    result = {'status': 'comparison_unknown', 'possible_subdivision_warning': None, 'scales': [],
              'alias_absence_proved': False, 'metrical_unit': 'unknown'}
    if (left['status'] != 'narrow_location_observation' or
            right['status'] != 'narrow_location_observation'):
        return {**result, 'reason': 'unknown_endpoint_location'}
    ml, mh = midpoint['neighborhood']
    if any(max(ml, e['neighborhood'][0]) <= min(mh, e['neighborhood'][1]) for e in (left, right)):
        return {**result, 'reason': 'inclusive_neighborhood_overlap'}
    if any([s['window_frames'] for s in e['scales']] != list(WINDOWS) for e in (left, right, midpoint)):
        return {**result, 'reason': 'unavailable_midpoint_support'}
    rows = []
    for l, r, m in zip(left['scales'], right['scales'], midpoint['scales']):
        if l['window_frames'] != r['window_frames'] or l['window_frames'] != m['window_frames']:
            raise ValueError('Midpoint scale association differs.')
        dl, dr, dm = (x['maximum_admitted_excess'] for x in (l, r, m))
        if dl is None or dr is None or not all(math.isfinite(x) and x > 0 for x in (dl, dr)):
            return {**result, 'reason': 'invalid_endpoint_power'}
        if dm is not None and (not math.isfinite(dm) or dm <= 0):
            return {**result, 'reason': 'invalid_midpoint_power'}
        weaker = min(dl, dr)
        comparable = dm is not None and 10 * dm >= 9 * weaker
        rows.append({'window_frames': l['window_frames'], 'left_excess': dl, 'right_excess': dr,
                     'midpoint_excess': dm, 'midpoint_to_weaker_ratio': dm/weaker if dm is not None else None,
                     'comparable': bool(comparable), 'no_candidate_is_not_absence': dm is None})
    return {**result, 'status': 'compared_fixed_energy_rule', 'scales': rows,
            'possible_subdivision_warning': any(r['comparable'] for r in rows)}


def observe_pcm(pcm, *, reported_seconds, reported_bpm, sample_rate_hz=SAMPLE_RATE):
    """No labels, selected alias, target clock, source name or score are inputs."""
    if sample_rate_hz != SAMPLE_RATE:
        raise ValueError('The prospective observer admits only native44100 PCM.')
    if isinstance(reported_bpm, bool) or not math.isfinite(reported_bpm) or reported_bpm <= 0:
        raise ValueError('The original positive finite estimated BPM is required.')
    if not isinstance(reported_seconds, (list, tuple)) or not reported_seconds:
        raise ValueError('The complete nonempty original report event list is required.')
    original = []
    for value in reported_seconds:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            raise ValueError('Invalid original report coordinate.')
        point = Fraction(str(value)) * SAMPLE_RATE
        if original and point <= original[-1]:
            raise ValueError('Original report events must be strictly ordered.')
        original.append(point)
    prepared = prepare_power(pcm)
    events = []
    for index, point in enumerate(original):
        center = round(point)
        events.append({'index': index, 'reported_seconds': reported_seconds[index],
                       'reported_native_frame': rational(point),
                       'native_rounding_residual': rational(Fraction(center)-point),
                       **observe_neighborhood(prepared, center)})
    collisions = []
    for i, (left, right) in enumerate(zip(events, events[1:])):
        if left['location_interval'] and right['location_interval'] and left['location_interval'][1] >= right['location_interval'][0]:
            collisions.append([i, i+1])
    mids = []
    for i, (a, b) in enumerate(zip(original, original[1:])):
        point = (a+b)/2
        mid = observe_neighborhood(prepared, round(point))
        mids.append({'left_index': i, 'right_index': i+1, 'original_midpoint': rational(point),
                     'native_rounding_residual': rational(Fraction(round(point))-point),
                     'observation': mid, 'comparison': midpoint_comparison(events[i], events[i+1], mid)})
    return {'schema': 'native-acoustic-location-observation-v1', 'status': 'measured_not_a_clock',
            'sample_rate_hz': SAMPLE_RATE, 'channels': 2, 'native_frames': prepared['frames'],
            'reported_bpm_unchanged': reported_bpm, 'reported_event_count': len(original),
            'events': events, 'midpoints': mids, 'overlapping_location_pairs': collisions,
            'complete_ordered_narrow_locations': not collisions and all(e['status']=='narrow_location_observation' for e in events),
            'clock_activation': False, 'beat_truth': 'unknown', 'metrical_unit': 'unknown', 'phrase': 'unknown',
            'phase_precision_validated': False, 'localization_intervals_are_calibrated_error_bounds': False}


def interval_rate_envelope(source_intervals, output_gaps):
    """Exact conditional bounds; intervals are not certified true-event bounds.

    An adjacent secant difference is affine in its three source coordinates,
    hence its extrema occur at endpoint corners of their rectangular domains.
    This diagnostic applies strict5% bounds without a raster allowance. It does
    not create a clock, change any report, or activate the existing route.
    """
    if len(source_intervals) < 2 or len(output_gaps) != len(source_intervals)-1:
        raise ValueError('Interval/output-gap cardinality differs.')
    if any(len(row) != 2 or any(type(x) is not int for x in row) or row[0] < 0 or row[1] < row[0]
           for row in source_intervals):
        raise ValueError('Original source intervals must be ordered nonnegative integer bounds.')
    if any(type(gap) is not int or gap <= 0 for gap in output_gaps):
        raise ValueError('Actual output intervals must be positive integer frames.')
    result = {'source_intervals_original': [list(x) for x in source_intervals],
              'output_gaps_original': list(output_gaps), 'speed_ranges': [], 'adjacent_jump_bounds': [],
              'bounds': {'minimum_speed':[19,20], 'maximum_speed':[21,20], 'maximum_adjacent_jump':[1,200]},
              'clock_activation':False, 'true_event_error_bounds_proved':False}
    if any(a[1] >= b[0] for a,b in zip(source_intervals,source_intervals[1:])):
        return {**result, 'constraint_status':'overlap_unknown'}
    safe = True
    for left,right,gap in zip(source_intervals,source_intervals[1:],output_gaps):
        low,high = Fraction(right[0]-left[1],gap), Fraction(right[1]-left[0],gap)
        result['speed_ranges'].append({'minimum':rational(low), 'maximum':rational(high)})
        safe = safe and low >= Fraction(19,20) and high <= Fraction(21,20)
    for index in range(len(source_intervals)-2):
        corners = []
        for a,b,c in product(*source_intervals[index:index+3]):
            jump = Fraction(c-b,output_gaps[index+1])-Fraction(b-a,output_gaps[index])
            corners.append((abs(jump), (a,b,c), jump))
        maximum,corner,signed = max(corners, key=lambda row:(row[0], row[1]))
        result['adjacent_jump_bounds'].append({'maximum_absolute':rational(maximum),
                                               'endpoint_corner':list(corner), 'signed_at_corner':rational(signed)})
        safe = safe and maximum <= Fraction(1,200)
    return {**result, 'constraint_status': 'all_interval_points_within_declared_bounds' if safe else 'counterexample'}
