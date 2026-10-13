import numpy as np
import soundfile as sf
import hashlib
import math
import pytest
import djai.quality as quality
from djai.quality import loudness


def test_loudness_gain_relation_and_true_peak(tmp_path):
    sr = 48000
    t = np.arange(sr * 4) / sr
    rows = []
    for index, amplitude in enumerate([.1, .2]):
        path = tmp_path / f'tone{index}.wav'
        sf.write(path, amplitude * np.sin(2*np.pi*1000*t), sr, subtype='FLOAT')
        rows.append(loudness(path, 4))
    assert abs(rows[1]['integrated_lufs'] - rows[0]['integrated_lufs'] - 6.02) < .15
    assert abs(rows[1]['true_peak_dbfs'] - 20*np.log10(.2)) < .2
    assert rows[1]['loudness_range_lu'] < .2


def test_silence_is_unknown_loudness(tmp_path):
    path = tmp_path / 'silence.wav'
    sf.write(path, np.zeros(48000), 48000)
    result = loudness(path, 1)
    assert result['status'] == 'unavailable'
    assert result['integrated_lufs'] is None
    assert result['true_peak_dbfs'] is None


def _temporal_subject():
    function = getattr(quality, 'temporal_loudness', None)
    assert callable(function), 'Source-bound temporal FFmpeg loudness API is required.'
    return function


def test_temporal_loudness_measures_real_momentary_and_short_term_gain_step(tmp_path):
    """Gain doubling has a known LU difference after both windows settle."""
    sr = 48000
    time = np.arange(sr * 8, dtype=np.float64) / sr
    amplitude = np.where(time < 4, .05, .1)
    tone = amplitude * np.sin(2 * np.pi * 1000 * time)
    path = tmp_path / 'stereo-gain-step.wav'
    sf.write(path, np.column_stack((tone, tone)), sr, subtype='FLOAT')
    original_hash = hashlib.sha256(path.read_bytes()).hexdigest()

    result = _temporal_subject()(path, 8)
    assert result['status'] == 'measured'
    assert result['source_sha256'] == original_hash
    assert hashlib.sha256(path.read_bytes()).hexdigest() == original_hash
    assert 'ebur128' in result['method'].lower()
    frames = result['frames']
    assert len(frames) >= 70
    clocks = np.asarray([row['time_seconds'] for row in frames])
    assert np.isfinite(clocks).all()
    assert 0 <= clocks[0] < .4
    assert clocks[-1] <= 8
    assert np.all(np.diff(clocks) > 0)
    assert np.diff(clocks) == pytest.approx(.1, abs=.002)
    assert all(row['momentary_lufs'] is None for row in frames if row['time_seconds'] < .4)
    assert all(row['short_term_lufs'] is None for row in frames if row['time_seconds'] < 3)
    for row in frames:
        for name in ('momentary_lufs', 'short_term_lufs'):
            assert row[name] is None or math.isfinite(row[name])

    def stable(name, start, end):
        values = [row[name] for row in frames if start <= row['time_seconds'] <= end]
        assert len(values) >= 3
        assert all(value is not None for value in values)
        assert max(values) - min(values) <= .2
        return float(np.mean(values))

    # Exclude gain-transition windows: M settles after 400 ms, S after 3 s.
    assert stable('momentary_lufs', 4.8, 7.8) - stable('momentary_lufs', 1.5, 3.5) == pytest.approx(6.0206, abs=.3)
    assert stable('short_term_lufs', 7.2, 7.8) - stable('short_term_lufs', 3.1, 3.8) == pytest.approx(6.0206, abs=.3)
    summary = loudness(path, 8)
    assert result['summary']['status'] == summary['status']
    for name in ('integrated_lufs', 'loudness_range_lu', 'true_peak_dbfs'):
        assert result['summary'][name] == pytest.approx(summary[name], abs=.1)


@pytest.mark.parametrize('duration', [-1, 0, True, float('inf'), float('nan')])
def test_temporal_loudness_rejects_invalid_duration_before_process(tmp_path, monkeypatch, duration):
    function = _temporal_subject()
    path = tmp_path / 'valid.wav'
    sf.write(path, np.zeros((48000, 2), dtype=np.float32), 48000)

    def forbidden_process(*args, **kwargs):
        pytest.fail('Invalid duration must be refused before launching FFmpeg.')

    monkeypatch.setattr(quality.subprocess, 'run', forbidden_process)
    with pytest.raises(ValueError):
        function(path, duration)


def test_temporal_loudness_silence_is_unavailable_not_a_floor_measurement(tmp_path):
    path = tmp_path / 'stereo-silence.wav'
    sf.write(path, np.zeros((48000 * 4, 2), dtype=np.float32), 48000)
    result = _temporal_subject()(path, 4)
    assert result['status'] == 'unavailable'
    assert result['summary']['integrated_lufs'] is None
    assert result['frames']
    assert all(row['momentary_lufs'] is None and row['short_term_lufs'] is None for row in result['frames'])


def test_temporal_quiet_finite_signal_keeps_ungated_momentary_and_short_term_values(tmp_path):
    """The integrated absolute gate is not a gate on M and S observations."""
    sr = 48000
    time = np.arange(sr * 4, dtype=np.float64) / sr
    tone = .0001 * np.sin(2 * np.pi * 1000 * time)
    path = tmp_path / 'quiet-finite-stereo.wav'
    sf.write(path, np.column_stack((tone, tone)), sr, subtype='FLOAT')
    result = _temporal_subject()(path, 4)
    assert result['summary']['status'] == 'unavailable'
    assert result['summary']['integrated_lufs'] is None
    settled = [row for row in result['frames'] if 3.1 <= row['time_seconds'] <= 3.8]
    assert len(settled) >= 3
    for row in settled:
        for field in ('momentary_lufs', 'short_term_lufs'):
            assert row[field] is not None, 'Finite quiet M/S observations must survive the integrated gate.'
            assert math.isfinite(row[field])
            assert -110 < row[field] < -70


def test_loudness_checks_late_hot_peak_beyond_previous_twenty_minute_scan_cap(tmp_path):
    """A whole-output peak gate cannot silently omit the ending of a long WAV."""
    sr, duration = 8000, 1208
    path = tmp_path / 'late-hot-peak.wav'
    silence = np.zeros((sr, 2), dtype=np.float32)
    clock = np.arange(sr, dtype=np.float64) / sr
    tone = .95 * np.sin(2 * np.pi * 1000 * clock)
    burst = np.column_stack((tone, tone)).astype(np.float32)
    with sf.SoundFile(path, 'w', samplerate=sr, channels=2, format='WAV', subtype='FLOAT') as writer:
        for second in range(duration):
            writer.write(burst if second == 1205 else silence)
    result = loudness(path, duration)
    assert result['status'] == 'measured', 'The late finite burst must be scanned rather than treated as silence.'
    peak = result['true_peak_dbfs']
    assert peak is not None and math.isfinite(peak)
    assert peak > -1, 'The late hot true peak must be included in whole-file headroom verification.'
