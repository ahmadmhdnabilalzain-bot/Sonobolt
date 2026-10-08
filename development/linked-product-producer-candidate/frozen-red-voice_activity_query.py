"""Compact original-source passage observations; never actual vocal durations."""
import hashlib
import json
import math
import numpy as np

CHECKPOINT='dataset/jamendo/models/model_log_0mean/model.pt'
CHECKPOINT_SHA='f09cd6a55c83c13640622ce67480443ce282e3124dd22fccee8a898bb2ba9dee'

def _finite(v):return not isinstance(v,bool) and isinstance(v,(int,float)) and math.isfinite(v)
def _sha(v):return isinstance(v,str) and len(v)==64 and all(c in '0123456789abcdef' for c in v)
def _json_hash(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def query_voice_activity(artifact,*,source_sha256,start_seconds,end_seconds):
    """Intersect halfopen left-center display bins with a source-time passage."""
    if not isinstance(artifact,dict) or artifact.get('status')!='complete' or artifact.get('evidence_kind')!='dedicated_voice_activity':raise ValueError('Complete dedicated activity artifact required')
    if not _sha(source_sha256) or artifact.get('source_sha256')!=source_sha256:raise ValueError('Source identity mismatch')
    header=artifact.get('source_duration_seconds');canonical=artifact.get('canonical')
    if not _finite(header) or not .025<=header<=1200 or not isinstance(canonical,dict):raise ValueError('Invalid source/canonical metadata')
    frames=canonical.get('frames');duration=canonical.get('duration_seconds')
    if isinstance(frames,bool) or not isinstance(frames,int) or not 513<=frames<=26460000 or canonical.get('sample_rate_hz')!=22050 or canonical.get('channels')!=1 or not _sha(canonical.get('sha256')):raise ValueError('Canonical identity/format invalid')
    if not _finite(duration) or abs(duration-frames/22050)>1e-10 or abs(header-duration)>.0200000001:raise ValueError('Canonical duration mismatch')
    if not all(_finite(x) for x in (start_seconds,end_seconds)) or not 0<=start_seconds<end_seconds<=header:raise ValueError('Passage outside source header timeline')
    config=artifact.get('configuration')
    expected={'output_chunk_frames':16,'sample_rate_hz':22050,'hop_samples':315,'context_frames':115,'spectrogram_border_frames':57,'smoothing':'56-frame upper median; replicate 28 left/27 right; rank 29','diagnostic_threshold':.51,'comparison':'strictly_greater','silence_shortcut':False}
    if config!=expected:raise ValueError('Unsupported activity configuration')
    model=artifact.get('model')
    if not isinstance(model,dict) or not model:raise ValueError('Invalid model mapping')
    try: model_json=json.dumps(model,allow_nan=False)
    except (TypeError,ValueError,OverflowError):raise ValueError('Invalid model JSON') from None
    if len(model_json.encode())>65536 or model.get('revision')!='0983900f136173015f3c5d0b116be014edd33905':raise ValueError('Unsupported model identity')
    assets=model.get('assets')
    if not isinstance(assets,dict) or not isinstance(assets.get(CHECKPOINT),dict) or assets[CHECKPOINT].get('sha256')!=CHECKPOINT_SHA:raise ValueError('Checkpoint identity mismatch')
    count=1+frames//315
    if isinstance(artifact.get('frame_count'),bool) or not isinstance(artifact.get('frame_count'),int) or artifact.get('frame_count')!=count or not _sha(artifact.get('implementation_fingerprint')):raise ValueError('Frame/provenance metadata invalid')
    arrays={}
    for name in ('frame_centers_seconds','raw_logits','raw_scores','author_smoothed_scores'):
        value=artifact.get(name)
        if not isinstance(value,list) or len(value)!=count or any(not _finite(x) for x in value):raise ValueError('Invalid bounded array: '+name)
        arrays[name]=np.asarray(value,dtype=np.float64)
    centers=arrays['frame_centers_seconds']
    if not np.allclose(centers,np.arange(count)/70,rtol=0,atol=1e-10):raise ValueError('Frame clock mismatch')
    raw=arrays['raw_scores'];smooth=arrays['author_smoothed_scores']
    if np.any((raw<0)|(raw>1)) or np.any((smooth<0)|(smooth>1)):raise ValueError('Invalid score range')
    logits=arrays['raw_logits'];sigmoid=np.exp(-np.logaddexp(0,-logits))
    if not np.allclose(raw,sigmoid,rtol=1e-6,atol=1e-7):raise ValueError('Raw logit/score mismatch')
    for start in range(0,count,1024):
        end=min(count,start+1024)
        indices=np.clip(np.arange(start-28,end+27),0,count-1)
        expected_smooth=np.partition(np.lib.stride_tricks.sliding_window_view(raw[indices],56),28,axis=1)[:,28]
        if not np.array_equal(smooth[start:end],expected_smooth):raise ValueError('Author smoothing mismatch')
    if isinstance(artifact.get('author_threshold_pass_frames'),bool) or not isinstance(artifact.get('author_threshold_pass_frames'),int):raise ValueError('Invalid pass count')
    if artifact.get('author_threshold_pass_frames')!=int(np.count_nonzero(smooth>.51)) or not _finite(artifact.get('raw_max')) or not _finite(artifact.get('smoothed_max')) or abs(artifact['raw_max']-raw.max())>1e-7 or abs(artifact['smoothed_max']-smooth.max())>1e-7:raise ValueError('Aggregate metadata mismatch')
    ends=np.minimum(np.r_[centers[1:],duration],duration)
    weights=np.maximum(0,np.minimum(ends,end_seconds)-np.maximum(centers,start_seconds))
    selected=weights>0
    center_selected=(centers>=start_seconds)&(centers<end_seconds)
    covered=max(0.,min(end_seconds,duration)-start_seconds)
    unknown=max(0.,end_seconds-max(start_seconds,duration))
    if abs(float(weights.sum())-covered)>1e-10:raise ValueError('Display bin coverage mismatch')
    fields={}
    for name,values in [('raw',raw),('author_smoothed',smooth)]:
        fields[name]={'max_on_intersected_display_bins':float(values[selected].max()) if selected.any() else None,'thresholded_display_bin_duration_seconds':float(weights[values>.51].sum()),'strict_threshold':.51,'positive_duration_bin_count':int(np.count_nonzero(selected&(values>.51)))}
    projection={'source_sha256':source_sha256,'source_duration_seconds':header,'canonical':canonical,'model':model,'configuration':config,'implementation_fingerprint':artifact['implementation_fingerprint'],'arrays':{k:hashlib.sha256(v.astype('<f8').tobytes()).hexdigest() for k,v in arrays.items()}}
    policy='voice-activity-query-leftcenter-v1'
    artifact_hash=_json_hash(projection)
    query_hash=_json_hash({'policy':policy,'artifact_semantic_sha256':artifact_hash,'source_sha256':source_sha256,'start_seconds':start_seconds,'end_seconds':end_seconds})
    return {'query_policy_version':policy,'query_sha256':query_hash,'status':'passage_score_observations','source_sha256':source_sha256,'model_sha256':_json_hash(model),'artifact_semantic_sha256':_json_hash(projection),'implementation_fingerprint':artifact['implementation_fingerprint'],'start_seconds':start_seconds,'end_seconds':end_seconds,'covered_display_bin_seconds':covered,'unknown_requested_seconds':unknown,'intersected_positive_length_bins':int(selected.sum()),'centers_inside_passage':int(center_selected.sum()),'observations':fields,'interval_convention':'halfopen left-center bins clipped to canonical duration; terminal zero-length bin excluded','limitations':['Thresholded display-bin duration is not actual voice duration.','Low scores do not establish voice absence, instrumental audio or unintelligible lyrics.','Canonical/header discrepancy leaves any uncovered requested tail unknown.','No PANN conversion or production lyric gate decision.']}
