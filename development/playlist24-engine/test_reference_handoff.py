"""Independent construction negatives. Cloud only; no expert-listening claim."""
import importlib.util
from pathlib import Path

import numpy as np


def load(name,path):
    loader=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(loader)
    loader.loader.exec_module(module)
    return module


R=load('reference_handoff_controls',Path(__file__).with_name('reference_handoff.py'))
D=load('reference_actual_outro_producer',Path(__file__).resolve().parents[1]/'mvsep-outro-loop/runner.py')


def fixture(*,cancellation=False):
    rate,bar=8000,16000
    entry,previous,frames=8*bar,7*bar,10*bar
    time=np.arange(bar)/rate
    beat=np.zeros(bar,np.float64)
    for start in (0,6000,10000):
        pulse=np.sin(2*np.pi*60*np.arange(400)/rate)*np.exp(-np.arange(400)/100)
        beat[start:start+400]+=.16*pulse
    for start in range(0,12000,2000):
        beat[start:start+80]+=.008*np.hanning(80)
    # A real rest before the next downbeat is valid construction, not a gap edit.
    beat[12000:]=0
    phrase=np.concatenate([beat*gain for gain in (1.,.85,1.1,.9)])
    bed_mono=np.tile(phrase,2)
    bed=np.column_stack((bed_mono,.9*bed_mono)).astype(np.float32)
    instrumental=np.tile(bed,(2,1))[:frames]*np.float32(.95)
    vocal_time=np.arange(frames-previous)/rate
    vocals=np.zeros((frames,2),np.float32)
    vocals[previous:,0]=.04*np.sin(2*np.pi*233*vocal_time)
    vocals[previous:,1]=.035*np.sin(2*np.pi*237*vocal_time)
    effect=np.column_stack((np.sin(2*np.pi*317*time),np.sin(2*np.pi*353*time)))
    effect=(effect*(.025*np.sin(np.linspace(0.,np.pi,bar))**2)[:,None]).astype(np.float32)
    effect[[0,-1]]=0
    if cancellation:
        # Concentrate the dry reference around the crossfade midpoint, where
        # opposite-phase music cancels despite an exact valid assembly equation.
        centered=np.zeros(bar,np.float64)
        centered[6000:10000]=.125*np.sin(2*np.pi*80*np.arange(4000)/rate)
        bed=np.column_stack((np.tile(centered,8),np.tile(centered,8))).astype(np.float32)
        instrumental[previous:entry]=-bed[-bar:]
        vocals[previous:entry]=0
        noise=np.where(np.arange(bar)%2, .2,-.2)*np.hanning(bar)
        effect=np.column_stack((noise,noise)).astype(np.float32)
        effect[[0,-1]]=0
    source=(instrumental.astype(np.float64)+vocals).astype(np.float32)
    kwargs=dict(entry_frame=entry,previous_bar_frame=previous,
        observed_downbeats_frames=list(range(0,frames+1,bar)),
        bed_bar_offsets_frames=list(range(0,len(bed)+1,bar)),end_fade_frames=4410)
    actual,_=D.assemble_outro(source,vocals,bed,effect,rate,**kwargs)
    return source,vocals,bed,actual,effect,rate,kwargs


def review(values,**changes):
    source,vocals,bed,actual,effect,rate,kwargs=values
    return R.review_outro(source,vocals,bed,actual,effect,rate,**dict(kwargs,**changes))


def rejected(result):
    assert result['accepted'] is False


def test_actual_producer_with_normal_percussive_rests_passes_without_input_mutation():
    values=fixture()
    before=[array.tobytes() for array in values[:5]]
    result=review(values)
    assert result['accepted'] is True
    assert result['status']=='passed_reference_engineering_contract'
    assert result['musical_acceptance'] is result['professional_qualified'] is False
    assert result['legacy_M_S']['advisory'] is True and result['legacy_M_S']['meter_called'] is False
    assert result['preservation']['whole_reference']['matched'] is True
    assert result['phase_and_edges']['same_periodic_bed_phase'] is True
    assert result['inputs_unchanged'] is True
    assert before==[array.tobytes() for array in values[:5]]


def test_half_second_gap_around_entry_is_rejected_even_when_duration_and_grid_stay_equal():
    values=list(fixture());entry=values[-1]['entry_frame']
    values[3]=values[3].copy();values[3][entry-2000:entry+2000]=0
    rejected(review(values))


def test_nine_dB_transition_bar_attenuation_is_rejected():
    values=list(fixture());kwargs=values[-1]
    values[3]=values[3].copy()
    values[3][kwargs['previous_bar_frame']:kwargs['entry_frame']]*=np.float32(10**(-9/20))
    rejected(review(values))


def test_one_beat_wrong_incoming_bed_phase_is_rejected():
    values=list(fixture())
    source,vocals,bed,actual,effect,rate,kwargs=values
    wrong,_=D.assemble_outro(source,vocals,np.roll(bed,4000,axis=0),effect,rate,**kwargs)
    values[3]=wrong
    result=review(values)
    rejected(result)
    assert result['phase_and_edges']['same_periodic_bed_phase'] is False


def test_single_added_click_sample_is_rejected_without_rejecting_reference_drums():
    values=list(fixture());entry=values[-1]['entry_frame']
    values[3]=values[3].copy();values[3][entry+1,0]+=.25
    result=review(values)
    rejected(result)
    assert 'added_boundary_discontinuity_or_adjacent_sample_defect' in result['reasons']


def test_removed_original_vocal_tail_is_rejected_while_bed_keeps_playing():
    values=list(fixture());source,vocals,bed,actual,effect,rate,kwargs=values
    values[3]=actual.copy()
    values[3][kwargs['entry_frame']:len(source)]-=vocals[kwargs['entry_frame']:]
    result=review(values)
    rejected(result)
    assert result['preservation']['regions']['retained_vocal_tail']['matched'] is False


def test_loud_FX_cannot_buy_acceptance_when_exact_construction_cancels_dry_music():
    values=fixture(cancellation=True)
    source,vocals,bed,actual,effect,rate,kwargs=values
    previous,entry=kwargs['previous_bar_frame'],kwargs['entry_frame']
    assert np.sqrt(np.mean(actual[previous:entry].astype(np.float64)**2))>np.sqrt(np.mean(bed[-16000:].astype(np.float64)**2))
    result=review(values)
    rejected(result)
    # The source author supplies explicit reconstruction/floor facts; this is
    # an exact producer output with a physical dry-energy deficit, not a mere
    # mismatched array that should fail the reconstruction contract alone.
    assert result['preservation']['whole_reference']['matched'] is True
    assert result['prebar_energy']['applicable'] is True and result['prebar_energy']['passed'] is False
    assert 'dry_prebar_energy_deficit_below_project_floor' in result['reasons']


def test_missing_nonconsecutive_or_unordered_observed_grid_is_not_accepted():
    values=fixture();kwargs=values[-1]
    anchors=kwargs['observed_downbeats_frames']
    for bad in ([],[x for x in anchors if x!=kwargs['previous_bar_frame']],
                anchors[:3]+[anchors[2]]+anchors[3:],list(reversed(anchors))):
        rejected(review(values,observed_downbeats_frames=bad))


def test_non_eight_bar_or_inconsistent_native_bed_offsets_are_not_accepted():
    values=fixture();offsets=values[-1]['bed_bar_offsets_frames']
    for bad in (offsets[:5],offsets[:-1],offsets[:-1]+[offsets[-1]-1],
                offsets[:3]+[True]+offsets[4:]):
        rejected(review(values,bed_bar_offsets_frames=bad))


def test_wrong_native_channel_dtype_nonfinite_or_output_extent_is_not_accepted():
    for index,change in ((0,lambda x:x[:,:1]),(1,lambda x:x[:-1]),
                         (2,lambda x:x.astype(np.float64)),(3,lambda x:x[:-1]),
                         (4,lambda x:np.full_like(x,np.nan))):
        values=list(fixture());values[index]=change(values[index])
        rejected(review(values))
    values=list(fixture());values[5]=8000.5
    rejected(review(values))


def test_single_FLOAT32_ULP_roundoff_remains_accepted_without_correction():
    values=list(fixture())
    values[3]=np.nextafter(values[3],np.float32(np.inf))
    before=values[3].tobytes()
    assert review(values)['accepted'] is True
    assert values[3].tobytes()==before


def test_final_fade_must_not_overlap_any_original_vocal_frame():
    values=fixture();source,vocals,bed,actual,effect,rate,kwargs=values
    available=kwargs['entry_frame']+len(bed)-len(source)
    assert available>kwargs['end_fade_frames']
    rejected(review(values,end_fade_frames=available+1))


def test_zero_dry_reference_is_unsupported_rather_than_a_fabricated_energy_pass():
    values=list(fixture());source,vocals,bed,actual,effect,rate,kwargs=values
    values[2]=np.zeros_like(bed)
    values[3],_=D.assemble_outro(source,vocals,values[2],effect,rate,**kwargs)
    result=review(values)
    rejected(result)
    assert result['preservation']['whole_reference']['matched'] is True
    assert result['status']=='unsupported_reference_engineering_contract'
    assert result['prebar_energy']['applicable'] is False and result['prebar_energy']['passed'] is None
