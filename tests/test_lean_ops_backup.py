"""The records-only backup (tools/ops/backup.py) and its restore (tools/ops/restore.py).

The point of these tests: no song, stem or mix can enter an archive, and none can come out of one, whatever the data
folder holds and whatever an archive claims (docs/legal/DELETION-PROOF.md 2.3; Terms 9.4). The audio test below is
written independently of the tool: its own list of extensions and signatures, applied to every byte of every member.
"""
import io
import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

OPS = Path(__file__).resolve().parents[1] / "tools" / "ops"
sys.path.insert(0, str(OPS))
import backup  # noqa: E402
import restore  # noqa: E402

JOB = "0123456789abcdef0123456789abcdef"
AUDIO = {"mp3": b"ID3\x04\x00" + b"\0" * 40, "flac": b"fLaC" + b"\0" * 40,
         "wav": b"RIFF\x24\0\0\0WAVEfmt " + b"\0" * 40, "ogg": b"OggS" + b"\0" * 40,
         "m4a": b"\0\0\0\x20ftypM4A " + b"\0" * 40, "mpeg": b"\xff\xfb\x90\x00" + b"\0" * 40}
RECORDS = {
    "invoices/DJAI-2026-000001.json": b'{"number": "DJAI-2026-000001"}',
    f"jobs/{JOB}/job.json": b'{"id": "x", "status": "done"}',
    f"jobs/{JOB}/attestation.json": b'{"files_sha256": []}',
    "accounts/accounts.json": b'{"accounts": {}, "sessions": {}}',
    "accounts/signups.jsonl": b'{"seq": 1}\n',
    "deletions.jsonl": b'{"seq": 1}\n{"seq": 2}\n',
    "notices.jsonl": b"", "strikes.jsonl": b'{"a": 1}\n', "blocklist.jsonl": b'{"b": 2}\n',
    "audits/2026-11-09.json": b'{"audio_files": 0}',
}
AUDIO_FILES = [                              # everything the app keeps audio in, plus renamed audio
    f"jobs/{JOB}/uploads/song.mp3", f"jobs/{JOB}/songs/01.mp3", f"jobs/{JOB}/out/mix.mp3",
    f"jobs/{JOB}/out/mix_report.json", f"jobs/{JOB}/work/tracks/01/stems/vocals.wav",
    f"jobs/{JOB}/work/critic/report.json", "tmp/scratch.npy", "cache/abc/stems/drums.wav",
    "models/stems/weights.ckpt", f"jobs/{JOB}/out/renamed.dat", "stray.flac", "worker.lock", "ip_salt.key"]


def _is_audio(name: str, blob: bytes) -> bool:          # independent of tools/ops/backup.py
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    return (ext in {"mp3", "wav", "flac", "m4a", "mp4", "aac", "ogg", "opus", "npy", "npz", "aiff", "webm"}
            or blob[:3] == b"ID3" or blob[:4] in (b"fLaC", b"OggS") or blob[8:12] == b"WAVE"
            or blob[4:8] == b"ftyp" or (blob[:1] == b"\xff" and blob[1:2] and blob[1] & 0xE0 == 0xE0))


def _write(root: Path, rel: str, blob: bytes) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(blob)


@pytest.fixture()
def data(tmp_path):
    d = tmp_path / "data"
    for rel, blob in RECORDS.items():
        _write(d, rel, blob)
    for i, rel in enumerate(AUDIO_FILES):
        _write(d, rel, list(AUDIO.values())[i % len(AUDIO)] if not rel.endswith(".json") else b'{"lyrics": "la la"}')
    return d


def _archive(data: Path) -> bytes:
    buf = io.BytesIO()
    backup.make(data, buf)
    return buf.getvalue()


def _members(archive: bytes) -> dict[str, bytes]:
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        return {m.name: tar.extractfile(m).read() for m in tar if m.isfile()}


def test_archive_holds_exactly_the_records_and_no_audio(data):
    got = _members(_archive(data))
    assert set(got) == set(RECORDS)
    for name, blob in got.items():
        assert not _is_audio(name, blob), name
        assert blob == RECORDS[name] or name.endswith(".jsonl")


def test_every_kind_of_audio_is_kept_out(data):
    names = set(_members(_archive(data)))
    for rel in AUDIO_FILES:
        assert rel not in names, rel


def test_a_record_that_is_really_audio_stops_the_run_before_any_output(data):
    for kind, head in AUDIO.items():
        _write(data, f"jobs/{JOB}/job.json", head + b'{"id": "x"}')
        buf = io.BytesIO()
        with pytest.raises(SystemExit, match="looks like audio"):
            backup.make(data, buf)
        assert buf.getvalue() == b"", kind          # nothing reached the pipe, so nothing reaches the off-site copy


def test_a_symlink_to_audio_is_not_followed(data):
    try:
        os.symlink(data / f"jobs/{JOB}/out/mix.mp3", data / "invoices" / "evil.json")
    except (OSError, NotImplementedError):
        pytest.skip("no symlinks here")
    assert "invoices/evil.json" not in _members(_archive(data))


def test_a_jsonl_line_still_being_written_is_cut(data):
    _write(data, "deletions.jsonl", b'{"seq": 1}\n{"seq": 2}\n{"seq": 3, "par')
    assert _members(_archive(data))["deletions.jsonl"] == b'{"seq": 1}\n{"seq": 2}\n'


def test_restore_gives_back_the_same_records(data, tmp_path):
    out = tmp_path / "restored"
    n = restore.restore(io.BytesIO(_archive(data)), out)
    assert n == len(RECORDS)
    files = {p.relative_to(out).as_posix(): p.read_bytes() for p in out.rglob("*") if p.is_file()}
    assert set(files) == set(RECORDS)
    assert all(not _is_audio(k, v) for k, v in files.items())
    assert files["invoices/DJAI-2026-000001.json"] == RECORDS["invoices/DJAI-2026-000001.json"]


def test_restore_needs_an_empty_folder_unless_forced(data, tmp_path):
    out = tmp_path / "restored"
    arc = _archive(data)
    restore.restore(io.BytesIO(arc), out)
    (out / "notices.jsonl").write_bytes(b"newer\n")
    with pytest.raises(SystemExit, match="not empty"):
        restore.restore(io.BytesIO(arc), out)
    assert (out / "notices.jsonl").read_bytes() == b"newer\n"
    restore.restore(io.BytesIO(arc), out, force=True)
    assert (out / "notices.jsonl").read_bytes() == RECORDS["notices.jsonl"]
    assert not list(out.glob(".restore-*"))          # no temporary file left behind


def _link(link: Path, to: Path) -> None:
    try:
        os.symlink(to, link, target_is_directory=to.is_dir())
    except (OSError, NotImplementedError):
        pytest.skip("no symbolic links here")


def test_restore_refuses_a_symlinked_folder_in_the_target(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    out = tmp_path / "restored"
    out.mkdir()
    _link(out / "invoices", outside)
    with pytest.raises(SystemExit, match="symbolic link"):
        restore.restore(_tar(("notices.jsonl", b'{"a": 1}\n', tarfile.REGTYPE),
                             ("invoices/a.json", b"{}", tarfile.REGTYPE)), out, force=True)
    assert not list(outside.iterdir())          # nothing written through the link
    assert not (out / "notices.jsonl").exists()          # and nothing else either


def test_restore_never_writes_through_a_planted_file_link(tmp_path):
    victim = tmp_path / "victim.txt"
    victim.write_text("keep")
    out = tmp_path / "restored"
    out.mkdir()
    _link(out / "notices.jsonl", victim)
    with pytest.raises(SystemExit, match="symbolic link"):
        restore.restore(_tar(("notices.jsonl", b'{"a": 1}\n', tarfile.REGTYPE)), out, force=True)
    assert victim.read_text() == "keep"


def test_restore_refuses_a_symlinked_target(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    out = tmp_path / "restored"
    _link(out, real)
    with pytest.raises(SystemExit, match="symbolic link"):
        restore.restore(_tar(("notices.jsonl", b'{"a": 1}\n', tarfile.REGTYPE)), out)
    assert not list(real.iterdir())


@pytest.mark.parametrize("name", ["invoices\\..\\..\\x.jsonl", "C:/x.jsonl", "x:y.jsonl", "a\0b.jsonl",
                                  "invoices//../../x.json", "./../x.jsonl"])
def test_restore_refuses_separators_drives_and_dotdot(tmp_path, name):
    with pytest.raises(SystemExit, match="refused"):
        restore.restore(_tar((name, b'{"a": 1}\n', tarfile.REGTYPE)), tmp_path / "restored")
    assert not (tmp_path / "x.jsonl").exists()


def test_backup_skips_a_file_swapped_for_a_link_after_the_check(data, monkeypatch):
    victim = data / f"jobs/{JOB}/out/mix.mp3"          # real audio, on the other end of the link
    try:
        os.symlink(victim, data / "invoices" / "swapped.json")
    except (OSError, NotImplementedError):
        pytest.skip("no symbolic links here")
    if not hasattr(os, "O_NOFOLLOW"):
        pytest.skip("no O_NOFOLLOW on this system")
    monkeypatch.setattr(Path, "is_symlink", lambda self: False)          # the early check lost the race
    names = set(_members(_archive(data)))          # followed, it would stop the run: the target is audio
    assert "invoices/swapped.json" not in names and names == set(RECORDS)


def _tar(*members: tuple[str, bytes, bytes]) -> io.BytesIO:          # (name, content, type)
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, blob, kind in members:
            info = tarfile.TarInfo(name)
            info.size = len(blob) if kind == tarfile.REGTYPE else 0
            info.type = kind
            if kind == tarfile.SYMTYPE:
                info.linkname = "/etc/passwd"
            tar.addfile(info, io.BytesIO(blob) if kind == tarfile.REGTYPE else None)
    buf.seek(0)
    return buf


@pytest.mark.parametrize("name,blob,kind", [
    ("../evil.json", b"{}", tarfile.REGTYPE),
    ("/etc/cron.d/x.jsonl", b'{"a": 1}\n', tarfile.REGTYPE),
    ("invoices/../../evil.json", b"{}", tarfile.REGTYPE),
    (f"jobs/{JOB}/out/mix.mp3", AUDIO["mp3"], tarfile.REGTYPE),
    (f"jobs/{JOB}/uploads/song.flac", AUDIO["flac"], tarfile.REGTYPE),
    (f"jobs/{JOB}/work/stems/vocals.wav", AUDIO["wav"], tarfile.REGTYPE),
    ("notes.txt", b"hello", tarfile.REGTYPE),
    ("invoices/link.json", b"", tarfile.SYMTYPE),
    ("invoices/dir.json", b"", tarfile.DIRTYPE),
    (f"jobs/{JOB}/job.json", AUDIO["flac"] + b"{}", tarfile.REGTYPE),
    ("deletions.jsonl", AUDIO["mp3"], tarfile.REGTYPE),
])
def test_restore_refuses_a_hostile_archive_and_writes_nothing(tmp_path, name, blob, kind):
    out = tmp_path / "restored"
    good = ("invoices/ok.json", b"{}", tarfile.REGTYPE)
    with pytest.raises(SystemExit, match="refused"):
        restore.restore(_tar(good, (name, blob, kind)), out)
    assert not out.exists() or not any(out.rglob("*"))          # not even the good member before it
    assert not (tmp_path / "evil.json").exists()


def test_command_line_round_trip_through_pipes(data, tmp_path):
    out = tmp_path / "restored"
    made = subprocess.run([sys.executable, str(OPS / "backup.py"), "make", str(data)], capture_output=True, check=True)
    subprocess.run([sys.executable, str(OPS / "restore.py"), str(out)], input=made.stdout, capture_output=True, check=True)
    assert {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()} == set(RECORDS)
    listed = subprocess.run([sys.executable, str(OPS / "backup.py"), "list"], input=made.stdout,
                            capture_output=True, check=True).stdout.decode().split()
    assert set(listed) == set(RECORDS)


def test_command_line_refuses_audio_and_emits_nothing(data):
    _write(data, f"jobs/{JOB}/attestation.json", AUDIO["wav"])
    r = subprocess.run([sys.executable, str(OPS / "backup.py"), "make", str(data)], capture_output=True)
    assert r.returncode != 0 and r.stdout == b"" and b"looks like audio" in r.stderr


def test_a_renamed_song_with_no_known_signature_cannot_pass_as_job_json(data):
    _write(data, f"jobs/{JOB}/job.json", bytes(range(1, 256)) * 8)          # no ID3, no fLaC: only not-JSON gives it away
    buf = io.BytesIO()
    with pytest.raises(SystemExit, match="not valid JSON"):
        backup.make(data, buf)
    assert buf.getvalue() == b""


def test_a_bad_line_in_a_log_stops_the_backup(data):
    _write(data, "strikes.jsonl", b'{"a": 1}\nnot json\n')
    with pytest.raises(SystemExit, match="not valid JSON"):
        backup.make(data, io.BytesIO())


def test_a_record_over_the_size_cap_stops_the_backup(data, monkeypatch):
    monkeypatch.setattr(backup, "MAX_JSON", 20)
    with pytest.raises(SystemExit, match="over the cap"):
        backup.make(data, io.BytesIO())


def test_restore_refuses_a_member_that_is_not_json(tmp_path):
    out = tmp_path / "restored"
    with pytest.raises(SystemExit, match="not valid JSON"):
        restore.restore(_tar((f"jobs/{JOB}/job.json", bytes(range(1, 256)) * 8, tarfile.REGTYPE)), out)
    assert not out.exists()


def test_restore_caps_the_member_count_and_the_total_size(tmp_path, monkeypatch):
    three = [(f"invoices/{i}.json", b"{}", tarfile.REGTYPE) for i in range(3)]
    monkeypatch.setattr(restore, "MAX_MEMBERS", 2)
    with pytest.raises(SystemExit, match="oversized"):
        restore.restore(_tar(*three), tmp_path / "a")
    monkeypatch.setattr(restore, "MAX_MEMBERS", 10)
    monkeypatch.setattr(restore, "MAX_TOTAL", 5)
    with pytest.raises(SystemExit, match="oversized"):
        restore.restore(_tar(*three), tmp_path / "b")
    assert not (tmp_path / "a").exists() and not (tmp_path / "b").exists()


def test_restore_refuses_when_a_destination_is_a_folder(tmp_path):
    out = tmp_path / "restored"
    (out / "notices.jsonl").mkdir(parents=True)
    with pytest.raises(SystemExit, match="folder"):
        restore.restore(_tar(("invoices/a.json", b"{}", tarfile.REGTYPE), ("notices.jsonl", b'{"a": 1}\n', tarfile.REGTYPE)),
                        out, force=True)
    assert not (out / "invoices").exists()


def test_line_separator_characters_inside_a_json_string_do_not_stop_the_backup(data, tmp_path):
    odd = "a b c\x0bd\x0ce\x1cf\x1dg\x1eh\x85i"          # str.splitlines() would cut a line at each of these
    line = (json.dumps({"title": odd}, ensure_ascii=False) + "\n").encode("utf-8")
    _write(data, "notices.jsonl", line + line)
    _write(data, f"jobs/{JOB}/job.json", json.dumps({"title": odd}, ensure_ascii=False).encode("utf-8"))
    got = _members(_archive(data))
    assert got["notices.jsonl"] == line + line
    out = tmp_path / "restored"
    restore.restore(io.BytesIO(_archive(data)), out)
    assert (out / "notices.jsonl").read_bytes() == line + line
