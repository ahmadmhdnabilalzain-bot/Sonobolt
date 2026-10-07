import pytest
from djai import lyrics, fast_lyric_model, turbo_int8_model


@pytest.mark.parametrize('backend', ['base', 'small-int8', 'turbo-int8'])
def test_selected_offline_verifier_and_worker_parameters(tmp_path, monkeypatch, backend):
    checked=[]
    def verify(name):
        checked.append(name)
        return {'name':name}
    monkeypatch.setattr(lyrics,'installed_lyric_model',lambda:verify('base'))
    monkeypatch.setattr(fast_lyric_model,'installed_fast_model',lambda:verify('small-int8'))
    monkeypatch.setattr(turbo_int8_model,'installed_turbo_int8_model',lambda:verify('turbo-int8'))
    monkeypatch.setattr(lyrics,'installed_tag_model',lambda:{'name':'tagger'})
    calls=[]
    def worker(path, output, **kwargs):
        calls.append(kwargs)
        return {'result_path':str(tmp_path/kwargs['result_name']),'resources':{'elapsed_seconds':0}}
    monkeypatch.setattr(lyrics,'run_worker',worker)
    result=lyrics.transcribe(tmp_path/'source.wav',tmp_path,backend=backend,language='ar',timeout_seconds=20,memory_mib=2000)
    assert checked==[backend]
    assert len(calls)==2
    assert calls[1]['parameters']['backend']==backend
    assert calls[1]['parameters']['language']=='ar'
    assert calls[1]['memory_mib']==2000
    assert 0<calls[1]['timeout_seconds']<=20
    assert result['vocal_stage_reused'] is False


def test_missing_turbo_does_not_fall_back_or_run(tmp_path,monkeypatch):
    monkeypatch.setattr(turbo_int8_model,'installed_turbo_int8_model',lambda:None)
    monkeypatch.setattr(lyrics,'installed_tag_model',lambda:{})
    def forbidden(*args,**kwargs):
        pytest.fail('Unexpected fallback or worker execution')
    monkeypatch.setattr(lyrics,'installed_lyric_model',forbidden)
    monkeypatch.setattr(lyrics,'run_worker',forbidden)
    with pytest.raises(ValueError,match='Install'):
        lyrics.transcribe(tmp_path/'source.wav',tmp_path,backend='turbo-int8')


def test_invalid_backend_fails_before_verification(tmp_path,monkeypatch):
    monkeypatch.setattr(lyrics,'installed_lyric_model',lambda:pytest.fail('Verifier called'))
    with pytest.raises(ValueError,match='Unknown'):
        lyrics.transcribe(tmp_path/'source.wav',tmp_path,backend='unlisted')


def test_public_default_stays_base():
    import inspect
    assert inspect.signature(lyrics.transcribe).parameters['backend'].default=='base'
