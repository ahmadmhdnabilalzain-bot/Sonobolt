"""Pure, explicitly experimental OpenMIC20 threshold profile application."""
import hashlib,json,math,re
import numpy as np


def profile_identity(profile):
    body={k:v for k,v in profile.items() if k!='profile_sha256'}
    return hashlib.sha256(json.dumps(body,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()).hexdigest()

def _number(v):
    if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v):raise ValueError('Expected finite numeric timeline/control')
    return float(v)

def apply_instrument_profile(sound_worker_result,profile):
    """Classify full ten-second windows under a supplied frozen experimental map.

    A below-threshold decision never establishes instrument absence. Short final
    windows remain unknown. Caller owns original-file and trusted-profile loading;
    this pure function checks report identity metadata, not filesystem contents.
    """
    if not isinstance(profile,dict) or not isinstance(sound_worker_result,dict):raise ValueError('Profile and worker result must be objects')
    if not isinstance(profile.get('name'),str) or not profile['name'].strip():raise ValueError('Profile must have a nonempty name')
    if profile.get('schema')!='djai.openmic20.experimental.v1' or profile.get('profile_sha256')!=profile_identity(profile):raise ValueError('Profile identity/schema mismatch')
    names=profile.get('class_names');mapping=profile.get('mapping');cutoffs=profile.get('thresholds')
    if not isinstance(mapping,dict) or not isinstance(cutoffs,dict) or not isinstance(profile.get('model'),dict) or profile['model'].get('name')!='PANNs Cnn6 AudioSet':raise ValueError('Invalid mapping/model schema')
    if not isinstance(names,list) or any(not isinstance(n,str) for n in names) or len(names)!=20 or len(set(names))!=20 or set(mapping or {})!=set(names) or set(cutoffs or {})!=set(names):raise ValueError('Expected exact twenty-class profile')
    vocabulary=profile.get('vocabulary')
    if not isinstance(vocabulary,list) or len(vocabulary)!=527:raise ValueError('Invalid profile vocabulary')
    indices={}
    for n in names:
        t=_number(cutoffs[n])
        if not 0<=t<=np.nextafter(1.,np.inf):raise ValueError('Invalid cutoff')
        rows=mapping[n]
        if not isinstance(rows,list) or not rows or len(rows)>527:raise ValueError('Invalid class mapping')
        ii=[]
        for row in rows:
            if not isinstance(row,dict):raise ValueError('Invalid mapping row')
            i=row.get('index')
            if isinstance(i,bool) or not isinstance(i,int) or not 0<=i<527 or vocabulary[i]!={'id':row.get('mid'),'label':row.get('label')}:raise ValueError('Mapping/vocabulary identity mismatch')
            ii.append(i)
        if len(ii)!=len(set(ii)):raise ValueError('Duplicate mapped index')
        indices[n]=ii
    result=sound_worker_result;identity=result.get('source_sha256')
    if result.get('status')!='complete' or not isinstance(identity,str) or re.fullmatch('[0-9a-f]{64}',identity) is None:raise ValueError('Complete source-bound worker result required')
    duration=_number(result.get('duration_seconds'))
    if not 0<duration<=1200:raise ValueError('Duration must be within twenty minutes')
    evidence=result.get('analysis',{})
    if not isinstance(evidence,dict):raise ValueError('Analysis must be an object')
    if evidence.get('model')!=profile.get('model') or evidence.get('window_seconds')!=10 or evidence.get('vocabulary')!=vocabulary:raise ValueError('Cnn6 model/vocabulary/context mismatch')
    windows=evidence.get('intervals')
    if not isinstance(windows,list) or len(windows)!=math.ceil(duration/10) or len(windows)>120:raise ValueError('Invalid bounded window count')
    output=[];previous=0.
    for k,row in enumerate(windows):
        if not isinstance(row,dict):raise ValueError('Window must be an object')
        start=_number(row.get('start_seconds'));end=_number(row.get('end_seconds'));length=end-start
        if abs(start-previous)>1e-8 or not 0<length<=10+1e-8 or abs(start-10*k)>1e-8 or end>duration+1e-8:raise ValueError('Noncontiguous or invalid window timeline')
        full=abs(length-10)<=1e-8
        if not full and k!=len(windows)-1:raise ValueError('Only last window can be partial')
        raw=np.asarray(row.get('class_scores'))
        if raw.shape!=(527,) or raw.dtype.kind not in 'iuf' or not np.isfinite(raw).all() or np.any((raw<0)|(raw>1)):raise ValueError('Invalid finite527 class scores')
        classes={n:{'score':float(raw[indices[n]].max()),'cutoff':float(cutoffs[n]),'decision':('above_threshold' if raw[indices[n]].max()>=cutoffs[n] else 'below_threshold') if full else 'unknown'} for n in names}
        output.append({'start_seconds':start,'end_seconds':end,'status':'experimental' if full else 'unsupported_duration','classes':classes})
        previous=end
    if abs(previous-duration)>1e-8:raise ValueError('Incomplete timeline')
    return {'status':'complete','capability_status':'experimental','source_sha256':identity,'duration_seconds':duration,'profile_sha256':profile['profile_sha256'],'profile_name':profile['name'],'class_names':names,'windows':output,'threshold_operator':'>=',
        'limitations':['Threshold decisions are experimental; below threshold is not verified absence.', 'Scores are uncalibrated, not instrument probabilities.', 'Full-song window application extrapolates beyond the isolated-clip evaluation and is unvalidated.', 'Partial last windows have unsupported duration and unknown decisions.', 'Coverage is the twenty mapped OpenMIC classes; no oud,qanun,ney,darbuka or riqq mapping.']}
