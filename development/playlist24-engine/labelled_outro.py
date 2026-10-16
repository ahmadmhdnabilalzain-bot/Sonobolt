"""Declared source cut plus eight-bar bed; no section-end selection or mastering."""
import hashlib
import math
import re
import numpy as np

def require(value):
    if not value:raise ValueError('labelled_outro_geometry_invalid')
def pcm(value):
    require(isinstance(value,np.ndarray) and value.dtype==np.float32 and value.ndim==2 and value.shape[1]==2 and len(value)>0 and np.isfinite(value).all() and np.max(np.abs(value))<=1e6)
def pcm_identity(value):
    pcm(value);return {'frames':len(value),'channels':2,'PCM_sha256':hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest()}
def geometry(source,vocals,bed,pre_sweep,final_sweep,rate,*,cut_frame,previous_bar_frame,observed_downbeats_frames,bed_bar_offsets_frames,original_identity):
    for value in (source,vocals,bed,pre_sweep,final_sweep):pcm(value)
    require(source.shape==vocals.shape and type(rate) is int and 8000<=rate<=192000)
    require(type(cut_frame) is int and type(previous_bar_frame) is int and 0<=previous_bar_frame<cut_frame<=len(source))
    require(type(original_identity) is dict and type(original_identity.get('bytes')) is int and original_identity['bytes']>0 and type(original_identity.get('sha256')) is str and re.fullmatch('[0-9a-f]{64}',original_identity['sha256']))
    anchors=observed_downbeats_frames;require(isinstance(anchors,(list,tuple)) and len(anchors)>=2 and all(type(v) is int and 0<=v<=len(source) for v in anchors) and all(b>a for a,b in zip(anchors,anchors[1:])))
    require(cut_frame in anchors and anchors.index(cut_frame)>0 and anchors[anchors.index(cut_frame)-1]==previous_bar_frame)
    offsets=bed_bar_offsets_frames;require(isinstance(offsets,(list,tuple)) and len(offsets)==9 and offsets[0]==0 and offsets[-1]==len(bed) and all(type(v) is int for v in offsets) and all(b>a for a,b in zip(offsets,offsets[1:])))
    widths=np.diff(offsets);bar=cut_frame-previous_bar_frame;median=float(np.median(widths))
    require(bar>=4 and max(abs(widths/median-1))<=.03 and abs(bar/median-1)<=.03 and bar<=len(bed))
    fade=previous_bar_frame+bar//2;final_start=offsets[-2]+int(widths[-1])//2
    require(pre_sweep.shape==(cut_frame-fade,2) and final_sweep.shape==(len(bed)-final_start,2))
    require(not np.any(pre_sweep[[0,-1]]) and not np.any(final_sweep[[0,-1]]))
    return fade,final_start

def assemble(source,vocals,bed,pre_sweep,final_sweep,rate,**kwargs):
    fade,final_start=geometry(source,vocals,bed,pre_sweep,final_sweep,rate,**kwargs);cut=kwargs['cut_frame'];half=cut-fade
    phase=np.linspace(0,np.pi/2,half);a=np.cos(phase)**2;b=np.sin(phase)**2;a[0],a[-1]=1.,0.;b[0],b[-1]=0.,1.
    dry=source[fade:cut].astype(np.float64)-vocals[fade:cut].astype(np.float64)
    join=(dry*a[:,None]+bed[-half:].astype(np.float64)*b[:,None]+vocals[fade:cut].astype(np.float64)+pre_sweep.astype(np.float64)).astype(np.float32)
    output=np.concatenate((source[:fade],join,bed.copy()));output[cut+final_start:]=(output[cut+final_start:].astype(np.float64)+final_sweep.astype(np.float64)).astype(np.float32)
    pcm(output)
    return output,{'policy':'declared_labelled_cut_eight_bar_outro_v1','sample_rate_hz':rate,'original_source_identity':kwargs['original_identity'],
        'source_file_identity_verified_by_caller_required':True,'source_PCM_identity':pcm_identity(source),'vocal_PCM_identity':pcm_identity(vocals),'bed_PCM_identity':pcm_identity(bed),
        'retained_source_range_frames':[0,cut],'omitted_source_range_frames':[cut,len(source)],'original_full_EOF_preserved':cut==len(source),
        'unchanged_source_prefix_range_frames':[0,fade],'pre_sweep_source_range_frames':[fade,cut],'outro_output_range_frames':[cut,len(output)],
        'final_sweep_output_range_frames':[cut+final_start,len(output)],'outro_frames':len(bed),'outro_bars':8,'inserted_gap_frames':0,
        'saved_vocal_unity_gain_until_cut':True,'future_original_vocals_added':False,'section_end_verified':False,'musical_acceptance':False,'professional_audio_review_passed':False}

def review(source,vocals,bed,actual_output,pre_sweep,final_sweep,rate,**kwargs):
    fade,final_start=geometry(source,vocals,bed,pre_sweep,final_sweep,rate,**kwargs);pcm(actual_output)
    arrays=(source,vocals,bed,pre_sweep,final_sweep);before=[pcm_identity(v) for v in arrays];cut=kwargs['cut_frame'];previous=kwargs['previous_bar_frame'];half=cut-fade
    expected=np.empty((cut+len(bed),2),dtype=np.float32);expected[:fade]=source[:fade];expected[cut:]=bed
    weights=np.linspace(0.,1.,half);outgoing=np.cos(weights*np.pi/2)**2;incoming=np.sin(weights*np.pi/2)**2
    outgoing[0],outgoing[-1]=1.,0.;incoming[0],incoming[-1]=0.,1.
    original_dry=source[fade:cut].astype(np.float64)-vocals[fade:cut].astype(np.float64)
    expected[fade:cut]=(original_dry*outgoing[:,None]+bed[-half:].astype(np.float64)*incoming[:,None]+vocals[fade:cut].astype(np.float64)+pre_sweep.astype(np.float64)).astype(np.float32)
    expected[cut+final_start:]=(bed[final_start:].astype(np.float64)+final_sweep.astype(np.float64)).astype(np.float32)
    same_geometry=actual_output.shape==expected.shape
    tolerance=8*np.finfo(np.float32).eps*np.maximum(1.,np.abs(expected.astype(np.float64)))
    matched=bool(same_geometry and np.all(np.abs(actual_output.astype(np.float64)-expected.astype(np.float64))<=tolerance))
    rms=lambda value:float(np.sqrt(np.mean(np.square(value,dtype=np.float64))))
    dry_floor_reference=min(rms(source[previous:cut].astype(np.float64)-vocals[previous:cut]),rms(bed[-(cut-previous):]))
    dry_ratio=None;dry_pass=False
    if same_geometry and dry_floor_reference>0:
        dry=actual_output[previous:cut].astype(np.float64)-vocals[previous:cut].astype(np.float64);dry[-half:]-=pre_sweep
        measured=rms(dry);dry_pass=measured>=dry_floor_reference*10**(-3/20);dry_ratio=20*math.log10(measured/dry_floor_reference) if measured>0 else None
    unchanged=before==[pcm_identity(v) for v in arrays];accepted=matched and dry_pass and unchanged
    return {'policy':'declared_labelled_cut_eight_bar_reference_v1','status':'passed_declared_cut_construction' if accepted else 'failed_declared_cut_construction','accepted':accepted,
        'original_source_identity':kwargs['original_identity'],'source_PCM_identity':before[0],'reference_PCM_identity':pcm_identity(expected),'actual_PCM_identity':pcm_identity(actual_output),
        'retained_source_range_frames':[0,cut],'omitted_source_range_frames':[cut,len(source)],'reference_PCM_matches_with_float32_tolerance':matched,
        'inputs_unchanged':unchanged,'dry_prebar_energy':{'applicable':dry_floor_reference>0,'passed':dry_pass,'ratio_dB':dry_ratio,'floor_dB':-3,
            'effect_and_saved_vocals_excluded':True,'policy_origin':'existing project min-original-dry/periodic-bed RMS heuristic; not a production standard'},
        'section_end_verified':False,'musical_acceptance':False,'professional_audio_review_passed':False,'single_global_master_still_required':True}
