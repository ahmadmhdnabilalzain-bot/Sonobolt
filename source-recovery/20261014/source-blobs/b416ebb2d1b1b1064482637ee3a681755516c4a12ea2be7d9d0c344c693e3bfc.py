"""Real constant-tempo DSP controls; no generated-intro qualification.

Only root-authorized pytest execution creates or reads the owned tones. This
file exercises existing deck preparation before any candidate API is agreed.
"""
import hashlib
import importlib
from pathlib import Path

import pytest

ROOT = next(p for p in Path(__file__).resolve().parents
            if (p/'src/djai/__init__.py').is_file() and (p/'pyproject.toml').is_file())


@pytest.fixture(scope='module', autouse=True)
def production_source_proof():
    root = ROOT/'src/djai'
    before = {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in root.rglob('*.py')}
    assert before and '__init__.py' in before
    try:
        yield
    finally:
        after = {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in root.rglob('*.py')}
        assert after == before, 'Production source changed during the real deck control.'


@pytest.mark.parametrize('native_bpm', [90, 92])
def test_genuine_rubberband_common_91_constant_preparation(tmp_path, native_bpm):
    import numpy as np
    import soundfile as sf
    deck = importlib.import_module('djai.deck')
    assert Path(deck.__file__).resolve() == (ROOT/'src/djai/deck.py').resolve()
    rate = 44100
    native_seconds = 8*60/native_bpm
    frames = round((native_seconds+1)*rate)
    time = np.arange(frames)/rate
    samples = np.stack((.07*np.sin(2*np.pi*440*time),
                        .05*np.sin(2*np.pi*660*time)), axis=1).astype(np.float32)
    source = tmp_path/f'native-{native_bpm}-owned.wav'
    sf.write(source, samples, rate, subtype='FLOAT')
    original = source.read_bytes()
    target = tmp_path/'constant-common-91.wav'
    result = deck.prepare_deck(source, target, duration_seconds=native_seconds,
                               tempo=91/native_bpm)
    assert source.read_bytes() == original
    assert result['source_sha256'] == hashlib.sha256(original).hexdigest()
    assert result['tempo_multiplier'] == 91/native_bpm
    # This is eight beats of constant preparation, not eight bars or a ramp.
    assert result['frames'] == round(8*60/91*rate)
    assert result['duration_error_samples'] == 0
    with sf.SoundFile(target) as stream:
        assert (stream.frames, stream.samplerate, stream.channels, stream.subtype) == (
            result['frames'], rate, 2, 'FLOAT')
        audio = stream.read(dtype='float64', always_2d=True)
    assert np.isfinite(audio).all() and np.max(np.abs(audio)) > .01
    for channel, expected in enumerate((440, 660)):
        middle = audio[rate:-rate, channel]
        power = np.abs(np.fft.rfft(middle*np.hanning(len(middle))))**2
        peak_hz = np.fft.rfftfreq(len(middle), 1/rate)[int(np.argmax(power))]
        assert abs(peak_hz-expected) < 2
    assert not list(tmp_path.glob('djai-deck-*'))


@pytest.mark.parametrize('native_bpm', [70, 130])
def test_existing_deck_refuses_direct_70_130_midpoint_outside_current_bounds(tmp_path, native_bpm):
    import numpy as np
    import soundfile as sf
    from djai.deck import prepare_deck
    source = tmp_path/f'far-{native_bpm}-owned.wav'
    sf.write(source, np.zeros((44100, 2), dtype=np.float32), 44100, subtype='FLOAT')
    original = source.read_bytes()
    target = tmp_path/'refused.wav'
    # The arithmetic midpoint100 falls outside one unchanged deck bound for
    # each endpoint. This does not exercise candidate pair/order admission.
    with pytest.raises(ValueError, match='outside prototype range'):
        prepare_deck(source, target, duration_seconds=.5, tempo=100/native_bpm)
    assert source.read_bytes() == original
    assert not target.exists() and not list(tmp_path.glob('djai-deck-*'))
