"""Real tiny decode clocks; only learned inference/model loading are replaced.

No acquired recording, lyrics, network or checkpoint is used. The staged worker
is byte-identical production before the cloud RED gate; no validation is mocked.
"""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import uuid
import wave

import numpy as np
import pytest
import soundfile as sf

from djai import audio
from djai.dedicated_voice_activity import validate_activity
from djai.voice_activity_query import CHECKPOINT, CHECKPOINT_SHA

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
HERE = HERE / 'voice-fixture'
NATIVE_RATE = 44100
NATIVE_FRAMES = 44117  # Odd count distinguishes source clock from ceil-resampling.


def setup_case(tmp_path, monkeypatch, *, mp3=False):
    pins = json.loads((HERE / 'SOURCE-PINS.json').read_bytes())['files']
    for relative, expected in pins.items():
        raw = (ROOT / relative).read_bytes()
        assert {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()} == expected
    spec = importlib.util.spec_from_file_location('djai._staged_voice_' + uuid.uuid4().hex,
                                                  HERE / 'worker_candidate.py')
    worker = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = worker
    spec.loader.exec_module(worker)
    source = tmp_path / 'invented.wav'
    with wave.open(str(source), 'wb') as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(NATIVE_RATE)
        writer.writeframes(b'\0\0' * NATIVE_FRAMES)
    if mp3:
        encoded = tmp_path / 'invented-gapless.mp3'
        subprocess.run([audio.executable('ffmpeg'), '-nostdin', '-v', 'error', '-n',
                        '-i', str(source), '-map', '0:a:0', '-c:a', 'libmp3lame',
                        '-b:a', '128k', '-write_xing', '1', str(encoded)],
                       capture_output=True, timeout=15, check=True, **audio._hidden())
        source = encoded
    # Independently execute the actual baseline's native sample-count semantics.
    baseline, _, _, _ = audio.load_audio(source)
    assert baseline['duration_seconds'] == round(NATIVE_FRAMES / NATIVE_RATE, 6)
    destination = tmp_path / 'worker-output'
    destination.mkdir()
    import djai.veracity_network as network
    import djai.veracity_streaming as streaming
    manifest = {'revision': '0983900f136173015f3c5d0b116be014edd33905',
                'assets': {CHECKPOINT: {'sha256': CHECKPOINT_SHA}}}
    monkeypatch.setattr(worker, 'installed_veracity_model', lambda: manifest)
    monkeypatch.setattr(worker, 'load_veracity_state', lambda: ({}, manifest))
    calls = []
    class Model:
        def load_tensor_state(self, state):
            return self
    monkeypatch.setattr(network, 'build_network', Model)
    def logits(model, path, **kwargs):
        calls.append((path, kwargs))
        return np.zeros(1 + sf.info(path).frames // 315, dtype=np.float32)
    monkeypatch.setattr(streaming, 'stream_logits', logits)
    job = {'source': str(source), 'source_sha256': worker.file_hash(source),
           'destination': str(destination)}
    return worker, streaming, source, destination, job, baseline, calls


def test_gapless_mp3_uses_native_decoded_clock_and_attaches_to_genuine_baseline(tmp_path, monkeypatch):
    worker, _, source, destination, job, baseline, calls = setup_case(tmp_path, monkeypatch, mp3=True)
    original_header = audio.probe(source)
    assert original_header['duration_seconds'] - baseline['duration_seconds'] > .02
    original_source = source.read_bytes()
    result = worker.work(job)
    assert len(calls) == 1 and source.read_bytes() == original_source
    assert result['source_duration_seconds'] == baseline['duration_seconds']
    assert result['canonical']['frames'] == (NATIVE_FRAMES + 1) // 2
    assert result['canonical']['duration_seconds'] == result['canonical']['frames'] / 22050
    observed = validate_activity(result, baseline)
    assert observed['unknown_requested_seconds'] == 0
    assert result['configuration']['silence_shortcut'] is False
    assert json.loads((destination / 'voice-activity.json').read_bytes()) == result


def test_odd_native_frame_proof_retains_container_and_source_clocks_without_rebasing(tmp_path, monkeypatch):
    worker, _, source, _, job, baseline, calls = setup_case(tmp_path, monkeypatch)
    original_header = audio.probe(source)
    result = worker.work(job)
    assert len(calls) == 1
    assert result['source_duration_seconds'] == baseline['duration_seconds']
    assert result['source_duration_seconds'] != round(result['canonical']['duration_seconds'], 6)
    proof = result['source_timeline']
    assert proof == {'method': 'native_decoded_frame_count', 'frames': NATIVE_FRAMES,
                     'sample_rate_hz': NATIVE_RATE, 'channels': 1,
                     'duration_seconds': NATIVE_FRAMES / NATIVE_RATE,
                     'container_duration_seconds': original_header['duration_seconds']}
    assert validate_activity(result, baseline)['covered_display_bin_seconds'] == baseline['duration_seconds']


def test_shorter_canonical_leaves_source_tail_unknown_instead_of_shortening_source(tmp_path, monkeypatch):
    worker, _, _, _, job, baseline, calls = setup_case(tmp_path, monkeypatch)
    decode = worker.decode_file
    def shorter(*args, **kwargs):
        decode(*args, **kwargs)
        samples, rate = sf.read(args[1], dtype='float32')
        sf.write(args[1], samples[:-1], rate, subtype='FLOAT')
    monkeypatch.setattr(worker, 'decode_file', shorter)
    result = worker.work(job)
    assert len(calls) == 1 and result['source_duration_seconds'] == baseline['duration_seconds']
    observed = validate_activity(result, baseline)
    expected = baseline['duration_seconds'] - result['canonical']['duration_seconds']
    assert expected > 0 and observed['unknown_requested_seconds'] == pytest.approx(expected, rel=0, abs=1e-12)


@pytest.mark.parametrize('damage', ['material-duration', 'non-float-format'])
def test_invalid_canonical_still_refuses_before_inference(tmp_path, monkeypatch, damage):
    worker, _, _, destination, job, _, calls = setup_case(tmp_path, monkeypatch)
    decode = worker.decode_file
    def invalid(*args, **kwargs):
        decode(*args, **kwargs)
        if damage == 'material-duration':
            samples, rate = sf.read(args[1], dtype='float32')
            sf.write(args[1], samples[:-1000], rate, subtype='FLOAT')
        else:
            count = sf.info(args[1]).frames
            sf.write(args[1], np.zeros(count, dtype=np.float32), 22050, subtype='PCM_16')
    monkeypatch.setattr(worker, 'decode_file', invalid)
    with pytest.raises(ValueError, match='canonical timeline'):
        worker.work(job)
    assert calls == [] and not (destination / 'voice-activity.json').exists()


def test_wrong_original_source_hash_refuses_before_decode(tmp_path, monkeypatch):
    worker, _, _, destination, job, _, calls = setup_case(tmp_path, monkeypatch)
    job['source_sha256'] = '0' * 64
    with pytest.raises(ValueError, match='before decoding'):
        worker.work(job)
    assert not (destination / 'canonical.wav').exists() and calls == []


def test_source_changed_during_canonical_decode_is_not_a_new_clock_authority(tmp_path, monkeypatch):
    worker, _, source, destination, job, _, calls = setup_case(tmp_path, monkeypatch)
    decode = worker.decode_file
    def changed(*args, **kwargs):
        decode(*args, **kwargs)
        with source.open('ab') as stream:
            stream.write(b'changed source after decode')
    monkeypatch.setattr(worker, 'decode_file', changed)
    with pytest.raises(ValueError, match='changed during decoding'):
        worker.work(job)
    assert calls == [] and not (destination / 'voice-activity.json').exists()


@pytest.mark.parametrize('target', ['source', 'canonical', 'model'])
def test_original_evidence_changed_during_inference_still_rejected(tmp_path, monkeypatch, target):
    worker, streaming, source, destination, job, _, calls = setup_case(tmp_path, monkeypatch)
    original = streaming.stream_logits
    def changed(model, path, **kwargs):
        values = original(model, path, **kwargs)
        if target == 'model':
            monkeypatch.setattr(worker, 'installed_veracity_model', lambda: {'different': True})
        else:
            with (source if target == 'source' else Path(path)).open('ab') as stream:
                stream.write(b'changed evidence')
        return values
    monkeypatch.setattr(streaming, 'stream_logits', changed)
    with pytest.raises(ValueError, match='changed during inference'):
        worker.work(job)
    assert len(calls) == 1 and not (destination / 'voice-activity.json').exists()
