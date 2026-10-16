"""Synthetic PCM construction tests, not section recognition or listening proof."""
import importlib.util
from pathlib import Path
import numpy as np
import pytest

s=importlib.util.spec_from_file_location('new_labelled_outro',Path(__file__).with_name('labelled_outro.py'));C=importlib.util.module_from_spec(s);s.loader.exec_module(C)
def fixture():
    rate=8000;bar=4000;n=24*bar;axis=np.arange(n);voice=np.repeat((.02*np.sin(axis*.031))[:,None],2,axis=1).astype(np.float32)
    source=(np.repeat((.13*np.sin(axis*.007))[:,None],2,axis=1)+voice).astype(np.float32)
    bed=np.repeat((.11*np.sin(np.arange(8*bar)*np.pi/200))[:,None],2,axis=1).astype(np.float32)
    effect=np.repeat((.005*np.sin(np.linspace(0,np.pi,bar//2)))[:,None],2,axis=1).astype(np.float32);effect[[0,-1]]=0
    kwargs={'cut_frame':16*bar,'previous_bar_frame':15*bar,'observed_downbeats_frames':list(range(0,n+1,bar)),
        'bed_bar_offsets_frames':list(range(0,len(bed)+1,bar)),'original_identity':{'bytes':100,'sha256':'a'*64}}
    return source,voice,bed,effect,effect.copy(),rate,kwargs

def test_cut_prefix_and_exact_eight_bar_outro_have_no_extra_effect_time():
    source,voice,bed,pre,final,rate,k=fixture();before=[C.pcm_identity(v) for v in (source,voice,bed,pre,final)]
    output,record=C.assemble(source,voice,bed,pre,final,rate,**k);cut=k['cut_frame'];half=(cut-k['previous_bar_frame'])//2
    assert len(output)==cut+len(bed) and np.array_equal(output[:cut-half],source[:cut-half])
    assert np.array_equal(output[cut:-len(final)],bed[:-len(final)])
    assert np.array_equal(output[-len(final):],(bed[-len(final):].astype(np.float64)+final).astype(np.float32))
    assert record['retained_source_range_frames']==[0,cut] and record['omitted_source_range_frames']==[cut,len(source)]
    assert record['pre_sweep_source_range_frames']==[cut-half,cut] and record['final_sweep_output_range_frames']==[len(output)-len(final),len(output)]
    assert record['outro_frames']==len(bed) and record['inserted_gap_frames']==0 and record['original_full_EOF_preserved'] is False
    assert before==[C.pcm_identity(v) for v in (source,voice,bed,pre,final)]
    review=C.review(source,voice,bed,output,pre,final,rate,**k)
    assert review['accepted'] is True and review['musical_acceptance'] is False and review['section_end_verified'] is False

def test_cut_equal_original_EOF_is_valid_without_padding():
    source,voice,bed,pre,final,rate,k=fixture();k.update(cut_frame=len(source),previous_bar_frame=len(source)-4000)
    output,record=C.assemble(source,voice,bed,pre,final,rate,**k)
    assert len(output)==len(source)+len(bed) and record['omitted_source_range_frames']==[len(source),len(source)]
    assert record['original_full_EOF_preserved'] is True
    assert C.review(source,voice,bed,output,pre,final,rate,**k)['accepted'] is True

def test_wrong_boundaries_bed_effects_and_file_identity_are_refused():
    for fault in ('unobserved','not_consecutive','seven_bars','short_effect','effect_endpoint','file_pin','bool_cut'):
        source,voice,bed,pre,final,rate,k=fixture()
        if fault=='unobserved':k['cut_frame']-=1
        elif fault=='not_consecutive':k['previous_bar_frame']-=4000
        elif fault=='seven_bars':k['bed_bar_offsets_frames']=k['bed_bar_offsets_frames'][:-1]
        elif fault=='short_effect':final=final[:-1]
        elif fault=='effect_endpoint':pre[-1]=.2
        elif fault=='file_pin':k['original_identity']['sha256']='invalid'
        else:k['cut_frame']=True
        with pytest.raises(ValueError):C.assemble(source,voice,bed,pre,final,rate,**k)

def test_review_refuses_gap_wrong_phase_click_extra_fx_and_future_voice():
    source,voice,bed,pre,final,rate,k=fixture();valid,_=C.assemble(source,voice,bed,pre,final,rate,**k);cut=k['cut_frame']
    for fault in ('gap','phase','click','effect_mask','future_voice'):
        changed=valid.copy()
        if fault=='gap':changed[cut:cut+4000]=0
        elif fault=='phase':changed[cut:cut+10000]=np.roll(bed[:10000],100,axis=0)
        elif fault=='click':changed[cut-1,0]+=.1
        elif fault=='effect_mask':changed[cut-2000:cut]+=.2
        else:changed[cut:cut+4000]+=voice[cut:cut+4000]
        result=C.review(source,voice,bed,changed,pre,final,rate,**k)
        assert result['accepted'] is False and result['status']=='failed_declared_cut_construction'

def test_review_accepts_float32_roundoff_but_never_mastering_or_section_truth():
    source,voice,bed,pre,final,rate,k=fixture();output,_=C.assemble(source,voice,bed,pre,final,rate,**k)
    changed=np.nextafter(output,np.float32(np.inf));result=C.review(source,voice,bed,changed,pre,final,rate,**k)
    assert result['accepted'] is True and result['single_global_master_still_required'] is True
    assert result['professional_audio_review_passed'] is result['section_end_verified'] is False
    assert result['original_source_identity']==k['original_identity']

def test_loud_sweep_cannot_mask_cancelled_dry_music():
    source,voice,bed,pre,final,rate,k=fixture();cut=k['cut_frame'];half=len(pre);fade=cut-half
    center=np.linspace(-1,1,half);envelope=(.2*np.exp(-(center/.1)**2)).astype(np.float32)
    bed[-half:]=envelope[:,None];source[k['previous_bar_frame']:fade]=voice[k['previous_bar_frame']:fade]
    source[fade:cut]=(voice[fade:cut].astype(np.float64)-bed[-half:]).astype(np.float32)
    pre[:]=(.3*np.hanning(half))[:,None];pre[[0,-1]]=0
    output,_=C.assemble(source,voice,bed,pre,final,rate,**k);result=C.review(source,voice,bed,output,pre,final,rate,**k)
    assert result['reference_PCM_matches_with_float32_tolerance'] is True
    assert result['dry_prebar_energy']['passed'] is False and result['accepted'] is False
