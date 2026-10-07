from copy import deepcopy
import pytest
from djai.candidate_comparison import compare_candidates

def candidate(residual=.01,tempo=1.,offset=0):
    return {'candidate_plan':{'first_start':offset,'second_start':0.,'first_duration':8.,'second_duration':8.,'second_tempo':tempo,'overlap':4.,'evidence':{'maximum_detected_pulse_residual_seconds':residual,'guard_seconds':.08,'pulse_count_in_overlap':8,'source_sha256':['a'*64,'b'*64]}}}

def passage(c,level=1.,bands=(.2,.3)):
    p=c['candidate_plan'];c['passage_comparison']={'status':'provisional','first':{'source_sha256':'a'*64,'start_seconds':p['first_start']+4,'end_seconds':p['first_start']+8,'mean_low_band_ratio':bands[0]},'second':{'source_sha256':'b'*64,'start_seconds':0.,'end_seconds':4*p['second_tempo'],'mean_low_band_ratio':bands[1]},'second_minus_first_level_db':level,'both_have_vocal_evidence_score':None};return c

def test_pareto_tradeoff_and_dominated_without_artistic_winner():
    a=candidate(.01,1.2);b=candidate(.02,1.);c=candidate(.03,1.2)
    before=deepcopy([a,b,c]);r=compare_candidates([a,b,c])
    assert len(r['pareto_candidate_ids'])==2
    assert sum(len(x['tradeoff_with']) for x in r['candidates'])==2
    assert sorted(len(x['dominated_by']) for x in r['candidates'])==[0,0,2]
    assert [a,b,c]==before and 'winner' not in r

def test_unknown_does_not_win_as_zero():
    a=passage(candidate(.01),level=None);b=passage(candidate(.02),level=2.)
    r=compare_candidates([a,b],minimize=['pulse_residual_seconds','abs_level_difference_db'])
    assert len(r['insufficient_evidence_candidate_ids'])==1 and len(r['pareto_candidate_ids'])==1
    assert all(len(x['incomparable_with'])==1 and not x['dominated_by'] for x in r['candidates'])

def test_optional_dimensions_and_deterministic_order():
    a=passage(candidate(.01,offset=0),level=-2);b=passage(candidate(.01,offset=1),level=1)
    r=compare_candidates([a,b],minimize=['abs_level_difference_db']);q=compare_candidates([b,a],minimize=['abs_level_difference_db'])
    assert r['input_candidate_ids']==list(reversed(q['input_candidate_ids']))
    assert {k:v for k,v in r.items() if k!='input_candidate_ids'}=={k:v for k,v in q.items() if k!='input_candidate_ids'}
    assert len(r['pareto_candidate_ids'])==1
    assert r['input_candidate_ids'][0]==compare_candidates([a],minimize=['abs_level_difference_db'])['input_candidate_ids'][0]
    assert compare_candidates([a,b])['comparison_sha256']!=r['comparison_sha256']

def test_equal_vectors_neither_dominates():
    r=compare_candidates([candidate(offset=0),candidate(offset=1)])
    assert len(r['pareto_candidate_ids'])==2
    assert all(len(x['equivalent_dimensions_with'])==1 for x in r['candidates'])

@pytest.mark.parametrize('case',['source','region','nan','tempo','duplicate','count','guard','unknown_dimension'])
def test_invalid(case):
    a=candidate();b=candidate(offset=1);kw={}
    if case=='source':b['candidate_plan']['evidence']['source_sha256'][0]='c'*64
    if case=='region':passage(b)['passage_comparison']['first']['start_seconds']=99
    if case=='nan':b['candidate_plan']['overlap']=float('nan')
    if case=='tempo':b['candidate_plan']['second_tempo']=2
    if case=='duplicate':b=deepcopy(a)
    if case=='count':b['candidate_plan']['evidence']['pulse_count_in_overlap']=True
    if case=='guard':b['candidate_plan']['evidence']['maximum_detected_pulse_residual_seconds']=.09
    if case=='unknown_dimension':kw['minimize']=['artistic_quality']
    with pytest.raises(ValueError):compare_candidates([a,b],**kw)

def test_real_pulse_plan_contract():
    from djai.candidates import pulse_plan
    report={'analysis':{'rhythm':{'beats_seconds':[i*.5 for i in range(100)]}}}
    plan=pulse_plan(report,report,pulse_count=8)
    plan['evidence']['source_sha256']=['a'*64,'b'*64]
    r=compare_candidates([{'candidate_plan':plan}])
    assert len(r['pareto_candidate_ids'])==1
