"""Full-file decoder and mutation controls; no musical alignment acceptance."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import time

import pytest


def reference(path):
    from djai.automatic_analysis import _queue_file_identity
    proof = _queue_file_identity(path)
    return {'path': str(path), 'bytes': proof[0][4], 'sha256': proof[2]}


def request(source, destination):
    from djai.audio import executable
    return {'source': str(source), 'source_sha256': reference(source)['sha256'],
        'destination': str(destination), 'deadline_monotonic': time.monotonic() + 30.,
        'cpu_threads': 2, 'decoder_references': {name: reference(Path(executable(name)).absolute())
            for name in ('ffmpeg', 'ffprobe')}}


@pytest.mark.parametrize('format,rate,channels', [
    ('wav', 44100, 2), ('wav', 48000, 2), ('flac', 48000, 2),
    ('mp3', 44100, 2), ('wav', 48000, 1), ('wav', 8000, 1)])
def test_full_source_decoder_preserves_duration_and_tone_for_declared_formats(tmp_path, format, rate, channels):
    import numpy as np
    import soundfile as sf
    from djai.audio import executable, _hidden
    from djai.automatic_analysis import _queue_file_identity
    from djai.pcm_normalize_worker import work
    seconds = np.arange(2 * rate) / rate
    tone = .2 * np.sin(2 * np.pi * 440 * seconds)
    signal = np.column_stack((tone, .15 * np.sin(2 * np.pi * 660 * seconds))) if channels == 2 else tone
    original = tmp_path / 'original.wav'
    sf.write(original, signal, rate, subtype='FLOAT')
    if format == 'wav':
        source = original
    elif format == 'flac':
        source = tmp_path / 'original.flac'
        sf.write(source, signal, rate, subtype='PCM_24')
    else:
        source = tmp_path / 'original.mp3'
        subprocess.run([executable('ffmpeg'), '-nostdin', '-v', 'error', '-xerror', '-n',
            '-threads', '2', '-i', str(original), '-threads', '2', '-c:a', 'libmp3lame',
            '-b:a', '192k', str(source)], check=True, timeout=15, **_hidden())
    identity = _queue_file_identity(source)
    destination = tmp_path / 'worker'; destination.mkdir()
    result = work(request(source, destination))
    output, output_rate = sf.read(result['canonical']['path'], dtype='float64', always_2d=True)
    assert output_rate == 44100 and output.shape == (88200, 2)
    assert np.isfinite(output).all()
    frequencies = np.fft.rfftfreq(output.shape[0], 1 / 44100)
    for index, expected in enumerate((440, 660) if channels == 2 else (440, 440)):
        spectrum = abs(np.fft.rfft(output[:, index]))
        assert abs(frequencies[np.argmax(spectrum)] - expected) <= .5
    if channels == 1:
        assert np.array_equal(output[:, 0], output[:, 1])
    assert _queue_file_identity(source) == identity
    assert result['configuration']['full_source'] is True
    assert result['configuration']['duration_truncation'] is False
    assert result['coordinate_scope']['musical_phase_qualified'] is False
    assert result['coordinate_scope']['native_frame_mapping'] == 'not_measured'
    assert json.loads((destination / 'normalized-pcm.json').read_bytes()) == result
    assert '-t' not in result['command'] and '-threads' in result['command']


def test_same_byte_encoded_source_replacement_after_decode_refuses_publication(tmp_path, monkeypatch):
    import numpy as np
    import soundfile as sf
    import djai.pcm_normalize_worker as worker
    source = tmp_path / 'original.wav'
    sf.write(source, np.zeros((44100, 2)), 44100, subtype='FLOAT')
    destination = tmp_path / 'worker'; destination.mkdir()
    job = request(source, destination)
    genuine = worker.subprocess.run
    def substitute(command, **kwargs):
        result = genuine(command, **kwargs)
        # Probe also runs via subprocess.run. Replace only after final decode.
        if command[0] == job['decoder_references']['ffmpeg']['path']:
            replacement = tmp_path / 'replacement.wav'
            replacement.write_bytes(source.read_bytes()); replacement.replace(source)
        return result
    monkeypatch.setattr(worker.subprocess, 'run', substitute)
    with pytest.raises(worker.ProvenanceChanged, match='source owner or content'):
        worker.work(job)
    assert not (destination / 'normalized-pcm.json').exists()


@pytest.mark.parametrize('invalid', ['expired', 'unbounded', 'threads', 'wrong_source'])
def test_invalid_inherited_grant_or_source_refuses_before_decoder(tmp_path, monkeypatch, invalid):
    import numpy as np
    import soundfile as sf
    import djai.pcm_normalize_worker as worker
    source = tmp_path / 'original.wav'
    sf.write(source, np.zeros((44100, 2)), 44100, subtype='FLOAT')
    destination = tmp_path / 'worker'; destination.mkdir()
    job = request(source, destination)
    if invalid == 'expired': job['deadline_monotonic'] = time.monotonic() - 1
    elif invalid == 'unbounded': job['deadline_monotonic'] = time.monotonic() + 601
    elif invalid == 'threads': job['cpu_threads'] = 2.0
    else: job['source_sha256'] = '0' * 64
    def unexpected(*args, **kwargs):
        raise AssertionError('Invalid grant must never launch a decoder.')
    monkeypatch.setattr(worker.subprocess, 'run', unexpected)
    with pytest.raises(worker.ProvenanceChanged):
        worker.work(job)
    assert not (destination / 'render-source.wav').exists()
