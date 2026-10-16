"""Compute original-file music map, then join explicitly distinct derived evidence.

Run under the existing external600s/3072MiB process guard. ResourceMonitor in
engine.analyze samples resources; this function is not a hard preemptive guard.
It never edits audio or promotes candidate harmony/section labels to truth.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path

ROLES=('source','vocals','drums','bass','piano','guitar','other')
def require(v):
    if not v:raise ValueError('track_analysis_binding_invalid')
def identity(path):
    with Path(path).open('rb') as f:return {'bytes':Path(path).stat().st_size,'sha256':hashlib.file_digest(f,'sha256').hexdigest()}
def valid_identity(v):
    require(type(v) is dict and type(v.get('bytes')) is int and v['bytes']>0)
    h=v.get('sha256');require(type(h) is str and len(h)==64 and all(c in '0123456789abcdef' for c in h));return v
def read(path):
    p=Path(path);require(p.is_file() and not p.is_symlink() and p.stat().st_size<=32*1024**2)
    value=json.loads(p.read_bytes());require(type(value) is dict);json.dumps(value,allow_nan=False);return value
def save(path,value):
    with Path(path).open('x',encoding='utf8',newline='\n') as f:json.dump(value,f,indent=2,allow_nan=False);f.write('\n')
def get_analyzer():
    from djai.engine import analyze
    return analyze
def clock(value,frames,rate,channels):
    require(type(value.get('frames')) is int and value['frames']==frames)
    require(type(value.get('sample_rate_hz')) is int and value['sample_rate_hz']==rate)
    require(type(value.get('channels')) is int and value['channels']==channels)

def analyze_track(original_path,normalization_path,output_root,*,saved_stems_path=None,
                  rhythm_path=None,measurement_path=None,lyrics_path=None,sections_path=None,rhythm_method='baseline'):
    original_path=Path(original_path);root=Path(output_root)
    require(rhythm_method in ('baseline','beat-this'))
    require(not any(os.environ.get(k) for k in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY')))
    require(original_path.is_file() and not original_path.is_symlink() and not root.exists() and not root.is_symlink())
    paths={'normalization':Path(normalization_path)}
    for role,p in (('saved_stems',saved_stems_path),('rhythm',rhythm_path),('measurement',measurement_path),('lyrics',lyrics_path),('sections',sections_path)):
        if p is not None:paths[role]=Path(p)
    before={original_path:identity(original_path),Path(__file__):identity(__file__)}
    documents={}
    for role,p in paths.items():before[p]=identity(p);documents[role]=read(p)
    original=before[original_path];n=documents['normalization']
    require(n.get('status')=='seven_common_rate_files_equal_length' and set(n.get('files',{}))==set(ROLES))
    require(valid_identity(n['files']['source']['input_identity'])==original)
    if 'saved_stems' in documents:
        for role,row in documents['saved_stems']['files'].items():
            p=Path(row['path']);require(p.is_file() and not p.is_symlink())
            before[p]=identity(p);require(before[p]==n['files'][role]['input_identity']=={k:row[k] for k in ('bytes','sha256')})
    root.mkdir(parents=True)
    # Actual existing engine computation, original MP3 identity and schema intact.
    base=get_analyzer()(original_path,rhythm_method=rhythm_method,use_cache=False)
    require(type(base) is dict and base.get('source',{}).get('sha256')==original['sha256'])
    require(type(base.get('technical')) is dict and type(base.get('analysis')) is dict)
    save(root/'BASE-ANALYSIS.json',base)
    native=n['files']['source']['native_geometry'];frames=n['common_frames'];rate=n['sample_rate_hz'];channels=n['channels']
    require(type(frames) is int and frames>0 and type(rate) is int and rate>0 and type(channels) is int and channels>0)
    require(all(type(native.get(k)) is int and native[k]>0 for k in ('frames','sample_rate_hz','channels')))
    require(valid_identity(n['files']['source']['input_identity'])==original)
    require(base['source']['sample_rate_hz']==native['sample_rate_hz'] and base['source']['channels']==native['channels'])
    # Engine duration is rounded to six decimals. N's decoded native frames are
    # authoritative; never reconstruct original frame counts from rounded time.
    duration=base['source']['duration_seconds'];require(type(duration) in (int,float) and math.isfinite(duration))
    require(abs(duration-round(native['frames']/native['sample_rate_hz'],6))<=.000001)
    require(abs(frames/rate-native['frames']/native['sample_rate_hz'])<=1/rate+1e-12)
    common={}
    for role,row in n['files'].items():
        valid_identity(row['input_identity']);common[role]=valid_identity(row['output_identity']);clock(row['common_geometry'],frames,rate,channels)
    joined={};evidence={role:before[p] for role,p in paths.items()}
    if 'saved_stems' in documents:
        s=documents['saved_stems'];require(s.get('schema')=='playlist24-private-saved-stems-v1' and s.get('source_bytes_verified_before_stems') is True)
        require(set(s.get('files',{}))==set(ROLES))
        for role,row in s['files'].items():require({k:row[k] for k in ('bytes','sha256')}==n['files'][role]['input_identity'])
        ledger={};folder=paths['saved_stems'].parent/'RAW-LEDGER'
        for name in ('INTENT.json','ACCEPTED.json','DONE.json'):
            p=folder/name
            if p.is_file():before[p]=identity(p);ledger[name]=before[p]
        joined['retained_stems']={'original_source':original,'seven_input_identities':{r:n['files'][r]['input_identity'] for r in ROLES},
            'manifest_identity':evidence['saved_stems'],'retained_provider_ledger_identities':ledger,
            'provider_model_or_job_attribution_independently_verified_here':False}
    if 'rhythm' in documents:
        r=documents['rhythm'];require(r.get('status')=='complete' and r.get('source_sha256')==common['source']['sha256'])
        if 'source_timeline' in r:
            clock(r['source_timeline'],frames,rate,channels);require(r.get('supervision',{}).get('cleanup_complete') is True)
        else:
            require(type(r.get('source_frames')) is int and r['source_frames']==frames and type(r.get('sample_rate_hz')) is int and r['sample_rate_hz']==rate)
            c=r.get('candidate_analysis',{});require(c.get('original_supervised_estimate_reused') is True and c.get('events_composited_or_projected') is False)
            require(c.get('currently_installed_model_claimed') is False and type(c.get('origin')) is dict and type(c.get('original_rhythm_identity')) is dict)
            valid_identity(c['original_rhythm_identity'])
        require(r.get('analysis',{}).get('rhythm',{}).get('status')=='estimated');joined['rhythm']=r
    if 'measurement' in documents:
        m=documents['measurement'];require(m.get('status')=='entry_measurement_complete' and m.get('original_source_identity')==original)
        require(type(m.get('source_native_frames')) is int and m['source_native_frames']==frames and type(m.get('sample_rate_hz')) is int and m['sample_rate_hz']==rate)
        require(m.get('seven_common_file_identities')==common);joined['opening_measurement']=m
    accepted_word_count=0
    if 'lyrics' in documents:
        l=documents['lyrics'];require(l.get('status')=='complete' and l.get('source_sha256')==common['vocals']['sha256'])
        clock(l.get('source_timeline',{}),frames,rate,channels)
        require(l.get('supervision',{}).get('cleanup_complete') is True and type(l.get('windows')) is list)
        require(type(l.get('duration_seconds')) in (int,float) and math.isfinite(l['duration_seconds']) and abs(l['duration_seconds']-frames/rate)<=1/rate)
        from djai.fusion import _check_producer_intervals
        _check_producer_intervals(l,frames/rate,'lyrics')
        accepted_word_count=sum(len(s.get('words',[])) for w in l['windows'] if w.get('status')=='transcribed_candidate' for s in w.get('segments',[]) if s.get('status','estimated')=='estimated')
        joined['lyrics']=l
    if 'sections' in documents:
        s=documents['sections'];require(s.get('schema')=='lyric_section_candidates_v1' and s.get('status') in ('estimated','unresolved'))
        require(s.get('source',{}).get('sha256')==original['sha256'] and type(s['source'].get('native_frames')) is int and s['source']['native_frames']==native['frames'])
        require(type(s['source'].get('sample_rate_hz')) is int and s['source']['sample_rate_hz']==native['sample_rate_hz'])
        require(s.get('ASR_stem_sha256')==common['vocals']['sha256'] and type(s.get('ASR_native_frames')) is int and s['ASR_native_frames']==frames and type(s.get('ASR_sample_rate_hz')) is int and s['ASR_sample_rate_hz']==rate)
        require(s.get('renderer_activation') is False and s.get('verified_chorus') is False);joined['lyric_section_candidates']=s
    fields={'source_measurements':{'status':'measured','evidence':'base_analysis.technical'},
        'energy_spectrum':{'status':'measured' if base['analysis'].get('timbre',{}).get('frames') else 'unavailable','evidence':'base_analysis.analysis.timbre'},
        'rhythm':{'status':'estimated' if 'rhythm' in joined else base['analysis'].get('rhythm',{}).get('status','unavailable'),'evidence':'derived_analysis.rhythm' if 'rhythm' in joined else 'base_analysis.analysis.rhythm'},
        'retained_stems':{'status':'identity_joined' if 'retained_stems' in joined else 'provenance_missing'},
        'opening_measurement':{'status':'measured' if 'opening_measurement' in joined else 'missing'},
        'lyrics':{'status':('estimated' if accepted_word_count else 'unavailable') if 'lyrics' in joined else 'missing','accepted_word_count':accepted_word_count,'timing_and_singing_accuracy_verified':False},
        'key':{'status':'unavailable','verified_key':None,'chord_evidence':base['analysis'].get('harmony'),'not_key_candidates':True},
        'functional_structure':{'status':'unresolved','verified_chorus_occurrences':None,'acoustic_candidates':base['analysis'].get('structure'),
            'lyric_section_research_present':'lyric_section_candidates' in joined}}
    result={'schema':'original_bound_track_analysis_v1','title':'Partial track analysis','status':'partial','analysis_complete':False,
        'original_source':{**original,'native_geometry':native},'base_analysis':base,'base_report_identity':identity(root/'BASE-ANALYSIS.json'),'derived_analysis':joined,'evidence_file_identities':evidence,
        'derivative_clock':{'original_frames':native['frames'],'original_rate_hz':native['sample_rate_hz'],'common_frames':frames,'common_rate_hz':rate,
            'relation':'same_time_origin_resampled' if rate!=native['sample_rate_hz'] else 'same_native_sample_clock',
            'normalization_identity':evidence['normalization'],'physical_sample_alignment_established':n.get('sample_alignment_established') is True},
        'required_analysis':fields,'requested_rhythm_method':rhythm_method,'numeric_acquisition_available':True,'editing_authorized':False,'cue_decision_authorized':False,'chorus_decision_authorized':False,
        'common_WAV_bytes_reverified_in_this_call':False,'provided_saved_native_stem_bytes_reverified':'saved_stems' in documents,
        'musical_acceptance':False,'professional_qualified':False,'limitations':['Actual baseline computation is retained; estimates do not establish a verified key or functional chorus labels.',
            'Derived files keep their own source identities; no original-source hash relabel or fusion bypass.',
            'Source/worker/resource admission is supplied by the original external guard; this function does not hard-preempt inference.']}
    require(all(identity(p)==pin for p,pin in before.items()));json.dumps(result,allow_nan=False)
    save(root/'TRACK-ANALYSIS.json',result);return result

def main():
    p=argparse.ArgumentParser();p.add_argument('--original',required=True,type=Path);p.add_argument('--normalization',required=True,type=Path);p.add_argument('--work-root',required=True,type=Path)
    for role in ('saved-stems','rhythm','measurement','lyrics','sections'):p.add_argument('--'+role,type=Path)
    p.add_argument('--rhythm-method',choices=('baseline','beat-this'),default='baseline')
    a=p.parse_args()
    try:
        r=analyze_track(a.original,a.normalization,a.work_root,rhythm_method=a.rhythm_method,**{k+'_path':getattr(a,k) for k in ('saved_stems','rhythm','measurement','lyrics','sections')})
        print(json.dumps({'status':r['status'],'analysis_complete':False,'editing_authorized':False}));return 0
    except Exception as error:
        print(json.dumps({'status':'analysis_refused','exception_type':type(error).__name__,'private_exception_content_copied':False,'editing_authorized':False}));return 1
if __name__=='__main__':raise SystemExit(main())
