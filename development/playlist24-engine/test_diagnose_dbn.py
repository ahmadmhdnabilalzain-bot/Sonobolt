"""Independent diagnostic controls; target execution belongs only on Ubicloud.

The pipeline seam uses synthetic byte files and one predetermined posterior.
It tests acquisition-free orchestration, not model inference or beat accuracy.
"""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import socket
import sys
from types import ModuleType,SimpleNamespace

import numpy as np
import pytest

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('independent_DBN_diagnostic',HERE/'diagnose_dbn.py')
D=importlib.util.module_from_spec(spec);spec.loader.exec_module(D)


def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,allow_nan=False),encoding='utf8')


def package(monkeypatch,name,**attributes):
    module=ModuleType(name);module.__path__=[]
    for key,value in attributes.items():setattr(module,key,value)
    monkeypatch.setitem(sys.modules,name,module)
    return module


def pipeline(tmp_path,monkeypatch,*,fault=None):
    import torch
    for key in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY'):monkeypatch.delenv(key,raising=False)
    artifact=tmp_path/'artifact';artifact.mkdir()
    pins=tmp_path/'pins.json';write(pins,dict(schema='playlist24-original-source-pins-v1',
        files=[dict(order=i,bytes=i+100,sha256=f'{i:064x}') for i in range(1,31)]))
    root=tmp_path/'diagnostic';clock=[10.];events=[];calls=[];models=[]
    raw=np.stack((np.linspace(-2,2,201,dtype=np.float32),np.linspace(1,-1,201,dtype=np.float32)))
    state=dict(clock=clock,events=events,calls=calls,models=models,raw=raw.copy(),cleanup=0,dep_calls=0)
    code=tmp_path/'code';code.mkdir()
    paths={name:code/(name+'.py') for name in ('audio','models','launch','normalize','batch_render')}
    for path in paths.values():path.write_bytes(b'# explicit software source seam\n')
    checkpoint=tmp_path/'checkpoint';checkpoint.mkdir();model=checkpoint/'final0.ckpt';model.write_bytes(b'synthetic never-deserialized checkpoint')
    manifest=dict(checkpoint_profile='final0',**D.identity(model));write(checkpoint/'manifest.json',manifest)
    def installed(*,profile):
        assert profile=='final0';models.append(profile);return model,copy.deepcopy(manifest)
    def restore(original,destination,**kwargs):
        assert original==artifact and kwargs==dict(order=12,expected_source_sha256=f'{12:064x}',expected_source_bytes=112)
        events.append('restore');destination.mkdir();p=destination/'LOCAL.json';write(p,{})
        return p,dict(provider_requests=0)
    def normalize(manifest_path,destination):
        events.append('normalize');destination.mkdir();files={}
        for role in ('source','vocals','bass','drums','guitar','piano','other'):
            p=destination/(role+'.wav');p.write_bytes(('synthetic-'+role).encode());files[role]=dict(path=str(p),**D.identity(p))
        if fault=='input_pre':files['drums']['sha256']='f'*64
        write(destination/'PRIVATE-COMMON-STEMS.json',dict(files=files))
        write(destination/'PRIVATE-RENDER-JOB.json',dict(inputs={r:dict(path=x['path'],sha256=x['sha256']) for r,x in files.items() if r in ('source','drums','other','vocals','bass')}))
        state['files']=files;return dict(common_frames=176400)
    def cleanup(path):
        state['cleanup']+=1;assert path==root
        if fault=='cleanup':raise RuntimeError('private-token-must-not-appear')
        return [dict(relative_path='synthetic disposable buffer',bytes=1,sha256='a'*64)]
    helpers={'launch':SimpleNamespace(__file__=str(paths['launch']),restore_saved_stems=restore),
        'normalize':SimpleNamespace(__file__=str(paths['normalize']),normalize=normalize),
        'batch_render':SimpleNamespace(__file__=str(paths['batch_render']),cleanup_owned_intermediates=cleanup)}
    monkeypatch.setattr(D,'local',lambda name:helpers[name])
    monkeypatch.setattr(D.time,'monotonic',lambda:clock[0])
    import shutil
    monkeypatch.setattr(shutil,'disk_usage',lambda path:SimpleNamespace(free=8*1024**3))
    deps=dict(pinned_code={'synthetic':'fixed'},madmom_infer_commit=D.DEPENDENCY_COMMIT,madmom_pretrained_weights_used=False)
    def dependencies():
        state['dep_calls']+=1
        return dict(deps,pinned_code={'synthetic':'changed'}) if fault=='dependency' and state['dep_calls']>1 else copy.deepcopy(deps)
    monkeypatch.setattr(D,'dependency_evidence',dependencies)
    package(monkeypatch,'djai')
    def native(path,*,expected_sha256):
        assert D.identity(path)['sha256']==expected_sha256
        return dict(source_timeline=dict(frames=176400,sample_rate_hz=48000 if fault=='native' else 44100,channels=2))
    def load_audio(path):
        events.append('load_audio');calls.append('load_audio')
        if fault=='deadline_before_inference':clock[0]+=600
        return dict(sha256=D.identity(path)['sha256']),{},np.zeros(88200,np.float32),[]
    audio=package(monkeypatch,'djai.audio',__file__=str(paths['audio']),load_audio=load_audio,ANALYSIS_RATE=22050,native_decoded_timeline=native)
    model_module=package(monkeypatch,'djai.models',__file__=str(paths['models']),installed_model=installed)
    sys.modules['djai'].audio=audio;sys.modules['djai'].models=model_module
    package(monkeypatch,'beat_this');package(monkeypatch,'beat_this.model')
    class Frames:
        def __init__(self,**kwargs):
            assert kwargs==dict(checkpoint_path=str(model.resolve()),device='cpu',float16=False)
            events.append('constructor')
        def __call__(self,signal,rate):
            assert rate==22050 and signal.ndim==1 and len(signal)==88200
            events.append('inference');calls.append('inference')
            return torch.from_numpy(raw[0].copy()),torch.from_numpy(raw[1].copy())
    package(monkeypatch,'beat_this.inference',Audio2Frames=Frames)
    class Minimal:
        def __init__(self,**kwargs):assert kwargs==dict(type='minimal',fps=50)
        def __call__(self,beat,downbeat):
            events.append('minimal');assert (root/'POSTERIOR.json').is_file()
            saved=np.load(root/'RAW-LOGITS.npy',allow_pickle=False)
            assert np.array_equal(saved,state['raw']) and np.array_equal(beat.numpy(),saved[0]) and np.array_equal(downbeat.numpy(),saved[1])
            if fault=='decoder_error':raise RuntimeError('https://private.invalid/?token=SECRET')
            return np.arange(0,4,.5),np.array([0.,2.])
    package(monkeypatch,'beat_this.model.postprocessor',Postprocessor=Minimal)
    package(monkeypatch,'madmom_infer');package(monkeypatch,'madmom_infer.features');package(monkeypatch,'madmom_infer.ml')
    hmm=package(monkeypatch,'madmom_infer.ml.hmm',_NUMBA_VITERBI_UNAVAILABLE=False,
        _NUMBA_VITERBI=SimpleNamespace(nopython_signatures=['software-signature']))
    sys.modules['madmom_infer.ml'].hmm=hmm
    class DBN:
        def __init__(self,**kwargs):
            assert kwargs==dict(beats_per_bar=[3,4],min_bpm=55.,max_bpm=215.,fps=50,
                transition_lambda=100,observation_lambda=16,threshold=.05,correct=True,num_threads=1,fast_viterbi=True)
            state['DBN_parameters']=kwargs
        def __call__(self,joint):
            events.append('dbn');assert (root/'MINIMAL-HYPOTHESIS.json').is_file()
            state['joint']=joint.copy();assert joint.shape==(201,2)
            if fault=='input_final':Path(state['files']['drums']['path']).write_bytes(b'changed drums')
            if fault=='checkpoint':model.write_bytes(b'changed checkpoint')
            if fault=='raw_file':(root/'RAW-LOGITS.npy').write_bytes(b'changed raw original')
            if fault=='source_code':paths['launch'].write_bytes(b'changed launch code')
            if fault=='deadline_after_dbn':clock[0]+=600
            output=np.column_stack((np.arange(.1,4,.5),np.tile([1,2,3,4],2)))
            if fault=='dbn_shape':output=output[:,:1]
            if fault=='dbn_position':output[0,1]=5
            if fault=='dbn_nonfinite':output[0,0]=np.nan
            return output
    package(monkeypatch,'madmom_infer.features.downbeats',DBNDownBeatTrackingProcessor=DBN)
    monkeypatch.setattr(D,'drum_attacks',lambda path,frames,rate:np.arange(0,4,.5))
    monkeypatch.setattr(torch,'set_num_threads',lambda n:state.update(torch_threads=n))
    return artifact,pins,root,state


def test_joint_posterior_matches_official_double_probability_geometry_without_mutation():
    raw=np.array([[0.,np.log(3.),1000.,-1000.],[0.,-np.log(3.),-1000.,1000.]],np.float32)
    before=raw.copy();joint=D.joint_activations(raw)
    probability=1/(1+np.exp(-np.clip(raw.astype(np.float64),-700,700)))
    probability=probability*(1-1e-5)+.5e-5
    expected=np.column_stack((np.maximum(probability[0]-probability[1],.5e-5),probability[1]))
    assert joint.dtype==np.float64 and joint.shape==(4,2)
    assert np.all(np.abs(joint-expected)<=2*np.finfo(np.float64).eps)
    assert np.array_equal(raw,before) and np.all(joint>0) and np.all(joint<1)
    for bad in (raw.astype(np.float64),raw.T,raw[:1],np.zeros((2,1),np.float32),np.zeros((2,30003),np.float32),np.full((2,4),np.nan,np.float32),np.full((2,4),np.inf,np.float32)):
        with pytest.raises(ValueError,match='diagnostic_raw_logits_invalid'):D.joint_activations(bad)


def test_hypotheses_keep_native_EOF_and_uncalibrated_regularized_labels_explicit():
    raw=np.zeros((2,201),np.float32);raw[:,25]=2.
    result=D.hypothesis('dbn',[-.1,.5,1.,4.,4.1],[.5,4.1],raw,frames=176400,rate=44100,attacks=np.array([.5]),positions=[1,2,3])
    assert result['beats_seconds']==[.5,1.,4.] and result['downbeats_seconds']==[.5]
    assert result['native_out_of_range_events_discarded']==[2,1]
    assert result['kind']=='meter_and_tempo_constrained_hypothesis' and result['meter_prior']==[3,4]
    assert result['regularity_is_not_independent_accuracy'] is True
    assert result['musical_acceptance'] is result['professional_qualified'] is result['renderer_grid_published'] is False
    assert result['beat_support']['probabilities_calibrated'] is result['beat_support']['musical_phase_or_accuracy_established'] is False
    for events in ([1.,.5],[.5,.5],[np.nan]):
        with pytest.raises(ValueError,match='diagnostic_decoded_events_invalid'):
            D.hypothesis('minimal',events,[],raw,frames=176400,rate=44100,attacks=np.array([]))
    with pytest.raises(ValueError,match='diagnostic_event_clock_invalid'):D.event_support([20.],raw,channel=0)


def test_offline_guard_denies_IPv4_IPv6_and_restores_original_socket_methods():
    before=(socket.socket.connect,socket.socket.connect_ex)
    with D.offline():
        for family,address in ((socket.AF_INET,('127.0.0.1',9)),(socket.AF_INET6,('::1',9))):
            with socket.socket(family,socket.SOCK_STREAM) as sock:
                for method in (sock.connect,sock.connect_ex):
                    with pytest.raises(ValueError,match='diagnostic_network_forbidden'):method(address)
    assert (socket.socket.connect,socket.socket.connect_ex)==before


def test_dependency_commit_and_each_installed_code_body_are_mandatory(tmp_path,monkeypatch):
    assert D.DEPENDENCY_COMMIT=='bffead9be61857fd44b2e0d3a2510d9d94c8f2d2' and len(D.CODE_PINS)==6
    pins={};paths={}
    for name in D.CODE_PINS:
        path=tmp_path/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(('owned source '+name).encode())
        pins[name]=(path.stat().st_size,D.identity(path)['sha256']);paths[name]=path
    package(monkeypatch,'beat_this',__file__=str(tmp_path/'beat_this/__init__.py'))
    package(monkeypatch,'madmom_infer',__file__=str(tmp_path/'madmom_infer/__init__.py'),__version__='0.3.0')
    direct=dict(url='https://github.com/openmirlab/madmom-infer.git',vcs_info=dict(vcs='git',commit_id=D.DEPENDENCY_COMMIT))
    monkeypatch.setattr(D,'CODE_PINS',pins)
    monkeypatch.setattr(D.importlib.metadata,'version',lambda name:'1.1.0' if name=='beat-this' else 'synthetic-version')
    monkeypatch.setattr(D.importlib.metadata,'distribution',lambda name:SimpleNamespace(read_text=lambda field:json.dumps(direct)))
    result=D.dependency_evidence();assert result['madmom_pretrained_weights_used'] is False
    assert result['madmom_infer_commit']==D.DEPENDENCY_COMMIT and len(result['pinned_code'])==6
    direct['vcs_info']['commit_id']='f'*40
    with pytest.raises(ValueError,match='diagnostic_dependency_commit_invalid'):D.dependency_evidence()
    direct['vcs_info']['commit_id']=D.DEPENDENCY_COMMIT
    next(iter(paths.values())).write_bytes(b'changed installed source')
    with pytest.raises(ValueError,match='diagnostic_dependency_source_invalid'):D.dependency_evidence()


def test_connected_diagnostic_uses_one_CPU_posterior_for_both_decoders_before_final_cleanup(tmp_path,monkeypatch):
    artifact,pins,root,state=pipeline(tmp_path,monkeypatch)
    result=D.diagnose_case(artifact,pins,root,order=12)
    assert result['status']=='paired_decoder_diagnostic_complete'
    assert state['calls']==['load_audio','inference'] and state['models']==['final0','final0']
    assert state['events']==['restore','normalize','load_audio','constructor','inference','minimal','dbn']
    assert state['cleanup']==1 and state['torch_threads']==4
    assert np.array_equal(np.load(root/'RAW-LOGITS.npy',allow_pickle=False),state['raw'])
    assert np.array_equal(state['joint'],D.joint_activations(state['raw']))
    posterior=json.loads((root/'POSTERIOR.json').read_bytes())
    assert posterior['saved_raw_logits_readback_exact'] is True and posterior['inference_calls']==1
    assert posterior['new_inference_not_prior_exact_posterior'] is True and posterior['fps']==50
    assert posterior['raw_float32_logits_sha256']==hashlib.sha256(state['raw'].astype('<f4').tobytes()).hexdigest()
    assert 'raw_float32_PCM_sha256' not in posterior
    assert result['inference_calls']==1 and result['model_downloads']==result['provider_requests']==result['audio_exports']==0
    assert result['renderer_grid_published'] is result['musical_acceptance'] is result['professional_qualified'] is False
    for name in ('MINIMAL-HYPOTHESIS.json','DBN-HYPOTHESIS.json'):
        report=json.loads((root/name).read_bytes());assert report['regularity_is_not_independent_accuracy'] is True
    assert result['hypotheses']['minimal']==D.identity(root/'MINIMAL-HYPOTHESIS.json')
    assert result['hypotheses']['dbn']==D.identity(root/'DBN-HYPOTHESIS.json')
    assert json.loads((root/'DBN-HYPOTHESIS.json').read_bytes())['parameters']==state['DBN_parameters']
    assert result['disagreement_identity']==D.identity(root/'DECODER-DISAGREEMENT.json')
    assert json.loads((root/'DECODER-DISAGREEMENT.json').read_bytes())['accuracy_or_musical_acceptance_established'] is False


def test_changed_input_checkpoint_raw_or_dependency_never_claims_complete(tmp_path,monkeypatch):
    for fault in ('input_pre','input_final','checkpoint','raw_file','source_code','dependency','native'):
        with monkeypatch.context() as patch:
            case=tmp_path/fault;case.mkdir();artifact,pins,root,state=pipeline(case,patch,fault=fault)
            result=D.diagnose_case(artifact,pins,root,order=12)
            assert result['status']=='paired_decoder_diagnostic_failed' and state['cleanup']==1
            assert result['private_exception_content_copied'] is False
            assert result['failed_phase']==('native_source' if fault in ('input_pre','native') else 'final_identities')
            if fault in ('input_pre','native'):assert 'inference' not in state['calls']


def test_one_shared600second_deadline_includes_prelude_and_decoding_then_cleanup(tmp_path,monkeypatch):
    for fault in ('deadline_before_inference','deadline_after_dbn'):
        with monkeypatch.context() as patch:
            case=tmp_path/fault;case.mkdir();artifact,pins,root,state=pipeline(case,patch,fault=fault)
            result=D.diagnose_case(artifact,pins,root,order=12)
            assert result['status']=='paired_decoder_diagnostic_failed' and result['failed_phase']=='shared_deadline'
            assert result['exception_type']=='DeadlineExceeded' and state['cleanup']==1
            assert result['elapsed_seconds']==600
            if fault=='deadline_before_inference':assert 'inference' not in state['calls']


def test_bad_DBN_output_or_decoder_error_retains_typed_failure_and_original_posterior(tmp_path,monkeypatch):
    for fault in ('dbn_shape','dbn_position','dbn_nonfinite','decoder_error','cleanup'):
        with monkeypatch.context() as patch:
            case=tmp_path/fault;case.mkdir();artifact,pins,root,state=pipeline(case,patch,fault=fault)
            result=D.diagnose_case(artifact,pins,root,order=12)
            assert result['status']=='paired_decoder_diagnostic_failed' and state['cleanup']==1
            assert (root/'POSTERIOR.json').is_file() and np.array_equal(np.load(root/'RAW-LOGITS.npy',allow_pickle=False),state['raw'])
            assert result['private_exception_content_copied'] is False
            assert 'private.invalid' not in json.dumps(result) and 'SECRET' not in json.dumps(result)
            assert 'private-token' not in json.dumps(result)
            if fault.startswith('dbn_'):assert result['failed_phase']=='dbn_decoding'
            if fault=='cleanup':assert result['failed_phase']=='cleanup'
