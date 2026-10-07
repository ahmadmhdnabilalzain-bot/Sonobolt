import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from djai.audio import AudioError, load_audio, probe


def test_native_measurements_and_unicode_path(tmp_path):
    sr = 44100
    tone = .5 * np.sin(2 * np.pi * 440 * np.arange(sr) / sr)
    samples = np.concatenate([np.zeros(sr), tone, np.zeros(sr)])
    path = tmp_path / 'موسيقى اختبار.wav'
    sf.write(path, np.column_stack([samples, samples]), sr, subtype='FLOAT')
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    source, technical, mono, warnings = load_audio(path)
    assert source['sha256'] == before == hashlib.sha256(path.read_bytes()).hexdigest()
    assert source['channels'] == 2 and source['sample_rate_hz'] == sr
    assert source['duration_seconds'] == pytest.approx(3, abs=1e-5)
    assert technical['sample_peak_dbfs'] == pytest.approx(-6.021, abs=.02)
    # A .5-amplitude sine has power .125; it occupies one third of this recording.
    assert technical['rms_dbfs'] == pytest.approx(10 * np.log10(.125 / 3), abs=.02)
    assert technical['near_full_scale_fraction'] == 0
    assert technical['silence_intervals'] == [{'start_seconds': 0., 'end_seconds': 1.}, {'start_seconds': 2., 'end_seconds': 3.}]
    assert technical['stereo_correlation'] == pytest.approx(1)
    assert len(mono) == 3 * 22050
    json.dumps(technical, allow_nan=False)


def test_antiphase_channels_do_not_hide_source_energy(tmp_path):
    t = np.arange(22050) / 22050
    y = .25 * np.sin(2 * np.pi * 330 * t)
    path = tmp_path / 'phase.wav'
    sf.write(path, np.column_stack([y, -y]), 22050, subtype='FLOAT')
    _, technical, _, warnings = load_audio(path)
    assert technical['sample_peak_dbfs'] > -12.1
    assert technical['stereo_correlation'] < -.99
    assert technical['silence_intervals'] == []
    assert any('cancel' in warning for warning in warnings)


def test_corrupt_input_has_clear_error(tmp_path):
    bad = tmp_path / 'broken.mp3'
    bad.write_bytes(b'not a recording')
    with pytest.raises(AudioError, match='Could not decode'):
        load_audio(bad)


def test_playlist_extension_is_rejected(tmp_path):
    bad = tmp_path / 'remote.m3u'
    bad.write_text('https://example.invalid/audio.mp3')
    with pytest.raises(AudioError, match='Unsupported extension'):
        probe(bad)


def test_stalled_decoder_deadline_unblocks_pipe(tmp_path, monkeypatch):
    import subprocess
    import sys
    import time
    import djai.audio as audio_module

    real_popen = subprocess.Popen

    def stalled_child(command, **kwargs):
        return real_popen([sys.executable, '-c', 'import time; time.sleep(20)'], **kwargs)

    monkeypatch.setattr(audio_module.subprocess, 'Popen', stalled_child)
    monkeypatch.setattr(audio_module, 'MAX_DECODE_SECONDS', .2)
    started = time.monotonic()
    with pytest.raises(AudioError, match='deadline'):
        with audio_module.decoded_stream(tmp_path / 'unused.wav') as stream:
            stream.read()
    assert time.monotonic() - started < 5


@pytest.mark.parametrize('extension,codec', [('mp3', 'libmp3lame'), ('m4a', 'aac'), ('flac', 'flac')])
def test_compressed_format_decode(tmp_path, extension, codec):
    import subprocess
    from djai.audio import executable

    original = tmp_path / 'original.wav'
    sr = 44100
    wave = .2 * np.sin(2 * np.pi * 220 * np.arange(sr * 2) / sr)
    sf.write(original, wave, sr)
    compressed = tmp_path / ('أغنية.' + extension)
    subprocess.run([executable('ffmpeg'), '-nostdin', '-v', 'error', '-i', str(original),
                    '-c:a', codec, str(compressed)], check=True, capture_output=True)
    source, technical, mono, _ = load_audio(compressed)
    assert source['duration_seconds'] == pytest.approx(2, abs=.06)
    assert source['channels'] == 1
    assert -30 < technical['rms_dbfs'] < -10
    assert np.max(np.abs(mono)) > .1
