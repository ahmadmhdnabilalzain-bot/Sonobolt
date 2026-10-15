"""Independent ending-policy wiring controls; cloud-only target execution.

Byte-file and probe seams below test bindings, never real-media acceptance.
The existing separate native probe controls exercise actual streamed FLOAT PCM.
"""
import copy
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

HERE=Path(__file__).resolve().parent
ROLES=('source','drums','other','vocals')


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def runtime_fixture(tmp_path,monkeypatch):
    D=load('ending_runtime_controls',HERE/'runner.py')
    O=load('ending_runtime_PCM',HERE.parent/'mvsep-outro-loop/runner.py')
    arrays={role:np.full((1001,2),(i+1)/32,np.float32) for i,role in enumerate(ROLES)}
    paths={role:tmp_path/(role+'.wav') for role in ROLES}
    for role,path in paths.items():path.write_bytes(('owned synthetic '+role).encode())
    identities={role:D.identity(path) for role,path in paths.items()}
    state=dict(calls=[],fault=None)
    def measure(path,frames,start):
        role=Path(path).stem;state['calls'].append((role,frames,start))
        row=dict(full_original_PCM_sha256=O.pcm_hash(arrays[role]),decoded_frames=frames,
            window_start_frame=start,window_end_frame=frames,software_seam=True)
        if role=='drums':
            if state['fault']=='hash':row['full_original_PCM_sha256']='f'*64
            if state['fault']=='decoded':row['decoded_frames']+=1
            if state['fault']=='start':row['window_start_frame']+=1
            if state['fault']=='end':row['window_end_frame']-=1
            if state['fault']=='file':path.write_bytes(b'replaced after initial identity')
        return row
    def component(repo,name):
        assert name=='tail_endpoint_probe'
        return SimpleNamespace(measure=measure)
    monkeypatch.setattr(D,'load_ending_component',component)
    return D,O,arrays,paths,identities,state


def test_runtime_endpoint_joins_each_fresh_role_to_decoded_PCM_and_current_byte_identity(tmp_path,monkeypatch):
    D,O,arrays,paths,identities,state=runtime_fixture(tmp_path,monkeypatch)
    before={role:value.copy() for role,value in arrays.items()}
    report,hashes=D.runtime_endpoint(tmp_path,paths,identities,arrays,O.pcm_hash)
    assert state['calls']==[(role,1001,0) for role in ROLES]
    assert hashes=={role:O.pcm_hash(arrays[role]) for role in ROLES}
    assert report['schema']=='playlist24-native-tail-endpoint-measurements-v1'
    assert report['status']=='endpoint_measurements_complete'
    assert report['rate']==44100 and report['channels']==2 and report['full_original_frames']==1001
    assert report['window_start_frame']==0 and report['window_end_frame']==1001
    assert report['nominal_hop_frames']==4410 and report['maximum_bins_per_role']==600
    assert report['input_identities']==identities and set(report['roles'])==set(ROLES)
    assert report['full_vocal_PCM_binding_verified'] is True
    assert report['PCM_hashes_joined_to_current_decoded_arrays'] is True
    assert report['whole_source_EOF_preserved_and_measured'] is True
    assert report['audio_exports']==report['model_calls']==report['provider_requests']==0
    assert report['selection_or_trim_applied'] is report['musical_acceptance'] is False
    assert all(np.array_equal(arrays[role],before[role]) for role in ROLES)
    assert identities=={role:D.identity(paths[role]) for role in ROLES}


def test_runtime_endpoint_refuses_forged_PCM_clock_or_postmeasurement_input_changes(tmp_path,monkeypatch):
    for fault in ('hash','decoded','start','end','file','array_clock'):
        with monkeypatch.context() as patch:
            case=tmp_path/fault;case.mkdir()
            D,O,arrays,paths,identities,state=runtime_fixture(case,patch)
            state['fault']=fault
            if fault=='array_clock':arrays['vocals']=arrays['vocals'][:-1]
            reason=('ending_pulse_runtime_frame_clock_invalid' if fault=='array_clock' else
                'ending_pulse_runtime_input_changed' if fault=='file' else
                'ending_pulse_runtime_PCM_binding_invalid')
            with pytest.raises(ValueError,match=reason):
                D.runtime_endpoint(case,paths,identities,arrays,O.pcm_hash)
            assert len(state['calls'])==(0 if fault=='array_clock' else 4)
            assert not list(case.glob('*MEASUREMENTS*'))


def test_renderer_ending_route_supplies_current_source_drums_vocals_once_before_one_master(tmp_path,monkeypatch):
    import djai.quality as Q
    B=load('ending_render_existing_controls',HERE/'test_runner.py');D=B.D
    O=load('ending_render_outro_PCM',HERE.parent/'mvsep-outro-loop/runner.py')
    job,arrays,state=B.render_seam(tmp_path,monkeypatch)
    events=[];captured=[];original_adapter=D.load_adapter
    def adapter(repo,name):
        module=original_adapter(repo,name)
        if name!='mvsep-outro-loop':return module
        def forbidden(*args):raise AssertionError('ending route invoked legacy selector')
        return SimpleNamespace(analyze_tail=module.analyze_tail,select_tail_entry=forbidden,
            assemble_outro=module.assemble_outro,pcm_hash=O.pcm_hash)
    monkeypatch.setattr(D,'load_adapter',adapter)
    def measure(path,frames,start):
        role=Path(path).stem;assert role in ROLES and state['masters']==[]
        events.append('probe:'+role)
        assert frames==len(arrays['source']) and start==0
        return dict(full_original_PCM_sha256=O.pcm_hash(arrays[role]),decoded_frames=frames,
            window_start_frame=start,window_end_frame=frames)
    def select(tail,bed_frames,**kwargs):
        assert state['masters']==[] and tail=={'software_seam':True} and bed_frames==705600
        assert events==['probe:'+role for role in ROLES]
        endpoint=kwargs.pop('endpoint_report');grid=kwargs.pop('grid')
        assert endpoint['PCM_hashes_joined_to_current_decoded_arrays'] is True
        assert endpoint['input_identities']=={role:D.identity(Path(job['inputs'][role]['path'])) for role in ROLES}
        assert grid['source_sha256']==job['inputs']['source']['sha256']
        assert kwargs==dict(bed_bar_offsets_frames=list(range(0,705601,88200)),
            maximum_end_fade_frames=4410,expected_source_frames=len(arrays['source']),expected_rate=44100,
            expected_source_pcm_sha256=O.pcm_hash(arrays['source']),
            expected_drums_pcm_sha256=O.pcm_hash(arrays['drums']),
            expected_vocal_pcm_sha256=O.pcm_hash(arrays['vocals']),
            expected_observed_downbeats_frames=list(range(0,1058401,88200)))
        captured.append(copy.deepcopy(kwargs));events.append('selector')
        return dict(state['selection'],policy='ending_pulse_observed_endpoint_v1',policy_version=1)
    def component(repo,name):
        assert name in ('tail_endpoint_probe','ending_pulse')
        return SimpleNamespace(measure=measure) if name=='tail_endpoint_probe' else SimpleNamespace(select_with_ending_pulse=select)
    monkeypatch.setattr(D,'load_ending_component',component)
    def old_route(repo):raise AssertionError('ending route invoked old V1/V2 loader')
    monkeypatch.setattr(D,'load_tail_transition',old_route)
    master=Q.master_peak_copy
    def once(*args,**kwargs):
        assert len(captured)==1 and events[-1]=='selector';events.append('master')
        return master(*args,**kwargs)
    monkeypatch.setattr(Q,'master_peak_copy',once)
    root=tmp_path/'render';result=D.render_saved(job,root,tail_policy='ending_pulse')
    assert events==['probe:'+role for role in ROLES]+['selector','master']
    assert len(state['masters'])==1 and result['tail_policy']=='ending_pulse'
    assert json.loads((root/'ENDPOINT-MEASUREMENTS.json').read_bytes())['roles'].keys()==set(ROLES)
    assert result['outro_selection']['policy_version']==1
    assert result['original_body_verified_frames']==617400
    assert result['musical_acceptance'] is result['professional_audio_review_passed'] is False


def test_batch_selected_orders_and_credentials_are_validated_before_guard_or_case_creation(tmp_path,monkeypatch):
    B=load('ending_batch_validation_controls',HERE/'test_batch_render.py');M=B.B
    artifact,original,pins,rows=B.prepare(tmp_path,monkeypatch);calls=[]
    monkeypatch.setattr(M,'guarded',lambda args:calls.append(args) or 2)
    invalid=([6,6],[14,6],[0,14],[6,31],[True,14],[6.0,14],[6],[],set([6,14]),'6,14')
    for i,orders in enumerate(invalid):
        root=tmp_path/f'invalid-{i}'
        with pytest.raises(ValueError,match='invalid_explicit_selected_orders'):
            M.run(artifact,pins,root,2,tail_policy='ending_pulse',orders=orders)
        assert not root.exists()
    for name in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY'):
        with monkeypatch.context() as patch:
            patch.setenv(name,'unexportable-synthetic-credential')
            with pytest.raises(ValueError,match='render_credentials_must_not_be_injected'):
                M.run(artifact,pins,tmp_path/name,2,tail_policy='ending_pulse',orders=[6,14])
            assert not (tmp_path/name).exists()
    bad=tmp_path/'missing-source-pin.json';bad.write_text(json.dumps({'files':rows[:-1]}))
    with pytest.raises(ValueError,match='all30_independent_source_pins_required'):
        M.run(artifact,bad,tmp_path/'missing-pin',2,tail_policy='ending_pulse',orders=[6,14])
    assert calls==[] and not (tmp_path/'missing-pin').exists()


def test_batch_selected_population_retains_full_playlist_and_requires_exact_ending_policy_version(tmp_path,monkeypatch):
    B=load('ending_batch_population_controls',HERE/'test_batch_render.py');M=B.B
    variants=('valid','missing_mode','wrong_mode','missing_tag','wrong_tag','missing_version','bool_version','wrong_version')
    for variant in variants:
        with monkeypatch.context() as patch:
            scenario=tmp_path/variant;scenario.mkdir()
            artifact,original,pins,rows=B.prepare(scenario,patch);calls=[]
            def guard(args):
                calls.append(args)
                if args[0].endswith('/launch.py'):
                    order=int(B.argument(args,'--order'));assert order in (6,14)
                    assert B.argument(args,'--source-sha256')==rows[order-1]['sha256']
                    assert int(B.argument(args,'--source-bytes'))==rows[order-1]['bytes']
                    analysis=Path(B.argument(args,'--work-root'));analysis.mkdir()
                    (analysis/'PRIVATE-ANALYZED-RENDER-JOB.json').write_text('{}')
                    return 0
                assert B.argument(args,'--tail-policy')=='ending_pulse'
                export=B.write_synthetic_render(args)
                report=json.loads((export/'RESULT.json').read_bytes())
                report.update(tail_policy='ending_pulse',outro_selection=dict(policy='ending_pulse_observed_endpoint_v1',policy_version=1))
                if variant=='missing_mode':report.pop('tail_policy')
                if variant=='wrong_mode':report['tail_policy']='terminal_candidates'
                if variant=='missing_tag':report['outro_selection'].pop('policy')
                if variant=='wrong_tag':report['outro_selection']['policy']='terminal_event_two_roles_v2'
                if variant=='missing_version':report['outro_selection'].pop('policy_version')
                if variant=='bool_version':report['outro_selection']['policy_version']=True
                if variant=='wrong_version':report['outro_selection']['policy_version']=2
                (export/'RESULT.json').write_text(json.dumps(report))
                return 0
            patch.setattr(M,'guarded',guard)
            root=scenario/'output';result=M.run(artifact,pins,root,2,tail_policy='ending_pulse',orders=[6,14])
            admitted=variant=='valid'
            assert len(calls)==4 and [int(B.argument(args,'--order')) for args in calls[::2]]==[6,14]
            assert result['playlist_tracks']==30 and result['requested_tracks']==2 and result['selected_orders']==[6,14]
            assert [row['order'] for row in result['cases']]==[6,14]
            assert result['engineering_candidates']==(2 if admitted else 0)
            assert result['refused_tracks']==(0 if admitted else 2)
            assert result['provider_submissions']==0 and result['source_artifact_preserved'] is True
            assert result['musical_acceptance'] is result['professional_qualified'] is False
            assert (root/'verified-candidates/06/RESULT.json').exists()==admitted
            assert (root/'verified-candidates/14/RESULT.json').exists()==admitted
            assert not (root/'01').exists()
