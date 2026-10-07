import copy
import pytest
from djai.word_overlap import compare_word_activity as compare

def report(words=((1,2),),status='transcribed_candidate'):
 return {'source':{'sha256':'a'*64,'duration_seconds':10},'analysis':{'lyrics':{'source_sha256':'a'*64,'duration_seconds':10,'status':'complete','windows':[{'status':status,'segments':[{'start_seconds':0,'end_seconds':5,'words':[{'start_seconds':a,'end_seconds':b,'text':'secret'} for a,b in words]}]}]}}}
def run(a,b,**kw):return compare(a,b,first_start=0,first_end=5,second_start=0,second_end=kw.pop('second_end',5),**kw)
def test_union_and_intersection():
 d=run(report(((1,3),(2,4),(1,3))),report(((2,3),)))
 assert d['first']['reported_word_activity']['duration_seconds']==3
 assert d['simultaneous_reported_word_activity']['duration_seconds']==1
 assert 'secret' not in str(d)
def test_touching():assert run(report(((1,2),)),report(((2,3),)))['simultaneous_reported_word_activity']['duration_seconds']==0
def test_tempo():
 d=run(report(((1,2),)),report(((1.25,2.5),)),second_end=6.25,second_tempo_multiplier=1.25)
 assert d['simultaneous_reported_word_activity']['duration_seconds']==1
 assert d['second']['unknown_coverage_seconds']==1
@pytest.mark.parametrize('status',['skipped_low_voice','failed'])
def test_skipped_unknown(status):
 d=run(report(status=status),report())
 assert d['first']['unknown_coverage_seconds']==5
 assert d['simultaneous_reported_word_activity']['duration_seconds']==0
def test_absent_unknown():
 a=report();a['analysis']={}
 assert run(a,report())['unknown_either_source_seconds']==5
def test_partial_coverage():
 a=report();a['analysis']['lyrics']['windows'][0]['segments'][0]['end_seconds']=3
 assert run(a,report())['unknown_either_source_seconds']==2
@pytest.mark.parametrize('value',[float('nan'),float('inf'),True,-1,1201])
def test_bad_duration(value):
 a=report();a['source']['duration_seconds']=value
 with pytest.raises(ValueError):run(a,report())
def test_identity_mismatch():
 a=report();a['analysis']['lyrics']['source_sha256']='b'*64
 with pytest.raises(ValueError):run(a,report())
def test_tempo_and_duration_guards():
 with pytest.raises(ValueError):run(report(),report(),second_tempo_multiplier=1.3)
 with pytest.raises(ValueError):run(report(),report(),second_end=4)
def test_bad_word():
 with pytest.raises(ValueError):run(report(((2,1),)),report())
 with pytest.raises(ValueError):run(report(((4,6),)),report())
def test_binding_changes():
 a=run(report(),report());b=run(report(((1,3),)),report())
 assert a['query_sha256']!=b['query_sha256']

def test_bounded_events(monkeypatch):
 import djai.word_overlap as module
 monkeypatch.setattr(module,'MAX_EVENTS',2)
 with pytest.raises(ValueError):run(report(((1,2),(2,3))),report())
def test_output_cap_preserves_total(monkeypatch):
 import djai.word_overlap as module
 monkeypatch.setattr(module,'MAX_OUTPUT',1)
 d=run(report(((1,2),(3,4))),report(((1,2),(3,4))))
 assert d['simultaneous_reported_word_activity']['duration_seconds']==2
 assert d['simultaneous_reported_word_activity']['omitted_interval_count']==1

@pytest.mark.parametrize('status',['transcribed_candidate','skipped_low_voice'])
def test_segment_outside_declared_window_rejected_even_if_skipped(status):
 a=report(status=status);window=a['analysis']['lyrics']['windows'][0]
 window.update(start_seconds=0,end_seconds=4)
 with pytest.raises(ValueError,match='Segment outside declared window'):run(a,report())
@pytest.mark.parametrize('container',[None,[],3])
def test_malformed_window_container(container):
 a=report();a['analysis']['lyrics']['windows']=[container]
 with pytest.raises(ValueError):run(a,report())
def test_containment_roundoff_preserved_without_moving():
 a=report(((1,2.0000005),));window=a['analysis']['lyrics']['windows'][0]
 window.update(start_seconds=0,end_seconds=2)
 window['segments'][0]['end_seconds']=2.0000002
 d=run(a,report(((1,3),)))
 assert d['first']['reported_word_activity']['intervals']==[[1,2.0000005]]
 assert d['first']['accepted_word_timing_coverage']['intervals']==[[0,2.0000002]]
def test_real_word_segment_overrun_unsupported():
 a=report(((1,2.001),));a['analysis']['lyrics']['windows'][0]['segments'][0]['end_seconds']=2
 with pytest.raises(ValueError,match='unsupported'):run(a,report())

def test_empty_skipped_segment_bad_bounds():
 a=report((),status='skipped_low_voice');window=a['analysis']['lyrics']['windows'][0]
 window.update(start_seconds=0,end_seconds=3)
 with pytest.raises(ValueError,match='Empty segment outside'):run(a,report())
