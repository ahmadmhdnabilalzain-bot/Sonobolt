"""One source-bound full-song ASR per saved corpus order; no model/network setup."""
import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import time

ROLES=('source','vocals','drums','bass','piano','guitar','other')
FALSE={'analysis_complete':False,'render_authorized':False,'physical_cue_activation':False,'musical_acceptance':False,'professional_audio_review_passed':False}
def require(value):
    if not value:raise ValueError('generic_lyrics_binding_invalid')
def identity(path):
    with Path(path).open('rb') as f:return {'bytes':Path(path).stat().st_size,'sha256':hashlib.file_digest(f,'sha256').hexdigest()}
def read(path):
    p=Path(path);require(not p.is_symlink() and p.is_file() and p.stat().st_size<=8*1024**2)
    value=json.loads(p.read_bytes());require(type(value) is dict);return value
def save(path,value):
    with Path(path).open('x',encoding='utf8',newline='\n') as f:json.dump(value,f,indent=2,allow_nan=False);f.write('\n')
def local(name):
    require(name in ('launch','normalize','batch_render','entry_lyrics'))
    spec=importlib.util.spec_from_file_location('generic_lyrics_'+name,Path(__file__).with_name(name+'.py'));module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module
def matcher():
    path=Path(__file__).resolve().parents[1]/'lyric-section-agent/labelled_match.py';spec=importlib.util.spec_from_file_location('generic_labelled_match',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module
def transcriber():
    from djai.lyrics import transcribe
    return transcribe

def analyze_saved_order(artifact_root,expected_sources_path,descriptor,work_root,*,order,language=None,timeout_seconds=600,memory_mib=3072):
    """The caller supplies the hard outer resource guard; this function checks a shared deadline."""
    started=time.monotonic();require(not any(os.environ.get(k) for k in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY')))
    require(type(order) is int and 1<=order<=30 and (language is None or type(language) is str and re.fullmatch('[a-z]{2,3}',language)))
    require(type(timeout_seconds) in (int,float) and math.isfinite(timeout_seconds) and 0<timeout_seconds<=600 and type(memory_mib) is int and 0<memory_mib<=3072)
    pins=read(expected_sources_path);require(pins.get('schema')=='playlist24-original-source-pins-v1' and type(pins.get('files')) is list)
    orders=[r.get('order') for r in pins['files']];require(all(type(v) is int and v>0 for v in orders) and len(set(orders))==len(orders))
    selected=[r for r in pins['files'] if r['order']==order];require(len(selected)==1);original={k:selected[0][k] for k in ('bytes','sha256')}
    root=Path(work_root).absolute();require(not root.exists() and not root.is_symlink() and not root.resolve().is_relative_to(Path(artifact_root).resolve()))
    reference_path=None if descriptor is None else Path(descriptor);reference=None if reference_path is None else read(reference_path)
    L,N,B,E=(local(name) for name in ('launch','normalize','batch_render','entry_lyrics'));F=None if reference is None else matcher()
    before={p:identity(p) for p in (Path(expected_sources_path),Path(__file__),*(Path(m.__file__) for m in (L,N,B,E)),*((reference_path,Path(F.__file__)) if F else ()))}
    root.mkdir(parents=True);phase='restore';alignment=None;outcome=None;unchanged=False;removed=[]
    def remaining():
        value=timeout_seconds-(time.monotonic()-started);require(value>0);return value
    def refusal(where,error=None):return {'status':'generic_lyrics_refused','order':order,'expected_original_source':original,'phase':where,'exception_type':None if error is None else type(error).__name__,'private_exception_content_copied':False,**FALSE}
    try:
        remaining();manifest,recovery=L.restore_saved_stems(artifact_root,root/'analysis',order=order,expected_source_sha256=original['sha256'],expected_source_bytes=original['bytes'])
        before[manifest]=identity(manifest);saved=read(manifest)
        require(saved.get('schema')=='playlist24-private-saved-stems-v1' and saved.get('order')==order and set(saved['files'])==set(ROLES))
        for role,row in saved['files'].items():
            path=Path(row['path']);require(not path.is_symlink() and path.resolve()==(root/'analysis'/(role+'.mp3')).resolve())
            before[path]=identity(path);require(before[path]=={k:row[k] for k in ('bytes','sha256')})
        phase='normalize';remaining();n=N.normalize(manifest,root/'analysis/common');common=root/'analysis/common';data=read(common/'PRIVATE-COMMON-STEMS.json');frames=n['common_frames']
        require(n.get('schema')=='playlist24-common-rate-admission-v1' and n.get('status')=='seven_common_rate_files_equal_length')
        require(type(frames) is int and 0<frames<=600*44100 and type(n['sample_rate_hz']) is int and n['sample_rate_hz']==44100 and type(n['channels']) is int and n['channels']==2)
        require(n['files']['source']['input_identity']==original and data.get('schema')=='playlist24-private-common-stems-v1' and set(data['files'])==set(n['files'])==set(ROLES))
        seven={}
        for role,row in data['files'].items():
            path=common/(role+'.wav');require(Path(row['path']).resolve()==path.resolve() and not path.is_symlink())
            seven[role]=identity(path);require(seven[role]=={k:row[k] for k in ('bytes','sha256')}==n['files'][role]['output_identity'])
            geo=n['files'][role]['common_geometry'];require(all(type(geo[k]) is int for k in ('frames','sample_rate_hz','channels')) and {k:geo[k] for k in ('frames','sample_rate_hz','channels')}=={'frames':frames,'sample_rate_hz':44100,'channels':2})
            before[path]=seven[role]
        native=n['files']['source']['native_geometry'];require(all(type(native[k]) is int and native[k]>0 for k in ('frames','sample_rate_hz','channels')) and native['channels']==2)
        require(abs(native['frames']/native['sample_rate_hz']-frames/44100)<=1/44100)
        for p in (common/'NORMALIZATION-RESULT.json',common/'PRIVATE-COMMON-STEMS.json'):before[p]=identity(p)
        phase='full_song_transcription';lyrics=transcriber()(common/'vocals.wav',root/'transcription',backend='turbo-int8',language=language,timeout_seconds=remaining(),memory_mib=memory_mib)
        remaining();phase='transcription_validation';path=Path(lyrics['result_path']);require(path.resolve().is_relative_to((root/'transcription').resolve()) and read(path)==lyrics)
        before[path]=identity(path);require(lyrics.get('supervision',{}).get('cleanup_complete') is True)
        require(all(type(lyrics.get('source_timeline',{}).get(k)) is int for k in ('frames','sample_rate_hz','channels')))
        words=E.accepted_tokens(lyrics,seven['vocals']['sha256'],frames)
        if reference is not None:
            phase='labelled_crossmatch';alignment=F.match_labelled(reference,[{'id':'full','kind':'full','raw_bytes':path.read_bytes(),'raw_identity':before[path],
                'source_identity':seven['vocals'],'frames':frames,'offset_frames':0}],original_source=dict(original,native_frames=native['frames'],sample_rate_hz=native['sample_rate_hz']),
                vocal_source=dict(seven['vocals'],frames=frames,sample_rate_hz=44100))
        outcome={'status':'full_song_ASR_complete_alignment_unavailable' if alignment is None else 'full_song_ASR_complete_labelled_candidates','order':order,
            'original_source':original,'original_native_geometry':native,'vocal_stem_source':seven['vocals'],'shared_native_frames':frames,'sample_rate_hz':44100,
            'seven_common_identities':seven,'normalization_identity':identity(common/'NORMALIZATION-RESULT.json'),'transcription_identity':before[path],
            'transcription_result_path':str(path),'descriptor_identity':None if reference_path is None else before[reference_path],
            'accepted_token_count':len(words),'full_song_transcription_requested':True,'backend':'turbo-int8','language_requested':language,
            'genuine_public_vocal_gate_used':True,'ASR_prompt_supplied':False,'alignment_available':alignment is not None,'catalog_timestamps_used':False,**FALSE}
    except Exception as error:outcome=refusal(phase,error)
    finally:
        try:require(all(identity(p)==pin for p,pin in before.items()));unchanged=True
        except Exception:outcome=refusal('input_readback')
        try:removed=B.cleanup_owned_intermediates(root)
        except Exception:outcome=refusal('cleanup')
    if time.monotonic()-started>=timeout_seconds:outcome=refusal('shared_deadline')
    if outcome['status']!='generic_lyrics_refused' and alignment is not None:
        save(root/'SECTION-ALIGNMENT.json',alignment);outcome['section_alignment_identity']=identity(root/'SECTION-ALIGNMENT.json')
    outcome.update(all_observed_inputs_unchanged_before_cleanup=unchanged,cleanup_removed_replayable_PCM=removed)
    save(root/'GENERIC-LYRICS-RESULT.json',outcome);return outcome

def main():
    p=argparse.ArgumentParser();p.add_argument('--artifact-root',type=Path,required=True);p.add_argument('--expected-sources',type=Path,required=True)
    p.add_argument('--reference',type=Path);p.add_argument('--work-root',type=Path,required=True);p.add_argument('--order',type=int,required=True);p.add_argument('--language')
    a=p.parse_args();q=analyze_saved_order(a.artifact_root,a.expected_sources,a.reference,a.work_root,order=a.order,language=a.language)
    print(json.dumps({'status':q['status'],'order':q['order'],'analysis_complete':False,'render_authorized':False}));return 2 if q['status']=='generic_lyrics_refused' else 0
if __name__=='__main__':raise SystemExit(main())
