"""Source-local natural planning constraints from existing genuine observations.

No model call, label inference or caller approval is introduced. Positive
structural facts are separate from calibrated musical and voice qualification.
"""
from copy import deepcopy
import math

from . import intro_contract as C
from djai.pulse_cycles import observe_pulse_cycles
from djai.cut_boundaries import prepare_cut_evidence, observe_cut_boundaries
from djai.voice_activity_query import query_voice_activity


def _range(start, end, duration):
    if (any(type(v) not in (int, float) or not math.isfinite(v) for v in (start,end,duration))
            or not 0 <= start < end <= duration <= 1200):
        raise ValueError('Exact bounded original-source passage required.')
    return start, end


def observe_geometry(rhythm, duration):
    """Reuse unmatched/tied pulse-cycle observations; never fill missing pulses."""
    value = observe_pulse_cycles(rhythm, duration)
    cycles = value['cycles']; windows = []
    for i in range(max(0, len(cycles)-7)):
        chosen = cycles[i:i+8]
        if any(a['end_downbeat_index'] != b['start_downbeat_index']
               or a['end_pulse_index'] != b['start_pulse_index'] for a,b in zip(chosen, chosen[1:])):
            continue
        boundaries = [chosen[0]['start_seconds']] + [v['end_seconds'] for v in chosen]
        windows.append({'source_start_seconds': boundaries[0], 'source_end_seconds': boundaries[-1],
            'nine_observed_boundary_seconds': boundaries,
            'observed_pulse_counts': [v['pulse_count'] for v in chosen],
            'tempo_unit_alternatives': deepcopy(value['tempo_interpretations']),
            'complete_observed_cycles': 8, 'physical_beat_unit': None,
            'meter_qualified': False, 'phrase_qualified': False,
            'independent_prediction_coverage': 'not_established', 'render_authorized': False})
    return {'status': 'conditional_windows' if windows else 'unavailable',
        'pulse_cycle_observation': value, 'windows': windows,
        'window_rule': 'Eight adjacent observed downbeat cycles with nine matched endpoints, no bridging skipped events.',
        'calibrated_confidence': None, 'musical_bar_qualification': 'unqualified'}


def observe_voice(report, start, end):
    """Full-bin accounting from original dedicated voice artifact, if available."""
    _range(start,end,report['source']['duration_seconds'])
    artifact = report['analysis'].get('dedicated_voice_activity')
    if artifact is None:
        return {'status': 'unavailable', 'reason': 'Original dedicated voice artifact absent.',
                'source_start_seconds': start, 'source_end_seconds': end,
                'voice_absence': None, 'actual_vocal_intervals': None}
    query = query_voice_activity(artifact, source_sha256=report['source']['sha256'],
        start_seconds=start, end_seconds=end)
    return {'status': 'uncalibrated_score_observations', 'query': query,
        'voice_absence': None, 'actual_vocal_intervals': None,
        'source_start_seconds': start, 'source_end_seconds': end,
        'independent_source_window_false_negative_bound': None}


def observe_words(report, start, end, *, prepared_context=None):
    """Detected positive cut conflicts remain blockers; unknown remains unknown."""
    _range(start,end,report['source']['duration_seconds'])
    context = prepare_cut_evidence(report) if prepared_context is None else prepared_context
    if context.source_sha256 != report['source']['sha256'] or context.duration_seconds != report['source']['duration_seconds']:
        raise ValueError('Original word context belongs to another report.')
    cuts = observe_cut_boundaries(context, [{'id':'entry','time_seconds':start},
                                           {'id':'exit','time_seconds':end}])
    words = context.words
    crossings = sum(row['words']['count'] or 0 for row in cuts['cuts'])
    covered = 0.; cursor = start
    for begin, finish in sorted([] if words is None else words['coverage'].tolist()):
        lo, hi = max(cursor,float(begin),start), min(end,float(finish))
        if lo < hi:
            covered += hi-lo; cursor = hi
    analyzed=[]
    lyric=report['analysis'].get('lyrics')
    if (type(lyric) is dict and lyric.get('status')=='complete'
            and lyric.get('source_sha256')==report['source']['sha256']
            and lyric.get('duration_seconds')==report['source']['duration_seconds']):
        for row in lyric.get('windows',[]):
            # Silence/low-vocal gating did not run a decoder. Empty decoded text
            # is an observation, not proof of no lyrics; calibration owns risk.
            skips=row.get('internal_skip_events',{})
            if (row.get('status') in ('transcribed_candidate','unintelligible_or_uncertain')
                    and not skips.get('events') and row.get('diagnostic_segments_omitted',0)==0):
                begin,finish=row.get('start_seconds'),row.get('end_seconds')
                if (type(begin) in (int,float) and type(finish) in (int,float)
                        and math.isfinite(begin) and math.isfinite(finish)
                        and 0<=begin<finish<=report['source']['duration_seconds']):
                    analyzed.append((begin,finish))
    analysis_covered=0.;cursor=start
    for begin,finish in sorted(analyzed):
        lo,hi=max(cursor,begin,start),min(end,finish)
        if lo<hi:analysis_covered+=hi-lo;cursor=hi
    return {'status': 'detected_word_conflict' if crossings else 'no_detected_cut_conflict',
        'cut_observation': cuts, 'detected_crossings': crossings,
        'source_start_seconds': start, 'source_end_seconds': end,
        'accepted_word_timing_covered_seconds': covered,
        'unknown_word_timing_seconds': max(0.,end-start-covered),
        'analyzed_decoder_window_seconds': analysis_covered,
        'unknown_decoder_window_seconds': max(0.,end-start-analysis_covered),
        'decoder_coverage_is_not_word_or_phrase_truth': True,
        'independent_word_accuracy_bound': None, 'phrase_role': 'unknown',
        'qualified_safe_cuts': False}


def validate_original_occurrences(occurrences, *, target_frames):
    """Verify exact duration coordinates and one dry source owner structurally.

    This does not establish that prepared accompaniment is free from residual
    vocals or that a filtered/effected signal's tail ends at a dry event boundary.
    """
    C._integer(target_frames,'target frames',1)
    if type(occurrences) is not list or not 1 <= len(occurrences) <= 20:
        raise ValueError('Bounded original occurrences required.')
    ordered = sorted(occurrences,key=lambda e:e['output_start_frame'])
    for item in ordered:
        for key in ('output_start_frame','output_end_frame','source_start_frame','source_end_frame','source_frames'):
            C._integer(item[key],key)
        if (not item['output_start_frame'] < item['output_end_frame'] <= target_frames
                or not item['source_start_frame'] < item['source_end_frame'] <= item['source_frames']):
            raise ValueError('Occurrence exceeds original source or target capacity.')
        if type(item['track_id']) is not str or not item['track_id']:
            raise ValueError('Original source identity required.')
    overlaps = [{'outgoing_track_id':a['track_id'],'incoming_track_id':b['track_id']}
        for a,b in zip(ordered,ordered[1:]) if a['output_end_frame'] > b['output_start_frame']]
    return {'status':'infeasible' if overlaps else 'structurally_feasible_dry_ownership',
        'dry_source_owner_overlaps':overlaps, 'target_frames':target_frames,
        'all_original_occurrences_within_source_and_target':True,
        'actual_vocal_owner_qualified':False, 'wet_tail_occupancy':'unknown',
        'word_phrase_feasibility':'not_established'}


def observe_reports(request, reports, *, rhythm_observations=None):
    """Produce connected planner constraints once from original automatic reports."""
    from djai.contracts import validate_report
    if len(request['tracks']) != len(reports):
        raise ValueError('Every uploaded report is required.')
    original = C._buffer([request,reports,rhythm_observations]); entries = []
    if rhythm_observations is not None and len(rhythm_observations)!=len(reports):
        raise ValueError('Every selected original rhythm observation is required.')
    for index,(track,report) in enumerate(zip(request['tracks'],reports)):
        validate_report(report)
        if report['source']['sha256'] != track['source_sha256']:
            raise ValueError('Natural role report belongs to another uploaded original.')
        duration = report['source']['duration_seconds']
        selected=report['analysis']['rhythm'] if rhythm_observations is None else rhythm_observations[index]
        if rhythm_observations is not None and (selected.get('source_sha256')!=report['source']['sha256']
                or selected.get('source_duration_seconds')!=duration):
            raise ValueError('Selected learned geometry belongs to another original source.')
        geometry = observe_geometry(selected,duration)
        whole_voice = observe_voice(report,0,duration)
        word_context = prepare_cut_evidence(report)
        windows = []
        # Retain every bounded window; do not choose by reference or invent a
        # confidence from a descriptive dominant pulse-count fraction.
        for window in geometry['windows']:
            start,end = window['source_start_seconds'],window['source_end_seconds']
            words = observe_words(report,start,end,prepared_context=word_context)
            windows.append({'geometry':window,'word_observation':words,
                'dry_voice_context':'original_whole_source_query_separate; selected_window_occupancy_unqualified',
                'candidate_constraint':'exclude_detected_word_crossing' if words['detected_crossings'] else 'conditional_unknown_coverage',
                'same_source_accompaniment_quality':'not_assessed_on_this_window',
                'residual_voice_absence':None, 'full_wet_tail_occupancy':'unknown',
                'eligible_for_playable_output':False})
        entries.append({'source_reference':{'path':track['source_path'],'bytes':track['source_bytes'],
                'sha256':track['source_sha256']},'report_semantic_sha256':C._digest(report),
            'role_observations':{'geometry':geometry,'whole_source_voice_observation':whole_voice,
                                 'candidate_windows':windows},
            'positive_policy_admission':'not_available'})
    if C._buffer([request,reports,rhythm_observations]) != original:
        raise ValueError('Original natural role inputs changed.')
    return {'schema':'natural-prepared-entry-evidence-v1',
        'purpose':'natural_observation_and_independent_qualification','status':'observed_only',
        'source_entries':entries,'new_worker_calls':0,'render_count':0,
        'calibration_policy_reference':None,'render_authorized':False,
        'scope':'Original model/report observations constrain candidates; they do not establish natural physical bars, instrumental audio, absence, phrases or wet-tail coverage.'}
