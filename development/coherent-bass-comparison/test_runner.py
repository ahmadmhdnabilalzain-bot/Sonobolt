"""Prospective control-flow/ownership tests; learned models and subprocess are seams."""
import copy
import hashlib
import importlib.util
import inspect
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

spec=importlib.util.spec_from_file_location('_coherent_bass_tested',Path(__file__).with_name('runner.py'))
D=importlib.util.module_from_spec(spec);spec.loader.exec_module(D)
REAL_ROOT=D.ROOT
spec=importlib.util.spec_from_file_location('_coherent_fixture_test_helpers',REAL_ROOT/'development/coherent-cc0-preview-candidate/fixture.py')
F=importlib.util.module_from_spec(spec);spec.loader.exec_module(F)

def owners():
    return SimpleNamespace(pcm_sha=F.pcm_sha,physical=F.physical,reprove=F.reprove,hold=lambda row:F.hold(row['path']))

def data_at(folder):
    folder.mkdir(parents=True);original,row,proof=F.save_float(folder/'input.wav',np.full((8,2),.25,np.float32))
    groups={};records={};proofs=[proof]
    for name in ('vocals','bass','kick','melodic','nonkick_percussion'):
        groups[name],records[name],owner=F.save_float(folder/(name+'.wav'),np.full((8,2),.1 if name=='bass' else 0,np.float32));proofs.append(owner)
    frozen={'case':'ORION','sources_json_sha256':'f'*64,'full_native_decoded_sources':{},'native_slice':{'source_start_frame':0,'source_end_frame':8},'gains':{},'original':row,'group_references':records,'group_support':{name:([[0,8]] if name!='vocals' else []) for name in records},'input_mix_energy':row['energy'],'roundoff':{}}
    freeze=folder/'FIXTURE-FREEZE.json';freeze.write_text(json.dumps(frozen),encoding='utf8');proofs.append(F.hold(freeze))
    return {'original':original,'input_record':row,'input_proof':proof,'group_references':groups,'group_support':frozen['group_support'],'freeze':frozen,'freeze_path':freeze,'frozen_file_proofs':proofs}

def setup(monkeypatch,tmp_path):
    monkeypatch.setattr(D,'FRAMES',8);fake_root=tmp_path/'repo';(fake_root/'src').mkdir(parents=True)
    for i in range(121):(fake_root/'src'/('s'+str(i)+'.py')).write_text('# synthetic guard source\n',encoding='utf8')
    monkeypatch.setattr(D,'ROOT',fake_root);R=owners();events=[];data=data_at(tmp_path/'native')
    P=SimpleNamespace(CALLS={'ft_bass_checkpoint':1},admit_assets=lambda a,r:{'proofs':[]},load_admission=lambda a:a,environment_unchanged=lambda state,r:None)
    def process(command,**kwargs):
        events.append(('ft_child',command,kwargs));request_path=Path(command[command.index('--raw-request')+1]);request=json.loads(request_path.read_bytes())
        assert set(request)=={'schema','status','input_record','input_proof','asset_work','started','consumer_sha256','source_sha256'}
        assert kwargs['cwd']==fake_root and command[2]==str(fake_root/'scripts/run_guarded_check.py') and command[3:6]==['--minimum-launch-mib','1536','--']
        child=Path(command[command.index('--work-root')+1]);rawfolder=child/'ft-bass-raw';rawfolder.mkdir(parents=True)
        bass,row,proof=F.save_float(rawfolder/'bass.wav',np.full((8,2),.1,np.float32));row['physical']=list(proof[1])
        _,norm,_=F.save_float(rawfolder/'whole-source-normalized.wav',data['original'])
        raw={'status':'raw_sealed','input':request['input_record'],'output':row,'normalization':{'normalized_input':norm},'model_inference_calls':P.CALLS}
        (rawfolder/'FT-BASS-RAW-SEALED.json').write_text(json.dumps(raw),encoding='utf8')
        guard=fake_root/'.runtime/verification/guarded-synthetic';guard.mkdir(parents=True)
        (guard/'stdout.txt').write_bytes(b'child stdout');(guard/'stderr.txt').write_bytes(b'')
        result={'status':'complete','returncode':0,'source_inventory_unchanged':True,'command':command[6:],'limits':{'process_tree_mib':3072,'available_floor_mib':256,'deadline_seconds':600,'minimum_launch_mib':1536},'source_hashes_at_launch':{str(p.resolve()):F.digest(p) for p in (fake_root/'src').glob('*.py')},'stdout_sha256':F.digest(guard/'stdout.txt'),'stderr_sha256':F.digest(guard/'stderr.txt')}
        (guard/'result.json').write_text(json.dumps(result),encoding='utf8')
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr(D,'subprocess',SimpleNamespace(run=process))
    S=SimpleNamespace(HEADS=('bass','drums','other','vocals','guitar','piano'))
    sw_values={}
    def sw(original,**kwargs):
        events.append(('sw',kwargs));assert set(kwargs)=={'input_record','input_proof','admitted','work_root','started'}
        folder=Path(kwargs['work_root'])/'sw-six-raw';folder.mkdir();records={};proofs=[kwargs['input_proof']]
        for name in S.HEADS:
            sw_values[name],records[name],proof=F.save_float(folder/(name+'.wav'),np.full((8,2),.11 if name=='bass' else .01,np.float32));proofs.append(proof)
        hashes={n:F.pcm_sha(a) for n,a in sw_values.items()}
        def check():
            for name,a in sw_values.items():
                if F.pcm_sha(a)!=hashes[name]:raise ValueError('SW raw memory changed')
            for proof in proofs:R.reprove(proof)
        provenance={'input':kwargs['input_record'],'output_records':records,'model_inference_calls':{'sw_six_checkpoint':1}}
        path=folder/'SW-SIX-RAW-SEALED.json';path.write_text(json.dumps(provenance),encoding='utf8');proofs.append(F.hold(path))
        return {'outputs':sw_values,'records':records,'provenance':provenance,'raw_seal':path,'source':{'synthetic':True},'original_proofs':proofs,'memory_check':check}
    S.run_inference=sw;S.unchanged=lambda r,s,p,t,c:c()
    acquisition={'assets':[]};ap=tmp_path/'ACQUISITION.json';ap.write_text(json.dumps(acquisition),encoding='utf8')
    expected=D.fixture_observation(data,acquisition)
    source={'observed_case_pins':{'ORION':expected},'original_bass_snr_threshold_db':10,'profile':{'name':'synthetic9004096'}}
    monkeypatch.setattr(D,'admit_source',lambda:source);monkeypatch.setattr(D,'code_proofs',lambda r:[])
    fixture=SimpleNamespace(build_fixture=lambda *a,**k:data)
    def metric(gold,value,support,rate):
        events.append(('metric',rate));return {'reference_energy':1.0,'error_energy':.01,'snr_status':'finite','snr_db':20.,'latency_or_gain_fitted':False}
    T=SimpleNamespace(measure_named=metric);monkeypatch.setattr(D,'helpers',lambda:(P,S,fixture,R,T))
    return SimpleNamespace(R=R,P=P,S=S,T=T,data=data,ap=ap,source=source,events=events,sw_values=sw_values,process=process)

def test_source_stays_closed_without_original_pins_and_sw_runtime(monkeypatch):
    original=D.pin();assert original['parent']=='456d7d745aa0347e60e4b02638f32546e33146c2'
    bad=copy.deepcopy(original);bad['dispatchable']=False;monkeypatch.setattr(D,'pin',lambda:bad)
    with pytest.raises(ValueError,match='independently audited'):D.admit_source()
    bad['dispatchable']=True;bad['status']='ACTUAL_PREVIEW_PINS_AND_SW_RUNTIME_BOUND'
    bad['SW_runtime_compatibility']={'status':'FOUR_STRICT_RAW_FORWARDS_COMPLETED','source_head':bad['parent'],'SW_runner_sha256':bad['helper_files']['development/sw-six-bass/runner.py']['sha256'],'technical_completed_cases':4,'independent_review':{'synthetic_source_control_only':True}}
    assert D.admit_source() is bad
    for key,value in [('source_head','0'*40),('technical_completed_cases',3),('SW_runner_sha256','0'*64)]:
        saved=bad['SW_runtime_compatibility'][key];bad['SW_runtime_compatibility'][key]=value
        with pytest.raises(ValueError,match='strict SW technical'):D.admit_source()
        bad['SW_runtime_compatibility'][key]=saved

def test_raw_api_has_no_case_gold_support_grade_or_head_choice():
    params=list(inspect.signature(D.run_inference).parameters)
    assert params==['original','input_record','input_proof','ft_asset_work','sw_asset_work','work_root','started']
    with pytest.raises(TypeError):D.run_inference(None,case='ORION')

def test_first_observed_media_native_input_and_gold_replay_refuses_changed_url(monkeypatch,tmp_path):
    s=setup(monkeypatch,tmp_path);s.source['observed_case_pins']['ORION']['original']['energy']+=1
    with pytest.raises(ValueError,match='First-observed'):D.measure(tmp_path/'measure','ORION',s.ap,tmp_path/'ft-assets',tmp_path/'sw-assets')
    assert not s.events

def test_gold_memory_and_native_dtype_are_bound_before_scoring(monkeypatch,tmp_path):
    s=setup(monkeypatch,tmp_path);D.prove_fixture(s.data,s.R);s.data['group_references']['bass'][0,0]+=.1
    with pytest.raises(ValueError,match='memory differs'):D.prove_fixture(s.data,s.R)
    with pytest.raises(ValueError,match='native prediction'):D.prove_raw_bass(s.data['original'].astype(np.float64),s.data['input_record'],s.R)

def test_ft_child_descriptor_rejects_case_or_gold_fields_before_model(monkeypatch,tmp_path):
    s=setup(monkeypatch,tmp_path);request={'schema':'input-only-shared-clock-ft-request-v1','status':'input_request_frozen','input_record':s.data['input_record'],'input_proof':{},'asset_work':'none','started':D.time.monotonic(),'consumer_sha256':D.digest(Path(D.__file__)),'source_sha256':D.digest(D.HERE/'SOURCE.json'),'case':'ORION'}
    path=tmp_path/'request.json';path.write_text(json.dumps(request),encoding='utf8')
    with pytest.raises(ValueError,match='Only native input'):D.ft_child(path,D.digest(path),tmp_path/'child')
    assert not s.events
    del request['case'];proof=s.data['input_proof'];request['input_proof']={'path':str(proof[0]),'physical':proof[1],'sha256':proof[2]}
    path.write_text(json.dumps(request),encoding='utf8');calls=[]
    def raw(original,**kwargs):
        calls.append(kwargs)
        assert np.array_equal(original,s.data['original']) and kwargs['started']==request['started']
        assert set(kwargs)=={'input_record','input_proof','admitted','work_root','started'}
        return {'raw_seal':tmp_path/'synthetic-model-seal.json'}
    s.P.run_inference=raw;s.P.reprove_raw=lambda result,r:None
    assert D.ft_child(path,D.digest(path),tmp_path/'child')==tmp_path/'synthetic-model-seal.json' and len(calls)==1

def test_original600_child_guard_receives_unchanged_clock_input_only(monkeypatch,tmp_path):
    s=setup(monkeypatch,tmp_path);started=D.time.monotonic();work=tmp_path/'raw';work.mkdir()
    result=D.run_ft_child(s.data['original'],input_record=s.data['input_record'],input_proof=s.data['input_proof'],asset_work=tmp_path/'assets',work_root=work,started=started,P=s.P,R=s.R)
    request=json.loads((work/'FT-RAW-REQUEST.json').read_bytes())
    assert request['started']==started and 'case' not in request and 'gold' not in request and 'support' not in request
    assert s.events[0][0]=='ft_child' and s.events[0][1][2].endswith('scripts/run_guarded_check.py')
    assert 'timeout' not in s.events[0][2]
    assert result['raw']['model_inference_calls']==s.P.CALLS;result['check']()

def test_child_guard_failure_stops_before_sw_and_joint_seal(monkeypatch,tmp_path):
    s=setup(monkeypatch,tmp_path)
    def fail(*args,**kwargs):raise RuntimeError('controlled original child refusal')
    monkeypatch.setattr(D,'subprocess',SimpleNamespace(run=fail))
    with pytest.raises(RuntimeError,match='child refusal'):D.run_inference(s.data['original'],input_record=s.data['input_record'],input_proof=s.data['input_proof'],ft_asset_work=tmp_path/'ft',sw_asset_work=tmp_path/'sw',work_root=tmp_path/'predictions',started=D.time.monotonic())
    assert not any(e[0]=='sw' for e in s.events) and not (tmp_path/'predictions/BOTH-RAW-PREDICTIONS-SEALED.json').exists()

def test_all_seven_raw_outputs_and_both_seals_precede_first_gold_call(monkeypatch,tmp_path):
    s=setup(monkeypatch,tmp_path);work=tmp_path/'measure';old=s.T.measure_named
    def metric(*args,**kwargs):
        joint=work/'predictions/BOTH-RAW-PREDICTIONS-SEALED.json';assert joint.exists()
        raw=json.loads(joint.read_bytes());assert raw['gold_scoring_started'] is False and len(raw['sw6']['output_records'])==6
        assert len([e for e in s.events if e[0]=='ft_child'])==len([e for e in s.events if e[0]=='sw'])==1
        assert s.events[0][1] and s.events[1][1]['started']==raw['shared_monotonic_start']
        return old(*args,**kwargs)
    s.T.measure_named=metric;result=D.measure(work,'ORION',s.ap,tmp_path/'ft',tmp_path/'sw')
    assert result['full_original_bass_screen_evaluated'] is False and result['off_support_vacuous_not_passed'] is True
    assert result['provider_roles']=={'ft':'retained_baseline','sw6':'new_candidate'} and result['provider_default_or_percase_activation'] is False
    assert len([e for e in s.events if e[0]=='metric'])==2

def test_nonbass_sw_head_mutation_refuses_before_second_gold_call(monkeypatch,tmp_path):
    s=setup(monkeypatch,tmp_path);old=s.T.measure_named
    def metric(*args,**kwargs):
        result=old(*args,**kwargs);s.sw_values['guitar'][0,0]+=.1;return result
    s.T.measure_named=metric
    with pytest.raises(ValueError,match='SW raw memory'):D.measure(tmp_path/'measure','ORION',s.ap,tmp_path/'ft',tmp_path/'sw')
    assert len([e for e in s.events if e[0]=='metric'])==1
    assert not (tmp_path/'measure/COHERENT-BASS-COMPARISON-RESULT.json').exists()

def test_changed_gold_memory_after_first_metric_prevents_completion(monkeypatch,tmp_path):
    s=setup(monkeypatch,tmp_path);old=s.T.measure_named
    def metric(*args,**kwargs):
        result=old(*args,**kwargs);s.data['group_references']['bass'][0,0]+=.1;return result
    s.T.measure_named=metric
    with pytest.raises(ValueError,match='memory differs'):D.measure(tmp_path/'measure','ORION',s.ap,tmp_path/'ft',tmp_path/'sw')
    assert len([e for e in s.events if e[0]=='metric'])==1

def test_terminal_stdout_failure_revokes_measured_only_keeps_raw_seals(monkeypatch,tmp_path):
    s=setup(monkeypatch,tmp_path);work=tmp_path/'measure';real_print=print
    def output(text,**kwargs):
        if 'COHERENT-BASS-COMPARISON-RESULT.json' in text:raise BrokenPipeError('controlled terminal failure')
        return real_print(text,**kwargs)
    monkeypatch.setattr('builtins.print',output)
    with pytest.raises(BrokenPipeError):D.measure(work,'ORION',s.ap,tmp_path/'ft',tmp_path/'sw')
    assert not (work/'COHERENT-BASS-COMPARISON-RESULT.json').exists()
    assert (work/'predictions/ft-child/ft-bass-raw/FT-BASS-RAW-SEALED.json').exists() and (work/'predictions/sw-six-raw/SW-SIX-RAW-SEALED.json').exists()

def test_snr_only_original10db_no_fitting_zero_denominator_not_pass():
    metric={'reference_energy':1.,'error_energy':.1,'snr_status':'finite','snr_db':10.,'latency_or_gain_fitted':False}
    assert D.snr_screen(metric,10)['passed'] is True
    assert D.snr_screen({**metric,'snr_db':9.999},10)['passed'] is False
    assert D.snr_screen({**metric,'reference_energy':0,'snr_db':None,'snr_status':'zero_reference_energy'},10)['passed'] is None
    for changed,threshold in [({**metric,'latency_or_gain_fitted':True},10),({**metric,'reference_energy':float('nan')},10),(metric,9)]:
        with pytest.raises(ValueError):D.snr_screen(changed,threshold)

def test_shared_clock_cannot_be_future_boolean_nonfinite_or_extended(monkeypatch):
    monkeypatch.setattr(D,'time',SimpleNamespace(monotonic=lambda:1000.))
    assert D.budget(101.)==1.
    for started in [True,float('nan'),float('inf'),1001.]:
        with pytest.raises(ValueError):D.budget(started)
    with pytest.raises(TimeoutError):D.budget(100.)

def test_ft_saved_prediction_or_any_source_owner_change_is_not_accepted(monkeypatch,tmp_path):
    s=setup(monkeypatch,tmp_path);work=tmp_path/'raw';work.mkdir()
    result=D.run_ft_child(s.data['original'],input_record=s.data['input_record'],input_proof=s.data['input_proof'],asset_work=tmp_path/'assets',work_root=work,started=D.time.monotonic(),P=s.P,R=s.R)
    source=next((D.ROOT/'src').glob('*.py'));source.write_text('# changed synthetic source\n',encoding='utf8')
    with pytest.raises(ValueError):result['check']()
