import pytest

from djai.demo import make_demo


def test_demo_never_overwrites_existing_file(tmp_path):
    path = tmp_path / 'existing.wav'
    path.write_bytes(b'original file remains intact')
    with pytest.raises(FileExistsError):
        make_demo(path)
    assert path.read_bytes() == b'original file remains intact'
