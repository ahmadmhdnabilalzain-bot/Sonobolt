"""Reference-free consistency of two fixed official pulse observations.

The caller owns file/FD/source/runtime admission and retains the prediction seal.
This pure function checks semantic bindings; it cannot authenticate caller-supplied
files or turn shared-model agreement into meter, bar or natural-entry authority.
"""
from bisect import bisect_left, bisect_right
from copy import deepcopy
import hashlib
import json
import math

TOLERANCE_SECONDS = .07
OFFICIAL_IMPLEMENTATION_SHA256 = '431d6aeef41a8e9e9e63ee2577e895a5e214e0dbbcd2d505458cdfec02a611ee'
METHOD_PARAMETERS = {
    'fps': 50,
    'minimal': {'peak_pool_frames': 7, 'positive_logit_threshold': 0,
                'deduplication_width_frames': 1, 'downbeat_snap': 'nearest_beat'},
    'dbn': {'beats_per_bar': [3, 4], 'min_bpm': 55.0, 'max_bpm': 215.0,
            'transition_lambda': 100, 'threshold': .05, 'correct': True},
}


def _wire(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')


def prediction_digest(observation):
    """Semantic seal only; the original producer/admission must retain this value."""
    return hashlib.sha256(_wire(observation)).hexdigest()


def _keys(value, expected, label):
    if type(value) is not dict or set(value) != set(expected):
        raise ValueError('Exact ' + label + ' fields required.')


def _sha(value):
    if type(value) is not str or len(value) != 64 or any(c not in '0123456789abcdef' for c in value):
        raise ValueError('Exact lowercase SHA-256 required.')


def _reference(value):
    _keys(value, ('path', 'bytes', 'sha256'), 'original reference')
    if type(value['path']) is not str or not value['path'] or '\x00' in value['path']:
        raise ValueError('Literal admitted reference path required.')
    if type(value['bytes']) is not int or value['bytes'] <= 0:
        raise ValueError('Positive original byte count required.')
    _sha(value['sha256'])


def events(values):
    if not isinstance(values,list) or len(values)>1600:
        raise ValueError('Bounded actual event array required.')
    if any(type(x) not in (int,float) or not math.isfinite(x) or x<0 for x in values):
        raise ValueError('Invalid original event timestamp.')
    if any(a>=b for a,b in zip(values,values[1:])):
        raise ValueError('Original events must be unique and chronological.')
    return list(values)


def match(reference,predicted,tolerance):
    # Original chronological maximum-cardinality one-to-one B03 rule.
    i=j=0;pairs=[]
    while i<len(reference) and j<len(predicted):
        if predicted[j]<reference[i]-tolerance:j+=1
        elif predicted[j]>reference[i]+tolerance:i+=1
        else:pairs.append((i,j));i+=1;j+=1
    return pairs


def assess_pulse_lattice(observation, candidate, *, expected_source,
                         expected_logits, expected_prediction_sha256):
    """Assess one existing 4–8 observed-cycle interval, never select an interval.

    expected_* must come from the application's independently retained admission,
    not request flags. Both methods use the same admitted logits. Return only a
    consistency observation; no audio, model, reference labels, I/O or callbacks.
    """
    _keys(observation, ('schema', 'source_reference', 'logits_reference', 'frame_clock',
                        'producer', 'methods'), 'dual observation')
    _keys(candidate, ('schema', 'source_reference', 'logits_reference', 'prediction_sha256',
                      'dbn_start_downbeat_index', 'observed_cycles', 'endpoint_seconds'), 'candidate')
    if observation['schema'] != 'official-dual-pulse-observation-v1' or candidate['schema'] != 'pulse-lattice-candidate-v1':
        raise ValueError('Supported observation and candidate schemas required.')
    for ref in (expected_source, expected_logits, observation['source_reference'],
                observation['logits_reference'], candidate['source_reference'], candidate['logits_reference']):
        _reference(ref)
    if not (observation['source_reference'] == candidate['source_reference'] == expected_source
            and observation['logits_reference'] == candidate['logits_reference'] == expected_logits):
        raise ValueError('Original source or logits binding changed.')
    _sha(expected_prediction_sha256)
    _sha(candidate['prediction_sha256'])
    if prediction_digest(observation) != expected_prediction_sha256 or candidate['prediction_sha256'] != expected_prediction_sha256:
        raise ValueError('Original prediction seal changed.')
    clock = observation['frame_clock']
    _keys(clock, ('fps', 'frames'), 'feature clock')
    if type(clock['fps']) is not int or clock['fps'] != 50 or type(clock['frames']) is not int or clock['frames'] <= 0:
        raise ValueError('Original positive 50 fps feature clock required.')
    producer = observation['producer']
    _keys(producer, ('implementation_sha256', 'method_parameters'), 'fixed official producer')
    if producer['implementation_sha256'] != OFFICIAL_IMPLEMENTATION_SHA256 or _wire(producer['method_parameters']) != _wire(METHOD_PARAMETERS):
        raise ValueError('Fixed official method binding changed.')
    _keys(observation['methods'], ('minimal', 'dbn'), 'both fixed methods')
    methods = {}
    for name in ('minimal', 'dbn'):
        method = observation['methods'][name]
        _keys(method, ('method', 'source_reference', 'logits_reference', 'beats_seconds', 'downbeats_seconds'), 'method observation')
        _reference(method['source_reference']); _reference(method['logits_reference'])
        if method['method'] != name or method['source_reference'] != expected_source or method['logits_reference'] != expected_logits:
            raise ValueError('Method belongs to a different source, logits or decoder.')
        if type(method['beats_seconds']) is not list or type(method['downbeats_seconds']) is not list:
            raise ValueError('Original event lists required.')
        beats, downs = events(method['beats_seconds']), events(method['downbeats_seconds'])
        if any(t >= clock['frames'] / clock['fps'] for t in beats + downs):
            raise ValueError('Prediction outside original feature extent.')
        if any(t not in beats for t in downs):
            raise ValueError('Official downbeat must retain its actual beat event.')
        methods[name] = (beats, downs)
    first, cycles = candidate['dbn_start_downbeat_index'], candidate['observed_cycles']
    if type(first) is not int or first < 0 or type(cycles) is not int or not 4 <= cycles <= 8:
        raise ValueError('One explicit 4–8 observed-cycle candidate required.')
    dbn, downs = methods['dbn']; minimal = methods['minimal'][0]
    if first + cycles >= len(downs):
        raise ValueError('Candidate has no complete actual endpoint sequence.')
    endpoints = [downs[first], downs[first + cycles]]
    if type(candidate['endpoint_seconds']) is not list or events(candidate['endpoint_seconds']) != endpoints:
        raise ValueError('Candidate endpoints changed or were interpolated.')
    start, end = dbn.index(endpoints[0]), dbn.index(endpoints[1])
    before = _wire([observation, candidate, expected_source, expected_logits, expected_prediction_sha256])

    # Preserve the original scorer's full-list chronological matching semantics.
    # Additional ambiguity reporting is conservative; it never chooses by gold.
    pairs = match(dbn, minimal, TOLERANCE_SECONDS)
    mapped = dict(pairs)
    neighbours = {}
    reverse = {}
    for i, time in enumerate(dbn):
        possible = list(range(bisect_left(minimal, time - TOLERANCE_SECONDS),
                              bisect_right(minimal, time + TOLERANCE_SECONDS)))
        neighbours[i] = possible
        for j in possible:
            reverse.setdefault(j, []).append(i)
    selected = list(range(start, end + 1))
    missing = [i for i in selected if i not in mapped]
    paired = [[i, mapped[i]] for i in selected if i in mapped]
    ambiguous_dbn = [{'dbn_index': i, 'minimal_indices': neighbours[i]} for i in selected if len(neighbours[i]) > 1]
    relevant_minimal = sorted({j for i in selected for j in neighbours[i]})
    ambiguous_minimal = [{'minimal_index': j, 'dbn_indices': reverse[j]} for j in relevant_minimal if len(reverse[j]) > 1]
    extras = []
    if start in mapped and end in mapped:
        used = {j for _, j in paired}
        extras = [j for j in range(mapped[start], mapped[end] + 1) if j not in used]
    contiguous = (not missing and [j for _, j in paired] == list(range(mapped[start], mapped[start] + len(selected))))
    ambiguous = bool(ambiguous_dbn or ambiguous_minimal)
    consistent = contiguous and not extras and not ambiguous
    status = ('pulse_lattice_consistent_between_fixed_decoders' if consistent else
              'unresolved_ambiguous_pulse_matches' if ambiguous else 'unresolved_decoder_pulse_disagreement')
    result = {
        'schema': 'pulse-lattice-consistency-observation-v1', 'status': status,
        'source_reference': deepcopy(expected_source), 'logits_reference': deepcopy(expected_logits),
        'prediction_semantic_sha256': expected_prediction_sha256,
        'candidate': deepcopy(candidate), 'tolerance_seconds': TOLERANCE_SECONDS,
        'dbn_beat_index_interval': [start, end], 'matching_event_indices': paired,
        'signed_minimal_minus_dbn_seconds': [minimal[j] - dbn[i] for i, j in paired],
        'unmatched_dbn_indices': missing, 'unmatched_minimal_inside_indices': extras,
        'ambiguous_dbn_matches': ambiguous_dbn, 'ambiguous_minimal_matches': ambiguous_minimal,
        'pulse_lattice_consistent': consistent, 'downbeat_lists_required_equal': False,
        'independent_witnesses': False, 'confidence_calibrated': False,
        'reference_annotations_used': False, 'selected_customer_winner': None,
        'meter': None, 'beat_unit': None, 'bar_count': None,
        'rhythm_qualified': False, 'entry_eligible': False, 'render_authorized': False,
        'new_model_calls': 0, 'new_audio_calls': 0,
    }
    if _wire([observation, candidate, expected_source, expected_logits, expected_prediction_sha256]) != before:
        raise ValueError('Original pulse-lattice inputs changed.')
    return result
