import json
from pathlib import Path
import numpy as np
import pytest
import soundfile as sf
from djai import source_activity as activity
from djai.cache import file_hash


def fixture(tmp_path, frames=11028, silent=False):
    source=tmp_path/'original.wav'
    sf.write(source,np.zeros((frames,2)),44100,subtype='FLOAT')
    stems=[]
    for i,name in enumerate(activity.NAMES):
        path=tmp_path/(name+'.wav')
        x=np.ones((frames,2))*(0 if silent else .1*(i+1))
        x[:,1]*=-1
        sf.write(path,x,44100,subtype='FLOAT')
        stems.append(dict(name=name,path=str(path),sha256=file_hash(path),frames=frames,
                          channels=2,sample_rate_hz=44100,time_origin_seconds=0))
    record=dict(status='complete',source=str(source),source_sha256=file_hash(source),
        canonical_frames=frames,duration_seconds=frames/44100,model={'sha256':'a'*64},stems=stems)
    manifest=tmp_path/'separation.json'
    manifest.write_text(json.dumps(record))
    return manifest,record


def test_stereo_energy_uneven_tail_and_bounded_reads(tmp_path,monkeypatch):
    path,_=fixture(tmp_path)
    original=sf.SoundFile.read
    counts=[]
    def bounded(self,frames=-1,*args,**kwargs):
        counts.append(frames)
        assert 0<frames<=11025
        return original(self,frames,*args,**kwargs)
    monkeypatch.setattr(sf.SoundFile,'read',bounded)
    result=activity.analyze_source_activity(path)
    assert [w['frames'] for w in result['windows']]==[11025,3]
    assert result['windows'][-1]['end_seconds']==11028/44100
    for window in result['windows']:
        values=window['stems']
        assert values['drums']['rms']==pytest.approx(.1)
        assert values['drums']['sum_stem_energy_fraction']==pytest.approx(1/30)
        assert sum(v['sum_stem_energy_fraction'] for v in values.values())==pytest.approx(1)
    assert counts and max(counts)==11025


def test_silence_null_fractions(tmp_path):
    path,_=fixture(tmp_path,silent=True)
    result=activity.analyze_source_activity(path)
    assert all(v['rms']==0 and v['rms_dbfs'] is None and v['sum_stem_energy_fraction'] is None
               for w in result['windows'] for v in w['stems'].values())


@pytest.mark.parametrize('change',['duplicate','origin','frames','rate','duration','status','hash'])
def test_invalid_provenance_rejected(tmp_path,change):
    path,record=fixture(tmp_path)
    if change=='duplicate': record['stems'][1]['name']='drums'
    elif change=='origin': record['stems'][0]['time_origin_seconds']=.1
    elif change=='frames': record['stems'][0]['frames']-=1
    elif change=='rate': record['stems'][0]['sample_rate_hz']=48000
    elif change=='duration': record['duration_seconds']+=1
    elif change=='status': record['status']='failed'
    else: record['stems'][0]['sha256']='b'*64
    path.write_text(json.dumps(record))
    with pytest.raises(ValueError): activity.analyze_source_activity(path)


def test_nonfinite_and_actual_misalignment(tmp_path):
    path,record=fixture(tmp_path)
    stem=record['stems'][0]
    sf.write(stem['path'],np.full((11028,2),np.nan),44100,subtype='FLOAT')
    stem['sha256']=file_hash(Path(stem['path']));path.write_text(json.dumps(record))
    with pytest.raises(ValueError,match='nonfinite'): activity.analyze_source_activity(path)
    sf.write(stem['path'],np.zeros((11028,1)),44100,subtype='FLOAT')
    stem['sha256']=file_hash(Path(stem['path']));path.write_text(json.dumps(record))
    with pytest.raises(ValueError,match='Misaligned'): activity.analyze_source_activity(path)


def test_mutation_during_read_rejected(tmp_path,monkeypatch):
    path,record=fixture(tmp_path)
    original=sf.SoundFile.read
    changed=False
    def mutate(self,*args,**kwargs):
        nonlocal changed
        result=original(self,*args,**kwargs)
        if not changed:
            changed=True
            path.write_text(path.read_text()+' ')
        return result
    monkeypatch.setattr(sf.SoundFile,'read',mutate)
    with pytest.raises(ValueError,match='changed during'): activity.analyze_source_activity(path)
