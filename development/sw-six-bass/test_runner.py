"""Prospective software seams only; execute on Ubicloud, not learned quality."""
import copy
import gc
import importlib.util
import json
from pathlib import Path
import sys
from types import ModuleType,SimpleNamespace
import weakref
import zipfile

import numpy as np
import pytest

spec=importlib.util.spec_from_file_location('_sw6_candidate_under_test',Path(__file__).with_name('runner.py'))
D=importlib.util.module_from_spec(spec);spec.loader.exec_module(D)


def _doc():
    return {'audio':{'sample_rate':44100,'num_channels':2,'chunk_size':588800},
        'model':{'dim':256,'depth':12,'num_stems':6,'stereo':True,'flash_attn':True},
        'training':{'instruments':list(D.HEADS),'target_instrument':None,'use_amp':True},
        'inference':{'batch_size':1,'num_overlap':2,'normalize':False}}


def test_only_amp_is_changed_in_exact_cpu_recipe_and_original_unchanged(tmp_path):
    path=tmp_path/'config.yaml';original=_doc();path.write_text(json.dumps(original))
    parsed,cpu=D.parse_config(path)
    assert parsed==original and cpu['training']['use_amp'] is False
    cpu['training']['use_amp']=True
    assert cpu==parsed and parsed['inference']['normalize'] is False


def test_wrong_head_order_chunk_overlap_normalization_or_channel_refuses(tmp_path):
    cases=[('audio','chunk_size',485100),('audio','sample_rate',48000),('audio','num_channels',1),
        ('model','num_stems',4),('model','dim',384),('model','depth',8),
        ('inference','normalize',True),('inference','num_overlap',4),('inference','batch_size',2),
        ('training','instruments',list(reversed(D.HEADS))),('inference','batch_size',True)]
    path=tmp_path/'config.yaml'
    for section,key,value in cases:
        doc=_doc();doc[section][key]=value;path.write_text(json.dumps(doc))
        with pytest.raises(ValueError,match='recipe differs'):D.parse_config(path)


def test_safe_tuple_yaml_supported_but_arbitrary_python_constructor_refused(tmp_path):
    import yaml
    path=tmp_path/'config.yaml'
    path.write_text(yaml.safe_dump(_doc())+'owned_tuple: !!python/tuple [1,2]\n')
    original,cpu=D.parse_config(path)
    assert original['model']['num_stems']==6 and original['owned_tuple']==(1,2)
    path.write_text('!!python/object/apply:builtins.eval ["1+1"]\n')
    with pytest.raises(yaml.constructor.ConstructorError):D.parse_config(path)


def test_all_six_ordered_native_outputs_are_private_copies_without_gain():
    value=np.arange(58,dtype=np.float32).reshape(2,29)/100
    source={n:value.copy()*(i+1) for i,n in enumerate(D.HEADS)}
    result=D.validate_outputs(source,29)
    assert tuple(result)==D.HEADS
    for n in D.HEADS:
        assert np.array_equal(result[n],source[n].T) and result[n].dtype==np.float32
        assert not np.shares_memory(result[n],source[n])


def test_missing_extra_reordered_nonfinite_truncated_or_float64_heads_refuse():
    good={n:np.zeros((2,29),np.float32) for n in D.HEADS}
    mutations=[{n:a for n,a in good.items() if n!='piano'},dict(good,extra=good['bass']),
               dict(reversed(list(good.items()))),dict(good,bass=np.zeros((2,28),np.float32)),
               dict(good,bass=np.zeros((2,29),np.float64)),dict(good,piano=np.full((2,29),np.nan,np.float32))]
    for value in mutations:
        with pytest.raises(ValueError):D.validate_outputs(value,29)


class _Tensor:
    def __init__(self,value):self.value=np.asarray(value);self.shape=self.value.shape;self.dtype=self.value.dtype


def _torch():return SimpleNamespace(Tensor=_Tensor,isfinite=lambda v:np.isfinite(v.value))


def test_safe_state_accepts_only_complete_matching_finite_tensor_namespace():
    model=SimpleNamespace(state_dict=lambda:{'a':_Tensor(np.ones((2,),np.float32))})
    valid={'a':_Tensor(np.ones((2,),np.float32))};torch=_torch()
    assert D.validate_state(valid,model,torch) is valid
    assert D.validate_state({'state_dict':valid},model,torch) is valid
    assert D.validate_state({'model_state_dict':valid},model,torch) is valid
    invalid=[{},dict(valid,extra=valid['a']),{'a':np.ones(2,np.float32)},
        {'a':_Tensor(np.ones(3,np.float32))},{'a':_Tensor(np.ones(2,np.float64))},
        {'a':_Tensor(np.full(2,np.inf,np.float32))},{'unknown_wrapper':valid}]
    for values in invalid:
        with pytest.raises(ValueError):D.validate_state(values,model,torch)


def _loader(monkeypatch,tmp_path,broken=False):
    calls=[];refs=[];root=tmp_path/'author';root.mkdir()
    class Model:
        def __init__(self,*,dim):
            calls.append(('constructor',dim));refs.append(weakref.ref(self))
        def float(self):return self
        def cpu(self):return self
        def eval(self):return self
        def state_dict(self):return {'a':_Tensor(np.ones(2,np.float32))}
        def load_state_dict(self,values,**kw):calls.append(('strict_load',kw))
        def parameters(self):
            return [SimpleNamespace(device=SimpleNamespace(type='cpu'),dtype=np.dtype('float32'),numel=lambda:2)]
    def demix(*a,**kw):pass
    torch=ModuleType('torch');torch.Tensor=_Tensor;torch.isfinite=lambda v:np.isfinite(v.value)
    torch.float32=np.dtype('float32');torch.__version__='synthetic-no-learned-model'
    torch.set_num_threads=lambda n:calls.append(('threads',n));torch.device=lambda n:n;torch.inference_mode=lambda:None
    def load(path,**kw):
        calls.append(('torch_load',kw))
        if broken:raise ValueError('controlled safe-loader refusal')
        return {'a':_Tensor(np.ones(2,np.float32))}
    torch.load=load
    m=ModuleType('models.bs_roformer');m.BSRoformer=Model
    u=ModuleType('utils.model_utils');u.demix=demix
    c=ModuleType('ml_collections');c.ConfigDict=lambda x:x
    for name,module in [('torch',torch),('models.bs_roformer',m),('utils.model_utils',u),('ml_collections',c)]:
        monkeypatch.setitem(sys.modules,name,module)
    monkeypatch.setattr(D.inspect,'getfile',lambda obj:str(root/('models/bs_roformer/bs_roformer.py' if obj is Model else 'utils/model_utils.py')))
    state={'source':{'root':str(root)},'cpu_document':{'model':{'dim':256}},
        'record':{'assets':{'checkpoint':{'path':str(tmp_path/'safe.ckpt')}}}}
    return state,calls,refs


def test_actual_loader_requests_weights_only_mmap_strict_cpu_fp32(monkeypatch,tmp_path):
    state,calls,refs=_loader(monkeypatch,tmp_path)
    model,demix,doc,device,mode,metadata=D.load_model(state)
    assert ('torch_load',{'map_location':'cpu','weights_only':True,'mmap':True}) in calls
    assert ('strict_load',{'strict':True,'assign':True}) in calls and ('threads',2) in calls
    assert device=='cpu' and metadata['CPU_FP32_all_parameters'] is True
    del model;gc.collect();assert refs[0]() is None


def test_safe_loader_refusal_has_no_fallback_and_releases_model(monkeypatch,tmp_path):
    state,calls,refs=_loader(monkeypatch,tmp_path,broken=True)
    with pytest.raises(ValueError,match='safe-loader refusal'):D.load_model(state)
    gc.collect();assert refs[0]() is None
    assert len([x for x in calls if x[0]=='torch_load'])==1


def test_forward_uses_original_stereo_pcm_and_releases_model_on_kernel_refusal(monkeypatch):
    from contextlib import nullcontext
    refs=[];observed=[]
    class Model:pass
    def load(state):
        model=Model();refs.append(weakref.ref(model))
        def demix(doc,m,value,device,kind,**kw):
            observed.append(value.copy());assert kind=='bs_roformer' and kw=={'pbar':False}
            raise ValueError('controlled author-kernel refusal')
        return model,demix,{},'cpu',nullcontext,{}
    monkeypatch.setattr(D,'load_model',load)
    value=np.arange(58,dtype=np.float32).reshape(29,2)/100
    with pytest.raises(ValueError,match='author-kernel refusal'):D.forward(value,{},D.time.monotonic())
    gc.collect();assert refs[0]() is None and np.array_equal(observed[0],value.T)


def test_original_monotonic_budget_cannot_restart_or_extend(monkeypatch):
    monkeypatch.setattr(D.time,'monotonic',lambda:1000.)
    for start in (None,float('nan'),float('inf'),1001.):
        with pytest.raises(ValueError):D.budget(start)
    with pytest.raises(TimeoutError,match='whole measurement'):D.budget(100.)
    D.budget(101.)


def _admission(monkeypatch,tmp_path):
    R,I,C,T,F,P=D.helpers();source={'root':'synthetic-no-checkout','revision':'synthetic','active_source':{}}
    monkeypatch.setattr(D,'inventory',lambda r:copy.deepcopy(source))
    declared=copy.deepcopy(D.pin());asset=tmp_path/'assets';asset.mkdir()
    cfg=asset/'fixed.yaml';cfg.write_text(json.dumps(_doc()))
    ckpt=asset/'fixed.ckpt'
    with zipfile.ZipFile(ckpt,'x') as z:z.writestr('synthetic-not-tensor-weights',b'no model')
    rows={}
    for role,path in [('config',cfg),('checkpoint',ckpt)]:
        expected={'filename':path.name,'bytes':path.stat().st_size,'sha256':D.sha(path),
            'url':'https://example.invalid/synthetic-only/'+path.name,'expected_digest_origin':'synthetic control only'}
        declared['assets'][role]=expected
        row={k:expected[k] for k in ('bytes','sha256','url','expected_digest_origin')}
        row.update(path=str(path.resolve()),physical=R.physical(path),registry_digest_available=True);rows[role]=row
    monkeypatch.setattr(D,'pin',lambda:declared)
    value={'schema':'fixed-sw6-owned-assets-before-load-v1','status':'assets_admitted',
        'source':source,'assets':rows,'source_pin_sha256':D.sha(D.HERE/'SOURCE.json'),
        'runner_sha256':D.sha(Path(D.__file__)),'model_inference_performed':False,
        'weight_license':'unknown','commercial_weight_rights_established':False}
    C.record(asset/D.ADMISSION,value)
    return R,I,C,T,F,P,source,declared,asset,value


def test_actual_admission_rejects_asset_content_and_mutated_original_record(monkeypatch,tmp_path):
    R,I,C,T,F,P,source,declared,asset,value=_admission(monkeypatch,tmp_path)
    assert D.admit(asset,R)['original_document']['inference']['normalize'] is False
    value['weight_license']='invented-cleared';(asset/D.ADMISSION).write_text(json.dumps(value),encoding='utf8')
    with pytest.raises(ValueError,match='admission differs'):D.admit(asset,R)
    value['weight_license']='unknown';(asset/D.ADMISSION).write_text(json.dumps(value),encoding='utf8')
    Path(value['assets']['checkpoint']['path']).write_bytes(b'changed original owned asset')
    with pytest.raises(ValueError):D.admit(asset,R)


def _connected(monkeypatch,tmp_path,score_mutation=None):
    R,I,C,T,F,P,source,declared,asset,admission=_admission(monkeypatch,tmp_path)
    frames=31;original=np.arange(frames*2,dtype=np.float32).reshape(frames,2)/1000
    original,row=T._save_float(tmp_path/'input.wav',original);row['decoded_pcm_sha256']=R.pcm_sha(original)
    row['energy']=F.energy(original);owner=R.hold(row)
    stored={};trace=[];work=tmp_path/'measure'
    def build(root,case,*,acquisition_path):
        reference=np.zeros_like(original);reference,refrow=T._save_float(root/'gold.wav',reference)
        refrow['decoded_pcm_sha256']=R.pcm_sha(reference);refrow['energy']=0.
        frozen={'original':row,'group_references':{'bass':refrow},'group_support':{'bass':[]},
            'source_inventory_before':{},'source_inventory_after':{},'native_frame_mapping':{},
            'group_source_membership':{'bass':[]},'input_mix_energy':F.energy(original)}
        freeze=root/'FIXTURE-FREEZE.json';C.record(freeze,frozen)
        data={'original':original,'input_record':row,'input_proof':owner,'freeze':frozen,
            'freeze_path':freeze,'frozen_file_proofs':[owner,R.hold(refrow)],
            'group_references':{'bass':reference},'group_support':{'bass':[]}}
        declared['fixed_fixture_identity']['V01']=D.fixture_identity(data);stored['data']=data;return data
    def forward(value,state,started):
        trace.append('one_synthetic_model_forward');out={name:value.copy() for name in D.HEADS}
        stored['outputs']=out;return out,{'synthetic_forward_no_learned_weights':True}
    def score(gold,estimate,support,*,rate):
        path=work/'sw-six-raw/SW-SIX-RAW-SEALED.json';assert path.is_file()
        raw=json.loads(path.read_bytes());assert list(raw['output_records'])==sorted(D.HEADS) or set(raw['output_records'])==set(D.HEADS)
        for n,r in raw['output_records'].items():
            assert D.sha(r['path'])==r['sha256'] and r['decoded_pcm_sha256']==raw['pre_save_returned_FLOAT32_pcm_sha256'][n]
        trace.append('gold_only_after_all_six_saved_and_sealed')
        if score_mutation is not None:score_mutation(gold,estimate)
        return T.measure_named(gold,estimate,support,rate=rate)
    fakeF=SimpleNamespace(build_fixture=build,energy=F.energy)
    fakeT=SimpleNamespace(_save_float=T._save_float,measure_named=score)
    monkeypatch.setattr(D,'helpers',lambda:(R,I,C,fakeT,fakeF,P))
    monkeypatch.setattr(D,'forward',forward)
    acq=tmp_path/'acquisition.json';C.record(acq,{'assets':[],'rights_witnesses':[]})
    return R,work,asset,acq,stored,trace


def test_connected_all_six_sealed_before_bass_scoring_original_zero_rule_retained(monkeypatch,tmp_path):
    R,work,asset,acq,stored,trace=_connected(monkeypatch,tmp_path)
    result=D.measure(work,'V01',acq,asset)
    assert trace==['one_synthetic_model_forward','gold_only_after_all_six_saved_and_sealed']
    assert result['assessment']['bass_engineering_screen_pass'] is False
    assert set(result['output_records'])==set(D.HEADS) and result['metric']['snr_db'] is None
    assert result['quality_acceptance_claimed'] is False and result['prior_FT_PCM_or_metric_reproduction_claimed'] is False


def test_changed_original_fixture_support_refuses_before_any_model(monkeypatch,tmp_path):
    R,work,asset,acq,stored,trace=_connected(monkeypatch,tmp_path)
    F=D.helpers()[4];original_build=F.build_fixture
    def changed(*a,**kw):
        data=original_build(*a,**kw);data['freeze']['group_support']['bass']=[(0,1)];return data
    F.build_fixture=changed
    with pytest.raises(ValueError,match='source/recipe/gold/support differs'):D.measure(work,'V01',acq,asset)
    assert trace==[] and not (work/'SW-SIX-BASS-RESULT.json').exists()


def test_nonbass_head_memory_mutation_revokes_raw_seal_and_prevents_scoring(monkeypatch,tmp_path):
    R,work,asset,acq,stored,trace=_connected(monkeypatch,tmp_path)
    def terminal(text,**kw):
        if json.loads(text)['status']=='raw_sealed':stored['outputs']['piano'][0,0]+=np.float32(.8)
    monkeypatch.setattr(D,'print',terminal,raising=False)
    with pytest.raises(ValueError,match='six-head memory changed'):D.measure(work,'V01',acq,asset)
    assert not (work/'sw-six-raw/SW-SIX-RAW-SEALED.json').exists()
    assert trace==['one_synthetic_model_forward'] and not (work/'SW-SIX-BASS-RESULT.json').exists()


def test_gold_memory_mutation_keeps_raw_but_refuses_measured_completion(monkeypatch,tmp_path):
    def mutation(gold,estimate):gold[0,0]=np.float32(.8)
    R,work,asset,acq,stored,trace=_connected(monkeypatch,tmp_path,score_mutation=mutation)
    with pytest.raises(ValueError,match='Scoring array PCM/energy'):D.measure(work,'V01',acq,asset)
    assert (work/'sw-six-raw/SW-SIX-RAW-SEALED.json').is_file()
    assert not (work/'SW-SIX-BASS-RESULT.json').exists()


def test_postpublication_source_owner_mutation_revokes_only_own_completion(monkeypatch,tmp_path):
    R,work,asset,acq,stored,trace=_connected(monkeypatch,tmp_path)
    def terminal(text,**kw):
        if json.loads(text)['status']=='measured':acq.write_bytes(b'changed held source metadata')
    monkeypatch.setattr(D,'print',terminal,raising=False)
    with pytest.raises(ValueError):D.measure(work,'V01',acq,asset)
    assert not (work/'SW-SIX-BASS-RESULT.json').exists()
    assert (work/'sw-six-raw/bass.wav').is_file()
