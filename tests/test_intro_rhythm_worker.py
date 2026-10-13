"""Real source decode, with only the installed-model/ML boundaries substituted."""
import importlib
import json

import numpy as np
import pytest
import soundfile as sf

from djai.cache import file_hash


def worker():
    try:
        return importlib.import_module('djai.intro_rhythm_worker')
    except ModuleNotFoundError:
        pytest.fail('Missing supervised intro-only rhythm worker')


def fixture(tmp_path):
    source = tmp_path / 'source.wav'
    t = np.arange(24000) / 8000
    sf.write(source, .2 * np.sin(2 * np.pi * 220 * t), 8000, subtype='FLOAT')
    checkpoint = tmp_path / 'checkpoint.ckpt'
    checkpoint.write_bytes(b'controlled installed model boundary')
    manifest = {'sha256': file_hash(checkpoint), 'name': 'controlled test checkpoint'}
    destination = tmp_path / 'job'
    destination.mkdir()
    job = {'source': str(source), 'source_sha256': file_hash(source), 'destination': str(destination)}
    return job, source, checkpoint, manifest, destination


def estimate():
    return {'status': 'estimated', 'bpm': 120., 'beats_seconds': [0., .5, 1., 1.5, 2., 2.5],
            'downbeats_seconds': [0., 2.], 'score_kind': 'uncalibrated_model',
            'limitations': ['Controlled estimator output; not musical acceptance.']}


def test_publishes_only_rhythm_from_actual_decode_and_installed_estimator(tmp_path, monkeypatch):
    module = worker()
    job, source, checkpoint, manifest, destination = fixture(tmp_path)
    monkeypatch.setattr(module, 'installed_model', lambda: (checkpoint, manifest))
    observed = {}
    def infer(signal, rate, actual_checkpoint, actual_manifest):
        observed.update(rate=rate, samples=len(signal), rms=float(np.sqrt(np.mean(signal ** 2))))
        assert actual_checkpoint == checkpoint and actual_manifest == manifest
        return estimate()
    monkeypatch.setattr(module, 'beat_this_rhythm', infer)
    result = module.work(job)
    assert result['status'] == 'complete'
    assert result['source_sha256'] == file_hash(source)
    assert result['source']['sha256'] == file_hash(source)
    assert result['source']['sample_rate_hz'] == 8000
    assert set(result['analysis']) == {'rhythm'}
    assert result['analysis']['rhythm'] == estimate()
    assert observed['rate'] == 22050 and observed['samples'] == 66150
    assert observed['rms'] > .1
    assert json.loads((destination / 'intro-rhythm.json').read_text()) == result
    assert not (destination / 'worker-error.json').exists()


def test_missing_model_fails_before_decode_with_error_receipt(tmp_path, monkeypatch):
    module = worker()
    job, source, _, _, destination = fixture(tmp_path)
    source.write_bytes(b'undecodable waveform')
    job['source_sha256'] = file_hash(source)
    monkeypatch.setattr(module, 'installed_model', lambda: None)
    with pytest.raises(ValueError, match='installed'):
        module.work(job)
    assert not (destination / 'intro-rhythm.json').exists()
    assert 'installed' in json.loads((destination / 'worker-error.json').read_text())['error']


@pytest.mark.parametrize('case', ['source_digest', 'model_digest', 'source_mutation', 'model_mutation', 'nan_output'])
def test_identity_or_nonfinite_failure_never_publishes_success(tmp_path, monkeypatch, case):
    module = worker()
    job, source, checkpoint, manifest, destination = fixture(tmp_path)
    if case == 'source_digest': job['source_sha256'] = '0' * 64
    if case == 'model_digest': manifest['sha256'] = '0' * 64
    monkeypatch.setattr(module, 'installed_model', lambda: (checkpoint, manifest))
    def infer(*args):
        if case == 'source_mutation': source.write_bytes(b'changed original during inference')
        if case == 'model_mutation': checkpoint.write_bytes(b'changed model during inference')
        result = estimate()
        if case == 'nan_output': result['beats_seconds'][0] = float('nan')
        return result
    monkeypatch.setattr(module, 'beat_this_rhythm', infer)
    with pytest.raises(ValueError): module.work(job)
    assert not (destination / 'intro-rhythm.json').exists()
    error = json.loads((destination / 'worker-error.json').read_text())
    assert error['type'] == 'ValueError' and error['error']


def test_existing_success_receipt_is_preserved(tmp_path, monkeypatch):
    module = worker()
    job, _, checkpoint, manifest, destination = fixture(tmp_path)
    existing = destination / 'intro-rhythm.json'
    existing.write_text('{"preserved":true}')
    monkeypatch.setattr(module, 'installed_model', lambda: (checkpoint, manifest))
    with pytest.raises(ValueError, match='new'):
        module.work(job)
    assert existing.read_text() == '{"preserved":true}'
