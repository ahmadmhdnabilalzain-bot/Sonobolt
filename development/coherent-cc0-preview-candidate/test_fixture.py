"""Prospective Ubicloud controls; synthetic fixtures do not qualify preview audio."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

spec=importlib.util.spec_from_file_location('_coherent_preview_fixture',Path(__file__).with_name('fixture.py'))
F=importlib.util.module_from_spec(spec);spec.loader.exec_module(F)

def page(member,kit,*,license_url='http://creativecommons.org/publicdomain/zero/1.0/'):
    return ('<div data-sound-id="'+str(member['sound_id'])+'" data-title="'+member['title']+'"></div>'
        '<a href="/people/deadrobotmusic/packs/'+str(kit['pack_id'])+'/"></a>'
        '<a title="Go to the full license text" href="'+license_url+'"></a>'
        '<div data-static-file-url="'+member['public_hq_preview_mp3_url']+'"></div>').encode()

def pack(kit):
    return ''.join('<a href="/people/deadrobotmusic/sounds/'+str(m['sound_id'])+'/"></a>' for m in kit['members'].values()).encode()

def acquisition(tmp_path,case='ORION'):
    source=F.pin();kit=source['cases'][case];folder=tmp_path/case;folder.mkdir()
    def row(name,data,url):
        path=folder/name;path.write_bytes(data)
        return {'path':str(path.resolve()),'url':url,'bytes':len(data),'sha256':F.digest(path)}
    witnesses=[row('pack.html',pack(kit),kit['pack_url'])];assets=[]
    for role in F.ROLES:
        m=kit['members'][role];body=page(m,kit);w=row(role+'.html',body,m['page_url']);witnesses.append(w)
        assets.append({'role':role,'member':m,'media':row(role+'.mp3',('SYNTHETIC NOT MP3 '+role).encode(),m['public_hq_preview_mp3_url']),'page':w,'public_page_evidence':F.validate_page(body,m,kit)})
    d={'schema':'coherent-public-cc0-preview-acquisition-v1','status':'acquired','case':case,'sources_json_sha256':F.digest(F.HERE/'SOURCES.json'),'pack':kit,'assets':assets,'rights_witnesses':witnesses}
    path=folder/'ACQUISITION.json';path.write_text(json.dumps(d),encoding='utf8');return path

def small_lanes():
    return {role:np.full((12,2),(i+1)/64,dtype=np.float32) for i,role in enumerate(F.ROLES)}

def build_seam(monkeypatch,tmp_path):
    monkeypatch.setattr(F,'FRAMES',8);path=acquisition(tmp_path);lanes=small_lanes()
    def decode(media,destination,started):
        role=next(r for r in F.ROLES if Path(media['path']).name==r+'.mp3')
        a,row,proof=F.save_float(destination,lanes[role]);return a,row,proof
    monkeypatch.setattr(F,'decode_full',decode)
    return path,lanes

def test_catalogue_exact_two_five_roles_and_distinct_members():
    s=F.pin();assert s['parent']=='49ff75317c32c7d0fa45c6c48db73b9ea57805d2'
    assert s['case_order']==['ORION','WEB_CRAWLER'] and len(s['cases'])==2
    ids=[]
    for kit in s['cases'].values():
        assert set(kit['members'])==set(F.ROLES)
        for m in kit['members'].values():
            assert m['pack_id']==kit['pack_id'];ids.append(m['sound_id'])
            assert m['public_hq_preview_mp3_url'].startswith('https://cdn.freesound.org/previews/')
    assert len(ids)==len(set(ids))==10

def test_current_page_requires_exact_role_title_member_preview_and_cc0():
    kit=F.pin()['cases']['ORION'];m=kit['members']['kick'];body=page(m,kit)
    assert F.validate_page(body,m,kit)['sound_id']==m['sound_id']
    for wrong in [body.replace(str(m['sound_id']).encode(),b'999'),body.replace(m['title'].encode(),b'Other title'),body.replace(b'34410',b'34406'),body.replace(b'zero/1.0',b'by-nc/4.0'),body.replace(b'-hq.mp3',b'-lq.mp3')]:
        with pytest.raises(ValueError):F.validate_page(wrong,m,kit)

def test_pack_requires_all_five_exact_publisher_members():
    kit=F.pin()['cases']['WEB_CRAWLER'];body=pack(kit);F.validate_pack(body,kit)
    with pytest.raises(ValueError):F.validate_pack(body.replace(b'623186',b'999999'),kit)

def test_original_authenticated_otherhost_and_redirect_routes_refuse(monkeypatch,tmp_path):
    def forbidden(*a,**k):raise AssertionError('Prohibited request reached opener')
    monkeypatch.setattr(F.urllib.request,'build_opener',forbidden)
    for url,media in [('https://freesound.org/people/deadrobotmusic/sounds/623303/download/',False),('https://user:pass@cdn.freesound.org/previews/x-hq.mp3',True),('https://other.test/x-hq.mp3',True),('https://cdn.freesound.org/previews/x-lq.mp3',True)]:
        with pytest.raises(ValueError):F.fetch(url,tmp_path/'no-file',media=media,started=F.time.monotonic())
    with pytest.raises(ValueError):F.NoRedirect().redirect_request(None,None,None,None,None,None)

def test_fetch_terminal_closed_socket_preserves_exact_observed_hash(monkeypatch,tmp_path):
    timeouts=[]
    class Response:
        status=200;headers={'Content-Length':'3'};closed=False
        def __init__(self):self.fp=SimpleNamespace(raw=SimpleNamespace(_sock=SimpleNamespace(settimeout=timeouts.append)))
        def __enter__(self):return self
        def __exit__(self,*args):return False
        def geturl(self):return 'https://cdn.freesound.org/previews/x-hq.mp3'
        def isclosed(self):return self.closed
        def read1(self,n):self.closed=True;self.fp=None;return b'abc'
    calls=[]
    def open_request(req,timeout):calls.append(req.full_url);return Response()
    monkeypatch.setattr(F.urllib.request,'build_opener',lambda *a:SimpleNamespace(open=open_request))
    r=F.fetch('https://cdn.freesound.org/previews/x-hq.mp3',tmp_path/'preview.mp3',media=True,started=F.time.monotonic())
    assert r['bytes']==3 and r['sha256']==hashlib.sha256(b'abc').hexdigest() and len(calls)==1
    assert timeouts and all(0<t<=120 for t in timeouts)

def test_truncated_fetch_keeps_partial_failure_and_never_retries(monkeypatch,tmp_path):
    class Response:
        status=200;headers={'Content-Length':'4'};closed=False
        def __init__(self):self.fp=SimpleNamespace(raw=SimpleNamespace(_sock=SimpleNamespace(settimeout=lambda t:None)))
        def __enter__(self):return self
        def __exit__(self,*a):return False
        def geturl(self):return 'https://cdn.freesound.org/previews/x-hq.mp3'
        def isclosed(self):return self.closed
        def read1(self,n):self.closed=True;return b'abc'
    calls=[]
    def open_request(*args,**kwargs):calls.append(1);return Response()
    monkeypatch.setattr(F.urllib.request,'build_opener',lambda *a:SimpleNamespace(open=open_request))
    target=tmp_path/'bad.mp3'
    with pytest.raises(ValueError,match='truncated'):F.fetch('https://cdn.freesound.org/previews/x-hq.mp3',target,media=True,started=F.time.monotonic())
    assert not target.exists() and target.with_name('bad.mp3.part').read_bytes()==b'abc' and calls==[1]
    failure=json.loads(target.with_name('bad.mp3.failure.json').read_bytes());assert failure['received_bytes']==3 and failure['retry'] is False

def test_case_scoped_acquisition_only_fixed_five_and_public_witnesses(monkeypatch,tmp_path):
    kit=F.pin()['cases']['ORION'];calls=[]
    def fetch(url,target,*,media,started):
        calls.append(url)
        if url==kit['pack_url']:body=pack(kit)
        else:
            member=next(m for m in kit['members'].values() if url in (m['page_url'],m['public_hq_preview_mp3_url']))
            body=b'synthetic-media' if media else page(member,kit)
        target.write_bytes(body);return {'path':str(target.resolve()),'url':url,'bytes':len(body),'sha256':F.digest(target)}
    monkeypatch.setattr(F,'fetch',fetch);result=F.acquire(tmp_path/'acquired','ORION')
    assert len(calls)==11 and len(result['assets'])==5 and all('/download/' not in u for u in calls)
    assert result['media_decoded'] is False and result['model_inference_performed'] is False

def test_acquisition_crosscase_forged_roles_and_changed_bytes_refuse(tmp_path):
    path=acquisition(tmp_path);d=json.loads(path.read_bytes());F.bind_acquisition(path,'ORION')
    with pytest.raises(ValueError):F.bind_acquisition(path,'WEB_CRAWLER')
    bad=copy.deepcopy(d);bad['assets'][0]['member']['title']='Other';path.write_text(json.dumps(bad),encoding='utf8')
    with pytest.raises(ValueError):F.bind_acquisition(path,'ORION')
    path.write_text(json.dumps(d),encoding='utf8');Path(d['assets'][0]['media']['path']).write_bytes(b'changed')
    with pytest.raises(ValueError):F.bind_acquisition(path,'ORION')

def test_unscaled_sum_and_exact_kick_bass_melodic_partition(monkeypatch):
    monkeypatch.setattr(F,'FRAMES',8);lanes=small_lanes();old={k:v.copy() for k,v in lanes.items()}
    original,groups,roundoff=F.compose(lanes)
    expected=sum((a[:8].astype(np.float64) for a in lanes.values()),np.zeros((8,2),np.float64)).astype(np.float32)
    assert F.pcm_sha(original)==F.pcm_sha(expected)
    assert F.pcm_sha(groups['kick'])==F.pcm_sha(lanes['kick'][:8]) and F.pcm_sha(groups['bass'])==F.pcm_sha(lanes['bass'][:8])
    assert np.array_equal(groups['nonkick_percussion'],(lanes['snare'][:8].astype(np.float64)+lanes['percussion'][:8].astype(np.float64)).astype(np.float32))
    assert not np.any(groups['vocals']) and all(np.array_equal(lanes[k],old[k]) for k in lanes)
    assert roundoff['measured_max_absolute_group_sum_error']<=roundoff['conservative_float32_roundoff_bound']

def test_padding_mono_resampling_wrong_dtype_nonfinite_are_not_repaired(monkeypatch):
    monkeypatch.setattr(F,'FRAMES',8)
    for wrong in [np.zeros((7,2),np.float32),np.zeros((9,1),np.float32),np.zeros((9,2),np.float64),np.full((9,2),np.nan,np.float32)]:
        lanes=small_lanes();lanes['kick']=wrong
        with pytest.raises(ValueError):F.compose(lanes)

def test_antisymmetric_channels_remain_native_without_mono_downmix(monkeypatch):
    monkeypatch.setattr(F,'FRAMES',8);lanes=small_lanes()
    for a in lanes.values():a[:,1]=-a[:,0]
    original,groups,_=F.compose(lanes);assert np.array_equal(original[:,0],-original[:,1]) and np.any(original)
    assert np.array_equal(groups['bass'][:,0],-groups['bass'][:,1])

def test_decode_entire_native_preview_no_padding_trim_rate_or_channel_flags(monkeypatch,tmp_path):
    import soundfile as sf
    monkeypatch.setattr(F,'FRAMES',8);media=tmp_path/'source.mp3';media.write_bytes(b'synthetic');target=tmp_path/'full.wav';commands=[];audio=small_lanes()['kick'];duration=['0.0003']
    def run(command,**kwargs):
        commands.append(command)
        if command[0]=='ffprobe':return SimpleNamespace(stdout=json.dumps({'streams':[{'codec_type':'audio','codec_name':'mp3','sample_rate':'44100','channels':2}],'format':{'duration':duration[0]}}).encode())
        sf.write(command[-1],audio,44100,subtype='FLOAT');return SimpleNamespace(stdout=b'')
    monkeypatch.setattr(F.subprocess,'run',run)
    saved,record,proof=F.decode_full({'path':str(media),'sha256':F.digest(media)},target,F.time.monotonic())
    assert len(saved)==12 and record['frames']==12 and np.array_equal(saved,audio);F.reprove(proof)
    assert all(flag not in commands[1] for flag in ('-ar','-ac','-ss','-t','-af'))
    for bad in ['90.1','nan','inf','0']:
        duration[0]=bad;before=len(commands)
        with pytest.raises(ValueError,match='before decode'):F.decode_full({'path':str(media),'sha256':F.digest(media)},tmp_path/'overlong.wav',F.time.monotonic())
        assert len(commands)==before+1 and commands[-1][0]=='ffprobe' and not (tmp_path/'overlong.wav').exists()

def test_connected_build_retains_full_tails_and_seals_before_any_model(monkeypatch,tmp_path):
    path,lanes=build_seam(monkeypatch,tmp_path);data=F.build_fixture(tmp_path/'built','ORION',acquisition_path=path)
    frozen=data['freeze'];assert frozen['status']=='fixture_sealed_before_model' and frozen['model_inference_performed'] is False
    assert all(r['frames']==12 for r in frozen['full_native_decoded_sources'].values()) and len(data['original'])==8
    assert frozen['gains']=={r:1.0 for r in F.ROLES} and frozen['input_clipping_or_limiter_applied'] is False
    assert frozen['metric_applicability']['nonvacuous_off_support'] is False and frozen['metric_applicability']['individual_kick_attack_timestamps'] is False
    assert not frozen['original_master'] and not frozen['isolated_hat_GT'] and not frozen['vocal_positive_GT']
    assert frozen['group_support']['vocals']==[] and frozen['group_support']['bass']==[[0,8]]
    for proof in data['frozen_file_proofs']:F.reprove(proof)
    assert frozen['metric_applicability']['positive_role_reconstruction_SNR']=={n:r['energy']>0 for n,r in frozen['group_references'].items()}
    assert frozen['metric_applicability']['zero_vocal_allocation_for_this_constructed_mix'] is True
    lanes['bass'][:]=0
    silent=F.build_fixture(tmp_path/'silent-bass','ORION',acquisition_path=path)['freeze']
    assert silent['group_references']['bass']['energy']==0 and silent['metric_applicability']['positive_role_reconstruction_SNR']['bass'] is False
    for value in lanes.values():value[:]=0
    lanes['kick'][:]=np.float32(.25);lanes['snare'][:]=np.float32(-.25)
    cancelled=F.build_fixture(tmp_path/'cancelled-mixture','ORION',acquisition_path=path)['freeze']
    assert cancelled['input_mix_energy']==0 and cancelled['metric_applicability']['zero_vocal_allocation_for_this_constructed_mix'] is False
    assert cancelled['metric_applicability']['positive_role_reconstruction_SNR']['kick'] is True

def test_terminal_memory_mutation_revokes_only_fixture_publication(monkeypatch,tmp_path):
    path,_=build_seam(monkeypatch,tmp_path);save=F.save_float;arrays={}
    def observed(path,audio):
        value,row,proof=save(path,audio);arrays[Path(path).name]=value;return value,row,proof
    monkeypatch.setattr(F,'save_float',observed)
    def changed_print(*args,**kwargs):arrays['reference-bass.wav'][0,0]+=np.float32(.1)
    monkeypatch.setattr('builtins.print',changed_print);work=tmp_path/'built'
    with pytest.raises(ValueError,match='memory changed'):F.build_fixture(work,'ORION',acquisition_path=path)
    assert not (work/'FIXTURE-FREEZE.json').exists() and (work/'reference-bass.wav').exists() and path.exists()

def test_file_mutation_and_stdout_failure_preserve_sources_refuse_completion(monkeypatch,tmp_path):
    path,_=build_seam(monkeypatch,tmp_path)
    def broken_print(*args,**kwargs):raise BrokenPipeError('controlled stdout failure')
    monkeypatch.setattr('builtins.print',broken_print);work=tmp_path/'built'
    with pytest.raises(BrokenPipeError):F.build_fixture(work,'ORION',acquisition_path=path)
    assert not (work/'FIXTURE-FREEZE.json').exists() and (work/'original-constructed-first30.wav').exists()
