import numpy as np
import soundfile as sf

from djai.engine import analyze
from djai.cache import AnalysisCache


def test_cache_reuses_content_and_rejects_corruption(tmp_path, monkeypatch):
    audio = tmp_path / 'first.wav'
    sf.write(audio, np.zeros(22050), 22050)
    root = tmp_path / 'cache'
    first = analyze(audio, rhythm_method='baseline', cache_root=root)
    assert first['processing']['cache_hit'] is False
    renamed = tmp_path / 'renamed.wav'
    renamed.write_bytes(audio.read_bytes())
    import djai.engine as engine
    original = engine._analyze
    def forbidden(*args, **kwargs):
        raise AssertionError('Cached audio must not be analyzed again')
    monkeypatch.setattr(engine, '_analyze', forbidden)
    second = analyze(renamed, rhythm_method='baseline', cache_root=root)
    assert second['processing']['cache_hit'] is True
    assert second['source']['name'] == 'renamed.wav'
    cache = AnalysisCache(root)
    path = cache._path(first['source']['sha256'], first['processing']['implementation_fingerprint'])
    path.write_text('{broken', encoding='utf-8')
    monkeypatch.setattr(engine, '_analyze', original)
    assert not analyze(audio, rhythm_method='baseline', cache_root=root)['processing']['cache_hit']


def test_configuration_changes_fingerprint():
    from djai.cache import fingerprint
    assert fingerprint({'rhythm_method': 'baseline'}) != fingerprint({'rhythm_method': 'beat-this'})
