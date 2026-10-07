"""Customer-request constraints before audio analysis or rendering."""
from pathlib import Path
import importlib

import numpy as np
import pytest
import soundfile as sf


def prepare(*args, **kwargs):
    try:
        module = importlib.import_module('djai.mix_request')
    except ModuleNotFoundError:
        pytest.fail('The files-plus-duration request preparation is not implemented.')
    return module.prepare_mix_request(*args, **kwargs)


@pytest.fixture
def recordings(tmp_path):
    paths = [tmp_path/'song-a.wav', tmp_path/'song-b.wav']
    for path, frequency in zip(paths, [220, 330]):
        samples = (.1*np.sin(2*np.pi*frequency*np.arange(8000)/8000)).astype(np.float32)
        sf.write(path, samples, 8000, subtype='FLOAT')
    return paths


def test_request_preserves_every_uploaded_file_and_exact_target(recordings):
    from djai.cache import file_hash
    before = [file_hash(path) for path in recordings]
    request = prepare(recordings, duration_seconds=1.50001,
                      instructions='Switch after the 2nd chorus. حافظ على الغناء العربي')
    assert request['target_frames'] == 66150
    assert request['sample_rate_hz'] == 44100
    assert [track['source_sha256'] for track in request['tracks']] == before
    assert [track['source_path'] for track in request['tracks']] == [str(path.resolve()) for path in recordings]
    assert request['instructions']['text'] == 'Switch after the 2nd chorus. حافظ على الغناء العربي'
    assert request['instructions']['status'] == 'pending_interpretation'
    assert request['all_uploaded_tracks_required'] is True
    assert [file_hash(path) for path in recordings] == before


@pytest.mark.parametrize('duration', [True, 0, -1, float('nan'), float('inf')])
def test_invalid_duration_rejected_before_reading_audio(monkeypatch, duration):
    import djai.audio as audio
    monkeypatch.setattr(audio, 'probe', lambda path: pytest.fail('Invalid request should not read audio.'))
    with pytest.raises(ValueError):
        prepare([Path('missing-a.wav'), Path('missing-b.wav')], duration_seconds=duration)


@pytest.mark.parametrize('instructions', [42, 'a'*8193], ids=['nontext', 'excessive'])
def test_instruction_text_is_bounded_and_never_silently_discarded(recordings, instructions):
    with pytest.raises(ValueError):
        prepare(recordings, duration_seconds=1.5, instructions=instructions)


def test_repeated_source_uploads_keep_distinct_track_ids(recordings):
    request = prepare([recordings[0], recordings[0]], duration_seconds=1.5)
    assert len(request['tracks']) == 2
    assert request['tracks'][0]['track_id'] != request['tracks'][1]['track_id']
    assert request['tracks'][0]['source_sha256'] == request['tracks'][1]['source_sha256']
    assert request['instructions']['status'] == 'none_requested'


def test_changing_source_during_preflight_prevents_request_publication(recordings, monkeypatch):
    import djai.audio as audio
    original = audio.probe
    def changing(path):
        result = original(path)
        with Path(path).open('ab') as stream:
            stream.write(b'changed after header read')
        return result
    monkeypatch.setattr(audio, 'probe', changing)
    with pytest.raises(ValueError, match='changed'):
        prepare(recordings, duration_seconds=1.5)
