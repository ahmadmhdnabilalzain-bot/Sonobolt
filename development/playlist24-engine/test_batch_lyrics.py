"""Serial software orchestration; no actual ASR or resource-guard execution."""
import hashlib
import importlib.util
import json
from pathlib import Path
import pytest
s=importlib.util.spec_from_file_location('batch_lyrics_controls',Path(__file__).with_name('batch_lyrics.py'));C=importlib.util.module_from_spec(s);s.loader.exec_module(C)
def put(p,q):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(q),encoding='utf8')
def setup(tmp_path,monkeypatch):
    for name in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY'):monkeypatch.delenv(name,raising=False)
    pins={'schema':'playlist24-original-source-pins-v1','files':[{'order':n,'bytes':10+n,'sha256':hashlib.sha256(str(n).encode()).hexdigest()} for n in range(1,31)]}
    expected=tmp_path/'expected.json';index=tmp_path/'references/index.json';put(expected,pins)
    refs={'schema':'playlist24-labelled-reference-index-v1','files':[{'order':n,'original_sha256':pins['files'][n-1]['sha256'],'descriptor_path':None,'descriptor_sha256':None} for n in (3,11,13)]};put(index,refs)
    calls=[];cleanups=[];flags={}
    def guarded(args,repo):
        order=int(args[args.index('--order')+1]);case=Path(args[args.index('--work-root')+1]);calls.append(order);case.mkdir()
        (case/'analysis/common').mkdir(parents=True);(case/'analysis/common/vocals.wav').write_bytes(b'owned buffer')
        if order in flags.get('failed',[]):return 1
        raw=case/'transcription/job/lyrics.json';put(raw,{'status':'complete','source_sha256':'b'*64});pin=C.G.identity(raw)
        q={'status':'full_song_ASR_complete_alignment_unavailable','order':order,'original_source':{k:pins['files'][order-1][k] for k in ('bytes','sha256')},
            'transcription_result_path':str(raw),'transcription_identity':pin,'analysis_complete':False,'render_authorized':False,'musical_acceptance':False,'professional_audio_review_passed':False}
        if flags.get('wrong_original'):q['original_source']['sha256']='0'*64
        put(case/'GENERIC-LYRICS-RESULT.json',q)
        if flags.get('raw_mutation'):raw.write_text('{}')
        return 0
    def cleanup(case):
        cleanups.append(Path(case).name);p=Path(case)/'analysis/common/vocals.wav'
        if p.exists():p.unlink()
        return []
    monkeypatch.setattr(C,'guarded',guarded);monkeypatch.setattr(C,'cleanup',cleanup)
    return expected,index,refs,calls,cleanups,flags

def test_serial_success_and_refusals_are_all_retained_with_raw_asr(tmp_path,monkeypatch):
    expected,index,refs,calls,cleanups,flags=setup(tmp_path,monkeypatch);flags['failed']=[11]
    q=C.run_batch(tmp_path/'artifact',expected,index,tmp_path/'out',orders=[3,11,13])
    assert calls==[3,11,13] and cleanups==['03','11','13'] and q['ASR_completed']==2 and q['refused']==1
    assert q['status']=='completed_with_refusals' and q['render_authorized'] is False
    assert (tmp_path/'out/03/transcription/job/lyrics.json').exists() and (tmp_path/'out/11/CASE-LYRICS-RESULT.json').exists()
    assert not any((tmp_path/'out').glob('*/analysis/common/*.wav'))

def test_bad_order_source_index_and_descriptor_boundaries_refuse_before_guard(tmp_path,monkeypatch):
    for fault in ('duplicate','source','traversal','hash'):
        root=tmp_path/fault;root.mkdir();expected,index,refs,calls,cleanups,flags=setup(root,monkeypatch);orders=[3,3] if fault=='duplicate' else [3]
        if fault=='source':refs['files'][0]['original_sha256']='0'*64
        elif fault=='traversal':refs['files'][0].update(descriptor_path='../other.json',descriptor_sha256='a'*64)
        elif fault=='hash':
            put(index.parent/'03.json',{});refs['files'][0].update(descriptor_path='03.json',descriptor_sha256='a'*64)
        put(index,refs)
        with pytest.raises(ValueError):C.run_batch(root/'artifact',expected,index,root/'out',orders=orders)
        assert calls==[]

def test_guard_success_cannot_admit_wrong_original_or_mutated_raw_asr(tmp_path,monkeypatch):
    for fault in ('wrong_original','raw_mutation'):
        root=tmp_path/fault;root.mkdir();expected,index,refs,calls,cleanups,flags=setup(root,monkeypatch);flags[fault]=True
        q=C.run_batch(root/'artifact',expected,index,root/'out',orders=[3])
        assert q['ASR_completed']==0 and q['refused']==1 and cleanups==['03']

def test_real_guard_command_uses_original_supervisor_and_fixed_limits(monkeypatch):
    observed=[]
    def run(command,**kwargs):observed.append((command,kwargs));return type('Result',(),{'returncode':7})()
    monkeypatch.setattr(C.subprocess,'run',run)
    assert C.guarded(['development/playlist24-engine/generic_lyrics.py','--order','3'],Path('/owned/repo'))==7
    command,kwargs=observed[0]
    assert command[2]=='scripts/run_guarded_check.py' and command[3:6]==['--minimum-launch-mib','1536','--']
    assert command[-2:]==['--order','3'] and kwargs['check'] is False
    monkeypatch.setattr(C.sys,'argv',['batch_lyrics.py','--artifact-root','/artifact','--expected-sources','/pins','--references','/refs','--work-root','/out','--orders','3'])
    for status,code in (('completed',0),('completed_with_refusals',2),('batch_input_changed',2)):
        monkeypatch.setattr(C,'run_batch',lambda *a,**k:{'status':status})
        assert C.main()==code
