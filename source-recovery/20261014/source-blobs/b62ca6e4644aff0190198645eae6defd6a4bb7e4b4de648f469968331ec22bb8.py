"""Worker integrity checks; mocked inference establishes no detection accuracy."""
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf


def setup_worker(tmp_path, monkeypatch):
    import djai.veracity_activity_worker as module
    import djai.veracity_network as network
    import djai.veracity_streaming as streaming
    source = tmp_path / 'input.wav'
    sf.write(source, np.zeros(22050, dtype=np.float32), 22050, subtype='FLOAT')
    destination = tmp_path / 'output'
    destination.mkdir()
    manifest = {'synthetic_test_identity': True}
    monkeypatch.setattr(module, 'installed_veracity_model', lambda: manifest)
    monkeypatch.setattr(module, 'load_veracity_state', lambda: ({}, manifest))
    class Model:
        def load_tensor_state(self, state):
            return self
    monkeypatch.setattr(network, 'build_network', Model)
    monkeypatch.setattr(streaming, 'stream_logits',
                        lambda model, path, **kw: np.zeros(71, dtype=np.float32))
    job = {'source': str(source), 'source_sha256': module.file_hash(source),
           'destination': str(destination)}
    return module, streaming, source, destination, job


def test_complete_timeline_retains_endpoint_and_no_silence_shortcut(tmp_path, monkeypatch):
    module, streaming, source, destination, job = setup_worker(tmp_path, monkeypatch)
    calls = []
    def infer(model, path, **options):
        calls.append((path, options))
        return np.zeros(71, dtype=np.float32)
    monkeypatch.setattr(streaming, 'stream_logits', infer)
    result = module.work(job)
    assert len(calls) == 1  # Raw detector is invoked even for zero waveform.
    assert result['frame_count'] == 71
    assert result['frame_centers_seconds'][-1] == 1
    assert result['author_threshold_pass_frames'] == 0
    assert result['configuration']['silence_shortcut'] is False
    assert result['source_sha256'] == module.file_hash(source)
    assert (destination / 'voice-activity.json').exists()


@pytest.mark.parametrize('target', ['source', 'canonical', 'model'])
def test_changed_evidence_during_inference_is_rejected(tmp_path, monkeypatch, target):
    module, streaming, source, destination, job = setup_worker(tmp_path, monkeypatch)
    def infer(model, path, **options):
        if target == 'model':
            monkeypatch.setattr(module, 'installed_veracity_model', lambda: {'changed': True})
        else:
            selected = source if target == 'source' else Path(path)
            with selected.open('ab') as stream:
                stream.write(b'changed')
        return np.zeros(71, dtype=np.float32)
    monkeypatch.setattr(streaming, 'stream_logits', infer)
    with pytest.raises(ValueError, match='changed during inference'):
        module.work(job)
    assert not (destination / 'voice-activity.json').exists()


def test_changed_source_before_decode_is_rejected(tmp_path, monkeypatch):
    module, streaming, source, destination, job = setup_worker(tmp_path, monkeypatch)
    job['source_sha256'] = '0' * 64
    with pytest.raises(ValueError, match='before decoding'):
        module.work(job)
    assert not (destination / 'canonical.wav').exists()


def test_missing_output_frame_is_rejected(tmp_path, monkeypatch):
    module, streaming, source, destination, job = setup_worker(tmp_path, monkeypatch)
    monkeypatch.setattr(streaming, 'stream_logits',
                        lambda *args, **kwargs: np.zeros(70, dtype=np.float32))
    with pytest.raises(ValueError, match='score timeline'):
        module.work(job)
    assert not (destination / 'voice-activity.json').exists()
