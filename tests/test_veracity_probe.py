import numpy as np
import pytest

from djai.veracity_probe_worker import smooth_author_scores


def test_author_smoothing_uses_upper_median_and_asymmetric_replicate():
    values = np.arange(60, dtype=np.float32) / 100
    observed = smooth_author_scores(values)
    expected = np.array([sorted(values[min(59, max(0, i + j))] for j in range(-28, 28))[28]
                         for i in range(60)])
    np.testing.assert_array_equal(observed, expected)
    # A conventional even-length median would average the middle two values.
    assert observed[30] == values[30]
    assert observed[30] != (values[29] + values[30]) / 2
    np.testing.assert_array_equal(smooth_author_scores(np.array([.51])), [.51])


@pytest.mark.parametrize('values', [[], [[.5]], [np.nan], [np.inf], [-.1], [1.01], np.zeros(2102)])
def test_smoothing_rejects_invalid_or_excessive_scores(values):
    with pytest.raises(ValueError):
        smooth_author_scores(values)


def test_missing_or_changed_audit_never_loads_checkpoint(tmp_path, monkeypatch):
    import djai.veracity_model as module
    monkeypatch.setattr(module, 'MODEL_ROOT', tmp_path)
    assert module.installed_veracity_model() is None
    with pytest.raises(ValueError, match='not acquired'):
        module.load_veracity_state()
    (tmp_path / 'acquisition-manifest.json').write_text('{}', encoding='utf-8')
    with pytest.raises(ValueError, match='manifest identity'):
        module.installed_veracity_model()


def test_restricted_loading_has_no_unsafe_fallback(monkeypatch):
    import torch
    import djai.veracity_model as module
    manifest = {'test': 'synthetic identity'}
    monkeypatch.setattr(module, 'installed_veracity_model', lambda: manifest)
    calls = []
    def fake_load(path, **options):
        calls.append(options)
        return {'weight': torch.ones(2)}
    monkeypatch.setattr(torch, 'load', fake_load)
    state, returned = module.load_veracity_state()
    assert returned == manifest and state['weight'].shape == (2,)
    assert calls == [{'map_location': 'cpu', 'weights_only': True}]
    def rejected(path, **options):
        calls.append(options)
        raise RuntimeError('Restricted deserialization rejected payload')
    monkeypatch.setattr(torch, 'load', rejected)
    with pytest.raises(RuntimeError, match='Restricted'):
        module.load_veracity_state()
    assert len(calls) == 2  # No retry with weights_only=False.


def test_restricted_loading_rejects_nonfinite_tensor(monkeypatch):
    import torch
    import djai.veracity_model as module
    monkeypatch.setattr(module, 'installed_veracity_model', lambda: {'test': 'identity'})
    monkeypatch.setattr(torch, 'load', lambda *a, **k: {'weight': torch.tensor([float('nan')])})
    with pytest.raises(ValueError, match='tensor data'):
        module.load_veracity_state()


def test_22050_canonical_decode_preserves_clock_and_original(tmp_path):
    import soundfile as sf
    from djai.audio import decode_file
    from djai.cache import file_hash
    source, output = tmp_path / 'input.wav', tmp_path / 'canonical.wav'
    samples = (.2 * np.sin(2 * np.pi * 440 * np.arange(16000) / 16000)).astype(np.float32)
    sf.write(source, samples, 16000, subtype='FLOAT')
    before = file_hash(source)
    decode_file(source, output, sample_rate=22050, channels=1)
    decoded, rate = sf.read(output)
    assert rate == 22050 and len(decoded) == 22050
    assert sf.info(output).subtype == 'FLOAT' and np.isfinite(decoded).all()
    assert np.sqrt(np.mean(decoded[100:-100] ** 2)) == pytest.approx(.2 / np.sqrt(2), abs=.001)
    assert file_hash(source) == before
