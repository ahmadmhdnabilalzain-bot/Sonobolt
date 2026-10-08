"""Original-report word timing observations, not lyric or phrase accuracy.

Avoid observed accepted-word crossings and master-fade intersections, while
retaining original report identities and explicit unknown coverage.
"""
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
from pathlib import Path

from .cache import file_hash
from .contracts import validate_report
from .cut_boundaries import prepare_cut_evidence, observe_cut_boundaries
from .performance_contract import verify_performance_execution
from .scheduled_render import _validate_plan

RATE = 44100
POLICY = 'observed-word-boundary-planner-v1'
PAIRED_POLICY = 'observed-paired-word-bass-overlap-v1'


def _buffer(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')


def _digest(value):
    return hashlib.sha256(_buffer(value)).hexdigest()


def _inputs(request, reports):
    if _digest({k:v for k,v in request.items() if k != 'request_sha256'}) != request.get('request_sha256'):
        raise ValueError('Observed-word request identity changed.')
    tracks = request['tracks']
    if not isinstance(reports, list) or len(reports) != len(tracks):
        raise ValueError('Observed-word reports must match original request sources.')
    contexts, identities = {}, {}
    for track, report in zip(tracks, reports):
        validate_report(report)
        if report['source']['sha256'] != track['source_sha256']:
            raise ValueError('Observed-word report belongs to another original source.')
        contexts[track['track_id']] = prepare_cut_evidence(report)
        identities[track['track_id']] = _digest(report)
    if len(contexts) != len(tracks):
        raise ValueError('Observed-word sources must be retained exactly once.')
    return contexts, identities


def _cut_conflict(context, time):
    """Reject positive accepted intervals without turning unknown into absence."""
    if context.words is None:
        return False
    rows = context.words['intervals']
    return bool(((rows[:, 0] < time) & (rows[:, 1] > time)).any())


def _fade_conflict(context, start, end):
    """Any positive accepted-word intersection counts, including contained words."""
    if context.words is None or start >= end:
        return False
    rows = context.words['intervals']
    return bool(((rows[:, 0] < end) & (rows[:, 1] > start)).any())


def _range(context, start, end):
    if not 0 <= start < end <= context.duration_seconds:
        raise ValueError('Word fade observation lies outside the original source timeline.')
    words = context.words
    if words is None:
        return {'status':'unknown', 'intersection_count':None,
                'covered_seconds':0., 'unknown_seconds':end-start}
    cursor = start
    covered = 0.
    for begin, finish in sorted(words['coverage'].tolist()):
        left, right = max(start, begin, cursor), min(end, finish)
        if left < right:
            covered += right-left
            cursor = right
    unknown = max(0., end-start-covered)
    return {'status':'estimated' if unknown == 0 else 'unknown',
            'intersection_count':sum(begin < end and finish > start
                for begin, finish in words['intervals'].tolist()),
            'covered_seconds':covered, 'unknown_seconds':unknown}


def _fraction_record(value):
    return {'numerator': value.numerator, 'denominator': value.denominator}


def _interval_union(rows):
    merged = []
    for start, end in sorted(rows):
        if start >= end:
            continue
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return merged


def _paired_transition(index, edge, outgoing, incoming, contexts):
    """Exact accepted-estimate union on the actual output-frame timeline."""
    first, last = edge['start_frame'], edge['start_frame']+edge['frames']
    base = {'transition_index': index, 'outgoing_track_id': outgoing['track_id'],
            'incoming_track_id': incoming['track_id'], 'technique': edge['technique'],
            'output_start_frame': first, 'output_end_frame': last}
    if edge['technique'] != 'bass_exchange':
        return {**base, 'status': 'unassessed_technique',
                'reason': 'Paired baseline observation does not assess other controls or returns.'}
    unions, regions = [], []
    for role, track in (('outgoing', outgoing), ('incoming', incoming)):
        context = contexts[track['track_id']]
        cue, tempo, origin = track['source_start_seconds'], track['tempo_multiplier'], track['start_frame']
        def project(value):
            return origin+(Fraction(value)-Fraction(cue))*RATE/Fraction(tempo)
        words = context.words
        word_rows = [] if words is None else words['intervals'].tolist()
        coverage_rows = [] if words is None else words['coverage'].tolist()
        clipped = [(max(first, project(start)), min(last, project(end))) for start, end in word_rows]
        accepted_count = sum(start < end for start, end in clipped)
        unions.append(_interval_union(clipped))
        coverage = _interval_union((max(first, project(start)), min(last, project(end)))
                                   for start, end in coverage_rows)
        covered = sum((end-start for start, end in coverage), Fraction())
        regions.append({'role': role, 'track_id': track['track_id'],
            'source_sha256': context.source_sha256,
            'start_seconds': cue+(first-origin)/RATE*tempo,
            'end_seconds': cue+(last-origin)/RATE*tempo,
            'covered_duration_frames': _fraction_record(covered),
            'unknown_duration_frames': _fraction_record(Fraction(last-first)-covered),
            'accepted_word_interval_count': accepted_count})
    # Intersect two sorted unions in linear time; recognition duplicates cannot
    # multiply duration, and touching endpoints have no positive intersection.
    intersections = []
    left = right = 0
    while left < len(unions[0]) and right < len(unions[1]):
        a, b = unions[0][left]
        c, d = unions[1][right]
        if max(a, c) < min(b, d):
            intersections.append((max(a, c), min(b, d)))
        if b <= d:
            left += 1
        else:
            right += 1
    intersections = _interval_union(intersections)
    duration = sum((end-start for start, end in intersections), Fraction())
    return {**base, 'coverage_status': 'estimated' if all(
                row['unknown_duration_frames']['numerator'] == 0 for row in regions) else 'unknown',
            'source_regions': regions, 'paired_duration_frames': _fraction_record(duration),
            'paired_duration_seconds': float(duration/RATE),
            'positive_pair_union_piece_count': len(intersections)}


def _paired_overlaps(contexts, plan):
    tracks = {track['track_id']: track for track in plan['tracks']}
    return {'policy': PAIRED_POLICY, 'status': 'accepted_estimate_observations',
            'transitions': [_paired_transition(index, edge, tracks[edge['outgoing_track_id']],
                tracks[edge['incoming_track_id']], contexts)
                for index, edge in enumerate(plan['transitions'])]}


def _paired_cost(row):
    value = row.get('paired_duration_frames')
    if (not isinstance(value, dict) or set(value) != {'numerator', 'denominator'}
            or type(value['numerator']) is not int or value['numerator'] < 0
            or type(value['denominator']) is not int or value['denominator'] <= 0):
        raise ValueError('Invalid original paired-word duration authority.')
    result = Fraction(value['numerator'], value['denominator'])
    if _fraction_record(result) != value:
        raise ValueError('Original paired-word fraction is not normalized.')
    return result


def _verify_paired_decision(observed, original):
    if (not isinstance(original, dict) or original.get('policy') != PAIRED_POLICY
            or original.get('status') != 'accepted_estimate_observations'
            or not isinstance(original.get('transitions'), list)
            or len(original['transitions']) != len(observed['transitions'])):
        raise ValueError('Original paired-word decision authority is invalid.')
    for actual, before in zip(observed['transitions'], original['transitions']):
        if not isinstance(before, dict) or any(before.get(key) != actual[key] for key in (
                'transition_index', 'outgoing_track_id', 'incoming_track_id')):
            raise ValueError('Original paired-word source association changed.')
        if actual['technique'] != 'bass_exchange':
            # This record explicitly remains unassessed; existing effect and
            # source protections still apply independently.
            continue
        if before.get('technique') != 'bass_exchange':
            raise ValueError('Original paired-word bass decision is unavailable.')
        original_regions = before.get('source_regions')
        if not isinstance(original_regions, list) or len(original_regions) != 2:
            raise ValueError('Original paired-word source authority is invalid.')
        if any(any(a.get(key) != b[key] for key in ('role', 'track_id', 'source_sha256'))
               for a, b in zip(original_regions, actual['source_regions'])):
            raise ValueError('Original paired-word source identity changed.')
        if _paired_cost(actual) > _paired_cost(before):
            raise ValueError('Paired accepted-word overlap increased after the original selected decision.')


def observe_word_plan(request, reports, plan):
    """Project actual ingress/dry-exit and complete master-fade regions.

    No content is read from references. Unknown coverage is explicit. Positive
    interval counts describe accepted estimates, never true words or absence.
    """
    contexts, identities = _inputs(request, reports)
    original = {row['track_id']:row for row in request['tracks']}
    rows = []
    for track in plan['tracks']:
        identity = original[track['track_id']]
        if (track['source_path'] != identity['source_path']
                or track['source_sha256'] != identity['source_sha256']):
            raise ValueError('Observed-word scheduled source identity changed.')
        context = contexts[track['track_id']]
        cue = track['source_start_seconds']
        exit_time = cue+track['frames']/RATE*track['tempo_multiplier']
        cuts = observe_cut_boundaries(context, [
            {'id':'ingress', 'time_seconds':cue},
            {'id':'dry_exit', 'time_seconds':exit_time}])
        fades = []
        for kind, first, last in (
                ('master_fade_in',0,plan.get('master_fade_in_frames',0)),
                ('master_fade_out',plan['target_frames']-plan.get('master_fade_out_frames',0),plan['target_frames'])):
            begin = max(first, track['start_frame'])
            end = min(last, track['start_frame']+track['frames'])
            if begin < end:
                start = cue+(begin-track['start_frame'])/RATE*track['tempo_multiplier']
                finish = cue+(end-track['start_frame'])/RATE*track['tempo_multiplier']
                fades.append({'kind':kind, 'output_start_frame':begin, 'output_end_frame':end,
                    'start_seconds':start, 'end_seconds':finish, **_range(context,start,finish)})
        rows.append({'track_id':track['track_id'], 'source_sha256':track['source_sha256'],
                     'cut_observations':cuts, 'fade_regions':fades})
    if len(rows) != len(original) or {row['track_id'] for row in rows} != set(original):
        raise ValueError('Observed-word plan lost an original source.')
    return {'policy':POLICY, 'request_sha256':request['request_sha256'],
            'report_sha256_by_track_id':identities, 'tracks':rows,
            'paired_overlaps': _paired_overlaps(contexts, plan),
            'protection_status':'observed_word_checks_required',
            'limitations':['Accepted word timing is estimated and can be wrong.',
                'Unknown coverage is not word or voice absence.',
                'No phrase, chorus, voice duration or artistic quality is established.']}


def verify_observed_word_execution(plan, rendered, *, request, reports):
    """Bind actual execution and reject positive observed word/fade conflicts."""
    original = _buffer({'request':request, 'reports':reports})
    verify_performance_execution(plan, rendered)
    _validate_plan(plan)
    observed = observe_word_plan(request, reports, plan)
    if _buffer(plan['planning_evidence'].get('observed_word_boundaries')) != _buffer(observed):
        raise ValueError('Observed-word evidence differs from original full reports or actual plan.')
    contexts, unused_identities = _inputs(request, reports)
    for track in observed['tracks']:
        for cut in track['cut_observations']['cuts']:
            if _cut_conflict(contexts[track['track_id']], cut['time_seconds']):
                raise ValueError('Observed word crosses the scheduled source ingress or dry exit.')
        if any(fade['intersection_count'] is not None and fade['intersection_count'] > 0
               for fade in track['fade_regions']):
            raise ValueError('Master fade intersects an observed accepted word.')
    if _buffer({'request':request, 'reports':reports}) != original:
        raise ValueError('Original observed-word request/report buffers changed.')
    if (rendered.get('status') != 'complete' or rendered.get('plan_sha256') != _digest(plan)
            or rendered.get('frames') != request['target_frames']):
        raise ValueError('Observed-word execution differs from the chosen original plan.')
    if file_hash(Path(rendered['path'])) != rendered['output_sha256']:
        raise ValueError('Observed-word rendered output bytes changed.')
    if any(file_hash(Path(row['source_path'])) != row['source_sha256'] for row in request['tracks']):
        raise ValueError('Observed-word original source bytes changed.')


def verify_paired_word_execution(plan, rendered, *, request, reports, original_paired_decision):
    """Retain the separate pre-selector decision without changing legacy audit API."""
    original = _buffer({'request': request, 'reports': reports, 'paired': original_paired_decision})
    verify_performance_execution(plan, rendered)
    _validate_plan(plan)
    observed = observe_word_plan(request, reports, plan)
    if _buffer(plan['planning_evidence'].get('observed_word_boundaries')) != _buffer(observed):
        raise ValueError('Paired-word evidence differs from original full reports or actual plan.')
    _verify_paired_decision(observed['paired_overlaps'], original_paired_decision)
    if _buffer({'request': request, 'reports': reports, 'paired': original_paired_decision}) != original:
        raise ValueError('Original paired-word request/report/decision buffers changed.')
    if (rendered.get('status') != 'complete' or rendered.get('plan_sha256') != _digest(plan)
            or rendered.get('frames') != request['target_frames']):
        raise ValueError('Paired-word execution differs from the chosen original plan.')
    if file_hash(Path(rendered['path'])) != rendered['output_sha256']:
        raise ValueError('Paired-word rendered output bytes changed.')
    if any(file_hash(Path(row['source_path'])) != row['source_sha256'] for row in request['tracks']):
        raise ValueError('Paired-word original source bytes changed.')
