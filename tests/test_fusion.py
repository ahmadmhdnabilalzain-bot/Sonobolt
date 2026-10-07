import pytest
from djai.fusion import attach_derived


def test_unrelated_derived_results_cannot_attach():
    report={'source':{'sha256':'a'*64,'duration_seconds':10},'analysis':{},'capabilities':[]}
    with pytest.raises(ValueError,match='another source'):
        attach_derived(report,lyrics={'status':'complete','source_sha256':'b'*64})
    with pytest.raises(ValueError,match='timeline'):
        attach_derived(report,lyrics={'status':'complete','source_sha256':'a'*64,'duration_seconds':20})


@pytest.mark.parametrize('duration',[float('nan'),float('inf'),-float('inf')])
def test_nonfinite_derived_duration_cannot_bypass_timeline_check(duration):
    report=report_fixture()
    with pytest.raises(ValueError,match='timeline'):
        attach_derived(report,lyrics={'status':'complete','source_sha256':'a'*64,'duration_seconds':duration})


def report_fixture():
    return {'source':{'sha256':'a'*64,'duration_seconds':10},'analysis':{},
            'capabilities':[],'evidence':[]}


def pitch_fixture():
    return {'status':'complete','source_sha256':'a'*64,'duration_seconds':10.00001,
            'method':'pYIN','configuration':{'core_seconds':8},
            'implementation_fingerprint':'code-and-config-hash','frames':[]}


def test_pitch_provenance_preserves_source_and_derived_timelines(monkeypatch):
    monkeypatch.setattr('djai.fusion.validate_report',lambda r:None)
    original=report_fixture(); pitch=pitch_fixture()
    result=attach_derived(original,pitch_tracking=pitch)
    row=result['evidence'][0]
    assert row['duration_seconds']==10
    assert row['configuration']['derived_duration_seconds']==10.00001
    assert row['analysis_sample_rate_hz']==32000
    assert row['uncertainty_kind']=='uncalibrated_model'
    assert row['checkpoint_sha256'] is None
    assert original['evidence']==[]
    assert 'derived_duration_seconds' not in pitch['configuration']
    again=attach_derived(result,pitch_tracking=pitch)
    assert len(again['evidence'])==1
    assert again['capabilities']==result['capabilities']


def test_note_provenance_requires_and_retains_checkpoint(monkeypatch):
    monkeypatch.setattr('djai.fusion.validate_report',lambda r:None)
    notes=pitch_fixture(); notes['model']={'sha256':'b'*64}
    result=attach_derived(report_fixture(),polyphonic_notes=notes)
    row=result['evidence'][0]
    assert row['checkpoint_sha256']=='b'*64
    assert row['analysis_sample_rate_hz']==22050
    del notes['model']
    with pytest.raises(ValueError,match='checkpoint'):
        attach_derived(report_fixture(),polyphonic_notes=notes)


def test_sound_flattening_keeps_formal_model_and_decision_provenance(monkeypatch):
    monkeypatch.setattr('djai.fusion.validate_report',lambda r:None)
    sound={'status':'complete','source_sha256':'a'*64,'duration_seconds':10,
           'implementation_fingerprint':'sound-code','analysis':{'method':'PANNs',
           'model':{'assets':{'checkpoint.pth':{'sha256':'c'*64},'labels.csv':{'sha256':'d'*64}}},'decision_policy':{'presence':.5},'window_seconds':2}}
    result=attach_derived(report_fixture(),sound_evidence=sound)
    row=result['evidence'][0]
    assert row['checkpoint_sha256']=='c'*64
    assert row['configuration']['asset_sha256']['labels.csv']=='d'*64
    assert row['configuration']['presence']==.5
    assert row['configuration']['window_seconds']==2
    assert result['analysis']['sound_evidence']['source_sha256']=='a'*64


@pytest.mark.parametrize('branch,display',[
    ('bass_pitch','Estimated bass-stem pitch'),
    ('source_activity','Separated source activity'),
    ('semantic_structure','Functional section candidates'),
])
def test_replacement_removes_obsolete_provenance_and_preserves_other_branches(monkeypatch,branch,display):
    monkeypatch.setattr('djai.fusion.validate_report',lambda r:None)
    old=pitch_fixture()
    old.update(separation_model_sha256='b'*64,decision_policy={'revision':1},model={'sha256':'b'*64})
    first=attach_derived(report_fixture(),**{branch:old})
    first['capabilities'].append({'name':'Unrelated observation','status':'estimated'})
    first['evidence'].append({'capability':'unrelated','method':'retain me'})
    new=dict(old,implementation_fingerprint='new-code',method='replacement',
             separation_model_sha256='c'*64,decision_policy={'revision':2},model={'sha256':'c'*64})
    result=attach_derived(first,**{branch:new})
    rows=[r for r in result['evidence'] if r['capability']==branch]
    assert len(rows)==1
    assert rows[0]['checkpoint_sha256']=='c'*64
    assert sum(r['name']==display for r in result['capabilities'])==1
    assert {'capability':'unrelated','method':'retain me'} in result['evidence']
    assert any(r['name']=='Unrelated observation' for r in result['capabilities'])
    assert first['analysis'][branch]['model']['sha256']=='b'*64
