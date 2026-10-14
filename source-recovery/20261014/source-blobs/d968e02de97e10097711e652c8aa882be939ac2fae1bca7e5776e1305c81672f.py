"""Whole two-source clocks with observed bar cues and distinct DJ admission.

This module accepts the existing independently composed TEST-only profiles.
Planned knots are not measured backend anchors or phoneme positions.
"""
from copy import deepcopy
from fractions import Fraction
from pathlib import Path

from ..intro_contract import (_buffer, _digest, _integer, _read, _proof,
                              _file_hash, _verify, _window)
from ..tempo_clock import _clock_profile, _event, _ramp, CLOCK_POLICY_SHA256

RATE = 44100
DJ_POLICY_SHA256 = '4e74f9343e91cd523a83adc269012c5dabece4ab343f6215e9753b6b62aebe6b'


def _qualified_outgoing(value, beats, first, last):
    """Require the actual used passage to be covered by the owned composition."""
    meter = value.get('meter')
    if meter not in ({'numerator': 3, 'denominator': 4}, {'numerator': 4, 'denominator': 4}):
        raise ValueError('Outgoing physical meter is not qualified by this TEST profile.')
    bars = value.get('bar_beat_indices')
    if (not isinstance(bars, list) or len(bars) < 2
            or any(type(i) is not int or not 0 <= i < len(beats) for i in bars)
            or any(b-a != meter['numerator'] for a, b in zip(bars, bars[1:]))):
        raise ValueError('Outgoing observed bar indices contradict their native meter.')
    covered = first
    intervals = []
    declared = []
    for row in value.get('coverage', []):
        a = _integer(row.get('start_frame'), 'outgoing coverage start', 0, value['source_frames'])
        b = _integer(row.get('end_frame'), 'outgoing coverage end', a+1,value['source_frames'])
        declared.append((a,b))
        if row.get('status') == 'independently_composed':
            intervals.append((a, b))
    ordered=sorted(declared)
    if any(a[1]>b[0] for a,b in zip(ordered,ordered[1:])):
        raise ValueError('Outgoing original composition coverage is contradictory.')
    for a, b in sorted(intervals):
        if a <= covered < b:
            covered = max(covered, b)
    if covered < last:
        raise ValueError('Outgoing bar-cue passage has unknown composition coverage.')
    return bars


def build_connected_pair_clock(outgoing_profile, incoming_profile, *, target_frames,
                               intro_bar_window, return_bar_window,
                               clock_policy_reference, dj_policy_reference):
    """Plan all output frames; never omit sources or shorten eight-bar copy.

    target_frames is the ORIGINAL request target. The ordering is the supplied
    two sources. Larger sets need a separately verified all-source allocator.
    """
    inputs = deepcopy(dict(outgoing_profile=outgoing_profile, incoming_profile=incoming_profile,
        target_frames=target_frames, intro_bar_window=intro_bar_window,
        return_bar_window=return_bar_window, clock_policy_reference=clock_policy_reference,
        dj_policy_reference=dj_policy_reference))
    original = _buffer(inputs)
    code = Path(__file__).resolve()
    proofs = [_proof({'path': str(code), 'bytes': code.stat().st_size, 'sha256': _file_hash(code)})]
    clock_policy, proof = _read(clock_policy_reference); proofs.append(proof)
    dj, proof = _read(dj_policy_reference); proofs.append(proof)
    if (clock_policy_reference['sha256'] != CLOCK_POLICY_SHA256
            or clock_policy.get('purpose') != 'control_fixture_only'
            or dj_policy_reference['sha256'] != DJ_POLICY_SHA256
            or dj.get('schema') != 'pair-dj-adjacency-policy-v1'
            or dj.get('maximum_common_adjustment_fraction') != {'numerator': 1, 'denominator': 20}):
        raise ValueError('Whole-pair policies differ from the immutable private authorities.')
    proofs += _window(intro_bar_window)
    out_bpm, out_beats, rows = _clock_profile(outgoing_profile); proofs += rows
    in_bpm, in_beats, rows = _clock_profile(incoming_profile); proofs += rows
    outgoing_value, proof = _read(outgoing_profile['bar_profile_reference']); proofs.append(proof)
    incoming_value, proof = _read(incoming_profile['bar_profile_reference']); proofs.append(proof)
    target = _integer(target_frames, 'original whole-pair target', 1, 1200*RATE)
    if (intro_bar_window['source_reference'] != incoming_profile['source_reference']
            or intro_bar_window['report_semantic_sha256'] != incoming_profile['report_semantic_sha256']
            or intro_bar_window['native_bpm'] != incoming_profile['native_bpm']):
        raise ValueError('Generated occurrence does not belong to the original incoming source/report.')
    if outgoing_profile['source_reference']['sha256'] == incoming_profile['source_reference']['sha256']:
        raise ValueError('Two distinct original sources are required by this control slice.')
    common = (out_bpm+in_bpm)/2
    ratios = [common/out_bpm, common/in_bpm]
    reason = None
    if any(abs(ratio-1) > Fraction(1, 20) for ratio in ratios):
        reason = 'Adjacent native tempos exceed the separate common-adjustment DJ policy.'
    n = intro_bar_window['beat_count']
    in_meter = intro_bar_window['meter']['numerator']
    if incoming_value.get('meter') != intro_bar_window['meter']:
        raise ValueError('Incoming meter differs from its original selected intro window.')
    bars = _qualified_outgoing(outgoing_value, out_beats, 0, 0)
    # First observed downbeat with four original beats available BEFORE it.
    possible = [i for i in bars if i >= 4 and i+n < len(out_beats) and i+n in bars]
    if not possible:
        reason = reason or 'Outgoing original bars cannot contain the complete locked intro.'
    returned = return_bar_window.get('source_beat_frames')
    if (not isinstance(returned, list) or len(returned) < 9
            or returned != in_beats[:len(returned)]
            or return_bar_window.get('source_start_frame') != 0
            or return_bar_window.get('source_end_frame') != returned[-1]
            or return_bar_window.get('bar_beat_indices') != list(range(0, len(returned), in_meter))
            or (len(returned)-1) % in_meter):
        raise ValueError('Incoming original return window lacks complete native bar capacity.')
    if reason is None:
        cue = possible[0]
        _qualified_outgoing(outgoing_value, out_beats, 0, out_beats[cue+n])
        approach_begin = cue-4
        native_prefix = out_beats[approach_begin]
        approach_sources = out_beats[approach_begin:cue+1]
        approach_outputs = _ramp(approach_sources, Fraction(1), ratios[0], output_start=native_prefix)
        start = approach_outputs[-1]
        shared = [start+round(Fraction(i*60*RATE)/common) for i in range(n+1)]
        # Complete a declared original bar after at least eight return beats.
        # In3/4 this is nine beats; eight beats would not be a bar boundary.
        return_end_index = next((i for i in return_bar_window['bar_beat_indices'] if i >= 8),None)
        if return_end_index is None:
            raise ValueError('Original return lacks a complete observed bar after eight beats.')
        return_sources = returned[:return_end_index+1]
        return_outputs = _ramp(return_sources, ratios[1], Fraction(1), output_start=shared[-1])
        if target < return_outputs[-1]:
            reason = 'Exact target cannot contain eight complete intro bars and the original return ramp.'
        continuation_end = return_sources[-1]+max(0, target-return_outputs[-1])
        if continuation_end > incoming_profile['source_reference']['frames']:
            reason = 'Original incoming capacity cannot cover the exact requested continuation.'
    if reason is not None:
        result = {'schema': 'generated-intro-pair-clock-v2', 'status': 'unsupported',
                  'reason': reason, 'all_uploaded_tracks_required': True,
                  'dj_policy_reference': deepcopy(dj_policy_reference)}
    else:
        outgoing_sources = ([0] if native_prefix else [])+approach_sources+out_beats[cue+1:cue+n+1]
        outgoing_outputs = ([0] if native_prefix else [])+approach_outputs+shared[1:]
        outgoing = _event('outgoing_original', 'native_approach_locked', outgoing_profile,
                          outgoing_sources, outgoing_outputs)
        outgoing['phase_regions'] = [
            {'phase': 'native_prefix', 'output_start_frame': 0, 'output_end_frame': native_prefix},
            {'phase': 'approach', 'output_start_frame': native_prefix, 'output_end_frame': start},
            {'phase': 'locked', 'output_start_frame': start, 'output_end_frame': shared[-1]}]
        intro = _event('incoming_generated_intro', 'constant_locked', incoming_profile,
            [i-intro_bar_window['source_start_frame'] for i in intro_bar_window['source_beat_frames']],
            shared, window=intro_bar_window)
        if target > return_outputs[-1]:
            return_sources = return_sources+[continuation_end]
            return_outputs = return_outputs+[target]
        returning = _event('incoming_original', 'return_then_native', incoming_profile,
                           return_sources, return_outputs)
        prepared = [outgoing, intro, returning]
        for event in prepared:
            event['clock_inputs'] = deepcopy(inputs)
            event['event_sha256'] = _digest(event)
            knots = event['source_to_output_keyframes']
            if any(a['source_frame'] >= b['source_frame'] or a['output_frame'] >= b['output_frame']
                   for a, b in zip(knots, knots[1:])):
                raise ValueError('Whole-pair knots are not strictly advancing source/output frames.')
            if any(not Fraction(4,5) <= Fraction(b['source_frame']-a['source_frame'], b['output_frame']-a['output_frame']) <= Fraction(5,4)
                   for a, b in zip(knots, knots[1:])):
                raise ValueError('Actual quantized whole-pair slope exceeds technical backend limits.')
        result = {'schema': 'generated-intro-pair-clock-v2', 'status': 'planned_test_clock',
            'target_frames': target, 'common_bpm': float(common), 'sample_rate_hz': RATE,
            'transition_start_frame': start, 'transition_end_frame': shared[-1],
            'outgoing_bar_beat_index': cue, 'return_ramp_beat_count':return_end_index,
            'outgoing_bar_profile_reference': deepcopy(outgoing_profile['bar_profile_reference']),
            'shared_beat_frames': shared, 'prepared_events': prepared,
            'dj_policy_reference': deepcopy(dj_policy_reference),
            'clock_policy_reference': deepcopy(clock_policy_reference),
            'all_uploaded_tracks_required': True, 'retained_dependencies': deepcopy(proofs),
            'limitations': ['TEST-only observed composition; no learned meter, phrase or no-intro qualification.',
                           'Planned maps are not measured transient or phoneme transforms.',
                           'Two-source allocation only; larger sets remain unsupported.']}
    if _buffer(dict(outgoing_profile=outgoing_profile, incoming_profile=incoming_profile,
        target_frames=target_frames, intro_bar_window=intro_bar_window,
        return_bar_window=return_bar_window, clock_policy_reference=clock_policy_reference,
        dj_policy_reference=dj_policy_reference)) != original:
        raise ValueError('Original whole-pair clock inputs changed.')
    _verify(proofs)
    return result


def event_authority(event):
    if _digest({k:v for k,v in event.items() if k != 'event_sha256'}) != event.get('event_sha256'):
        raise ValueError('Whole-pair event seal changed.')
    clock = build_connected_pair_clock(**deepcopy(event['clock_inputs']))
    matches = [row for row in clock.get('prepared_events', []) if row['event_id'] == event.get('event_id')]
    if len(matches) != 1 or _buffer(matches[0]) != _buffer(event):
        raise ValueError('Prepared occurrence is not the original whole-pair decision.')
    return deepcopy(clock['retained_dependencies'])
