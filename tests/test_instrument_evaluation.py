import math
import numpy as np
import pytest
from djai.instrument_evaluation import evaluate_instruments, audit_recording_splits


def evaluate(y,s,mask=None):
    return evaluate_instruments([[v] for v in y],[[v] for v in s],
        [[True] for _ in y] if mask is None else [[v] for v in mask],class_names=['guitar'])['per_class']['guitar']


def test_independent_rank_and_threshold_counts():
    row=evaluate([1,0,1,0],[.9,.8,.7,.1])
    assert row['average_precision']==pytest.approx((1+2/3)/2)
    assert (row['tp'],row['fp'],row['fn'],row['tn'])==(2,1,0,1)
    assert row['precision']==pytest.approx(2/3)
    assert row['recall']==1
    assert row['f1']==pytest.approx(.8)


def test_ties_are_grouped_and_order_independent():
    for y in ([1,0],[0,1]):
        assert evaluate(y,[.5,.5])['average_precision']==.5
    assert evaluate([1,0,1],[.9,.5,.5])['average_precision']==pytest.approx(5/6)


def test_unknown_high_scores_never_become_negatives():
    row=evaluate([None,1,0],[100,.8,.1],[False,True,True])
    assert row['average_precision']==1
    assert row['fp']==0 and row['unknown_count']==1 and row['known_count']==2


def test_all_unknown_and_no_positive_are_distinct():
    unknown=evaluate([None],[.9],[False])
    assert all(unknown[k] is None for k in ('average_precision','precision','recall','f1'))
    negative=evaluate([0,0],[.8,.2])
    assert negative['average_precision'] is None and negative['recall'] is None
    assert negative['precision']==0 and negative['f1']==0
    assert evaluate([0],[.2])['f1'] is None
    missed=evaluate([1],[.2])
    assert missed['precision'] is None and missed['recall']==0 and missed['f1']==0


def test_macro_uses_metric_specific_defined_classes():
    result=evaluate_instruments([[1,None,0]],[[.7,.8,.2]],[[True,False,True]],class_names=['a','b','c'])
    assert result['macro']==dict.fromkeys(('average_precision','precision','recall','f1'),1)
    assert result['macro_defined_class_counts']==dict.fromkeys(('average_precision','precision','recall','f1'),1)


@pytest.mark.parametrize('value',[float('nan'),float('inf'),-float('inf')])
def test_nonfinite_even_unknown_score_rejected(value):
    with pytest.raises(ValueError):evaluate([None],[value],[False])


@pytest.mark.parametrize('labels,scores,mask,names',[
    ([[1]],[[.2]],[[1]],['a']),([[2]],[[.2]],[[True]],['a']),
    ([[None]],[[.2]],[[True]],['a']),([[1]],[[True]],[[True]],['a']),
    ([[1]],[[.2,.3]],[[True]],['a']),([[1,0]],[[.2,.3]],[[True,True]],['a','a'])])
def test_invalid_contract(labels,scores,mask,names):
    with pytest.raises(ValueError):evaluate_instruments(labels,scores,mask,class_names=names)


def test_empty_shaped_input_and_invalid_threshold():
    result=evaluate_instruments(np.empty((0,1)),np.empty((0,1)),np.empty((0,1),dtype=bool),class_names=['a'])
    assert result['macro']['average_precision'] is None
    with pytest.raises(ValueError):evaluate_instruments([[1]],[[.5]],[[True]],class_names=['a'],threshold=math.nan)


def record(sample,group):return {'sample_id':sample,'recording_group':group}


def test_group_overlap_detects_different_excerpts():
    result=audit_recording_splits({'train':[record('a','song')],'validation':[],'test':[record('b','song')]})
    assert not result['disjoint'] and not result['sample_overlaps']
    assert result['recording_group_overlaps']==[{'identity':'song','splits':['test','train']}]


def test_sample_overlap_with_inconsistent_group_also_fails():
    result=audit_recording_splits({'train':[record('a','x')],'validation':[record('a','y')],'test':[]})
    assert not result['disjoint'] and result['sample_overlaps']


def test_same_group_in_one_split_is_allowed():
    result=audit_recording_splits({'train':[record('a','x'),record('b','x')],'validation':[record('c','y')],'test':[]})
    assert result['disjoint'] and result['counts']['train']['recording_groups']==1


@pytest.mark.parametrize('splits',[
    {'train':[],'test':[]},
    {'train':[record('a','')],'validation':[],'test':[]},
    {'train':[record('a','x'),record('a','x')],'validation':[],'test':[]}])
def test_malformed_split_audit_rejected(splits):
    with pytest.raises(ValueError):audit_recording_splits(splits)


def test_single_class_name_string_is_not_split_into_character_classes():
    with pytest.raises(ValueError,match='sequence'):
        evaluate_instruments([[1,0]],[[.9,.1]],[[True,True]],class_names='ab')
