from pathlib import Path
import json
import numpy as np
import pytest
import soundfile as sf
from djai.cache import file_hash
from djai.set_render import render_set_plan


def fixture(tmp_path):
    tracks=[]
    for index in range(3):
        path=tmp_path/f'track-{index}.wav'
        t=np.arange(44100)/44100
        sf.write(path,np.column_stack((.1*np.sin(2*np.pi*(220+110*index)*t),
                                      .1*np.sin(2*np.pi*(330+110*index)*t))),44100,subtype='FLOAT')
        tracks.append({'path':str(path),'start_seconds':.1,'available_seconds':.8,'minimum_seconds':.4})
    return {'duration_seconds':1.6,'overlap_seconds':.2,'tracks':tracks}


def test_three_tracks_exact_timeline_sources_and_no_triple_overlap(tmp_path):
    manifest=fixture(tmp_path)
    originals=[file_hash(Path(t['path'])) for t in manifest['tracks']]
    result=render_set_plan(manifest,tmp_path/'outputs')
    assert result['status'] == 'complete'
    audio,rate=sf.read(result['path'])
    assert audio.shape == (70560,2) and rate == 44100
    assert np.isfinite(audio).all()
    allocation=result['allocation']
    assert len(result['tracks']) == 3 and len(result['render_passes']) == 2
    active=np.zeros(len(audio),int)
    for start,length in zip(allocation['start_frames'],allocation['passage_frames']):
        active[start:start+length] += 1
    assert active.max() == 2 and active.min() == 1
    assert np.count_nonzero(active == 2) == 2*allocation['overlap_frames']
    assert originals == [t['source_sha256'] for t in result['tracks']]
    assert originals == [file_hash(Path(t['path'])) for t in manifest['tracks']]
    folder=Path(result['output_directory'])
    assert not list(folder.glob('intermediates-*'))
    assert json.loads((folder/'status.json').read_text())['status'] == 'complete'


def test_infeasible_duration_retains_failure_record_only(tmp_path):
    manifest=fixture(tmp_path)
    manifest['duration_seconds']=10
    with pytest.raises(ValueError,match='Infeasible'):
        render_set_plan(manifest,tmp_path/'outputs')
    folders=list((tmp_path/'outputs').iterdir())
    assert len(folders) == 1
    assert not (folders[0]/'mix.wav').exists()
    assert json.loads((folders[0]/'status.json').read_text())['status'] == 'failed'


def test_mid_render_failure_cleans_intermediates(tmp_path,monkeypatch):
    import djai.set_render as module
    manifest=fixture(tmp_path)
    def fail(*args,**kwargs):
        raise RuntimeError('injected renderer failure')
    monkeypatch.setattr(module,'render_transition',fail)
    with pytest.raises(RuntimeError,match='injected'):
        render_set_plan(manifest,tmp_path/'outputs')
    folder=next((tmp_path/'outputs').iterdir())
    assert not (folder/'mix.wav').exists()
    assert not list(folder.glob('intermediates-*'))
    assert json.loads((folder/'status.json').read_text())['status'] == 'failed'
