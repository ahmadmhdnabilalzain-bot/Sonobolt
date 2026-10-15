"""Independent closed failure-projection controls; cloud execution only."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace


spec=importlib.util.spec_from_file_location('generic_failure_diagnostic_controls',
    Path(__file__).with_name('runner.py'))
D=importlib.util.module_from_spec(spec)
spec.loader.exec_module(D)


def location_shape(location):
    assert set(location)=={'file','function','line','is_origin'}
    assert location['file'] in D.DIAGNOSTIC_SOURCE_PATHS
    assert not Path(location['file']).is_absolute() and '..' not in Path(location['file']).parts
    assert type(location['line']) is int and location['line']>0
    assert type(location['is_origin']) is bool
    assert len(location['function'])<=80


def test_untrusted_messages_including_alphanumeric_secrets_and_same_word_spoofs_are_never_copied():
    secrets=('ALPHANUMPRIVATEVALUE123456789',
        'https://private.invalid/song.mp3?api_key=secret-token',
        'C:/Users/PrivatePerson/Documents/private-song.mp3',
        'rhythm_source_binding_invalid')
    for value in secrets:
        # Even owned words require an actual owned traceback origin.
        assert D.failure_details(ValueError(value))=={'reason_code':None,'location':None}
        try:
            private_locals={'private_name':value,'api_key':'never-publish-locals'}
            raise ValueError(value)
        except ValueError as error:
            result=D.failure_details(error)
        assert result=={'reason_code':None,'location':None}
        public=json.dumps(result)
        assert value not in public and 'never-publish-locals' not in public
    class DangerousString(ValueError):
        def __str__(self):
            raise AssertionError('failure projection must not stringify an exception')
    assert D.failure_details(DangerousString('private'))=={'reason_code':None,'location':None}


def test_actual_owned_reason_has_one_fixed_source_location_and_traceback_bound_is_fail_closed():
    try:
        D.grid_from_rhythm({},'a'*64,100)
    except ValueError as error:
        result=D.failure_details(error)
    assert result['reason_code']=='rhythm_source_binding_invalid'
    location_shape(result['location'])
    assert result['location']['file']=='development/playlist24-engine/runner.py'
    assert result['location']['function']=='grid_from_rhythm'
    assert result['location']['is_origin'] is True
    assert str(Path(D.__file__).resolve()) not in json.dumps(result)
    assert len(json.dumps(result))<512
    def deep(count):
        if count:
            return deep(count-1)
        D.grid_from_rhythm({},'a'*64,100)
    try:
        deep(140)
    except ValueError as error:
        bounded=D.failure_details(error)
    assert bounded=={'reason_code':None,'location':None}


def test_cli_persists_structured_owned_refusal_but_no_external_private_message_or_locals(tmp_path,monkeypatch,capsys):
    import sys
    job=tmp_path/'private-job.json'
    marker='ALPHANUMPRIVATEFILEMARKER987654'
    job.write_text(json.dumps({'private_marker':marker,'inputs':{}}),encoding='utf-8')
    original=D.render_saved
    def external_failure(value,root,**kwargs):
        Path(root).mkdir()
        private_name=marker
        raise ValueError('ALPHANUMPRIVATEERRORCONTENT12345')
    monkeypatch.setattr(D,'verify_reused_source',lambda repo:{})
    monkeypatch.setattr(D,'load_adapter',lambda *args:SimpleNamespace())
    for mode in ('external','owned'):
        output=tmp_path/mode
        monkeypatch.setattr(D,'render_saved',external_failure if mode=='external' else original)
        monkeypatch.setattr(sys,'argv',['runner.py','--job',str(job),'--work-root',str(output)])
        assert D.main()==2
        printed=capsys.readouterr().out.strip()
        result=json.loads(printed)
        assert result==json.loads((output/'FAILED.json').read_text(encoding='utf-8'))
        assert set(result)=={'status','exception_type','reason_code','location','musical_acceptance'}
        assert result['status']=='failed' and result['exception_type']=='ValueError'
        assert result['musical_acceptance'] is False
        location_shape(result['location'])
        assert result['location']['file']=='development/playlist24-engine/runner.py'
        if mode=='owned':
            assert result['reason_code']=='five_real_local_input_roles_required'
            assert result['location']['is_origin'] is True
        else:
            assert result['reason_code'] is None
            assert result['location']['function']=='main'
            assert result['location']['is_origin'] is False
        for private in (str(tmp_path),str(job),marker,'ALPHANUMPRIVATEERRORCONTENT12345','private_name','private_marker'):
            assert private not in printed
        assert not (output/'export/RESULT.json').exists()
