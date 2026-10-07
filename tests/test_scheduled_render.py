"""Global schedule acceptance: real deck decoding and measured audio controls."""
from copy import deepcopy
import importlib
import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from djai.cache import file_hash

RATE = 44100


def schedule(tmp_path, *, amplitude=.15, tempos=(1., 1.1, .9)):
    tracks = []
    # 0.6/0.8/0.7-second output decks, overlapping for 0.2/0.3 seconds.
    lengths = [26460, 35280, 30870]
    starts = [0, 17640, 39690]
    for i, (tempo, length, start) in enumerate(zip(tempos, lengths, starts)):
        path = tmp_path / f'source-{i}.wav'
        t = np.arange(2*RATE)/RATE
        audio = np.column_stack((amplitude*np.sin(2*np.pi*(70+i*40)*t),
                                 amplitude*np.sin(2*np.pi*(1500+i*150)*t)))
        sf.write(path, audio, RATE, subtype='FLOAT')
        tracks.append({'track_id': f'track-{i}', 'source_path': str(path),
                       'source_sha256': file_hash(path), 'source_start_seconds': .05,
                       'tempo_multiplier': tempo, 'start_frame': start, 'frames': length})
    return {'plan_schema_version': 'scheduled-performance-plan-v1',
            'sample_rate_hz': RATE, 'target_frames': 70560,
            'tracks': tracks, 'transitions': [
                {'outgoing_track_id': 'track-0', 'incoming_track_id': 'track-1',
                 'start_frame': 17640, 'frames': 8820, 'technique': 'bass_exchange'},
                {'outgoing_track_id': 'track-1', 'incoming_track_id': 'track-2',
                 'start_frame': 39690, 'frames': 13230, 'technique': 'bass_exchange'}]}


def renderer():
    return importlib.import_module('djai.scheduled_render')


def test_three_decks_keep_variable_tempo_overlap_and_exact_timeline(tmp_path):
    plan = schedule(tmp_path)
    original = deepcopy(plan)
    result = renderer().render_scheduled_plan(plan, tmp_path/'outputs')
    audio, rate = sf.read(result['path'])
    assert result['status'] == 'complete'
    assert audio.shape == (70560, 2) and rate == RATE
    assert np.isfinite(audio).all()
    assert [t['preparation']['tempo_multiplier'] for t in result['tracks']] == [1., 1.1, .9]
    assert [t['preparation']['frames'] for t in result['tracks']] == [26460, 35280, 30870]
    assert result['transitions'] == plan['transitions']
    active = np.zeros(70560, dtype=int)
    for track in plan['tracks']:
        active[track['start_frame']:track['start_frame']+track['frames']] += 1
    assert active.min() == 1 and active.max() == 2
    assert np.count_nonzero(active == 2) == 8820+13230
    assert plan == original
    assert [file_hash(Path(t['source_path'])) for t in plan['tracks']] == [t['source_sha256'] for t in plan['tracks']]
    assert json.loads((Path(result['output_directory'])/'status.json').read_text())['status'] == 'complete'
    assert not list(Path(result['output_directory']).glob('intermediates-*'))


def test_global_single_gain_preserves_earlier_solo_region(tmp_path):
    plan = schedule(tmp_path, amplitude=3., tempos=(1., 1., 1.))
    result = renderer().render_scheduled_plan(plan, tmp_path/'outputs')
    audio, _ = sf.read(result['path'])
    assert 0 < result['gain'] < 1
    assert np.max(np.abs(audio)) <= 10**(-1/20)+1e-7
    original, _ = sf.read(plan['tracks'][0]['source_path'])
    cue = round(.05*RATE)
    np.testing.assert_allclose(audio[:12000], original[cue:cue+12000]*result['gain'], atol=2e-7)
    assert result['gain_application_count'] == 1


def test_filter_state_is_independent_of_processing_block_size(tmp_path, monkeypatch):
    plan = schedule(tmp_path, tempos=(1., 1., 1.))
    module = renderer()
    first = module.render_scheduled_plan(plan, tmp_path/'out-first')
    monkeypatch.setattr(module, 'BLOCK', 137)
    second = module.render_scheduled_plan(plan, tmp_path/'out-second')
    np.testing.assert_array_equal(sf.read(first['path'])[0], sf.read(second['path'])[0])


def test_outgoing_bass_persists_while_high_band_fades(tmp_path):
    plan = schedule(tmp_path, tempos=(1., 1., 1.))
    # Independent outgoing bands and silent incoming decks make EQ measurable.
    t = np.arange(3*RATE)/RATE
    first = Path(plan['tracks'][0]['source_path'])
    sf.write(first, np.column_stack((.2*np.sin(2*np.pi*40*t), .2*np.sin(2*np.pi*2500*t))), RATE, subtype='FLOAT')
    for track in plan['tracks'][1:]:
        sf.write(track['source_path'], np.zeros((3*RATE, 2)), RATE, subtype='FLOAT')
    # First overlap is 1.5 seconds, long enough for stable band measurements.
    plan['target_frames'] = 3*RATE
    for track, start, length in zip(plan['tracks'], [0, RATE//2, 2*RATE], [2*RATE, 2*RATE, RATE]):
        track.update(start_frame=start, frames=length, source_start_seconds=0., source_sha256=file_hash(Path(track['source_path'])))
    plan['transitions'][0].update(start_frame=RATE//2, frames=3*RATE//2)
    plan['transitions'][1].update(start_frame=2*RATE, frames=RATE//2)
    result = renderer().render_scheduled_plan(plan, tmp_path/'outputs')
    audio, _ = sf.read(result['path'])
    early = np.sqrt(np.mean(audio[34000:37000]**2, axis=0))
    late = np.sqrt(np.mean(audio[74500:77500]**2, axis=0))
    assert early[0] > early[1]*1.15
    assert late[0] < late[1]*.45


@pytest.mark.parametrize('corrupt', ['gap', 'triple', 'tail', 'tempo', 'technique', 'transition', 'boolean', 'source'])
def test_invalid_schedule_never_publishes_audio(tmp_path, corrupt):
    plan = schedule(tmp_path)
    if corrupt == 'gap': plan['tracks'][1]['start_frame'] = 27000
    if corrupt == 'triple': plan['tracks'][2]['start_frame'] = 18000
    if corrupt == 'tail': plan['target_frames'] += 1
    if corrupt == 'tempo': plan['tracks'][2]['tempo_multiplier'] = 1.5
    if corrupt == 'technique': plan['transitions'][0]['technique'] = 'unimplemented_scratch'
    if corrupt == 'transition': plan['transitions'][0]['frames'] += 1
    if corrupt == 'boolean': plan['tracks'][0]['frames'] = True
    if corrupt == 'source': plan['tracks'][0]['source_sha256'] = '0'*64
    with pytest.raises(ValueError):
        renderer().render_scheduled_plan(plan, tmp_path/'outputs')
    folder = next((tmp_path/'outputs').iterdir())
    assert not (folder/'mix.wav').exists()
    assert json.loads((folder/'status.json').read_text())['status'] == 'failed'


def test_source_mutation_after_preparation_fails_without_final_audio(tmp_path, monkeypatch):
    plan = schedule(tmp_path)
    module = renderer()
    original = module.prepare_deck
    def prepare(*args, **kwargs):
        result = original(*args, **kwargs)
        if Path(args[0]).name == 'source-2.wav':
            sf.write(plan['tracks'][0]['source_path'], np.zeros((RATE, 2)), RATE, subtype='FLOAT')
        return result
    monkeypatch.setattr(module, 'prepare_deck', prepare)
    with pytest.raises(ValueError, match='changed'):
        module.render_scheduled_plan(plan, tmp_path/'outputs')
    folder = next((tmp_path/'outputs').iterdir())
    assert not (folder/'mix.wav').exists()
    assert not list(folder.glob('intermediates-*'))


def test_cancelled_preparation_records_failure_and_cleans_scratch(tmp_path, monkeypatch):
    plan = schedule(tmp_path)
    module = renderer()
    def cancelled(*args, **kwargs): raise KeyboardInterrupt('test cancellation')
    monkeypatch.setattr(module, 'prepare_deck', cancelled)
    with pytest.raises(KeyboardInterrupt):
        module.render_scheduled_plan(plan, tmp_path/'outputs')
    folder = next((tmp_path/'outputs').iterdir())
    assert json.loads((folder/'status.json').read_text())['status'] == 'failed'
    assert not (folder/'mix.wav').exists()
    assert not list(folder.glob('intermediates-*'))


def test_master_edge_fades_are_explicit_and_do_not_change_internal_overlap(tmp_path):
    plan = schedule(tmp_path, tempos=(1., 1., 1.))
    plan.update(master_fade_in_frames=4410, master_fade_out_frames=4410)
    result = renderer().render_scheduled_plan(plan, tmp_path/'outputs')
    audio, _ = sf.read(result['path'])
    assert result['master_edge_controls'] == {'fade_in_frames': 4410, 'fade_out_frames': 4410,
                                              'shape': 'endpoint-inclusive linear amplitude'}
    assert np.max(np.abs(audio[0])) == 0 and np.max(np.abs(audio[-1])) == 0
    source, _ = sf.read(plan['tracks'][0]['source_path'])
    cue = round(.05*RATE)
    # Independent requirement: halfway through fade, half amplitude.
    np.testing.assert_allclose(audio[2205], source[cue+2205]*(2205/4409)*result['gain'], atol=1e-7)
    np.testing.assert_allclose(audio[6000:10000], source[cue+6000:cue+10000]*result['gain'], atol=1e-7)


@pytest.mark.parametrize('field,value', [('master_fade_in_frames', True),
                                        ('master_fade_out_frames', 1),
                                        ('master_fade_out_frames', 22051)])
def test_invalid_master_fade_contract_is_rejected(tmp_path, field, value):
    plan = schedule(tmp_path)
    plan[field] = value
    with pytest.raises(ValueError):
        renderer().render_scheduled_plan(plan, tmp_path/'outputs')


@pytest.mark.parametrize('field,value', [('source_duration_seconds', .7),
                                        ('source_end_seconds', .75)])
def test_redundant_source_controls_cannot_contradict_frame_transform(tmp_path, field, value):
    plan = schedule(tmp_path)
    plan['tracks'][0][field] = value
    with pytest.raises(ValueError, match='source'):
        renderer().render_scheduled_plan(plan, tmp_path/'outputs')
