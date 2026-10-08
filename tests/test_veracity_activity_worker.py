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


def _native_clock_case(tmp_path, monkeypatch, *, mp3):
    """Use actual native/canonical decoding; replace only learned inference."""
    import subprocess
    from djai import audio
    from djai.voice_activity_query import CHECKPOINT, CHECKPOINT_SHA

    module, _, source, _, job = setup_worker(tmp_path, monkeypatch)
    frames, rate = 44117, 44100
    sf.write(source, np.zeros(frames, dtype=np.float32), rate, subtype='FLOAT')
    if mp3:
        encoded = tmp_path / 'gapless.mp3'
        subprocess.run([audio.executable('ffmpeg'), '-nostdin', '-v', 'error', '-n',
                        '-i', str(source), '-map', '0:a:0', '-c:a', 'libmp3lame',
                        '-b:a', '128k', '-write_xing', '1', str(encoded)],
                       capture_output=True, timeout=15, check=True, **audio._hidden())
        source = encoded
    job.update(source=str(source), source_sha256=module.file_hash(source))
    manifest = {'revision': '0983900f136173015f3c5d0b116be014edd33905',
                'assets': {CHECKPOINT: {'sha256': CHECKPOINT_SHA}}}
    monkeypatch.setattr(module, 'installed_veracity_model', lambda: manifest)
    monkeypatch.setattr(module, 'load_veracity_state', lambda: ({}, manifest))
    baseline, _, _, _ = audio.load_audio(source)
    assert baseline['duration_seconds'] == round(frames / rate, 6)
    return module, job, baseline, audio.probe(source), frames, rate


def test_gapless_mp3_attaches_on_decoded_source_clock(tmp_path, monkeypatch):
    from djai.dedicated_voice_activity import validate_activity

    module, job, baseline, container, frames, rate = _native_clock_case(
        tmp_path, monkeypatch, mp3=True)
    assert container['duration_seconds'] - baseline['duration_seconds'] > .02
    result = module.work(job)
    assert result['source_duration_seconds'] == baseline['duration_seconds']
    assert result['source_timeline']['frames'] == frames
    assert result['source_timeline']['sample_rate_hz'] == rate
    assert result['source_timeline']['container_duration_seconds'] == container['duration_seconds']
    assert validate_activity(result, baseline)['unknown_requested_seconds'] == 0


def test_odd_native_frame_count_is_not_replaced_by_resampled_duration(tmp_path, monkeypatch):
    from djai.dedicated_voice_activity import validate_activity

    module, job, baseline, container, frames, rate = _native_clock_case(
        tmp_path, monkeypatch, mp3=False)
    result = module.work(job)
    assert result['canonical']['frames'] == (frames + 1) // 2
    assert result['source_duration_seconds'] == baseline['duration_seconds']
    assert result['source_duration_seconds'] != round(result['canonical']['duration_seconds'], 6)
    assert result['source_timeline']['duration_seconds'] == frames / rate
    assert validate_activity(result, baseline)['covered_display_bin_seconds'] == baseline['duration_seconds']
