"""Genuine tiny decoders, actual/controlled header metadata and invalid streams."""
from contextlib import contextmanager
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import wave

import numpy as np
import pytest
import soundfile as sf
from djai import audio
from djai.dedicated_voice_activity import validate_activity
from djai.voice_activity_query import CHECKPOINT, CHECKPOINT_SHA

RATE = 44100
FRAMES = 44117


def case(tmp_path, *, channels=1, mp3=False):
    module = audio
    path = tmp_path/'invented.wav'
    with wave.open(str(path),'wb') as writer:
        writer.setnchannels(channels); writer.setsampwidth(2); writer.setframerate(RATE)
        writer.writeframes(b'\0\0' * FRAMES * channels)
    if mp3:
        target=tmp_path/'invented-gapless.mp3'
        subprocess.run([audio.executable('ffmpeg'),'-nostdin','-v','error','-n',
            '-i',str(path),'-map','0:a:0','-c:a','libmp3lame','-b:a','128k',
            '-write_xing','1',str(target)],capture_output=True,check=True,timeout=15,**audio._hidden())
        path=target
    return module,path,hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.parametrize('container_metadata', ['actual', 'controlled_offset'])
def test_gapless_source_clock_matches_real_decode_with_actual_or_controlled_header(tmp_path,monkeypatch,container_metadata):
    subject,path,sha=case(tmp_path,mp3=True)
    baseline,_,_,_=audio.load_audio(path)
    raw_probe=audio.probe
    raw_header=raw_probe(path)
    header=dict(raw_header)
    if container_metadata=='controlled_offset':
        # This adapter models descriptive padding metadata; it does not replace
        # either the genuine MP3 decoder or the baseline frame-count authority.
        header['duration_seconds']=baseline['duration_seconds']+.05
        def descriptive_probe(source):
            observed=raw_probe(source)
            if Path(source)==path:
                observed=dict(observed,duration_seconds=header['duration_seconds'])
            return observed
        monkeypatch.setattr(subject,'probe',descriptive_probe)
        assert header['duration_seconds']-baseline['duration_seconds'] > .02
    before=path.read_bytes()
    result=subject.native_decoded_timeline(path,expected_sha256=sha)
    assert result == {'source_sha256':sha,'source_duration_seconds':baseline['duration_seconds'],
        'source_timeline':{'method':'native_decoded_frame_count','frames':FRAMES,
        'sample_rate_hz':RATE,'channels':1,'duration_seconds':FRAMES/RATE,
        'container_duration_seconds':header['duration_seconds']}}
    assert path.read_bytes()==before
    json.dumps(result,allow_nan=False)


def test_stereo_odd_native_frame_count_uses_bounded_original_stream(tmp_path,monkeypatch):
    subject,path,sha=case(tmp_path,channels=2)
    actual=subject.decoded_stream; reads=[]; arguments=[]
    @contextmanager
    def observed(source,**kwargs):
        arguments.append((source,kwargs))
        with actual(source,**kwargs) as stream:
            class Reader:
                def read(self,count):
                    reads.append(count)
                    return stream.read(count)
            yield Reader()
    monkeypatch.setattr(subject,'decoded_stream',observed)
    result=subject.native_decoded_timeline(path,expected_sha256=sha)
    assert arguments==[(path,{})]
    assert reads and max(reads)<=RATE//10*2*4
    assert result['source_timeline']['frames']==FRAMES
    assert result['source_timeline']['channels']==2
    assert result['source_timeline']['duration_seconds']==FRAMES/RATE
    assert result['source_duration_seconds']==round(FRAMES/RATE,6)
    assert result['source_duration_seconds']!=round(((FRAMES+1)//2)/22050,6)


@pytest.mark.parametrize('sha',['bad','0'*64])
def test_wrong_source_identity_rejected_before_probe_or_decode(tmp_path,monkeypatch,sha):
    subject,path,_=case(tmp_path)
    reached=[]
    def forbidden(*args,**kwargs):
        reached.append(True);raise AssertionError('Wrong source reached decoding.')
    monkeypatch.setattr(subject,'probe',forbidden)
    monkeypatch.setattr(subject,'decoded_stream',forbidden)
    with pytest.raises(ValueError,match='[Ss]ource|SHA|sha'):
        subject.native_decoded_timeline(path,expected_sha256=sha)
    assert not reached


@pytest.mark.parametrize('kind',['partial_frame','nan','infinity','absurd','empty','too_short'])
def test_invalid_native_stream_never_becomes_timeline(tmp_path,monkeypatch,kind):
    subject,path,sha=case(tmp_path,channels=2)
    samples=np.zeros((2000,2),dtype='<f4')
    if kind=='nan':samples[12,1]=np.nan
    if kind=='infinity':samples[12,1]=np.inf
    if kind=='absurd':samples[12,1]=1_000_001
    raw=samples.tobytes()
    if kind=='partial_frame':raw=raw[:-1]
    if kind=='empty':raw=b''
    if kind=='too_short':raw=raw[:8]
    reached=[]
    @contextmanager
    def fake_stream(source,**kwargs):
        reached.append(source)
        yield io.BytesIO(raw)
    monkeypatch.setattr(subject,'decoded_stream',fake_stream)
    with pytest.raises(ValueError,match='native|Native|decoded|Decoder|sample|frame|duration'):
        subject.native_decoded_timeline(path,expected_sha256=sha)
    assert reached==[path]


def test_native_full_duration_limit_is_enforced_without_large_allocation(tmp_path,monkeypatch):
    subject,path,sha=case(tmp_path)
    header=subject.probe(path);header['sample_rate_hz']=8000
    monkeypatch.setattr(subject,'probe',lambda _:dict(header))
    reads=[]
    class Reader:
        def read(self,count):
            reads.append(count)
            return b'\0'*count if len(reads)<=12001 else b''
    @contextmanager
    def fake_stream(*args,**kwargs):yield Reader()
    monkeypatch.setattr(subject,'decoded_stream',fake_stream)
    with pytest.raises(ValueError,match='1200|20.minute|limit|exceed'):
        subject.native_decoded_timeline(path,expected_sha256=sha)
    assert len(reads)==12001 and set(reads)=={3200}


@pytest.mark.parametrize('moment',['during_read','on_stream_exit'])
def test_same_size_restored_mtime_source_mutation_rejected(tmp_path,monkeypatch,moment):
    subject,path,sha=case(tmp_path)
    before=path.stat();touched=[]
    def mutate():
        raw=bytearray(path.read_bytes());raw[-1]^=1;path.write_bytes(raw)
        os.utime(path,ns=(before.st_atime_ns,before.st_mtime_ns));touched.append(True)
    class Reader(io.BytesIO):
        def read(self,count):
            raw=super().read(count)
            if raw and moment=='during_read' and not touched:mutate()
            return raw
    @contextmanager
    def fake_stream(*args,**kwargs):
        yield Reader(b'\0'*FRAMES*4)
        if moment=='on_stream_exit':mutate()
    monkeypatch.setattr(subject,'decoded_stream',fake_stream)
    with pytest.raises(ValueError,match='[Ss]ource.*(changed|identity|hash)'):
        subject.native_decoded_timeline(path,expected_sha256=sha)
    assert touched and path.stat().st_size==before.st_size
    assert path.stat().st_mtime_ns==before.st_mtime_ns


def test_decoder_close_failure_propagates_and_no_timeline_is_published(tmp_path,monkeypatch):
    subject,path,sha=case(tmp_path)
    reached=[]
    @contextmanager
    def broken_stream(*args,**kwargs):
        yield io.BytesIO(b'\0'*FRAMES*4)
        reached.append(True)
        raise subject.AudioError('Native decoder failed after complete samples.')
    monkeypatch.setattr(subject,'decoded_stream',broken_stream)
    with pytest.raises(subject.AudioError,match='Native decoder failed'):
        subject.native_decoded_timeline(path,expected_sha256=sha)
    assert reached


def test_ordinary_overshoots_are_permitted_without_changing_source(tmp_path,monkeypatch):
    subject,path,sha=case(tmp_path)
    raw=np.full(2000,1.5,dtype='<f4').tobytes();before=path.read_bytes()
    @contextmanager
    def stream(*args,**kwargs):yield io.BytesIO(raw)
    monkeypatch.setattr(subject,'decoded_stream',stream)
    result=subject.native_decoded_timeline(path,expected_sha256=sha)
    assert result['source_timeline']['frames']==2000
    assert result['source_duration_seconds']==round(2000/RATE,6)
    assert path.read_bytes()==before


def test_voice_worker_consumes_shared_clock_once_and_retains_original_evidence(tmp_path,monkeypatch):
    pytest.importorskip('torch')
    candidate,path,sha=case(tmp_path)
    baseline,_,_,_=audio.load_audio(path)
    calls=[]
    original_clock = candidate.native_decoded_timeline
    def shared(source,*,expected_sha256):
        calls.append((source,expected_sha256))
        return original_clock(source,expected_sha256=expected_sha256)
    from djai import veracity_activity_worker as worker
    monkeypatch.setattr(worker,'native_decoded_timeline',shared)
    import djai.veracity_network as network
    import djai.veracity_streaming as streaming
    manifest={'revision':'0983900f136173015f3c5d0b116be014edd33905',
              'assets':{CHECKPOINT:{'sha256':CHECKPOINT_SHA}}}
    monkeypatch.setattr(worker,'installed_veracity_model',lambda:manifest)
    monkeypatch.setattr(worker,'load_veracity_state',lambda:({},manifest))
    class Model:
        def load_tensor_state(self,state):return self
    monkeypatch.setattr(network,'build_network',Model)
    monkeypatch.setattr(streaming,'stream_logits',lambda model,path,**kwargs:
        np.zeros(1+sf.info(path).frames//315,dtype=np.float32))
    output=tmp_path/'worker';output.mkdir()
    result=worker.work({'source':str(path),'source_sha256':sha,'destination':str(output)})
    assert calls==[(path,sha)]
    assert result['source_duration_seconds']==baseline['duration_seconds']
    assert result['source_timeline']=={'method':'native_decoded_frame_count','frames':FRAMES,
        'sample_rate_hz':RATE,'channels':1,'duration_seconds':FRAMES/RATE,
        'container_duration_seconds':audio.probe(path)['duration_seconds']}
    assert result['canonical']['frames']==(FRAMES+1)//2
    assert validate_activity(result,baseline)['unknown_requested_seconds']==0
    assert result['configuration']['silence_shortcut'] is False


def test_original_baseline_native_clock_remains_independent_control(tmp_path):
    _,path,sha=case(tmp_path)
    baseline,_,_,_=audio.load_audio(path)
    assert baseline['sha256']==sha
    assert baseline['duration_seconds']==round(FRAMES/RATE,6)
