import numpy as np
import pytest
from djai import pitch_tracking


@pytest.mark.parametrize('length',[1,319,320,321,32000,64001,96031])
def test_silent_timeline_has_no_gaps_or_duplicates(length):
    audio=np.zeros(length,dtype=np.float32)
    rows=pitch_tracking.track_pitch(lambda s,n:audio[s:s+n],length,core_seconds=1)['frames']
    np.testing.assert_allclose([r['time_seconds'] for r in rows],np.arange(0,length,320)/32000)
    assert all(r['frequency_hz'] is None and not r['pitched_candidate'] for r in rows)


def test_core_ownership_keeps_global_time_and_context(monkeypatch):
    calls=[]
    def fake(y,**kwargs):
        calls.append(len(y))
        n=len(y)//320+1
        return np.full(n,440.),np.ones(n,dtype=bool),np.full(n,.8)
    monkeypatch.setattr(pitch_tracking.librosa,'pyin',fake)
    y=np.ones(96001,dtype=np.float32)*.1
    result=pitch_tracking.track_pitch(lambda s,n:y[s:s+n],len(y),core_seconds=1)
    times=[r['time_seconds'] for r in result['frames']]
    assert len(times)==301 and len(set(times))==301
    assert max(calls)<=64000
    assert result['windows'][1]['context_start_seconds']==.5


def test_real_tone_is_pitched_without_claiming_human_voice():
    sr=32000
    y=(.15*np.sin(2*np.pi*440*np.arange(sr)/sr)).astype(np.float32)
    result=pitch_tracking.track_pitch(lambda s,n:y[s:s+n],len(y),core_seconds=1)
    middle=[r for r in result['frames'] if .2<=r['time_seconds']<=.8]
    assert sum(r['pitched_candidate'] for r in middle)/len(middle)>.95
    assert np.median([abs(1200*np.log2(r['frequency_hz']/440)) for r in middle if r['pitched_candidate']])<15


def test_nonfinite_source_rejected():
    with pytest.raises(ValueError,match='audio window'):
        pitch_tracking.track_pitch(lambda s,n:np.full(n,np.nan),32000)


def test_low_bass_profile_tracks_fundamental_below_old_range():
    sr=32000
    y=(.15*np.sin(2*np.pi*41.2034*np.arange(sr)/sr)).astype(np.float32)
    result=pitch_tracking.track_pitch(lambda s,n:y[s:s+n],len(y),core_seconds=1,profile='low-bass')
    middle=[r for r in result['frames'] if .25<=r['time_seconds']<=.75]
    assert sum(r['pitched_candidate'] for r in middle)/len(middle)>.9
    assert np.median([abs(1200*np.log2(r['frequency_hz']/41.2034)) for r in middle if r['pitched_candidate']])<20
    assert result['configuration']['fmin_hz']==30
    assert result['configuration']['frame_length']==4096


def test_unknown_profile_rejected_before_reading():
    with pytest.raises(ValueError,match='profile'):
        pitch_tracking.track_pitch(lambda s,n:pytest.fail('No read'),32000,profile='invented')
