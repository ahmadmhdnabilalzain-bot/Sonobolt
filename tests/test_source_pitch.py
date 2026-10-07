import json
from pathlib import Path
import numpy as np
import pytest
import soundfile as sf
from djai import source_pitch
from djai.cache import file_hash


def setup(tmp_path,monkeypatch):
    frames=2205
    source=tmp_path/'source.wav';sf.write(source,np.zeros((frames,2)),44100,subtype='FLOAT')
    stems=[]
    for i,name in enumerate(('drums','bass','other','vocals')):
        path=tmp_path/(name+'.wav');sf.write(path,np.full((frames,2),.01*(i+1)),44100,subtype='FLOAT')
        stems.append(dict(name=name,path=str(path),sha256=file_hash(path),frames=frames,channels=2,sample_rate_hz=44100,time_origin_seconds=0))
    record=dict(status='complete',source=str(source),source_sha256=file_hash(source),canonical_frames=frames,
        duration_seconds=frames/44100,model={'sha256':'a'*64},stems=stems)
    manifest=tmp_path/'separation.json';manifest.write_text(json.dumps(record))
    job=tmp_path/'job';job.mkdir()
    result=dict(status='complete',source_sha256=stems[1]['sha256'],duration_seconds=frames/44100,
        configuration={'profile':'low-bass'},implementation_fingerprint='b'*64,frames=[{'time_seconds':0.,'frequency_hz':55.}],
        resources={'elapsed_seconds':.01},result_path=str(job/'pitch.json'))
    calls=[]
    def worker(path,root,**kwargs):
        calls.append((path,root,kwargs));return result
    monkeypatch.setattr(source_pitch,'run_worker',worker)
    return manifest,record,result,calls


def test_original_and_derived_identity_and_controls(tmp_path,monkeypatch):
    path,record,pitch,calls=setup(tmp_path,monkeypatch)
    before={p:file_hash(p) for p in [path,Path(record['source']),*[Path(s['path']) for s in record['stems']]]}
    result=source_pitch.analyze_bass_pitch(path,tmp_path,timeout_seconds=20)
    assert result['source_sha256']==record['source_sha256']
    assert result['derived_pitch']['source_sha256']==record['stems'][1]['sha256']
    assert result['configuration']['stem_sha256']==record['stems'][1]['sha256']
    assert result['frames']==pitch['frames']
    assert calls[0][2]['parameters']=={'method':'pyin','profile':'low-bass'}
    assert 0<calls[0][2]['timeout_seconds']<=20
    assert all(file_hash(p)==h for p,h in before.items())
    assert Path(result['result_path']).name=='bass-pitch.json'


@pytest.mark.parametrize('target',['manifest','stem','source'])
def test_changed_evidence_rejected_before_worker(tmp_path,monkeypatch,target):
    path,record,_,calls=setup(tmp_path,monkeypatch)
    if target=='manifest':
        record['status']='failed';path.write_text(json.dumps(record))
    else:
        p=Path(record['source'] if target=='source' else record['stems'][1]['path'])
        with p.open('ab') as f:f.write(b'changed')
    with pytest.raises(ValueError):source_pitch.analyze_bass_pitch(path,tmp_path)
    assert not calls


@pytest.mark.parametrize('field,value',[('source_sha256','c'*64),('duration_seconds',1.)])
def test_worker_mismatch_rejected(tmp_path,monkeypatch,field,value):
    path,_,pitch,_=setup(tmp_path,monkeypatch);pitch[field]=value
    with pytest.raises(ValueError):source_pitch.analyze_bass_pitch(path,tmp_path)
    assert not (tmp_path/'job'/'bass-pitch.json').exists()


@pytest.mark.parametrize('target',['manifest','stem','source'])
def test_changes_during_worker_rejected(tmp_path,monkeypatch,target):
    path,record,pitch,_=setup(tmp_path,monkeypatch)
    def worker(*args,**kwargs):
        p=path if target=='manifest' else Path(record['source'] if target=='source' else record['stems'][1]['path'])
        with p.open('ab') as f:f.write(b' ')
        return pitch
    monkeypatch.setattr(source_pitch,'run_worker',worker)
    with pytest.raises(ValueError):source_pitch.analyze_bass_pitch(path,tmp_path)
    assert not (tmp_path/'job'/'bass-pitch.json').exists()


def test_timeout_before_worker(tmp_path,monkeypatch):
    path,_,_,calls=setup(tmp_path,monkeypatch)
    with pytest.raises(ValueError,match='deadline'):source_pitch.analyze_bass_pitch(path,tmp_path,timeout_seconds=.1)
    assert not calls


def test_worker_timeout_propagates_without_publication(tmp_path,monkeypatch):
    path,_,_,_=setup(tmp_path,monkeypatch)
    def worker(*args,**kwargs):raise TimeoutError('budget expired')
    monkeypatch.setattr(source_pitch,'run_worker',worker)
    with pytest.raises(TimeoutError):source_pitch.analyze_bass_pitch(path,tmp_path)
    assert not (tmp_path/'job'/'bass-pitch.json').exists()


@pytest.mark.parametrize('fault',['nan_duration','out_of_bounds','unordered','frequency'])
def test_malformed_worker_timeline_cannot_publish(tmp_path,monkeypatch,fault):
    path,_,pitch,_=setup(tmp_path,monkeypatch)
    if fault=='nan_duration':pitch['duration_seconds']=float('nan')
    elif fault=='out_of_bounds':pitch['frames'][0]['time_seconds']=1
    elif fault=='unordered':pitch['frames']*=2
    else:pitch['frames'][0]['frequency_hz']=700
    with pytest.raises(ValueError):source_pitch.analyze_bass_pitch(path,tmp_path)
    assert not (tmp_path/'job'/'bass-pitch.json').exists()
