import pytest
from djai.optional_branches import OptionalBranches


def base():
    return {'source':{'sha256':'a'*64,'duration_seconds':10},'analysis':{'kept':42},
            'warnings':[],'capabilities':[],'processing':{}}


def evidence(identity='a'*64):
    return {'status':'complete','source_sha256':identity,'duration_seconds':10,'frames':[],
            'method':'test pitch','configuration':{},'implementation_fingerprint':'fixture'}


def test_failed_optional_branch_preserves_base_and_other_valid_branch(monkeypatch):
    monkeypatch.setattr('djai.fusion.validate_report',lambda r:None)
    original=base();runner=OptionalBranches(original)
    def fail():
        raise ValueError('Worker reached memory limit')
    assert runner.run('Notes','polyphonic_notes',fail) is None
    runner.run('Pitch','pitch_tracking',evidence)
    result=runner.finish()
    assert result['analysis']['kept']==42
    assert result['analysis']['pitch_tracking']['source_sha256']=='a'*64
    assert result['processing']['status']=='partial'
    assert result['processing']['optional_branches'][0]['status']=='failed'
    assert original['warnings']==[] and 'pitch_tracking' not in original['analysis']


def test_cross_source_evidence_isolated_as_failure(monkeypatch):
    monkeypatch.setattr('djai.fusion.validate_report',lambda r:None)
    runner=OptionalBranches(base())
    runner.run('Pitch','pitch_tracking',lambda:evidence('b'*64))
    result=runner.finish()
    assert 'pitch_tracking' not in result['analysis']
    assert result['processing']['status']=='partial'


def test_no_output_is_not_success(monkeypatch):
    monkeypatch.setattr('djai.fusion.validate_report',lambda r:None)
    runner=OptionalBranches(base());runner.run('Pitch','pitch_tracking',lambda:None)
    assert runner.finish()['processing']['status']=='partial'


def test_user_interrupt_is_not_swallowed():
    runner=OptionalBranches(base())
    def cancel():
        raise KeyboardInterrupt()
    with pytest.raises(KeyboardInterrupt):
        runner.run('Pitch','pitch_tracking',cancel)


def test_optional_import_failure_is_recorded():
    runner=OptionalBranches(base())
    runner.invoke('Missing optional model','pitch_tracking','djai_module_that_does_not_exist','infer')
    assert runner.finish()['processing']['optional_branches'][0]['status']=='failed'
