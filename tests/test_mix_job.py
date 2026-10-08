"""Files-plus-duration orchestration with real preflight and fake expensive boundaries."""
import copy
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from djai.cache import file_hash


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
        ensure_ascii=False, allow_nan=False).encode('utf-8')).hexdigest()


@pytest.fixture
def recordings(tmp_path):
    paths = [tmp_path/'a.wav', tmp_path/'b.wav']
    for path, frequency in zip(paths, [220, 330]):
        sf.write(path, .1*np.sin(2*np.pi*frequency*np.arange(16000)/8000), 8000, subtype='FLOAT')
    return paths


def setup_job(monkeypatch):
    assert importlib.util.find_spec('djai.mix_job') is not None, 'Files-plus-duration mix job is missing'
    module = importlib.import_module('djai.mix_job')
    from djai.word_execution import observe_word_plan
    calls = {'analyze': [], 'plan': [], 'render': []}
    def analyze(path, **kwargs):
        calls['analyze'].append((str(path), kwargs))
        info = sf.info(path)
        return {'schema_version': '0.2.0', 'source': {'sha256': file_hash(path), 'duration_seconds': info.duration},
                'analysis': {'rhythm': {'status': 'estimated', 'bpm': 120, 'beats_seconds': [0,.5,1,1.5]},
                             'timbre': {'frames': []}, 'structure': {'boundary_candidates': []}},
                'evidence': [], 'capabilities': [], 'warnings': [], 'processing': {}}
    def planner(request, reports):
        calls['plan'].append((copy.deepcopy(request), copy.deepcopy(reports)))
        tracks = []
        for index, track in enumerate(request['tracks']):
            tracks.append({'track_id': track['track_id'], 'source_path': track['source_path'],
                'source_sha256': track['source_sha256'], 'source_start_seconds': 0., 'tempo_multiplier': 1.,
                'start_frame': index*22050, 'frames': 44100})
        result = {'status': 'planned', 'request_sha256': request['request_sha256'],
                'instructions': module.parse_mix_instructions(request['instructions']['text']),
                'limitations': ['Technical pilot; artistic quality unvalidated.'],
                'plan': {'plan_schema_version': 'scheduled-performance-plan-v1', 'sample_rate_hz': 44100,
                         'request_sha256': request['request_sha256'],
                         'target_frames': request['target_frames'], 'tracks': tracks, 'transitions': [{
                         'outgoing_track_id': 'track-001', 'incoming_track_id': 'track-002',
                         'start_frame': 22050, 'frames': 22050, 'technique': 'bass_exchange'}]}}
        # Keep the real word audit enabled for this unknown-evidence fixture.
        result['plan']['planning_evidence'] = {
            'observed_word_boundaries': observe_word_plan(request, reports, result['plan'])}
        result['plan_sha256'] = digest(result['plan'])
        return result
    def renderer(plan, output_root):
        calls['render'].append(copy.deepcopy(plan))
        root = Path(output_root);root.mkdir(parents=True, exist_ok=True)
        path = root/'mix.wav'
        sf.write(path, np.zeros((plan['target_frames'],2), dtype=np.float32), 44100, subtype='FLOAT')
        return {'status': 'complete', 'path': str(path), 'frames': plan['target_frames'],
                'plan_sha256': digest(plan),
                'sample_rate_hz': 44100, 'output_sha256': file_hash(path), 'limits': ['Sample peak only.']}
    monkeypatch.setattr(module, 'analyze', analyze)
    monkeypatch.setattr(module, 'plan_mix', planner)
    monkeypatch.setattr(module, 'render_scheduled_plan', renderer)
    return module, calls


def test_mix_job_persists_reviewable_request_maps_plan_and_result(recordings, tmp_path, monkeypatch):
    module, calls = setup_job(monkeypatch)
    stages = []
    result = module.create_mix(recordings, duration_seconds=1.5, instructions='keep upload order',
                               output_root=tmp_path/'jobs', progress=lambda state: stages.append(state['stage']))
    assert result['status'] == 'complete'
    assert json.loads(Path(result['manifest_path']).read_text(encoding='utf-8')) == result
    request = json.loads(Path(result['request_path']).read_text(encoding='utf-8'))
    assert request['target_frames'] == 66150
    assert request['instructions']['text'] == 'keep upload order'
    assert len(result['map_paths']) == 2
    assert [r['source']['sha256'] for r in calls['plan'][0][1]] == [file_hash(path) for path in recordings]
    assert [path for path, kwargs in calls['analyze']] == [str(path.resolve()) for path in recordings]
    assert all(kwargs['rhythm_method'] == 'baseline' and kwargs['sound_tags'] is False
               and kwargs['pitch'] is False and kwargs['voice_activity'] is False for path, kwargs in calls['analyze'])
    assert json.loads(Path(result['planning_path']).read_text(encoding='utf-8'))['status'] == 'planned'
    assert len(calls['render']) == 1 and result['render']['frames'] == 66150
    assert 'planning' in stages and 'rendering' in stages and stages[-1] == 'complete'
    assert 'Technical pilot; artistic quality unvalidated.' in result['planning']['limitations']


def test_completion_callback_cannot_leave_a_changed_output_claimed_complete(recordings, tmp_path, monkeypatch):
    module, calls = setup_job(monkeypatch)
    def callback(state):
        if state['stage'] == 'complete':
            with Path(state['render']['path']).open('ab') as output:
                output.write(b'changed after publication')
    result = module.create_mix(recordings, duration_seconds=1.5,
                               output_root=tmp_path/'jobs', progress=callback)
    assert result['status'] == 'failed'
    assert 'output' in result['error']['message'].lower()
    assert not Path(result['render']['path']).exists()
    assert json.loads(Path(result['manifest_path']).read_text(encoding='utf-8')) == result


@pytest.mark.parametrize('status', ['unsupported', 'infeasible'])
def test_planner_pending_or_impossible_result_never_renders(recordings, tmp_path, monkeypatch, status):
    module, calls = setup_job(monkeypatch)
    monkeypatch.setattr(module, 'plan_mix', lambda request,reports: {'status':status,'reason':'test limitation',
        'request_sha256': request['request_sha256'],
        'instructions': module.parse_mix_instructions(request['instructions']['text'])})
    result = module.create_mix(recordings, duration_seconds=1.5, output_root=tmp_path/'jobs')
    assert result['status'] == status and result['stage'] == status
    assert result['planning']['reason'] == 'test limitation'
    assert calls['render'] == []
    assert not list(Path(result['output_directory']).rglob('mix.wav'))
    assert json.loads(Path(result['manifest_path']).read_text(encoding='utf-8')) == result


def test_unresolved_caller_text_blocks_even_a_planned_stub(recordings, tmp_path, monkeypatch):
    module, calls = setup_job(monkeypatch)
    text = 'keep upload order; add a scratch effect'
    result = module.create_mix(recordings, duration_seconds=1.5, instructions=text, output_root=tmp_path/'jobs')
    assert result['status'] == 'unsupported' and not calls['render']
    request = json.loads(Path(result['request_path']).read_text(encoding='utf-8'))
    assert request['instructions']['text'] == text
    assert result['planning']['instructions']['unresolved_clauses'] == [' add a scratch effect']


def test_invalid_input_keeps_failure_manifest_without_analysis(recordings, tmp_path, monkeypatch):
    module, calls = setup_job(monkeypatch)
    result = module.create_mix(recordings, duration_seconds=float('nan'), output_root=tmp_path/'jobs')
    assert result['status'] == 'failed' and result['failed_at_stage'] == 'preparing'
    assert calls['analyze'] == [] and calls['render'] == []
    assert result['error']['type'] == 'ValueError'
    assert json.loads(Path(result['manifest_path']).read_text(encoding='utf-8')) == result


def test_analysis_failure_retains_completed_map(recordings, tmp_path, monkeypatch):
    module, calls = setup_job(monkeypatch);original = module.analyze
    def failing(path, **kwargs):
        if path == recordings[1]:raise RuntimeError('analysis failed')
        return original(path, **kwargs)
    monkeypatch.setattr(module, 'analyze', failing)
    result = module.create_mix(recordings, duration_seconds=1.5, output_root=tmp_path/'jobs')
    assert result['status'] == 'failed' and result['failed_at_stage'] == 'analyzing'
    assert len(result['map_paths']) == 1 and Path(result['map_paths'][0]).exists()
    assert calls['render'] == []


def test_map_for_wrong_source_is_rejected_before_planning(recordings, tmp_path, monkeypatch):
    module, calls = setup_job(monkeypatch);original = module.analyze
    def wrong(path, **kwargs):
        report = original(path, **kwargs);report['source']['sha256'] = '0'*64;return report
    monkeypatch.setattr(module, 'analyze', wrong)
    result = module.create_mix(recordings, duration_seconds=1.5, output_root=tmp_path/'jobs')
    assert result['status'] == 'failed' and 'source' in result['error']['message'].lower()
    assert calls['plan'] == [] and calls['render'] == []


def test_change_to_earlier_source_during_later_analysis_is_rejected(recordings, tmp_path, monkeypatch):
    module, calls = setup_job(monkeypatch);original = module.analyze
    def changing(path, **kwargs):
        report = original(path, **kwargs)
        if path == recordings[1]:
            with recordings[0].open('ab') as stream:stream.write(b'changed')
        return report
    monkeypatch.setattr(module, 'analyze', changing)
    result = module.create_mix(recordings, duration_seconds=1.5, output_root=tmp_path/'jobs')
    assert result['status'] == 'failed' and calls['render'] == []


def test_source_change_after_planning_prevents_render(recordings, tmp_path, monkeypatch):
    module, calls = setup_job(monkeypatch);original = module.plan_mix
    def changing(request,reports):
        plan = original(request,reports)
        with recordings[0].open('ab') as stream:stream.write(b'changed')
        return plan
    monkeypatch.setattr(module, 'plan_mix', changing)
    result = module.create_mix(recordings, duration_seconds=1.5, output_root=tmp_path/'jobs')
    assert result['status'] == 'failed' and calls['render'] == []


@pytest.mark.parametrize('damage', ['source_identity', 'target', 'missing_track'])
def test_planned_controls_must_bind_every_request_source_and_target(recordings, tmp_path, monkeypatch, damage):
    module, calls = setup_job(monkeypatch);original = module.plan_mix
    def wrong(request,reports):
        result = original(request,reports)
        if damage == 'source_identity':result['plan']['tracks'][0]['source_sha256'] = '0'*64
        elif damage == 'target':result['plan']['target_frames'] += 1
        else:result['plan']['tracks'].pop()
        return result
    monkeypatch.setattr(module, 'plan_mix', wrong)
    result = module.create_mix(recordings, duration_seconds=1.5, output_root=tmp_path/'jobs')
    assert result['status'] == 'failed' and calls['render'] == []


@pytest.mark.parametrize('damage', ['failed_status', 'metadata_frames', 'file_frames', 'hash'])
def test_render_contract_or_file_mismatch_is_not_complete(recordings, tmp_path, monkeypatch, damage):
    module, calls = setup_job(monkeypatch);original = module.render_scheduled_plan
    def wrong(plan,root):
        result = original(plan,root)
        if damage == 'failed_status':result['status'] = 'failed'
        elif damage == 'metadata_frames':result['frames'] += 1
        elif damage == 'file_frames':
            sf.write(result['path'], np.zeros((2,2)), 44100, subtype='FLOAT')
            result['output_sha256'] = file_hash(Path(result['path']))
        else:result['output_sha256'] = '0'*64
        return result
    monkeypatch.setattr(module, 'render_scheduled_plan', wrong)
    result = module.create_mix(recordings, duration_seconds=1.5, output_root=tmp_path/'jobs')
    assert result['status'] == 'failed' and result['failed_at_stage'] == 'rendering'
    assert not list(Path(result['output_directory']).rglob('mix.wav'))


def test_post_render_source_change_removes_only_job_output(recordings, tmp_path, monkeypatch):
    module, calls = setup_job(monkeypatch);original = module.render_scheduled_plan
    outsider = tmp_path/'other.wav'; outsider.write_bytes(b'unrelated')
    def changing(plan,root):
        result = original(plan,root)
        with recordings[0].open('ab') as stream:stream.write(b'changed')
        return result
    monkeypatch.setattr(module, 'render_scheduled_plan', changing)
    result = module.create_mix(recordings, duration_seconds=1.5, output_root=tmp_path/'jobs')
    assert result['status'] == 'failed'
    assert not list(Path(result['output_directory']).rglob('mix.wav'))
    assert outsider.read_bytes() == b'unrelated'


def test_callback_receives_snapshot_without_mutating_job(recordings, tmp_path, monkeypatch):
    module, calls = setup_job(monkeypatch)
    def progress(state):state['status'] = 'fabricated';state['map_paths'].clear()
    result = module.create_mix(recordings, duration_seconds=1.5, output_root=tmp_path/'jobs',progress=progress)
    assert result['status'] == 'complete' and len(result['map_paths']) == 2


@pytest.mark.parametrize('boundary', ['planner', 'renderer'])
def test_nonfinite_boundary_result_still_persists_failed_manifest(recordings, tmp_path, monkeypatch, boundary):
    module, calls = setup_job(monkeypatch)
    if boundary == 'planner':
        monkeypatch.setattr(module,'plan_mix',lambda request,reports:{'status':'unsupported','score':float('nan')})
    else:
        monkeypatch.setattr(module,'render_scheduled_plan',lambda plan,root:{'status':'failed','score':float('nan')})
    result = module.create_mix(recordings,duration_seconds=1.5,output_root=tmp_path/'jobs')
    assert result['status'] == 'failed'
    assert json.loads(Path(result['manifest_path']).read_text(encoding='utf-8')) == result


def test_foreign_render_path_is_rejected_without_deleting_foreign_file(recordings,tmp_path,monkeypatch):
    module,calls = setup_job(monkeypatch)
    foreign=tmp_path/'outside.wav';sf.write(foreign,np.zeros((66150,2)),44100,subtype='FLOAT')
    digest=file_hash(foreign)
    monkeypatch.setattr(module,'render_scheduled_plan',lambda plan,root:{'status':'complete','path':str(foreign),
        'frames':66150,'sample_rate_hz':44100,'output_sha256':digest})
    result=module.create_mix(recordings,duration_seconds=1.5,output_root=tmp_path/'jobs')
    assert result['status']=='failed' and file_hash(foreign)==digest


def test_keyboard_interrupt_records_failure_and_propagates(recordings,tmp_path,monkeypatch):
    module,calls=setup_job(monkeypatch)
    def interrupted(path,**kwargs):raise KeyboardInterrupt()
    monkeypatch.setattr(module,'analyze',interrupted)
    with pytest.raises(KeyboardInterrupt):
        module.create_mix(recordings,duration_seconds=1.5,output_root=tmp_path/'jobs')
    manifests=list((tmp_path/'jobs').glob('mix-job-*/result.json'))
    assert len(manifests)==1
    result=json.loads(manifests[0].read_text(encoding='utf-8'))
    assert result['status']=='failed' and result['error']['type']=='KeyboardInterrupt'


def test_small_decoded_header_clock_difference_uses_shared_tolerance(recordings,tmp_path,monkeypatch):
    module,calls=setup_job(monkeypatch);original=module.analyze
    def decoded(path,**kwargs):
        report=original(path,**kwargs);report['source']['duration_seconds']-=.05;return report
    monkeypatch.setattr(module,'analyze',decoded)
    result=module.create_mix(recordings,duration_seconds=1.5,output_root=tmp_path/'jobs')
    assert result['status']=='complete'


def test_planner_cannot_mutate_prepared_request_identity(recordings,tmp_path,monkeypatch):
    module,calls=setup_job(monkeypatch);original=module.plan_mix
    def changed(request,reports):
        request['target_frames']+=1
        return original(request,reports)
    monkeypatch.setattr(module,'plan_mix',changed)
    result=module.create_mix(recordings,duration_seconds=1.5,output_root=tmp_path/'jobs')
    assert result['status']=='failed' and not calls['render']


@pytest.mark.parametrize('damage', ['planning_request', 'plan_request', 'plan_digest', 'missing_digest', 'instructions'])
def test_planning_identity_chain_is_required_before_render(recordings,tmp_path,monkeypatch,damage):
    module,calls=setup_job(monkeypatch);original=module.plan_mix
    def damaged(request,reports):
        planning=original(request,reports)
        if damage=='planning_request':planning['request_sha256']='0'*64
        elif damage=='plan_request':
            planning['plan']['request_sha256']='0'*64
            planning['plan_sha256']=digest(planning['plan'])
        elif damage=='plan_digest':planning['plan_sha256']='0'*64
        elif damage=='missing_digest':planning.pop('plan_sha256')
        else:planning['instructions']={'status':'fabricated'}
        return planning
    monkeypatch.setattr(module,'plan_mix',damaged)
    result=module.create_mix(recordings,duration_seconds=1.5,output_root=tmp_path/'jobs')
    assert result['status']=='failed' and calls['render']==[]
    assert json.loads(Path(result['manifest_path']).read_text(encoding='utf-8'))==result


def test_render_digest_must_match_complete_chosen_plan(recordings,tmp_path,monkeypatch):
    module,calls=setup_job(monkeypatch);original=module.render_scheduled_plan
    def damaged(plan,root):
        rendered=original(plan,root);rendered['plan_sha256']='0'*64;return rendered
    monkeypatch.setattr(module,'render_scheduled_plan',damaged)
    result=module.create_mix(recordings,duration_seconds=1.5,output_root=tmp_path/'jobs')
    assert result['status']=='failed' and not Path(result['render']['path']).exists()


@pytest.mark.parametrize('artifact', ['request', 'planning', 'map'])
@pytest.mark.parametrize('boundary', ['rendering', 'complete'])
def test_saved_authority_mutation_during_callbacks_is_rejected(recordings,tmp_path,monkeypatch,artifact,boundary):
    module,calls=setup_job(monkeypatch)
    def mutate(state):
        if state['stage']!=boundary:return
        path=Path(state['map_paths'][0] if artifact=='map' else state[artifact+'_path'])
        data=json.loads(path.read_text(encoding='utf-8'));data['fabricated']='changed'
        path.write_text(json.dumps(data),encoding='utf-8')
    result=module.create_mix(recordings,duration_seconds=1.5,output_root=tmp_path/'jobs',progress=mutate)
    assert result['status']=='failed'
    if boundary=='rendering':assert calls['render']==[]
    assert not list(Path(result['output_directory']).rglob('mix.wav'))


def test_renderer_cannot_mutate_in_memory_plan_after_execution(recordings,tmp_path,monkeypatch):
    module,calls=setup_job(monkeypatch);original=module.render_scheduled_plan
    def mutate(plan,root):
        rendered=original(plan,root);plan['transitions'][0]['frames']-=1;return rendered
    monkeypatch.setattr(module,'render_scheduled_plan',mutate)
    result=module.create_mix(recordings,duration_seconds=1.5,output_root=tmp_path/'jobs')
    assert result['status']=='failed' and not list(Path(result['output_directory']).rglob('mix.wav'))


@pytest.mark.parametrize('boundary', ['rendering', 'complete'])
def test_callback_cannot_leave_fabricated_durable_job_manifest(recordings,tmp_path,monkeypatch,boundary):
    module,calls=setup_job(monkeypatch)
    def mutate(state):
        if state['stage']==boundary:
            Path(state['manifest_path']).write_text('{"status":"fabricated"}',encoding='utf-8')
    result=module.create_mix(recordings,duration_seconds=1.5,output_root=tmp_path/'jobs',progress=mutate)
    assert result['status']=='failed'
    assert json.loads(Path(result['manifest_path']).read_text(encoding='utf-8'))==result
    if boundary=='rendering':assert calls['render']==[]
    assert not list(Path(result['output_directory']).rglob('mix.wav'))
