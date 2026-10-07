"""Bounded source-observation-driven control trials; no artistic ranking."""
from copy import deepcopy
import hashlib
import json
import math
from statistics import median

import numpy as np

from .cut_boundaries import prepare_cut_evidence, observe_cut_boundaries
from .passage_activity import summarize_activity
from .technique_controls_staged import RATE, validate_controls, integer, number

POLICY = 'observed-pulse-cut-stem-technical-candidates-v1'


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def source_time(track, output_frame):
    return track['source_start_seconds']+(output_frame-track['start_frame'])/RATE*track['tempo_multiplier']


def _activity_input(report):
    activity = report['analysis'].get('source_activity')
    if activity is None:
        return None
    duration = report['source']['duration_seconds']
    if (not isinstance(activity, dict) or activity.get('status') != 'complete'
            or activity.get('capability_status') != 'measured'
            or activity.get('source_sha256') != report['source']['sha256']
            or abs(number(activity.get('duration_seconds'), 'activity duration', 1e-9, 1200)-duration) > .001):
        raise ValueError('Source activity must be complete and bound to the source timeline.')
    for key in ('implementation_fingerprint', 'separation_sha256', 'separation_model_sha256'):
        value = activity.get(key)
        if not isinstance(value, str) or len(value) != 64 or any(c not in '0123456789abcdef' for c in value):
            raise ValueError('Source activity lacks valid implementation/separation provenance.')
    if (not isinstance(activity.get('separation_model'), dict)
            or activity['separation_model'].get('sha256') != activity['separation_model_sha256']
            or not isinstance(activity.get('separation_path'), str)
            or not 1 <= len(activity['separation_path']) <= 32768):
        raise ValueError('Source activity model/manifest identity is inconsistent.')
    config = activity.get('configuration')
    if not isinstance(config, dict) or any(config.get(key) != expected for key, expected in
            [('sample_rate_hz', RATE), ('channels', 2), ('window_frames', RATE//4), ('window_seconds', .25)]):
        raise ValueError('Unsupported source activity measurement configuration.')
    windows = activity.get('windows')
    if not isinstance(windows, list) or not 1 <= len(windows) <= 4801:
        raise ValueError('Invalid bounded source activity windows.')
    previous = 0.
    for row in windows:
        start = number(row.get('start_seconds'), 'activity window start', 0, duration+.001)
        end = number(row.get('end_seconds'), 'activity window end', 0, duration+.001)
        frames = integer(row.get('frames'), 'activity window frames', 1, RATE//4)
        if abs(start-previous) > 1e-6 or end <= start or abs((end-start)*RATE-frames) > 1e-3:
            raise ValueError('Activity windows must retain canonical contiguous frame coverage.')
        previous = end
        stems = row.get('stems')
        if not isinstance(stems, dict) or set(stems) != {'drums', 'bass', 'other', 'vocals'}:
            raise ValueError('Source activity must retain all four named estimates.')
        shares, levels = [], []
        for item in stems.values():
            rms = number(item.get('rms'), 'stem RMS', 0, np.finfo(float).max)
            peak = number(item.get('sample_peak'), 'stem peak', 0, np.finfo(float).max)
            if rms > peak+1e-7:
                raise ValueError('Stem RMS exceeds sample peak.')
            if item.get('rms_dbfs') is not None:
                number(item['rms_dbfs'], 'stem dBFS', -10000, 10000)
            share = item.get('sum_stem_energy_fraction')
            shares.append(None if share is None else number(share, 'stem fraction', 0, 1))
            levels.append(rms)
        if any(share is None for share in shares):
            if not all(share is None for share in shares) or any(levels):
                raise ValueError('Null stem fractions require literal zero in every estimate.')
        elif abs(sum(shares)-1) > 1e-6:
            raise ValueError('Stem energy fractions must sum to one.')
    if abs(previous-activity['duration_seconds']) > 1e-6 or abs(previous-duration) > .001:
        raise ValueError('Source activity does not cover the complete source timeline.')
    encoder = json.JSONEncoder(sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)
    hashed, size = hashlib.sha256(), 0
    for piece in encoder.iterencode(activity):
        encoded = piece.encode(); size += len(encoded)
        if size > 16*1024**2:
            raise ValueError('Source activity provenance exceeds the bounded artifact budget.')
        hashed.update(encoded)
    return {'input_sha256': hashed.hexdigest(), 'implementation_fingerprint': activity['implementation_fingerprint'],
            'separation_sha256': activity['separation_sha256'], 'separation_model_sha256': activity['separation_model_sha256']}


def _range_observation(context, start, end):
    result = {'start_seconds': start, 'end_seconds': end}
    for kind in ('notes', 'words'):
        branch = getattr(context, kind)
        if branch is None:
            result[kind] = {'status': 'unknown', 'intersection_count': None}
            continue
        cursor = start
        for a, b in sorted(branch['coverage'].tolist()):
            if a > cursor+1e-9:
                break
            if b >= cursor:
                cursor = max(cursor, b)
            if cursor >= end:
                break
        intervals = branch['intervals']
        count = int(np.count_nonzero((intervals[:, 0] < end) & (intervals[:, 1] > start)))
        result[kind] = {'status': 'estimated' if cursor >= end else 'unknown',
                        'intersection_count': count if cursor >= end else None}
    return result


def _region_evidence(plan, index, candidate, contexts):
    tracks = plan['tracks']; regions = []
    if candidate['kind'] == 'cut_exchange':
        edge = candidate['transition']
        for track in tracks[index:index+2]:
            a = source_time(track, edge['cut_start_frame'])
            b = source_time(track, edge['cut_start_frame']+edge['cut_frames'])
            regions.append((track, a, b, [a, b]))
    else:
        control = candidate['effect_automation'][0]; track = tracks[index]
        a = track['source_start_seconds']+control['prepared_start_frame']/RATE*track['tempo_multiplier']
        b = a+control['source_frames']/RATE*track['tempo_multiplier']
        boundaries = [a, b]
        if candidate['kind'] == 'scratch':
            boundaries += [a+row['value']/RATE*track['tempo_multiplier'] for row in control['position_knots']]
        regions.append((track, a, b, sorted(set(boundaries))))
    observations, reasons = [], []
    for track, a, b, boundaries in regions:
        context = contexts[track['track_id']]
        cuts = observe_cut_boundaries(context, [{'id': f'control-boundary-{i}', 'time_seconds': time}
                                                for i, time in enumerate(boundaries)])
        interval = _range_observation(context, a, b)
        observations.append({'track_id': track['track_id'], 'boundary_observations': cuts, 'source_interval': interval})
        if any(row[kind]['status'] != 'estimated' for row in cuts['cuts'] for kind in ('notes', 'words')) or any(
                interval[kind]['status'] != 'estimated' for kind in ('notes', 'words')):
            reasons.append('Actual source control region has unknown note/word coverage.')
        elif any(row[kind]['count'] for row in cuts['cuts'] for kind in ('notes', 'words')) or (
                candidate['kind'] == 'cut_exchange' and any(interval[kind]['intersection_count'] for kind in ('notes', 'words'))):
            reasons.append('Observed estimated events intersect an actual source control boundary/ramp.')
    return observations, reasons


def _consider(plan, index, candidate, contexts, row, reports):
    try:
        _trial_valid(plan, index, candidate)
        observations, reasons = _region_evidence(plan, index, candidate, contexts)
    except ValueError as error:
        row['excluded'].append({'kind': candidate['kind'], 'reason': str(error)})
        return
    candidate['region_observations'] = observations
    if candidate['kind'] in ('echo', 'scratch'):
        region = observations[0]['source_interval']
        track_id = observations[0]['track_id']
        activity = summarize_activity(reports[track_id], region['start_seconds'], region['end_seconds'])
        candidate['stem_observation'] = activity
        candidate['stem_input_identity'] = row['stem_input_identity']
        vocal = activity['stems']['vocals']['sum_stem_energy_fraction'] if activity else None
        drums = activity['stems']['drums']['sum_stem_energy_fraction'] if activity else None
        if vocal is None:
            reasons.append('Actual effect-region separated-vocal energy is unknown.')
        elif vocal > .1:
            reasons.append('Actual effect-region estimated vocal energy exceeds the uncalibrated .1 trial threshold.')
        if candidate['kind'] == 'scratch' and (drums is None or drums < .4):
            reasons.append('Actual scratch-region estimated drum energy does not meet the uncalibrated .4 trial threshold.')
    if reasons:
        row['excluded'].append({'kind': candidate['kind'], 'reason': '; '.join(reasons), 'region_observations': observations})
    else:
        row['candidates'].append(candidate)


def _inputs(plan, reports):
    if (not isinstance(plan, dict) or plan.get('plan_schema_version') not in
            ('scheduled-performance-plan-v1', 'scheduled-performance-plan-v2')
            or plan.get('sample_rate_hz') != RATE or not isinstance(reports, dict)):
        raise ValueError('Source-bound scheduled plan and maps keyed by track ID are required.')
    tracks, edges = plan.get('tracks'), plan.get('transitions')
    if plan.get('effect_automation') or (plan['plan_schema_version'] == 'scheduled-performance-plan-v1' and 'effect_automation' in plan):
        raise ValueError('Proposals require an unmodified baseline schedule, not existing effect automation.')
    target = integer(plan.get('target_frames'), 'target', 2)
    if not isinstance(tracks, list) or not 2 <= len(tracks) <= 20 or not isinstance(edges, list) or len(edges) != len(tracks)-1:
        raise ValueError('Invalid bounded plan geometry.')
    ids = set()
    contexts, periods, activity_identities = {}, {}, {}
    for track in tracks:
        identifier = track.get('track_id')
        if not isinstance(identifier, str) or identifier in ids or identifier not in reports:
            raise ValueError('Unique source-bound track reports are required.')
        ids.add(identifier)
        report = reports[identifier]
        if report['source']['sha256'] != track['source_sha256']:
            raise ValueError('Analysis belongs to another source identity.')
        duration = number(report['source']['duration_seconds'], 'source duration', 1e-9, 1200)
        start = integer(track['start_frame'], 'track placement')
        frames = integer(track['frames'], 'track length', 2)
        number(track['source_start_seconds'], 'source cue', 0, 1200)
        number(track['tempo_multiplier'], 'tempo multiplier', .8, 1.25)
        if start+frames > target or source_time(track, start+frames) > duration+1e-6:
            raise ValueError('Scheduled passage exceeds source or output bounds.')
        contexts[identifier] = prepare_cut_evidence(report)
        activity_identities[identifier] = _activity_input(report)
        rhythm = report['analysis'].get('rhythm')
        if rhythm is None or rhythm.get('status') != 'estimated':
            periods[identifier] = None
            continue
        beats = rhythm.get('beats_seconds')
        if not isinstance(beats, list) or not 2 <= len(beats) <= 12000:
            raise ValueError('Invalid bounded pulse evidence.')
        for ordinal, beat in enumerate(beats):
            number(beat, 'pulse', 0, duration+.001)
            if ordinal and beat <= beats[ordinal-1]:
                raise ValueError('Pulse timestamps must advance strictly.')
        period = median(b-a for a, b in zip(beats, beats[1:]))
        periods[identifier] = period if .15 <= period <= 2 else None
    if set(reports) != ids or tracks[0]['start_frame'] != 0 or tracks[-1]['start_frame']+tracks[-1]['frames'] != target:
        raise ValueError('Reports and exact endpoint geometry must match the scheduled sources.')
    for index, edge in enumerate(edges):
        a, b = tracks[index:index+2]
        expected = {'outgoing_track_id': a['track_id'], 'incoming_track_id': b['track_id'],
                    'start_frame': b['start_frame'], 'frames': a['start_frame']+a['frames']-b['start_frame'],
                    'technique': 'bass_exchange'}
        if edge != expected or expected['frames'] < 2 or b['start_frame'] <= a['start_frame'] or b['start_frame']+b['frames'] <= a['start_frame']+a['frames']:
            raise ValueError('Proposal input requires the exact baseline bass exchange schedule.')
        if index and b['start_frame'] < tracks[index-1]['start_frame']+tracks[index-1]['frames']:
            raise ValueError('Proposal input cannot activate three source identities.')
    return tracks, edges, contexts, periods, activity_identities


def _trial_valid(plan, index, candidate):
    trial = deepcopy(plan)
    trial['plan_schema_version'] = 'scheduled-performance-plan-v2'
    trial['transitions'][index] = candidate.get('transition', trial['transitions'][index])
    trial['effect_automation'] = candidate.get('effect_automation', [])
    validate_controls(trial, trial['tracks'], trial['target_frames'])


def propose_technique_candidates(plan, reports_by_track_id):
    """Offer at most four candidates per edge; bass exchange remains default.

    Zero observed note/word crossings is not verified content absence. Stem
    ratios are separated estimates. Thresholds gate technical trials only and
    have no calibrated artistic interpretation. Nothing is auto-promoted.
    """
    tracks, edges, contexts, periods, activity_identities = _inputs(plan, reports_by_track_id)
    rows = []
    for index, edge in enumerate(edges):
        outgoing, incoming = tracks[index:index+2]
        row = {'transition_index': index, 'candidates': [{'kind': 'bass_exchange', 'status': 'technical_candidate',
               'transition': deepcopy(edge), 'effect_automation': []}],
               'excluded': [], 'cut_observations': [], 'stem_observation': None}
        rows.append(row)
        kinds = ('cut_exchange', 'echo', 'scratch')
        period = periods[outgoing['track_id']]
        if period is None or periods[incoming['track_id']] is None:
            row['excluded'] = [{'kind': kind, 'reason': 'Usable estimated pulse timing is unknown.'} for kind in kinds]
            continue
        middle = edge['start_frame']+(edge['frames']-1)/2
        beats = reports_by_track_id[outgoing['track_id']]['analysis']['rhythm']['beats_seconds']
        cut = round(min((outgoing['start_frame']+(beat-outgoing['source_start_seconds'])/outgoing['tempo_multiplier']*RATE
                        for beat in beats), key=lambda frame: abs(frame-middle)))
        ramp = min(RATE//100, edge['frames']//4)
        begin = cut-ramp//2
        if ramp < 2 or not edge['start_frame'] <= begin < begin+ramp <= edge['start_frame']+edge['frames']:
            row['excluded'] = [{'kind': kind, 'reason': 'Pulse-aligned cut ramp does not fit this overlap.'} for kind in kinds]
            continue
        observations = []
        residuals = []
        for track in (outgoing, incoming):
            time = source_time(track, cut)
            observation = observe_cut_boundaries(contexts[track['track_id']], [{'id': 'candidate-cut', 'time_seconds': time}])
            observations.append(observation)
            own_beats = reports_by_track_id[track['track_id']]['analysis']['rhythm']['beats_seconds']
            residuals.append(min(abs(beat-time)/track['tempo_multiplier'] for beat in own_beats))
        row.update(cut_observations=observations, pulse_residual_seconds=residuals,
                   rhythm_inputs_sha256=digest({track['track_id']: {
                       'source_sha256': track['source_sha256'],
                       'beats_seconds': reports_by_track_id[track['track_id']]['analysis']['rhythm']['beats_seconds'],
                       'status': reports_by_track_id[track['track_id']]['analysis']['rhythm']['status']}
                       for track in (outgoing, incoming)}))
        boundaries = [obs['cuts'][0] for obs in observations]
        unknown = any(boundary[kind]['status'] != 'estimated' for boundary in boundaries for kind in ('notes', 'words'))
        crossing = any(boundary[kind]['count'] not in (0, None) for boundary in boundaries for kind in ('notes', 'words'))
        if unknown or crossing or max(residuals) > .08:
            reason = ('Note/word boundary coverage is unknown.' if unknown else
                      'Observed estimated note/word crossing blocks these trial controls.' if crossing else
                      'Incoming/outgoing estimated pulses exceed the .08-second trial alignment policy.')
            row['excluded'] = [{'kind': kind, 'reason': reason} for kind in kinds]
            continue
        cut_edge = {**deepcopy(edge), 'technique': 'cut_exchange', 'cut_start_frame': begin, 'cut_frames': ramp}
        candidate = {'kind': 'cut_exchange', 'status': 'technical_candidate', 'transition': cut_edge, 'effect_automation': []}
        _consider(plan, index, candidate, contexts, row, reports_by_track_id)
        source_start = source_time(outgoing, edge['start_frame'])
        source_end = source_time(outgoing, edge['start_frame']+edge['frames'])
        activity = summarize_activity(reports_by_track_id[outgoing['track_id']], source_start, source_end)
        row['stem_observation'] = activity
        row['stem_input_identity'] = activity_identities[outgoing['track_id']]
        if activity is None:
            row['excluded'] += [{'kind': kind, 'reason': 'Selected source stem activity is unknown.'} for kind in ('echo', 'scratch')]
            continue
        pulse_frames = round(period/outgoing['tempo_multiplier']*RATE)
        common = {'transition_index': index, 'track_id': outgoing['track_id'],
                  'source_sha256': outgoing['source_sha256']}
        echo_start = edge['start_frame']+edge['frames']-pulse_frames
        echo_control = {**common, 'kind': 'echo', 'prepared_start_frame': echo_start-outgoing['start_frame'],
            'source_frames': pulse_frames, 'start_frame': echo_start, 'delay_frames': pulse_frames,
            'decays': [.5, .25], 'wet_gain': .25, 'output_end_frame': echo_start+3*pulse_frames}
        candidate = {'kind': 'echo', 'status': 'technical_candidate', 'effect_automation': [echo_control]}
        _consider(plan, index, candidate, contexts, row, reports_by_track_id)
        length = pulse_frames
        peak = (length-1)//2
        if length < 4:
            row['excluded'].append({'kind': 'scratch', 'reason': 'Scratch motion needs at least four output frames.'})
            continue
        scratch_control = {**common, 'kind': 'scratch',
            'prepared_start_frame': edge['start_frame']-outgoing['start_frame'], 'source_frames': length,
            'start_frame': edge['start_frame'], 'frames': length, 'wet_gain': .35, 'half_width': 32,
            'output_end_frame': edge['start_frame']+length,
            'position_knots': [{'frame': 0, 'value': float(peak)}, {'frame': peak, 'value': 0.},
                               {'frame': length-1, 'value': float(peak)}],
            'gain_knots': [{'frame': 0, 'value': 0.}, {'frame': peak, 'value': 1.}, {'frame': length-1, 'value': 0.}],
            'dry_gain_knots': [{'frame': 0, 'value': 1.}, {'frame': peak, 'value': .65}, {'frame': length-1, 'value': 1.}]}
        candidate = {'kind': 'scratch', 'status': 'technical_candidate', 'effect_automation': [scratch_control]}
        _consider(plan, index, candidate, contexts, row, reports_by_track_id)
    return {'status': 'bounded_technical_candidates', 'policy': POLICY, 'default': 'bass_exchange',
        'plan_sha256': digest(plan), 'transitions': rows, 'artistic_ranking': 'unavailable',
        'limits': {'maximum_candidates_per_transition': 4, 'maximum_effect_returns_per_candidate': 1},
        'limitations': ['Estimated zero crossings do not prove phrase/note/word preservation.',
            'Separated energy thresholds are uncalibrated; low scores never establish voice absence.',
            'These are source-bound executable technical trials, not a ranking or selection by expert musical quality.',
            'The caller must validate source media and render/audit alternatives before any performance decision.']}
