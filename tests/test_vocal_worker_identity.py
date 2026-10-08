import pytest
import wave
from djai import vocal_worker
from djai.cache import file_hash


def setup(tmp_path,monkeypatch):
    source=tmp_path/'source.wav'
    with wave.open(str(source), 'wb') as writer:
        writer.setnchannels(1);writer.setsampwidth(2);writer.setframerate(16000)
        writer.writeframes(b'\0\0' * 32000)
    job={'source':str(source),'source_sha256':file_hash(source),'destination':str(tmp_path)}
    return source,job


def test_invalid_identity_stops_before_model(tmp_path,monkeypatch):
    source,job=setup(tmp_path,monkeypatch);source.write_bytes(b'changed')
    monkeypatch.setattr(vocal_worker,'analyze_sounds',lambda *a,**k:pytest.fail('No inference allowed'))
    with pytest.raises(ValueError,match='identity'):vocal_worker.work(job)
    assert not (tmp_path/'sound-evidence.json').exists()


def test_source_change_during_inference_prevents_publication(tmp_path,monkeypatch):
    source,job=setup(tmp_path,monkeypatch)
    def infer(*a,**k):source.write_bytes(b'changed');return {}
    monkeypatch.setattr(vocal_worker,'analyze_sounds',infer)
    with pytest.raises(ValueError,match='during'):vocal_worker.work(job)
    assert not (tmp_path/'sound-evidence.json').exists()


def test_model_context_forwarded_and_recorded(tmp_path,monkeypatch):
    source,job=setup(tmp_path,monkeypatch);job.update(model='cnn14',window_seconds=10)
    observed={}
    def infer(*a,**k):
        observed.update(k);return {'model':{'name':'fixture'},'window_seconds':10,'decision_policy':{}}
    monkeypatch.setattr(vocal_worker,'analyze_sounds',infer)
    result=vocal_worker.work(job)
    assert observed=={'model_name':'cnn14','window_seconds':10}
    assert result['source_sha256']==file_hash(source)
    assert (tmp_path/'sound-evidence.json').exists()
