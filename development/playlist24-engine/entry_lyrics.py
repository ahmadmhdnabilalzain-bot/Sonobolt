"""Case17 full-song gated ASR and nonadmitting plain-lyric lexical anchors."""
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import time
import urllib.request
import urllib.error

URL='https://lrclib.net/api/get/36940115'
ROLES=('source','vocals','drums','bass','piano','guitar','other')
FALSE={'musical_acceptance':False,'professional_qualified':False,'physical_cue_activation':False,'chorus_labels_inferred':False}
def require(value):
    if not value:raise ValueError('entry_lyrics_binding_invalid')
def identity(path):
    with Path(path).open('rb') as f:return {'bytes':Path(path).stat().st_size,'sha256':hashlib.file_digest(f,'sha256').hexdigest()}
def read(path):
    p=Path(path);require(not p.is_symlink() and p.stat().st_size<=2*1024**2)
    q=json.loads(p.read_bytes());require(type(q) is dict);return q
def save(path,value):
    with Path(path).open('x',encoding='utf8',newline='\n') as f:json.dump(value,f,indent=2,allow_nan=False);f.write('\n')
def local(name):
    p=Path(__file__).with_name(name+'.py');s=importlib.util.spec_from_file_location('entry_lyrics_'+name,p)
    m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def tokens(text):
    from djai.lyric_recurrence import _tokens
    return _tokens(text)
def transcriber():
    from djai.lyrics import transcribe
    return transcribe
def reference_document(q):
    require(type(q) is dict and type(q.get('id')) is int and q['id']==36940115)
    require(q.get('artistName')=='Craig David' and q.get('trackName')=='7 Days')
    require(type(q.get('duration')) in (int,float) and math.isfinite(q['duration']) and q['duration']>0)
    require(type(q.get('plainLyrics')) is str and 0<len(q['plainLyrics'])<=200000)
    return q
def fetch_reference(path):
    p=Path(path).absolute();repo=Path(__file__).resolve().parents[2]
    require(not p.resolve().is_relative_to(repo) and not p.exists() and not p.is_symlink())
    request=urllib.request.Request(URL,headers={'User-Agent':'DJAI-entry-lyrics-diagnostic/1.0 (https://github.com/ahmadmhdnabilalzain-bot/djai-engine)'})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request,timeout=30) as response:
                require(response.geturl()==URL);raw=response.read(2*1024**2+1)
            break
        except urllib.error.HTTPError as error:
            delay=http_failure_details(error).get('retry_after_seconds')
            if error.code!=429 or attempt==2 or delay is None or not 0<=delay<=5:raise
            error.close();time.sleep(delay)
    require(len(raw)<=2*1024**2);q=reference_document(json.loads(raw));p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(raw)
    return {'status':'plain_lyric_reference_acquired','record_id':q['id'],'identity':identity(p),'catalog_duration_seconds':q['duration'],'audio_uploaded':False}

def accepted_tokens(lyrics,source_sha,frames):
    require(lyrics.get('status')=='complete' and lyrics.get('source_sha256')==source_sha)
    timeline=lyrics.get('source_timeline',{});duration=frames/44100
    require(type(timeline.get('frames')) is int and timeline['frames']==frames and timeline.get('sample_rate_hz')==44100 and timeline.get('channels')==2)
    require(timeline.get('method')=='native_decoded_frame_count' and abs(lyrics['duration_seconds']-duration)<=1e-6)
    rows=[];previous=-1.;cursor=0.
    for wi,window in enumerate(lyrics['windows']):
        a,b=window['start_seconds'],window['end_seconds'];require(all(type(v) in (int,float) and math.isfinite(v) for v in (a,b)))
        require(abs(a-cursor)<=.000001 and a<b<=duration+.000001);cursor=b
        if window['status']!='transcribed_candidate':continue
        for si,segment in enumerate(window['segments']):
            if segment.get('status','estimated')!='estimated':continue
            x,y=segment['start_seconds'],segment['end_seconds'];require(a<=x<y<=b+.02)
            for word in segment.get('words',[]):
                start,end=word['start_seconds'],word['end_seconds']
                require(all(type(v) in (int,float) and math.isfinite(v) for v in (start,end)))
                # Producer words use the decoded window, not estimated segment bounds.
                require(a<=start<end<=min(duration,b)+.000001 and start>=previous);previous=start
                require(type(word['text']) is str)
                for token in tokens(word['text']):rows.append((token,start,end,wi,si))
    require(abs(cursor-duration)<=.02 and len(rows)<=30000)
    return rows
def match_words(lyrics,reference,source_sha,frames):
    reference_document(reference);words=accepted_tokens(lyrics,source_sha,frames);sequence=[r[0] for r in words]
    lines=[(i+1,tokens(s)) for i,s in enumerate(reference['plainLyrics'].splitlines()) if s.strip()]
    require(len(lines)<=500);pairs=[((a[0],b[0]),a[1]+b[1]) for a,b in zip(lines,lines[1:])]
    counts=Counter(tuple(t) for _,t in pairs);anchors=[]
    for line_numbers,phrase in pairs:
        if not 6<=len(phrase)<=64 or len(set(phrase))<2:continue
        for start in range(len(sequence)-len(phrase)+1):
            if sequence[start:start+len(phrase)]!=phrase:continue
            chunk=words[start:start+len(phrase)]
            anchors.append({'reference_lines':list(line_numbers),'reference_pair_occurrences':counts[tuple(phrase)],
                'start_seconds':chunk[0][1],'end_seconds':chunk[-1][2],'accepted_token_start':start,'token_count':len(phrase),
                'normalized_phrase_sha256':hashlib.sha256(' '.join(phrase).encode()).hexdigest(),
                'maximum_between_word_gap_seconds':max([0.]+[max(0,b[1]-a[2]) for a,b in zip(chunk,chunk[1:])])})
            require(len(anchors)<=20000)
    return {'status':'lexical_anchor_candidates' if anchors else 'no_exact_multiline_lexical_anchors','anchors':anchors,
        'accepted_token_count':len(words),'catalog_duration_seconds':reference['duration'],'actual_duration_seconds':frames/44100,
        'native_tail_not_covered_by_decoder_windows_seconds':max(0.,frames/44100-lyrics['windows'][-1]['end_seconds']),
        'duration_mismatch_seconds':frames/44100-reference['duration'],'catalog_timestamps_used':False,
        'first_vocal_cue_selected':None,'full_reference_text_copied_to_result':False,
        'matching_policy':'all_exact_adjacent_multiline_normalized_word_matches_min6_tokens; no timestamp transfer',
        'limitations':['ASR errors can prevent exact matches; no-match is not absence of singing.',
            'Repetitions and unmatched preambles remain ambiguous; word times and lexical matches are estimates.',
            'Untranscribed windows remain unknown; gaps between matched words are reported, not inferred as silence.'],**FALSE}

def http_failure_details(error):
    if not isinstance(error,urllib.error.HTTPError):return {}
    code=error.code if type(error.code) is int and 100<=error.code<=599 else None
    value=error.headers.get('Retry-After') if error.headers is not None else None
    retry=int(value) if type(value) is str and value.isascii() and value.isdecimal() and len(value)<=5 else None
    return {'http_status':code,'retry_after_seconds':retry if retry is not None and retry<=86400 else None}

def run(artifact_root,expected_sources,reference,work_root,*,allow_missing_reference=False):
    started=time.monotonic();root=Path(work_root).absolute();phase='admission';before={};outcome=None
    require(not any(os.environ.get(k) for k in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY')))
    require(not root.exists() and not root.is_symlink() and not root.resolve().is_relative_to(Path(artifact_root).resolve()))
    require(type(allow_missing_reference) is bool)
    reference_path=Path(reference);require(not reference_path.is_symlink())
    missing_reference=not reference_path.exists()
    require(not missing_reference or allow_missing_reference)
    pins=read(expected_sources);ref=None if missing_reference else reference_document(read(reference_path))
    require(pins['schema']=='playlist24-original-source-pins-v1' and [r['order'] for r in pins['files']]==list(range(1,31)))
    original={k:pins['files'][16][k] for k in ('bytes','sha256')};root.mkdir(parents=True)
    L,N,B=(local(n) for n in ('launch','normalize','batch_render'))
    for path in (Path(expected_sources),*((reference_path,) if not missing_reference else ()),Path(__file__),*(Path(m.__file__) for m in (L,N,B))):before[path]=identity(path)
    def remaining():
        value=600-(time.monotonic()-started);require(value>0);return value
    try:
        phase='restore';remaining();manifest,recovery=L.restore_saved_stems(artifact_root,root/'analysis',order=17,
            expected_source_sha256=original['sha256'],expected_source_bytes=original['bytes'])
        before[manifest]=identity(manifest);saved=read(manifest)
        for row in saved['files'].values():p=Path(row['path']);before[p]=identity(p)
        phase='normalize';normalized=N.normalize(manifest,root/'analysis/common');common=root/'analysis/common'
        data=read(common/'PRIVATE-COMMON-STEMS.json');frames=normalized['common_frames']
        require(normalized['status']=='seven_common_rate_files_equal_length' and type(frames) is int and 0<frames<=600*44100)
        require(normalized['sample_rate_hz']==44100 and normalized['channels']==2 and set(data['files'])==set(normalized['files'])==set(ROLES))
        require(normalized['files']['source']['input_identity']==original);seven={}
        for role,row in data['files'].items():
            p=common/(role+'.wav');require(Path(row['path']).resolve()==p.resolve() and not p.is_symlink())
            seven[role]=identity(p);require(seven[role]=={k:row[k] for k in ('bytes','sha256')}==normalized['files'][role]['output_identity'])
            geo=normalized['files'][role]['common_geometry'];require(geo['frames']==frames and geo['sample_rate_hz']==44100 and geo['channels']==2);before[p]=seven[role]
        phase='full_song_transcription'
        lyrics=transcriber()(common/'vocals.wav',root/'transcription',backend='turbo-int8',language='en',timeout_seconds=remaining(),memory_mib=3072)
        remaining();path=Path(lyrics['result_path']);require(read(path)==lyrics);before[path]=identity(path)
        phase='lexical_crossmatch';matching=None
        if missing_reference:
            accepted_tokens(lyrics,seven['vocals']['sha256'],frames)
        else:
            matching=match_words(lyrics,ref,seven['vocals']['sha256'],frames)
            save(root/'ENTRY-LEXICAL-ANCHORS.json',matching)
        outcome={'status':'entry_lyrics_transcription_complete_alignment_unavailable' if missing_reference else 'entry_lyrics_diagnostic_complete','order':17,'original_source':original,'vocal_stem_source':seven['vocals'],
            'shared_native_frames':frames,'sample_rate_hz':44100,'seven_common_identities':seven,'seven_normalization':normalized['files'],
            'full_song_transcription_requested':True,'transcription_identity':identity(path),'reference_identity':None if missing_reference else identity(reference_path),
            'lexical_anchor_identity':None if missing_reference else identity(root/'ENTRY-LEXICAL-ANCHORS.json'),'lexical_anchor_count':0 if missing_reference else len(matching['anchors']),
            'alignment_available':not missing_reference,'reference_unavailable':{'reason':'reference_file_absent'} if missing_reference else None,
            'catalog_duration_seconds':None if missing_reference else ref['duration'],'actual_duration_seconds':frames/44100,'catalog_timestamps_used':False,
            'backend':'turbo-int8','genuine_public_vocal_gate_used':True,'ASR_prompt_supplied':False,**FALSE}
    except Exception as error:
        outcome={'status':'entry_lyrics_diagnostic_refused','order':17,'phase':phase,'exception_type':type(error).__name__,'private_exception_content_copied':False,**FALSE}
    finally:
        try:
            require(all(identity(p)==v for p,v in before.items()))
            require(not missing_reference or not reference_path.exists() and not reference_path.is_symlink());unchanged=True
        except Exception:
            unchanged=False;outcome={'status':'entry_lyrics_diagnostic_refused','order':17,'phase':'input_readback','private_exception_content_copied':False,**FALSE}
        try:removed=B.cleanup_owned_intermediates(root)
        except Exception:
            removed=[];outcome={'status':'entry_lyrics_diagnostic_refused','order':17,'phase':'cleanup','private_exception_content_copied':False,**FALSE}
    if time.monotonic()-started>=600:outcome={'status':'entry_lyrics_diagnostic_refused','order':17,'phase':'shared_deadline',**FALSE}
    outcome.update(all_observed_inputs_unchanged_before_cleanup=unchanged,cleanup_removed_replayable_PCM=removed)
    save(root/'ENTRY-LYRICS-RESULT.json',outcome);return outcome

def main():
    p=argparse.ArgumentParser();p.add_argument('--fetch-reference',type=Path);p.add_argument('--allow-missing-reference',action='store_true')
    for name in ('artifact-root','expected-sources','reference','work-root'):p.add_argument('--'+name,type=Path)
    a=p.parse_args()
    try:
        if a.fetch_reference:result=fetch_reference(a.fetch_reference)
        else:
            require(all(getattr(a,k) is not None for k in ('artifact_root','expected_sources','reference','work_root')))
            result=run(a.artifact_root,a.expected_sources,a.reference,a.work_root,allow_missing_reference=a.allow_missing_reference)
    except Exception as error:result={'status':'entry_lyrics_diagnostic_refused','phase':'admission_or_reference','exception_type':type(error).__name__,'private_exception_content_copied':False,**http_failure_details(error),**FALSE}
    print(json.dumps(result,allow_nan=False));return 0 if result['status'] in ('entry_lyrics_diagnostic_complete','entry_lyrics_transcription_complete_alignment_unavailable','plain_lyric_reference_acquired') else 1
if __name__=='__main__':raise SystemExit(main())
