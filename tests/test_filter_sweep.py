import numpy as np
import pytest
from scipy.signal import lfilter
from djai.filter_sweep import cutoff_envelope,filter_sweep


def apply(x,**kwargs):
    controls=dict(start_hz=400.,end_hz=400.,bpm=120.,beats=.01)
    controls.update(kwargs)
    return filter_sweep(x,8000,**controls)


def test_constant_filter_matches_independent_recurrence_and_preserves_source():
    x=np.random.default_rng(1).normal(size=(20000,2));original=x.copy()
    a=np.exp(-2*np.pi*400/8000)
    expected=np.column_stack([lfilter([1-a],[1,-a],x[:,c],zi=[a*x[0,c]])[0] for c in range(2)])
    low=apply(x);high=apply(x,mode='highpass')
    np.testing.assert_allclose(low,expected,atol=2e-15)
    np.testing.assert_allclose(low+high,x,atol=1e-15)
    np.testing.assert_array_equal(x,original)
    assert low.shape==x.shape


def test_timing_endpoints_and_hold():
    env=cutoff_envelope(10000,8000,100,3000,120,2)
    assert len(env)==10000 and env[0]==100 and env[7999]==3000
    assert np.all(env[7999:]==3000) and np.all(np.diff(env)>=0)
    # Endpoint smoothstep has substantially smaller movement than its centre.
    assert env[1]-env[0] < env[4000]-env[3999]


def test_sine_response_and_channel_isolation():
    t=np.arange(16000)/8000
    for freq in [100,2000]:
        x=np.column_stack([np.sin(2*np.pi*freq*t),np.zeros(len(t))])
        low=apply(x);a=np.exp(-2*np.pi*400/8000)
        theoretical=abs((1-a)/(1-a*np.exp(-2j*np.pi*freq/8000)))
        measured=np.sqrt(np.mean(low[8000:,0]**2)/np.mean(x[8000:,0]**2))
        assert measured==pytest.approx(theoretical,abs=1e-10)
        assert np.all(low[:,1]==0)


def test_dc_sweep_has_no_startup_or_coefficient_steps():
    x=np.tile([.5,-.25],(17000,1))
    low=apply(x,start_hz=10,end_hz=3500,beats=3)
    high=apply(x,start_hz=10,end_hz=3500,beats=3,mode='highpass')
    np.testing.assert_allclose(low,x,atol=1e-14)
    np.testing.assert_allclose(high,0,atol=1e-14)


@pytest.mark.parametrize('controls',[{'start_hz':0},{'end_hz':4000},{'start_hz':np.nan},{'bpm':0},{'beats':0},{'beats':100},{'mode':'bandpass'},{'bpm':True}])
def test_invalid_controls(controls):
    with pytest.raises(ValueError):apply(np.zeros((100,2)),**controls)


def test_invalid_audio_and_finite_extremes():
    for x in [np.zeros((20,1)),np.ones((1,2)),np.full((100,2),np.inf)]:
        with pytest.raises(ValueError):apply(x)
    x=np.tile([1e40,-1e40],(100,1))
    assert np.isfinite(apply(x)).all()
    x=np.zeros((100,2));x[0]=1.7e308;x[1]=-1.7e308
    with pytest.raises(ValueError,match='nonfinite'):apply(x,start_hz=10,end_hz=10,mode='highpass')


def test_explicit_frame_span_matches_exact_beat_span():
    from djai.filter_sweep import filter_sweep_frames,cutoff_ramp
    x=np.random.default_rng(2).normal(size=(4000,2))
    explicit=filter_sweep_frames(x,8000,start_hz=100,end_hz=3000,mode='highpass')
    timed=apply(x,start_hz=100,end_hz=3000,beats=1,mode='highpass')
    np.testing.assert_array_equal(explicit,timed)
    env=cutoff_ramp(4000,8000,3000,100)
    assert env[0]==3000 and env[-1]==100 and np.all(np.diff(env)<=0)
