"""Bounded coverage anomaly controls; synthetic ASR is not lyric recovery evidence."""
import copy,hashlib,importlib.util,json
from pathlib import Path
import numpy as np
import pytest
s=importlib.util.spec_from_file_location('coverage_rescan_controls',Path(__file__).with_name('coverage_rescan.py'));C=importlib.util.module_from_spec(s);s.loader.exec_module(C)
def raw():
    return {'status':'complete','source_sha256':'a'*64,'duration_seconds':120.,'source_timeline':{'frames':5292000,'sample_rate_hz':44100,'channels':2,'method':'native_decoded_frame_count'},'configuration':{'backend':'turbo-int8','language':'en','window_seconds':30,'task':'transcribe','word_timestamps':True,'temperature':0,'beam_size':3,'vocal_gate':.2},'windows':[{'start_seconds':a,'end_seconds':a+30.,'status':'transcribed_candidate','vocal_evidence':[.7]*15,'segments':[{'status':'estimated','words':[{'text':'baby','start_seconds':a+.1,'end_seconds':a+.36}]}]} for a in (0.,30.,60.,90.)]}
def prepared(tmp_path,monkeypatch):
    for n in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY'):monkeypatch.delenv(n,raising=False)
    import soundfile as sf
    code=tmp_path/'rescan-fixture.py';code.write_bytes(b'owned helper fixture');monkeypatch.setattr(C,'__file__',str(code))
    p=tmp_path/'vocal.wav';y=np.zeros((5292000,2),np.float32);y[:,0]=np.arange(len(y),dtype=np.float32)/len(y)*.25;sf.write(p,y,44100,subtype='FLOAT')
    q=raw()
    for w in q['windows']:
        if w['start_seconds']!=60.:w['segments'][0]['words']=[{'text':'held','start_seconds':w['start_seconds'],'end_seconds':w['end_seconds']}]
    q['source_sha256']=C.identity(p)['sha256'];rp=tmp_path/'full.json';rp.write_text(json.dumps(q));return p,rp,q,y

def test_anomaly_requires_sparse_words_low_union_and_high_voice_derives_contexts():
    q=raw()
    for w in q['windows'][:2]:w['segments'][0]['words'][0]['end_seconds']=w['end_seconds']
    p=C.plan(q);assert p['window']==[60.,90.] and p['contexts_seconds']==[[45.,75.],[75.,105.]] and p['accepted_word_count']==1
    assert p['candidate_window_count']==2 and p['maximum_transcription_calls']==2
    for fault in ('low_voice','instrumental','coverage','words'):
        z=copy.deepcopy(q)
        for w in z['windows']:
            if fault=='low_voice':w['vocal_evidence']=[.19]*15
            elif fault=='instrumental':w['status']='insufficient_vocal_evidence'
            elif fault=='coverage':w['segments'][0]['words'][0]['end_seconds']=w['end_seconds']
            else:w['segments'][0]['words']*=3
        assert C.plan(z)['window'] is None

def test_exact_FLOAT_contexts_two_genuine_calls_source_offsets_and_raw_preserved(tmp_path,monkeypatch):
    p,rp,q,y=prepared(tmp_path,monkeypatch);original=rp.read_bytes();seen=[]
    def transcribe(clip,out,**kw):
        import soundfile as sf
        k=len(seen);samples,rate=sf.read(clip,dtype='float32',always_2d=True);a,b=[(45,75),(75,105)][k]
        assert np.array_equal(samples,y[a*44100:b*44100]) and rate==44100
        assert kw['backend']=='turbo-int8' and kw['language']=='en' and kw['memory_mib']==3072 and 0<kw['timeout_seconds']<=600
        seen.append(str(clip));z=raw();z.update(source_sha256=C.identity(clip)['sha256'],duration_seconds=30.,source_timeline={'frames':1323000,'sample_rate_hz':44100,'channels':2,'method':'native_decoded_frame_count'})
        z['supervision']={'cleanup_complete':True};z['windows']=[{'start_seconds':0.,'end_seconds':30.,'status':'transcribed_candidate','segments':[{'status':'estimated','words':[{'text':'alternative','start_seconds':1.,'end_seconds':1.2}]}]}];out.mkdir();dest=out/'pipeline.json';z['result_path']=str(dest);dest.write_text(json.dumps(z));return z
    monkeypatch.setattr(C,'transcriber',lambda:transcribe);r=C.work(p,rp,tmp_path/'out')
    assert r['status']=='coverage_rescan_alternatives_complete' and len(seen)==2 and rp.read_bytes()==original
    assert [x['words'][0]['start_seconds'] for x in r['alternatives']]==[46.,76.]
    assert r['original_full_ASR_unchanged'] is True and r['verified_lyric_recovery'] is r['renderer_activation'] is False
    assert all(not Path(x).exists() for x in seen) and r['owned_clips_removed']==2

def test_bad_source_input_mutation_and_shared_deadline_refuse_without_false_recovery(tmp_path,monkeypatch):
    p,rp,q,y=prepared(tmp_path,monkeypatch);q['source_sha256']='b'*64;rp.write_text(json.dumps(q));calls=[]
    monkeypatch.setattr(C,'transcriber',lambda:lambda *a,**k:calls.append(1))
    r=C.work(p,rp,tmp_path/'bad');assert r['status']=='coverage_rescan_refused' and calls==[]
    q['source_sha256']=C.identity(p)['sha256'];rp.write_text(json.dumps(q))
    def mutation(*args,**kwargs):rp.write_text('{}');raise RuntimeError('private details')
    monkeypatch.setattr(C,'transcriber',lambda:mutation);r=C.work(p,rp,tmp_path/'changed')
    assert r['status']=='coverage_rescan_refused' and r['phase']=='input_readback' and r['owned_clips_removed']==1 and 'private details' not in json.dumps(r)
    for kind in ('cleanup_false','code_mutation'):
        case=tmp_path/kind;case.mkdir();vocal,full,unused,samples=prepared(case,monkeypatch)
        def rejected(clip,out,**kwargs):
            if kind=='code_mutation':Path(C.__file__).write_bytes(b'changed fixture only');raise RuntimeError('private details')
            z=raw();z.update(source_sha256=C.identity(clip)['sha256'],source_timeline={'frames':1323000,'sample_rate_hz':44100,'channels':2,'method':'native_decoded_frame_count'},supervision={'cleanup_complete':False})
            out.mkdir();dest=out/'pipeline.json';z['result_path']=str(dest);dest.write_text(json.dumps(z));return z
        monkeypatch.setattr(C,'transcriber',lambda:rejected);r=C.work(vocal,full,case/'out')
        assert r['status']=='coverage_rescan_refused' and r['owned_clips_removed']==1
        assert r['phase']==('input_readback' if kind=='code_mutation' else 'genuine_gated_context_transcription')
    q['source_sha256']=C.identity(p)['sha256'];rp.write_text(json.dumps(q));ticks=iter([0.,601.,602.]);monkeypatch.setattr(C,'clock',lambda:next(ticks,603.))
    r=C.work(p,rp,tmp_path/'late');assert r['status']=='coverage_rescan_refused' and r['phase']=='shared_deadline' and not list((tmp_path/'late').glob('clip-*.wav'))

def test_overlapping_words_use_union_and_clipped_contexts_never_invent_time():
    q=raw()
    for w in q['windows'][1:]:w['segments'][0]['words']=[{'text':'held','start_seconds':w['start_seconds'],'end_seconds':w['end_seconds']}]
    q['windows'][0]['segments'][0]['words']=[{'text':'a','start_seconds':0.,'end_seconds':.2},{'text':'b','start_seconds':.1,'end_seconds':.3}]
    p=C.plan(q);assert p['word_coverage_seconds']==pytest.approx(.3) and p['contexts_seconds']==[[0.,15.],[15.,45.]]
    q['windows'][0]['vocal_evidence'][0]=float('nan')
    with pytest.raises(ValueError):C.plan(q)
