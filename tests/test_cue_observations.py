import copy
import pytest
from djai.cue_observations import observe_cue_proximity

def track():
 return {'metadata':{'duration':20},'annotators':[{'annotation_index':0,'cues':[{'label':'OUT','time_seconds':4,'duration_seconds':2},{'label':'OUT','time_seconds':8,'duration_seconds':1}]}]}
def events(t=6):return [{'id':'x','label':'OUT','time_seconds':t,'semantic_basis':'Explicit reference-time self-consistency probe'}]
def test_ties_signed_and_separate_interval():
 r=observe_cue_proximity(track(),events())['events'][0]['annotators'][0]
 assert r['cue_time_seconds']==4 and r['signed_distance_seconds']==2
 assert r['OUT_interval_relation']['relation']=='within_inclusive_bounds'
 assert not r['within_display_tolerance']
def test_independent_validation_and_unknown():
 t=track();t['annotators'][0]['cues']=[{'label':'OUT','time_seconds':float('nan'),'duration_seconds':0,'validation_issues':[]},{'label':'IN','time_seconds':3,'duration_seconds':2}]
 r=observe_cue_proximity(t,events());assert r['events'][0]['annotators'][0]['status']=='invalid_only_reference_for_label'
 assert len(r['reference_audit'][0]['excluded'])==2
def test_missing_empty_distinction():
 for a,status in [(None,'missing_annotators'),([],'empty_annotator_list')]:
  assert observe_cue_proximity({'metadata':{'duration':20},'annotators':a},events())['events'][0]['status']==status
 for cues,status in [(None,'missing_cues'),([],'empty_annotation')]:
  t=track();t['annotators'][0]['cues']=cues
  assert observe_cue_proximity(t,events())['events'][0]['annotators'][0]['status']==status
def test_preserve_input_and_identity():
 t=track();old=copy.deepcopy(t);a=observe_cue_proximity(t,events());b=observe_cue_proximity(t,events())
 assert t==old and a==b
 assert observe_cue_proximity(t,events(7))['input_sha256']!=a['input_sha256']
@pytest.mark.parametrize('bad',[float('nan'),float('inf'),-1,21,True])
def test_bad_event_times(bad):
 with pytest.raises(ValueError):observe_cue_proximity(track(),events(bad))
def test_shape_budgets_and_mirrors():
 with pytest.raises(ValueError):observe_cue_proximity(track(),events(),timeline='mirror')
 with pytest.raises(ValueError):observe_cue_proximity(track(),events()*2)
 e=events();e[0]['semantic_basis']=''
 with pytest.raises(ValueError):observe_cue_proximity(track(),e)
 t=track();t['annotators'][0]['cues']*=513
 with pytest.raises(ValueError):observe_cue_proximity(t,events())
def test_each_annotator_independent():
 t=track();t['annotators'].append({'annotation_index':1,'cues':[{'time_seconds':7,'duration_seconds':0,'label':'OUT'}]})
 r=observe_cue_proximity(t,events())['events'][0]['annotators']
 assert [x['signed_distance_seconds'] for x in r]==[2,-1]

def test_reference_identity_and_source_cue_index():
 t=track();t.update(id="record",annotation_sha256="a"*64);t["annotators"][0]["cues"][0]["cue_index"]=19
 a=observe_cue_proximity(t,events());assert a["events"][0]["annotators"][0]["nearest_cue_index"]==19
 t["annotation_sha256"]="b"*64
 assert observe_cue_proximity(t,events())["input_sha256"]!=a["input_sha256"]
 t["annotators"][0]["cues"][1]["cue_index"]=19
 with pytest.raises(ValueError):observe_cue_proximity(t,events())
