"""Independent metadata/network-free seams; target execution is cloud-only.

Synthetic byte files are not audio. Worker/normalizer fakes exercise the diagnostic
trust boundary and cleanup orchestration; they do not establish rhythm accuracy.
"""
import copy
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import pytest


def load():
    path=Path(__file__).with_name('compare_drums_rhythm.py')
    spec=importlib.util.spec_from_file_location('independent_drums_comparator',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


C=load()
ROLES=('source','vocals','bass','drums','guitar','piano','other')


def setup_case(tmp_path,monkeypatch,*,fault=None):
    import djai.models as models
    import djai.jobs as jobs
    for name in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY'):monkeypatch.delenv(name,raising=False)
    artifact=tmp_path/'artifact';artifact.mkdir()
    expected=tmp_path/'pins.json'
    original=b'original synthetic MP3 bytes, not decoded'
    original_path=artifact/'source.mp3';original_path.write_bytes(original)
    expected.write_text(json.dumps(dict(schema='playlist24-original-source-pins-v1',
        files=[dict(order=i,**C.identity(original_path)) for i in range(1,31)])))
    case=tmp_path/'case';clock=[0.];state=dict(workers=[],cleanup=0,restore=0,normalized=0,clock=clock)
    checkpoint=tmp_path/'checkpoint';checkpoint.write_bytes(b'existing synthetic checkpoint identity')
    monkeypatch.setattr(models,'installed_model',lambda:(checkpoint,{}))
    monkeypatch.setattr(C,'time',SimpleNamespace(monotonic=lambda:clock[0]))
    monkeypatch.setattr(C,'shutil',SimpleNamespace(disk_usage=lambda p:SimpleNamespace(free=8*1024**3)))
    def restore(root,output,**kwargs):
        assert Path(root)==artifact and kwargs==dict(order=1,
            expected_source_sha256=C.identity(original_path)['sha256'],expected_source_bytes=len(original))
        state['restore']+=1;output.mkdir(parents=True)
        native=output/'native';native.mkdir();rows={}
        for role in ROLES:
            path=native/(role+'.mp3');path.write_bytes(('native-'+role).encode())
            rows[role]=dict(path=str(path),**C.identity(path))
        manifest=output/'native.json';manifest.write_text(json.dumps(dict(files=rows)))
        state['native']=rows
        return manifest,dict(status='fake_recovered')
    def normalize(manifest,output):
        state['normalized']+=1;output.mkdir();rows={}
        for role in ROLES:
            path=output/(role+'.wav');path.write_bytes(('common-'+role).encode())
            rows[role]=dict(path=str(path),**C.identity(path))
        (output/'PRIVATE-COMMON-STEMS.json').write_text(json.dumps(dict(files=rows)))
        state['common']=rows
        if fault=='input_before_workers':Path(rows['drums']['path']).write_bytes(b'mutated')
        return dict(sample_rate_hz=44100,channels=2,equal_frame_geometry_verified=True,common_frames=441000)
    def grid(report,sha,frames,rate):
        assert sha==report['source_sha256'] and (frames,rate)==(441000,44100)
        if fault=='unknown_grid':raise ValueError('https://private.invalid/?token=SECRET')
        if report['diagnostic_input']=='source':raise ValueError('unsupported_or_inconsistent_observed_meter')
        return dict(status='fake_observed_grid',downbeat_frames=[0,88200,176400])
    def cleanup(root):
        state['cleanup']+=1
        assert Path(root)==case
        if fault=='cleanup':raise RuntimeError('SECRET capability URL')
        removed=[]
        for row in state.get('common',{}).values():
            p=Path(row['path']);removed.append(dict(relative_path=p.relative_to(case).as_posix(),**C.identity(p)));p.unlink()
        return removed
    modules={name:SimpleNamespace() for name in ('launch','normalize','runner','batch_render')}
    for name,module in modules.items():
        path=tmp_path/(name+'.py');path.write_text('# inert helper provenance fixture\n');module.__file__=str(path)
    modules['launch'].restore_saved_stems=restore;modules['normalize'].normalize=normalize
    modules['runner'].grid_from_rhythm=grid;modules['batch_render'].cleanup_owned_intermediates=cleanup
    monkeypatch.setattr(C,'local',lambda name:modules[name])
    def worker(path,root,**kwargs):
        role=Path(path).stem;state['workers'].append(dict(role=role,**kwargs))
        assert kwargs['module']=='djai.intro_rhythm_worker' and kwargs['parameters']=={'backend':'beat_this'}
        assert kwargs['result_name']=='intro-rhythm.json' and kwargs['memory_mib']==3072
        assert 0<kwargs['timeout_seconds']<=480
        root.mkdir(parents=True);pub=root/'intro-rhythm.json'
        report=dict(status='complete',source_sha256=C.identity(path)['sha256'],
            source_timeline=dict(frames=441000,sample_rate_hz=44100,channels=2,method='native_decoded_frame_count'),
            analysis=dict(rhythm=dict(checkpoint_sha256=C.identity(checkpoint)['sha256'],
                beats_seconds=list(range(10)),downbeats_seconds=[0,4,8])),
            supervision=dict(cleanup_complete=True),result_path=str(pub),diagnostic_input=role)
        if fault=='clock':report['source_timeline']['frames']=True
        if fault=='worker_source':report['source_sha256']='0'*64
        if fault=='checkpoint':report['analysis']['rhythm']['checkpoint_sha256']='0'*64
        if fault=='worker_cleanup':report['supervision']['cleanup_complete']=False
        saved=copy.deepcopy(report)
        if fault=='publication':saved['analysis']['rhythm']['beats_seconds']=[0,2,4]
        if fault=='foreign_publication':
            pub=tmp_path/'foreign.json';report['result_path']=str(pub)
        pub.write_text(json.dumps(saved))
        if fault=='uncertain_worker':raise RuntimeError('https://secret.invalid/?token=SECRET')
        if role=='source':clock[0]+=600 if fault=='deadline' else 200
        else:
            clock[0]+=100
            if fault=='input_final':Path(state['native']['other']['path']).write_bytes(b'changed after both workers')
        return report
    monkeypatch.setattr(jobs,'run_worker',worker)
    return artifact,expected,case,state


def test_event_metrics_preserve_ties_residuals_and_reject_untrusted_numeric_arrays():
    rhythm=dict(beats_seconds=list(range(10)),downbeats_seconds=[0,3,7])
    report=dict(analysis=dict(rhythm=rhythm))
    result=C.event_metrics(report,441000,44100)
    assert result['spacing_histogram']=={3:1,4:1} and result['tied_modes']==[3,4]
    assert result['mode_fraction']==.5 and result['nearest_beat_maximum_residual_frames']==0
    assert result['time_signature_or_accuracy_established'] is False
    for values in ([0,True],[0,float('nan')],[0,11],[1,0],[0,0],'private URL'):
        bad=copy.deepcopy(report);bad['analysis']['rhythm']['beats_seconds']=values
        assert C.event_metrics(bad,441000,44100)=={'valid_event_arrays':False}


def test_paired_diagnostic_uses_real_role_hashes_one_checkpoint_shared_budget_and_no_activation(tmp_path,monkeypatch):
    artifact,pins,case,state=setup_case(tmp_path,monkeypatch)
    result=C.compare_case(artifact,pins,case,order=1)
    assert result['status']=='paired_comparison_complete'
    assert [row['role'] for row in state['workers']]==['source','drums']
    assert [row['timeout_seconds'] for row in state['workers']]==[480,400]
    observations=result['observations'];assert len(observations)==2
    assert observations[0]['grid_predicate_passed'] is False
    assert observations[0]['grid_refusal_reason']=='unsupported_or_inconsistent_observed_meter'
    assert observations[1]['grid_predicate_passed'] is True
    assert observations[0]['checkpoint_identity']==observations[1]['checkpoint_identity']
    assert observations[0]['normalized_full_mix_identity']==observations[1]['normalized_full_mix_identity']
    assert observations[0]['rhythm_input_identity']!=observations[1]['rhythm_input_identity']
    for row in observations:
        assert row['native_clock_equal_verified'] is True and row['sample_alignment_established'] is False
        assert row['grid_applied_to_renderer'] is row['musical_acceptance'] is False
    assert result['automatic_fallback_activated'] is result['renderer_or_grid_policy_changed'] is False
    assert result['provider_requests']==result['model_downloads']==0
    assert result['musical_acceptance'] is result['professional_qualified'] is False
    assert state['restore']==state['normalized']==state['cleanup']==1
    assert not list((case/'analysis/common').glob('*.wav'))
    assert all(Path(row['path']).is_file() for row in state['native'].values())
    assert (case/'OBSERVATION-source.json').is_file() and (case/'OBSERVATION-drums.json').is_file()
    assert json.loads((case/'COMPARISON-RESULT.json').read_bytes())==json.loads(json.dumps(result))


def test_common_input_SHA_before_worker_and_native_readback_after_pair_are_required(tmp_path,monkeypatch):
    for fault,count in (('input_before_workers',0),('input_final',2)):
        with monkeypatch.context() as patch:
            root=tmp_path/fault;root.mkdir();artifact,pins,case,state=setup_case(root,patch,fault=fault)
            result=C.compare_case(artifact,pins,case,order=1)
            assert result['status']=='paired_comparison_failed'
            assert result['reason_code']=='comparison_input_identity_changed'
            assert len(state['workers'])==count and state['cleanup']==1


def test_worker_clock_checkpoint_cleanup_and_saved_publication_must_be_bound(tmp_path,monkeypatch):
    reasons={'clock':'comparison_worker_source_or_clock_mismatch','worker_source':'comparison_worker_source_or_clock_mismatch',
        'checkpoint':'comparison_worker_source_or_clock_mismatch','worker_cleanup':'comparison_worker_cleanup_not_verified',
        'publication':'comparison_worker_publication_mismatch','foreign_publication':'comparison_worker_publication_mismatch',
        'unknown_grid':'comparison_unknown_grid_failure'}
    for fault,reason in reasons.items():
        with monkeypatch.context() as patch:
            root=tmp_path/fault;root.mkdir();artifact,pins,case,state=setup_case(root,patch,fault=fault)
            result=C.compare_case(artifact,pins,case,order=1)
            assert result['status']=='paired_comparison_failed' and result['reason_code']==reason
            assert len(state['workers'])==state['cleanup']==1


def test_shared600_deadline_is_not_reset_for_second_forward_and_keeps_failure_receipt(tmp_path,monkeypatch):
    artifact,pins,case,state=setup_case(tmp_path,monkeypatch,fault='deadline')
    result=C.compare_case(artifact,pins,case,order=1)
    assert result['status']=='paired_comparison_failed' and result['reason_code']=='comparison_shared_allowance_exhausted'
    assert result['failed_phase']=='shared_deadline' and result['total_elapsed_seconds']==600
    assert len(state['workers'])==state['cleanup']==1
    assert json.loads((case/'COMPARISON-RESULT.json').read_bytes())==json.loads(json.dumps(result))


def test_cleanup_failure_overrides_completed_pair_without_exposing_exception_content(tmp_path,monkeypatch):
    artifact,pins,case,state=setup_case(tmp_path,monkeypatch,fault='cleanup')
    result=C.compare_case(artifact,pins,case,order=1)
    assert result['status']=='paired_comparison_failed' and result['failed_phase']=='cleanup'
    assert result['reason_code']=='comparison_cleanup_failed'
    assert len(state['workers'])==2 and state['cleanup']==1
    assert 'SECRET' not in json.dumps(result) and 'http' not in json.dumps(result)


def test_preacquisition_credentials_order_manifest_and_artifact_ownership_refuse(tmp_path,monkeypatch):
    artifact,pins,case,state=setup_case(tmp_path,monkeypatch)
    monkeypatch.setenv('MVSEP_API_KEY','SECRET')
    with pytest.raises(ValueError,match='comparison_credentials_must_not_be_injected'):
        C.compare_case(artifact,pins,case,order=1)
    monkeypatch.delenv('MVSEP_API_KEY')
    for bad in (True,2,0):
        with pytest.raises(ValueError,match='comparison_case_outside_authorized_set'):
            C.compare_case(artifact,pins,case,order=bad)
    with pytest.raises(ValueError,match='comparison_must_not_write_inside_artifact'):
        C.compare_case(artifact,pins,artifact/'forbidden',order=1)
    value=json.loads(pins.read_bytes());value['files'].pop();pins.write_text(json.dumps(value))
    with pytest.raises(ValueError,match='comparison_expected_source_pins_invalid'):
        C.compare_case(artifact,pins,case,order=1)
    assert state['restore']==len(state['workers'])==state['cleanup']==0 and not case.exists()


def test_untrusted_worker_error_is_sanitized_and_owned_inputs_cleanup_still_runs(tmp_path,monkeypatch):
    artifact,pins,case,state=setup_case(tmp_path,monkeypatch,fault='uncertain_worker')
    result=C.compare_case(artifact,pins,case,order=1)
    assert result['status']=='paired_comparison_failed' and result['reason_code'] is None
    assert result['private_exception_content_copied'] is False and state['cleanup']==1
    payload=(case/'COMPARISON-RESULT.json').read_text()
    assert 'SECRET' not in payload and 'secret.invalid' not in payload and '?token=' not in payload
