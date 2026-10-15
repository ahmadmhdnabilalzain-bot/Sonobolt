"""Prospective source controls; synthetic seams are not learned audio proof."""
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import time
from types import SimpleNamespace
import wave
import zipfile

import numpy as np
import pytest

PATH = Path(__file__).with_name('runner.py')
SPEC = importlib.util.spec_from_file_location('_positive_v08_under_test', PATH)
R = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(R)


def _hash(body): return hashlib.sha256(body).hexdigest()


def _physical(path):
    s = Path(path).stat()
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_nlink, s.st_mode]


def _hold(row):
    path = Path(row['path'])
    assert _hash(path.read_bytes()) == row['sha256']
    return (path, _physical(path), row['sha256'])


def _reprove(proof):
    path, physical, digest = proof
    if _physical(path) != physical or _hash(path.read_bytes()) != digest:
        raise ValueError('controlled file owner changed')


OWNERS = SimpleNamespace(hold=_hold, reprove=_reprove, physical=_physical)


def _record(path, value):
    with Path(path).open('x', encoding='utf8') as stream:
        json.dump(value, stream, allow_nan=False)


def _artifact(tmp_path, monkeypatch, edit=None, unsafe=False):
    """Explicit tiny synthetic package; never a real member/model admission."""
    p = copy.deepcopy(R.pin())
    output = io.BytesIO()
    with wave.open(output, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
        w.writeframes(b'\0\0'*4)
    voice = output.getvalue()
    p['member'].update(bytes=len(voice), sha256=_hash(voice), md5=hashlib.md5(voice).hexdigest(),
                       header={'rate':44100,'channels':1,'frames':4,'sample_bytes':2,'compression':'NONE'})
    prefix = p['recovered_artifact']['guard_prefix']
    data = {'_temp/vocadito-member/vocadito_2.wav': voice,
            '_temp/vocadito-member/ACQUISITION.json': json.dumps({
                'status':'exact_member_admitted','member':'Audio/vocadito_2.wav',
                'sha256':_hash(voice),'md5':hashlib.md5(voice).hexdigest(),'full_archive_acquired':False,
                'rights':{'full_archive_checksum_recomputed':False,'license':'CC-BY-4.0'}}).encode(),
            '_temp/vocadito-member/publisher-record.json': json.dumps({
                'metadata':{'license':{'id':'cc-by-4.0'},'access_right':'open'},
                'files':[{'key':'vocadito.zip','size':58492257,'checksum':'md5:dea40fd18f14d899643c4ba221b33a46'}]}).encode(),
            '_temp/vocadito-member/ATTRIBUTION.txt': b'explicit synthetic rights-test seam',
            prefix+'/stdout.txt': b'', prefix+'/stderr.txt': b'',
            prefix+'/result.json': json.dumps({'status':'complete','returncode':0,
                'source_inventory_unchanged':True,'limits':p['original600_limits'],
                'stdout_sha256':_hash(b''),'stderr_sha256':_hash(b'')}).encode()}
    if unsafe: data['../escape'] = data.pop('_temp/vocadito-member/ATTRIBUTION.txt')
    if edit is not None: edit(data, p)
    cfg = p['recovered_artifact']
    cfg['members'] = {name:{'bytes':len(body),'sha256':_hash(body)} for name,body in data.items()}
    archive = tmp_path/'original.zip'
    with zipfile.ZipFile(archive, 'x') as z:
        for name,body in data.items(): z.writestr(name,body)
    cfg['bytes'] = archive.stat().st_size; cfg['sha256'] = R.sha(archive)
    meta = {'id':cfg['id'],'name':cfg['name'],'size_in_bytes':cfg['bytes'],'digest':'sha256:'+cfg['sha256'],
            'expired':False,'workflow_run':{'id':cfg['run_id'],'head_sha':cfg['head'],'head_branch':cfg['branch']}}
    metadata = tmp_path/'official.json'; metadata.write_text(json.dumps(meta), encoding='utf8')
    monkeypatch.setattr(R, 'pin', lambda: copy.deepcopy(p))
    return archive, metadata, p, data


def test_fixed_scope_recipe_and_no_new_model_policy():
    p = R.pin()
    assert R.CASE == 'V08' and p['cases'] == ['V08'] and p['fixed_denominator'] == 1
    assert p['parent'] == '0e00f66bbe4535a97b37802ef5295d48ffaf69f3'
    assert p['original_recipe']['duration_seconds'] == 40
    assert len(p['required_sources']) == 7 and p['member']['header']['frames'] == 1552673
    assert p['prior_native_PCM_contract']['input']['frames'] == 1764000
    assert p['model_inference_calls']['sw_six_bs_roformer'] == 1
    assert sum(p['model_inference_calls'].values()) == 1
    assert p['original_criteria']['positive_group_raw_snr_db_min'] == 10
    assert p['original_criteria']['positive_group_absent_energy_fraction_of_reference_max'] == .01


def test_official_artifact_run_head_attempt_digest_and_expiry_are_bound(tmp_path, monkeypatch):
    archive, metadata, p, data = _artifact(tmp_path, monkeypatch)
    good = json.loads(metadata.read_bytes()); cfg = p['recovered_artifact']
    R.validate_artifact_metadata(good, cfg)
    for key,value in [('id',1),('name',cfg['name']+'2'),('size_in_bytes',0),('digest','sha256:'+'0'*64),('expired',True)]:
        bad = copy.deepcopy(good); bad[key] = value
        with pytest.raises(ValueError): R.validate_artifact_metadata(bad, cfg)
    for key,value in [('id',1),('head_sha','0'*40),('head_branch','other')]:
        bad = copy.deepcopy(good); bad['workflow_run'][key] = value
        with pytest.raises(ValueError): R.validate_artifact_metadata(bad, cfg)


def test_exact_member_zip_crc_header_and_rights_control(tmp_path, monkeypatch):
    archive, metadata, p, data = _artifact(tmp_path, monkeypatch)
    member, actual = R.read_member(archive, metadata)
    assert member == data[p['member']['returned_path']] and actual == data


def test_changed_official_zip_body_refuses_before_extraction(tmp_path, monkeypatch):
    archive, metadata, p, data = _artifact(tmp_path, monkeypatch)
    raw = bytearray(archive.read_bytes()); raw[-1] ^= 1; archive.write_bytes(raw)
    with pytest.raises(ValueError, match='digest'): R.read_member(archive, metadata)


def test_unsafe_exact_allowlisted_member_still_refuses(tmp_path, monkeypatch):
    archive, metadata, p, data = _artifact(tmp_path, monkeypatch, unsafe=True)
    with pytest.raises(ValueError, match='Unsafe'): R.read_member(archive, metadata)


def test_changed_member_hash_refuses_despite_rebound_outer_zip(tmp_path, monkeypatch):
    archive, metadata, p, data = _artifact(tmp_path, monkeypatch)
    p['recovered_artifact']['members'][p['member']['returned_path']]['sha256'] = '0'*64
    with pytest.raises(ValueError, match='member identity'): R.read_member(archive, metadata)


def test_publisher_nonpublic_or_different_license_refuses(tmp_path, monkeypatch):
    def edit(data,p):
        name='_temp/vocadito-member/publisher-record.json'
        v=json.loads(data[name]); v['metadata']['license']['id']='cc-by-nc-4.0';data[name]=json.dumps(v).encode()
    archive, metadata, p, data = _artifact(tmp_path, monkeypatch, edit)
    with pytest.raises(ValueError, match='rights'): R.read_member(archive, metadata)


def test_failed_original_guard_is_not_member_admission(tmp_path, monkeypatch):
    def edit(data,p):
        name=p['recovered_artifact']['guard_prefix']+'/result.json'
        v=json.loads(data[name]);v['status']='failed';data[name]=json.dumps(v).encode()
    archive, metadata, p, data = _artifact(tmp_path, monkeypatch, edit)
    with pytest.raises(ValueError, match='guard'): R.read_member(archive, metadata)


def test_native_voice_header_full_tail_cannot_be_shortened_or_relabelled(tmp_path, monkeypatch):
    archive, metadata, p, data = _artifact(tmp_path, monkeypatch)
    raw=data[p['member']['returned_path']]
    for field,value in [('frames',3),('rate',48000),('channels',2),('sample_bytes',3)]:
        expected=copy.deepcopy(p['member']['header']);expected[field]=value
        with pytest.raises(ValueError,match='native'):R.member_header(raw,expected)


def test_acquisition_whole_archive_or_crosscase_claim_refuses(tmp_path):
    p=R.pin()
    for field,value in [('selected_case_id','V07'),('archive_md5','claimed'),('full_archive_checksum_recomputed',True)]:
        v={'acquisition_method':'fixed-public-recovered-member-artifact-plus-original-six-CC0-v1',
           'selected_case_id':'V08','required_source_ids':sorted(p['required_sources']),
           'archive_sha256':None,'archive_md5':None,'full_archive_checksum_recomputed':False,
           'recovered_member_artifact':p['recovered_artifact']}
        v[field]=value;path=tmp_path/(field+'.json');path.write_text(json.dumps(v),encoding='utf8')
        with pytest.raises(ValueError,match='acquisition contract'):
            R.admit_acquisition(path,OWNERS,SimpleNamespace())


def _metric():
    return {'latency_or_gain_fitted':False,'reference_energy':1.,'error_energy':.01,
            'target_absent_frames':4,'target_absent_energy':.01,'snr_status':'finite','snr_db':10.}


def test_original_vocal_snr_and_nonvacuous_absent_boundary():
    c=R.pin()['original_criteria'];m=_metric()
    assert R.assess(m,2.,c)['positive_vocal_engineering_screen_pass'] is True
    for key,value in [('snr_db',9.999),('target_absent_energy',.010001)]:
        bad=copy.deepcopy(m);bad[key]=value
        assert R.assess(bad,2.,c)['positive_vocal_engineering_screen_pass'] is False
    m['snr_status']='exact_zero_error';m['snr_db']=None;m['error_energy']=0
    assert R.assess(m,2.,c)['SNR_pass'] is True
    assert R.assess(m,2.,c)['zero_target_screen']['passed'] is None


def test_vacuous_or_fitted_or_nonfinite_metric_cannot_pass():
    for key,value in [('target_absent_frames',0),('reference_energy',0),('reference_energy',float('inf')),
                      ('target_absent_energy',float('nan')),('latency_or_gain_fitted',True)]:
        m=_metric();m[key]=value
        with pytest.raises(ValueError): R.assess(m,1.,R.pin()['original_criteria'])


def test_acquisition_terminal_failure_revokes_only_owned_completion(tmp_path,monkeypatch):
    evidence=tmp_path/'source';evidence.write_bytes(b'original')
    owner=_hold({'path':str(evidence),'sha256':R.sha(evidence)})
    def bad(*a,**kw):raise BrokenPipeError('controlled finality failure')
    monkeypatch.setattr('builtins.print',bad)
    path=tmp_path/'ACQUISITION.json'
    with pytest.raises(BrokenPipeError):
        R.publish_acquisition(path,{'status':'synthetic'},[owner],OWNERS,SimpleNamespace(record=_record),time.monotonic())
    assert not path.exists() and evidence.read_bytes()==b'original'


def _connected(tmp_path,monkeypatch,mutate_gold=False):
    """Real driver orchestration with explicit synthetic no-model boundaries."""
    p=copy.deepcopy(R.pin());events=[]
    original=np.ones((4,2),np.float32)*.1
    refs={n:np.ones((4,2),np.float32)*.02 for n in ('vocals','melodic','bass','kick','nonkick_percussion')}
    records={n:{'path':str(tmp_path/(n+'.wav')),'sha256':'1'*64,'decoded_pcm_sha256':_hash(a.tobytes()),'frames':4,'channels':2,'sample_rate_hz':44100,'energy':float(np.sum(a.astype('float64')**2))} for n,a in refs.items()}
    inp={**records['vocals'],'path':str(tmp_path/'input.wav'),'decoded_pcm_sha256':_hash(original.tobytes())}
    freeze={'group_references':records,'group_support':{n:[[0,3]] for n in refs},'native_frame_mapping':{},
            'source_inventory_before':{},'source_inventory_after':{},'group_source_membership':{},'input_mix_energy':.08}
    data={'original':original,'input_record':inp,'input_proof':('synthetic-input-owner',),
          'group_references':refs,'group_support':freeze['group_support'],'freeze':freeze,'frozen_file_proofs':[]}
    p['prior_native_PCM_contract']=copy.deepcopy(R.fixture_identity(data))
    monkeypatch.setattr(R,'pin',lambda:copy.deepcopy(p));monkeypatch.setattr(R,'ROOT',tmp_path)
    cp=tmp_path/'development/stem-variety-runner-candidate/CRITERIA.json';cp.parent.mkdir(parents=True)
    cp.write_text(json.dumps(p['original_criteria']),encoding='utf8')
    originals={n:a.tobytes() for n,a in refs.items()}
    def prove(d,*a):
        events.append('prove')
        # Faithful boundary scope: the reused real checker covers bass, not vocals.
        if d['group_references']['bass'].tobytes()!=originals['bass']:raise ValueError('bass memory changed')
    def build(work,case,*,acquisition_path):
        assert case=='V08';path=work/'freeze.json';_record(path,freeze);data['freeze_path']=path;return data
    def predict(audio,**kw):
        assert audio is original and set(kw)=={'input_record','input_proof','admitted','work_root','started'}
        assert kw['input_record'] is inp and kw['input_proof'] is data['input_proof']
        events.append('one-model-boundary')
        seal=kw['work_root']/'raw-seal.json';provenance={'model_inference_calls':p['model_inference_calls']}
        _record(seal,provenance)
        return {'outputs':{'vocals':original.copy()},'raw_seal':seal,'provenance':provenance,
                'source':{'explicit_synthetic':True},
                'records':{n:{**inp,'path':str(tmp_path/('SW-'+n+'.wav'))} for n in ('bass','drums','other','vocals','guitar','piano')},'original_proofs':[],
                'memory_check':lambda:events.append('raw-check')}
    def score(reference,estimate,support,*,rate):
        assert (tmp_path/'work/raw-seal.json').is_file() and 'raw-check' in events
        assert reference is refs['vocals'] and rate==44100
        events.append('gold-score')
        if mutate_gold == 'support': data['group_support']['vocals'][0][1] -= 1
        elif mutate_gold: refs['vocals'][0,0]=.99
        return _metric()
    def publish(path,value,*a):
        check=a[-1];check();_record(path,value);check()
    S=SimpleNamespace(run_inference=predict,budget=lambda start:None,publish=publish)
    F=SimpleNamespace(build_fixture=build,energy=lambda a:float(np.sum(a.astype('float64')**2)),
                      pcm_hash=lambda a:_hash(a.astype('<f4',copy=False).tobytes()))
    monkeypatch.setattr(R,'helpers',lambda:(S,OWNERS,None,SimpleNamespace(record=_record),SimpleNamespace(measure_named=score),F,SimpleNamespace(prove_fixture_arrays=prove)))
    monkeypatch.setattr(R,'code_proofs',lambda owner:[])
    monkeypatch.setattr(R,'admit_acquisition',lambda *a:({'acquisition_method':'explicit synthetic admission'},[]))
    acquisition=tmp_path/'acquisition.json';_record(acquisition,{'synthetic':True})
    return events,acquisition


def test_connected_one_input_only_call_raw_seal_precedes_gold_and_result(tmp_path,monkeypatch):
    events,acq=_connected(tmp_path,monkeypatch)
    result=R.measure(tmp_path/'work',acq,tmp_path/'assets')
    assert events.count('one-model-boundary')==1 and events.count('gold-score')==1
    assert events.index('one-model-boundary')<events.index('gold-score')
    assert result['fixed_denominator']==1 and result['full_five_group_or_vocal_cue_claimed'] is False
    assert (tmp_path/'work'/R.RESULT).is_file()


def test_connected_gold_memory_change_after_scoring_refuses_completion(tmp_path,monkeypatch):
    for mutation in ('PCM','support'):
        root=tmp_path/mutation
        events,acq=_connected(root,monkeypatch,mutation)
        with pytest.raises(ValueError,match='vocal PCM/energy/native/support'):
            R.measure(root/'work',acq,root/'assets')
        assert events.count('one-model-boundary')==1 and not (root/'work'/R.RESULT).exists()


def test_measure_other_case_refuses_before_any_helper_or_forward(tmp_path,monkeypatch):
    monkeypatch.setattr(R,'helpers',lambda:pytest.fail('no cross-case pipeline'))
    with pytest.raises(ValueError,match='V08'):R.measure(tmp_path/'work',tmp_path/'acq',tmp_path/'assets','V07')


def test_public_return_has_exact_eight_unique_native_descriptors():
    frame=R.pin()['prior_native_PCM_contract']['input']['frames']
    def row(name):return {'path':'/synthetic/'+name+'.wav','sha256':'1'*64,'decoded_pcm_sha256':'2'*64,
                          'frames':frame,'channels':2,'sample_rate_hz':44100}
    data={'input_record':row('input'),'freeze':{'group_references':{'vocals':row('GT-vocals')}}}
    inferred={'records':{n:row(n) for n in ('bass','drums','other','vocals','guitar','piano')}}
    assert len(R.native_return_records(data,inferred))==8
    inferred['records']['bass']['path']=data['input_record']['path']
    with pytest.raises(ValueError,match='distinct'):R.native_return_records(data,inferred)


def test_public_return_cannot_claim_truncated_or_missing_head():
    frame=R.pin()['prior_native_PCM_contract']['input']['frames']
    row={'path':'/synthetic/input.wav','sha256':'1'*64,'decoded_pcm_sha256':'2'*64,
         'frames':frame,'channels':2,'sample_rate_hz':44100}
    data={'input_record':row,'freeze':{'group_references':{'vocals':{**row,'path':'/synthetic/GT.wav'}}}}
    inferred={'records':{n:{**row,'path':'/synthetic/'+n+'.wav'} for n in ('bass','drums','other','vocals','guitar','piano')}}
    inferred['records']['vocals']['frames']-=1
    with pytest.raises(ValueError,match='clock'):R.native_return_records(data,inferred)
    del inferred['records']['vocals']
    with pytest.raises(ValueError,match='six-head'):R.native_return_records(data,inferred)


def test_real_vocal_target_proof_binds_actual_pcm_energy_native_and_support(monkeypatch):
    path=R.ROOT/'development/stem-variety-candidate/fixture.py'
    spec=importlib.util.spec_from_file_location('_real_original_v08_math',path)
    F=importlib.util.module_from_spec(spec);spec.loader.exec_module(F)
    p=copy.deepcopy(R.pin());value=np.ones((4,2),np.float32)*.1
    row={'decoded_pcm_sha256':F.pcm_hash(value),'frames':4,'channels':2,'sample_rate_hz':44100,'energy':F.energy(value)}
    p['prior_native_PCM_contract']['input']['frames']=4
    p['prior_native_PCM_contract']['groups']['vocals']=copy.deepcopy(row)
    p['prior_native_PCM_contract']['group_support']['vocals']=[[0,3]]
    monkeypatch.setattr(R,'pin',lambda:copy.deepcopy(p))
    data={'group_references':{'vocals':value},'group_support':{'vocals':[[0,3]]},
          'freeze':{'group_references':{'vocals':row},'group_support':{'vocals':[[0,3]]}}}
    R.prove_vocal_target(data,F)
    for mutation in ('PCM','support','energy','native','dtype'):
        bad=copy.deepcopy(data)
        if mutation=='PCM':bad['group_references']['vocals'][0,0]=.2
        elif mutation=='support':bad['group_support']['vocals'][0][1]=2
        elif mutation=='energy':bad['freeze']['group_references']['vocals']['energy']+=1
        elif mutation=='native':bad['freeze']['group_references']['vocals']['sample_rate_hz']=48000
        else:bad['group_references']['vocals']=bad['group_references']['vocals'].astype('float64')
        with pytest.raises(ValueError,match='vocal PCM/energy/native/support'):R.prove_vocal_target(bad,F)
