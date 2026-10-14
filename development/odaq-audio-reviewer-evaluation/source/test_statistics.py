"""Mathematical negative controls; these do not qualify a music reviewer."""
import importlib.util
from pathlib import Path
import numpy as np
import pytest

spec=importlib.util.spec_from_file_location('odaq_statistics',Path('/tmp/djai-odaq-evaluate-quality.py'))
subject=importlib.util.module_from_spec(spec);spec.loader.exec_module(subject)

def item(identifier,pq,human,family='one',trial='trial'):
    return {'id':identifier,'pq':pq,'subjective_mean':human,'family':family,'trial':trial,
        'method':'LP','domain':'music','condition':identifier,'votes':np.full(26,human,dtype=float)}

def test_negative_rank_correlation_cannot_be_reported_as_absolute_success():
    cases=[item(str(i),i,3-i,str(i)) for i in range(4)]
    result=subject.correlations(cases)
    assert result['pearson']==pytest.approx(-1)
    assert result['spearman']==pytest.approx(-1)
    assert result['kendall']==pytest.approx(-1)

def test_constant_model_outputs_remain_undefined():
    result=subject.correlations([item(str(i),1,i,str(i)) for i in range(4)])
    assert result['status']=='undefined_insufficient_or_constant_values'
    assert result['pearson'] is result['spearman'] is result['kendall'] is None

def test_population_interval_is_unsupported_for_one_recording_family():
    result=subject.cluster_bootstrap([item(str(i),i,i) for i in range(5)],draws=50)
    assert result['status']=='unsupported_fewer_than_two_independent_families'
    assert result['draws']==0

def test_reversed_order_retains_an_explicit_human_confident_failure():
    result=subject.order_pairs([item('a',1,80),item('b',2,20)],draws=50)
    assert result['strict_human_pairs']==1 and result['reversed_orders']==1
    assert result['agreement_fraction']==0
    assert result['failures_with_human_difference_ci_excluding_zero']==1
    assert result['failures'][0]['failure']=='reversed_order'

def test_prediction_tie_is_not_a_correct_order():
    result=subject.order_pairs([item('a',1,80),item('b',1,20)],draws=50)
    assert result['model_ties']==1 and result['correct_orders']==0
    assert result['agreement_fraction']==0

def test_equal_human_means_do_not_create_an_order():
    result=subject.order_pairs([item('a',1,50),item('b',2,50)],draws=50)
    assert result['human_ties']==1 and result['strict_human_pairs']==0
    assert result['agreement_fraction'] is None

def test_pairs_never_cross_trial_boundaries():
    result=subject.order_pairs([item('a',1,80,trial='one'),item('b',2,20,trial='two')],draws=50)
    assert result['strict_human_pairs']==0 and not result['failures']

def test_all_reversed_pairs_are_retained():
    result=subject.order_pairs([item(str(i),i,3-i) for i in range(3)],draws=50)
    assert result['strict_human_pairs']==result['reversed_orders']==len(result['failures'])==3

def test_family_and_listener_bootstrap_is_deterministic():
    cases=[item(str(i),i,i,str(i//2)) for i in range(6)]
    assert subject.cluster_bootstrap(cases,draws=50,seed=21)==subject.cluster_bootstrap(cases,draws=50,seed=21)

def test_undefined_bootstrap_draws_are_counted_not_promoted():
    cases=[item(str(i),i,i,str(i)) for i in range(3)]
    result=subject.cluster_bootstrap(cases,draws=100,seed=11)
    assert result['undefined_draws']>0
    assert all(count==100-result['undefined_draws'] for count in result['valid_draws_by_metric'].values())

def test_too_few_cases_remain_undefined():
    result=subject.correlations([item('a',1,20),item('b',2,80)])
    assert result['status']=='undefined_insufficient_or_constant_values'
