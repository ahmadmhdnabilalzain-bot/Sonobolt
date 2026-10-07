import pytest
from djai.passage_activity import summarize_activity


def fixture():
    windows=[]
    for i,value in enumerate([1.,0.]):
        windows.append({'start_seconds':i*.25,'end_seconds':(i+1)*.25,
                        'stems':{name:{'rms':value if name=='bass' else 0.} for name in ['drums','bass','other','vocals']}})
    return {'source':{'sha256':'a'*64,'duration_seconds':.5},'analysis':{'source_activity':{
        'source_sha256':'a'*64,'separation_model_sha256':'b'*64,'windows':windows}}}


def test_energy_not_decibels_is_weighted_and_partial_windows_clipped():
    result=summarize_activity(fixture(),.125,.5)
    assert result['coverage_seconds']==.375
    assert result['stems']['bass']['rms']==pytest.approx((1/3)**.5)
    assert result['stems']['bass']['sum_stem_energy_fraction']==1
    assert result['stems']['vocals']['rms_dbfs'] is None


def test_silence_and_unavailable_are_distinct():
    result=summarize_activity(fixture(),.25,.5)
    assert result['stems']['bass']['rms']==0
    assert result['stems']['bass']['sum_stem_energy_fraction'] is None
    report=fixture();report['analysis'].clear()
    assert summarize_activity(report,0,.5) is None


@pytest.mark.parametrize('failure',['source','gap','short','nan'])
def test_missing_or_invalid_evidence_cannot_be_used(failure):
    report=fixture();a=report['analysis']['source_activity']
    if failure=='source':a['source_sha256']='c'*64
    elif failure=='gap':a['windows'][1]['start_seconds']=.3
    elif failure=='short':a['windows'].pop()
    else:a['windows'][0]['stems']['bass']['rms']=float('nan')
    with pytest.raises(ValueError):summarize_activity(report,0,.5)
