"""Private planned pair clocks from independently composed TEST authorities.

Knots are intended output positions, never backend execution evidence.
"""
from copy import deepcopy
from fractions import Fraction
from pathlib import Path

from .intro_contract import (_buffer, _digest, _integer, _profile, _read,
                             _source, _verify, _window, _proof, _file_hash)

RATE = 44100
CLOCK_POLICY_SHA256 = '736d6c3762308fc2445158473aba22063e2126de1f8192c02a8a37583b6462cf'


def _clock_profile(profile):
    source = profile['source_reference']
    proof = _source(source)
    value, profile_proof = _read(profile['bar_profile_reference'])
    bpm, beats = _profile(value, source, profile['report_semantic_sha256'])
    if (source['sample_rate_hz'] != RATE or source['channels'] != 2
            or profile.get('beat_unit') != 'quarter_note'
            or value.get('beat_unit') != profile['beat_unit']
            or profile.get('native_bpm') != bpm or profile.get('source_beat_frames') != beats
            or beats[0] != 0):
        raise ValueError('Clock profile differs from its original native authority.')
    return Fraction(bpm), beats, [proof, profile_proof]


def _ramp(source_beats, start_ratio, end_ratio, output_start=None, output_end=None):
    count = len(source_beats)-1
    cumulative = [Fraction(0)]
    for i, (a, b) in enumerate(zip(source_beats, source_beats[1:])):
        ratio = start_ratio+(end_ratio-start_ratio)*Fraction(2*i+1, 2*count)
        cumulative.append(cumulative[-1]+Fraction(b-a)/ratio)
    length = round(cumulative[-1])
    first = output_start if output_start is not None else output_end-length
    outputs = [first+round(value) for value in cumulative]
    if first < 0:
        raise ValueError('Original output capacity cannot contain the native approach.')
    return outputs


def _event(role, mode, profile, sources, outputs, *, window=None):
    original_start = sources[0] if window is None else window['source_start_frame']
    original_end = sources[-1] if window is None else window['source_end_frame']
    return {'event_id': role, 'role': role, 'logical_track_id':
            'incoming' if role.startswith('incoming') else 'outgoing',
            'tempo_mode': mode, 'asset_kind': 'generated_intro' if window else 'original',
            'asset_reference': None if window else deepcopy(profile['source_reference']),
            'window_sha256': None if window is None else window['window_sha256'],
            'original_source_reference': deepcopy(profile['source_reference']),
            'original_source_start_frame': original_start, 'original_source_end_frame': original_end,
            'output_start_frame': outputs[0], 'output_end_frame': outputs[-1],
            'source_to_output_keyframes': [{'source_frame': s, 'output_frame': o}
                                           for s, o in zip(sources, outputs)],
            'beat_phase': 'independently_composed_beat_boundaries',
            'original_profile_reference': deepcopy(profile['bar_profile_reference'])}


def build_pair_clock(outgoing_profile, incoming_profile, *, transition_start_frame,
                     intro_bar_window, return_bar_window, policy_reference):
    inputs = {'outgoing_profile': deepcopy(outgoing_profile), 'incoming_profile': deepcopy(incoming_profile),
              'transition_start_frame': transition_start_frame, 'intro_bar_window': deepcopy(intro_bar_window),
              'return_bar_window': deepcopy(return_bar_window), 'policy_reference': deepcopy(policy_reference)}
    original = _buffer(inputs)
    policy, policy_proof = _read(policy_reference)
    if (policy_proof['sha256'] != CLOCK_POLICY_SHA256
            or policy.get('schema') != 'owned-pair-clock-policy-v1'
            or policy.get('purpose') != 'control_fixture_only'):
        raise ValueError('Pair clock policy is not the fixed TEST authority.')
    code = Path(__file__).resolve()
    proofs = [_proof({'path': str(code), 'bytes': code.stat().st_size,
                      'sha256': _file_hash(code)}), policy_proof]+_window(intro_bar_window)
    outgoing_bpm, outgoing_beats, rows = _clock_profile(outgoing_profile); proofs += rows
    incoming_bpm, incoming_beats, rows = _clock_profile(incoming_profile); proofs += rows
    start = _integer(transition_start_frame, 'original transition start', 1)
    if (intro_bar_window['source_reference'] != incoming_profile['source_reference']
            or intro_bar_window['report_semantic_sha256'] != incoming_profile['report_semantic_sha256']
            or intro_bar_window['native_bpm'] != incoming_profile['native_bpm']):
        raise ValueError('Copied intro belongs to a different original incoming profile.')
    common = (outgoing_bpm+incoming_bpm)/2
    ratios = [common/outgoing_bpm, common/incoming_bpm]
    if any(not Fraction(4,5) <= value <= Fraction(5,4) for value in ratios):
        result = {'schema': 'pair-local-source-clock-v1', 'status': 'unsupported',
                  'reason': 'Adjacent native tempos exceed the fixed pair multiplier policy.',
                  'policy_reference': deepcopy(policy_reference)}
    else:
        n = intro_bar_window['beat_count']
        if len(outgoing_beats) < n+5 or len(incoming_beats) < 9:
            raise ValueError('Original source capacity cannot cover all requested phases.')
        returned = return_bar_window.get('source_beat_frames')
        bars = return_bar_window.get('bar_beat_indices')
        meter = intro_bar_window['meter']['numerator']
        if (not isinstance(returned, list) or len(returned) < 9
                or returned != incoming_beats[:len(returned)]
                or return_bar_window.get('source_start_frame') != 0
                or return_bar_window.get('source_end_frame') != returned[-1]
                or bars != list(range(0, len(returned), meter))
                or (len(returned)-1) % meter != 0):
            raise ValueError('Return capacity lacks original complete observed bar boundaries.')
        shared = [start+round(Fraction(i*60*RATE)/common) for i in range(n+1)]
        approach_source = outgoing_beats[:5]
        approach_output = _ramp(approach_source, Fraction(1), ratios[0], output_end=start)
        return_source = returned[:9]
        return_output = _ramp(return_source, ratios[1], Fraction(1), output_start=shared[-1])
        approach = _event('outgoing_approach', 'variable_approach', outgoing_profile,
                          approach_source, approach_output)
        locked = _event('outgoing_locked', 'constant_locked', outgoing_profile,
                        outgoing_beats[4:n+5], shared)
        intro = _event('incoming_generated_intro', 'constant_locked', incoming_profile,
                       [s-intro_bar_window['source_start_frame'] for s in intro_bar_window['source_beat_frames']],
                       shared, window=intro_bar_window)
        returning = _event('incoming_original_return', 'variable_return', incoming_profile,
                           return_source, return_output)
        combined = deepcopy(approach)
        combined.update(event_id='outgoing_original', role='outgoing_original', tempo_mode='variable_then_locked',
                        original_source_end_frame=locked['original_source_end_frame'],
                        output_end_frame=locked['output_end_frame'],
                        source_to_output_keyframes=approach['source_to_output_keyframes']+locked['source_to_output_keyframes'][1:],
                        phase_regions=[{'event_id': e['event_id'],
                                        'source_start_frame': e['source_to_output_keyframes'][0]['source_frame'],
                                        'source_end_frame': e['source_to_output_keyframes'][-1]['source_frame'],
                                        'output_start_frame': e['output_start_frame'],
                                        'output_end_frame': e['output_end_frame']} for e in (approach, locked)])
        prepared = [combined, deepcopy(intro), deepcopy(returning)]
        for event in prepared:
            event['clock_inputs'] = deepcopy(inputs)
            event['event_sha256'] = _digest(event)
            knots = event['source_to_output_keyframes']
            if any(a['source_frame'] >= b['source_frame'] or a['output_frame'] >= b['output_frame']
                   for a, b in zip(knots, knots[1:])):
                raise ValueError('Clock knots fail strict original source/output progression.')
            if any(not Fraction(4,5) <= Fraction(b['source_frame']-a['source_frame'], b['output_frame']-a['output_frame']) <= Fraction(5,4)
                   for a, b in zip(knots, knots[1:])):
                raise ValueError('Quantized clock slope exceeds the fixed pair policy.')
        result = {'schema': 'pair-local-source-clock-v1', 'status': 'planned_test_clock',
                  'common_bpm': float(common), 'transition_start_frame': start,
                  'transition_end_frame': shared[-1], 'shared_beat_frames': shared,
                  'shared_bar_beat_indices': deepcopy(intro_bar_window['bar_beat_indices']),
                  'events': [approach, locked, intro, returning], 'prepared_events': prepared,
                  'policy_reference': deepcopy(policy_reference), 'retained_dependencies': deepcopy(proofs),
                  'limitations': ['Planned knots are not measured executed anchors or phoneme placements.',
                                  'Fixed TEST meter/phrase profiles do not qualify any learned producer.']}
    if _buffer({'outgoing_profile': outgoing_profile, 'incoming_profile': incoming_profile,
                'transition_start_frame': transition_start_frame, 'intro_bar_window': intro_bar_window,
                'return_bar_window': return_bar_window, 'policy_reference': policy_reference}) != original:
        raise ValueError('Original pair clock inputs changed.')
    _verify(proofs)
    return result
