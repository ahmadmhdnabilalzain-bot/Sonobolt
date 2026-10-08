"""Original-report word timing observations, not lyric or phrase accuracy.

Avoid observed accepted-word crossings and master-fade intersections, while
retaining original report identities and explicit unknown coverage.
"""
from copy import deepcopy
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
