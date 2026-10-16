"""Contract controls; synthetic execution is not real-song key accuracy."""
import importlib.util
import json
import os
from pathlib import Path
import struct
import subprocess
from types import SimpleNamespace
import pytest

s=importlib.util.spec_from_file_location('key_analysis_controls',Path(__file__).with_name('key_analysis.py'))
C=importlib.util.module_from_spec(s);s.loader.exec_module(C)

def test_all_key_enum_labels_unknown_and_invalid_outputs():
    expected=['A major','A minor','Bb major','Bb minor','B major','B minor','C major','C minor',
        'Db major','Db minor','D major','D minor','Eb major','Eb minor','E major','E minor',
        'F major','F minor','Gb major','Gb minor','G major','G minor','Ab major','Ab minor','SILENCE']
    assert list(C.LABELS)==expected
    for code,label in enumerate(expected):
        row={'enum':code,'label':label,'frames':44100,'sample_rate_hz':44100,'channels':2,
             'algorithm':'libKeyFinder','version':'2.2.8','commit':C.COMMIT}
        result=C.key_result(row,44100)
        assert result['status']==('unknown' if code==24 else 'estimated')
        assert result['key']==(None if code==24 else label) and result['confidence'] is None
        for field,value in [('enum',True),('label','wrong key'),('frames',44099),('commit','f'*40)]:
            bad=dict(row);bad[field]=value
            with pytest.raises(ValueError):C.key_result(bad,44100)

def test_full_original_decode_provenance_and_mutation_refusal(tmp_path,monkeypatch):
    for key in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY'):monkeypatch.delenv(key,raising=False)
    original=tmp_path/'original.mp3';original.write_bytes(b'original synthetic bytes')
    binary=tmp_path/'compiled-keyfinder';binary.write_bytes(b'compiled fixture')
    ffmpeg=tmp_path/'ffmpeg';ffmpeg.write_bytes(b'ffmpeg fixture')
    module_file=tmp_path/'audio.py';module_file.write_bytes(b'canonical audio fixture')
    def timeline(path,**kwargs):
        assert kwargs=={'expected_sha256':C.identity(original)['sha256']}
        return {'source_sha256':kwargs['expected_sha256'],'source_timeline':{'method':'native_decoded_frame_count',
            'frames':48000,'sample_rate_hz':48000,'channels':2,'duration_seconds':1.}}
    monkeypatch.setattr(C,'audio',lambda:SimpleNamespace(__file__=str(module_file),native_decoded_timeline=timeline,executable=lambda name:str(ffmpeg)))
    state={'mutate':False,'calls':[]}
    def run(command,**kwargs):
        state['calls'].append(command);assert 0<kwargs['timeout']<=600
        if command[0]==str(ffmpeg):
            assert '-t' not in command and '-af' not in command and command[command.index('-ar')+1]=='44100'
            Path(command[-1]).write_bytes(struct.pack('<ff',.1,-.1)*44100)
            return SimpleNamespace(returncode=0,stdout=b'',stderr=b'')
        assert command[0]==str(binary) and command[-3:]==['44100','2','44100']
        if state['mutate']:original.write_bytes(b'changed during estimator')
        row={'enum':16,'label':'F major','frames':44100,'sample_rate_hz':44100,'channels':2,
             'algorithm':'libKeyFinder','version':'2.2.8','commit':C.COMMIT}
        return SimpleNamespace(returncode=0,stdout=json.dumps(row).encode(),stderr=b'')
    monkeypatch.setattr(C.subprocess,'run',run)
    result=C.analyze(original,binary,tmp_path/'good')
    assert result['source_sha256']==C.identity(original)['sha256'] and result['original_native_timeline']['frames']==48000
    assert result['decoded_PCM']['frames']==44100 and result['key_estimate']['key']=='F major'
    assert result['musical_acceptance'] is result['renderer_activation'] is False and result['owned_PCM_removed'] is True
    assert not (tmp_path/'good/key-input.f32le').exists()
    state['mutate']=True
    with pytest.raises(ValueError):C.analyze(original,binary,tmp_path/'changed')
    assert not (tmp_path/'changed/KEY-ANALYSIS.json').exists() and not (tmp_path/'changed/key-input.f32le').exists()
    state['mutate']=False
    def bad_frames(command,**kwargs):
        if command[0]==str(ffmpeg):Path(command[-1]).write_bytes(b'bad');return SimpleNamespace(returncode=0,stdout=b'',stderr=b'')
        pytest.fail('Malformed PCM must refuse before invoking the key binary')
    monkeypatch.setattr(C.subprocess,'run',bad_frames)
    with pytest.raises(ValueError):C.analyze(original,binary,tmp_path/'bad-frames')

def test_compiled_adapter_rejects_bad_geometry_nonfinite_and_extra_EOF_and_maps_silence(tmp_path):
    # Cloud workflow must compile the pinned adapter and set this path; no skip.
    binary=Path(os.environ['DJAI_KEYFINDER_BINARY']);assert binary.is_file()
    pcm=tmp_path/'silence.f32le';pcm.write_bytes(b'\0'*(44100*2*4))
    def call(rate='44100',channels='2',frames='44100'):
        return subprocess.run([str(binary),str(pcm),rate,channels,frames],capture_output=True,timeout=60)
    good=call();assert good.returncode==0
    result=C.key_result(json.loads(good.stdout),44100);assert result['status']=='unknown' and result['key'] is None
    for rate,channels,frames in [('44100','2','44099'),('0','2','44100'),('44100','0','44100'),('44100','2','-1')]:
        assert call(rate,channels,frames).returncode!=0
    pcm.write_bytes(pcm.read_bytes()+b'x');assert call().returncode!=0
    pcm.write_bytes(struct.pack('<f',float('nan'))+b'\0'*(44100*2*4-4));assert call().returncode!=0
