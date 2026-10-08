"""Audit sealed control intervals against actual source/render/effect geometry.

This verifies owned-composition command controls, not functional model accuracy
or perceived DJ quality. No currently installed structure producer is eligible.
"""
import json
import math
from pathlib import Path

from .control_contract import ControlReferenceAuthority, _buffer, _sha, _file
from .performance_contract import verify_performance_execution
from .scheduled_render import _validate_plan

RATE = 44100
POLICY = 'sealed-second-chorus-control-planner-v1'


def _intersects(left, right):
    return left[0] < right[1] and right[0] < left[1]


def verify_control_execution(plan, rendered, control_reference):
    """Reject truncation, overlap, fades, suppression or protected effect reads.

    The profile is retained out of band. Independent terminal fixtures need not
    pretend their genuine no-instruction geometry came from a chorus solver.
    If a solver protection record is supplied, it must match the original bound
    qualification and the actual normalized schedule exactly.
    """
    if type(control_reference) is not ControlReferenceAuthority:
        raise ValueError('Control execution requires the sealed TEST-ONLY authority.')
    # These genuine controls/header reads finish before the authority proof.
    verify_performance_execution(plan, rendered)
    target, tracks, transitions, fades, effects = _validate_plan(plan)
    control_reference.verify()
    if control_reference._resolution_buffer is None:
        raise ValueError('Protected control authority must resolve genuine original reports first.')
    qualification = json.loads(control_reference._resolution_buffer.decode('utf-8'))
    request = json.loads(control_reference._request_buffer.decode('utf-8'))
    if (qualification['status'] != 'eligible_control_fixture'
            or plan.get('request_sha256') != qualification['request_sha256']
            or target != request['target_frames']
            or rendered.get('status') != 'complete' or rendered.get('frames') != target
            or rendered.get('sample_rate_hz') != RATE
            or rendered.get('plan_sha256') != _sha(_buffer(plan))):
        raise ValueError('Protected chorus execution is not bound to the original qualified request/plan.')
    original = {row['track_id']: row for row in request['tracks']}
    eligible = {row['track_id']: row for row in qualification['tracks']}
    if len(tracks) != 2 or set(row['track_id'] for row in tracks) != set(original):
        raise ValueError('Protected control must retain both original source identities exactly once.')
    spans = []
    for index, track in enumerate(tracks):
        identity = original[track['track_id']]
        interval = eligible[track['track_id']]['second_chorus']
        if (track['source_path'] != identity['source_path']
                or track['source_sha256'] != identity['source_sha256']
                or interval is None or track['source_start_seconds'] > interval['start_seconds']):
            raise ValueError('Protected second chorus source identity/cue changed or is unknown.')
        # Conservatively cover every output sample intersecting the continuous
        # native interval. No timing epsilon or tolerance widening is used.
        start = track['start_frame'] + math.floor(
            (interval['start_seconds']-track['source_start_seconds'])/track['tempo_multiplier']*RATE)
        end = track['start_frame'] + math.ceil(
            (interval['end_seconds']-track['source_start_seconds'])/track['tempo_multiplier']*RATE)
        if start < track['start_frame'] or end > track['start_frame']+track['frames']:
            raise ValueError('Scheduled passage truncates the protected second chorus.')
        spans.append({'track_id':track['track_id'], 'source_sha256':track['source_sha256'],
            'source_interval':interval, 'output_start_frame':start, 'output_end_frame':end})
        if (index < len(transitions) and transitions[index]['start_frame'] < end
                or index > 0 and transitions[index-1]['start_frame']+transitions[index-1]['frames'] > start):
            raise ValueError('Transition overlap intrudes on protected second chorus playback.')
        if _intersects((start,end),(0,fades[0])) or _intersects((start,end),(target-fades[1],target)):
            raise ValueError('Master fade intrudes on protected second chorus playback.')
    expected_record = {'policy':POLICY,'qualification':qualification,'protected_spans':spans}
    if 'control_protection' in plan and _buffer(plan['control_protection']) != _buffer(expected_record):
        raise ValueError('Declared chorus protection differs from the original authority and actual source geometry.')
    for edge in transitions:
        if edge['technique'] == 'cut_exchange':
            suppression = (edge['start_frame'],edge['start_frame']+edge['frames'])
            if any(_intersects(suppression,(row['output_start_frame'],row['output_end_frame'])) for row in spans):
                raise ValueError('Cut suppression intersects protected second chorus playback.')
    by_id = {row['track_id']:row for row in spans}
    for effect in effects:
        interval = by_id[effect['track_id']]['source_interval']
        # prepare_returns reads this entire declared window. Scratch's 32/64
        # half-width kernel masks all samples outside that prepared buffer;
        # checking the whole window therefore includes every available kernel
        # sample, not just the trajectory knot positions.
        if _intersects((effect['source_start_seconds'],effect['source_end_seconds']),
                       (interval['start_seconds'],interval['end_seconds'])):
            raise ValueError('Prepared effect source read intersects the protected second chorus.')
        returned = (effect['start_frame'],effect['output_end_frame'])
        if any(_intersects(returned,(row['output_start_frame'],row['output_end_frame'])) for row in spans):
            raise ValueError('Effect return, full tail or dry duck intrudes on protected chorus playback.')
    # Validate actual original output bytes as well as declared controls. The
    # customer core independently retains its chosen plan and saved authorities.
    _file(Path(rendered['path']), sha256=rendered['output_sha256'])
    control_reference.verify()
