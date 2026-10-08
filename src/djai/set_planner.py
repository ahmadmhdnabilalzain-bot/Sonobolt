"""Bounded automatic planning from source-bound maps and customer duration."""
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
import math
from statistics import median

from .contracts import validate_report
from .mix_instructions import parse_mix_instructions
from .cut_boundaries import prepare_cut_evidence
from .word_execution import (_cut_conflict, _fade_conflict, _paired_transition,
                             _paired_cost, _fraction_record)

RATE = 44100
PULSES = 4
POLICY = 'observed-paired-word-boundary-set-planner-v1'


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
        ensure_ascii=False, allow_nan=False).encode('utf-8')).hexdigest()


def _validate(request, reports):
    if not isinstance(request, dict):
        raise ValueError('Request must be an object.')
    identity = {k: v for k, v in request.items() if k != 'request_sha256'}
    if _digest(identity) != request.get('request_sha256'):
        raise ValueError('Request identity changed after preparation.')
    target = request.get('target_frames')
    tracks = request.get('tracks')
    if (request.get('request_schema_version') != '1.0' or request.get('sample_rate_hz') != RATE
            or request.get('all_uploaded_tracks_required') is not True
            or isinstance(target, bool) or not isinstance(target, int) or not 2 <= target <= 1200*RATE
            or not isinstance(tracks, list) or not 2 <= len(tracks) <= 20
            or not isinstance(reports, list) or len(reports) != len(tracks)):
        raise ValueError('Unsupported prepared request or map count.')
    ids = set()
    for index, (track, report) in enumerate(zip(tracks, reports)):
        if (not isinstance(track, dict) or not isinstance(track.get('track_id'), str)
                or not 1 <= len(track['track_id']) <= 128 or track['track_id'] in ids):
            raise ValueError('Source track IDs must be unique.')
        ids.add(track['track_id'])
        if (isinstance(track.get('upload_index'), bool) or track.get('upload_index') != index
                or not isinstance(track.get('source_path'), str) or not 1 <= len(track['source_path']) <= 32768):
            raise ValueError('Source upload order/path is invalid.')
        validate_report(report)
        if (report['source']['sha256'] != track.get('source_sha256')
                or abs(report['source']['duration_seconds']-track['source_header']['duration_seconds']) > .1):
            raise ValueError('Analysis source identity or duration differs from the uploaded source.')
    return target, tracks


def _candidate_indices(beats, tempo, cursor, target, remaining, suffix_capacity, suffix_minimum):
    """Bound search while keeping nearby fair-duration pulse exits."""
    low, high = PULSES+2, len(beats)-1
    if high < low:
        return []
    desired = (target-cursor)/remaining/RATE
    center = min(range(low, high+1), key=lambda k: abs((beats[k-PULSES]-beats[0])/tempo-desired))
    indices = {round(low+(high-low)*j/31) for j in range(32)}
    indices.update(range(max(low, center-4), min(high, center+4)+1))
    for contribution in (target-cursor-suffix_capacity, target-cursor-suffix_minimum):
        near = min(range(low, high+1), key=lambda k: abs((beats[k-PULSES]-beats[0])/tempo*RATE-contribution))
        indices.update(range(max(low, near-2), min(high, near+2)+1))
    return sorted(indices)


def _placement_pair(item, incoming, cursor, length, overlap):
    outgoing = {**item['track'], 'source_start_seconds': item['beats'][0],
                'tempo_multiplier': item['tempo'], 'start_frame': cursor}
    following = {**incoming['track'], 'source_start_seconds': incoming['beats'][0],
                 'tempo_multiplier': incoming['tempo'], 'start_frame': cursor+length-overlap}
    edge = {'technique': 'bass_exchange', 'start_frame': following['start_frame'], 'frames': overlap}
    contexts = {item['track']['track_id']: item['word_context'],
                incoming['track']['track_id']: incoming['word_context']}
    return _paired_transition(0, edge, outgoing, following, contexts)


def _solution_pairs(ordered, solved):
    cursor = 0
    cost = Fraction()
    fully_covered = True
    for index, (length, overlap, unused_exit, unused_residual) in enumerate(solved[2]):
        row = _placement_pair(ordered[index], ordered[index+1], cursor, length, overlap)
        fully_covered = fully_covered and row['coverage_status'] == 'estimated'
        cost += _paired_cost(row)
        cursor += length-overlap
    return fully_covered, cost


def _solve(ordered, target, *, paired=False):
    # Cues remain the original first pulses; no later-entry search is introduced.
    if any(_cut_conflict(item['word_context'], item['beats'][0]) for item in ordered):
        return None
    fade_in = min(RATE//100, target//4)
    fade_out = min(RATE//10, target//4)
    first = ordered[0]
    if _fade_conflict(first['word_context'], first['beats'][0],
                      first['beats'][0]+fade_in/RATE*first['tempo']):
        return None
    # Original fairness remains the default pass. The optional second pass uses
    # the same candidate/beam limits and only fully estimated-covered overlaps.
    # cursor, previous overlap, fairness, choices, exact paired union frames
    beam = [(0, 0, 0., [], Fraction())]
    ideal = target/len(ordered)
    for index, item in enumerate(ordered[:-1]):
        beats, tempo = item['beats'], item['tempo']
        incoming = ordered[index+1]
        # This deck enters at its original first pulse. Only the four intervals
        # used by that incoming overlap need the local regularity contract.
        if any(abs((incoming['beats'][j+1]-incoming['beats'][j]-incoming['period'])
                   /incoming['tempo']) > .08 for j in range(PULSES)):
            return None
        suffix_capacity = sum(math.floor((x['duration']-x['beats'][0])/x['tempo']*RATE) for x in ordered[index+1:])
        suffix_minimum = sum(round(2*x['period']/x['tempo']*RATE) for x in ordered[index+1:])
        options = []
        for cursor, previous, cost, choices, pair_cost in beam:
            for k in _candidate_indices(beats, tempo, cursor, target, len(ordered)-index, suffix_capacity, suffix_minimum):
                if any(abs((beats[j+1]-beats[j]-item['period'])/tempo) > .08
                       for j in range(k-PULSES, k)):
                    continue
                length = round((beats[k]-beats[0])/tempo*RATE)
                available = math.floor((item['duration']-beats[0])/tempo*RATE)
                if length > available:
                    length = available if length-available == 1 else length
                if length > available:
                    continue
                overlap = round((beats[k]-beats[k-PULSES])/tempo*RATE)
                if length < 2 or overlap < 2:
                    continue
                # The renderer consumes integer frames, not the nominal pulse.
                native_exit = beats[0]+length/RATE*tempo
                if _cut_conflict(item['word_context'], native_exit):
                    continue
                if length < previous+overlap+round(2*item['period']/tempo*RATE):
                    continue
                next_cursor = cursor+length-overlap
                if next_cursor <= cursor or next_cursor+overlap >= target:
                    continue
                if not suffix_minimum <= target-next_cursor <= suffix_capacity:
                    continue
                # Compare actual local source pulses after both deck transforms.
                residuals = [abs((beats[k-PULSES+j]-beats[0])/tempo*RATE
                    -(length-overlap)-(incoming['beats'][j]-incoming['beats'][0])/incoming['tempo']*RATE)/RATE
                    for j in range(PULSES+1)]
                if max(residuals) > .08:
                    continue
                contribution = length-overlap
                new_cost = cost+((contribution-ideal)/ideal)**2
                new_pair_cost = pair_cost
                if paired:
                    observation = _placement_pair(item, incoming, cursor, length, overlap)
                    if observation['coverage_status'] != 'estimated':
                        continue
                    new_pair_cost += _paired_cost(observation)
                options.append((next_cursor, overlap, new_cost,
                                choices+[(length, overlap, k, max(residuals))], new_pair_cost))
        options.sort(key=lambda row: ((row[4], row[2], abs(target-row[0]), row[0]) if paired
                                      else (row[2], abs(target-row[0]), row[0])))
        # Preserve distinct placements; prevents duplicate paths consuming the beam.
        beam = []
        seen = set()
        for row in options:
            key = row[:2]
            if key not in seen:
                seen.add(key)
                beam.append(row)
            if len(beam) == 32:
                break
        if not beam:
            return None
    last = ordered[-1]
    feasible = []
    for cursor, previous, cost, choices, pair_cost in beam:
        length = target-cursor
        minimum = previous+round(2*last['period']/last['tempo']*RATE)
        available = math.floor((last['duration']-last['beats'][0])/last['tempo']*RATE)
        if minimum <= length <= available:
            native_exit = last['beats'][0]+length/RATE*last['tempo']
            fade_start = last['beats'][0]+(length-fade_out)/RATE*last['tempo']
            if (_cut_conflict(last['word_context'], native_exit)
                    or _fade_conflict(last['word_context'], fade_start, native_exit)):
                continue
            feasible.append((cost+((length-ideal)/ideal)**2, cursor, choices, length, pair_cost))
    if not feasible:
        return None
    return min(feasible, key=lambda x: ((x[4], x[0], x[1]) if paired else (x[0], x[1])))[:4]


def plan_mix(request, reports):
    """Select all tracks, pulses and duration jointly for the technical pilot.

    This deterministic policy requires stable estimated pulses in used overlaps.
    Its ordering and EQ choice are uncalibrated heuristics, not artistic grades.
    """
    target, tracks = _validate(request, reports)
    instructions = parse_mix_instructions(request['instructions']['text'])
    base = {'planner_policy': POLICY, 'request_sha256': request['request_sha256'],
            'instructions': instructions}
    if instructions['status'] == 'unresolved_syntax':
        return {**base, 'status': 'unsupported', 'reason': 'Mandatory instruction syntax is unresolved.'}
    if any(c['kind'] == 'exit_after_section' for c in instructions['constraints']):
        return {**base, 'status': 'unsupported',
                'reason': 'Verified chorus identity and occurrence boundaries are not available.'}
    items = []
    for track, report in zip(tracks, reports):
        rhythm = report['analysis']['rhythm']
        duration = min(report['source']['duration_seconds'], track['source_header']['duration_seconds'])
        beats = [b for b in rhythm['beats_seconds'] if b <= duration]
        if rhythm['status'] != 'estimated' or len(beats) < 2*PULSES+3:
            return {**base, 'status': 'unsupported', 'reason': 'Every source requires a usable estimated pulse grid.'}
        period = median(b-a for a, b in zip(beats, beats[1:]))
        if not .15 <= period <= 2 or len(beats) > 12000:
            return {**base, 'status': 'unsupported', 'reason': 'Pulse clock is outside the bounded 30-400 BPM technical policy.'}
        items.append({'track': track, 'beats': beats, 'period': period,
                      'bpm': 60/period, 'duration': duration,
                      'report_sha256': _digest(report),
                      'word_context': prepare_cut_evidence(report)})
    low = max(.8*i['bpm'] for i in items)
    high = min(1.25*i['bpm'] for i in items)
    if low > high:
        return {**base, 'status': 'unsupported', 'reason': 'Source tempos lack a common supported rendering tempo.'}
    common = min(high, max(low, median(i['bpm'] for i in items)))
    for item in items:
        item['tempo'] = common/item['bpm']
        if abs(item['tempo']-1) < 1e-12:
            item['tempo'] = 1.
    preserve = any(c['kind'] == 'preserve_upload_order' for c in instructions['constraints'])
    # Stable low-to-high source tempo is a bounded heuristic, with no 20! enumeration.
    ordered = items if preserve else sorted(items, key=lambda x: (x['bpm'], x['track']['upload_index']))
    solved = _solve(ordered, target)
    if solved is None:
        upper = sum(math.floor((x['duration']-x['beats'][0])/x['tempo']*RATE) for x in ordered)
        lower = sum(math.floor(2*x['period']/x['tempo']*RATE) for x in ordered)
        proven = target > upper or target < lower
        return {**base, 'status': 'infeasible' if proven else 'unsupported',
                'reason': ('Duration violates available content bounds.' if proven else
                           'Bounded local-transition pulse search exhausted; this does not prove general infeasibility.')}
    incumbent = solved
    fully_covered, original_pair_cost = _solution_pairs(ordered, incumbent)
    selected_pair_cost = original_pair_cost
    if fully_covered:
        alternative = _solve(ordered, target, paired=True)
        if alternative is not None:
            covered, cost = _solution_pairs(ordered, alternative)
            # Always retain the original eligible incumbent as a fallback; a
            # different beam cannot turn its valid plan into an unsupported one.
            if covered and (cost, alternative[0], alternative[1]) < (
                    original_pair_cost, incumbent[0], incumbent[1]):
                solved, selected_pair_cost = alternative, cost
    paired_selection = {
        'policy': 'fully-covered-paired-word-union-before-fairness-v1',
        'status': ('optimized_comparable_estimates' if fully_covered else
                   'unoptimized_due_unknown_incumbent'),
        'original_paired_duration_frames': _fraction_record(original_pair_cost),
        'selected_paired_duration_frames': _fraction_record(selected_pair_cost),
        'original_fairness_cost': incumbent[0], 'selected_fairness_cost': solved[0],
        'geometry_changed': solved[2:] != incumbent[2:],
        'voice_absence_established': False, 'artistic_quality_status': 'not_evaluated'}
    _, _, choices, final_length = solved
    scheduled, transitions, evidence = [], [], []
    cursor = 0
    for index, item in enumerate(ordered):
        length = choices[index][0] if index < len(choices) else final_length
        track = item['track']
        scheduled.append({'track_id': track['track_id'], 'source_path': track['source_path'],
            'source_sha256': track['source_sha256'], 'source_start_seconds': item['beats'][0],
            'tempo_multiplier': item['tempo'], 'start_frame': cursor, 'frames': length})
        evidence.append({'track_id': track['track_id'], 'analysis_sha256': item['report_sha256'],
                         'median_source_pulse_seconds': item['period'],
                         'exit_source_pulse_index': choices[index][2] if index < len(choices) else None,
                         'transition_max_pulse_residual_seconds': choices[index][3] if index < len(choices) else None})
        if index < len(choices):
            overlap = choices[index][1]
            cursor += length-overlap
            transitions.append({'outgoing_track_id': track['track_id'],
                'incoming_track_id': ordered[index+1]['track']['track_id'],
                'start_frame': cursor, 'frames': overlap, 'technique': 'bass_exchange'})
    limitations = ['Estimated pulse grids are not verified downbeats or phrases.',
                   'Ordering, four-pulse overlaps and bass exchange are uncalibrated technical policies.',
                   'Pulse stability is checked only in used overlaps; irregular timing elsewhere is not corrected.',
                   'Observed accepted-word ingress/dry-exit crossings and master-fade intersections are avoided; unknown coverage remains unknown.',
                   'Paired bass-overlap decisions compare only fully covered accepted estimates; unknown zero is not absence.',
                   'The exact final tail may still cut unobserved or incorrectly estimated musical or lyrical content.',
                   'Instrument, lyric, harmonic, stylistic and artistic compatibility are not established.']
    plan = {'plan_schema_version': 'scheduled-performance-plan-v1', 'sample_rate_hz': RATE,
            'target_frames': target, 'request_sha256': request['request_sha256'],
            'tracks': scheduled, 'transitions': transitions,
            'master_fade_in_frames': min(RATE//100, target//4),
            'master_fade_out_frames': min(RATE//10, target//4),
            'planning_evidence': {'policy': POLICY, 'common_output_bpm': common,
                                  'paired_word_selection': paired_selection,
                                  'tracks': evidence, 'limits': {'beam_width': 32, 'maximum_exit_candidates': 51}},
            'limitations': limitations}
    from .word_execution import observe_word_plan
    plan['planning_evidence']['observed_word_boundaries'] = observe_word_plan(request, reports, plan)
    return {**base, 'status': 'planned', 'plan': deepcopy(plan), 'plan_sha256': _digest(plan),
            'limitations': limitations}
