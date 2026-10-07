import numpy as np
import pytest
from djai.pitch_expression import describe_pitch_modulation


def frames(rate=5.,amplitude=40.,carrier=220.,slope=0.):
    t=np.arange(400)/100
    f=carrier*2**((amplitude*np.sin(2*np.pi*rate*t)+slope*t)/1200)
    return [{'time_seconds':float(x),'frequency_hz':float(y)} for x,y in zip(t,f)]


def test_periodic_rate_extent_and_pitch_transposition_invariance():
    a=describe_pitch_modulation(frames())
    b=describe_pitch_modulation(frames(carrier=55.))
    assert len(a['events'])==3
    for x,y in zip(a['events'],b['events']):
        assert x['rate_hz']==pytest.approx(5)
        assert x['sinusoidal_peak_to_peak_cents']==pytest.approx(80,abs=.1)
        assert y['sinusoidal_peak_to_peak_cents']==pytest.approx(x['sinusoidal_peak_to_peak_cents'])


@pytest.mark.parametrize('kwargs',[{'amplitude':0},{'amplitude':0,'slope':100},{'rate':1},{'amplitude':4}])
def test_constant_slide_slow_drift_and_small_modulation_abstain(kwargs):
    assert not describe_pitch_modulation(frames(**kwargs))['events']


def test_missing_pitch_breaks_window_coverage():
    values=frames()
    for i in range(0,len(values),100):values[i]['frequency_hz']=None
    result=describe_pitch_modulation(values)
    assert result['status']=='unavailable' and result['eligible_windows']==0


def test_invalid_timeline_and_frequency_rejected():
    values=frames();values[1]['time_seconds']=0
    with pytest.raises(ValueError):describe_pitch_modulation(values)
    values=frames();values[1]['frequency_hz']=float('nan')
    with pytest.raises(ValueError):describe_pitch_modulation(values)


@pytest.mark.parametrize('rate',[3.,5.,5.25,5.5,12.])
@pytest.mark.parametrize('extent',[24.,80.])
def test_boundary_and_between_bin_rates_retain_extent(rate,extent):
    values=frames(rate=rate,amplitude=extent/2)
    for row in values:row['time_seconds']+=13.37
    result=describe_pitch_modulation(values)
    assert len(result['events'])==3
    for event in result['events']:
        assert event['rate_hz']==pytest.approx(rate,abs=1e-3)
        assert event['sinusoidal_peak_to_peak_cents']==pytest.approx(extent,abs=.1)


def test_inclusive_gap_boundary_and_real_excess_gap():
    t=np.arange(300)*.015
    values=[{'time_seconds':float(x),'frequency_hz':220*2**(40*np.sin(2*np.pi*5*x)/1200)} for x in t]
    assert describe_pitch_modulation(values)['eligible_windows']>0
    for row in values:row['time_seconds']*=1.01
    assert describe_pitch_modulation(values)['eligible_windows']==0


@pytest.mark.parametrize('rate',[3.,12.])
def test_band_edges_with_noninteger_window_sample_count(rate):
    t=7.13+np.arange(300)*.015
    values=[{'time_seconds':float(x),'frequency_hz':220*2**(40*np.sin(2*np.pi*rate*x)/1200)} for x in t]
    result=describe_pitch_modulation(values)
    assert result['events']
    for event in result['events']:
        assert event['rate_hz']==pytest.approx(rate,abs=.001)
        assert event['sinusoidal_peak_to_peak_cents']==pytest.approx(80,abs=.1)
