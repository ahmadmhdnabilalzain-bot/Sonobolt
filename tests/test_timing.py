import numpy as np
import pytest
from djai.timing import observe_timing,attack_candidates


def test_triplet_offbeats_remain_observations_with_variable_tempo():
    beats=np.array([0.,.5,1.1,1.8,2.6,3.5])
    onsets=sorted([float(b+phase*(end-b)) for b,end in zip(beats,beats[1:]) for phase in [0,2/3]])
    result=observe_timing(onsets,beats)
    assert result['two_attack_beat_observation']['eligible_beats']==5
    assert result['two_attack_beat_observation']['median_offbeat_phase']==pytest.approx(2/3)
    assert result['subdivision_alternatives'][1]['median_absolute_residual_ms']<1e-10
    assert result['subdivision_alternatives'][0]['median_absolute_residual_ms']>20


def test_no_reference_and_outside_events():
    assert observe_timing([1,2],[])['status']=='unavailable'
    result=observe_timing([.5,1.,1.5,2.5],[1.,2.])
    assert result['outside_reference_count']==2
    assert [r['phase'] for r in result['events']]==[0.,.5]


def test_silence_does_not_become_attack():
    flux=np.zeros(100);flux[[10,40,70]]=1
    assert not attack_candidates(flux,np.full(100,-90),1000,10,1)['events']
    rows=attack_candidates(flux,np.full(100,-20),1000,10,1)['events']
    assert [r['time_seconds'] for r in rows]==[.1,.4,.7]


def test_duplicate_reference_beats_rejected():
    with pytest.raises(ValueError):
        observe_timing([.5],[0,1,1])


def test_more_than_two_attacks_does_not_claim_two_attack_pattern():
    assert observe_timing([0,.1,.6,.9],[0,1])['two_attack_beat_observation']['eligible_beats']==0


@pytest.mark.parametrize('sr,hop,duration',[(float('nan'),512,1),(22050,float('inf'),1),(22050,512,float('nan')),(True,512,1)])
def test_invalid_timeline_controls(sr,hop,duration):
    with pytest.raises(ValueError):
        attack_candidates(np.zeros(5),np.zeros(5),sr,hop,duration)


def test_final_beat_and_no_inside_attacks_are_explicit():
    result=observe_timing([1,2],[0,1])
    assert result['status']=='unavailable' and result['outside_reference_count']==2


def test_quiet_peak_does_not_suppress_eligible_nearby_attack():
    flux=np.zeros(20);flux[5]=1.;flux[7]=.5
    levels=np.full(20,-90.);levels[7]=-20
    result=attack_candidates(flux,levels,22050,512,1)
    assert len(result['events'])==1
    assert result['events'][0]['time_seconds']==pytest.approx(7*512/22050)


def test_quantized_attack_distance_is_at_least_50ms():
    flux=np.zeros(20);flux[5]=1;flux[7]=.8
    assert len(attack_candidates(flux,np.zeros(20),22050,512,1)['events'])==1
