"""Experimental saved-logit bar-cycle evidence; no annotation or provider API.

Imports are stdlib until numerical functions are invoked in the admitted cloud.
All timestamps remain original observations. Phase probes are never events.
"""
from bisect import bisect_left, bisect_right
from fractions import Fraction
import math

RATE, FPS, HOP, WINDOW = 44100, 50, 882, 4096
ORDER = ('minimal', 'joint_dbn', 'dbn2', 'dbn3', 'dbn4', 'dbn6')
GROUPS = {'minimal': None, 'joint_dbn': None, 'dbn2': 2,
          'dbn3': 3, 'dbn4': 4, 'dbn6': 6}
DEFAULTS = dict(min_bpm=55, max_bpm=215, num_tempi=60,
                transition_lambda=100, observation_lambda=16,
                threshold=.05, correct=True, num_threads=1, fps=FPS)


def finite(values, name):
    if not isinstance(values, list) or not 1 <= len(values) <= 60001:
        raise ValueError('Invalid bounded ' + name)
    if any(type(x) not in (int, float) or not math.isfinite(x) for x in values):
        raise ValueError('Nonfinite or nonnumeric ' + name)
    return values


def events(values):
    if not isinstance(values, list) or len(values) > 60001:
        raise ValueError('Invalid event sequence')
    if values:
        finite(values, 'events')
    if any(x < 0 for x in values) or any(a >= b for a, b in zip(values, values[1:])):
        raise ValueError('Events must be original chronological nonnegative times')
    return list(values)


def fraction(value):
    return Fraction.from_float(value) if isinstance(value, float) else Fraction(value)


def rational(value):
    return {'numerator': value.numerator, 'denominator': value.denominator}


def native(value):
    return fraction(value) * RATE


def maxima(values):
    """Strict interior plateau peaks, preserving original plateaus and values."""
    finite(values, 'logits')
    peaks = []; a = 0
    while a < len(values):
        b = a
        while b + 1 < len(values) and values[b + 1] == values[a]:
            b += 1
        if a > 0 and b + 1 < len(values) and values[a] > values[a-1] and values[b] > values[b+1]:
            peaks.append({'first': a, 'last': b, 'index': (a+b)//2, 'logit': values[a]})
        a = b + 1
    return peaks


def associations(times, logits):
    peaks = maxima(logits); result = []
    for event_index, time in enumerate(events(times)):
        frame = fraction(time) * FPS; lower = frame.numerator // frame.denominator
        k = lower if frame-lower <= Fraction(1, 2) else lower+1
        if not 0 <= k < len(logits):
            raise ValueError('Decoded event is outside the original logit clock')
        near = sorted((p for p in peaks if abs(p['index']-k) <= 1),
                      key=lambda p: (abs(p['index']-k), p['index']))
        n = native(time); rounded = round(n)
        result.append({'event_index': event_index, 'time_seconds': time,
            'logit_frame': k, 'logit_time_residual': rational(fraction(time)-Fraction(k, FPS)),
            'native_exact_frame': rational(n), 'native_frame': rounded,
            'native_rounding_residual': rational(n-rounded),
            'peak': near[0] if near else None, 'other_near_peaks': near[1:]})
    return result


def extract_features(samples, sample_rate):
    """Exact reviewed native mono view; called only under admitted cloud guard."""
    import numpy as np
    x = np.asarray(samples, dtype=np.float64)
    if sample_rate != RATE or x.ndim != 1 or not WINDOW <= len(x) <= RATE*1200:
        raise ValueError('Native44100 mono complete source required')
    if not np.isfinite(x).all():
        raise ValueError('Nonfinite source samples')
    n = np.arange(WINDOW); win = .5-.5*np.cos(2*np.pi*n/WINDOW)
    frequencies = np.arange(WINDOW//2+1)*RATE/WINDOW
    bands = [(frequencies >= low) & (frequencies < high)
             for low, high in ((40, 200), (200, 2000), (2000, 8000))]
    previous = None; rows = []
    for start in range(0, len(x)-WINDOW+1, HOP):
        chunk = x[start:start+WINDOW]
        spectrum = np.log1p(np.abs(np.fft.rfft(chunk*win)))
        rms = float(np.sqrt(np.mean(chunk*chunk)))
        novelty = None if previous is None else [float(np.maximum(spectrum-previous, 0)[b].sum()) for b in bands]
        if not np.isfinite(spectrum).all() or not math.isfinite(rms) or novelty is not None and not all(math.isfinite(v) for v in novelty):
            raise ValueError('Nonfinite feature computation')
        rows.append({'center_frame': start+WINDOW//2, 'novelty': novelty, 'rms': rms})
        previous = spectrum
    return {'schema': 'native-bar-evidence-features-v1', 'sample_rate_hz': RATE,
            'source_frames': len(x), 'window_frames': WINDOW, 'hop_frames': HOP,
            'bands_hz': [[40, 200], [200, 2000], [2000, 8000]], 'frames': rows}


def neighborhood(center, rows):
    known = [r for r in rows if r['novelty'] is not None]
    if not known or center-HOP < known[0]['center_frame'] or center+HOP > known[-1]['center_frame']:
        return None
    selected = [r for r in known if center-HOP <= r['center_frame'] <= center+HOP]
    if not selected:
        return None
    return {'indices': [r['center_frame'] for r in selected],
            'mean': [math.fsum(r['novelty'][b] for r in selected)/len(selected) for b in range(3)]}


def interval_evidence(beats, rows):
    result = []
    for i, (a, b) in enumerate(zip(beats, beats[1:])):
        start, end = native(a), native(b); middle = (start+end)/2
        left, right, probe = (neighborhood(q, rows) for q in (start, end, middle))
        values = None
        if left is not None and right is not None and probe is not None:
            values = []
            for band in range(3):
                energy = (left['mean'][band]+right['mean'][band])/2
                mid = probe['mean'][band]
                values.append((energy-mid)/(energy+mid) if energy+mid > 0 else None)
        result.append({'first_event_index': i, 'last_event_index': i+1,
            'start_seconds': a, 'end_seconds': b, 'left': left, 'right': right,
            'phase_probe': probe, 'probe_frame': rational(middle), 'contrast': values})
    return result


def bar_evidence(downs, beats, rows, group):
    result = []
    for i, (a, b) in enumerate(zip(downs, downs[1:])):
        start, end = native(a), native(b); vector = []
        for bin_index in range(16):
            low = start+(end-start)*Fraction(bin_index, 16)
            high = start+(end-start)*Fraction(bin_index+1, 16)
            selected = [r['novelty'] for r in rows if low <= r['center_frame'] < high]
            vector.extend([math.fsum(v[k] for v in selected)/len(selected)
                           if selected and all(v is not None for v in selected) else None
                           for k in range(3)])
        count = sum(start <= native(t) < end for t in beats)
        energy = math.fsum(v*v for v in vector) if all(v is not None for v in vector) else None
        recurrence = None
        if result and energy is not None and energy > 0 and result[-1]['energy'] is not None and result[-1]['energy'] > 0:
            recurrence = math.fsum(v*w for v, w in zip(vector, result[-1]['vector'])) / math.sqrt(energy*result[-1]['energy'])
        result.append({'bar_index': i, 'start_seconds': a, 'end_seconds': b,
            'observed_local_pulse_count': count, 'declared_decoder_group': group,
            'group_agrees': count == group if group is not None else None,
            'semantic_meter': 'unknown', 'vector': vector, 'energy': energy,
            'previous_bar_recurrence': recurrence})
    return result


def hypothesis(name, beat_times, down_times, logits, features):
    if name not in ORDER:
        raise ValueError('Outside fixed hypothesis family')
    beats, downs = events(beat_times), events(down_times)
    duration = features['source_frames']/RATE
    if any(t > duration for t in beats+downs):
        raise ValueError('Hypothesis exceeds original source capacity')
    if any(t not in beats for t in downs):
        raise ValueError('Downbeat must be an actual emitted pulse')
    return {'name': name, 'fixed_group': GROUPS[name], 'semantic_meter': 'unknown',
        'beats_seconds': beats, 'downbeats_seconds': downs,
        'beat_associations': associations(beats, logits['beat_logits']),
        'downbeat_associations': associations(downs, logits['downbeat_logits']),
        'intervals': interval_evidence(beats, features['frames']),
        'bars': bar_evidence(downs, beats, features['frames'], GROUPS[name])}


def support_at(h, center):
    # Original binary event coordinates; no zero-origin conversion or retiming.
    beat_frames = [native(t) for t in h['beats_seconds']]
    down_frames = [native(t) for t in h['downbeats_seconds']]
    i = bisect_right(beat_frames, center)-1; j = bisect_right(down_frames, center)-1
    if not 0 <= i < len(h['intervals']) or not 0 <= j < len(h['bars']):
        return None
    contrast = h['intervals'][i]['contrast']; recurrence = h['bars'][j]['previous_bar_recurrence']
    if contrast is None or any(v is None for v in contrast) or recurrence is None:
        return None
    values = contrast+[recurrence]
    if not all(math.isfinite(v) for v in values):
        raise ValueError('Nonfinite support coordinate')
    return values


def windows(h, features):
    """All actual nine-endpoint slices; return unsupported evidence too."""
    rows = features['frames']; result = []
    for start in range(max(0, len(h['downbeats_seconds'])-8)):
        downs = h['downbeat_associations'][start:start+9]
        first, last = h['downbeats_seconds'][start:start+9:8]
        pulses = [p for p in h['beat_associations'] if first <= p['time_seconds'] <= last]
        reasons = []
        if any(p['peak'] is None for p in downs+pulses):
            reasons.append('missing_original_logit_peak')
        if any(neighborhood(native(p['time_seconds']), rows) is None for p in downs+pulses):
            reasons.append('missing_complete_signal_neighborhood')
        bars = h['bars'][start:start+8]
        if len(bars) != 8 or any(b['previous_bar_recurrence'] is None for b in bars[1:]):
            reasons.append('missing_adjacent_bar_recurrence')
        if h['fixed_group'] is not None and any(b['group_agrees'] is not True for b in bars):
            reasons.append('actual_pulse_count_disagrees_with_declared_decoder_group')
        result.append({'first_downbeat_index': start, 'endpoint_indices': list(range(start, start+9)),
            'endpoint_seconds': [p['time_seconds'] for p in downs],
            'native_frames': [p['native_frame'] for p in downs],
            'local_pulse_counts': [b['observed_local_pulse_count'] for b in bars],
            'semantic_meter': 'unknown', 'supported': not reasons, 'reasons': reasons})
    return result


def agreement(frontier, window_rows):
    if not frontier:
        return []
    result = []
    for anchor in window_rows[frontier[0]]:
        if not anchor['supported']:
            continue
        chosen = [anchor]; unique = True
        for name in frontier[1:]:
            matches = [w for w in window_rows[name] if w['supported'] and all(abs(a-b) <= HOP for a, b in zip(anchor['native_frames'], w['native_frames']))]
            if len(matches) != 1:
                unique = False; break
            chosen.append(matches[0])
        if unique and all(max(v)-min(v) <= HOP for v in zip(*(w['native_frames'] for w in chosen))):
            result.append({'anchor_hypothesis': frontier[0],
                'anchor_endpoint_seconds': anchor['endpoint_seconds'],
                'anchor_native_frames': anchor['native_frames'],
                'members': [{'hypothesis': n, 'first_downbeat_index': w['first_downbeat_index']} for n, w in zip(frontier, chosen)],
                'notation': 'unknown', 'phrase': 'unknown', 'provider_qualification': 'unknown'})
    return result


def pareto_dominates(left, right):
    """Finite four-coordinate maximization; unknowns never prove dominance.

    This ordinary relation is a prospective, outcome-informed revision of the
    preserved strict-all method. It does not calibrate the underlying scores.
    """
    for vector in (left, right):
        if vector is None:
            continue
        if not isinstance(vector, (list, tuple)) or len(vector) != 4:
            raise ValueError('Exactly four support coordinates required')
        if any(value is not None and (type(value) not in (int, float)
               or not math.isfinite(value)) for value in vector):
            raise ValueError('Support coordinates must be finite or unknown')
    if left is None or right is None or any(v is None for v in (*left, *right)):
        return False
    return all(a >= b for a, b in zip(left, right)) and any(a > b for a, b in zip(left, right))


def pareto_frontier(coordinates, order):
    """Retain every exact tie/tradeoff/unknown in the supplied original order."""
    if len(order) != len(set(order)) or set(order) != set(coordinates):
        raise ValueError('One original entry per coordinate vector required')
    for name in order:
        pareto_dominates(coordinates[name], coordinates[name])
    return [name for name in order if not any(
        pareto_dominates(coordinates[other], coordinates[name])
        for other in order if other != name)]


def decide(hypotheses, features):
    if [h['name'] for h in hypotheses] != list(ORDER):
        raise ValueError('Exactly the six fixed hypotheses in original order required')
    known = [r for r in features['frames'] if r['novelty'] is not None]
    common = []; values = {name: [] for name in ORDER}
    for row in known:
        at = [support_at(h, row['center_frame']) for h in hypotheses]
        if all(v is not None for v in at):
            common.append(row['center_frame'])
            for name, value in zip(ORDER, at):
                values[name].append(value)
    useful = bool(common) and all(math.fsum(r['novelty'][band] for r in known if r['center_frame'] in set(common)) > 0 for band in range(3))
    coordinates = {name: [math.fsum(row[k] for row in values[name])/len(common) for k in range(4)] if useful else None for name in ORDER}
    frontier = pareto_frontier(coordinates, ORDER)
    wr = {h['name']: windows(h, features) for h in hypotheses}
    agreed = agreement(frontier, wr) if useful else []
    status = ('experimental_audio_supported_bar_clock' if agreed else
              'insufficient_eight_bar_evidence' if not useful or any(not any(w['supported'] for w in wr[n]) for n in frontier) else 'ambiguous_bar_cycle')
    return {'schema': 'experimental-bar-cycle-pareto-decision-v1', 'status': status,
        'dominance_relation': 'ordinary_pareto_all_ge_any_gt',
        'method_revision': 'outcome_informed_no_heldout_claim',
        'common_feature_centers': common, 'excluded_feature_centers': [r['center_frame'] for r in features['frames'] if r['center_frame'] not in set(common)],
        'common_domain_seconds': len(common)*HOP/RATE, 'coordinates': coordinates,
        'frontier': frontier, 'hypothesis_windows': wr, 'agreed_windows': agreed,
        'notation': 'unknown', 'phrase': 'unknown', 'intro_eligibility': 'unknown',
        'provider_qualification': 'unknown', 'automatic_profiles': 0,
        'original_events_retimed_or_inserted': False, 'tempo_cap_alias_selection': False}


def decode_fixed(logits):
    """Use official conversion, replacing only each instance's group processor."""
    import torch
    from beat_this.model.postprocessor import Postprocessor
    from madmom.features.downbeats import DBNDownBeatTrackingProcessor
    finite(logits['beat_logits'], 'beat logits'); finite(logits['downbeat_logits'], 'downbeat logits')
    if logits.get('fps') != FPS or len(logits['beat_logits']) != len(logits['downbeat_logits']):
        raise ValueError('Original shared50Hz finite logits required')
    outputs = {}
    for group in (2, 3, 4, 6):
        processor = Postprocessor(type='dbn', fps=FPS)
        processor.dbn = DBNDownBeatTrackingProcessor(beats_per_bar=[group], **DEFAULTS)
        beat, down = processor(torch.tensor(logits['beat_logits'], dtype=torch.float32),
                               torch.tensor(logits['downbeat_logits'], dtype=torch.float32))
        outputs['dbn'+str(group)] = {'beats_seconds': events(beat.tolist()),
                                   'downbeats_seconds': events(down.tolist())}
    return outputs


def audit_case(samples, sample_rate, logits, baselines):
    """No case ID, annotation, notation label, reference meter or pair-tempo input."""
    features = extract_features(samples, sample_rate)
    if set(baselines) != {'minimal', 'joint_dbn'}:
        raise ValueError('Exactly both unchanged baseline predictions required')
    decoded = decode_fixed(logits)
    hypotheses = []
    duration = features['source_frames']/RATE
    for name in ORDER:
        source = baselines[name] if name in baselines else decoded[name]
        # Match the old documented source-capacity projection, preserving raw rows.
        beats = [t for t in events(source['beats_seconds']) if t <= duration]
        downs = [t for t in events(source['downbeats_seconds']) if t <= duration]
        h = hypothesis(name, beats, downs, logits, features)
        h['raw_decoder_events'] = source
        hypotheses.append(h)
    return {'features': features, 'hypotheses': hypotheses,
            'decision': decide(hypotheses, features)}
