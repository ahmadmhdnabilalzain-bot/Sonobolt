"""Original-source experimental clocks from constrained reported-grid models.

The baseline dynamic-programming tracker uses a selected global tempo. Its
reported events are hypotheses, not independent beat, meter or phrase truth.

Pure planning: the caller owns original file/header/report/closure admission.
Every emitted event is reconstructed from that original admission before R3.
"""
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
import math
from .coherent_grid import fit_report_grid, validate_model_association, rational

RATE = 44100
PULSES = 4
APPROACH = 8
RETURN = 8
MAX_PULSES = 24000
MAX_SOURCE_STEP = 882
MIN_RAMP_SEGMENTS = 10
MAX_RAMP_SEGMENTS = 4096
MAX_RATE_JUMP = Fraction(1, 200)
SCHEMA = 'local-original-pair-clock-v1'


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def ratio(value):
    return {'numerator': value.numerator, 'denominator': value.denominator}


def finite(value, label):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(label+' must be finite.')
    return Fraction(str(value))


def _integer(value, label, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(label+' is outside the integer contract.')
    return value


def _reference(row):
    if (not isinstance(row, dict) or set(row) != {'path', 'bytes', 'sha256'}
            or not isinstance(row['path'], str) or not row['path']
            or type(row['bytes']) is not int or row['bytes'] <= 0
            or not isinstance(row['sha256'], str) or len(row['sha256']) != 64
            or any(c not in '0123456789abcdef' for c in row['sha256'])):
        raise ValueError('Original clock-input reference is required.')


def _gradual(source_pulses, start_speed, end_speed, output_start, phase):
    """Rasterize an exact quadratic position curve; executed rates stay stepped.

    The positive output/source derivative q is linear in source position. Its
    reciprocal speed is monotone, with declared native/shared endpoint rates.
    Balanced source cells avoid a tiny remainder. Integer secants can jitter;
    the complete event separately checks every actual adjacent speed change.
    """
    first,last=source_pulses[0],source_pulses[-1];span=last-first
    count=(span+MAX_SOURCE_STEP-1)//MAX_SOURCE_STEP
    if not MIN_RAMP_SEGMENTS<=count<=MAX_RAMP_SEGMENTS:
        return None
    if any(not Fraction(19,20)<=speed<=Fraction(21,20) for speed in (start_speed,end_speed)):
        return None
    q0,q1=1/start_speed,1/end_speed
    source=[first+round(Fraction(i*span,count)) for i in range(count+1)]
    def position(offset):
        return q0*offset+(q1-q0)*Fraction(offset*offset,2*span)
    output=[round(Fraction(output_start)+position(s-first)) for s in source]
    if any(not 0<b-a<=MAX_SOURCE_STEP for a,b in zip(source,source[1:])):
        return None
    profile={'phase':phase,'law':'integrated_linear_inverse_rate_v1',
        'source_start_frame':first,'source_end_frame':last,
        'output_start_frame':output[0],'output_end_frame':output[-1],
        'reported_pulse_frames':list(source_pulses),'segment_count':count,
        'start_speed':ratio(start_speed),'end_speed':ratio(end_speed),
        'start_output_per_source':ratio(q0),'end_output_per_source':ratio(q1),
        'ideal_output_span':ratio(position(span)),
        'maximum_source_step_frames':MAX_SOURCE_STEP,
        'maximum_knot_rounding_error_frames':ratio(Fraction(1,2)),
        'maximum_actual_adjacent_speed_change':ratio(MAX_RATE_JUMP),
        'executed_rate_semantics':'bounded_piecewise_constant_raster_not_continuous_instantaneous_bpm'}
    return source,output,profile


def _seal_event(track, source, ss, oo, phases, input_reference, report_digest, rate_transitions):
    if len(ss) != len(oo) or len(ss) < 2:
        raise ValueError('A complete source/output clock is required.')
    previous_speed=None
    for a, b, x, y in zip(ss, ss[1:], oo, oo[1:]):
        if not a < b or not x < y:
            raise ValueError('Clock knots must be strictly increasing.')
        # Integer output rounding can differ from an exact 5% boundary by one
        # frame. This bound is explicit; no sample padding or trimming is used.
        if abs((b-a)-(y-x)) > Fraction(y-x, 20)+1:
            return None
        speed=Fraction(b-a,y-x)
        if previous_speed is not None and abs(speed-previous_speed)>MAX_RATE_JUMP:
            return None
        previous_speed=speed
    event = {'event_id': 'original-'+track['track_id'],
        'logical_track_id': track['track_id'], 'role': 'original_track',
        'asset_kind': 'original', 'asset_reference': deepcopy(source),
        'original_source_reference': deepcopy(source),
        'original_source_start_frame': ss[0], 'original_source_end_frame': ss[-1],
        'output_start_frame': oo[0], 'output_end_frame': oo[-1],
        'source_to_output_keyframes': [{'source_frame':s, 'output_frame':o} for s,o in zip(ss,oo)],
        'phase_regions': phases, 'rate_transitions':rate_transitions,
        'tempo_mode': 'experimental_constrained_report_grid_dense_approach_lock_return',
        'clock_input_reference': deepcopy(input_reference),
        'report_semantic_sha256': report_digest,
        'beat_phase': 'experimental_constrained_constant_report_grid_not_verified_beats_bars_or_phrases',
        'omitted_original_prefix': {'source_start_frame':0, 'source_end_frame':ss[0]},
        'omitted_original_tail': {'source_start_frame':ss[-1], 'source_end_frame':source['frames']}}
    event['event_sha256'] = digest(event)
    return event


def _region(name, ss, oo):
    return {'phase':name, 'source_start_frame':ss[0], 'source_end_frame':ss[-1],
            'output_start_frame':oo[0], 'output_end_frame':oo[-1]}


def _index_bounds(model, index):
    vertices = model['affine_result']['vertices']
    values = [rational(v['phase']) + index * rational(v['period']) for v in vertices]
    return min(values), max(values)


def _projected_bounds(model, index):
    lo, hi = _index_bounds(model, index)
    return round(lo), round(hi)


def _ramp_family_bounds(span, endpoint_inverse_rate):
    """Conservative integer-raster bounds for the entire period rectangle.

    Each output knot rounds by at most 1/2 frame; hence a secant's inverse
    rate differs by at most 1/source_width. Balanced source cells have width
    >= floor(min_span/ceil(max_span/882)). The reciprocal is Lipschitz on the
    positive inverse-rate interval: |1/a-1/b| <= |a-b|/min(a,b)^2.
    """
    lo, hi = span
    count_max = (hi + MAX_SOURCE_STEP - 1) // MAX_SOURCE_STEP
    count_min = (lo + MAX_SOURCE_STEP - 1) // MAX_SOURCE_STEP
    if not MIN_RAMP_SEGMENTS <= count_min <= count_max <= MAX_RAMP_SEGMENTS:
        return None
    width = lo // count_max
    if width <= 0:
        return None
    qlo, qhi = min(Fraction(1), endpoint_inverse_rate[0]), max(Fraction(1), endpoint_inverse_rate[1])
    noise = Fraction(1, width)
    if qlo <= noise:
        return None
    speed = (1 / (qhi + noise), 1 / (qlo - noise))
    change = max(abs(1 - endpoint_inverse_rate[0]), abs(1 - endpoint_inverse_rate[1]))
    internal_jump = (change * Fraction(MAX_SOURCE_STEP, lo) + 2 * noise) / (qlo - noise) ** 2
    endpoint_jump = (change * Fraction(MAX_SOURCE_STEP, 2 * lo) + noise) / (qlo - noise) ** 2
    if (speed[0] < Fraction(19, 20) or speed[1] > Fraction(21, 20)
            or max(internal_jump, endpoint_jump) > MAX_RATE_JUMP):
        return None
    return {'minimum_source_cell_width': width,
        'speed_bounds': [ratio(v) for v in speed],
        'maximum_internal_adjacent_speed_change': ratio(internal_jump),
        'maximum_native_or_shared_join_speed_change': ratio(endpoint_jump)}


def _family_mechanics(models, cue, target, sources):
    """Bound coupled expressions without treating nonlinear vertex extrema as exact.

    Linear phase+index extrema use every original polygon vertex. Positive
    periods form an enclosing rectangle; Q=2TaTb/(Ta+Tb) increases in each
    period. Every following arithmetic interval encloses that rectangle,
    including rounding. Correlations are deliberately not assumed.
    """
    periods = [tuple(rational(x) for x in m['affine_result']['period_bounds']) for m in models]
    (alo, ahi), (blo, bhi) = periods
    if min(alo, blo) <= 1:
        return None
    qlo = 2 * alo * blo / (alo + blo)
    qhi = 2 * ahi * bhi / (ahi + bhi)
    # A projected consecutive model interval differs from T by at most one
    # frame, and a rounded shared interval differs from Q by at most one.
    ds = [(alo - 1, ahi + 1), (blo - 1, bhi + 1)]
    output_gap = (qlo - 1, qhi + 1)
    if output_gap[0] <= 0:
        return None
    shared_speeds = [(lo / output_gap[1], hi / output_gap[0]) for lo, hi in ds]
    if any(lo < Fraction(19, 20) or hi > Fraction(21, 20) for lo, hi in shared_speeds):
        return None
    # All four shared secants of a single alternative lie in this enclosing
    # interval; its width also bounds adjacent jumps (no independence claim).
    shared_jumps = [hi - lo for lo, hi in shared_speeds]
    if max(shared_jumps) > MAX_RATE_JUMP:
        return None
    endpoint_q = [(output_gap[0] / hi, output_gap[1] / lo) for lo, hi in ds]
    spans = [(max(1, math.ceil(APPROACH * alo - 1)), math.floor(APPROACH * ahi + 1)),
             (max(1, math.ceil(RETURN * blo - 1)), math.floor(RETURN * bhi + 1))]
    ramps = [_ramp_family_bounds(span, inverse) for span, inverse in zip(spans, endpoint_q)]
    if any(r is None for r in ramps):
        return None
    approach_start = _projected_bounds(models[0], cue - APPROACH)
    incoming_start = _projected_bounds(models[1], 0)
    outgoing_end = _projected_bounds(models[0], cue + PULSES)
    return_source_end = _projected_bounds(models[1], PULSES + RETURN)
    if (approach_start[0] <= 0 or incoming_start[0] < 0
            or outgoing_end[1] > sources[0]['frames']
            or return_source_end[1] > sources[1]['frames']):
        return None
    # Output span integrates a linear inverse rate: D*(1+q)/2. Source D,
    # endpoint q and phase bounds are enclosed independently, then rounded
    # monotonically. Output starts are integer, so no uncharged extra round.
    approach_span = (round(Fraction(spans[0][0]) * (1 + endpoint_q[0][0]) / 2),
                     round(Fraction(spans[0][1]) * (1 + endpoint_q[0][1]) / 2))
    return_span = (round(Fraction(spans[1][0]) * (1 + endpoint_q[1][0]) / 2),
                   round(Fraction(spans[1][1]) * (1 + endpoint_q[1][1]) / 2))
    shared_span = (round(PULSES * qlo), round(PULSES * qhi))
    shared_start = tuple(a + b for a, b in zip(approach_start, approach_span))
    shared_end = tuple(a + b for a, b in zip(shared_start, shared_span))
    return_end = tuple(a + b for a, b in zip(shared_end, return_span))
    tail = (target - return_end[1], target - return_end[0])
    continuation = (return_source_end[0] + tail[0], return_source_end[1] + tail[1])
    if (tail[0] < 2 or continuation[1] > sources[1]['frames']
            or shared_start[0] < 0 or return_end[1] >= target):
        return None
    return {'schema': 'coherent-grid-mechanical-enclosure-v1',
        'method': 'linear_polygon_extrema_and_positive_period_rectangle_interval_arithmetic',
        'period_bounds_native_frames': [[ratio(v) for v in row] for row in periods],
        'common_output_period_bounds_native_frames': [ratio(qlo), ratio(qhi)],
        'projected_shared_speed_bounds': [[ratio(v) for v in row] for row in shared_speeds],
        'maximum_shared_adjacent_speed_change': [ratio(v) for v in shared_jumps],
        'ramp_bounds': ramps, 'approach_start_frame_bounds': list(approach_start),
        'incoming_start_frame_bounds': list(incoming_start),
        'shared_start_frame_bounds': list(shared_start), 'shared_end_frame_bounds': list(shared_end),
        'return_end_frame_bounds': list(return_end),
        'incoming_continuation_source_end_bounds': list(continuation),
        'every_representational_alternative_enclosed': True,
        'bounds_are_calibrated_acoustic_error': False,
        'executed_waveform_alignment': 'not_measured', 'unknown_acoustic_bias_is_not_a_refusal_gate': True}


def build_local_clock(request, reports, *, source_references, clock_input_reference,
                      grid_models=None, grid_model_references=None):
    """Use all two original sources once, choosing a feasible central pulse cue.

    Eight approach/four shared/eight return intervals are operating spans,
    never bars. Supplied models are required for the public connection. The
    omitted-model path is only pure source-control construction, explicitly
    marked in the result; it does not admit a public worker or model receipt.
    Word safety is evaluated separately on these exact clocks, without changing
    a chosen cue using an unrecorded search or substituting a constant clock.
    """
    original = encoded([request, reports, source_references, clock_input_reference, grid_models, grid_model_references])
    supplied_models = grid_models is not None
    if supplied_models != (grid_model_references is not None):
        raise ValueError('Prepublished grid models and original references must be supplied together.')
    if supplied_models:
        if (not isinstance(grid_models, list) or len(grid_models) != 2
                or not isinstance(grid_model_references, list) or len(grid_model_references) != 2):
            raise ValueError('Exactly two prepublished original models are required.')
        for reference in grid_model_references:
            _reference(reference)
    _reference(clock_input_reference)
    if digest({k:v for k,v in request.items() if k != 'request_sha256'}) != request.get('request_sha256'):
        raise ValueError('Original normalized request identity changed.')
    tracks=request.get('tracks')
    if (not isinstance(tracks,list) or len(tracks)!=2 or len(reports)!=2 or len(source_references)!=2
            or len({t['track_id'] for t in tracks})!=2):
        raise ValueError('Exactly two distinct original track identities are required.')
    target=_integer(request.get('target_frames'),'Exact target',2,1200*RATE)
    identities={t['track_id']:digest(r) for t,r in zip(tracks,reports)}
    base={'schema':SCHEMA,'request_sha256':request['request_sha256'],
          'clock_input_reference':deepcopy(clock_input_reference),'target_frames':target,
          'sample_rate_hz':RATE,'track_ids':[t['track_id'] for t in tracks],
          'report_sha256_by_track_id':identities,
          'observations':{'pulse_status':'unknown','meter_status':'unknown',
              'phrase_status':'unknown','provider_qualification':'unknown',
              'pulse_provenance':'experimental_all_index_constant_grid_from_global_tempo_constrained_report',
              'executed_pulse_alignment':'unknown','word_alignment':'unknown'},
          'maximum_simultaneous_tracks':2,'original_sources_only':True,
          'grid_model_references':deepcopy(grid_model_references),
          'model_admission':'provided_pre_scorer_models' if supplied_models else 'pure_control_live_fit_not_public_admission'}
    def unsupported(reason):
        return {**base,'status':'unsupported','reason':reason,'prepared_events':[]}
    bpms=[];beats=[];models=[];display_bpms=[]
    for index,(track,report,source) in enumerate(zip(tracks,reports,source_references)):
        if (source.get('path')!=track['source_path'] or source.get('sha256')!=track['source_sha256']
                or source.get('bytes')!=track['source_bytes']
                or report['source']['sha256']!=source['sha256']):
            raise ValueError('Original source/header/report association differs.')
        frames=_integer(source.get('frames'),'Original source frames',2,1200*RATE)
        if source.get('sample_rate_hz')!=RATE or source.get('channels')!=2:
            return unsupported('This route requires original native44100 stereo sources.')
        if abs(finite(report['source']['duration_seconds'],'Report duration')-Fraction(frames,RATE))>Fraction(1,RATE):
            raise ValueError('Original native header and full report duration differ.')
        rhythm=report['analysis']['rhythm'];values=rhythm.get('beats_seconds')
        if rhythm.get('status')!='estimated' or rhythm.get('bpm') is None or not isinstance(values,list) or len(values)<PULSES+max(APPROACH,RETURN)+1:
            return unsupported('A sufficient original estimated pulse grid is unavailable.')
        if len(values)>MAX_PULSES:
            raise ValueError('Original pulse grid exceeds its finite report contract.')
        bpm=finite(rhythm['bpm'],'Estimated BPM')
        if bpm<=0:raise ValueError('Estimated BPM must be positive.')
        exact=[finite(v,'Original pulse')*RATE for v in values]
        if any(not 0<=v<=frames for v in exact) or any(a>=b for a,b in zip(exact,exact[1:])):
            raise ValueError('Original observed pulse timeline is invalid.')
        model=(validate_model_association(grid_models[index],report,source) if supplied_models
               else fit_report_grid(report,source))
        models.append(model)
        if model['status']!='compatible_constrained_estimated_constant_grid':
            base['grid_models']=deepcopy(models)
            return unsupported('An all-index coherent model is incompatible with its original report cells or source capacity.')
        native=model['selected_projected_native_positions']
        if any(a>=b for a,b in zip(native,native[1:])):
            return unsupported('Distinct estimated pulses collapse on the native sample clock.')
        display_bpms.append(bpm)
        bpms.append(rational(model['selected_fit']['model_bpm']));beats.append(native)
    base['grid_models']=deepcopy(models)
    if source_references[0]['sha256']==source_references[1]['sha256']:
        raise ValueError('The route requires two distinct original sources.')
    common=sum(bpms,Fraction())/2
    if any(abs(common/bpm-1)>Fraction(1,20) for bpm in bpms):
        return unsupported('Adjacent estimated tempos cannot both reach their midpoint within five percent.')
    shared_relative=[round(Fraction(k*60*RATE)/common) for k in range(PULSES+1)]
    if any(a>=b for a,b in zip(shared_relative,shared_relative[1:])):
        return unsupported('The shared pulse intervals collapse on the integer output clock.')
    best=None
    for cue in range(APPROACH,len(beats[0])-PULSES):
        mechanics=_family_mechanics(models,cue,target,source_references)
        if mechanics is None:continue
        approach_source=beats[0][cue-APPROACH:cue+1]
        if approach_source[0]<=0:continue
        outgoing_shared=beats[0][cue:cue+PULSES+1]
        shared_start_speed=Fraction(outgoing_shared[1]-outgoing_shared[0],shared_relative[1]-shared_relative[0])
        gradual=_gradual(approach_source,Fraction(1),shared_start_speed,approach_source[0],'approach')
        if gradual is None:continue
        approach_knots,approach,approach_profile=gradual
        start=approach[-1];shared=[start+v for v in shared_relative];end=shared[-1]
        incoming_return_source=beats[1][PULSES:PULSES+RETURN+1]
        shared_end_speed=Fraction(beats[1][PULSES]-beats[1][PULSES-1],shared[-1]-shared[-2])
        gradual=_gradual(incoming_return_source,shared_end_speed,Fraction(1),end,'return')
        if gradual is None:continue
        return_knots,incoming_return,return_profile=gradual
        tail=target-incoming_return[-1]
        if tail<2 or incoming_return_source[-1]+tail>source_references[1]['frames']:continue
        out_ss=[0]+approach_knots+beats[0][cue+1:cue+PULSES+1]
        out_oo=[0]+approach+shared[1:]
        in_ss=beats[1][:PULSES+1]+return_knots[1:]+[incoming_return_source[-1]+tail]
        in_oo=shared+incoming_return[1:]+[target]
        out_phases=[_region('native_body',[0,approach_source[0]],[0,approach[0]]),
            _region('approach',approach_knots,approach),
            _region('locked_exit',beats[0][cue:cue+PULSES+1],shared)]
        in_phases=[_region('locked_entry',beats[1][:PULSES+1],shared),
            _region('return',return_knots,incoming_return),
            _region('native_tail',in_ss[-2:],in_oo[-2:])]
        events=[_seal_event(tracks[0],source_references[0],out_ss,out_oo,out_phases,clock_input_reference,identities[tracks[0]['track_id']],[approach_profile]),
                _seal_event(tracks[1],source_references[1],in_ss,in_oo,in_phases,clock_input_reference,identities[tracks[1]['track_id']],[return_profile])]
        if any(e is None for e in events):continue
        candidate=(abs(Fraction(start+end,2)-Fraction(target,2)),cue,events,shared,mechanics)
        if best is None or candidate[:2]<best[:2]:best=candidate
    if best is None:return unsupported('The original pulse clocks and capacities cannot contain full bounded-rate approach, overlap, return and native playback.')
    unused,cue,events,shared,mechanics=best
    result={**base,'status':'planned_estimated_pulse_clock','prepared_events':events,
        'native_bpms':[ratio(v) for v in bpms],'common_bpm':ratio(common),
        'detector_display_bpms':[ratio(v) for v in display_bpms],
        'native_bpm_semantics':'experimental_constrained_model_not_display_or_calibrated_beat_tempo',
        'representation_mechanical_enclosure':mechanics,
        'transition':{'outgoing_track_id':tracks[0]['track_id'],'incoming_track_id':tracks[1]['track_id'],
            'start_frame':shared[0],'frames':shared[-1]-shared[0],'technique':'bass_exchange'},
        'shared_pulse_frames':shared,'outgoing_cue_pulse_index':cue,
        'operating_pulse_intervals':{'approach':APPROACH,'overlap':PULSES,'return':RETURN},
        'allocation_policy':'feasible_overlap_midpoint_nearest_target_midpoint_then_earlier_observed_pulse_v1',
        'maximum_nominal_adjustment':ratio(Fraction(1,20)),
        'integer_segment_rounding_allowance_frames':1,
        'rate_transition_policy':{'law':'integrated_linear_inverse_rate_v1',
            'maximum_source_step_frames':MAX_SOURCE_STEP,'minimum_segments':MIN_RAMP_SEGMENTS,
            'maximum_segments':MAX_RAMP_SEGMENTS,'maximum_actual_adjacent_speed_change':ratio(MAX_RATE_JUMP),
            'endpoint_agreement':'ideal_native_and_actual_adjacent_shared_secant_rates',
            'raster_position_rounding':'exact_rational_nearest_even_at_most_half_output_frame',
            'instantaneous_executed_bpm_continuity':False},
        'limitations':['Estimated pulses do not establish bars, phrases or musical correctness.',
            'Planned knots do not measure executed pulse or phoneme positions.',
            'Dense R3 keyframes approximate the gradual target with bounded stepped rates and rounding jitter.',
            'Half-hop polygons are representation hypotheses, not calibrated acoustic timing bounds.',
            'The LS witness is one deterministic experimental clock, not the whole polygon.',
            'This finite allocator can refuse a pair that another arrangement could admit.']}
    result['observations']={**base['observations'],'pulse_status':'estimated'}
    result['clock_sha256']=digest(result)
    if encoded([request,reports,source_references,clock_input_reference,grid_models,grid_model_references])!=original:
        raise ValueError('Original clock inputs changed.')
    return result


def validate_clock(request, reports, plan):
    """Rebuild the exact pure decision; caller separately proves original files."""
    if plan.get('schema')!=SCHEMA or plan.get('status')!='planned_estimated_pulse_clock':
        raise ValueError('A planned original estimated-pulse clock is required.')
    pure={k:v for k,v in plan.items() if k!='retained_dependencies'}
    rebuilt=build_local_clock(request,reports,source_references=[e['asset_reference'] for e in plan['prepared_events']],
                              clock_input_reference=plan['clock_input_reference'],
                              grid_models=plan['grid_models'] if plan['model_admission']=='provided_pre_scorer_models' else None,
                              grid_model_references=plan['grid_model_references'])
    if encoded(pure)!=encoded(rebuilt):
        raise ValueError('Original deterministic local clock decision changed.')
    return rebuilt
