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
                               intro_bar_window, original_entry_window,
                               clock_policy_reference, dj_policy_reference):
    """Plan all output frames; never omit sources or shorten eight-bar copy.

    target_frames is the ORIGINAL request target. The ordering is the supplied
    two sources. Larger sets need a separately verified all-source allocator.
    """
    inputs = deepcopy(dict(outgoing_profile=outgoing_profile, incoming_profile=incoming_profile,
        target_frames=target_frames, intro_bar_window=intro_bar_window,
        original_entry_window=original_entry_window, clock_policy_reference=clock_policy_reference,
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
    if not isinstance(original_entry_window, dict):
        raise ValueError('Original entry requires a sealed source/report/profile window.')
    expected_entry, entry_proofs = _entry_window(incoming_profile,
        original_entry_window.get('start_bar_index'), minimum_return_beats=8)
    proofs += entry_proofs
    if _buffer(expected_entry) != _buffer(original_entry_window):
        raise ValueError('Incoming entry differs from the original supported phrase/bar decision.')
    if expected_entry['status'] != 'test_only_supported_entry':
        reason = reason or expected_entry['reason']
    returned = expected_entry.get('source_beat_frames')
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
        return_end_index = next((i for i in original_entry_window['bar_beat_indices'] if i >= 8),None)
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
        result = {'schema': 'generated-intro-pair-clock-v3', 'status': 'unsupported',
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
        outgoing['original_first_observed_beat_frame'] = out_beats[0]
        outgoing['pickup_preserved'] = {'source_start_frame': 0,
            'source_end_frame': out_beats[0], 'output_start_frame': 0,
            'output_end_frame': out_beats[0], 'tempo_mode': 'native',
            'zero_clock_anchor_is_musical_beat': out_beats[0] == 0}
        intro = _event('incoming_generated_intro', 'constant_locked', incoming_profile,
            [i-intro_bar_window['source_start_frame'] for i in intro_bar_window['source_beat_frames']],
            shared, window=intro_bar_window)
        if target > return_outputs[-1]:
            return_sources = return_sources+[continuation_end]
            return_outputs = return_outputs+[target]
        returning = _event('incoming_original', 'return_then_native', incoming_profile,
                           return_sources, return_outputs)
        returning['original_entry_window'] = deepcopy(original_entry_window)
        returning['source_before_entry'] = {'source_start_frame': 0,
            'source_end_frame': returned[0], 'played_in_original_occurrence': False,
            'reason': 'Explicit independently composed phrase entry; original beat indices remain unchanged.'}
        returning['phase_regions'] = [
            {'phase': 'return', 'source_start_frame': returned[0],
             'source_end_frame': returned[return_end_index],
             'output_start_frame': shared[-1], 'output_end_frame': return_outputs[return_end_index]},
            {'phase': 'native_continuation', 'source_start_frame': returned[return_end_index],
             'source_end_frame': continuation_end,
             'output_start_frame': return_outputs[return_end_index], 'output_end_frame': target}]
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
        result = {'schema': 'generated-intro-pair-clock-v3', 'status': 'planned_test_clock',
            'target_frames': target, 'common_bpm': float(common), 'sample_rate_hz': RATE,
            'transition_start_frame': start, 'transition_end_frame': shared[-1],
            'outgoing_bar_beat_index': cue, 'return_ramp_beat_count':return_end_index,
            'outgoing_bar_profile_reference': deepcopy(outgoing_profile['bar_profile_reference']),
            'original_first_observed_beat_frames': {'outgoing': out_beats[0], 'incoming': in_beats[0]},
            'original_entry_window': deepcopy(original_entry_window),
            'shared_beat_frames': shared, 'prepared_events': prepared,
            'dj_policy_reference': deepcopy(dj_policy_reference),
            'clock_policy_reference': deepcopy(clock_policy_reference),
            'all_uploaded_tracks_required': True, 'retained_dependencies': deepcopy(proofs),
            'limitations': ['TEST-only observed composition; no learned meter, phrase or no-intro qualification.',
                           'Planned maps are not measured transient or phoneme transforms.',
                           'Two-source allocation only; larger sets remain unsupported.']}
    if _buffer(dict(outgoing_profile=outgoing_profile, incoming_profile=incoming_profile,
        target_frames=target_frames, intro_bar_window=intro_bar_window,
        original_entry_window=original_entry_window, clock_policy_reference=clock_policy_reference,
        dj_policy_reference=dj_policy_reference)) != original:
        raise ValueError('Original whole-pair clock inputs changed.')
    _verify(proofs)
    return result


def _entry_window(profile, start_bar_index, *, minimum_return_beats):
    """Reconstruct a TEST-only entry from original full profile; never assume0."""
    _, beats, proofs = _clock_profile(profile)
    value, proof = _read(profile['bar_profile_reference']); proofs.append(proof)
    meter = value.get('meter')
    first = _integer(start_bar_index, 'original entry bar index', 0, len(beats)-1)
    minimum = _integer(minimum_return_beats, 'return ramp minimum beats', 8, 8)
    bars = _qualified_outgoing(value, beats, 0, 0)
    result = {'schema': 'supported-original-entry-window-v1',
        'status': 'unsupported', 'qualification': 'control_fixture_only',
        'start_bar_index': first, 'source_reference': deepcopy(profile['source_reference']),
        'report_semantic_sha256': profile['report_semantic_sha256'],
        'bar_profile_reference': deepcopy(profile['bar_profile_reference'])}
    if first >= len(bars):
        raise ValueError('Original entry bar is outside the declared bar array.')
    # Start at a declared complete phrase, never at an arbitrary caller frame.
    phrases = [row for row in value.get('phrase_bar_spans', [])
               if isinstance(row, dict) and type(row.get('start_bar_index')) is int
               and row['start_bar_index'] == first and row.get('bar_count') == 8]
    if not phrases or first+8 >= len(bars):
        result['reason'] = 'Entry lacks an independently composed complete phrase boundary.'
    else:
        end_bar = next((i for i in range(first+1, first+9)
                        if bars[i]-bars[first] >= minimum), None)
        if end_bar is None:
            result['reason'] = 'Original entry lacks complete return bars.'
        else:
            begin, end = bars[first], bars[end_bar]
            # The full phrase, not just its start point, has original coverage.
            try:
                _qualified_outgoing(value, beats, beats[begin], beats[bars[first+8]])
            except ValueError as error:
                if str(error) != 'Outgoing bar-cue passage has unknown composition coverage.':
                    raise
                result['reason'] = 'Original entry phrase has unknown composition coverage.'
            else:
                if not _entry_has_samples(profile['source_reference'], beats[begin], beats[bars[first+1]]):
                    result['reason'] = 'Selected original entry bar is digital silence.'
                    result['entry_window_sha256'] = _digest(result)
                    return result, proofs
                result.update(status='test_only_supported_entry', meter=deepcopy(meter),
                    beat_unit='quarter_note', source_start_frame=beats[begin], source_end_frame=beats[end],
                    source_start_beat_index=begin, source_end_beat_index=end,
                    source_beat_frames=beats[begin:end+1],
                    bar_beat_indices=[i-begin for i in bars[first:end_bar+1]],
                    phrase_bar_span={'start_bar_index': first, 'bar_count': 8})
    result['entry_window_sha256'] = _digest(result)
    return result, proofs


def _entry_has_samples(source, first, last):
    """Reject exact digital silence; nonzero PCM is NOT musical qualification."""
    import numpy as np
    import soundfile as sf
    nonzero = False
    with sf.SoundFile(source['path']) as reader:
        reader.seek(first)
        remaining = last-first
        while remaining:
            block = reader.read(min(16384, remaining), dtype='float64', always_2d=True)
            if len(block) == 0 or block.shape[1] != source['channels'] or not np.isfinite(block).all():
                raise ValueError('Original entry PCM is incomplete or nonfinite.')
            nonzero = nonzero or bool(np.any(block != 0))
            remaining -= len(block)
    return nonzero


def resolve_original_entry_window(incoming_profile, *, start_bar_index):
    """Source/report/profile-bound TEST geometry; no learned eligibility."""
    original = _buffer(incoming_profile)
    result, proofs = _entry_window(incoming_profile, start_bar_index, minimum_return_beats=8)
    code = Path(__file__).resolve()
    proofs.append(_proof({'path': str(code), 'bytes': code.stat().st_size, 'sha256': _file_hash(code)}))
    if _buffer(incoming_profile) != original:
        raise ValueError('Original entry profile changed.')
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
