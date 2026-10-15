"""Independent explicit-profile orchestration controls; execute only in cloud.

Reuse existing synthetic decode/worker boundaries. No model bytes are loaded,
and these byte-file/provenance controls do not establish rhythm quality.
"""
import copy
import importlib.util
import json
from pathlib import Path
import sys

import pytest

HERE=Path(__file__).resolve().parent


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def final_launch_seam(controls,monkeypatch,root,*,fault=None):
    L=controls.L
    calls,_=controls.analysis_seam(monkeypatch,root)
    checkpoint=root/'synthetic-checkpoint'
    manifest=dict(checkpoint_profile='final0',**L.identity(checkpoint),device='cpu',code_version='synthetic-control')
    manifest_path=root/'manifest.json';controls.write(manifest_path,manifest)
    state=dict(models=[],calls=calls,checkpoint=checkpoint,manifest=manifest,manifest_path=manifest_path)
    def installed(*,profile='small0'):
        state['models'].append(profile)
        assert profile=='final0'
        value=copy.deepcopy(manifest)
        if fault=='pre_profile':value['checkpoint_profile']='small0'
        if fault=='post_model' and len(state['models'])>1:value['code_version']='changed'
        return checkpoint,value
    sys.modules['djai.models'].installed_model=installed
    original_worker=sys.modules['djai.jobs'].run_worker
    def worker(source,destination,**kwargs):
        assert kwargs['parameters']=={'backend':'beat_this','checkpoint_profile':'final0'}
        report=original_worker(source,destination,**kwargs)
        report.update(checkpoint_profile='final0',checkpoint_identity=L.identity(checkpoint),
            checkpoint_manifest_identity=L.identity(manifest_path),model=copy.deepcopy(manifest))
        report['analysis']['rhythm'].update(checkpoint_profile='final0',
            checkpoint_sha256=L.identity(checkpoint)['sha256'],checkpoint_bytes=L.identity(checkpoint)['bytes'],
            method='Beat This! final0, CPU, no DBN; local checkpoint.')
        if fault=='returned_profile':report['checkpoint_profile']='small0'
        if fault=='returned_digest':report['checkpoint_identity']['sha256']='f'*64
        if fault=='returned_rhythm':report['analysis']['rhythm']['checkpoint_profile']='small0'
        saved=copy.deepcopy(report)
        if fault=='saved_profile':saved['checkpoint_profile']='small0'
        if fault=='saved_analysis':saved['analysis']['rhythm']['method']='unreviewed'
        if fault=='saved_clock':saved['source_timeline']['frames']-=1
        controls.write(Path(report['result_path']),saved)
        if fault=='checkpoint_bytes':checkpoint.write_bytes(b'changed checkpoint bytes')
        if fault=='manifest_bytes':controls.write(manifest_path,dict(manifest,code_version='changed'))
        return report
    sys.modules['djai.jobs'].run_worker=worker
    return state


def test_default_launcher_retains_noarg_small0_worker_parameters_and_report_shape(tmp_path,monkeypatch):
    C=load('final_render_default_launch',HERE/'test_launch.py');L=C.L
    root=tmp_path/'analysis';root.mkdir()
    calls,models=C.analysis_seam(monkeypatch,root)
    result=L.launch_analysis(root/'unused.json',root)
    assert models==[True,True]
    assert calls[1][3]['parameters']=={'backend':'beat_this'}
    assert 'checkpoint_profile' not in result and 'rhythm_profile_provenance' not in result
    job=json.loads((root/'PRIVATE-ANALYZED-RENDER-JOB.json').read_bytes())
    assert set(job)=={'inputs','rhythm'}
    assert result['new_model_download'] is result['intro_outro_rendered'] is result['musical_acceptance'] is False


def test_explicit_final0_launcher_binds_actual_checkpoint_manifest_saved_rhythm_and_hashed_job(tmp_path,monkeypatch):
    C=load('final_render_positive_launch',HERE/'test_launch.py');L=C.L
    root=tmp_path/'analysis';root.mkdir();state=final_launch_seam(C,monkeypatch,root)
    result=L.launch_analysis(root/'unused.json',root,checkpoint_profile='final0')
    job_path=root/'PRIVATE-ANALYZED-RENDER-JOB.json';job=json.loads(job_path.read_bytes())
    rhythm_path=Path(job['rhythm']['path']);raw=json.loads(rhythm_path.read_bytes())
    expected=dict(checkpoint_profile='final0',checkpoint_identity=L.identity(state['checkpoint']),
        checkpoint_manifest_identity=L.identity(state['manifest_path']),
        rhythm_publication_identity=L.identity(rhythm_path),
        source_identity=L.identity(Path(job['inputs']['source']['path'])))
    assert state['models']==['final0','final0']
    assert result['checkpoint_profile_verified'] is True and result['checkpoint_profile']=='final0'
    assert result['rhythm_profile_provenance']==job['rhythm_profile_provenance']==expected
    assert result['job_identity']==L.identity(job_path) and raw['model']==state['manifest']
    assert result['checkpoint_identity']==expected['checkpoint_identity']
    assert result['checkpoint_manifest_identity']==expected['checkpoint_manifest_identity']
    assert state['calls'][1][3]['parameters']=={'backend':'beat_this','checkpoint_profile':'final0'}
    assert result['new_model_download'] is result['intro_outro_rendered'] is result['musical_acceptance'] is False


def test_final0_launcher_refuses_pre_post_or_returned_saved_profile_identity_disagreement(tmp_path,monkeypatch):
    C=load('final_render_negative_launch',HERE/'test_launch.py');L=C.L
    for fault in ('pre_profile','returned_profile','returned_digest','returned_rhythm',
            'saved_profile','saved_analysis','saved_clock','checkpoint_bytes','manifest_bytes','post_model'):
        with monkeypatch.context() as patch:
            root=tmp_path/fault;root.mkdir();state=final_launch_seam(C,patch,root,fault=fault)
            with pytest.raises(L.LaunchRefused):
                L.launch_analysis(root/'unused.json',root,checkpoint_profile='final0')
            assert not (root/'PRIVATE-ANALYZED-RENDER-JOB.json').exists()
            assert not (root/'ANALYSIS-LAUNCH-RESULT.json').exists()
            assert len(state['calls'])==(0 if fault=='pre_profile' else 2)


def test_actual_batch_profile_verifier_rechecks_real_launcher_metadata_and_current_model(tmp_path,monkeypatch):
    C=load('final_render_verifier_launch',HERE/'test_launch.py')
    B=load('final_render_verifier_batch',HERE/'test_batch_render.py');M=B.B
    case=tmp_path/'case';analysis=case/'analysis';analysis.mkdir(parents=True)
    state=final_launch_seam(C,monkeypatch,analysis)
    launch=C.L.launch_analysis(analysis/'unused.json',analysis,checkpoint_profile='final0')
    proof=M.verified_final0_analysis(case)
    assert proof==dict(launch['rhythm_profile_provenance'],
        analysis_launch_identity=M.identity(analysis/'ANALYSIS-LAUNCH-RESULT.json'),
        job_identity=M.identity(analysis/'PRIVATE-ANALYZED-RENDER-JOB.json'))
    source=Path(json.loads((analysis/'PRIVATE-ANALYZED-RENDER-JOB.json').read_bytes())['inputs']['source']['path'])
    original=source.read_bytes();source.write_bytes(b'changed source after launcher publication')
    with pytest.raises(ValueError,match='requested_checkpoint_profile_not_proven'):M.verified_final0_analysis(case)
    source.write_bytes(original)
    path=analysis/'ANALYSIS-LAUNCH-RESULT.json';saved=json.loads(path.read_bytes())
    for mutate in (lambda x:x.update(checkpoint_profile='small0'),
            lambda x:x.update(checkpoint_profile_verified=1),
            lambda x:x['rhythm_profile_provenance']['checkpoint_identity'].update(sha256='f'*64)):
        bad=copy.deepcopy(saved);mutate(bad);C.write(path,bad)
        with pytest.raises(ValueError,match='requested_checkpoint_profile_not_proven'):M.verified_final0_analysis(case)
    C.write(path,saved);state['checkpoint'].write_bytes(b'changed current model')
    with pytest.raises(ValueError,match='requested_checkpoint_profile_not_proven'):M.verified_final0_analysis(case)


def test_batch_explicit_final0_propagates_only_to_launcher_and_rechecks_profile_after_render(tmp_path,monkeypatch):
    B=load('final_render_batch_connected',HERE/'test_batch_render.py');M=B.B
    C=load('final_render_batch_launcher',HERE/'test_launch.py')
    for mode in ('default','final0','wrong_pre_profile','post_manifest','wrong_render_source'):
        with monkeypatch.context() as patch:
            scenario=tmp_path/mode;scenario.mkdir()
            artifact,original,pins,rows=B.prepare(scenario,patch);calls=[];states=[]
            def guard(args):
                calls.append(args)
                if args[0].endswith('/launch.py'):
                    analysis=Path(B.argument(args,'--work-root'));analysis.mkdir()
                    if mode=='default':
                        assert '--checkpoint-profile' not in args
                        (analysis/'PRIVATE-ANALYZED-RENDER-JOB.json').write_text('{}')
                    else:
                        assert B.argument(args,'--checkpoint-profile')=='final0'
                        state=final_launch_seam(C,patch,analysis);states.append(state)
                        C.L.launch_analysis(analysis/'unused.json',analysis,checkpoint_profile='final0')
                        if mode=='wrong_pre_profile':
                            p=analysis/'ANALYSIS-LAUNCH-RESULT.json';value=json.loads(p.read_bytes())
                            value['checkpoint_profile']='small0';C.write(p,value)
                    return 0
                assert '--checkpoint-profile' not in args
                export=B.write_synthetic_render(args)
                if mode!='default':
                    value=json.loads((export/'RESULT.json').read_bytes())
                    job=json.loads((export.parents[1]/'analysis/PRIVATE-ANALYZED-RENDER-JOB.json').read_bytes())
                    source=Path(job['inputs']['source']['path'])
                    value['inputs']={'source':M.identity(source)}
                    if mode=='wrong_render_source':value['inputs']['source']['sha256']='f'*64
                    C.write(export/'RESULT.json',value)
                    if mode=='post_manifest':C.write(states[0]['manifest_path'],dict(states[0]['manifest'],code_version='changed'))
                return 0
            patch.setattr(M,'guarded',guard);root=scenario/'output'
            result=(M.run(artifact,pins,root,1) if mode=='default' else
                M.run(artifact,pins,root,1,checkpoint_profile='final0'))
            accepted=mode in ('default','final0')
            assert result['engineering_candidates']==int(accepted)
            assert result['refused_tracks']==int(not accepted)
            assert len(calls)==(1 if mode=='wrong_pre_profile' else 2)
            assert (root/'verified-candidates/01/RESULT.json').exists()==accepted
            if mode=='default':
                assert 'checkpoint_profile' not in result and 'checkpoint_profile' not in result['cases'][0]
            else:
                assert result['checkpoint_profile']=='final0'
                assert result['checkpoint_profile_verified_for_saved_candidates'] is accepted
                if accepted:
                    assert result['cases'][0]['checkpoint_profile_verified'] is True
                    assert result['cases'][0]['rhythm_profile_provenance']['checkpoint_identity']==M.identity(states[0]['checkpoint'])
            assert result['provider_submissions']==0
            assert result['musical_acceptance'] is result['professional_qualified'] is False


def test_unknown_profile_refuses_before_normalization_recovery_or_guard(tmp_path,monkeypatch):
    C=load('final_render_unknown_launch',HERE/'test_launch.py')
    B=load('final_render_unknown_batch',HERE/'test_batch_render.py')
    for name in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY'):
        monkeypatch.delenv(name,raising=False)
    calls=[];monkeypatch.setattr(B.B,'guarded',lambda args:calls.append(args) or 0)
    for i,profile in enumerate(('unreviewed',None,True,1)):
        with pytest.raises(C.L.LaunchRefused,match='unsupported_explicit_checkpoint_profile'):
            C.L.launch_analysis(tmp_path/'missing.json',tmp_path,checkpoint_profile=profile)
        target=tmp_path/f'refused-{i}'
        with pytest.raises(ValueError,match='unsupported_explicit_checkpoint_profile'):
            B.B.run(tmp_path/'missing',tmp_path/'missing.json',target,1,checkpoint_profile=profile)
        assert not target.exists()
    assert calls==[]
