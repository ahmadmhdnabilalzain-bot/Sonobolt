import hashlib
import json

import pytest

from djai import set_planner


def fixture(count=3, duration=35.123, intervals=None):
    intervals = intervals or [.5, .6, .48][:count]
    tracks = [{'track_id': f'track-{i:03d}', 'upload_index': i,
               'source_path': f'C:/music/{i}.wav', 'source_sha256': f'{i+1:064x}',
               'source_header': {'duration_seconds': 60.0}} for i in range(count)]
    request = {'request_schema_version': '1.0', 'status': 'prepared_requires_planning',
               'sample_rate_hz': 44100, 'target_frames': round(duration*44100),
               'all_uploaded_tracks_required': True, 'tracks': tracks,
               'instructions': {'text': ''}}
    seal(request)
    reports = [{'schema_version': '0.2.0',
                'source': {'sha256': t['source_sha256'], 'duration_seconds': 60.0},
                'analysis': {'rhythm': {'status': 'estimated', 'bpm': 60/step,
                                        'beats_seconds': [round(j*step, 8) for j in range(int(60/step)+1)],
                                        'downbeats_seconds': []},
                             'structure': {'boundary_candidates': []},
                             'timbre': {'frames': []}}}
               for t, step in zip(tracks, intervals)]
    return request, reports


def seal(request):
    request.pop('request_sha256', None)
    request['request_sha256'] = hashlib.sha256(json.dumps(request, sort_keys=True,
        separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def test_autonomous_schedule_transforms_all_tracks_and_exact_duration():
    request, reports = fixture()
    result = set_planner.plan_mix(request, reports)
    assert result['status'] == 'planned'
    plan = result['plan']
    assert plan['target_frames'] == 1548924
    assert len(plan['tracks']) == 3
    assert {t['track_id'] for t in plan['tracks']} == {t['track_id'] for t in request['tracks']}
    periods = []
    for t in plan['tracks']:
        source_index = next(i for i, x in enumerate(request['tracks']) if x['track_id'] == t['track_id'])
        step = [.5, .6, .48][source_index]
        periods.append(step/t['tempo_multiplier'])
        assert .8 <= t['tempo_multiplier'] <= 1.25
        if t is not plan['tracks'][-1]:
            end = t['source_start_seconds']+t['frames']/44100*t['tempo_multiplier']
            assert min(abs(end-b) for b in reports[source_index]['analysis']['rhythm']['beats_seconds']) < .00002
    assert max(periods)-min(periods) < 1e-9
    assert plan['tracks'][0]['start_frame'] == 0
    assert plan['tracks'][-1]['start_frame']+plan['tracks'][-1]['frames'] == 1548924
    assert all(e['technique'] == 'bass_exchange' for e in plan['transitions'])
    for a, b, e in zip(plan['tracks'], plan['tracks'][1:], plan['transitions']):
        assert e['start_frame'] == b['start_frame']
        assert e['frames'] == a['start_frame']+a['frames']-b['start_frame']
    assert result['limitations']


def test_twenty_tracks_are_scheduled_without_omission_or_three_decks():
    request, reports = fixture(20, 300, [.5]*20)
    result = set_planner.plan_mix(request, reports)
    assert result['status'] == 'planned'
    tracks = result['plan']['tracks']
    assert len(tracks) == 20
    assert len(result['plan']['transitions']) == 19
    assert all(tracks[i+2]['start_frame'] >= tracks[i]['start_frame']+tracks[i]['frames'] for i in range(18))
    assert tracks[-1]['start_frame']+tracks[-1]['frames'] == 13230000


@pytest.mark.parametrize('duration', [1, 500])
def test_unachievable_duration_has_no_plan(duration):
    request, reports = fixture(duration=duration)
    result = set_planner.plan_mix(request, reports)
    assert result['status'] == 'infeasible'
    assert 'plan' not in result


def test_upload_order_constraint_controls_order():
    request, reports = fixture()
    request['instructions']['text'] = 'keep upload order'
    seal(request)
    result = set_planner.plan_mix(request, reports)
    assert result['status'] == 'planned'
    assert [t['track_id'] for t in result['plan']['tracks']] == ['track-000', 'track-001', 'track-002']


@pytest.mark.parametrize('text', ['switch after the 2nd chorus of each song', 'make it amazing', 'keep upload order and no bass'])
def test_unresolved_mandatory_instruction_cannot_render(text):
    request, reports = fixture()
    request['instructions']['text'] = text
    seal(request)
    result = set_planner.plan_mix(request, reports)
    assert result['status'] == 'unsupported'
    assert result['instructions']['text'] == text
    assert 'plan' not in result


def test_stale_request_and_mismatched_analysis_rejected():
    request, reports = fixture()
    request['target_frames'] += 1
    with pytest.raises(ValueError, match='identity'):
        set_planner.plan_mix(request, reports)
    seal(request)
    reports[0]['source']['sha256'] = 'f'*64
    with pytest.raises(ValueError, match='source'):
        set_planner.plan_mix(request, reports)


def test_irregular_local_pulse_is_not_hidden_by_global_bpm():
    request, reports = fixture()
    reports[0]['analysis']['rhythm']['beats_seconds'] = [j*.5 + (.15 if j%2 else 0) for j in range(120)]
    result = set_planner.plan_mix(request, reports)
    assert result['status'] == 'unsupported'
    assert 'plan' not in result


def test_long_first_track_short_final_source_fits_suffix_capacity():
    request, reports = fixture(2, 600, [.5, .5])
    request['instructions']['text'] = 'keep upload order'
    for i, duration in enumerate([1200, 5]):
        request['tracks'][i]['source_header']['duration_seconds'] = duration
        reports[i]['source']['duration_seconds'] = duration
        reports[i]['analysis']['rhythm']['beats_seconds'] = [j*.5 for j in range(duration*2+1)]
    seal(request)
    result = set_planner.plan_mix(request, reports)
    assert result['status'] == 'planned'
    final = result['plan']['tracks'][-1]
    assert 3*44100 <= final['frames'] <= 5*44100
    assert final['start_frame']+final['frames'] == 600*44100


def test_header_rounding_does_not_reject_matching_decoded_map():
    request, reports = fixture()
    request['tracks'][0]['source_header']['duration_seconds'] += .0000004
    seal(request)
    assert set_planner.plan_mix(request, reports)['status'] == 'planned'


@pytest.mark.parametrize('field,value', [('source_path',''), ('track_id',''), ('upload_index',False)])
def test_invalid_prepared_track_metadata_rejected(field, value):
    request, reports = fixture()
    request['tracks'][0][field] = value
    seal(request)
    with pytest.raises(ValueError):
        set_planner.plan_mix(request, reports)


def test_header_tolerance_never_extends_selected_audio():
    request, reports = fixture(2, 6, [.3,.3])
    request['instructions']['text'] = 'keep upload order'
    for i, duration in enumerate([3,5]):
        request['tracks'][i]['source_header']['duration_seconds'] = duration
        reports[i]['source']['duration_seconds'] = duration
        reports[i]['analysis']['rhythm']['beats_seconds'] = [j*.3 for j in range(int(duration/.3)+1)]
    reports[0]['analysis']['rhythm']['beats_seconds'][-1] = 3.0009
    seal(request)
    result = set_planner.plan_mix(request, reports)
    if result['status'] == 'planned':
        for t in result['plan']['tracks']:
            idx = next(i for i,x in enumerate(request['tracks']) if x['track_id'] == t['track_id'])
            assert t['source_start_seconds']+t['frames']/44100*t['tempo_multiplier'] <= [3,5][idx]+1e-6


def test_dense_unusable_pulse_map_cannot_create_zero_overlap():
    request, reports = fixture(2, 100/44100, [.5,.5])
    for report in reports:
        report['analysis']['rhythm']['beats_seconds'] = [j*1e-6 for j in range(101)]
    result = set_planner.plan_mix(request, reports)
    assert result['status'] == 'unsupported'
    assert 'plan' not in result
