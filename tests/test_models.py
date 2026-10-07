import json
import pytest
from djai import models


def test_local_model_missing_and_integrity(tmp_path, monkeypatch):
    monkeypatch.setattr(models, 'MODEL_ROOT', tmp_path)
    assert models.installed_model() is None
    (tmp_path / 'manifest.json').write_text(json.dumps({'sha256': '0'*64}))
    (tmp_path / 'small0.ckpt').write_bytes(b'corrupt')
    with pytest.raises(ValueError, match='integrity'):
        models.installed_model()


def test_requested_missing_model_does_not_download(tmp_path, monkeypatch):
    monkeypatch.setattr(models, 'MODEL_ROOT', tmp_path)
    monkeypatch.setattr(models.urllib.request, 'urlopen', lambda *a, **k: pytest.fail('Analysis attempted network access'))
    from djai.engine import analyze
    with pytest.raises(ValueError, match='not installed'):
        analyze(tmp_path / 'unused.wav', rhythm_method='beat-this')
