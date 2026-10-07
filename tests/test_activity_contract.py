from copy import deepcopy
import pytest
from djai.contracts import validate_report
from djai.fusion import attach_derived


def fixture():
    report={'schema_version':'0.2.0','source':{'sha256':'a'*64,'duration_seconds':.25},
      'analysis':{'rhythm':{'beats_seconds':[],'bpm':None,'status':'unavailable'},
                  'structure':{'boundary_candidates':[]},'timbre':{'frames':[]}},
      'capabilities':[],'evidence':[]}
    values={'rms':.5,'sample_peak':.5,'rms_dbfs':-6.020599913,
            'sum_stem_energy_fraction':.25}
    activity={'status':'complete','source_sha256':'a'*64,'duration_seconds':.25,
      'method':'Stereo stem RMS','configuration':{},'implementation_fingerprint':'fixture',
      'separation_model_sha256':'b'*64,'windows':[{'start_seconds':0,'end_seconds':.25,
      'frames':11025,'stems':{name:deepcopy(values) for name in ['drums','bass','other','vocals']}}]}
    return report,activity


def test_valid_activity_attach_and_measured_semantics():
    report,activity=fixture()
    result=attach_derived(report,source_activity=activity)
    validate_report(result)
    assert result['evidence'][0]['status']=='measured'
    assert result['evidence'][0]['checkpoint_sha256']=='b'*64
    assert 'source_activity' not in report['analysis']


@pytest.mark.parametrize('failure',['gap','short','fraction','null','rms','identity'])
def test_activity_contract_rejects_malformed_evidence(failure):
    report,activity=fixture()
    w=activity['windows'][0];v=w['stems']['bass']
    if failure=='gap': w['start_seconds']=.1
    elif failure=='short': w['end_seconds']=.2
    elif failure=='fraction': v['sum_stem_energy_fraction']=.7
    elif failure=='null': v['sum_stem_energy_fraction']=None
    elif failure=='rms': v['rms']=2
    else: activity['source_sha256']='c'*64
    with pytest.raises(ValueError):
        attach_derived(report,source_activity=activity)
