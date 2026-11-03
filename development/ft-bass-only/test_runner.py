"""Prospective Ubicloud source controls; fake model seams, no learned-quality proof."""
from contextlib import contextmanager, nullcontext
import copy
from fractions import Fraction
import gc
import hashlib
import importlib.util
import inspect
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import weakref

import numpy as np
import pytest

_spec = importlib.util.spec_from_file_location('_ft_bass_only_candidate_tested', Path(__file__).with_name('runner.py'))
B = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = B
_spec.loader.exec_module(B)


def _package(klass, tensor):
    return {'klass': klass, 'args': [], 'kwargs': copy.deepcopy(B.pin()['bass_constructor']['kwargs']),
            'state': {'weight': tensor}, 'training_args': {}, 'metrics': ()}


def _native(tmp_path, frames=31):
    R, I, C, T, H, F = B.helpers()
    value = np.stack((np.arange(frames, dtype=np.float32)/1000,
                      -np.arange(frames, dtype=np.float32)/2000), axis=1)
    saved, row = T._save_float(tmp_path/'original.wav', value)
    row['decoded_pcm_sha256'] = R.pcm_sha(saved)
    row['energy'] = float(np.sum(saved.astype(np.float64)**2))
    proof = R.hold(row)
    row['physical'] = list(proof[1])
    return R, I, C, T, H, F, saved, row, proof


def _raw_seams(monkeypatch, parts):
    R, I, C, T, H, F = parts[:6]
    monkeypatch.setattr(B, 'helpers', lambda: (R, I, C, T, H, F))
    # Only the learned/admission boundary is faked. The real raw publisher still
    # consumes its typed record/source fields; these are explicitly synthetic,
    # not claimed acquisition/model provenance.
    synthetic_state = {'record': {'schema': 'synthetic-software-no-weights-admission',
                                  'assets': {'bass': {'target': 'bass'}}},
                       'source': {'root': 'synthetic-no-upstream-checkout',
                                  'revision': 'software-model-seam', 'active_source': {}},
                       'proofs': []}
    monkeypatch.setattr(B, 'admit_assets', lambda a, r: copy.deepcopy(synthetic_state))
    monkeypatch.setattr(B, 'environment_unchanged', lambda *a: None)
    calls = []
    def forward(value, mean, scale, state, started, r, h):
        calls.append((len(value), started))
        return (value*np.float32(scale)+np.float32(mean)).astype(np.float32), {'selected_target': 'bass', 'selected_head_index': 1}
    monkeypatch.setattr(B, 'forward_bass', forward)
    return calls


def _admission(tmp_path, monkeypatch):
    R = B.helpers()[0]
    here = tmp_path/'metadata';here.mkdir()
    monkeypatch.setattr(B, 'HERE', here)
    path = tmp_path/'bass.th';path.write_bytes(b'controlled tensor-container bytes, not a model')
    raw = path.read_bytes(); sha = hashlib.sha256(raw).hexdigest()
    asset = {'filename': path.name, 'bytes': len(raw), 'sha256': sha,
             'md5': hashlib.md5(raw).hexdigest(), 'sha256_prefix': sha[:8],
             'url': 'https://dl.fbaipublicfiles.com/controlled-bass.th'}
    source = {'root': str(tmp_path/'official'), 'revision': B.UPSTREAM, 'active_source': {}}
    (here/'SOURCE.json').write_text(json.dumps({'bass_asset': asset, 'helper_files': {}}))
    monkeypatch.setattr(B, 'inventory', lambda: source)
    row = {**asset, 'path': str(path.resolve()), 'physical': R.physical(path),
           'target': 'bass', 'selected_head_index': 1, 'publisher_md5': asset['md5'],
           'publisher_sha256_prefix': sha[:8]}
    record = {'schema': 'owned-official-ft-bass-only-admission-v1', 'status': 'assets_admitted',
              'source': source, 'assets': {'bass': row}, 'source_pin_sha256': R.sha(here/'SOURCE.json'),
              'runner_sha256': R.sha(B.__file__), 'inference_performed': False,
              'commercial_weight_rights_established': False}
    admission = tmp_path/'admission.json'
    def write(value):
        admission.write_text(json.dumps(value));proof = R.hold({'path': str(admission), 'sha256': R.sha(admission)})
        return {'record': copy.deepcopy(value), 'proof': proof}
    return R, record, write, path


def _loader(monkeypatch, tmp_path, unknown=False):
    calls = []
    root = tmp_path/'official'
    class Tensor: pass
    class Model:
        def __init__(self, *args, **kwargs):
            calls.append(('construct', args, kwargs));self.samplerate=44100;self.audio_channels=2
            self.sources=list(B.STEMS);self.use_train_segment=True;self.segment=Fraction(39, 5)
        def load_state_dict(self, state, strict): calls.append(('state', strict, state))
        def float(self): calls.append(('float',));return self
        def cpu(self): calls.append(('cpu',));return self
        def eval(self): calls.append(('eval',));return self
    package = _package(Model, Tensor())
    @contextmanager
    def safe(values):
        calls.append(('safe_globals', values));yield
    def load(path, **kwargs):
        calls.append(('load', path, kwargs));return package
    torch = SimpleNamespace(Tensor=Tensor, set_num_threads=lambda n: calls.append(('threads', n)), load=load,
        serialization=SimpleNamespace(get_unsafe_globals_in_checkpoint=lambda p:
            ['unreviewed.ArbitraryClass'] if unknown else ['demucs.htdemucs.HTDemucs', 'fractions.Fraction'],
            safe_globals=safe))
    module=ModuleType('demucs.htdemucs');module.HTDemucs=Model
    monkeypatch.setitem(sys.modules, 'torch', torch)
    monkeypatch.setitem(sys.modules, 'demucs', ModuleType('demucs'))
    monkeypatch.setitem(sys.modules, 'demucs.htdemucs', module)
    original_getfile=inspect.getfile
    monkeypatch.setattr(B.inspect, 'getfile', lambda obj: str(root/'demucs/htdemucs.py') if obj is Model else original_getfile(obj))
    monkeypatch.setattr(B, 'environment_unchanged', lambda *a: None)
    state={'source': {'root': str(root)}, 'record': {'assets': {'bass': {'path': 'only-bass.th'}}}}
    return state, calls, package


def test_exact_six_key_tensor_schema_ignores_opaque_metrics_tuple():
    class Opaque:
        def __iter__(self): raise AssertionError('Do not inspect training metrics contents')
        def __repr__(self): raise AssertionError('Do not stringify training metrics contents')
    klass,tensor=object(),object();p=_package(klass,tensor);p['metrics']=(Opaque(),)
    args,kwargs,state=B.validate_package(p,klass,lambda v:v is tensor)
    assert args is p['args'] and kwargs is p['kwargs'] and state is p['state']


def test_five_key_other_class_extra_or_non_tensor_packages_refuse():
    klass,tensor=object(),object();base=_package(klass,tensor)
    bads=[]
    for key in ('metrics','training_args','state'):
        p=copy.copy(base);p.pop(key);bads.append(p)
    for field,value in [('metrics',[]),('klass',object()),('state',{'x':'not tensor'}),
                        ('state',{'__quantized':True}),('args',{}),('kwargs',{1:'bad'}),('training_args',None)]:
        p=copy.copy(base);p[field]=value;bads.append(p)
    p=copy.copy(base);p['unknown']='extra';bads.append(p)
    for p in bads:
        with pytest.raises(ValueError,match='Unsupported'):
            B.validate_package(p,klass,lambda v:v is tensor)


def test_exact_fraction_segment_and_metadata_preserve_original_frames():
    for value in (Fraction(39,5),7.8):
        assert B.segment_geometry(value)==(7.8,343980)
    for value in (Fraction(78000000000000001,10000000000000000),True,0,float('nan'),float('inf')):
        with pytest.raises(ValueError,match='segment'):
            B.segment_geometry(value)
    assert B.json_metadata(Fraction(39,5))=={'fraction_numerator':39,'fraction_denominator':5}
    with pytest.raises(ValueError,match='Unknown/nonfinite'):
        B.json_metadata(object())


def test_checkpoint_requires_size_md5_prefix_and_prior_observed_full_sha(tmp_path):
    p=tmp_path/'bytes.th';p.write_bytes(b'not a weight file, metadata control')
    body=p.read_bytes();sha=hashlib.sha256(body).hexdigest()
    expected={'bytes':len(body),'md5':hashlib.md5(body).hexdigest(),'sha256_prefix':sha[:8],'sha256':sha}
    assert B.verify_checkpoint(p,expected)==sha
    for field,value in [('bytes',len(body)+1),('md5','0'*32),('sha256_prefix','0'*8),('sha256',sha[:8]+'0'*56)]:
        with pytest.raises(ValueError,match='checkpoint'):
            B.verify_checkpoint(p,{**expected,field:value})


def test_actual_loader_uses_only_bass_safe_flags_exact_constructor_and_head_one(monkeypatch,tmp_path):
    state,calls,package=_loader(monkeypatch,tmp_path)
    model,recipe=B.load_bass(state,object())
    load=[r for r in calls if r[0]=='load'];assert load==[('load','only-bass.th',{'map_location':'cpu','weights_only':True,'mmap':True})]
    assert ('threads',2) in calls and ('float',) in calls and ('cpu',) in calls and ('eval',) in calls
    assert [r[1] for r in calls if r[0]=='state']==[True]
    assert recipe['selected_target']=='bass' and recipe['selected_head_index']==1 and recipe['segment_frames']==343980
    assert recipe['unused_metrics_consumed'] is False and recipe['admitted_package_key_names']==sorted(package)


def test_unsafe_globals_and_wrong_observed_constructor_refuse_without_fallback(monkeypatch,tmp_path):
    state,calls,package=_loader(monkeypatch,tmp_path,unknown=True)
    with pytest.raises(ValueError,match='Unsupported FT checkpoint globals'):
        B.load_bass(state,object())
    assert not any(r[0] in ('load','construct') for r in calls)
    state,calls,package=_loader(monkeypatch,tmp_path)
    package['kwargs']['sources']=['bass','drums','other','vocals']
    with pytest.raises(ValueError,match='constructor/config'):
        B.load_bass(state,object())
    assert not any(r[0]=='construct' for r in calls)


def test_one_bass_model_real_native_ola_variable_frames_and_release(monkeypatch):
    from djai import htdemucs_worker as H
    class Tensor:
        def __init__(self,value):self.value=value
        def __getitem__(self,index):return Tensor(self.value[index])
        def unsqueeze(self,axis):return Tensor(np.expand_dims(self.value,axis))
        def cpu(self):return self
        def numpy(self):return self.value
    monkeypatch.setitem(sys.modules,'torch',SimpleNamespace(from_numpy=Tensor,inference_mode=nullcontext))
    monkeypatch.setattr(B,'environment_unchanged',lambda *a:None)
    loaded=[];refs=[]
    class Model:
        def __call__(self,chunk):
            # Other heads are deliberately far from bass to expose head confusion.
            return Tensor(np.stack([np.full_like(chunk.value,n+1.) for n in range(4)],axis=1))
    def load(state,R):
        assert all(r() is None for r in refs)
        model=Model();refs.append(weakref.ref(model));loaded.append('bass')
        return model,{'segment_frames':8,'selected_target':'bass','selected_head_index':1}
    monkeypatch.setattr(B,'load_bass',load)
    started=B.time.monotonic()
    for frames in (23,39):
        value=np.zeros((frames,2),np.float32)
        output,recipe=B.forward_bass(value,-.5,2.,{},started,object(),H)
        assert output.shape==(frames,2) and output.dtype==np.float32
        assert np.allclose(output,3.5) and recipe['selected_target']=='bass'
        gc.collect();assert all(r() is None for r in refs)
    assert loaded==['bass','bass']


def test_forward_failure_releases_only_model_and_original_deadline_is_not_restarted(monkeypatch):
    from djai import htdemucs_worker as H
    refs=[]
    class Model:
        def __call__(self,chunk):raise RuntimeError('controlled model seam failure')
    def load(state,R):
        model=Model();refs.append(weakref.ref(model));return model,{'segment_frames':8}
    monkeypatch.setattr(B,'load_bass',load);monkeypatch.setattr(B,'environment_unchanged',lambda *a:None)
    monkeypatch.setitem(sys.modules,'torch',SimpleNamespace(inference_mode=nullcontext,
        from_numpy=lambda value:SimpleNamespace(unsqueeze=lambda axis:value)))
    with pytest.raises(RuntimeError,match='controlled model'):
        B.forward_bass(np.zeros((23,2),np.float32),0.,1.,{},B.time.monotonic(),object(),H)
    gc.collect();assert refs[0]() is None
    monkeypatch.setattr(B,'time',SimpleNamespace(monotonic=lambda:1000.))
    for start in (400.,399.):
        with pytest.raises(TimeoutError,match='original600s'):
            B.check_budget(start)
    for start in (True,float('nan'),1001.):
        with pytest.raises(ValueError,match='monotonic'):
            B.check_budget(start)


def test_raw_api_keeps_native_saved_input_and_accepts_no_gold(monkeypatch,tmp_path):
    # Exercise real bind/save/normalization/owner/terminal publication with fake forward only.
    parts=_native(tmp_path,31);calls=_raw_seams(monkeypatch,parts)
    R,I,C,T,H,F,original,row,proof=parts
    result=B.run_inference(original,input_record=row,input_proof=proof,admitted={},work_root=tmp_path/'run',started=B.time.monotonic())
    assert calls and len(calls)==1 and calls[0][0]==31
    assert result['bass'].shape==original.shape and result['bass'].dtype==np.float32
    assert result['provenance']['model_inference_calls']==B.CALLS
    assert result['provenance']['input']['decoded_pcm_sha256']==R.pcm_sha(original)
    assert result['raw_seal'].is_file() and result['provenance']['gold_sent_to_inference'] is False
    B.reprove_raw(result,R)
    with pytest.raises(TypeError,match='unexpected keyword'):
        B.run_inference(original,input_record=row,input_proof=proof,admitted={},work_root=tmp_path/'x',started=B.time.monotonic(),gold=original)
    result['bass'][0,0]+=np.float32(.1)
    with pytest.raises(ValueError,match='Raw sealed'):
        B.reprove_raw(result,R)


def test_forged_input_record_or_changed_owner_refuses_before_model(monkeypatch,tmp_path):
    parts=_native(tmp_path);calls=_raw_seams(monkeypatch,parts)
    R,I,C,T,H,F,original,row,proof=parts
    for field,value in [('frames',len(original)+1),('channels',1),('decoded_pcm_sha256','0'*64)]:
        with pytest.raises(ValueError,match='input|PCM'):
            B.run_inference(original,input_record={**row,field:value},input_proof=proof,admitted={},work_root=tmp_path/field,started=B.time.monotonic())
    Path(row['path']).write_bytes(b'changed physical source')
    with pytest.raises(ValueError,match='owner/content'):
        B.run_inference(original,input_record=row,input_proof=proof,admitted={},work_root=tmp_path/'changed',started=B.time.monotonic())
    assert calls==[]


def test_real_admission_accepts_only_exact_bass_role_and_original_single_asset(monkeypatch,tmp_path):
    R,record,write,path=_admission(tmp_path,monkeypatch)
    state=B.admit_assets(write(record),R)
    assert set(state['record']['assets'])=={'bass'}
    for field,value in [('target','drums'),('selected_head_index',True),('selected_head_index',0),('sha256','0'*64)]:
        bad=copy.deepcopy(record);bad['assets']['bass'][field]=value
        with pytest.raises(ValueError,match='bass asset'):
            B.admit_assets(write(bad),R)
    bad=copy.deepcopy(record);bad['assets']['drums']=bad['assets']['bass']
    with pytest.raises(ValueError,match='one-bass-asset'):
        B.admit_assets(write(bad),R)


def test_actual_asset_owner_mutation_and_admission_record_forgery_refuse(monkeypatch,tmp_path):
    R,record,write,path=_admission(tmp_path,monkeypatch)
    admission=write(record)
    admission['record']['assets']['bass']['target']='drums'
    with pytest.raises(ValueError,match='one-bass-asset'):
        B.admit_assets(admission,R)
    admission=write(record);path.write_bytes(b'X'+path.read_bytes()[1:])
    with pytest.raises(ValueError,match='owner/content'):
        B.admit_assets(admission,R)


def test_output_native_geometry_dtype_and_finiteness_refuse_truncation_or_fake_heads():
    good=np.zeros((31,2),np.float32)
    assert B.validate_output(good,31) is good
    bad=good.copy();bad[0,0]=np.inf
    for value in (good[:-1],good[:,0],good.astype(np.float64),bad,{'bass':good}):
        with pytest.raises(ValueError,match='native FLOAT32'):
            B.validate_output(value,31)


def test_original_bass_positive_and_zero_reference_rules_keep_limits_unfitted():
    criteria=B.pin()['original_criteria']
    metric={'reference_energy':1.,'error_energy':.1,'target_absent_energy':.01,
            'latency_or_gain_fitted':False,'snr_status':'finite','snr_db':10.}
    assert B.bass_assessment(metric,2.,criteria)['bass_engineering_screen_pass']
    for edit in ({'snr_db':9.999},{'target_absent_energy':.010001}):
        assert not B.bass_assessment({**metric,**edit},2.,criteria)['bass_engineering_screen_pass']
    zero={**metric,'reference_energy':0.,'snr_status':'zero_reference_energy','snr_db':None,'target_absent_energy':.02}
    result=B.bass_assessment(zero,2.,criteria)
    assert result['bass_engineering_screen_pass'] and result['full_five_group_screen_evaluated'] is False
    assert not B.bass_assessment({**zero,'target_absent_energy':.020001},2.,criteria)['bass_engineering_screen_pass']
    for edit in ({'latency_or_gain_fitted':True},{'reference_energy':-1.}):
        with pytest.raises(ValueError):B.bass_assessment({**metric,**edit},2.,criteria)
    with pytest.raises(ValueError,match='no SNR denominator'):
        B.bass_assessment({**zero,'snr_db':100.},2.,criteria)


def test_fixed_fixture_and_prior_v03_raw_pcm_all_metrics_must_reproduce():
    expected=B.pin()['fixed_cases']['V03'];identity=expected['fixture_identity'];baseline=expected['ft_baseline']
    frozen={'group_references':{'bass':copy.deepcopy(identity['bass_reference'])},
            'group_support':{'bass':copy.deepcopy(identity['bass_support'])},
            **{k:copy.deepcopy(identity[k]) for k in ['source_inventory_before','source_inventory_after','native_frame_mapping','group_source_membership','input_mix_energy']}}
    data={'input_record':copy.deepcopy(identity['input']),'freeze':frozen}
    assert B.fixture_identity(data,'V03')==identity
    bad=copy.deepcopy(data);bad['freeze']['native_frame_mapping']['BG']['gain']=.25
    with pytest.raises(ValueError,match='identity'):B.fixture_identity(bad,'V03')
    with pytest.raises(ValueError,match='fixed'):B.fixture_identity(data,'V04')
    inferred={'provenance':{'asset_admission':{'assets':{'bass':{'sha256':baseline['checkpoint_sha256']}}}},
              'output_record':{'decoded_pcm_sha256':baseline['output_pcm_sha256']}}
    assert B.baseline_reproduction('V03',data,inferred,baseline['metric'])['passed']
    inferred['output_record']['decoded_pcm_sha256']='0'*64
    assert not B.baseline_reproduction('V03',data,inferred,baseline['metric'])['passed']
    inferred['output_record']['decoded_pcm_sha256']=baseline['output_pcm_sha256']
    metric=copy.deepcopy(baseline['metric']);metric['snr_db']+=.000001
    assert not B.baseline_reproduction('V03',data,inferred,metric)['passed']


def test_terminal_stdout_failure_or_source_mutation_revokes_only_own_completion(monkeypatch,tmp_path):
    parts=_native(tmp_path);_raw_seams(monkeypatch,parts)
    R,I,C,T,H,F,original,row,proof=parts
    def broken(*a,**k):raise OSError('controlled closed stdout')
    monkeypatch.setattr(B,'print',broken,raising=False)
    work=tmp_path/'stdout'
    with pytest.raises(OSError,match='closed stdout'):
        B.run_inference(original,input_record=row,input_proof=proof,admitted={},work_root=work,started=B.time.monotonic())
    assert not (work/'ft-bass-raw/FT-BASS-RAW-SEALED.json').exists()
    assert (work/'ft-bass-raw/bass.wav').is_file() and Path(row['path']).is_file()
    def mutate(*a,**k):Path(row['path']).write_bytes(b'changed after terminal stdout')
    monkeypatch.setattr(B,'print',mutate)
    work=tmp_path/'mutation'
    with pytest.raises(ValueError,match='owner/content'):
        B.run_inference(original,input_record=row,input_proof=proof,admitted={},work_root=work,started=B.time.monotonic())
    assert not (work/'ft-bass-raw/FT-BASS-RAW-SEALED.json').exists()
    assert (work/'ft-bass-raw/bass.wav').is_file()


def _measure_harness(monkeypatch,tmp_path,score_mutation=None):
    parts=_native(tmp_path);_raw_seams(monkeypatch,parts)
    R,I,C,T,H,F,original,row,proof=parts
    source=copy.deepcopy(B.pin());calls=[];stored={}
    work=tmp_path/'measure'
    reference=np.zeros_like(original)
    support=[]
    def build(root,case,*,acquisition_path):
        saved,refrow=T._save_float(root/'bass-gold.wav',reference)
        refrow['decoded_pcm_sha256']=R.pcm_sha(saved)
        refrow['energy']=0.
        refproof=R.hold(refrow)
        frozen={'original':row,'group_references':{'bass':refrow},'group_support':{'bass':support},
                'source_inventory_before':{},'source_inventory_after':{},'native_frame_mapping':{},
                'group_source_membership':{'bass':[]},'input_mix_energy':float(np.sum(original.astype(np.float64)**2))}
        identity={'input':B.row_identity(row),'bass_reference':B.row_identity(refrow),'bass_support':[],
                  **{k:frozen[k] for k in ['source_inventory_before','source_inventory_after','native_frame_mapping','group_source_membership','input_mix_energy']}}
        source['fixed_cases']['V01']['fixture_identity']=identity
        freeze=root/'freeze.json';C.record(freeze,frozen)
        data={'original':original,'input_record':row,'input_proof':proof,
                'freeze':frozen,'freeze_path':freeze,'frozen_file_proofs':[proof,refproof],
                'group_references':{'bass':reference},'group_support':{'bass':[]}}
        stored['data']=data
        return data
    def score(gold,estimate,support,*,rate):
        assert (work/'ft-bass-raw/FT-BASS-RAW-SEALED.json').is_file()
        calls.append('gold_scored_after_raw_seal')
        if score_mutation is not None:
            score_mutation(gold,estimate)
        return T.measure_named(gold,estimate,support,rate=rate)
    fakeT=SimpleNamespace(_save_float=T._save_float,measure_named=score)
    fakeF=SimpleNamespace(build_fixture=build,energy=lambda a:float(np.sum(a.astype(np.float64)**2)))
    monkeypatch.setattr(B,'helpers',lambda:(R,I,C,fakeT,H,fakeF))
    monkeypatch.setattr(B,'pin',lambda:source)
    monkeypatch.setattr(B,'load_admission',lambda p:{})
    acquisition=tmp_path/'acq.json';acquisition.write_text(json.dumps({'assets':[],'rights_witnesses':[]}))
    return R,work,acquisition,calls,stored


def test_connected_measure_seals_raw_before_gold_and_keeps_original_zero_bass_rule(monkeypatch,tmp_path):
    R,work,acquisition,calls,stored=_measure_harness(monkeypatch,tmp_path)
    result=B.measure(work,'V01',acquisition,tmp_path/'fake-assets')
    assert calls==['gold_scored_after_raw_seal'] and result['metric']['snr_db'] is None
    assert result['baseline_reproduction']['required'] is False
    assert result['assessment']['full_five_group_screen_evaluated'] is False
    assert result['global_five_group_quality_claim'] is False and result['quality_acceptance_claimed'] is False
    assert result['model_inference_calls']==B.CALLS and (work/'FT-BASS-RESULT.json').is_file()


def test_connected_gold_memory_mutation_refuses_even_when_gold_file_owner_unchanged(monkeypatch,tmp_path):
    def mutate(gold,estimate):gold[0,0]=np.float32(.1)
    R,work,acquisition,calls,stored=_measure_harness(monkeypatch,tmp_path,mutate)
    with pytest.raises(ValueError,match='Scoring array PCM/energy'):
        B.measure(work,'V01',acquisition,tmp_path/'fake-assets')
    gold=stored['data']['freeze']['group_references']['bass']
    assert R.sha(gold['path'])==gold['sha256']
    assert (work/'ft-bass-raw/FT-BASS-RAW-SEALED.json').is_file()
    assert not (work/'FT-BASS-RESULT.json').exists()


def test_terminal_gold_or_raw_memory_mutation_revokes_measured_result(monkeypatch,tmp_path):
    for fault in ('gold','raw'):
        scope=tmp_path/fault;scope.mkdir()
        with monkeypatch.context() as patch:
            R,work,acquisition,calls,stored=_measure_harness(patch,scope)
            original_run=B.run_inference
            def capture(*a,**kw):
                result=original_run(*a,**kw);stored['inferred']=result;return result
            patch.setattr(B,'run_inference',capture)
            def terminal(text,**kw):
                if json.loads(text)['status']=='measured':
                    if fault=='gold':stored['data']['group_references']['bass'][0,0]=np.float32(.1)
                    else:stored['inferred']['bass'][0,0]+=np.float32(.1)
            patch.setattr(B,'print',terminal,raising=False)
            with pytest.raises(ValueError,match='Scoring array PCM/energy|Raw sealed'):
                B.measure(work,'V01',acquisition,scope/'fake-assets')
            assert not (work/'FT-BASS-RESULT.json').exists()
            assert (work/'ft-bass-raw/bass.wav').is_file()
