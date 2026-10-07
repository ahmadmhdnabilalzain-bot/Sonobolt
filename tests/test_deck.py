import numpy as np
import soundfile as sf
import pytest
from djai.deck import prepare_deck


@pytest.mark.parametrize('tempo',[.8,1.,1.2,1.25])
def test_tempo_changes_duration_preserves_pitch(tmp_path,tempo):
    sr = 44100
    source = tmp_path/'source.wav'
    t = np.arange(sr * 4) / sr
    sf.write(source, .2 * np.sin(2 * np.pi * 440 * t), sr)
    target = tmp_path/'deck.wav'
    original=source.read_bytes()
    result = prepare_deck(source, target, duration_seconds=3, tempo=tempo)
    audio, rate = sf.read(target)
    assert len(audio) == round(3*sr/tempo) == result['frames']
    assert result['duration_error_samples'] == 0
    assert abs(result['raw_duration_error_samples']) <= 2205
    segment = audio[rate//2:rate*2, 0]
    freq = np.fft.rfftfreq(len(segment), 1/rate)[np.argmax(abs(np.fft.rfft(segment)))]
    assert abs(freq - 440) < 2
    with pytest.raises(ValueError):
        prepare_deck(source, target, duration_seconds=3)
    assert result['source_sha256']
    assert source.read_bytes() == original
    assert not list(tmp_path.glob('djai-deck-*'))


def test_cue_exact_decoded_samples_and_stereo(tmp_path):
    sr=44100
    source=tmp_path/'source.wav'
    rng=np.random.default_rng(4)
    original=rng.normal(0,.1,(sr*2,2)).astype(np.float32)
    sf.write(source,original,sr,subtype='FLOAT')
    target=tmp_path/'deck.wav'
    prepare_deck(source,target,start_seconds=.5,duration_seconds=.25)
    actual,rate=sf.read(target)
    np.testing.assert_array_equal(actual,original[22050:33075])
    assert rate == sr


@pytest.mark.parametrize('failure',['timeout','exit','invalid_wav','wrong_channels','short','nan','source_changed'])
def test_failures_remove_scratch_and_never_publish(tmp_path,monkeypatch,failure):
    import djai.deck as deck
    from pathlib import Path
    import subprocess
    from types import SimpleNamespace
    source=tmp_path/'source.wav'
    sf.write(source,np.zeros((44100,2)),44100)
    destination=tmp_path/'out.wav'
    monkeypatch.setattr(deck,'probe',lambda p:{'duration_seconds':1.})
    monkeypatch.setattr(deck,'executable',lambda name:'ffmpeg')
    def fake_run(command,**kwargs):
        raw=Path(command[-1])
        if failure == 'timeout':
            raw.write_bytes(b'partial')
            raise subprocess.TimeoutExpired('ffmpeg',180)
        if failure == 'exit':
            return SimpleNamespace(returncode=1,stderr=b'failed')
        if failure == 'invalid_wav':
            raw.write_bytes(b'bad')
        else:
            data=np.zeros((44100 if failure != 'short' else 1,1 if failure == 'wrong_channels' else 2))
            if failure == 'nan':
                data[0,0]=np.nan
            sf.write(raw,data,44100,subtype='FLOAT')
        if failure == 'source_changed':
            source.write_bytes(b'changed')
        return SimpleNamespace(returncode=0,stderr=b'')
    monkeypatch.setattr(deck.subprocess,'run',fake_run)
    with pytest.raises((ValueError,RuntimeError,subprocess.TimeoutExpired)):
        prepare_deck(source,destination,duration_seconds=1)
    assert not destination.exists()
    assert not list(tmp_path.glob('djai-deck-*'))


@pytest.mark.parametrize('options',[{'tempo':np.nan},{'tempo':.7},{'start_seconds':-1},
                                   {'duration_seconds':0},{'duration_seconds':1e-9},
                                   {'start_seconds':.5,'duration_seconds':1}])
def test_invalid_controls_do_not_create_artifacts(tmp_path,options):
    source=tmp_path/'source.wav'
    sf.write(source,np.zeros((44100,2)),44100)
    destination=tmp_path/'out.wav'
    with pytest.raises(ValueError):
        prepare_deck(source,destination,**options)
    assert not destination.exists()
    assert not list(tmp_path.glob('djai-deck-*'))

@pytest.mark.parametrize('initial_delta,retry_delta,tempo,attempts,success',[
    (-3000,1,1.2,2,True),(-3000,-3001,1.2,2,False),(-3000,3000,1.2,2,False),
    (-2205,0,1.2,1,True),(3000,0,1.2,1,False),(-3000,0,1.,1,False),
    (0,0,1.2,1,True)])
def test_bounded_short_output_recovery(tmp_path,monkeypatch,initial_delta,retry_delta,tempo,attempts,success):
    import djai.deck as deck
    from pathlib import Path
    from types import SimpleNamespace
    source=tmp_path/'source.wav';sf.write(source,np.zeros((44100,2)),44100)
    target=tmp_path/'out.wav';frames=round(44100/tempo);calls=[]
    monkeypatch.setattr(deck,'probe',lambda p:{'duration_seconds':1.})
    def decode(command,**kwargs):
        calls.append(command);count=frames+(initial_delta if len(calls)==1 else retry_delta)
        sf.write(Path(command[-1]),np.zeros((count,2)),44100,subtype='FLOAT')
        return SimpleNamespace(returncode=0,stderr=b'')
    monkeypatch.setattr(deck.subprocess,'run',decode)
    if success:
        r=prepare_deck(source,target,duration_seconds=1.,tempo=tempo)
        assert sf.info(target).frames==frames and r['decode_recovery']['attempt_count']==attempts
        assert r['decode_recovery']['initial_error_samples']==initial_delta
    else:
        with pytest.raises(ValueError):prepare_deck(source,target,duration_seconds=1.,tempo=tempo)
        assert not target.exists()
    assert len(calls)==attempts
    assert 'apad=' not in calls[0][calls[0].index('-af')+1]
    if attempts==2:assert ',apad=pad_len=1,rubberband=' in calls[1][calls[1].index('-af')+1]
    assert not list(tmp_path.glob('djai-deck-*'))


def test_source_mutation_blocks_retry(tmp_path,monkeypatch):
    import djai.deck as deck
    from pathlib import Path
    from types import SimpleNamespace
    source=tmp_path/'source.wav';sf.write(source,np.zeros((44100,2)),44100);calls=[]
    monkeypatch.setattr(deck,'probe',lambda p:{'duration_seconds':1.})
    def decode(command,**kwargs):
        calls.append(command);sf.write(Path(command[-1]),np.zeros((30000,2)),44100)
        source.write_bytes(b'changed');return SimpleNamespace(returncode=0,stderr=b'')
    monkeypatch.setattr(deck.subprocess,'run',decode)
    with pytest.raises(ValueError,match='before deck decode'):prepare_deck(source,tmp_path/'out.wav',duration_seconds=1.,tempo=1.2)
    assert len(calls)==1 and not (tmp_path/'out.wav').exists()


def test_empty_stretched_output_never_retried(tmp_path,monkeypatch):
    import djai.deck as deck
    from pathlib import Path
    from types import SimpleNamespace
    source=tmp_path/'source.wav';sf.write(source,np.zeros((44100,2)),44100);calls=[]
    monkeypatch.setattr(deck,'probe',lambda p:{'duration_seconds':1.})
    def decode(command,**kwargs):
        calls.append(command);sf.write(Path(command[-1]),np.zeros((0,2)),44100,subtype='FLOAT')
        return SimpleNamespace(returncode=0,stderr=b'')
    monkeypatch.setattr(deck.subprocess,'run',decode)
    with pytest.raises(ValueError):prepare_deck(source,tmp_path/'out.wav',duration_seconds=1.,tempo=1.2)
    assert len(calls)==1 and not (tmp_path/'out.wav').exists()
    assert not list(tmp_path.glob('djai-deck-*'))
