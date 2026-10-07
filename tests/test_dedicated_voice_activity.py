import copy
import pytest
from test_voice_activity_query import artifact
from djai.dedicated_voice_activity import validate_activity,attach_activity
from djai.fusion import attach_derived

def base():
 a=artifact()
 return {'source':{'sha256':a['source_sha256'],'duration_seconds':a['source_duration_seconds']},'analysis':{},'capabilities':[],'evidence':[],'warnings':[],'processing':{}}
def test_full_artifact_and_formal_binding(monkeypatch):
 monkeypatch.setattr('djai.fusion.validate_report',lambda r:None)
 a=artifact();original=copy.deepcopy(a);r=base()
 result=attach_derived(r,dedicated_voice_activity=a)
 assert r['analysis']=={} and a==original
 branch=result['analysis']['dedicated_voice_activity']
 assert branch['raw_scores']==a['raw_scores']
 assert branch['whole_source_query']['unknown_requested_seconds']==0
 assert result['evidence'][0]['analysis_sample_rate_hz']==22050
 assert result['evidence'][0]['uncertainty_kind']=='uncalibrated_model'
 again=attach_derived(result,dedicated_voice_activity=a)
 assert len(again['evidence'])==1 and len(again['capabilities'])==1
@pytest.mark.parametrize('field,value',[('source_sha256','d'*64),('source_duration_seconds',.03),('status','failed'),('raw_scores',[float('nan')]*3)])
def test_invalid_artifact(field,value):
 a=artifact();a[field]=value
 with pytest.raises(ValueError):validate_activity(a,base()['source'])
def test_summary_tampering_checked():
 from djai.contracts import validate_report
 r=base();r['schema_version']='0.2.0';attach_activity(r,artifact())
 r['analysis']['dedicated_voice_activity']['whole_source_query']['covered_display_bin_seconds']=99
 with pytest.raises(ValueError,match='summary'):validate_report(r)
