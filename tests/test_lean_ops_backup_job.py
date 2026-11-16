"""The nightly backup entry point (tools/ops/backup_job.py): fake store, real `age` round trip."""
import io
import shutil
import subprocess
import sys
import tarfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.ops import backup_job  # noqa: E402

needs_age = pytest.mark.skipif(not (shutil.which("age") and shutil.which("age-keygen")), reason="age not installed")


class FakeStore:
    def __init__(self):
        self.blobs, self.fail = {}, False

    def put(self, name, data):
        if self.fail:
            raise backup_job.BackupError("upload failed")
        self.blobs[name] = data

    def list(self):
        return list(self.blobs) + ["other-file.txt"]

    def delete(self, name):
        del self.blobs[name]


@pytest.fixture
def data(tmp_path):
    d = tmp_path / "djai"
    (d / "accounts").mkdir(parents=True)
    (d / "accounts" / "accounts.json").write_text('{"accounts": {}}')
    (d / "orders.jsonl").write_text('{"a": 1}\n')
    (d / "uploads").mkdir()
    (d / "uploads" / "song.wav").write_bytes(b"RIFF\x24\0\0\0WAVEfmt " + b"\0" * 40)
    return d


def keypair(tmp_path):
    key = tmp_path / "k.txt"
    out = subprocess.run(["age-keygen", "-o", str(key)], capture_output=True, text=True, check=True)
    return key, (out.stderr + out.stdout).split("Public key:")[1].split()[0]


def test_unset_recipient_is_off(capsys):
    assert backup_job.main({}) == 0
    assert capsys.readouterr().out.strip() == "backups off"


@needs_age
def test_round_trip_records_only_and_prune(tmp_path, data):
    key, pub = keypair(tmp_path)
    store, t0 = FakeStore(), datetime(2026, 11, 1, tzinfo=timezone.utc)
    env = {"DJAI_BACKUP_AGE_RECIPIENT": pub, "DJAI_DATA": str(data), "DJAI_BACKUP_KEEP": "3"}
    for i in range(5):
        msg = backup_job.run(env, store, t0 + timedelta(days=i))
    assert "backup ok" in msg and "\n" not in msg
    assert sorted(store.blobs) == [backup_job.blob_name(t0 + timedelta(days=i)) for i in (2, 3, 4)]
    sealed = store.blobs[backup_job.blob_name(t0 + timedelta(days=4))]
    assert b"accounts" not in sealed
    plain = subprocess.run(["age", "-d", "-i", str(key)], input=sealed, capture_output=True, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(plain), mode="r:gz") as tar:
        assert sorted(tar.getnames()) == ["accounts/accounts.json", "orders.jsonl"]


@needs_age
def test_upload_failure_exits_nonzero(tmp_path, data, monkeypatch, capsys):
    _, pub = keypair(tmp_path)
    store = FakeStore()
    store.fail = True
    monkeypatch.setattr(backup_job, "AzureBlobStore", lambda *a, **k: store)
    env = {"DJAI_BACKUP_AGE_RECIPIENT": pub, "DJAI_DATA": str(data)}
    assert backup_job.main(env) == 1
    assert "FAILED" in capsys.readouterr().err


def test_bad_recipient_and_private_key_refused(data):
    for bad in ("AGE-SECRET-KEY-1ABC", "notakey"):
        with pytest.raises(backup_job.BackupError):
            backup_job.run({"DJAI_BACKUP_AGE_RECIPIENT": bad, "DJAI_DATA": str(data)}, FakeStore())


def test_audio_in_records_stops_run(tmp_path, data):
    (data / "orders.jsonl").write_bytes(b"ID3\x04" + b"\0" * 40)
    store = FakeStore()
    assert backup_job.main({"DJAI_BACKUP_AGE_RECIPIENT": "age1xyz", "DJAI_DATA": str(data)}) == 1
    assert not store.blobs


def test_missing_account_fails(data, capsys):
    assert backup_job.main({"DJAI_BACKUP_AGE_RECIPIENT": "age1xyz", "DJAI_DATA": str(data)}) == 1


def test_prune_touches_only_own_names():
    s = FakeStore()
    s.blobs = {backup_job.blob_name(datetime(2026, 1, d, tzinfo=timezone.utc)): b"x" for d in (1, 2, 3)}
    assert len(backup_job.prune(s, 1)) == 2 and len(s.blobs) == 1
