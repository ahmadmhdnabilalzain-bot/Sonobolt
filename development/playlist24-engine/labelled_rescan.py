"""Unprompted shifted contexts for an unresolved first labelled main section."""
import argparse
import math
import os
from pathlib import Path
import time
import generic_lyrics as G

FALSE={'verified_lyric_recovery':False,'renderer_activation':False,'physical_cue_activation':False,'musical_acceptance':False,'professional_audio_review_passed':False}
def plan(raw,alignment,*,head_only=False):
    G.require(type(head_only) is bool)
    c=raw['configuration'];G.require(c['backend']=='turbo-int8' and c['language'] is None and c['task']=='transcribe' and c['window_seconds']==30 and c['word_timestamps'] is True and c['temperature']==0 and c['beam_size']==3)
    gate=c['vocal_gate'];G.require(type(gate) in (int,float) and math.isfinite(gate) and 0<=gate<=1)
    main=[(i,s) for i,s in enumerate(alignment['sections']) if s['label'] in ('verse','chorus','prechorus','refrain')];G.require(main);i,s=main[0]
    result={'first_main_section_id':s['section_id'],'maximum_transcription_calls':1 if head_only else 5,'probe_offsets_are_cues':False,'contexts_frames':[],'first_main_already_selected':s.get('selected_candidate') is not None,'head_context_frames':None,'head_context_requires_fresh_public_gate':True,'head_only':head_only}
    if result['first_main_already_selected']:G.require(s['status']=='estimated' and type(s['selected_candidate']) is dict and s['selected_candidate'] in s['candidates']);return result
    G.require(s.get('status')=='unresolved');frames=raw['source_timeline']['frames'];G.require(type(frames) is int and 0<frames<=600*44100);bases=[]
    for w in raw['windows']:
        scores=w.get('vocal_evidence',[]);G.require(type(scores) is list and all(type(v) in (int,float) and math.isfinite(v) and 0<=v<=1 for v in scores))
        if w['status']=='transcribed_candidate' and any(v>=gate for v in scores):bases.append(round(w['start_seconds']*44100));break
    starts=[base+shift*44100 for base in bases for shift in (5,15)]
    hits=[h['start_word_interval_frames'][0] for h in alignment.get('line_matches',[]) if h['section_index']==i]
    if hits:
        G.require(all(type(v) is int and 0<=v<frames for v in hits));base=min(hits)//(30*44100)*(30*44100);starts.extend(base+shift*44100 for shift in (-15,5,15))
    end=min(15*44100,frames)
    if (bases or hits) and end>=5*44100 and [0,end]!=[round(raw['windows'][0]['start_seconds']*44100),round(raw['windows'][0]['end_seconds']*44100)]:
        result['head_context_frames']=[0,end];result['contexts_frames'].append([0,end])
    if head_only:return result
    for start in starts:
        start=max(0,min(frames,start));end=min(frames,start+30*44100)
        if len(result['contexts_frames'])<5 and start%(30*44100) and end-start>=5*44100 and [start,end] not in result['contexts_frames']:result['contexts_frames'].append([start,end])
    G.require(len(result['contexts_frames'])<=5);return result
def inside(path,root):
    p=Path(path);root=Path(root).absolute();G.require(p.is_file() and p.resolve(strict=True).is_relative_to(root.resolve(strict=True)) and all(not a.is_symlink() for a in (p,*p.parents) if a.is_relative_to(root)));return p
def retained_raw(case,pin):
    paths=[inside(p,case) for p in (case/'transcription').rglob('*.json')];paths=[p for p in paths if G.identity(p)==pin];G.require(len(paths)==1);return paths[0]
def same_configuration(raw,result):
    old,new=raw['configuration'],result['configuration']
    if new==old:return True
    if old.get('runtime_reported_compute_type') not in ('int8','int8_float32') or 'runtime_reported_compute_type' not in new or new['runtime_reported_compute_type'] is not None:return False
    if {k:v for k,v in old.items()if k!='runtime_reported_compute_type'}!={k:v for k,v in new.items()if k!='runtime_reported_compute_type'}:return False
    windows=result['windows']
    return type(windows) is list and bool(windows) and all(w['status'] in ('silence','not_attempted_low_vocal_evidence') and w.get('segments')==[] and (w['status']=='silence' or type(w.get('vocal_evidence')) is list and all(type(v) in (int,float) and math.isfinite(v) and 0<=v<old['vocal_gate'] for v in w['vocal_evidence']))for w in windows)
def make_clip(source,destination,start,end):
    import numpy as np
    import soundfile as sf
    G.require(type(start) is int and type(end) is int and 0<=start<end and not destination.exists() and not destination.is_symlink())
    with sf.SoundFile(source) as f:
        G.require(f.samplerate==44100 and f.channels==2 and f.subtype=='FLOAT' and end<=f.frames);f.seek(start);samples=f.read(end-start,dtype='float32',always_2d=True)
    G.require(samples.shape==(end-start,2) and np.isfinite(samples).all());sf.write(destination,samples,44100,subtype='FLOAT');decoded,rate=sf.read(destination,dtype='float32',always_2d=True);G.require(rate==44100 and np.array_equal(decoded,samples));return G.identity(destination)
def work(artifact_root,expected_sources,asr_case,reference,work_root,*,order,head_only=False):
    started=time.monotonic();G.require(not any(os.environ.get(k) for k in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY')) and type(order) is int and 1<=order<=30)
    old=Path(asr_case).absolute();ref=Path(reference).absolute();expected=Path(expected_sources).absolute();pins=G.read(expected);G.require(pins.get('schema')=='playlist24-original-source-pins-v1');rows=pins['files'];G.require(all(type(r['order']) is int for r in rows) and len({r['order'] for r in rows})==len(rows));selected=[r for r in rows if r['order']==order];G.require(len(selected)==1);original={k:selected[0][k] for k in ('bytes','sha256')}
    qp=inside(old/'GENERIC-LYRICS-RESULT.json',old);ap=inside(old/'SECTION-ALIGNMENT.json',old);np=inside(old/'analysis/common/NORMALIZATION-RESULT.json',old);q,a,n=(G.read(p) for p in (qp,ap,np))
    L,N,B,E=(G.local(name) for name in ('launch','normalize','batch_render','entry_lyrics'));F=G.matcher();before={p:G.identity(p) for p in (expected,ref,qp,ap,np,Path(__file__),Path(G.__file__),*(Path(m.__file__) for m in (L,N,B,E,F)))}
    root=Path(work_root).absolute();G.require(not root.exists() and not root.is_symlink() and all(not root.resolve().is_relative_to(Path(p).resolve()) for p in (artifact_root,old)));root.mkdir(parents=True);phase='source_binding';clips=[];alternatives=[];alignment=None;outcome=None;unchanged=False;fresh_pin=None
    def remaining():value=600-(time.monotonic()-started);G.require(value>0);return value
    def refuse(where,error=None):return {'status':'labelled_rescan_refused','order':order,'original_source':original,'phase':where,'exception_type':None if error is None else type(error).__name__,**FALSE}
    try:
        G.require(q['status']=='full_song_ASR_complete_labelled_candidates' and q['order']==order and q['original_source']==original and before[ap]==q['section_alignment_identity'] and before[np]==q['normalization_identity'] and before[ref]==q['descriptor_identity'])
        G.require(q['genuine_public_vocal_gate_used'] is True and q['ASR_prompt_supplied'] is False and q['all_observed_inputs_unchanged_before_cleanup'] is True and n['schema']=='playlist24-common-rate-admission-v1' and n['status']=='seven_common_rate_files_equal_length')
        rp=retained_raw(old,q['transcription_identity']);before[rp]=G.identity(rp);raw=G.read(rp);frames=q['shared_native_frames'];vocal=q['vocal_stem_source'];native=q['original_native_geometry'];reference_doc=G.read(ref)
        G.require(type(frames) is int and 0<frames<=600*44100 and q['sample_rate_hz']==44100 and n['common_frames']==frames and n['files']['source']['input_identity']==original and n['files']['vocals']['output_identity']==vocal and raw['supervision']['cleanup_complete'] is True)
        G.require(q['seven_common_identities']=={role:n['files'][role]['output_identity'] for role in G.ROLES} and all(type(native[k]) is int and native[k]>0 and native[k]==n['files']['source']['native_geometry'][k] for k in ('frames','sample_rate_hz','channels')))
        G.require(n['sample_rate_hz']==44100 and n['channels']==native['channels']==2 and a['original_source']['native_frames']==native['frames'] and a['original_source']['sample_rate_hz']==native['sample_rate_hz'] and all(type(n['files'][r]['common_geometry'][k]) is int and n['files'][r]['common_geometry'][k]==v for r in G.ROLES for k,v in (('frames',frames),('sample_rate_hz',44100),('channels',2))))
        G.require({k:a['original_source'][k] for k in ('bytes','sha256')}==original and a['vocal_source']==dict(vocal,frames=frames,sample_rate_hz=44100) and a['reference']['descriptor_canonical_sha256']==F.canonical(reference_doc))
        G.require(all(type(raw['source_timeline'][k]) is int for k in ('frames','sample_rate_hz','channels')));E.accepted_tokens(raw,vocal['sha256'],frames);selection=plan(raw,a,head_only=head_only);G.save(root/'RESCAN-PLAN.json',selection)
        analyses=[{'id':'full','kind':'full','raw_bytes':rp.read_bytes(),'raw_identity':before[rp],'source_identity':vocal,'frames':frames,'offset_frames':0}]
        if selection['contexts_frames']:
            phase='restore_normalize';remaining();manifest,recovery=L.restore_saved_stems(artifact_root,root/'analysis',order=order,expected_source_sha256=original['sha256'],expected_source_bytes=original['bytes']);before[manifest]=G.identity(manifest);saved=G.read(manifest)
            G.require(set(saved['files'])==set(G.ROLES));fresh=N.normalize(manifest,root/'analysis/common');G.require(fresh['common_frames']==frames and fresh['sample_rate_hz']==n['sample_rate_hz']==44100 and fresh['channels']==n['channels']==2 and fresh['status']==n['status']=='seven_common_rate_files_equal_length')
            for role in G.ROLES:
                p=inside(root/'analysis'/(role+'.mp3'),root);w=inside(root/'analysis/common'/(role+'.wav'),root);before[p]=G.identity(p);before[w]=G.identity(w)
                G.require(before[p]==fresh['files'][role]['input_identity']==n['files'][role]['input_identity'] and before[w]==fresh['files'][role]['output_identity']==n['files'][role]['output_identity'])
                G.require(all(fresh['files'][role][kind][key]==n['files'][role][kind][key] for kind in ('native_geometry','common_geometry') for key in ('frames','sample_rate_hz','channels')))
            G.require(fresh['files']['source']['input_identity']==original)
            current=root/'analysis/common/NORMALIZATION-RESULT.json';G.require(G.read(current)==fresh);before[current]=G.identity(current);fresh_pin=before[current]
            for i,(start,end) in enumerate(selection['contexts_frames'],1):
                phase='exact_context_clip';remaining();clip=root/f'clip-{i:02d}.wav';pin=make_clip(root/'analysis/common/vocals.wav',clip,start,end);clips.append((clip,pin))
                phase='genuine_gated_transcription';result=G.transcriber()(clip,root/f'transcription-{i:02d}',backend='turbo-int8',language=None,timeout_seconds=remaining(),memory_mib=3072);remaining();result_path=inside(result['result_path'],root/f'transcription-{i:02d}');before[result_path]=G.identity(result_path)
                G.require(G.read(result_path)==result and same_configuration(raw,result) and result.get('supervision',{}).get('cleanup_complete') is True and all(type(result['source_timeline'][k]) is int for k in ('frames','sample_rate_hz','channels')));E.accepted_tokens(result,pin['sha256'],end-start)
                output=root/f'CLIP-{i:02d}-ASR.json';G.save(output,result);before[output]=G.identity(output);analyses.append({'id':f'context-{i:02d}','kind':'clip','raw_bytes':output.read_bytes(),'raw_identity':before[output],'source_identity':pin,'frames':end-start,'offset_frames':start})
                alternatives.append({'raw_report_identity':before[output],'clip_identity':pin,'source_offset_frames':start,'source_end_frame_exclusive':end,'source_pcm_clip_exact':True})
        phase='labelled_crossmatch';remaining();alignment=a if selection['first_main_already_selected'] else F.match_labelled(reference_doc,analyses,original_source=dict(original,native_frames=native['frames'],sample_rate_hz=native['sample_rate_hz']),vocal_source=dict(vocal,frames=frames,sample_rate_hz=44100))
        outcome={'status':'labelled_rescan_complete' if alternatives else 'labelled_rescan_not_needed_or_no_gated_context','order':order,'original_source':original,'vocal_stem_source':vocal,'full_ASR_identity':before[rp],'reference_identity':before[ref],'retained_normalization_identity':before[np],'fresh_normalization_identity':fresh_pin,'analysis_count':len(analyses),'selection':selection,'alternatives':alternatives,**FALSE}
    except Exception as error:outcome=refuse(phase,error)
    finally:
        try:G.require(all(G.identity(p)==pin for p,pin in before.items()));unchanged=True
        except Exception:outcome=refuse('input_readback')
        try:
            for p,pin in clips:G.require(not p.is_symlink() and p.parent==root and G.identity(p)==pin)
            for p,pin in clips:p.unlink()
        except Exception:outcome=refuse('clip_cleanup')
        try:removed=B.cleanup_owned_intermediates(root)
        except Exception:removed=[];outcome=refuse('PCM_cleanup')
    if time.monotonic()-started>=600:outcome=refuse('shared_deadline')
    if outcome['status']!='labelled_rescan_refused' and alignment is not None:G.save(root/'SECTION-ALIGNMENT.json',alignment);outcome['section_alignment_identity']=G.identity(root/'SECTION-ALIGNMENT.json')
    outcome.update(original_full_ASR_unchanged=unchanged,owned_clips_removed=sum(not p.exists() for p,pin in clips),cleanup_removed_replayable_PCM=removed,head_only=head_only);G.save(root/'LABELLED-RESCAN-RESULT.json',outcome);return outcome
def main():
    p=argparse.ArgumentParser()
    for name in ('artifact-root','expected-sources','asr-case','reference','work-root'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--order',type=int,required=True);p.add_argument('--head-only',action='store_true');a=p.parse_args();q=work(a.artifact_root,a.expected_sources,a.asr_case,a.reference,a.work_root,order=a.order,head_only=a.head_only);print(__import__('json').dumps({'order':a.order,'status':q['status']}));return 2 if q['status']=='labelled_rescan_refused' else 0
if __name__=='__main__':raise SystemExit(main())
