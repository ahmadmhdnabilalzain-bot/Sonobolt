"""One sparse/high-voice-window rescan; alternatives never replace full ASR."""
import argparse,hashlib,json,math,os,time
from pathlib import Path
clock=time.monotonic
FALSE={'verified_lyric_recovery':False,'renderer_activation':False,'physical_cue_activation':False,'musical_acceptance':False}
def need(v):
    if not v:raise ValueError('coverage_rescan_binding_invalid')
def identity(p):
    with Path(p).open('rb') as f:return {'bytes':Path(p).stat().st_size,'sha256':hashlib.file_digest(f,'sha256').hexdigest()}
def read(p):
    p=Path(p);need(not p.is_symlink() and p.stat().st_size<=16*1024**2);q=json.loads(p.read_bytes());need(type(q) is dict);return q
def save(p,v):
    with Path(p).open('x',encoding='utf8',newline='\n') as f:json.dump(v,f,indent=2,allow_nan=False);f.write('\n')
def transcriber():
    from djai.lyrics import transcribe
    return transcribe
def accepted(w):
    rows=[];a,b=w['start_seconds'],w['end_seconds']
    if w['status']!='transcribed_candidate':return rows
    for s in w.get('segments',[]):
        if s.get('status','estimated')!='estimated':continue
        for word in s.get('words',[]):
            x,y=word['start_seconds'],word['end_seconds']
            need(type(word['text']) is str and all(type(v) in (int,float) and math.isfinite(v) for v in (x,y)) and a<=x<y<=b+.000001)
            if word['text'].strip():rows.append({'text':word['text'],'start_seconds':x,'end_seconds':y})
    return rows
def union_seconds(words):
    total=0.;end=-1.
    for x in sorted(words,key=lambda v:v['start_seconds']):
        a,b=x['start_seconds'],x['end_seconds'];total+=max(0.,b-max(a,end));end=max(end,b)
    return total
def plan(raw):
    need(raw.get('status')=='complete');c=raw['configuration'];t=raw['source_timeline']
    need(c['backend']=='turbo-int8' and c['language']=='en' and c['task']=='transcribe' and c['window_seconds']==30 and c['word_timestamps'] is True and c['temperature']==0 and c['beam_size']==3)
    gate=c['vocal_gate'];need(type(gate) in (int,float) and math.isfinite(gate) and 0<=gate<=1)
    need(type(t['frames']) is int and t['frames']>0 and type(t['sample_rate_hz']) is int and t['sample_rate_hz']==44100 and t['channels']==2 and t['method']=='native_decoded_frame_count')
    duration=t['frames']/44100;candidates=[];previous=0.
    need(type(raw['windows']) is list and 0<len(raw['windows'])<=10000 and abs(raw['duration_seconds']-duration)<=.000001)
    for w in raw['windows']:
        a,b=w['start_seconds'],w['end_seconds'];need(all(type(v) in (int,float) and math.isfinite(v) for v in (a,b)) and 0<=a<b<=duration+.000001 and abs(a-previous)<=.000001);previous=b
        words=accepted(w);scores=w.get('vocal_evidence',[]);need(type(scores) is list and all(type(v) in (int,float) and math.isfinite(v) and 0<=v<=1 for v in scores))
        covered=union_seconds(words)
        if w['status']=='transcribed_candidate' and len(words)<=2 and covered/(b-a)<.05 and scores and sum(v>=gate for v in scores)*2>=len(scores):
            width=b-a;candidates.append({'window':[a,b],'accepted_word_count':len(words),'word_coverage_seconds':covered,'high_voice_bins':sum(v>=gate for v in scores),'voice_bin_count':len(scores),'contexts_seconds':[[max(0.,a-width/2),min(duration,a+width/2)],[max(0.,b-width/2),min(duration,b+width/2)]]})
    need(abs(previous-duration)<=.000001)
    return {**(candidates[0] if candidates else {'window':None,'contexts_seconds':[]}), 'candidate_window_count':len(candidates),'maximum_transcription_calls':2,'anomaly_is_not_missing_lyrics_proof':True}
def work(common_vocal_path,full_raw_ASR_path,output_root):
    import soundfile as sf
    import numpy as np
    started=clock();root=Path(output_root).absolute();source=Path(common_vocal_path);raw_path=Path(full_raw_ASR_path);clips=[];alternatives=[];phase='admission';outcome=None;before={};removed=0
    need(not any(os.environ.get(k) for k in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY')))
    need(not root.exists() and not root.is_symlink() and not source.is_symlink() and not raw_path.is_symlink())
    need(not source.resolve().is_relative_to(root.resolve()) and not raw_path.resolve().is_relative_to(root.resolve()));root.mkdir(parents=True)
    def remaining():
        value=600-(clock()-started);need(value>0);return value
    try:
        before={source:identity(source),raw_path:identity(raw_path),Path(__file__):identity(__file__)};raw=read(raw_path);selection=plan(raw);info=sf.info(source);t=raw['source_timeline']
        need(before[source]['sha256']==raw['source_sha256'] and info.frames==t['frames'] and info.samplerate==44100 and info.channels==2 and info.subtype=='FLOAT')
        save(root/'RESCAN-PLAN.json',selection);phase='contexts'
        for i,(a,b) in enumerate(selection['contexts_seconds']):
            remaining();start,end=round(a*44100),round(b*44100);need(0<=start<end<=info.frames)
            with sf.SoundFile(source) as f:f.seek(start);samples=f.read(end-start,dtype='float32',always_2d=True)
            need(samples.shape==(end-start,2) and np.isfinite(samples).all());clip=root/('clip-%02d.wav'%(i+1));need(not clip.exists() and not clip.is_symlink())
            sf.write(clip,samples,44100,subtype='FLOAT');clip_identity=identity(clip);clips.append((clip,clip_identity));decoded,rate=sf.read(clip,dtype='float32',always_2d=True);need(rate==44100 and np.array_equal(decoded,samples))
            phase='genuine_gated_context_transcription';result=transcriber()(clip,root/('transcription-%02d'%(i+1)),backend='turbo-int8',language='en',timeout_seconds=remaining(),memory_mib=3072)
            remaining();result_path=Path(result['result_path']);before[result_path]=identity(result_path);need(read(result_path)==result and result['status']=='complete' and result['source_sha256']==clip_identity['sha256'] and result.get('supervision',{}).get('cleanup_complete') is True)
            ct=result['source_timeline'];need(ct['frames']==end-start and ct['sample_rate_hz']==44100 and ct['channels']==2 and ct['method']=='native_decoded_frame_count' and result['configuration']==raw['configuration'])
            lifted=[]
            for w in result['windows']:
                for word in accepted(w):
                    need(0<=word['start_seconds']<word['end_seconds']<=(end-start)/44100+.000001)
                    lifted.append({**word,'start_seconds':word['start_seconds']+start/44100,'end_seconds':word['end_seconds']+start/44100})
            saved=root/('CLIP-%02d-ASR.json'%(i+1));save(saved,result)
            alternatives.append({'clip_identity':clip_identity,'source_offset_frames':start,'source_end_frame_exclusive':end,'source_pcm_clip_exact':True,'raw_result_identity':identity(saved),'public_pipeline_identity':identity(result_path),'words':lifted,'estimated_words_not_verified_recovery':True})
        outcome={'status':'coverage_rescan_alternatives_complete' if alternatives else 'coverage_rescan_no_eligible_window','selection':selection,'alternatives':alternatives,'original_source_identity':before[source],'full_raw_ASR_identity':before[raw_path],'source_native_frames':info.frames,'sample_rate_hz':44100,**FALSE}
    except Exception as error:outcome={'status':'coverage_rescan_refused','phase':phase,'exception_type':type(error).__name__,'private_exception_content_copied':False,**FALSE}
    finally:
        try:need(all(identity(p)==v for p,v in before.items()));unchanged=True
        except Exception:unchanged=False;outcome={'status':'coverage_rescan_refused','phase':'input_readback',**FALSE}
        try:
            for p,v in clips:need(not p.is_symlink() and p.parent==root and p.resolve().parent==root.resolve() and identity(p)==v)
            for p,v in clips:p.unlink();removed+=1
        except Exception:outcome={'status':'coverage_rescan_refused','phase':'clip_cleanup',**FALSE}
    if clock()-started>=600:outcome={'status':'coverage_rescan_refused','phase':'shared_deadline',**FALSE}
    outcome.update(original_full_ASR_unchanged=unchanged,owned_clips_removed=removed);save(root/'COVERAGE-RESCAN-RESULT.json',outcome);return outcome
def main():
    p=argparse.ArgumentParser();p.add_argument('--vocal',type=Path,required=True);p.add_argument('--lyrics',type=Path,required=True);p.add_argument('--work-root',type=Path,required=True);a=p.parse_args()
    try:r=work(a.vocal,a.lyrics,a.work_root)
    except Exception as error:r={'status':'coverage_rescan_refused','phase':'admission','exception_type':type(error).__name__,**FALSE}
    print(json.dumps({'status':r['status'],'rescan_count':len(r.get('alternatives',[])),**FALSE},allow_nan=False));return 0 if r['status'] in ('coverage_rescan_alternatives_complete','coverage_rescan_no_eligible_window') else 1
if __name__=='__main__':raise SystemExit(main())
