"""Cloud-only recovery/launch controls; media and workers are synthetic seams."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from types import ModuleType,SimpleNamespace

import pytest

spec=importlib.util.spec_from_file_location('playlist_launch_controls',Path(__file__).with_name('launch.py'))
L=importlib.util.module_from_spec(spec);spec.loader.exec_module(L)


def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value),encoding='utf-8')


def fixture(tmp_path):
    artifact=tmp_path/'artifact';acquired=artifact/'_temp/playlist24-acquisition'
    stems=acquired/'stems/01';stems.mkdir(parents=True)
    files={}
    for role in L.ROLES:
        path=stems/(role+'.mp3');path.write_bytes(('synthetic-'+role).encode())
        files[role]={'path':'/not-accessible-old-runner/'+role+'.mp3',**L.identity(path),
            'native_header':{'sample_rate_hz':48000 if role=='source' else 44100,'channels':2}}
    source={k:files['source'][k] for k in ('bytes','sha256')}
    raw={'schema':'playlist24-private-saved-stems-v1','order':1,'files':files,
        'original_source':{'path':'/never-follow-old-intake/original.mp3',**source},
        'source_bytes_verified_before_stems':True,'sample_clock_decoded_alignment_verified':False}
    write(stems/'PRIVATE-LOCAL-STEMS.json',raw)
    case=acquired/'provider/01'
    done={'status':'done','order':1,'source_sha256':source['sha256'],'source_bytes':source['bytes'],
        'outputs':{role:{'bytes':files[role]['bytes'],'format':'mp3','url':'https://private.invalid/unused-capability'}
            for role in L.ROLES if role!='source'}}
    done['outputs']['instrum']={'bytes':1,'format':'mp3','url':'https://private.invalid/unused'}
    write(case/'DONE.json',done);write(case/'INTENT.json',{'synthetic':'intent'})
    write(case/'ACCEPTED.json',{'hash':'synthetic-private-handle'})
    return artifact,stems,case,raw,source


def restore(artifact,destination,source):
    return L.restore_saved_stems(artifact,destination,order=1,
        expected_source_sha256=source['sha256'],expected_source_bytes=source['bytes'])


def test_recovery_verifies_all_bytes_preserves_raw_ledger_and_rebinds_only_new_paths(tmp_path):
    artifact,stems,case,raw,source=fixture(tmp_path)
    snapshots={path:L.identity(path) for path in artifact.rglob('*') if path.is_file()}
    destination=tmp_path/'recovered'
    manifest,report=restore(artifact,destination,source)
    rebound=json.loads(manifest.read_bytes())
    assert report['status']=='seven_saved_stems_recovered_exactly'
    assert report['files']['source']==source and report['stale_absolute_paths_followed'] is False
    assert report['provider_requests']==0 and report['provider_resume_authorized_by_this_copy'] is False
    assert set(rebound['files'])==set(L.ROLES)
    for role in L.ROLES:
        assert Path(rebound['files'][role]['path'])==destination/(role+'.mp3')
        assert L.identity(destination/(role+'.mp3'))==L.identity(stems/(role+'.mp3'))
    assert rebound['original_source']['path']==str(destination/'source.mp3')
    assert L.identity(destination/'RAW-PRIVATE-LOCAL-STEMS.json')==L.identity(stems/'PRIVATE-LOCAL-STEMS.json')
    for path in case.iterdir():assert L.identity(destination/'RAW-LEDGER'/path.name)==L.identity(path)
    assert all(L.identity(path)==identity for path,identity in snapshots.items())
    text=json.dumps(report)
    assert 'private.invalid' not in text and 'synthetic-private-handle' not in text
    assert '/not-accessible-old-runner' not in text and str(destination) not in text


def test_independent_wrong_original_identity_refuses_before_any_recovered_output(tmp_path):
    artifact,stems,case,raw,source=fixture(tmp_path)
    for index,bad in enumerate((dict(source,sha256='0'*64),dict(source,bytes=source['bytes']+1))):
        destination=tmp_path/f'refused-{index}'
        with pytest.raises(L.LaunchRefused,match='artifact_original_not_independently_bound'):
            restore(artifact,destination,bad)
        assert not destination.exists()


def test_ambiguous_or_missing_structural_artifact_manifest_is_not_guessed(tmp_path):
    artifact,stems,case,raw,source=fixture(tmp_path)
    duplicate=artifact/'other/playlist24-acquisition/stems/01/PRIVATE-LOCAL-STEMS.json'
    write(duplicate,raw)
    with pytest.raises(L.LaunchRefused,match='one_structural_saved_stem_manifest_required'):
        restore(artifact,tmp_path/'ambiguous',source)
    duplicate.unlink();(stems/'PRIVATE-LOCAL-STEMS.json').unlink()
    write(artifact/'unrelated/PRIVATE-LOCAL-STEMS.json',raw)
    with pytest.raises(L.LaunchRefused,match='one_structural_saved_stem_manifest_required'):
        restore(artifact,tmp_path/'missing',source)


def test_symlinked_media_or_ledger_cannot_escape_the_extracted_artifact(tmp_path):
    artifact,stems,case,raw,source=fixture(tmp_path)
    outside=tmp_path/'outside.mp3';outside.write_bytes((stems/'vocals.mp3').read_bytes())
    (stems/'vocals.mp3').unlink();(stems/'vocals.mp3').symlink_to(outside)
    with pytest.raises(L.LaunchRefused,match='artifact_file_changed_or_not_expected'):
        restore(artifact,tmp_path/'symlink-media',source)
    (stems/'vocals.mp3').unlink();(stems/'vocals.mp3').write_bytes(outside.read_bytes())
    outside_ledger=tmp_path/'outside-ledger';case.rename(outside_ledger)
    case.symlink_to(outside_ledger,target_is_directory=True)
    with pytest.raises(L.LaunchRefused,match='selected_ledger_escaped_owned_artifact'):
        restore(artifact,tmp_path/'symlink-ledger',source)


def test_changed_role_bytes_refuse_without_publishing_rebound_manifest(tmp_path):
    artifact,stems,case,raw,source=fixture(tmp_path)
    (stems/'drums.mp3').write_bytes(b'altered synthetic drums')
    destination=tmp_path/'changed-role'
    with pytest.raises(L.LaunchRefused,match='artifact_file_changed_or_not_expected'):
        restore(artifact,destination,source)
    assert not (destination/'PRIVATE-LOCAL-STEMS.json').exists()


def test_wrong_completed_source_and_incomplete_original_ledger_cannot_be_published(tmp_path):
    artifact,stems,case,raw,source=fixture(tmp_path)
    done=json.loads((case/'DONE.json').read_bytes());done['source_sha256']='0'*64
    write(case/'DONE.json',done)
    with pytest.raises(L.LaunchRefused,match='completed_ledger_source_binding_invalid'):
        restore(artifact,tmp_path/'wrong-done',source)
    done['source_sha256']=source['sha256'];write(case/'DONE.json',done)
    (case/'ACCEPTED.json').unlink()
    destination=tmp_path/'incomplete-ledger'
    with pytest.raises(L.LaunchRefused,match='complete_original_selected_ledger_required'):
        restore(artifact,destination,source)
    assert not (destination/'PRIVATE-LOCAL-STEMS.json').exists()


def test_recovery_destination_cannot_mutate_original_artifact_tree(tmp_path):
    artifact,stems,case,raw,source=fixture(tmp_path)
    with pytest.raises(L.LaunchRefused,match='recovery_must_not_write_inside_original_artifact'):
        restore(artifact,artifact/'new-recovery',source)
    assert not (artifact/'new-recovery').exists()


def analysis_seam(monkeypatch,root,*,fault=None,checkpoint_present=True):
    for name in ('GITHUB_TOKEN','GH_TOKEN','MVSEP_API_KEY'):monkeypatch.delenv(name,raising=False)
    checkpoint=root/'synthetic-checkpoint';checkpoint.write_bytes(b'not a real model')
    installed=(checkpoint,{'sha256':L.identity(checkpoint)['sha256']})
    calls=[];model_calls=[]
    def model():
        model_calls.append(True)
        if not checkpoint_present:return None
        if fault=='checkpoint_changed' and len(model_calls)>1:return checkpoint,{'sha256':'0'*64}
        return installed
    def normalize(manifest,destination):
        calls.append(('normalize',Path(manifest),Path(destination)))
        destination.mkdir()
        files={}
        for role in L.ROLES:
            path=destination/(role+'.wav');path.write_bytes(('common-'+role).encode())
            files[role]={'path':str(path),'sha256':L.identity(path)['sha256']}
        write(destination/'PRIVATE-RENDER-JOB.json',{'inputs':{role:files[role]
            for role in ('source','drums','bass','other','vocals')}})
        return {'status':'seven_common_rate_files_equal_length','sample_rate_hz':44100,'common_frames':176400}
    def worker(source,output_root,**kwargs):
        calls.append(('worker',Path(source),Path(output_root),kwargs))
        assert all(not L.os.environ.get(name) for name in ('GITHUB_TOKEN','GH_TOKEN','MVSEP_API_KEY'))
        report={'status':'complete','source_sha256':L.identity(source)['sha256'],
            'analysis':{'rhythm':{'status':'estimated','beats_seconds':[0.,.5,1.,1.5],
                'downbeats_seconds':[0.,1.5]}},
            'source_timeline':{'method':'native_decoded_frame_count','frames':176400,'sample_rate_hz':44100,'channels':2},
            'supervision':{'cleanup_complete':fault!='cleanup'}}
        if fault=='wrong_source':report['source_sha256']='0'*64
        if fault=='wrong_timeline':report['source_timeline']['frames']=176399
        if fault=='source_changed':Path(source).write_bytes(b'changed normalized source')
        path=Path(output_root)/'case/intro-rhythm.json';write(path,report)
        report['result_path']=str(path)
        return report
    fake_package=ModuleType('djai');fake_package.__path__=[]
    monkeypatch.setitem(sys.modules,'djai',fake_package)
    monkeypatch.setitem(sys.modules,'djai.models',SimpleNamespace(installed_model=model))
    monkeypatch.setitem(sys.modules,'djai.jobs',SimpleNamespace(run_worker=worker))
    original_spec=L.importlib.util.spec_from_file_location
    original_module=L.importlib.util.module_from_spec
    marker=SimpleNamespace(loader=SimpleNamespace(exec_module=lambda module:None))
    fake_module=SimpleNamespace(normalize=normalize)
    monkeypatch.setattr(L.importlib.util,'spec_from_file_location',
        lambda name,path:marker if name=='playlist_common_rate' else original_spec(name,path))
    monkeypatch.setattr(L.importlib.util,'module_from_spec',
        lambda spec:fake_module if spec is marker else original_module(spec))
    return calls,model_calls


def test_launch_uses_complete_normalized_source_hash_and_existing_supervised_worker_contract(tmp_path,monkeypatch):
    root=tmp_path/'analysis';root.mkdir()
    calls,_=analysis_seam(monkeypatch,root)
    result=L.launch_analysis(root/'unused-rebound.json',root)
    assert [row[0] for row in calls]==['normalize','worker']
    _,source,output,kwargs=calls[1]
    assert kwargs['module']=='djai.intro_rhythm_worker' and kwargs['result_name']=='intro-rhythm.json'
    assert kwargs['parameters']=={'backend':'beat_this'} and kwargs['memory_mib']==3072
    assert 0<kwargs['timeout_seconds']<=480 and output==root/'rhythm'
    job=json.loads((root/'PRIVATE-ANALYZED-RENDER-JOB.json').read_bytes())
    assert set(job)=={'inputs','rhythm'} and set(job['inputs'])=={'source','drums','bass','other','vocals'}
    assert job['inputs']['source']['sha256']==L.identity(source)['sha256']
    assert job['rhythm']['sha256']==L.identity(Path(job['rhythm']['path']))['sha256']
    assert result['status']=='normalized_source_bound_rhythm_job_ready'
    assert result['source_identity']==L.identity(source) and result['worker_cleanup_complete'] is True
    assert result['intro_outro_rendered'] is False and result['musical_acceptance'] is False
    assert str(root) not in json.dumps(result)


def test_credentials_or_missing_checkpoint_cannot_start_normalization_or_inference(tmp_path,monkeypatch):
    root=tmp_path/'no-model';root.mkdir()
    calls,models=analysis_seam(monkeypatch,root,checkpoint_present=False)
    with pytest.raises(L.LaunchRefused,match='verified_local_beat_checkpoint_required_no_download'):
        L.launch_analysis(root/'unused.json',root)
    assert calls==[] and len(models)==1
    monkeypatch.setenv('MVSEP_API_KEY','SYNTHETIC-NOT-REAL')
    with pytest.raises(L.LaunchRefused,match='analysis_credentials_must_not_be_injected'):
        L.launch_analysis(root/'unused.json',root)
    assert calls==[] and len(models)==1 and not (root/'PRIVATE-ANALYZED-RENDER-JOB.json').exists()


def test_worker_misbinding_cleanup_source_mutation_or_checkpoint_change_never_publishes_ready_job(tmp_path,monkeypatch):
    for fault in ('wrong_source','wrong_timeline','cleanup','source_changed','checkpoint_changed'):
        with monkeypatch.context() as patch:
            root=tmp_path/fault;root.mkdir()
            calls,_=analysis_seam(patch,root,fault=fault)
            with pytest.raises(L.LaunchRefused):L.launch_analysis(root/'unused.json',root)
            assert [row[0] for row in calls]==['normalize','worker']
            assert not (root/'PRIVATE-ANALYZED-RENDER-JOB.json').exists()
            assert not (root/'ANALYSIS-LAUNCH-RESULT.json').exists()
