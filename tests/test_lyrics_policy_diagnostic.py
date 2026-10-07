import pytest
from djai.lyrics_policy_diagnostic_worker import policy_accept,compare_policies

def row(**kw):return dict({'start_seconds':0,'end_seconds':1,'text':'candidate','avg_logprob':-.5,'no_speech_prob':.9},**kw)

def test_upstream_override_strict_confidence_boundary():
    assert not policy_accept(row(avg_logprob=-1),'upstream_override')
    assert policy_accept(row(avg_logprob=-.999),'upstream_override')
    assert not policy_accept(row(),'current')
    assert policy_accept(row(avg_logprob=-1,no_speech_prob=.6),'current')

@pytest.mark.parametrize('changes',[{'text':''},{'end_seconds':0},{'avg_logprob':float('nan')},{'no_speech_prob':None},{'avg_logprob':-1.1}])
def test_invalid_or_weak_candidates_never_pass(changes):
    assert not policy_accept(row(**changes),'upstream_override')

def test_no_decoder_output_is_empty_under_both_policies():
    result=compare_policies([{'decoder_segments':[]}])
    assert all(not p['nonempty'] and p['characters']==0 for p in result.values())

def test_negative_control_candidate_is_counted_not_removed():
    result=compare_policies([{'decoder_segments':[row(),row()]}])
    assert not result['current']['nonempty']
    assert result['upstream_override']['nonempty']
    assert result['upstream_override']['adjacent_identical_segment_texts']==1

def test_truncation_is_retained():
    result=compare_policies([{'decoder_segments':[],'diagnostic_segments_truncated':True}])
    assert result['current']['diagnostic_truncated']
