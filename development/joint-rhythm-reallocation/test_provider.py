"""Prospective controls only; no learned forward in these software tests."""
import copy
import hashlib
import importlib.util
import inspect
import json
from pathlib import Path
from types import SimpleNamespace
import struct
import zipfile

import numpy as np
import pytest

spec=importlib.util.spec_from_file_location('_coherent_five_under_test',Path(__file__).with_name('provider.py'))
D=importlib.util.module_from_spec(spec);spec.loader.exec_module(D)
SOURCE=D.pin()
spec=importlib.util.spec_from_file_location('_coherent_five_pure_original',D.ROOT/'development/five-head-reusable-candidate/provider.py')
M=importlib.util.module_from_spec(spec);spec.loader.exec_module(M)
spec=importlib.util.spec_from_file_location('_coherent_five_fixture_tests',D.ROOT/'development/coherent-cc0-preview-candidate/fixture.py')
F=importlib.util.module_from_spec(spec);spec.loader.exec_module(F)

def array(value=0):return np.full((8,2),value,np.float32)

def session():
    calls=[]
    def infer(value,**kwargs):
        calls.append((value.copy(),kwargs));return {n:array((i+1)/100) for i,n in enumerate(D.FIVE)}
    return SimpleNamespace(status='ready',model_name='drumsep-5stem',infer=infer,calls=calls)

def broad():return {n:array((i+1)/10) for i,n in enumerate(D.SW)}

def metrics():
    return {n:{'reference_energy':0. if n=='vocals' else 1.,'error_energy':0. if n=='vocals' else .01,'snr_status':'finite','snr_db':20.} for n in D.GROUPS}

def small_wav():
    pcm=array().tobytes();fmt=struct.pack('<HHIIHH',3,2,44100,352800,8,32)
    return b'RIFF'+struct.pack('<I',36+len(pcm))+b'WAVEfmt '+struct.pack('<I',16)+fmt+b'data'+struct.pack('<I',len(pcm))+pcm

def admission_at(tmp_path,monkeypatch):
    monkeypatch.setattr(D,'FRAMES',8);root=tmp_path/'extracted';root.mkdir();raw=small_wav();rows={};old={}
    for role,relative in SOURCE['raw_roles'].items():
        path=root/'raw'/relative;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
        rows[role]={'path':path.relative_to(root).as_posix(),'bytes':len(raw),'sha256':D.sha(path),**D.header(path)}
        old[role]={'sha256':D.sha(path),'decoded_pcm_sha256':rows[role]['data_sha256']}
    frozen={'original':old['constructed_input'],'group_references':{n:old['GT_'+n] for n in D.GROUPS}}
    sw={'output_records':{n:old['raw_SW_'+n] for n in D.SW}}
    values={'metadata/measurement/fixture/FIXTURE-FREEZE.json':frozen,'metadata/acquisition/ACQUISITION.json':{},'metadata/measurement/predictions/sw-six-raw/SW-SIX-RAW-SEALED.json':sw}
    def put(name,value):
        p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(value),encoding='utf8');return p
    for name,value in values.items():put(name,value)
    swpath=root/'metadata/measurement/predictions/sw-six-raw/SW-SIX-RAW-SEALED.json'
    joint=put('metadata/measurement/predictions/BOTH-RAW-PREDICTIONS-SEALED.json',{'sw6_raw_sha256':D.sha(swpath)})
    put('metadata/measurement/COHERENT-BASS-COMPARISON-RESULT.json',{'case':'ORION','status':'measured','original_fixture_observation':{},'joint_raw_seal_sha256':D.sha(joint),'sw6':sw,'ft':{'output':old['raw_FT_bass']}})
    metadata=[{'path':p.relative_to(root).as_posix(),'bytes':p.stat().st_size,'sha256':D.sha(p)} for p in root.rglob('*.json')]
    put('RAW13-RETURN-MANIFEST.json',{'schema':'fixed-public-CC0-comparison-raw13-return-v1','head':SOURCE['raw_parent'],'case':'ORION','audio_files':13,'unmodified_raw_FLOAT_files':True,'rows':rows,'metadata':metadata})
    archive=tmp_path/'original.zip'
    with zipfile.ZipFile(archive,'w') as z:
        for path in root.rglob('*'):
            if path.is_file():z.write(path,path.relative_to(root).as_posix())
    source=copy.deepcopy(SOURCE);source['actual_raw13']['ORION']={'bytes':archive.stat().st_size,'sha256':D.sha(archive)}
    monkeypatch.setattr(D,'source_open',lambda case:source)
    K=SimpleNamespace(fixture_observation=lambda *a:{},pin=lambda:{'observed_case_pins':{'ORION':{}}})
    return SimpleNamespace(root=root,archive=archive,K=K,source=source,rows=rows)

def connected(tmp_path,monkeypatch):
    monkeypatch.setattr(D,'FRAMES',8);root=tmp_path/'raw';root.mkdir();rows={};references={};source=copy.deepcopy(SOURCE);source['helpers']={};source['transplants']={'files':{}};monkeypatch.setattr(D,'pin',lambda:source);monkeypatch.setattr(D,'source_open',lambda case:source)
    for name in ('constructed_input',*('raw_SW_'+n for n in D.SW),*('GT_'+n for n in D.GROUPS)):
        value=array(.1 if name!='GT_vocals' else 0);_,r,_=F.save_float(root/(name+'.wav'),value);rows[name]={'path':name+'.wav','data_sha256':r['decoded_pcm_sha256']}
        if name.startswith('GT_'):references[name[3:]]=r
    mixture_energy=float(np.sum(array(.1).astype('float64')**2));data={'root':root,'rows':rows,'proofs':[F.hold(p) for p in root.glob('*.wav')],'archive':{'synthetic':True},'freeze':{'group_support':{n:([[0,8]] if n!='vocals' else []) for n in D.GROUPS},'group_references':references,'input_mix_energy':mixture_energy,'criteria':{'value':source['criteria']}}}
    C=SimpleNamespace(upstream_inventory=lambda:{'synthetic':True});events=[]
    def metric(ref,estimate,support,rate):
        events.append('metric');return {'reference_energy':float(np.sum(ref.astype('float64')**2)),'error_energy':float(np.sum((ref.astype('float64')-estimate.astype('float64'))**2)),'snr_status':'finite','snr_db':20.}
    T=SimpleNamespace(measure_named=metric);monkeypatch.setattr(D,'dependencies',lambda:(None,F,None,T,C,M));monkeypatch.setattr(D,'admit_raw',lambda *a:data)
    def forward(b,joint,asset,started,*args):
        events.append('forward');s=session();groups,heads=D.raw_groups(b,joint=joint,session=s,M=M,F=F);return (groups,heads),{'mdx_source':C.upstream_inventory()},[]
    monkeypatch.setattr(D,'forward',forward)
    return SimpleNamespace(root=root,data=data,T=T,events=events)

def test_unbound_actual_artifacts_refuse_before_forward(monkeypatch):
    source=copy.deepcopy(SOURCE);source['dispatchable']=False;source['actual_raw13']={k:None for k in SOURCE['cases']};source['actual_raw13_review']=None;monkeypatch.setattr(D,'pin',lambda:source)
    with pytest.raises(ValueError,match='not bound'):D.source_open('ORION')

def test_source_admission_requires_exact_official_artifact_fields(monkeypatch):
    s=copy.deepcopy(SOURCE);s['dispatchable']=True;s['actual_raw13_review']={'synthetic':True};s['actual_raw13']['ORION']={'id':1,'name':'wrong','bytes':1,'sha256':'a'*64,'head':SOURCE['raw_parent'],'run_id':SOURCE['raw_run_id'],'run_attempt':1};monkeypatch.setattr(D,'pin',lambda:s)
    with pytest.raises(ValueError,match='official raw'):D.source_open('ORION')

def test_raw_api_has_no_case_gold_score_or_provider_choice():
    assert list(inspect.signature(D.raw_groups).parameters)==['broad','joint','session','M','F']
    with pytest.raises(TypeError):D.raw_groups({},case='ORION')

def test_native_group_map_preserves_vocals_and_fixed_residual_bass():
    b=broad();g,h=D.raw_groups(b,joint=D.joint_input(b),session=session(),M=M,F=F)
    assert np.array_equal(g['vocals'],b['vocals']) and set(g)==set(D.GROUPS)
    assert np.array_equal(g['bass'],(D.joint_input(b).astype('float64')-sum(v.astype('float64') for v in h.values())).astype('float32'))
    assert not np.array_equal(g['bass'],b['bass'])
    assert np.array_equal(g['kick'],h['kick'])

def test_melodic_and_nonkick_are_fixed_float64_sums_once_float32():
    b=broad();g,h=D.raw_groups(b,joint=D.joint_input(b),session=session(),M=M,F=F)
    assert np.array_equal(g['melodic'],(b['other'].astype('float64')+b['guitar']+b['piano']).astype('float32'))
    assert np.array_equal(g['nonkick_percussion'],sum(h[n].astype('float64') for n in D.FIVE[1:]).astype('float32'))

def test_only_one_exact_ready_session_forward_receives_joint_copy():
    b=broad();s=session();D.raw_groups(b,joint=D.joint_input(b),session=s,M=M,F=F)
    assert len(s.calls)==1 and np.array_equal(s.calls[0][0],D.joint_input(b))
    assert s.calls[0][1]=={'sample_rate':44100,'batch_size':1,'overlap':4,'progress':False}

def test_wrong_head_set_or_nonfinite_broad_refuses():
    b=broad();b.pop('piano')
    with pytest.raises(ValueError):D.raw_groups(b,joint=D.joint_input(b),session=session(),M=M,F=F)
    b=broad();b['bass'][0,0]=np.nan
    with pytest.raises(ValueError):D.raw_groups(b,joint=D.joint_input(b),session=session(),M=M,F=F)

def test_reused_five_kernel_refuses_mutated_input_and_wrong_outputs():
    s=session()
    def bad(value,**kwargs):value[0,0]+=1;return {n:array() for n in D.FIVE}
    s.infer=bad
    with pytest.raises(ValueError,match='mutated'):D.raw_groups(broad(),joint=D.joint_input(broad()),session=s,M=M,F=F)
    s.infer=lambda *a,**k:{'kick':array()}
    with pytest.raises(ValueError,match='Exact named five'):D.raw_groups(broad(),joint=D.joint_input(broad()),session=s,M=M,F=F)

def test_reused_tensor_only_loader_predicate_has_no_pickle_fallback():
    token=object();assert M.tensor_state({'state_dict':{'w':token}},lambda v:v is token)=={'w':token}
    for value in ({}, {'w':'unsafe'}, ['unsafe']):
        with pytest.raises(ValueError):M.tensor_state(value,lambda v:v is token)

def test_reused_config_rejects_six_head_order():
    c=copy.deepcopy(M.source_pin()['five_config']);c['training']={'instruments':list(D.FIVE),'target_instrument':None};M.five_config(c)
    c['training']['instruments'].append('ride')
    with pytest.raises(ValueError):M.five_config(c)

def test_paths_refuse_absolute_parent_alias_and_symlink(tmp_path):
    for relative in ('../a','/a','a/../b','a//b','C:/a','a\\b','./a'):
        with pytest.raises(ValueError):D.local(tmp_path,relative)
    (tmp_path/'regular').write_bytes(b'x');(tmp_path/'alias').symlink_to(tmp_path/'regular')
    with pytest.raises(ValueError,match='Regular owned'):D.local(tmp_path,'alias')

def test_native_header_checks_float_format_frames_and_data_hash(tmp_path,monkeypatch):
    monkeypatch.setattr(D,'FRAMES',8);p=tmp_path/'native.wav';p.write_bytes(small_wav());assert D.header(p)['data_sha256']==hashlib.sha256(array().tobytes()).hexdigest()
    data=bytearray(p.read_bytes());data[20:22]=struct.pack('<H',1);p.write_bytes(data)
    with pytest.raises(ValueError,match='FLOAT32'):D.header(p)

def test_actual_archive_and_all13_local_roles_are_admitted_by_identity(tmp_path,monkeypatch):
    a=admission_at(tmp_path,monkeypatch);d=D.admit_raw(a.root,a.archive,'ORION',F,a.K,D.time.monotonic());assert len(d['rows'])==13

def test_changed_original_zip_is_refused_before_media_loading(tmp_path,monkeypatch):
    a=admission_at(tmp_path,monkeypatch);a.archive.write_bytes(a.archive.read_bytes()+b'x')
    with pytest.raises(ValueError,match='archive bytes'):D.admit_raw(a.root,a.archive,'ORION',F,a.K,D.time.monotonic())

def test_changed_extracted_raw_leaf_refuses_even_same_geometry(tmp_path,monkeypatch):
    a=admission_at(tmp_path,monkeypatch);p=a.root/a.rows['raw_SW_bass']['path'];raw=bytearray(p.read_bytes());raw[-1]^=1;p.write_bytes(raw)
    with pytest.raises(ValueError,match='original ZIP'):D.admit_raw(a.root,a.archive,'ORION',F,a.K,D.time.monotonic())

def test_original_thresholds_and_current_proxy_improvement_stay_applicable():
    m=metrics();c=SOURCE['criteria'];proxy={'error_energy':.02,'snr_status':'finite','snr_db':17.,'estimate_is_isolated_kick':False};a=D.screen(m,proxy,100,c)
    assert len(a['checks'])==6 and all(a['checks'].values())
    assert D.screen(m,{**proxy,'error_energy':.01,'snr_db':20.},100,c)['checks']['kick_improvement_vs_current_SW_drums'] is False
    m['kick'].update(error_energy=0.,snr_status='exact_zero_error',snr_db=None)
    assert D.screen(m,{**proxy,'error_energy':0.,'snr_status':'exact_zero_error','snr_db':None},100,c)['checks']['kick_improvement_vs_current_SW_drums'] is False

def test_zero_reference_never_becomes_positive_snr_or_vacuous_pass():
    m=metrics();m['bass']['reference_energy']=0;m['bass']['error_energy']=2
    a=D.screen(m,{'error_energy':.02,'snr_status':'finite','snr_db':17.,'estimate_is_isolated_kick':False},100,SOURCE['criteria']);assert 'bass_snr' not in a['checks'] and a['checks']['combined_zero_targets'] is False
    assert a['full_original_screen_evaluated'] is False and a['off_support_vacuous_not_passed'] is True

def test_threshold_override_and_zero_mixture_denominator_refuse():
    c=copy.deepcopy(SOURCE['criteria']);c['positive_group_raw_snr_db_min']=9
    with pytest.raises(ValueError):D.screen(metrics(),{'error_energy':1},100,c)
    with pytest.raises(ValueError):D.screen(metrics(),{'error_energy':1},0,SOURCE['criteria'])

def test_all_five_seal_exists_before_any_gold_numerical_load(tmp_path,monkeypatch):
    s=connected(tmp_path,monkeypatch);work=tmp_path/'result';real=D.load;gold=[]
    def load(row,root,F):
        if row['path'].startswith('GT_'):
            assert (work/'JOINT-FIVE-GROUPS-BEFORE-GOLD.json').is_file();gold.append(row['path'])
        return real(row,root,F)
    monkeypatch.setattr(D,'load',load);r=D.measure(s.root,tmp_path/'unused.zip','ORION',tmp_path/'assets',work)
    assert len(gold)==5 and len(s.events)==8 and r['raw_model_calls']=={'new_five_mdx':1,'SW6':0,'FT':0,'old_six':0}
    assert len(list(work.glob('*.wav')))==11
    assert r['bass_construction']=='fixed_joint_minus_sum_five_drums'
    assert r['mdx_input_pcm_sha256']==D.header(work/'joint-rhythm-input.wav')['data_sha256']
    assert 'raw_SW_bass_baseline_metric' in r and r['full_five_group_professional_qualified'] is False

def test_gold_memory_mutation_during_first_metric_prevents_completion(tmp_path,monkeypatch):
    s=connected(tmp_path,monkeypatch);real=s.T.measure_named
    def metric(ref,*args,**kwargs):
        result=real(ref,*args,**kwargs);ref[0,0]+=1;return result
    s.T.measure_named=metric;work=tmp_path/'result'
    with pytest.raises(ValueError,match='Gold memory'):D.measure(s.root,tmp_path/'unused.zip','ORION',tmp_path/'assets',work)
    assert (work/'JOINT-FIVE-GROUPS-BEFORE-GOLD.json').exists() and not (work/'JOINT-RHYTHM-REALLOCATION-RESULT.json').exists()

def test_terminal_stdout_failure_revokes_only_measured_completion(tmp_path,monkeypatch):
    s=connected(tmp_path,monkeypatch);real=print;work=tmp_path/'result'
    def output(*args,**kwargs):
        if 'JOINT-RHYTHM-REALLOCATION-RESULT.json' in str(args):raise BrokenPipeError('controlled software failure')
        return real(*args,**kwargs)
    monkeypatch.setattr('builtins.print',output)
    with pytest.raises(BrokenPipeError):D.measure(s.root,tmp_path/'unused.zip','ORION',tmp_path/'assets',work)
    assert (work/'JOINT-FIVE-GROUPS-BEFORE-GOLD.json').exists() and not (work/'JOINT-RHYTHM-REALLOCATION-RESULT.json').exists()

def test_shared600_budget_rejects_future_boolean_and_expired(monkeypatch):
    monkeypatch.setattr(D,'time',SimpleNamespace(monotonic=lambda:1000.));D.budget(401.)
    for value in (True,float('nan'),1001.):
        with pytest.raises(ValueError):D.budget(value)
    with pytest.raises(TimeoutError):D.budget(400.)


def test_joint_rounding_uses_float64_sum_once_and_preserves_all_six_inputs():
    b=broad();b['bass'][0,0]=np.float32(1e-5);b['drums'][0,0]=np.float32(-1e-5)
    before={n:F.pcm_sha(v) for n,v in b.items()};j=D.joint_input(b);s=session()
    D.raw_groups(b,joint=j,session=s,M=M,F=F)
    assert np.array_equal(j,(b['bass'].astype('float64')+b['drums'].astype('float64')).astype('float32'))
    assert before=={n:F.pcm_sha(v) for n,v in b.items()}
    wrong=j.copy();wrong[0,0]=np.float32(1)
    with pytest.raises(ValueError,match='Exact fixed joint'):D.raw_groups(b,joint=wrong,session=s,M=M,F=F)


def test_exact_joint_reconstruction_does_not_make_residual_clean_bass():
    b={n:array() for n in D.SW};b['bass']=array(.25);b['drums']=array(.25)
    s=session();s.infer=lambda value,**kwargs:{n:(array(.5) if n=='kick' else array()) for n in D.FIVE}
    g,h=D.raw_groups(b,joint=D.joint_input(b),session=s,M=M,F=F)
    assert np.array_equal(g['bass']+g['kick']+g['nonkick_percussion'],D.joint_input(b))
    assert np.count_nonzero(g['bass'])==0 and np.count_nonzero(b['bass'])>0
    m=metrics();m['bass'].update(snr_status='finite',snr_db=0.,error_energy=1.)
    assert D.screen(m,{'snr_status':'finite','snr_db':17.,'estimate_is_isolated_kick':False},100,SOURCE['criteria'])['applicable_screen_passed'] is False


def test_code_parent_never_replaces_exact_original_raw_producer(monkeypatch):
    assert SOURCE['parent']=='0e00f66bbe4535a97b37802ef5295d48ffaf69f3'
    assert SOURCE['raw_parent']=='e3ad740899c5987492bc5fea11d72851dbda5a17'
    assert D.source_open('ORION')['actual_raw13']['ORION']['head']==SOURCE['raw_parent']
    s=copy.deepcopy(SOURCE);s['actual_raw13']['ORION']['head']=SOURCE['parent'];monkeypatch.setattr(D,'pin',lambda:s)
    with pytest.raises(ValueError,match='official raw'):D.source_open('ORION')
