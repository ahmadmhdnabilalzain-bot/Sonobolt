"""Tiny staged control-contract and actual signal-execution checks."""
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


def load(name, filename, monkeypatch):
    spec = importlib.util.spec_from_file_location('djai.'+name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, 'djai.'+name, module)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def renderer(monkeypatch):
    load('technique_effects_staged', 'effects.py', monkeypatch)
    # The RED can load the unchanged renderer before the controls module exists.
    controls = Path(__file__).with_name('technique_controls.py')
    if controls.exists():
        load('technique_controls_staged', controls.name, monkeypatch)
    module = load('technique_renderer_staged', 'scheduled_render.py', monkeypatch)
    monkeypatch.setattr(module, 'probe', lambda path: {'duration_seconds': 2048/RATE})
    monkeypatch.setattr(module, 'fingerprint', lambda config: module._digest(config))
    monkeypatch.setattr(module, 'loudness', lambda path, duration: {
        'true_peak_dbfs': -1.2, 'status': 'unavailable', 'integrated_lufs': None,
        'method': 'Mocked scanner; signal tests do not establish measured true peak.', 'resolution': 'mock'})
    def prepare(path, destination, *, duration_seconds, tempo, start_seconds):
        count = round(duration_seconds/tempo*RATE)
        data = sf.read(path, dtype='float64')[0]
        sf.write(destination, data[round(start_seconds*RATE):round(start_seconds*RATE)+count], RATE, subtype='FLOAT')
        return {'source_sha256': file_hash(path), 'frames': count, 'tempo_multiplier': tempo}
    monkeypatch.setattr(module, 'prepare_deck', prepare)
    return module


def plan(tmp_path, unit=512):
    tracks = []
    for index, start in enumerate((0, unit)):
        path = tmp_path/f'source-{index}.wav'
        sf.write(path, np.zeros((4*unit, 2)), RATE, subtype='FLOAT')
        tracks.append({'track_id': f't{index}', 'source_path': str(path), 'source_sha256': file_hash(path),
            'source_start_seconds': 0., 'tempo_multiplier': 1., 'start_frame': start, 'frames': 2*unit})
    return {'plan_schema_version': 'scheduled-performance-plan-v2', 'sample_rate_hz': RATE,
        'target_frames': 3*unit, 'tracks': tracks, 'transitions': [
            {'outgoing_track_id': 't0', 'incoming_track_id': 't1', 'start_frame': unit,
             'frames': unit, 'technique': 'bass_exchange'}], 'effect_automation': []}


def write_source(value, index, audio):
    track = value['tracks'][index]
    sf.write(track['source_path'], audio, RATE, subtype='FLOAT')
    track['source_sha256'] = file_hash(Path(track['source_path']))


def echo(value):
    return {'kind': 'echo', 'transition_index': 0, 'track_id': 't0',
        'source_sha256': value['tracks'][0]['source_sha256'], 'prepared_start_frame': 900,
        'source_frames': 16, 'start_frame': 900, 'delay_frames': 128,
        'decays': [.5, .25], 'wet_gain': .5, 'output_end_frame': 1172}


def scratch(value):
    return {'kind': 'scratch', 'transition_index': 0, 'track_id': 't0',
        'source_sha256': value['tracks'][0]['source_sha256'], 'prepared_start_frame': 128,
        'source_frames': 128, 'start_frame': 512, 'frames': 64, 'wet_gain': .5,
        'half_width': 32, 'output_end_frame': 576,
        'position_knots': [{'frame': 0, 'value': 60.}, {'frame': 31, 'value': 29.},
                           {'frame': 63, 'value': 61.}],
        'gain_knots': [{'frame': 0, 'value': 0.}, {'frame': 8, 'value': 1.},
                       {'frame': 55, 'value': 1.}, {'frame': 63, 'value': 0.}],
        'dry_gain_knots': [{'frame': 0, 'value': 1.}, {'frame': 8, 'value': .5},
                           {'frame': 55, 'value': .5}, {'frame': 63, 'value': 1.}]}


def output(renderer, value, root):
    result = renderer.render_scheduled_plan(value, root)
    data, rate = sf.read(result['path'], dtype='float64')
    assert data.shape == (value['target_frames'], 2) and rate == RATE
    assert result['gain_application_count'] == 1
    return result, data


def test_v1_bass_exchange_is_unchanged(renderer, tmp_path):
    value = plan(tmp_path)
    value['plan_schema_version'] = 'scheduled-performance-plan-v1'
    del value['effect_automation']
    result, data = output(renderer, value, tmp_path/'outputs')
    assert not np.any(data)
    assert result['status'] == 'complete'


def test_cut_exchange_uses_declared_short_complementary_ramp(renderer, tmp_path):
    value = plan(tmp_path)
    write_source(value, 0, np.tile([.2, .1], (2048, 1)))
    write_source(value, 1, np.tile([-.1, .3], (2048, 1)))
    value['transitions'][0].update(technique='cut_exchange', cut_start_frame=700, cut_frames=8)
    result, data = output(renderer, value, tmp_path/'outputs')
    np.testing.assert_allclose(data[690:700], [[.2, .1]]*10, atol=2e-8)
    np.testing.assert_allclose(data[707:717], [[-.1, .3]]*10, atol=2e-8)
    expected = np.array([.2, .1])[None, :]*(1-np.arange(8)[:, None]/7)+np.array([-.1, .3])[None, :]*np.arange(8)[:, None]/7
    np.testing.assert_allclose(data[700:708], expected, atol=2e-8)
    assert result['transitions'][0]['cut_frames'] == 8


def test_echo_full_wet_tail_survives_after_outgoing_deck_end(renderer, tmp_path):
    value = plan(tmp_path)
    source = np.zeros((2048, 2)); source[900] = [.2, -.1]
    write_source(value, 0, source)
    base = deepcopy(value)
    _, dry = output(renderer, base, tmp_path/'dry')
    value['effect_automation'] = [echo(value)]
    result, wet = output(renderer, value, tmp_path/'wet')
    difference = wet-dry
    np.testing.assert_allclose(difference[1028], [.05, -.025], atol=2e-8)
    np.testing.assert_allclose(difference[1156], [.025, -.0125], atol=2e-8)
    assert np.count_nonzero(np.abs(difference) > 2e-8) == 4
    execution = result['effect_automation'][0]
    assert execution['output_end_frame'] == 1172
    assert execution['source_start_seconds'] == pytest.approx(900/RATE)
    assert execution['source_end_seconds'] == pytest.approx(916/RATE)


def test_scratch_output_matches_finite_backward_forward_and_fader_controls(renderer, tmp_path):
    value = plan(tmp_path)
    index = np.arange(2048)
    source = np.column_stack((.1*np.sin(index*.13), .07*np.cos(index*.23)))
    write_source(value, 0, source)
    _, dry = output(renderer, value, tmp_path/'dry')
    control = scratch(value)
    value['effect_automation'] = [control]
    result, mixed = output(renderer, value, tmp_path/'scratch')
    frames = np.arange(64)
    positions = np.interp(frames, [0, 31, 63], [60, 29, 61])
    gains = np.interp(frames, [0, 8, 55, 63], [0, 1, 1, 0])
    effects = sys.modules['djai.technique_effects_staged']
    stored = sf.read(value['tracks'][0]['source_path'], dtype='float64')[0][128:256]
    expected = effects.sample_bandlimited_cue_trajectory(stored, positions, gains)*.5
    dry_gain = np.interp(frames, [0, 8, 55, 63], [1, .5, .5, 1])
    np.testing.assert_allclose(mixed[512:576], dry[512:576]*dry_gain[:, None]+expected, atol=2e-8)
    np.testing.assert_allclose(mixed[:512], dry[:512], atol=2e-8)
    np.testing.assert_allclose(mixed[576:], dry[576:], atol=2e-8)
    assert result['effect_automation'][0]['original_source_position_knots'][1]['source_seconds'] == pytest.approx((128+29)/RATE)


def test_effect_signal_is_independent_of_global_processing_block(renderer, tmp_path, monkeypatch):
    value = plan(tmp_path)
    source = np.zeros((2048, 2)); source[900] = [.2, -.1]
    write_source(value, 0, source)
    value['effect_automation'] = [echo(value)]
    _, first = output(renderer, value, tmp_path/'first')
    monkeypatch.setattr(renderer, 'BLOCK', 37)
    _, second = output(renderer, value, tmp_path/'second')
    np.testing.assert_array_equal(first, second)


@pytest.mark.parametrize('corruption', ['identity', 'source_bounds', 'tail', 'duration', 'knots', 'speed', 'gain', 'dry_blend', 'unknown', 'duplicate', 'cut', 'v1_controls'])
def test_invalid_automation_never_publishes(renderer, tmp_path, corruption):
    value = plan(tmp_path)
    control = scratch(value)
    value['effect_automation'] = [control]
    if corruption == 'identity': control['source_sha256'] = '0'*64
    if corruption == 'source_bounds': control['prepared_start_frame'] = 1000
    if corruption == 'tail': control['output_end_frame'] = 1537
    if corruption == 'duration': control['frames'] = True
    if corruption == 'knots': control['position_knots'][0]['frame'] = 1
    if corruption == 'speed': control['position_knots'][1].update(frame=1, value=0.)
    if corruption == 'gain': control['gain_knots'][1]['value'] = 1.1
    if corruption == 'dry_blend': control['dry_gain_knots'][1]['value'] = 1.
    if corruption == 'unknown': control['mystery_control'] = 1
    if corruption == 'duplicate': value['effect_automation'].append(deepcopy(control))
    if corruption == 'cut': value['transitions'][0].update(technique='cut_exchange', cut_start_frame=1023, cut_frames=8)
    if corruption == 'v1_controls': value['plan_schema_version'] = 'scheduled-performance-plan-v1'
    with pytest.raises(ValueError):
        renderer.render_scheduled_plan(value, tmp_path/'outputs')
    folder, = (tmp_path/'outputs').glob('scheduled-set-*')
    assert not (folder/'mix.wav').exists()
    assert json.loads((folder/'status.json').read_text())['status'] == 'failed'
    assert not list(folder.glob('intermediates-*'))


def test_effect_headroom_gain_is_applied_once_to_earlier_solo_region(renderer, tmp_path):
    value = plan(tmp_path)
    source = np.zeros((2048, 2)); source[10] = [.4, -.2]; source[900] = [8., -4.]
    write_source(value, 0, source)
    value['effect_automation'] = [echo(value)]
    result, rendered = output(renderer, value, tmp_path/'outputs')
    assert 0 < result['gain'] < 1
    np.testing.assert_allclose(rendered[10], [.4*result['gain'], -.2*result['gain']], atol=2e-8)
    np.testing.assert_allclose(rendered[1028], [2*result['gain'], -result['gain']], atol=2e-8)
    assert result['gain_application_count'] == 1


def test_effect_sidecar_mutation_rejects_and_cleans_before_publication(renderer, tmp_path, monkeypatch):
    value = plan(tmp_path)
    value['effect_automation'] = [echo(value)]
    original = renderer._render_unscaled
    def changed(*args, **kwargs):
        peak = original(*args, **kwargs)
        with kwargs['sidecars'][0]['path'].open('ab') as handle:
            handle.write(b'changed')
        return peak
    monkeypatch.setattr(renderer, '_render_unscaled', changed)
    with pytest.raises(ValueError, match='Effect return changed'):
        renderer.render_scheduled_plan(value, tmp_path/'outputs')
    folder, = (tmp_path/'outputs').glob('scheduled-set-*')
    assert not (folder/'mix.wav').exists() and not list(folder.glob('intermediates-*'))
    assert json.loads((folder/'status.json').read_text())['status'] == 'failed'


def test_scratch_knots_retain_original_source_transform_at_nonunity_tempo(renderer, tmp_path):
    value = plan(tmp_path)
    value['tracks'][0].update(tempo_multiplier=1.1, source_start_seconds=.005)
    value['effect_automation'] = [scratch(value)]
    controls = sys.modules['djai.technique_controls_staged']
    _, normalized = controls.validate_controls(value, value['tracks'], value['target_frames'])
    control = normalized[0]
    assert control['source_start_seconds'] == pytest.approx(.005+128/RATE*1.1)
    assert control['source_end_seconds'] == pytest.approx(.005+256/RATE*1.1)
    assert control['original_source_position_knots'][1]['source_seconds'] == pytest.approx(.005+157/RATE*1.1)


@pytest.mark.parametrize('changed', ['output', 'source', 'implementation'])
def test_provenance_work_cannot_leave_complete_with_stale_identities(renderer, tmp_path, monkeypatch, changed):
    value = plan(tmp_path)
    def fingerprint(config):
        if changed == 'implementation':
            monkeypatch.setattr(renderer, 'implementation_sha256', lambda: '0'*64)
        else:
            target = (next((tmp_path/'outputs').glob('scheduled-set-*/mix.wav')) if changed == 'output'
                      else Path(value['tracks'][0]['source_path']))
            with target.open('ab') as handle:
                handle.write(b'changed')
        return renderer._digest(config)
    monkeypatch.setattr(renderer, 'fingerprint', fingerprint)
    with pytest.raises(ValueError, match='changed'):
        renderer.render_scheduled_plan(value, tmp_path/'outputs')
    folder, = (tmp_path/'outputs').glob('scheduled-set-*')
    assert not (folder/'mix.wav').exists()
    assert json.loads((folder/'status.json').read_text())['status'] == 'failed'


def test_scanned_raw_identity_is_rechecked_after_publication_read(renderer, tmp_path, monkeypatch):
    value = plan(tmp_path)
    original_open = renderer.os.open
    def changed(path, flags, mode=0o777, **kwargs):
        descriptor = original_open(path, flags, mode, **kwargs)
        if Path(path).name == 'mix.wav':
            raw = next(Path(path).parent.glob('intermediates-*/unscaled.wav'))
            with raw.open('ab') as handle:
                handle.write(b'changed')
        return descriptor
    monkeypatch.setattr(renderer.os, 'open', changed)
    with pytest.raises(ValueError, match='unscaled audio changed'):
        renderer.render_scheduled_plan(value, tmp_path/'outputs')
    folder, = (tmp_path/'outputs').glob('scheduled-set-*')
    assert not (folder/'mix.wav').exists()
    assert json.loads((folder/'status.json').read_text())['status'] == 'failed'


def use_real_local_audio(renderer, monkeypatch):
    from djai.audio import probe
    from djai.deck import prepare_deck
    from djai.quality import loudness
    monkeypatch.setattr(renderer, 'probe', probe)
    monkeypatch.setattr(renderer, 'prepare_deck', prepare_deck)
    monkeypatch.setattr(renderer, 'loudness', loudness)


@pytest.mark.skipif(os.environ.get('DJAI_STAGE_TECHNIQUES_REAL') != '1',
                    reason='Actual FFmpeg/EBU execution requires the parent-granted guarded slot.')
def test_real_ffmpeg_echo_retains_measured_tail_and_source_identity(renderer, tmp_path, monkeypatch):
    use_real_local_audio(renderer, monkeypatch)
    value = plan(tmp_path, unit=RATE//2)
    cue = value['tracks'][0]['frames']-124
    source = np.zeros((2*RATE, 2)); source[cue] = [.2, -.1]
    write_source(value, 0, source)
    control = echo(value)
    control.update(prepared_start_frame=cue, start_frame=cue, output_end_frame=cue+272)
    value['effect_automation'] = [control]
    result, data = output(renderer, value, tmp_path/'outputs')
    np.testing.assert_allclose(data[cue+128], [.05, -.025], atol=2e-8)
    np.testing.assert_allclose(data[cue+256], [.025, -.0125], atol=2e-8)
    assert cue+128 > value['tracks'][0]['frames']
    assert result['gain'] == 1.
    assert result['true_peak_publication']['published']['true_peak_dbfs'] <= -1.1
    assert all(file_hash(Path(t['source_path'])) == t['source_sha256'] for t in value['tracks'])
    assert all(t['preparation']['method'].startswith('FFmpeg') for t in result['tracks'])


@pytest.mark.skipif(os.environ.get('DJAI_STAGE_TECHNIQUES_REAL') != '1',
                    reason='Actual FFmpeg/EBU execution requires the parent-granted guarded slot.')
def test_real_ffmpeg_cut_ramp_executes_declared_stereo_exchange(renderer, tmp_path, monkeypatch):
    use_real_local_audio(renderer, monkeypatch)
    value = plan(tmp_path, unit=RATE//2)
    write_source(value, 0, np.tile([.2, .1], (2*RATE, 1)))
    write_source(value, 1, np.tile([-.1, .3], (2*RATE, 1)))
    cut = value['transitions'][0]['start_frame']+188
    value['transitions'][0].update(technique='cut_exchange', cut_start_frame=cut, cut_frames=8)
    result, data = output(renderer, value, tmp_path/'outputs')
    expected = np.array([.2, .1])[None, :]*(1-np.arange(8)[:, None]/7)+np.array([-.1, .3])[None, :]*np.arange(8)[:, None]/7
    np.testing.assert_allclose(data[cut:cut+8], expected, atol=2e-8)
    assert result['gain'] == 1.
    assert result['true_peak_publication']['published']['true_peak_dbfs'] <= -1.1


@pytest.mark.skipif(os.environ.get('DJAI_STAGE_TECHNIQUES_REAL') != '1',
                    reason='Actual FFmpeg/EBU execution requires the parent-granted guarded slot.')
def test_real_ffmpeg_scratch_is_ducked_and_bound_to_prepared_source_controls(renderer, tmp_path, monkeypatch):
    use_real_local_audio(renderer, monkeypatch)
    value = plan(tmp_path, unit=RATE//2)
    index = np.arange(2*RATE)
    write_source(value, 0, np.column_stack((.1*np.sin(index*.13), .07*np.cos(index*.23))))
    _, dry = output(renderer, value, tmp_path/'dry')
    control = scratch(value)
    start = value['transitions'][0]['start_frame']
    control.update(start_frame=start, output_end_frame=start+64)
    value['effect_automation'] = [control]
    result, mixed = output(renderer, value, tmp_path/'scratch')
    frames = np.arange(64)
    positions = np.interp(frames, [0, 31, 63], [60, 29, 61])
    gains = np.interp(frames, [0, 8, 55, 63], [0, 1, 1, 0])
    dry_gain = 1-.5*gains
    stored = sf.read(value['tracks'][0]['source_path'], dtype='float64')[0][128:256]
    expected = sys.modules['djai.technique_effects_staged'].sample_bandlimited_cue_trajectory(stored, positions, gains)*.5
    np.testing.assert_allclose(mixed[start:start+64], dry[start:start+64]*dry_gain[:, None]+expected, atol=2e-8)
    assert result['gain'] == 1.
    assert result['true_peak_publication']['published']['true_peak_dbfs'] <= -1.1
