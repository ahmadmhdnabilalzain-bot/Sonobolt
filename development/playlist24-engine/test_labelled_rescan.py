"""Shifted-context software controls, not evidence of actual lyric recovery."""
import copy
import hashlib
import json
from pathlib import Path
import numpy as np
import pytest
import labelled_rescan as C
import test_generic_lyrics as T

def raw():
    return {'configuration':{'backend':'turbo-int8','language':None,'window_seconds':30,'task':'transcribe','word_timestamps':True,'temperature':0,'beam_size':3,'vocal_gate':.2},'source_timeline':{'frames':120*44100,'sample_rate_hz':44100,'channels':2},'windows':[{'start_seconds':a,'end_seconds':a+30,'status':'transcribed_candidate','vocal_evidence':[.8]} for a in (0,30,60,90)]}
def alignment():return {'sections':[{'section_id':'intro','label':'intro','selected_candidate':{}},{'section_id':'verse','label':'verse','status':'unresolved','selected_candidate':None}],'line_matches':[{'section_index':1,'start_word_interval_frames':[70*44100,71*44100]}]}
def setup(tmp_path,monkeypatch):
    x=T.setup(tmp_path,monkeypatch);monkeypatch.setattr(C,'G',T.C);x.run();old=tmp_path/'out';q=T.C.read(old/'GENERIC-LYRICS-RESULT.json');rp=next((old/'transcription').rglob('lyrics.json'));r=T.C.read(rp);r['configuration']=raw()['configuration'];r['windows'][0]['vocal_evidence']=[.9];T.put(rp,r);q['transcription_identity']=T.C.identity(rp)
    reference=tmp_path/'reference.json';T.put(reference,{'schema':'labelled_lyric_reference_v1','reference_id':'toy','source_url':'https://example.org/labels','sections':[{'section_id':'verse','label':'verse','occurrence':1,'lines':[{'line_number':1,'token_count':2,'normalized_tokens_sha256':hashlib.sha256(b'recovered opening').hexdigest()}]}]})
    a={'original_source':dict(q['original_source'],native_frames=480000,sample_rate_hz=48000),'vocal_source':dict(q['vocal_stem_source'],frames=441000,sample_rate_hz=44100),'reference':{'descriptor_canonical_sha256':T.C.matcher().canonical(T.C.read(reference))},'sections':[{'section_id':'verse','label':'verse','status':'unresolved','selected_candidate':None}],'line_matches':[]};T.put(old/'SECTION-ALIGNMENT.json',a);q.update(section_alignment_identity=T.C.identity(old/'SECTION-ALIGNMENT.json'),descriptor_identity=T.C.identity(reference),status='full_song_ASR_complete_labelled_candidates');T.put(old/'GENERIC-LYRICS-RESULT.json',q)
    calls=[];flags={}
    def clip(source,destination,start,end):destination.write_bytes(f'fake FLOAT {start}:{end}'.encode());return T.C.identity(destination)
    def transcribe(path,out,**kw):
        calls.append(kw);assert kw['language'] is None and kw['backend']=='turbo-int8' and kw['memory_mib']==3072 and 0<kw['timeout_seconds']<=600
        z=copy.deepcopy(r);z.update(source_sha256=T.C.identity(path)['sha256'],duration_seconds=5.,source_timeline={'frames':220500,'sample_rate_hz':44100,'channels':2,'method':'native_decoded_frame_count'},supervision={'cleanup_complete':not flags.get('bad_cleanup',False)})
        z['windows']=[{'start_seconds':0.,'end_seconds':5.,'status':'transcribed_candidate','segments':[{'status':'estimated','start_seconds':1.,'end_seconds':2.,'words':[{'text':'recovered opening','start_seconds':1.,'end_seconds':2.}]}]}];out.mkdir();p=out/'lyrics.json';z['result_path']=str(p);T.put(p,z)
        if flags.get('mutate'):rp.write_bytes(b'changed original ASR')
        return z
    monkeypatch.setattr(C,'make_clip',clip);monkeypatch.setattr(T.C,'transcriber',lambda:transcribe)
    return x,old,reference,rp,calls,flags,lambda name:C.work(x.artifact,x.expected,old,reference,tmp_path/name,order=19)

def test_first_main_phase_plan_auto_language_bounded_and_no_phase_is_a_cue():
    r=raw();a=alignment();p=C.plan(r,a);assert p['contexts_frames']==[[5*44100,35*44100],[15*44100,45*44100],[45*44100,75*44100],[65*44100,95*44100],[75*44100,105*44100]]
    assert p['maximum_transcription_calls']==5 and p['probe_offsets_are_cues'] is False
    a['sections'][1].update(status='estimated',selected_candidate={'start':1},candidates=[{'start':1}]);assert C.plan(r,a)['contexts_frames']==[]
    r=raw();r['windows'][0]['status']='insufficient_vocal_evidence';r['windows'][0]['vocal_evidence']=[.01];assert C.plan(r,alignment())['contexts_frames'][0][0]==35*44100

def test_full_and_shifted_results_remain_separate_and_match_opening(tmp_path,monkeypatch):
    x,old,ref,rp,calls,flags,run=setup(tmp_path,monkeypatch);before=rp.read_bytes();q=run('rescan');a=T.C.read(tmp_path/'rescan/SECTION-ALIGNMENT.json')
    assert q['status']=='labelled_rescan_complete' and len(calls)==1 and rp.read_bytes()==before and q['original_full_ASR_unchanged'] is True
    assert a['sections'][0]['selected_candidate']['start_word_interval_seconds']==[6.,7.] and q['analysis_count']==2
    assert q['verified_lyric_recovery'] is q['renderer_activation'] is False and x.cleanups==[True,True] and not list((tmp_path/'rescan').glob('clip-*.wav'))
    p=old/'SECTION-ALIGNMENT.json';saved=T.C.read(p);saved['sections'][0].update(status='estimated',selected_candidate={'start':1},candidates=[{'start':1}]);T.put(p,saved);p=old/'GENERIC-LYRICS-RESULT.json';prior=T.C.read(p);prior['section_alignment_identity']=T.C.identity(old/'SECTION-ALIGNMENT.json');T.put(p,prior);q=run('skip');assert len(calls)==1 and T.C.read(tmp_path/'skip/SECTION-ALIGNMENT.json')==saved and q['analysis_count']==1

def test_source_clock_cleanup_and_mutation_refuse_without_replacing_full_ASR(tmp_path,monkeypatch):
    for fault in ('source','clock','bad_cleanup','mutate'):
        d=tmp_path/fault;d.mkdir();x,old,ref,rp,calls,flags,run=setup(d,monkeypatch)
        if fault in ('source','clock'):
            p=old/'GENERIC-LYRICS-RESULT.json';q=T.C.read(p);q['vocal_stem_source']['sha256']='0'*64 if fault=='source' else q['vocal_stem_source']['sha256'];q['shared_native_frames']+=int(fault=='clock');T.put(p,q)
        else:flags[fault]=True
        q=run('refused');assert q['status']=='labelled_rescan_refused' and not (d/'refused/SECTION-ALIGNMENT.json').exists() and x.cleanups[-1] is True
        if fault in ('source','clock'):assert calls==[]
        if fault=='mutate':assert q['phase']=='input_readback'

def test_clip_roundtrip_exact_pcm_geometry_and_overrun_rejection(tmp_path):
    import soundfile as sf
    source=tmp_path/'vocal.wav';samples=np.arange(12000,dtype=np.float32).reshape(-1,2)/24000;sf.write(source,samples,44100,subtype='FLOAT');clip=tmp_path/'clip.wav'
    pin=C.make_clip(source,clip,700,5000);decoded,rate=sf.read(clip,dtype='float32',always_2d=True);assert np.array_equal(decoded,samples[700:5000]) and rate==44100 and pin==C.G.identity(clip)
    with pytest.raises(ValueError):C.make_clip(source,tmp_path/'bad.wav',5000,7000)

def test_public_pipeline_identity_is_selected_instead_of_different_worker_lyrics(tmp_path,monkeypatch):
    x,old,ref,worker,calls,flags,run=setup(tmp_path,monkeypatch);worker_before=C.G.identity(worker);returned=C.G.read(worker);pipeline=worker.with_name('pipeline-controlled.json');returned.update(result_path=str(pipeline),public_pipeline_enrichment=True);T.put(pipeline,returned)
    p=old/'GENERIC-LYRICS-RESULT.json';q=C.G.read(p);q['transcription_identity']=C.G.identity(pipeline);q['transcription_result_path']='Z:/previous-run/pipeline-controlled.json';T.put(p,q)
    result=run('pipeline');assert result['status']=='labelled_rescan_complete' and result['full_ASR_identity']==C.G.identity(pipeline)!=worker_before and C.G.identity(worker)==worker_before
    assert C.retained_raw(old,q['transcription_identity'])==pipeline
    body=pipeline.read_bytes();pipeline.unlink()
    with pytest.raises(ValueError):C.retained_raw(old,q['transcription_identity'])
    pipeline.write_bytes(body);pipeline.with_name('duplicate.json').write_bytes(body)
    with pytest.raises(ValueError):C.retained_raw(old,q['transcription_identity'])
