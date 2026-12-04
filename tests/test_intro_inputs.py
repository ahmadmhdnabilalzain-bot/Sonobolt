"""tools/stemtrain/intro_inputs.py: upload of the owner's songs to the private draft release. gh is a fake; no network, no real audio."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "stemtrain"))
import intro_inputs as I  # noqa: E402


def songs(folder: Path, names=("b.mp3", "a.WAV", "c.m4a", "d.flac", "e.aiff", "notes.txt", "cover.jpg")):
    for n in names:
        (folder / n).write_bytes(n.encode() * 10)
    return folder


def test_scan_takes_audio_in_name_order_any_format(tmp_path):
    songs(tmp_path)
    assert [p.name for p in I.scan(tmp_path)] == ["a.WAV", "b.mp3", "c.m4a", "d.flac", "e.aiff"]
    empty = tmp_path / "empty"
    empty.mkdir()
    (empty / "x.txt").write_text("no")
    with pytest.raises(SystemExit, match="no audio files"):
        I.scan(empty)
    with pytest.raises(SystemExit, match="not a folder"):
        I.scan(tmp_path / "missing")


def test_a_folder_inside_the_repository_is_refused():
    with pytest.raises(SystemExit, match="inside the repository"):
        I.scan(I.REPO_ROOT / "tools")
    with pytest.raises(SystemExit, match="inside the repository"):
        I.scan(I.REPO_ROOT)


def test_index_orders_new_songs_after_the_existing_ones_and_keeps_known_ids(tmp_path):
    songs(tmp_path, ("a.mp3", "b.mp3"))
    idx, new = I.build_index(None, I.scan(tmp_path))
    assert [(e["order"], e["filename"]) for e in idx["files"]] == [(1, "a.mp3"), (2, "b.mp3")] and len(new) == 2
    assert idx["files"][0]["asset"]["name"] == f"01-{idx['files'][0]['sha256'][:12]}.mp3" and idx["files"][0]["bytes"] == 50
    (tmp_path / "0new.wav").write_bytes(b"fresh" * 10)          # sorts first, still gets the next number
    idx2, new2 = I.build_index(idx, I.scan(tmp_path))
    assert [e["order"] for e in new2] == [3] and new2[0]["filename"] == "0new.wav"
    assert [(e["order"], e["filename"]) for e in idx2["files"][:2]] == [(1, "a.mp3"), (2, "b.mp3")]
    assert I.build_index(idx2, I.scan(tmp_path))[1] == []          # nothing new: nothing to upload


class FakeGh:
    def __init__(self, release=False, index=None):
        self.release, self.index, self.calls, self.uploaded = release, index, [], []

    def __call__(self, cmd, capture_output=True, text=True, check=False):
        self.calls.append(cmd)
        sub = cmd[1:3]
        out, rc = "", 0
        if sub == ["repo", "view"]:
            out = json.dumps({"nameWithOwner": "o/r"})
        elif sub[0] == "api" and "/releases?" in cmd[2]:          # the listing: a draft is found here, `gh release view <tag>` would not show it
            rows = []
            if self.release:
                assets = [{"id": 7, "name": I.INDEX, "state": "uploaded"}] if self.index is not None else []
                rows = [{"tag_name": I.RELEASE, "name": I.RELEASE, "draft": True, "assets": assets}]
            out = json.dumps(rows)
        elif sub[0] == "api" and "/releases/assets/7" in cmd[-1]:
            out = json.dumps(self.index)
        elif sub == ["release", "create"]:
            self.release = True
        elif sub == ["release", "upload"]:
            f = Path(cmd[-1])
            self.uploaded.append((f.name, f.read_bytes()))
        return subprocess.CompletedProcess(cmd, rc, out, "")


def test_upload_creates_a_draft_release_uploads_songs_then_the_index(tmp_path):
    songs(tmp_path, ("a.mp3", "b.m4a"))
    gh = FakeGh()
    idx = I.upload(tmp_path, run=gh)
    create = next(c for c in gh.calls if c[1:3] == ["release", "create"])
    assert "--draft" in create and create[3] == "djai-private-intro-test-inputs"
    names = [n for n, _ in gh.uploaded]
    assert names[-1] == "intro-inputs.json" and sorted(names[:-1]) == sorted(e["asset"]["name"] for e in idx["files"])
    assert all(not n.startswith(("a.", "b.")) for n in names)          # assets carry the order and a hash, not the file name
    sent = json.loads(gh.uploaded[-1][1])
    assert [e["order"] for e in sent["files"]] == [1, 2]
    assert any("--clobber" in c for c in gh.calls if c[1:3] == ["release", "upload"])


def test_second_upload_adds_only_new_songs_and_keeps_numbers(tmp_path):
    songs(tmp_path, ("a.mp3",))
    gh = FakeGh()
    idx = I.upload(tmp_path, run=gh)
    (tmp_path / "z.wav").write_bytes(b"zzz" * 9)
    gh2 = FakeGh(release=True, index=idx)
    idx2 = I.upload(tmp_path, run=gh2)
    assert [e["order"] for e in idx2["files"]] == [1, 2] and len([n for n, _ in gh2.uploaded]) == 2          # one new song + the index
    assert not any(c[1:3] == ["release", "create"] for c in gh2.calls)


def test_dry_run_changes_nothing(tmp_path, capsys):
    songs(tmp_path, ("a.mp3",))
    gh = FakeGh()
    I.upload(tmp_path, dry_run=True, run=gh)
    assert gh.uploaded == [] and not any(c[1:3] in (["release", "create"], ["release", "upload"]) for c in gh.calls)
    assert "dry run" in capsys.readouterr().out
