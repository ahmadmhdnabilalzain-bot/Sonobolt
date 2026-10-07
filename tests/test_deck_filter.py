from pathlib import Path
import numpy as np
import pytest
import soundfile as sf
from djai.cache import file_hash
from djai.deck_filter import filter_outgoing_deck


def fixture(tmp_path):
    t=np.arange(44100)/44100
    audio=np.column_stack([.3*np.sin(2*np.pi*80*t),.2*np.sin(2*np.pi*7000*t)])
    path=tmp_path/'deck.wav'
    sf.write(path,audio,44100,subtype='DOUBLE')
    return path,audio


def test_filter_preserves_prefix_and_duration_while_reducing_low_tone(tmp_path):
    source,audio=fixture(tmp_path);before=file_hash(source)
    dest=tmp_path/'filtered.wav'
    result=filter_outgoing_deck(source,dest,overlap_seconds=.5,mode='highpass',start_hz=80,end_hz=3000)
    actual,rate=sf.read(dest,always_2d=True)
    np.testing.assert_array_equal(actual[:22051],audio[:22051])
    assert len(actual)==len(audio) and rate==44100
    assert np.sqrt(np.mean(actual[-4410:,0]**2))<.1*np.sqrt(np.mean(audio[-4410:,0]**2))
    assert np.sqrt(np.mean(actual[-4410:,1]**2))>.5*np.sqrt(np.mean(audio[-4410:,1]**2))
    assert file_hash(source)==before==result['source_sha256']
    assert result['output_sha256']==file_hash(dest)
    assert result['start_frame']==22050 and result['insertion_frames']==2205


def test_input_change_removes_filtered_artifact(tmp_path,monkeypatch):
    source,_=fixture(tmp_path);dest=tmp_path/'filtered.wav'
    import djai.deck_filter as module
    hashes=iter(['a'*64,'b'*64])
    monkeypatch.setattr(module,'file_hash',lambda p:next(hashes))
    with pytest.raises(ValueError,match='changed'):
        filter_outgoing_deck(source,dest,overlap_seconds=.5,mode='lowpass',start_hz=8000,end_hz=80)
    assert not dest.exists()


@pytest.mark.parametrize('overlap',[0,2,float('nan'),1e20])
def test_bad_overlap_publishes_nothing(tmp_path,overlap):
    source,_=fixture(tmp_path);dest=tmp_path/'filtered.wav'
    with pytest.raises(ValueError):
        filter_outgoing_deck(source,dest,overlap_seconds=overlap,mode='highpass',start_hz=80,end_hz=3000)
    assert not dest.exists()


def test_transition_effect_reaches_real_renderer(tmp_path):
    from djai.transition import transition
    source,audio=fixture(tmp_path)
    second=tmp_path/'second.wav';sf.write(second,audio[:,::-1],44100,subtype='DOUBLE')
    result=transition(source,second,tmp_path/'out',first_duration=1,second_duration=1,
        overlap=.5,outgoing_filter={'mode':'highpass','start_hz':80,'end_hz':3000})
    assert result['status']=='complete' and result['render']['frames']==66150
    assert len(result['effects'])==1
    data,_=sf.read(Path(result['folder'])/'transition.wav',always_2d=True)
    assert np.isfinite(data).all() and np.max(np.abs(data))<=10**(-1/20)+1e-7
