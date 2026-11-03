"""Replay saved genuine ASR as word candidates, without inference or audio edits."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path

ROLES=('source','vocals','drums','bass','piano','guitar','other')
def require(value):
    if not value:raise ValueError('saved_entry_replay_binding_invalid')
def identity(path):
    with Path(path).open('rb') as f:return {'bytes':Path(path).stat().st_size,'sha256':hashlib.file_digest(f,'sha256').hexdigest()}
def read(path):
    p=Path(path);require(p.is_file() and not p.is_symlink() and p.stat().st_size<=32*1024**2)
    q=json.loads(p.read_bytes());require(type(q) is dict);json.dumps(q,allow_nan=False);return q
def pin(q):
    require(type(q) is dict and type(q.get('bytes')) is int and q['bytes']>0)
    h=q.get('sha256');require(type(h) is str and len(h)==64 and all(c in '0123456789abcdef' for c in h));return q

def entry():
    p=Path(__file__).with_name('entry_lyrics.py');s=importlib.util.spec_from_file_location('saved_entry_lyrics',p)
    m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m

def replay(lyrics_path,normalization_path,reference_path,output_root):
    require(not any(os.environ.get(k) for k in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY')))
    paths={k:Path(p) for k,p in (('lyrics',lyrics_path),('normalization',normalization_path),('reference',reference_path))}
    root=Path(output_root);require(not root.exists() and not root.is_symlink())
    documents={k:read(p) for k,p in paths.items()};before={p:identity(p) for p in paths.values()}
    C=entry();code=Path(C.__file__);before[code]=identity(code);before[Path(__file__)]=identity(__file__)
    l,n,ref=(documents[k] for k in ('lyrics','normalization','reference'))
    require(n.get('schema')=='playlist24-common-rate-admission-v1' and n.get('status')=='seven_common_rate_files_equal_length')
    require(type(n.get('common_frames')) is int and 0<n['common_frames']<=600*44100)
    frames=n['common_frames'];require(type(n.get('sample_rate_hz')) is int and n['sample_rate_hz']==44100)
    require(type(n.get('channels')) is int and n['channels']==2 and set(n.get('files',{}))==set(ROLES))
    for row in n['files'].values():
        pin(row['input_identity']);pin(row['output_identity']);g=row['common_geometry']
        require(all(type(g.get(k)) is int and g[k]==v for k,v in (('frames',frames),('sample_rate_hz',44100),('channels',2))))
    original=pin(n['files']['source']['input_identity']);native=n['files']['source']['native_geometry']
    require(all(type(native.get(k)) is int and native[k]>0 for k in ('frames','sample_rate_hz','channels')) and native['channels']==2)
    require(abs(native['frames']/native['sample_rate_hz']-frames/44100)<=1/44100+1e-12)
    vocal=pin(n['files']['vocals']['output_identity'])
    require(l.get('supervision',{}).get('cleanup_complete') is True)
    require(l.get('source_sha256')==vocal['sha256'])
    timeline=l.get('source_timeline',{})
    require(all(type(timeline.get(k)) is int and timeline[k]==v for k,v in (('frames',frames),('sample_rate_hz',44100),('channels',2))))
    # Existing corrected wrapper preserves producer metadata; no forced text/clock.
    matching=C.match_words(l,ref,vocal['sha256'],frames)
    require(all(identity(p)==value for p,value in before.items()))
    result={'schema':'saved_entry_lyrics_replay_v1','status':'saved_entry_lyrics_replay_partial',
        'original_source':dict(original,native_geometry=native),'vocal_common_source':vocal,
        'common_source':n['files']['source']['output_identity'],'common_frames':frames,'sample_rate_hz':44100,
        'input_identities':{k:before[p] for k,p in paths.items()},'entry_lyrics_code_identity':before[code],
        'accepted_token_count':matching['accepted_token_count'],'lexical_anchor_count':len(matching['anchors']),
        'catalog_duration_seconds':matching['catalog_duration_seconds'],'actual_duration_seconds':frames/44100,
        'duration_mismatch_seconds':matching['duration_mismatch_seconds'],'catalog_timestamps_used':False,
        'transcription_reused':True,'new_transcription_performed':False,'all_observed_inputs_unchanged':True,
        'common_PCM_bytes_reverified':False,'physical_sample_alignment_verified':False,
        'physical_cue_activation':False,'chorus_labels_inferred':False,'musical_acceptance':False,'professional_qualified':False,
        'limitations':['Raw ASR/reference estimates remain unverified; lexical matches do not establish chorus labels or a vocal cue.',
            'Input files are admitted separately by the caller; this helper verifies metadata identities and clock joins, not missing audio bytes.']}
    root.mkdir(parents=True)
    for name,value in (('ENTRY-LEXICAL-ANCHORS.json',matching),):
        with (root/name).open('x',encoding='utf8',newline='\n') as f:json.dump(value,f,indent=2,allow_nan=False);f.write('\n')
    result['lexical_anchor_identity']=identity(root/'ENTRY-LEXICAL-ANCHORS.json')
    with (root/'ENTRY-REPLAY-RESULT.json').open('x',encoding='utf8',newline='\n') as f:json.dump(result,f,indent=2,allow_nan=False);f.write('\n')
    return result

def main():
    p=argparse.ArgumentParser()
    for name in ('lyrics','normalization','reference','work-root'):p.add_argument('--'+name,required=True,type=Path)
    a=p.parse_args()
    try:
        result=replay(a.lyrics,a.normalization,a.reference,a.work_root)
        print(json.dumps({'status':result['status'],'accepted_token_count':result['accepted_token_count'],'lexical_anchor_count':result['lexical_anchor_count'],'physical_cue_activation':False}));return 0
    except Exception as error:
        print(json.dumps({'status':'saved_entry_lyrics_replay_refused','exception_type':type(error).__name__,'private_exception_content_copied':False,'physical_cue_activation':False}));return 1
if __name__=='__main__':raise SystemExit(main())
