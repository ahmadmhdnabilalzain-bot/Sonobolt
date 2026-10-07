"""Describe estimated pulse intervals and downbeat cycles without asserting meter."""
from bisect import bisect_left
from collections import Counter
import hashlib
import json
import math
from statistics import median

MAX_EVENTS = 24000
MATCH_TOLERANCE = .010
NUMERIC_TOLERANCE = 1e-12
END_TOLERANCE = .001


def _number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f'{label} must be finite numeric data.')
    return float(value)


def _events(values, duration, label):
    if not isinstance(values, (list, tuple)) or len(values) > MAX_EVENTS:
        raise ValueError(f'{label} must be a bounded timestamp sequence.')
    events = [_number(value, label) for value in values]
    if any(value < 0 or value > duration + END_TOLERANCE + NUMERIC_TOLERANCE for value in events):
        raise ValueError(f'{label} exceeds the declared source timeline tolerance.')
    if any(right <= left for left, right in zip(events, events[1:])):
        raise ValueError(f'{label} must be strictly increasing.')
    return events


def _reference(rhythm):
    result = {}
    for name in ('method', 'status', 'score_kind', 'checkpoint_sha256'):
        value = rhythm.get(name)
        if value is not None and (not isinstance(value, str) or len(value) > 4096):
            raise ValueError('Invalid pulse-reference provenance.')
        result[name] = value
    return result


def _anchors(beats, downbeats):
    rows = []
    last_assigned = -1
    for index, time in enumerate(downbeats):
        row = {'downbeat_index': index, 'time_seconds': time, 'status': 'unmatched',
               'pulse_index': None, 'pulse_time_seconds': None, 'offset_seconds': None,
               'nearest_pulse_index': None, 'reason': 'no_reference_pulses'}
        position = bisect_left(beats, time)
        choices = [item for item in (position - 1, position) if 0 <= item < len(beats)]
        if choices:
            choices.sort(key=lambda item: (abs(time - beats[item]), item))
            nearest = choices[0]
            distance = abs(time - beats[nearest])
            row.update(nearest_pulse_index=nearest, offset_seconds=time - beats[nearest])
            if distance > MATCH_TOLERANCE + NUMERIC_TOLERANCE:
                row['reason'] = 'outside_match_tolerance'
            elif len(choices) == 2 and abs(distance - abs(time - beats[choices[1]])) <= NUMERIC_TOLERANCE:
                row['reason'] = 'ambiguous_nearest_pulse'
            elif nearest <= last_assigned:
                row['reason'] = 'pulse_already_assigned_or_not_increasing'
            else:
                row.update(status='matched', pulse_index=nearest,
                           pulse_time_seconds=beats[nearest], reason=None)
                last_assigned = nearest
        rows.append(row)
    return rows


def observe_pulse_cycles(rhythm: dict, duration_seconds: float) -> dict:
    """Return bounded arithmetic observations, preserving unmatched reference events.

    Pulse counts describe the supplied beat sequence. Its physical beat unit,
    omissions and metrical interpretation are unknown to this observer.
    """
    if not isinstance(rhythm, dict):
        raise ValueError('Rhythm must be a dictionary.')
    duration = _number(duration_seconds, 'Duration')
    if not 0 < duration <= 1200:
        raise ValueError('Duration must be positive and at most 1200 seconds.')
    beats = _events(rhythm.get('beats_seconds', []), duration, 'Beats')
    downbeats = _events(rhythm.get('downbeats_seconds', []), duration, 'Downbeats')
    reference = _reference(rhythm)
    configuration = {'policy_version': 'pulse-cycles-1', 'max_events_per_sequence': MAX_EVENTS,
        'match_tolerance_seconds': MATCH_TOLERANCE, 'numeric_tolerance_seconds': NUMERIC_TOLERANCE,
        'source_end_tolerance_seconds': END_TOLERANCE,
        'matching_policy': 'Chronological nearest pulse within tolerance; ties unmatched; each pulse assigned once; no reassignment.',
        'cycle_policy': 'Only consecutive supplied downbeats with matched increasing anchors; never bridge an unmatched event.',
        'tempo_policy': '60 divided by observed pulse interval; physical pulse unit is unknown.',
        'dominance_policy': 'Most frequent observed pulse count; ties have no unique dominant count.'}
    payload = {'duration_seconds': duration, 'beats_seconds': beats,
               'downbeats_seconds': downbeats, 'reference': reference}
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, allow_nan=False,
                                     separators=(',', ':')).encode()).hexdigest()
    intervals = []
    for index, (first, last) in enumerate(zip(beats, beats[1:])):
        period = last - first
        rate = 60. / period
        if not math.isfinite(rate):
            raise ValueError('Pulse spacing is too small for finite tempo arithmetic.')
        intervals.append({'start_pulse_index': index, 'end_pulse_index': index + 1,
                          'start_seconds': first, 'end_seconds': last,
                          'duration_seconds': period, 'pulses_per_minute': rate})
    periods = [row['duration_seconds'] for row in intervals]
    summary = {'interval_count': len(periods), 'minimum_interval_seconds': min(periods) if periods else None,
               'maximum_interval_seconds': max(periods) if periods else None,
               'median_interval_seconds': median(periods) if periods else None,
               'pulses_per_minute_from_median_interval': 60. / median(periods) if periods else None}
    anchors = _anchors(beats, downbeats)
    cycles, skipped = [], []
    for first, last in zip(anchors, anchors[1:]):
        pair = {'start_downbeat_index': first['downbeat_index'],
                'end_downbeat_index': last['downbeat_index']}
        if first['status'] != 'matched' or last['status'] != 'matched':
            skipped.append({**pair, 'reason': 'unmatched_downbeat_endpoint',
                            'start_reason': first['reason'], 'end_reason': last['reason']})
            continue
        begin, end = first['pulse_index'], last['pulse_index']
        cycle_periods = periods[begin:end]
        cycles.append({**pair, 'start_pulse_index': begin, 'end_pulse_index': end,
            'start_seconds': beats[begin], 'end_seconds': beats[end],
            'duration_seconds': beats[end] - beats[begin],
            'observed_downbeat_duration_seconds': last['time_seconds'] - first['time_seconds'],
            'pulse_count': end - begin, 'pulse_intervals_seconds': cycle_periods,
            'minimum_pulse_interval_seconds': min(cycle_periods),
            'maximum_pulse_interval_seconds': max(cycle_periods)})
    counts = Counter(row['pulse_count'] for row in cycles)
    hypotheses = [{'pulse_count': count, 'cycle_count': frequency, 'fraction': frequency / len(cycles)}
                  for count, frequency in sorted(counts.items(), key=lambda item: (-item[1], item[0]))]
    maximum_frequency = max(counts.values(), default=0)
    tied = sorted(count for count, frequency in counts.items() if frequency == maximum_frequency)
    dominant = tied[0] if len(tied) == 1 else None
    reasons = []
    if len(beats) < 2:
        reasons.append('fewer_than_two_reference_pulses')
    if len(downbeats) < 2:
        reasons.append('fewer_than_two_downbeats')
    if not cycles:
        reasons.append('no_complete_adjacent_downbeat_cycle')
    reference_rate = summary['pulses_per_minute_from_median_interval']
    alternatives = []
    if reference_rate is not None:
        for factor in (.5, 1., 2.):
            rate = reference_rate * factor
            if not math.isfinite(rate):
                raise ValueError('Pulse-rate alternatives exceed finite arithmetic.')
            alternatives.append({'reference_rate_multiplier': factor, 'pulses_per_minute': rate})
    return {'status': 'measured_relative_to_reference' if cycles else 'unavailable',
        'interval_status': 'measured_relative_to_reference' if intervals else 'unavailable',
        'duration_seconds': duration, 'input_sha256': digest, 'reference': reference,
        'reference_overhang_seconds': max(0., max(beats + downbeats, default=0.) - duration),
        'configuration': configuration, 'score_kind': 'not_applicable',
        'method': 'Observed pulse intervals and unique nearest downbeat anchors; consecutive-anchor pulse-count summaries.',
        'intervals': intervals, 'interval_summary': summary, 'tempo_interpretations': alternatives,
        'downbeat_anchors': anchors, 'cycles': cycles, 'skipped_cycles': skipped,
        'pulse_count_hypotheses': hypotheses, 'dominant_pulse_count': dominant,
        'dominant_count_fraction': maximum_frequency / len(cycles) if dominant is not None else None,
        'tied_dominant_pulse_counts': tied if len(tied) > 1 else [], 'unavailable_reasons': reasons,
        'limits': ['Counts and rates depend on supplied estimated events; the physical beat unit is unknown.',
            'No time signature, bar, meter, groove, genre or intended tempo change is inferred.',
            'Missed/extra beats or downbeats can change counts without any musical meter change.',
            'A dominant fraction is a descriptive share of observed cycles, not a probability or confidence.',
            'Half/double rate alternatives expose ambiguity; they are not independently verified tempo estimates.',
            'Unmatched downbeats remain explicit; cycles across them are unavailable, not reconstructed.',
            'A single matched cycle is one observation and does not establish a stable repeating structure.',
            'Up to one millisecond of reference endpoint overhang is retained explicitly without clamping.']}


def validate_pulse_cycles(evidence, rhythm, duration_seconds):
    """Recompute bounded observations to validate source references and exact accounting."""
    if not isinstance(evidence, dict):
        raise ValueError('Pulse-cycle evidence must be a dictionary.')
    expected = observe_pulse_cycles(rhythm, duration_seconds)
    # JSON equality distinguishes booleans from numeric values and disallows NaN.
    try:
        actual = {key: evidence[key] for key in expected}
        encoded = json.dumps(actual, sort_keys=True, allow_nan=False, separators=(',', ':'))
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError('Incomplete or invalid pulse-cycle evidence.') from exc
    if encoded != json.dumps(expected, sort_keys=True, allow_nan=False, separators=(',', ':')):
        raise ValueError('Pulse-cycle evidence differs from its source rhythm or exact accounting.')
