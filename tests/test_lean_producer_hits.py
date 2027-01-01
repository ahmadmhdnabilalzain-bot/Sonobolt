"""The producer's recorded sounds: the packs (fetch, pins, licences) and the one-shot drums. No network, no real audio."""
import hashlib
import io
import json
import zipfile

import pytest

from djai.lean.producer import packs

DATA = b"one recorded hit"


def manifest(tmp_path, **over):
    d = {"pack": "t", "title": "Test", "page": "https://example.org/t", "base": "https://example.org/t/abc/", "license": "CC0-1.0",
         "license_url": "https://example.org/t/LICENSE", "evidence": "CC0.", "credit": "",
         "files": {"kick/a b.wav": {"from": "Bass Drum/a b.wav", "sha256": hashlib.sha256(DATA).hexdigest(), "bytes": len(DATA)}}}
    d.update(over)
    (tmp_path / "pack_t.json").write_text(json.dumps(d))
    return tmp_path / "pack_t.json"


@pytest.fixture
def only(tmp_path, monkeypatch):
    manifest(tmp_path)
    monkeypatch.setattr(packs, "MANIFESTS", tmp_path)
    monkeypatch.setenv(packs.ENV, str(tmp_path / "sounds"))
    packs.packs.cache_clear()
    yield tmp_path
    packs.packs.cache_clear()


def test_fetch_takes_the_recorded_bytes_once_and_writes_the_credits(only):
    asked = []
    got = lambda url: asked.append(url) or DATA
    assert packs.fetch(download=got) == 1 and packs.fetch(download=got) == 0
    assert asked == ["https://example.org/t/abc/Bass%20Drum/a%20b.wav"]
    assert packs.packs()["t"].here("kick/a b.wav") and packs.verify() == []
    assert "CC0-1.0" in (only / "sounds" / "t" / "CREDITS.txt").read_text()


def test_other_bytes_are_refused_and_nothing_is_left(only):
    with pytest.raises(ValueError, match="not the one that was recorded"):
        packs.fetch(download=lambda url: b"something else")
    assert not packs.packs()["t"].here("kick/a b.wav")
    assert packs.verify() == ["t: kick/a b.wav is missing"]


def test_verify_sees_a_changed_file(only):
    packs.fetch(download=lambda url: DATA)
    packs.packs()["t"].path("kick/a b.wav").write_bytes(DATA[::-1])
    assert packs.verify() == ["t: kick/a b.wav is not the recorded file"]


@pytest.mark.parametrize("over,words", [
    (dict(license="CC-BY-NC-4.0"), "is not one of"),
    (dict(license="CC-BY-SA-4.0"), "is not one of"),
    (dict(evidence=""), "own words"),
    (dict(license="CC-BY-4.0"), "credit line"),
    (dict(files={"../x.wav": {"from": "x", "sha256": "0" * 64, "bytes": 1}}), "does not stay inside"),
    (dict(files={"x.wav": {"from": "x"}}), "not pinned"),
])
def test_a_manifest_we_may_not_use_is_refused(tmp_path, over, words):
    with pytest.raises(ValueError, match=words):
        packs.read_pack(manifest(tmp_path, **over))


def test_pin_fills_hash_and_size(tmp_path):
    path = manifest(tmp_path, files={"x.wav": {"from": "x.wav"}})
    assert packs.pin(path, download=lambda url: DATA, folder=tmp_path / "s") == 1
    assert packs.read_pack(path).files["x.wav"].sha256 == hashlib.sha256(DATA).hexdigest()
    assert (tmp_path / "s" / "t" / "x.wav").read_bytes() == DATA


def test_a_member_of_an_archive_is_taken_and_the_archive_asked_once(tmp_path, monkeypatch):
    box = io.BytesIO()
    with zipfile.ZipFile(box, "w") as z:
        z.writestr("Kicks/a.wav", DATA)
        z.writestr("Kicks/b c.wav", DATA[::-1])
    path = manifest(tmp_path, files={"a.wav": {"from": "v/p.zip!Kicks/a.wav"}, "b.wav": {"from": "v/p.zip!Kicks/b c.wav"}})
    asked = []
    got = lambda url: asked.append(url) or box.getvalue()
    assert packs.pin(path, download=got, folder=tmp_path / "pinned") == 2 and len(asked) == 1
    monkeypatch.setattr(packs, "MANIFESTS", tmp_path)
    packs.packs.cache_clear()
    assert packs.fetch(folder=tmp_path / "s", download=got) == 2 and asked[1:] == ["https://example.org/t/abc/v/p.zip"]
    assert (tmp_path / "s" / "t" / "b.wav").read_bytes() == DATA[::-1]
    packs.packs.cache_clear()


def test_every_manifest_in_the_repository_reads():
    packs.packs.cache_clear()
    assert all(p.files for p in packs.packs().values())
    packs.packs.cache_clear()
