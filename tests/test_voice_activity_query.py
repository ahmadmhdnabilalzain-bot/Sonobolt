"""Staged pure tests; no execution until authorized."""
import copy
import math
import pytest
from djai.voice_activity_query import query_voice_activity,CHECKPOINT,CHECKPOINT_SHA

def artifact():
    frames=630;duration=frames/22050;values=[.5,.51,.9]
    return {'status':'complete','evidence_kind':'dedicated_voice_activity','source_sha256':'a'*64,'source_duration_seconds':duration,
        'canonical':{'frames':frames,'duration_seconds':duration,'sample_rate_hz':22050,'channels':1,'sha256':'b'*64},
        'configuration':{'output_chunk_frames':16,'sample_rate_hz':22050,'hop_samples':315,'context_frames':115,'spectrogram_border_frames':57,'smoothing':'56-frame upper median; replicate 28 left/27 right; rank 29','diagnostic_threshold':.51,'comparison':'strictly_greater','silence_shortcut':False},
        'model':{'revision':'0983900f136173015f3c5d0b116be014edd33905','assets':{CHECKPOINT:{'sha256':CHECKPOINT_SHA}}},
        'implementation_fingerprint':'c'*64,'frame_count':3,'frame_centers_seconds':[0,1/70,2/70],
        'raw_logits':[math.log(v/(1-v)) for v in values],'raw_scores':values,'author_smoothed_scores':values,
        'raw_max':.9,'smoothed_max':.9,'author_threshold_pass_frames':1}
def query(a,start=0,end=None):return query_voice_activity(a,source_sha256='a'*64,start_seconds=start,end_seconds=end or a['source_duration_seconds'])
def test_terminal_excluded_and_strict_threshold():
    a=artifact();r=query(a)
    assert r['observations']['raw']['max_on_intersected_display_bins']==.51
    assert r['observations']['raw']['thresholded_display_bin_duration_seconds']==0
    assert r['intersected_positive_length_bins']==2

def test_partial_bin_center_and_unknown_tail():
    a=artifact();a['source_duration_seconds']+=.01
    r=query(a,start=.025)
    assert r['unknown_requested_seconds']==pytest.approx(.01)
    assert r['centers_inside_passage']==1 # terminal center is inside header query, but not a bin
    assert r['observations']['raw']['max_on_intersected_display_bins']==.51
    r=query(a,start=.03)
    assert r['covered_display_bin_seconds']==0 and r['observations']['raw']['max_on_intersected_display_bins'] is None

def test_identity_and_no_mutation():
    a=artifact();old=copy.deepcopy(a);r=query(a);assert a==old
    a['canonical']['sha256']='d'*64
    assert query(a)['artifact_semantic_sha256']!=r['artifact_semantic_sha256']
@pytest.mark.parametrize('field,value',[('frame_count',4),('raw_max',.5),('author_threshold_pass_frames',0),('implementation_fingerprint','bad')])
def test_invalid_metadata(field,value):
    a=artifact();a[field]=value
    with pytest.raises(ValueError):query(a)
def test_bad_clock_and_source():
    a=artifact();a['frame_centers_seconds'][1]+=.001
    with pytest.raises(ValueError):query(a)
    with pytest.raises(ValueError):query_voice_activity(artifact(),source_sha256='d'*64,start_seconds=0,end_seconds=.02)

def test_modified_smoothing_rejected_even_with_aggregates_updated():
    a=artifact();a['author_smoothed_scores']=[.8,.8,.8];a['smoothed_max']=.8;a['author_threshold_pass_frames']=3
    with pytest.raises(ValueError,match='smoothing'):query(a)
@pytest.mark.parametrize('change',[{'author_threshold_pass_frames':True},{'frame_count':True},{'model':{'assets':[]}},{'model':{'revision':'0983900f136173015f3c5d0b116be014edd33905','assets':[]}}])
def test_bool_counts_and_malformed_models(change):
    a=artifact();a.update(change)
    with pytest.raises(ValueError):query(a)
def test_query_digest_binds_passage():
    a=artifact();x=query(a);y=query(a,start=.001)
    assert x['artifact_semantic_sha256']==y['artifact_semantic_sha256']
    assert x['query_sha256']!=y['query_sha256']

def test_long_partial_bin_geometric_conservation():
    a=artifact();frames=22050*1199+77;duration=frames/22050;count=1+frames//315
    a['canonical'].update(frames=frames,duration_seconds=duration)
    a.update(source_duration_seconds=duration+.01,frame_count=count,
        frame_centers_seconds=[i/70 for i in range(count)],raw_logits=[0.]*count,
        raw_scores=[.5]*count,author_smoothed_scores=[.5]*count,raw_max=.5,smoothed_max=.5,author_threshold_pass_frames=0)
    r=query(a,start=.003,end=duration-.004)
    assert r['covered_display_bin_seconds']==pytest.approx(duration-.007,rel=0,abs=1e-12)
    assert r['unknown_requested_seconds']==0
    r=query(a)
    assert r['covered_display_bin_seconds']==duration
    assert r['unknown_requested_seconds']==pytest.approx(.01)
