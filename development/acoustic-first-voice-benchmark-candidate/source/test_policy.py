"""Fixed-rule refusal/first-interval controls; synthetic scores, no audio/GT."""
from copy import deepcopy
import pytest
from policy import POLICY, acoustic_decision

def observations(score):
    return [{'role':'straddling_first_svd','view':view,'start_frame':15*44100,'end_frame':25*44100,
             'target_class_raw_scores':{name:(score if name=='Speech' else .01) for name in [*POLICY['panns_voice_classes'],'Music']}}
            for view in ('original','separated_vocals')]

def decide(scores, intervals=None):
    return acoustic_decision(intervals if intervals is not None else [{'start_frame':20*44100,'end_frame':24*44100}],
                             scores,rate=44100,frames=90*44100)

def test_midpoint_boundary_support_is_experimental_only():
    result=decide(observations(.5))
    assert result['status']=='supported_experimental' and result['onset_frame']==20*44100
    assert result['professional_qualified'] is False and result['production_cue_admitted'] is False

def test_below_fixed_midpoint_refuses():
    assert decide(observations(.499999))['status']=='refused'

def test_no_source_activity_never_becomes_positive_from_classifier():
    assert decide(observations(.999),[])['status']=='refused'

def test_later_favorable_interval_never_replaces_earliest():
    rows=observations(.1)
    later=observations(.99)
    for row in later:row['role']='later_interval'
    result=decide(rows+later,[{'start_frame':20*44100,'end_frame':24*44100},{'start_frame':30*44100,'end_frame':35*44100}])
    assert result['status']=='refused' and result['earlier_interval_skipped'] is False

def test_original_mix_not_given_an_additional_fitted_cutoff():
    rows=observations(.8)
    rows[0]['target_class_raw_scores']={name:0. for name in [*POLICY['panns_voice_classes'],'Music']}
    assert decide(rows)['status']=='supported_experimental'

def test_cross_view_clock_mismatch_rejects():
    rows=observations(.8);rows[1]['start_frame']+=1
    with pytest.raises(ValueError,match='windows differ'):decide(rows)

def test_missing_stem_refuses():
    assert decide(observations(.8)[:1])['status']=='refused'

def test_unsorted_intervals_not_silently_reordered():
    with pytest.raises(ValueError,match='sorted'):
        decide(observations(.8),[{'start_frame':30*44100,'end_frame':35*44100},{'start_frame':20*44100,'end_frame':24*44100}])

def test_outside120s_interval_not_admitted():
    with pytest.raises(ValueError,match='contained'):
        acoustic_decision([{'start_frame':121*44100,'end_frame':122*44100}],observations(.8),rate=44100,frames=180*44100)

@pytest.mark.parametrize('value',[float('nan'),True,-.1,1.1])
def test_invalid_raw_score_rejects(value):
    rows=observations(.8);rows[1]['target_class_raw_scores']['Speech']=value
    with pytest.raises(ValueError,match='raw class'):decide(rows)

def test_observations_are_not_rewritten():
    rows=observations(.8);before=deepcopy(rows);decide(rows);assert rows==before

@pytest.mark.parametrize('length,expected',[(1199,'refused'),(1200,'supported_experimental')])
def test_native8k_persistence_boundary(length,expected):
    rows=observations(.8)
    for row in rows:row.update(start_frame=15*8000,end_frame=25*8000)
    result=acoustic_decision([{'start_frame':20*8000,'end_frame':20*8000+length}],rows,rate=8000,frames=90*8000)
    assert result['status']==expected

def test_short_earlier_activity_is_unknown_not_skipped():
    intervals=[{'start_frame':20*44100,'end_frame':20*44100+1},{'start_frame':22*44100,'end_frame':24*44100}]
    result=decide(observations(.99),intervals)
    assert result['status']=='refused' and result['onset_frame'] is None
    assert result['all_source_svd_intervals_preserved']==intervals and result['earlier_interval_skipped'] is False

def test_duplicate_matching_view_is_rejected():
    rows=observations(.8);rows.append(deepcopy(rows[1]))
    with pytest.raises(ValueError,match='Duplicated'):decide(rows)

@pytest.mark.parametrize('first,last',[(-1,44100),(0,91*44100),(0,11*44100),(1,1)])
def test_invalid_or_outside_geometry_is_rejected(first,last):
    rows=observations(.8);rows[0].update(start_frame=first,end_frame=last)
    with pytest.raises(ValueError,match='geometry'):decide(rows)
