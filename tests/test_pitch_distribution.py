from copy import deepcopy
import math
import numpy as np
import pytest
from djai.pitch_distribution import pitch_distribution,validate_pitch_distribution


def row(time,cents):
    return {'time_seconds':time,'frequency_hz':440*2**(cents/1200) if cents is not None else None}


def test_quartertone_positions_are_not_snapped_to_twelve_notes():
    frames=[row(.005,50),row(.015,150),row(.025,250)]
    p=pitch_distribution(frames,.03,hop_seconds=.01)
    values=np.array([b['support_seconds'] for b in p['bins']])
    assert set(np.flatnonzero(values>1e-8))=={5,15,25}
    np.testing.assert_allclose(values[[5,15,25]],[.01,.01,.01],atol=1e-12)
    assert p['pitched_support_seconds']==pytest.approx(.03)
    assert p['unknown_seconds']==pytest.approx(0,abs=1e-12)


def test_octaves_fold_identically_and_circle_interpolates_across_zero():
    a=pitch_distribution([row(.005,-5)],.01,hop_seconds=.01)
    b=pitch_distribution([row(.005,1195)],.01,hop_seconds=.01)
    np.testing.assert_allclose([r['support_seconds'] for r in a['bins']],[r['support_seconds'] for r in b['bins']],atol=1e-12)
    assert a['bins'][0]['pitched_fraction']==pytest.approx(.5)
    assert a['bins'][-1]['pitched_fraction']==pytest.approx(.5)


def test_gaps_unpitched_frames_and_missing_support_stay_distinct():
    p=pitch_distribution([row(.005,0),row(.015,None),row(.995,0)],1.,hop_seconds=.01)
    assert p['pitched_support_seconds']==pytest.approx(.02)
    assert p['unpitched_support_seconds']==pytest.approx(.01)
    assert p['unknown_seconds']==pytest.approx(.97)


def test_dense_irregular_frames_cannot_double_count_support():
    p=pitch_distribution([row(.004,0),row(.006,100)],.01,hop_seconds=.01)
    assert p['pitched_support_seconds']==pytest.approx(.01)
    assert sum(b['support_seconds'] for b in p['bins'])==pytest.approx(.01)


def test_empty_and_unpitched_input_do_not_invent_pitch_fractions():
    for frames in ([],[row(.005,None)]):
        p=pitch_distribution(frames,.01,hop_seconds=.01)
        assert p['status']=='unavailable' and all(b['pitched_fraction'] is None for b in p['bins'])


def test_periodicity_scores_do_not_weight_unvalidated_confidence():
    a=[{**row(.005,50),'periodicity_score':.001}]
    b=[{**row(.005,50),'periodicity_score':.99}]
    assert pitch_distribution(a,.01,hop_seconds=.01)==pitch_distribution(b,.01,hop_seconds=.01)


@pytest.mark.parametrize('frames',[[row(.01,0),row(.005,0)],[row(.005,0),row(.005,100)],
    [{'time_seconds':float('nan'),'frequency_hz':440}],
    [{'time_seconds':.005,'frequency_hz':float('inf')}],
    [{'time_seconds':.005,'frequency_hz':True}],[row(.02,0)]])
def test_invalid_frame_data_rejected(frames):
    with pytest.raises(ValueError):pitch_distribution(frames,.01,hop_seconds=.01)


@pytest.mark.parametrize('options',[{'duration_seconds':1201,'hop_seconds':.01},
    {'duration_seconds':1,'hop_seconds':0},{'duration_seconds':1,'hop_seconds':.01,'bin_cents':7},
    {'duration_seconds':1,'hop_seconds':True}])
def test_invalid_controls_rejected(options):
    with pytest.raises(ValueError):pitch_distribution([],**options)


def test_saved_distribution_rejects_modified_inputs_or_bins():
    frames=[row(.005,50)];p=pitch_distribution(frames,.01,hop_seconds=.01)
    validate_pitch_distribution(p,frames,.01,.01)
    with pytest.raises(ValueError):validate_pitch_distribution(p,[row(.005,60)],.01,.01)
    bad=deepcopy(p);bad['bins'][0]['support_seconds']=100
    with pytest.raises(ValueError):validate_pitch_distribution(bad,frames,.01,.01)
