"""Independent profile controls; all target execution is guarded/cloud-only.

Synthetic checkpoint files and substituted estimators are not trained models.
Publisher-derived constants are asserted before synthetic identity substitution.
"""
import copy
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import sys
import numpy as np
import pytest

import djai.models as M


def digest(data):return hashlib.sha256(data).hexdigest()


def final_fixture(tmp_path,monkeypatch,*,write=True):
    payload=b'synthetic checkpoint fixture; never deserialized\n'*64
    small=tmp_path/'small';final=tmp_path/'final'
    monkeypatch.setattr(M,'MODEL_ROOT',small)
    monkeypatch.setattr(M,'FINAL0_MODEL_ROOT',final)
    monkeypatch.setattr(M,'FINAL0_EXPECTED_BYTES',len(payload))
    monkeypatch.setattr(M,'FINAL0_EXPECTED_SHA256',digest(payload))
    manifest=dict(checkpoint_profile='final0',name='Beat This! final0',
        source_url=M.FINAL0_MODEL_URL,bytes=len(payload),sha256=digest(payload),device='cpu',code_version='1.1.0')
    if write:
        final.mkdir();(final/'final0.ckpt').write_bytes(payload)
        (final/'manifest.json').write_text(json.dumps(manifest),encoding='utf-8')
    return payload,small,final,manifest


def worker_fixture(tmp_path,monkeypatch,*,profile='small0'):
    import djai.audio as A
    W=importlib.import_module('djai.intro_rhythm_worker')
    source=tmp_path/'source.wav';source.write_bytes(b'owned source-byte fixture; decoder is substituted')
    checkpoint=tmp_path/('final0.ckpt' if profile=='final0' else 'small0.ckpt')
    checkpoint.write_bytes(b'owned existing checkpoint-byte fixture; estimator is substituted')
    manifest=dict(sha256=digest(checkpoint.read_bytes()),name='controlled installed checkpoint')
    if profile=='final0':manifest.update(checkpoint_profile='final0')
    (tmp_path/'manifest.json').write_text(json.dumps(manifest),encoding='utf-8')
    destination=tmp_path/'job'
    job=dict(source=str(source),source_sha256=digest(source.read_bytes()),destination=str(destination))
    calls=dict(installed=[],estimates=[],decoded=0)
    metadata=dict(sha256=job['source_sha256'],sample_rate_hz=44100,channels=2,duration_seconds=4.)
    signal=np.full(4*A.ANALYSIS_RATE,.125,np.float32)
    def decode(path):
        assert Path(path)==source;calls['decoded']+=1
        return copy.deepcopy(metadata),None,signal,[]
    monkeypatch.setattr(W,'load_audio',decode)
    timeline=dict(method='native_decoded_frame_count',frames=4*44100,sample_rate_hz=44100,
        channels=2,duration_seconds=4.)
    monkeypatch.setattr(A,'native_decoded_timeline',lambda path,**kw:dict(source_timeline=timeline))
    estimate=dict(status='estimated',bpm=120.,beats_seconds=[0.,.5,1.,1.5,2.,2.5,3.,3.5],
        downbeats_seconds=[0.,2.],checkpoint_sha256=manifest['sha256'])
    if profile=='final0':estimate.update(checkpoint_profile='final0',checkpoint_bytes=checkpoint.stat().st_size,
        method='Beat This! final0, CPU, no DBN; local checkpoint.')
    return W,job,source,checkpoint,manifest,calls,estimate


def test_profile_constants_unknown_refusal_and_legacy_small0_manifest_remain_explicit(tmp_path,monkeypatch):
    assert M.FINAL0_EXPECTED_BYTES==81058141
    assert M.FINAL0_EXPECTED_SHA256=='8c328b45f59d8dd3dff219253ff6a8d6482be57d0133a29140e2febbf8eb8331'
    assert M.FINAL0_MODEL_URL.endswith('/final0.ckpt') and M.MODEL_URL.endswith('/small0.ckpt')
    assert M._profile('small0')[-1]==32*1024**2 and M._profile('final0')[-1]==128*1024**2
    for value in ('unknown','final0.ckpt',True,None,[]):
        with pytest.raises(ValueError,match='Unsupported beat checkpoint profile'):
            M.installed_model(profile=value)
    monkeypatch.setattr(M,'MODEL_ROOT',tmp_path/'small');M.MODEL_ROOT.mkdir()
    data=b'legacy manifest has SHA only';(M.MODEL_ROOT/'small0.ckpt').write_bytes(data)
    manifest={'sha256':digest(data)};(M.MODEL_ROOT/'manifest.json').write_text(json.dumps(manifest))
    assert M.installed_model()==M.installed_model(profile='small0')==(M.MODEL_ROOT/'small0.ckpt',manifest)


def test_final0_installed_identity_manifest_profile_and_exact_size_are_required(tmp_path,monkeypatch):
    data,small,final,manifest=final_fixture(tmp_path,monkeypatch)
    assert M.installed_model(profile='final0')==(final/'final0.ckpt',manifest)
    assert M.installed_model() is None and not small.exists()
    (final/'manifest.json').write_text('[]',encoding='utf-8')
    with pytest.raises(ValueError):M.installed_model(profile='final0')
    for key,value in (('checkpoint_profile','small0'),('source_url','https://wrong.invalid/final0.ckpt'),
            ('name','Beat This! small0'),('bytes',len(data)+1),('bytes',True),('sha256','0'*64),
            ('device','cuda'),('code_version','')):
        bad=copy.deepcopy(manifest);bad[key]=value
        (final/'manifest.json').write_text(json.dumps(bad))
        with pytest.raises(ValueError):M.installed_model(profile='final0')
    (final/'manifest.json').write_text(json.dumps(manifest));(final/'final0.ckpt').write_bytes(data+b'x')
    with pytest.raises(ValueError):M.installed_model(profile='final0')
    (final/'final0.ckpt').write_bytes(b'x'*len(data))
    with pytest.raises(ValueError):M.installed_model(profile='final0')


class Response:
    def __init__(self,body):self.body=body;self.position=0
    def __enter__(self):return self
    def __exit__(self,*args):return False
    def read(self,count):
        data=self.body[self.position:self.position+count];self.position+=len(data);return data


def test_explicit_final0_installer_uses_only_pinned_profile_and_preserves_default_storage(tmp_path,monkeypatch):
    data,small,final,manifest=final_fixture(tmp_path,monkeypatch,write=False)
    small.mkdir();sentinel=small/'preserved';sentinel.write_bytes(b'unchanged default installation')
    final.mkdir();(final/'manifest.json').write_text('[]',encoding='utf-8')
    calls=[]
    def opened(url,**kwargs):
        actual=getattr(url,'full_url',url);calls.append((actual,kwargs))
        assert actual==M.FINAL0_MODEL_URL and 0<kwargs['timeout']<=120
        return Response(data)
    monkeypatch.setattr(M.urllib.request,'urlopen',opened)
    monkeypatch.setattr(M.importlib.metadata,'version',lambda name:'1.1.0')
    result=M.install_model(profile='final0')
    assert len(calls)==1 and result['sha256']==digest(data) and result['bytes']==len(data)
    assert result['checkpoint_profile']=='final0' and result['source_url']==M.FINAL0_MODEL_URL
    assert result['publisher_sha256'] is None and result['integrity_basis']=='observed_received_and_read_back_bytes_2026-10-09'
    assert M.installed_model(profile='final0')[1]==result
    assert sentinel.read_bytes()==b'unchanged default installation'
    assert not list(final.glob('*.download'))
    assert M.install_model(profile='final0')==result and len(calls)==1


def test_wrong_final0_download_never_publishes_admission_and_no_automatic_second_request(tmp_path,monkeypatch):
    for fault in ('digest','size','stream_budget'):
        with monkeypatch.context() as patch:
            root=tmp_path/fault;root.mkdir()
            data,small,final,manifest=final_fixture(root,patch,write=False);calls=[]
            patch.setattr(M.importlib.metadata,'version',lambda name:'1.1.0')
            payload=(b'x'*len(data) if fault=='digest' else data+b'x' if fault=='size' else data)
            def opened(url,**kwargs):calls.append(True);return Response(payload)
            patch.setattr(M.urllib.request,'urlopen',opened)
            if fault=='stream_budget':
                # Asserted real32/128MiB caps above; shrink only the fake transfer
                # allowance to exercise the streaming refusal without large data.
                spec=M._profile
                patch.setattr(M,'_profile',lambda profile:spec(profile)[:3]+(len(data)-1,))
            with pytest.raises(ValueError):M.install_model(profile='final0')
            assert len(calls)==1 and not (final/'manifest.json').exists()
            assert not (final/'final0.ckpt').exists() and not list(final.glob('*.download'))


def test_estimator_explicit_final0_uses_verified_file_path_not_download_shortname(tmp_path,monkeypatch):
    data,small,final,manifest=final_fixture(tmp_path,monkeypatch);calls=[]
    class Audio2Beats:
        def __init__(self,**kwargs):
            calls.append(kwargs)
            assert kwargs==dict(checkpoint_path=str(final/'final0.ckpt'),device='cpu',float16=False,dbn=False)
        def __call__(self,signal,rate):
            assert len(signal)==4*22050 and rate==22050
            return np.arange(0,4,.5),np.asarray([0.,2.])
    monkeypatch.setitem(sys.modules,'torch',SimpleNamespace(set_num_threads=lambda count:None))
    monkeypatch.setitem(sys.modules,'beat_this.inference',SimpleNamespace(Audio2Beats=Audio2Beats))
    monkeypatch.setattr(M.urllib.request,'urlopen',lambda *a,**k:pytest.fail('Inference attempted acquisition'))
    result=M.beat_this_rhythm(np.full(4*22050,.125,np.float32),22050,final/'final0.ckpt',manifest,
        checkpoint_profile='final0')
    assert len(calls)==1 and result['status']=='estimated' and result['checkpoint_profile']=='final0'
    assert result['checkpoint_sha256']==manifest['sha256']
    assert result['beats_seconds']==[0.,.5,1.,1.5,2.,2.5,3.,3.5]
    assert result['downbeats_seconds']==[0.,2.] and 'final0' in result['method']


def test_estimator_unknown_or_mismatched_profile_refuses_before_model_construction(tmp_path,monkeypatch):
    data,small,final,manifest=final_fixture(tmp_path,monkeypatch)
    def forbidden(*args,**kwargs):pytest.fail('Invalid profile reached inference or acquisition')
    monkeypatch.setattr(M.urllib.request,'urlopen',forbidden)
    monkeypatch.setitem(sys.modules,'beat_this.inference',SimpleNamespace(Audio2Beats=forbidden))
    signal=np.full(4*22050,.125,np.float32)
    for profile,record in (('unknown',manifest),('final0',dict(manifest,checkpoint_profile='small0')),
            ('small0',manifest)):
        with pytest.raises(ValueError):M.beat_this_rhythm(signal,22050,final/'final0.ckpt',record,checkpoint_profile=profile)
    with pytest.raises(ValueError,match='manifest conflicts with requested profile'):
        M.beat_this_rhythm(signal,22050,final/'final0.ckpt',manifest)


def test_worker_default_keeps_legacy_no_keyword_installed_and_estimator_calls(tmp_path,monkeypatch):
    W,job,source,checkpoint,manifest,calls,estimate=worker_fixture(tmp_path,monkeypatch)
    def installed():calls['installed'].append({});return checkpoint,manifest
    def infer(signal,rate,path,record):
        calls['estimates'].append({});assert path==checkpoint and record==manifest;return estimate
    monkeypatch.setattr(W,'installed_model',installed);monkeypatch.setattr(W,'beat_this_rhythm',infer)
    result=W.work(job)
    assert calls['installed']==[{},{}] and calls['estimates']==[{}] and calls['decoded']==1
    assert result['status']=='complete' and result['analysis']['rhythm']==estimate
    assert json.loads((Path(job['destination'])/'intro-rhythm.json').read_bytes())==result


def test_final0_worker_profile_is_consistent_before_after_and_final_dependency_readback(tmp_path,monkeypatch):
    for changed in (False,True):
        with monkeypatch.context() as patch:
            root=tmp_path/str(changed);root.mkdir()
            W,job,source,checkpoint,manifest,calls,estimate=worker_fixture(root,patch,profile='final0')
            job['checkpoint_profile']='final0'
            def installed(*,profile):
                calls['installed'].append(profile);assert profile=='final0';return checkpoint,manifest
            def infer(signal,rate,path,record,*,checkpoint_profile):
                assert checkpoint_profile=='final0' and path==checkpoint and record==manifest
                calls['estimates'].append(checkpoint_profile)
                if changed:(root/'manifest.json').write_text(json.dumps(dict(manifest,changed=True)))
                return dict(estimate,checkpoint_profile='final0')
            patch.setattr(W,'installed_model',installed);patch.setattr(W,'beat_this_rhythm',infer)
            output=Path(job['destination'])/'intro-rhythm.json'
            if changed:
                with pytest.raises(ValueError):W.work(job)
                assert not output.exists()
            else:
                result=W.work(job)
                assert result['checkpoint_profile']=='final0' and result['analysis']['rhythm']['checkpoint_profile']=='final0'
                assert result['dependencies_sha256'][str(checkpoint)]==manifest['sha256']
                assert calls['installed']==['final0','final0']
            assert calls['estimates']==['final0'] and calls['decoded']==1


def test_worker_missing_unknown_or_wrong_backend_profile_refuses_before_decode_or_download(tmp_path,monkeypatch):
    for kind in ('missing','unknown','unknown_backend','wrong_backend'):
        with monkeypatch.context() as patch:
            root=tmp_path/kind;root.mkdir()
            W,job,source,checkpoint,manifest,calls,estimate=worker_fixture(root,patch,profile='final0')
            job['checkpoint_profile']='unknown' if kind=='unknown' else 'final0'
            if kind=='unknown_backend':job['backend']='unowned_backend'
            if kind=='wrong_backend':job['backend']='allinone_opening'
            patch.setattr(W,'installed_model',lambda **kwargs:None)
            patch.setattr(W,'load_audio',lambda *a,**k:pytest.fail('Refused profile decoded audio'))
            patch.setattr(W,'_allinone_opening',lambda *a,**k:pytest.fail('final0 reached alternate backend'))
            with pytest.raises(ValueError):W.work(job)
            assert not (Path(job['destination'])/'intro-rhythm.json').exists()


def test_comparator_explicit_profile_kwargs_saved_request_provenance_and_final_readback(tmp_path,monkeypatch):
    path=Path(__file__).with_name('test_drums_rhythm_comparison.py')
    spec=importlib.util.spec_from_file_location('final0_existing_comparator_controls',path)
    B=importlib.util.module_from_spec(spec);spec.loader.exec_module(B)
    import djai.jobs as jobs
    for scene in ('legacy','final0','worker_wrong_profile','saved_wrong_profile','installed_changed'):
        with monkeypatch.context() as patch:
            root=tmp_path/scene;root.mkdir()
            artifact,pins,case,state=B.setup_case(root,patch)
            C=B.C;profile='small0' if scene=='legacy' else 'final0'
            checkpoint=root/'checkpoint';pin=C.identity(checkpoint)
            manifest=dict(checkpoint_profile='final0',bytes=pin['bytes'],sha256=pin['sha256'])
            lookups=[];requested=[]
            def installed(**kwargs):
                assert kwargs==({} if profile=='small0' else {'profile':'final0'})
                lookups.append(dict(kwargs))
                value=dict(manifest)
                if scene=='installed_changed' and len(lookups)>1:value['changed']=True
                return checkpoint,value
            patch.setattr(M,'installed_model',installed)
            worker=jobs.run_worker
            def forward(path,destination,**kwargs):
                requested.append(copy.deepcopy(kwargs['parameters']))
                assert kwargs['parameters']==({'backend':'beat_this'} if profile=='small0' else
                    {'backend':'beat_this','checkpoint_profile':'final0'})
                legacy=dict(kwargs,parameters={'backend':'beat_this'})
                result=worker(path,destination,**legacy)
                if profile=='final0':
                    result.update(checkpoint_profile='final0',model=dict(manifest),checkpoint_identity=pin,
                        checkpoint_manifest_identity={'bytes':123,'sha256':'a'*64})
                    result['analysis']['rhythm'].update(checkpoint_profile='final0')
                    saved=copy.deepcopy(result)
                    if scene=='worker_wrong_profile':result['checkpoint_profile']='small0'
                    if scene=='saved_wrong_profile':saved['checkpoint_profile']='small0'
                    Path(result['result_path']).write_text(json.dumps(saved),encoding='utf-8')
                return result
            patch.setattr(jobs,'run_worker',forward)
            result=(C.compare_case(artifact,pins,case,order=1) if profile=='small0' else
                C.compare_case(artifact,pins,case,order=1,checkpoint_profile='final0'))
            assert state['cleanup']==1
            if scene in ('legacy','final0'):
                assert result['status']=='paired_comparison_complete' and len(lookups)==len(requested)==2
                if profile=='final0':
                    assert result['checkpoint_profile']=='final0'
                    assert all(row['checkpoint_profile']=='final0' for row in result['observations'])
                else:assert 'checkpoint_profile' not in result
                assert result['automatic_fallback_activated'] is result['renderer_or_grid_policy_changed'] is False
            else:
                assert result['status']=='paired_comparison_failed'
                expected={'worker_wrong_profile':'comparison_worker_source_or_clock_mismatch',
                    'saved_wrong_profile':'comparison_worker_publication_mismatch',
                    'installed_changed':'comparison_checkpoint_identity_changed'}[scene]
                assert result['reason_code']==expected
