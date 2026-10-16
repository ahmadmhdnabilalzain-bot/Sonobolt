"""Declared source cut plus eight-bar bed; no section-end selection or mastering."""
import hashlib
import math
import re
import time
import numpy as np

def require(value):
    if not value:raise ValueError('labelled_outro_geometry_invalid')
def pcm(value):
    require(isinstance(value,np.ndarray) and value.dtype==np.float32 and value.ndim==2 and value.shape[1]==2 and len(value)>0 and np.isfinite(value).all() and np.max(np.abs(value))<=1e6)
def pcm_identity(value):
    pcm(value);return {'frames':len(value),'channels':2,'PCM_sha256':hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest()}
def _release_gain(plan,start,end):
    gains=np.ones(end-start,dtype=np.float64)
    if plan is None:return gains
    a,b=plan['ramp_frames'];lo=max(start,a);hi=min(end,b)
    if lo<hi:
        phase=(np.arange(lo,hi,dtype=np.float64)-a)/(b-a-1)*np.pi/2
        gains[lo-start:hi-start]=np.cos(phase)**2
    if b<=end:gains[max(0,b-start):]=0.
    return gains

def plan_pickup_release(vocals,rate,*,cut_frame,previous_bar_frame,protected_word_end_frame,next_context_start_frame,diagnostic_sink=None,clock=time.monotonic):
    started=clock();require(type(started) in (int,float) and math.isfinite(started))
    def deadline():require(clock()-started<10.)
    deadline();pcm(vocals)
    require(type(rate) is int and 8000<=rate<=192000)
    require(all(type(v) is int for v in (cut_frame,previous_bar_frame,protected_word_end_frame,next_context_start_frame)))
    require(0<=previous_bar_frame<protected_word_end_frame<next_context_start_frame<cut_frame<=len(vocals))
    before=pcm_identity(vocals);bar=cut_frame-previous_bar_frame;fade=previous_bar_frame+bar//2
    margin=round(.1*rate);hop=max(1,round(.05*rate));ramp=max(2,round(.02*rate))
    begin=max(fade,protected_word_end_frame+margin);end=next_context_start_frame
    require(begin<end)
    energy=[]
    for start in range(0,len(vocals),hop):
        deadline();part=vocals[start:start+hop].astype(np.float64);energy.append(float(np.sqrt(np.mean(part*part))))
    strongest=float(np.quantile(energy,.99));threshold=max(10**(-45/20),strongest*10**(-24/20))
    cells=[{'start_frame':i*hop,'end_frame':(i+1)*hop,'rms':energy[i],'quiet':energy[i]<threshold}
        for i in range((begin+hop-1)//hop,end//hop)]
    evidence={'policy':'measured_next_context_pickup_release_v1','quiet_cells':cells,'search_range_frames':[begin,end],
        'threshold_rms':threshold,'strongest_99th_percentile_window_rms':strongest,
        'threshold_method':'existing50ms_relative24dB_absolute45dB_vocal_activity_estimate',
        'protected_word_end_frame':protected_word_end_frame,'minimum_tail_margin_frames':margin,
        'next_context_start_frame':next_context_start_frame,'section_end_verified':False,'physical_vocal_tail_verified':False}
    if diagnostic_sink is not None:diagnostic_sink(evidence)
    deadline();require(pcm_identity(vocals)==before and strongest>=threshold)
    runs=[];first=None
    for cell in cells:
        if cell['quiet']:
            if first is None:first=cell['start_frame']
            if cell['end_frame']-first>=round(.15*rate):runs.append((first,cell['end_frame']))
        else:first=None
    require(runs);quiet_start,quiet_end=runs[-1];a,b=quiet_end-ramp,quiet_end
    require(begin<=quiet_start<=a<b<=next_context_start_frame and b-a==ramp)
    plan={**evidence,'cut_frame':cut_frame,'previous_bar_frame':previous_bar_frame,
        'vocal_PCM_identity':before,'quiet_run_frames':[quiet_start,quiet_end],'ramp_frames':[a,b],
        'preserved_vocal_unity_range_frames':[0,a],'removed_vocal_range_frames':[b,cut_frame],
        'body_edited_range_frames':[fade,cut_frame],'minimum_quiet_frames':round(.15*rate),
        'deadline_seconds':10,'deadline_checked':True,'next_word_onset_is_ASR_estimate':True,
        'residual_stem_and_remix_risks_unqualified':True}
    gain=_release_gain(plan,fade,cut_frame)
    plan['vocal_gain_trace']={'unity_range_frames':[0,a],'cosine_squared_ramp_frames':[a,b],
        'zero_range_frames':[b,cut_frame],'halfbar_gain_float64_sha256':hashlib.sha256(gain.tobytes()).hexdigest()}
    deadline();require(pcm_identity(vocals)==before);return plan

def geometry(source,vocals,bed,pre_sweep,final_sweep,rate,*,cut_frame,previous_bar_frame,observed_downbeats_frames,bed_bar_offsets_frames,original_identity,vocal_release=None):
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
    if vocal_release is not None:
        require(type(vocal_release) is dict)
        expected=plan_pickup_release(vocals,rate,cut_frame=cut_frame,previous_bar_frame=previous_bar_frame,
            protected_word_end_frame=vocal_release.get('protected_word_end_frame'),next_context_start_frame=vocal_release.get('next_context_start_frame'))
        require(vocal_release==expected)
    return fade,final_start

def assemble(source,vocals,bed,pre_sweep,final_sweep,rate,**kwargs):
    fade,final_start=geometry(source,vocals,bed,pre_sweep,final_sweep,rate,**kwargs);cut=kwargs['cut_frame'];half=cut-fade
    phase=np.linspace(0,np.pi/2,half);a=np.cos(phase)**2;b=np.sin(phase)**2;a[0],a[-1]=1.,0.;b[0],b[-1]=0.,1.
    dry=source[fade:cut].astype(np.float64)-vocals[fade:cut].astype(np.float64)
    release=kwargs.get('vocal_release');gain=_release_gain(release,fade,cut)
    join=(dry*a[:,None]+bed[-half:].astype(np.float64)*b[:,None]+vocals[fade:cut].astype(np.float64)*gain[:,None]+pre_sweep.astype(np.float64)).astype(np.float32)
    output=np.concatenate((source[:fade],join,bed.copy()));output[cut+final_start:]=(output[cut+final_start:].astype(np.float64)+final_sweep.astype(np.float64)).astype(np.float32)
    pcm(output)
    record={'policy':'declared_labelled_cut_eight_bar_outro_v1','sample_rate_hz':rate,'original_source_identity':kwargs['original_identity'],
        'source_file_identity_verified_by_caller_required':True,'source_PCM_identity':pcm_identity(source),'vocal_PCM_identity':pcm_identity(vocals),'bed_PCM_identity':pcm_identity(bed),
        'retained_source_range_frames':[0,cut],'omitted_source_range_frames':[cut,len(source)],'original_full_EOF_preserved':cut==len(source),
        'unchanged_source_prefix_range_frames':[0,fade],'pre_sweep_source_range_frames':[fade,cut],'outro_output_range_frames':[cut,len(output)],
        'final_sweep_output_range_frames':[cut+final_start,len(output)],'outro_frames':len(bed),'outro_bars':8,'inserted_gap_frames':0,
        'saved_vocal_unity_gain_until_cut':True,'future_original_vocals_added':False,'section_end_verified':False,'musical_acceptance':False,'professional_audio_review_passed':False}
    if release is not None:record.update(saved_vocal_unity_gain_until_cut=False,vocal_release=release,body_edited_range_frames=[fade,cut])
    return output,record

def review(source,vocals,bed,actual_output,pre_sweep,final_sweep,rate,**kwargs):
    fade,final_start=geometry(source,vocals,bed,pre_sweep,final_sweep,rate,**kwargs);pcm(actual_output)
    arrays=(source,vocals,bed,pre_sweep,final_sweep);before=[pcm_identity(v) for v in arrays];cut=kwargs['cut_frame'];previous=kwargs['previous_bar_frame'];half=cut-fade
    expected=np.empty((cut+len(bed),2),dtype=np.float32);expected[:fade]=source[:fade];expected[cut:]=bed
    weights=np.linspace(0.,1.,half);outgoing=np.cos(weights*np.pi/2)**2;incoming=np.sin(weights*np.pi/2)**2
    outgoing[0],outgoing[-1]=1.,0.;incoming[0],incoming[-1]=0.,1.
    original_dry=source[fade:cut].astype(np.float64)-vocals[fade:cut].astype(np.float64)
    release=kwargs.get('vocal_release');gain=_release_gain(release,fade,cut)
    expected[fade:cut]=(original_dry*outgoing[:,None]+bed[-half:].astype(np.float64)*incoming[:,None]+vocals[fade:cut].astype(np.float64)*gain[:,None]+pre_sweep.astype(np.float64)).astype(np.float32)
    expected[cut+final_start:]=(bed[final_start:].astype(np.float64)+final_sweep.astype(np.float64)).astype(np.float32)
    same_geometry=actual_output.shape==expected.shape
    tolerance=8*np.finfo(np.float32).eps*np.maximum(1.,np.abs(expected.astype(np.float64)))
    matched=bool(same_geometry and np.all(np.abs(actual_output.astype(np.float64)-expected.astype(np.float64))<=tolerance))
    rms=lambda value:float(np.sqrt(np.mean(np.square(value,dtype=np.float64))))
    dry_floor_reference=min(rms(source[previous:cut].astype(np.float64)-vocals[previous:cut]),rms(bed[-(cut-previous):]))
    dry_ratio=None;dry_pass=False
    if same_geometry and dry_floor_reference>0:
        retained_gain=_release_gain(release,previous,cut)
        dry=actual_output[previous:cut].astype(np.float64)-vocals[previous:cut].astype(np.float64)*retained_gain[:,None];dry[-half:]-=pre_sweep
        measured=rms(dry);dry_pass=measured>=dry_floor_reference*10**(-3/20);dry_ratio=20*math.log10(measured/dry_floor_reference) if measured>0 else None
    unchanged=before==[pcm_identity(v) for v in arrays];accepted=matched and dry_pass and unchanged
    record={'policy':'declared_labelled_cut_eight_bar_reference_v1','status':'passed_declared_cut_construction' if accepted else 'failed_declared_cut_construction','accepted':accepted,
        'original_source_identity':kwargs['original_identity'],'source_PCM_identity':before[0],'reference_PCM_identity':pcm_identity(expected),'actual_PCM_identity':pcm_identity(actual_output),
        'retained_source_range_frames':[0,cut],'omitted_source_range_frames':[cut,len(source)],'reference_PCM_matches_with_float32_tolerance':matched,
        'inputs_unchanged':unchanged,'dry_prebar_energy':{'applicable':dry_floor_reference>0,'passed':dry_pass,'ratio_dB':dry_ratio,'floor_dB':-3,
            'effect_and_saved_vocals_excluded':True,'policy_origin':'existing project min-original-dry/periodic-bed RMS heuristic; not a production standard'},
        'section_end_verified':False,'musical_acceptance':False,'professional_audio_review_passed':False,'single_global_master_still_required':True}
    if release is not None:record.update(vocal_release=release,physical_vocal_tail_verified=False,saved_vocal_unity_gain_until_cut=False,
        unchanged_source_prefix_range_frames=[0,fade],body_edited_range_frames=[fade,cut])
    return record
