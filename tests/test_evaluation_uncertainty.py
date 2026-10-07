import math
import pytest
from djai.evaluation_uncertainty import binomial_interval, confusion_intervals


def test_perfect_small_sample_is_not_certainty():
    r=binomial_interval(6,6)
    assert r['lower']==pytest.approx(.025**(1/6),abs=1e-10)
    assert r['upper']==1
    assert .5 < r['lower'] < .6


def test_zero_success_upper_bound_and_complement_symmetry():
    zero=binomial_interval(0,6)
    assert zero['lower']==0
    assert zero['upper']==pytest.approx(1-.025**(1/6),abs=1e-10)
    a=binomial_interval(2,9);b=binomial_interval(7,9)
    assert a['lower']==pytest.approx(1-b['upper'])
    assert a['upper']==pytest.approx(1-b['lower'])


def test_absent_reference_sign_has_no_rate_or_interval():
    r=confusion_intervals({'tp':3,'fn':1,'fp':0,'tn':0})
    assert r['sensitivity']['estimate']==.75
    assert r['specificity']['status']=='unavailable'
    assert all(r['specificity'][key] is None for key in ('lower','upper','estimate'))


@pytest.mark.parametrize('k,n',[(True,2),(1,False),(-1,2),(3,2),(1,2.),(0,5_000_001)])
def test_bad_counts_rejected(k,n):
    with pytest.raises(ValueError):binomial_interval(k,n)


@pytest.mark.parametrize('confidence',[0,1,math.nan,math.inf,True])
def test_bad_confidence_rejected(confidence):
    with pytest.raises(ValueError):binomial_interval(1,2,confidence_level=confidence)


def test_confusion_errors_and_wider_confidence():
    with pytest.raises(ValueError):confusion_intervals({'tp':1,'fp':0,'tn':0})
    with pytest.raises(ValueError):confusion_intervals({'tp':1,'fp':-1,'tn':1,'fn':1})
    a=binomial_interval(3,10,confidence_level=.9);b=binomial_interval(3,10,confidence_level=.99)
    assert b['lower']<a['lower']<a['upper']<b['upper']
