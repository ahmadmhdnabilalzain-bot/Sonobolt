import hashlib
import numpy as np
import pytest
import soundfile as sf
from djai.render import render_transition, CEILING


def write(path, data, rate=8000):
    sf.write(path, data, rate, subtype='FLOAT')
    return path


def test_render_timing_channel_isolation_and_sources_unchanged(tmp_path):
    rate = 8000
    t = np.arange(3*rate)/rate
    a = write(tmp_path/'a.wav', np.column_stack((.2*np.sin(2*np.pi*70*t), np.zeros(len(t)))))
    b = write(tmp_path/'b.wav', np.column_stack((np.zeros(len(t)), .2*np.sin(2*np.pi*2000*t))))
    hashes = [hashlib.sha256(p.read_bytes()).hexdigest() for p in (a,b)]
    output = tmp_path/'mix.wav'
    result = render_transition(a,b,output,2)
    y, sr = sf.read(output)
    assert sr == rate and y.shape == (4*rate,2)
    assert result['second_start_frame'] == rate
    np.testing.assert_allclose(y[:rate], sf.read(a)[0][:rate], atol=1e-7)
    np.testing.assert_allclose(y[3*rate:], sf.read(b)[0][2*rate:], atol=1e-7)
    # Both independent decks are audible simultaneously in the central overlap.
    assert np.sqrt(np.mean(y[15000:17000]**2,axis=0)).min() > .04
    assert np.max(np.abs(y)) <= CEILING+1e-7
    assert hashes == [hashlib.sha256(p.read_bytes()).hexdigest() for p in (a,b)]
    with pytest.raises(FileExistsError):
        render_transition(a,b,output,2)


def test_bass_is_retained_longer_than_high_band(tmp_path):
    rate=8000
    t=np.arange(4*rate)/rate
    a=write(tmp_path/'a.wav', np.column_stack((.2*np.sin(2*np.pi*40*t), .2*np.sin(2*np.pi*2500*t))))
    b=write(tmp_path/'b.wav',np.zeros((len(t),2)))
    out=tmp_path/'mix.wav'
    render_transition(a,b,out,4)
    y,_=sf.read(out)
    # Near 20% overlap, high fader has fallen while outgoing bass stays full.
    early=np.sqrt(np.mean(y[5600:7200]**2,axis=0))
    assert early[0] > early[1]*1.15
    late=np.sqrt(np.mean(y[24800:26400]**2,axis=0))
    assert late[0] < late[1]*.4


@pytest.mark.parametrize('overlap',[0,-1,float('nan'),float('inf'),3, .00001])
def test_bad_overlap_creates_no_output(tmp_path,overlap):
    a=write(tmp_path/'a.wav',np.zeros((8000,2)))
    b=write(tmp_path/'b.wav',np.zeros((8000,2)))
    out=tmp_path/'mix.wav'
    with pytest.raises(ValueError):
        render_transition(a,b,out,overlap)
    assert not out.exists()


def test_nonfinite_input_and_rate_mismatch(tmp_path):
    a=write(tmp_path/'a.wav',np.full((8000,2),np.nan))
    b=write(tmp_path/'b.wav',np.zeros((8000,2)))
    out=tmp_path/'mix.wav'
    with pytest.raises(ValueError,match='nonfinite'):
        render_transition(a,b,out,.5)
    assert not out.exists()
    write(b,np.zeros((8000,2)),16000)
    with pytest.raises(ValueError,match='same sample rate'):
        render_transition(a,b,out,.5)


def test_constant_gain_protects_peak_without_clipping(tmp_path):
    a=write(tmp_path/'a.wav',np.full((8000,2),2.0))
    b=write(tmp_path/'b.wav',np.full((8000,2),2.0))
    out=tmp_path/'mix.wav'
    r=render_transition(a,b,out,.5)
    y,_=sf.read(out)
    assert r['gain'] < 1
    assert np.max(np.abs(y)) <= CEILING+1e-7
    assert r['sample_headroom_db'] == pytest.approx(1)


def test_filter_state_and_envelopes_are_independent_of_block_size(tmp_path,monkeypatch):
    import djai.render as renderer
    rng=np.random.default_rng(42)
    a=write(tmp_path/'a.wav',rng.normal(0,.1,(19001,2)))
    b=write(tmp_path/'b.wav',rng.normal(0,.1,(15003,2)))
    first=tmp_path/'first.wav'
    second=tmp_path/'second.wav'
    render_transition(a,b,first,.73125)
    monkeypatch.setattr(renderer,'BLOCK',137)
    render_transition(a,b,second,.73125)
    np.testing.assert_array_equal(sf.read(first)[0],sf.read(second)[0])


def test_finite_double_input_above_float_range_is_attenuated_before_conversion(tmp_path):
    a=tmp_path/'large-a.wav'
    b=tmp_path/'large-b.wav'
    sf.write(a,np.full((8000,2),1e40),8000,subtype='DOUBLE')
    sf.write(b,np.full((8000,2),-1e40),8000,subtype='DOUBLE')
    hashes=[hashlib.sha256(p.read_bytes()).hexdigest() for p in (a,b)]
    output=tmp_path/'mix.wav'
    result=render_transition(a,b,output,.5)
    audio,rate=sf.read(output)
    assert result['status']=='complete'
    assert rate==8000 and audio.shape==(12000,2)
    assert np.isfinite(audio).all()
    assert np.max(np.abs(audio))<=CEILING+1e-7
    assert result['gain']<1e-39
    assert hashes==[hashlib.sha256(p.read_bytes()).hexdigest() for p in (a,b)]
    assert not list(tmp_path.glob('djai-render-*'))
