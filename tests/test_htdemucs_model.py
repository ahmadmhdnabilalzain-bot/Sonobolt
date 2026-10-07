import pytest
from djai import htdemucs_model as model


def test_missing_loader_never_downloads(tmp_path,monkeypatch):
    monkeypatch.setattr(model,'MODEL_ROOT',tmp_path)
    monkeypatch.setattr(model.urllib.request,'urlopen',lambda *a,**kw:pytest.fail('network attempted'))
    assert model.installed_htdemucs() is None
    with pytest.raises(ValueError,match='never downloads'):
        model.load_htdemucs()


def test_invalid_checkpoint_size(tmp_path):
    path=tmp_path/'checkpoint.th'
    path.write_bytes(b'invalid')
    with pytest.raises(ValueError,match='size'):
        model._verify(path)


def test_restricted_loader_rejects_unexpected_global(tmp_path):
    torch=pytest.importorskip('torch')
    pytest.importorskip('demucs_infer')
    path=tmp_path/'unsupported.th'
    from pathlib import PosixPath
    torch.save({'unexpected':PosixPath},path)
    with pytest.raises(ValueError,match='Unsupported.*globals'):
        model._restricted_package(path)


def test_installed_original_checkpoint_loads_restricted_cpu():
    torch=pytest.importorskip('torch')
    pytest.importorskip('demucs_infer')
    if model.installed_htdemucs() is None:
        pytest.skip('Explicitly installed original checkpoint unavailable')
    loaded,manifest=model.load_htdemucs()
    assert not loaded.training
    assert float(loaded.segment) == 7.8
    assert loaded.audio_channels == 2 and loaded.samplerate == 44100
    assert loaded.sources == ['drums','bass','other','vocals']
    assert all(p.device.type == 'cpu' for p in loaded.parameters())
    assert sum(p.numel() for p in loaded.parameters()) == 41984456
    assert torch.get_num_threads() == 2
    assert manifest['sha256'].startswith(model.SHA_PREFIX)
