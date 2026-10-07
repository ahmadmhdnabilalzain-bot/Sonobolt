"""Staged publication-policy tests; no FFmpeg, inference or real deck stretching."""
from copy import deepcopy
import importlib.util
import json
import os
from pathlib import Path
import sys

import numpy as np
import pytest
import soundfile as sf

from djai.cache import file_hash

RATE = 44100


@pytest.fixture
def renderer(monkeypatch):
    name = 'djai.scheduled_render_staged'
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name('scheduled_render.py'))
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, 'fingerprint', lambda config: module._digest(config))
    monkeypatch.setattr(module, 'probe', lambda path: {'duration_seconds': 512/RATE})

    def prepare(path, destination, *, duration_seconds, tempo, start_seconds):
        frames = round(duration_seconds/tempo*RATE)
        sf.write(destination, np.zeros((frames, 2)), RATE, subtype='FLOAT')
        return {'source_sha256': file_hash(path), 'frames': frames, 'tempo_multiplier': tempo}

    monkeypatch.setattr(module, 'prepare_deck', prepare)
    return module


def fixture_plan(tmp_path, unit=128):
    tracks = []
    for index, start in enumerate((0, unit)):
        path = tmp_path/f'source-{index}.wav'
        sf.write(path, np.zeros((4*unit, 2)), RATE, subtype='FLOAT')
        tracks.append({'track_id': f't{index}', 'source_path': str(path),
                       'source_sha256': file_hash(path), 'source_start_seconds': 0.,
                       'tempo_multiplier': 1., 'start_frame': start, 'frames': 2*unit})
    return {'plan_schema_version': 'scheduled-performance-plan-v1', 'sample_rate_hz': RATE,
            'target_frames': 3*unit, 'tracks': tracks, 'transitions': [
                {'outgoing_track_id': 't0', 'incoming_track_id': 't1',
                 'start_frame': unit, 'frames': unit, 'technique': 'bass_exchange'}]}


def mock_raw(renderer, monkeypatch, amplitude=.8):
    raw = np.tile(np.array([[amplitude, -amplitude], [.1*amplitude, .2*amplitude]]), (192, 1))
    def render(tracks, transitions, deck_paths, destination, target, fades):
        sf.write(destination, raw, RATE, subtype='DOUBLE')
        return float(np.max(np.abs(raw)))
    monkeypatch.setattr(renderer, '_render_unscaled', render)
    return raw


def measurement(peak):
    return {'status': 'unavailable', 'integrated_lufs': None, 'true_peak_dbfs': peak,
            'method': 'FFmpeg ebur128, oversampled true peak.',
            'resolution': 'Summary rounded by FFmpeg to 0.1 LU/dB.',
            'limitations': ['Sub-400ms integrated loudness unavailable.']}


def scan_pair(renderer, monkeypatch, raw_peak, final_peak):
    calls = []
    def scan(path, duration):
        calls.append((path.name, duration))
        return measurement(raw_peak if path.name == 'unscaled.wav' else final_peak)
    # raising=False makes the RED test exercise the old publication behavior.
    monkeypatch.setattr(renderer, 'loudness', scan, raising=False)
    return calls


def failed_folder(tmp_path):
    folder, = (tmp_path/'outputs').glob('scheduled-set-*')
    assert not (folder/'mix.wav').exists()
    assert not list(folder.glob('intermediates-*'))
    assert json.loads((folder/'status.json').read_text())['status'] == 'failed'
    return folder


def test_true_peak_overshoot_at_safe_sample_peak_scales_whole_set_once(tmp_path, renderer, monkeypatch):
    plan = fixture_plan(tmp_path)
    original = deepcopy(plan)
    raw = mock_raw(renderer, monkeypatch)
    calls = scan_pair(renderer, monkeypatch, 1., -1.2)
    result = renderer.render_scheduled_plan(plan, tmp_path/'outputs')
    expected = 10**((-1.15-1.)/20)
    assert result['gain'] == pytest.approx(expected)
    assert result['gain_application_count'] == 1
    assert calls == [('unscaled.wav', 384/RATE), ('mix.wav', 384/RATE)]
    output, rate = sf.read(result['path'])
    np.testing.assert_array_equal(output, (raw*expected).astype(np.float32).astype(np.float64))
    assert rate == RATE and output.shape == (384, 2)
    assert plan == original
    assert result['true_peak_publication']['raw']['true_peak_dbfs'] == 1.
    assert result['true_peak_publication']['published']['true_peak_dbfs'] == -1.2
    assert result['true_peak_publication']['status'] == 'measured'
    assert '0.1' in result['true_peak_publication']['published']['resolution']
    assert result['output_sha256'] == file_hash(Path(result['path']))
    assert all(file_hash(Path(t['source_path'])) == t['source_sha256'] for t in plan['tracks'])


def test_sample_peak_ceiling_can_supply_stricter_single_gain(tmp_path, renderer, monkeypatch):
    mock_raw(renderer, monkeypatch, amplitude=2.)
    scan_pair(renderer, monkeypatch, -3., -9.)
    result = renderer.render_scheduled_plan(fixture_plan(tmp_path), tmp_path/'outputs')
    assert result['gain'] == pytest.approx(renderer.CEILING/2.)
    assert result['true_peak_publication']['raw']['true_peak_dbfs'] == -3.


def test_already_safe_signal_is_not_boosted(tmp_path, renderer, monkeypatch):
    mock_raw(renderer, monkeypatch)
    scan_pair(renderer, monkeypatch, -4., -4.)
    result = renderer.render_scheduled_plan(fixture_plan(tmp_path), tmp_path/'outputs')
    assert result['gain'] == 1.
    assert result['true_peak_publication']['post_audit_ceiling_dbfs'] == -1.1


@pytest.mark.parametrize('invalid', [None, float('nan'), float('inf'), float('-inf'), True, '1.0'])
def test_unknown_or_nonfinite_raw_peak_rejects_nonzero_audio(tmp_path, renderer, monkeypatch, invalid):
    mock_raw(renderer, monkeypatch)
    scan_pair(renderer, monkeypatch, invalid, -2.)
    with pytest.raises(ValueError, match='true.peak'):
        renderer.render_scheduled_plan(fixture_plan(tmp_path), tmp_path/'outputs')
    failed_folder(tmp_path)


@pytest.mark.parametrize('invalid', [-1., None, float('nan'), float('inf'), True])
def test_postpublication_headroom_failure_deletes_owned_mix(tmp_path, renderer, monkeypatch, invalid):
    mock_raw(renderer, monkeypatch)
    scan_pair(renderer, monkeypatch, 1., invalid)
    with pytest.raises(ValueError, match='true.peak'):
        renderer.render_scheduled_plan(fixture_plan(tmp_path), tmp_path/'outputs')
    failed_folder(tmp_path)


def test_exact_zero_can_explain_unavailable_true_peak(tmp_path, renderer, monkeypatch):
    mock_raw(renderer, monkeypatch, amplitude=0.)
    calls = scan_pair(renderer, monkeypatch, None, None)
    result = renderer.render_scheduled_plan(fixture_plan(tmp_path), tmp_path/'outputs')
    assert result['gain'] == 1. and result['gain_application_count'] == 1
    assert len(calls) == 2
    policy = result['true_peak_publication']
    assert policy['status'] == 'unavailable'
    assert policy['reason'] == 'Literal zero samples have unlimited headroom; no finite true peak is reported.'
    assert policy['raw']['true_peak_dbfs'] is None
    assert policy['published']['true_peak_dbfs'] is None
    assert not np.any(sf.read(result['path'])[0])


def test_scan_failure_after_publication_cleans_output(tmp_path, renderer, monkeypatch):
    mock_raw(renderer, monkeypatch)
    def scan(path, duration):
        if path.name == 'mix.wav':
            raise ValueError('true-peak scan failed')
        return measurement(1.)
    monkeypatch.setattr(renderer, 'loudness', scan, raising=False)
    with pytest.raises(ValueError, match='scan failed'):
        renderer.render_scheduled_plan(fixture_plan(tmp_path), tmp_path/'outputs')
    failed_folder(tmp_path)


@pytest.mark.parametrize('filename', ['unscaled.wav', 'mix.wav'])
def test_scan_cannot_mutate_audio_identity(tmp_path, renderer, monkeypatch, filename):
    mock_raw(renderer, monkeypatch)
    def scan(path, duration):
        if path.name == filename:
            with path.open('ab') as stream:
                stream.write(b'changed')
        return measurement(1. if path.name == 'unscaled.wav' else -1.2)
    monkeypatch.setattr(renderer, 'loudness', scan, raising=False)
    with pytest.raises(ValueError, match='changed'):
        renderer.render_scheduled_plan(fixture_plan(tmp_path), tmp_path/'outputs')
    failed_folder(tmp_path)


def test_exact_reported_post_audit_boundary_is_accepted(tmp_path, renderer, monkeypatch):
    mock_raw(renderer, monkeypatch)
    scan_pair(renderer, monkeypatch, -1.2, -1.1)
    result = renderer.render_scheduled_plan(fixture_plan(tmp_path), tmp_path/'outputs')
    assert result['gain'] == 1.
    assert result['true_peak_publication']['published']['true_peak_dbfs'] == -1.1


def test_source_mutation_during_final_scan_still_rejects(tmp_path, renderer, monkeypatch):
    mock_raw(renderer, monkeypatch)
    plan = fixture_plan(tmp_path)
    def scan(path, duration):
        if path.name == 'mix.wav':
            with Path(plan['tracks'][0]['source_path']).open('ab') as stream:
                stream.write(b'changed')
        return measurement(1. if path.name == 'unscaled.wav' else -1.2)
    monkeypatch.setattr(renderer, 'loudness', scan)
    with pytest.raises(ValueError, match='source changed'):
        renderer.render_scheduled_plan(plan, tmp_path/'outputs')
    failed_folder(tmp_path)


def test_cancellation_during_post_scan_retains_failure_and_deletes_mix(tmp_path, renderer, monkeypatch):
    mock_raw(renderer, monkeypatch)
    def scan(path, duration):
        if path.name == 'mix.wav':
            raise KeyboardInterrupt('cancelled')
        return measurement(1.)
    monkeypatch.setattr(renderer, 'loudness', scan)
    with pytest.raises(KeyboardInterrupt):
        renderer.render_scheduled_plan(fixture_plan(tmp_path), tmp_path/'outputs')
    failed_folder(tmp_path)


@pytest.mark.skipif(os.environ.get('DJAI_STAGE_TRUE_PEAK_REAL') != '1',
                    reason='Real FFmpeg scan requires the parent-granted memory slot.')
def test_real_ebur128_detects_intersample_overshoot_and_audits_final(tmp_path, renderer, monkeypatch):
    from djai.quality import loudness as real_loudness
    plan = fixture_plan(tmp_path, unit=RATE)
    monkeypatch.setattr(renderer, 'probe', lambda path: {'duration_seconds': 4.})
    monkeypatch.setattr(renderer, 'loudness', real_loudness)
    # Quarter-rate sine with pi/4 phase: sampled peak .8, reconstructed peak >1.
    samples = .8*np.sqrt(2)*np.sin(np.arange(3*RATE)*np.pi/2+np.pi/4)
    raw = np.column_stack((samples, samples))
    def render(tracks, transitions, deck_paths, destination, target, fades):
        sf.write(destination, raw, RATE, subtype='DOUBLE')
        return float(np.max(np.abs(raw)))
    monkeypatch.setattr(renderer, '_render_unscaled', render)
    result = renderer.render_scheduled_plan(plan, tmp_path/'outputs')
    policy = result['true_peak_publication']
    assert result['unscaled_sample_peak'] == pytest.approx(.8, abs=1e-10)
    assert policy['raw']['true_peak_dbfs'] > 0.
    assert policy['published']['true_peak_dbfs'] <= -1.1
    assert result['gain'] < renderer.CEILING/.8
    assert result['gain_application_count'] == 1
    output, rate = sf.read(result['path'])
    np.testing.assert_array_equal(output, (raw*result['gain']).astype(np.float32).astype(np.float64))
    assert output.shape == (3*RATE, 2) and rate == RATE
