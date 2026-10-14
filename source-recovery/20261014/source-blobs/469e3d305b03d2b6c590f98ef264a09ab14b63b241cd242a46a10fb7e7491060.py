"""Original-coordinate descriptions; no decoder, labels-to-prediction or fitting API."""
from bisect import bisect_left, bisect_right
from fractions import Fraction
import math

IDS = ('02', '03', '04', '05', '06', '15', '16', '23')
RATE, FPS = 44100, 50


def rational(value):
    value = Fraction(value)
    return {'numerator': value.numerator, 'denominator': value.denominator}


def times(values, duration):
    if not isinstance(values, (list, tuple)) or len(values) > 10000:
        raise ValueError('Bounded chronological original events required')
    converted = []
    for value in values:
        if isinstance(value, Fraction):
            q = value
        elif type(value) in (int, float) and math.isfinite(value):
            q = Fraction(str(value))
        else:
            raise ValueError('Finite original time required')
        if q < 0 or q > duration or converted and q <= converted[-1]:
            raise ValueError('Original times exceed capacity or are not chronological')
        converted.append(q)
    return tuple(converted)


def nearest_rows(values, other):
    rows = []
    for index, value in enumerate(values):
        k = bisect_left(other, value)
        candidates = [j for j in (k-1, k) if 0 <= j < len(other)]
        distance = min((abs(value-other[j]) for j in candidates), default=None)
        chosen = [j for j in candidates if abs(value-other[j]) == distance]
        rows.append({'index': index, 'time_seconds': rational(value),
                     'nearest': [{'other_index': j, 'other_time_seconds': rational(other[j]),
                                  'value_minus_other_seconds': rational(value-other[j])}
                                 for j in chosen],
                     'status': 'known' if chosen else 'unknown_empty_other'})
    return rows


def describe_events(reference, predictions, duration, score):
    duration = Fraction(duration)
    if duration <= 0:
        raise ValueError('Positive original native duration required')
    refs, preds = times(reference, duration), times(predictions, duration)
    tolerance = Fraction(7, 100)
    matches = []; i = j = 0
    while i < len(refs) and j < len(preds):
        residual = preds[j]-refs[i]
        if residual < -tolerance:
            j += 1
        elif residual > tolerance:
            i += 1
        else:
            matches.append({'reference_index': i, 'prediction_index': j,
                            'residual_seconds': rational(residual)})
            i += 1; j += 1
    original = score(refs, preds)
    if (original['true_positive'] != len(matches) or original['reference_count'] != len(refs)
            or original['prediction_count'] != len(preds)
            or original['tolerance_seconds'] != '7/100'
            or original['matching'] != 'chronological_earliest_feasible_one_to_one'):
        raise ValueError('Original score and unchanged match assignments disagree')
    phase = []
    for index, value in enumerate(refs):
        k = bisect_right(preds, value)-1
        if 0 <= k < len(preds)-1:
            row = {'status': 'bracketed', 'left_prediction_index': k,
                   'right_prediction_index': k+1,
                   'fraction': rational((value-preds[k])/(preds[k+1]-preds[k]))}
        elif preds and value == preds[-1]:
            row = {'status': 'final_endpoint_no_following_interval',
                   'left_prediction_index': len(preds)-1, 'right_prediction_index': None,
                   'fraction': None}
        else:
            row = {'status': 'unknown_no_bracketing_interval',
                   'left_prediction_index': None, 'right_prediction_index': None,
                   'fraction': None}
        phase.append({'reference_index': index, 'time_seconds': rational(value), **row})
    def intervals(events):
        return [{'first_index': k, 'last_index': k+1, 'start_seconds': rational(a),
                 'end_seconds': rational(b), 'duration_seconds': rational(b-a)}
                for k, (a, b) in enumerate(zip(events, events[1:]))]
    thirds = []
    for k in range(3):
        low, high = duration*k/3, duration*(k+1)/3
        def in_region(value):
            return low <= value and (value <= high if k == 2 else value < high)
        thirds.append({'index': k, 'start_seconds': rational(low), 'end_seconds': rational(high),
                       'right_endpoint_inclusive': k == 2,
                       'reference_indices': [i for i, t in enumerate(refs) if in_region(t)],
                       'prediction_indices': [i for i, t in enumerate(preds) if in_region(t)]})
    return {'original_scores': original, 'matches': matches,
            'prediction_nearest': nearest_rows(preds, refs),
            'reference_nearest': nearest_rows(refs, preds),
            'reference_phase': phase, 'reference_intervals': intervals(refs),
            'prediction_intervals': intervals(preds), 'native_thirds': thirds,
            'reference_nearest_sign': 'reference_minus_prediction',
            'prediction_nearest_sign': 'prediction_minus_reference',
            'origin_or_phase_diagnosis': 'unknown', 'provider_qualification': 'unknown'}


def validate_saved_clock(capacity, prediction, logits):
    native = capacity['native_clock']
    frames = native['frames']
    if (type(frames) is not int or not 4096 <= frames <= RATE*1200
            or native.get('sample_rate_hz') != RATE or native.get('channels') != 2
            or capacity.get('status') != 'capacity_complete'
            or prediction.get('status') != 'prediction_complete'
            or prediction.get('native_clock') != native or logits.get('native_clock') != native
            or capacity.get('source_reference') != prediction.get('source_reference')
            or logits.get('source_reference') != prediction.get('source_reference')
            or logits.get('model_reference') != prediction.get('model_reference')
            or logits.get('fps') != FPS or logits.get('analysis_sample_rate_hz') != 22050
            or type(logits.get('actual_analysis_samples')) is not int
            or logits['actual_analysis_samples'] != (frames+1)//2
            or logits.get('feature_clock') != 'official frame k at k/50 seconds; no duration-ratio fit'):
        raise ValueError('Original saved source/native/analysis clock contradiction')
    beat, down = logits.get('beat_logits'), logits.get('downbeat_logits')
    if (not isinstance(beat, list) or not isinstance(down, list)
            or len(beat) != len(down) or len(beat) != 1 + logits['actual_analysis_samples']//441
            or not 0 < len(beat) <= 60001
            or any(type(x) not in (int, float) or not math.isfinite(x) for x in beat+down)):
        raise ValueError('Original saved finite logit extent differs')
    duration = Fraction(frames, RATE)
    # Raw official output can reach its padding tail. Preserve it; only the
    # original previously recorded native projection belongs to scored events.
    raw = prediction.get('raw_beats_seconds')
    if not isinstance(raw, list) or len(raw) > 10000:
        raise ValueError('Original raw emitted events required')
    raw_times = times(raw, Fraction(len(beat), FPS))
    projected = [v for v, t in zip(raw, raw_times) if t <= duration]
    if projected != prediction.get('beats_seconds'):
        raise ValueError('Original event projection changed')
    times(prediction['beats_seconds'], duration)
    return {'native_duration_seconds': rational(duration),
            'analysis_duration_seconds': rational(Fraction(logits['actual_analysis_samples'], 22050)),
            'analysis_minus_native_duration_seconds': rational(Fraction(logits['actual_analysis_samples'], 22050)-duration),
            'logit_count': len(beat), 'original_input_pcm_equality': 'not_measured',
            'no_retiming': True}


def channel_features(samples, rate, bar):
    import numpy as np
    x = np.asarray(samples, dtype=np.float64)
    if (rate != RATE or x.ndim != 2 or x.shape[1] != 2
            or not 4096 <= len(x) <= RATE*1200 or not np.isfinite(x).all()):
        raise ValueError('Finite complete original native stereo samples required')
    channels = [bar.extract_features(x[:, k], rate) for k in range(2)]
    rows = []
    for left, right in zip(channels[0]['frames'], channels[1]['frames']):
        if left['center_frame'] != right['center_frame']:
            raise ValueError('Original channel feature centers differ')
        novelty = None if left['novelty'] is None or right['novelty'] is None else [
            (a+b)/2 for a, b in zip(left['novelty'], right['novelty'])]
        rows.append({'center_frame': left['center_frame'], 'novelty': novelty,
                     'channel_rms': [left['rms'], right['rms']]})
    return {'schema': 'artbeat-native-channel-diagnostic-features-v1',
            'sample_rate_hz': RATE, 'source_frames': len(x), 'channels': channels,
            'frames': rows, 'window_frames': 4096, 'hop_frames': 882,
            'feature_centers_are_onsets': False, 'musical_qualification': 'unknown'}


def event_support(values, logits, features, bar):
    duration = Fraction(features['source_frames'], RATE)
    values = times(values, duration)
    peak_tables = {head: bar.maxima(logits[head]) for head in ('beat_logits', 'downbeat_logits')}
    rows = []
    for event_index, t in enumerate(values):
        frame = t*FPS; lower = frame.numerator//frame.denominator
        k = lower if frame-lower <= Fraction(1, 2) else lower+1
        inside = all(0 <= j < len(logits['beat_logits']) and Fraction(j, FPS) <= duration
                     for j in (k-1, k, k+1))
        heads = {}
        for head, peaks in peak_tables.items():
            distances = [abs(Fraction(p['index'], FPS)-t) for p in peaks]
            smallest = min(distances, default=None)
            heads[head] = {
                'values': [logits[head][j] for j in (k-1, k, k+1)] if inside else None,
                'status': 'known' if inside else 'unknown_incomplete_native_neighborhood',
                'nearest_peaks': [{**p, 'peak_minus_event_seconds': rational(Fraction(p['index'], FPS)-t)}
                                  for p, distance in zip(peaks, distances) if distance == smallest]}
        per_channel = [bar.neighborhood(t*RATE, c['frames']) for c in features['channels']]
        acoustic = bar.neighborhood(t*RATE, features['frames'])
        rows.append({'event_index': event_index, 'time_seconds': rational(t),
                     'logit_index': k, 'logit_time_residual_seconds': rational(t-Fraction(k, FPS)),
                     'native_exact_frame': rational(t*RATE), 'heads': heads,
                     'acoustic_channels': per_channel, 'acoustic_mean': acoustic,
                     'acoustic_informative_bands': None if acoustic is None else [v > 0 for v in acoustic['mean']],
                     'provider_qualification': 'unknown'})
    return rows
