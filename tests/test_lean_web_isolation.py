"""The "deleted after 24 hours" promise (docs/legal/LEGAL-BRIEF.md 1.6 rows 7-8): jobs share
no files, an expired job leaves no trace of its audio, MVSEP needs an explicit opt-in."""
from __future__ import annotations

import json
import os
import tempfile
import time
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from djai.lean.web import mvsep, retention, stems  # noqa: E402
from djai.lean.web.app import create_app  # noqa: E402
from djai.lean.web.jobs import LeanEngine, Settings  # noqa: E402
from test_lean_web import THREE, FakeEngine, sign_in, FakeSession, critic_report, keep_songs, post, detail, wait_for  # noqa: E402

H = 3600.0
SONGS = THREE[:2]
SONG_MARKER = b"DUR="              # in every fake song's bytes, and copied into its fake stems
LYRIC = "only here the words of the song"


class Clock:
    def __init__(self):
        self.t = time.time()

    def __call__(self):
        return self.t


class ArtefactEngine(FakeEngine):
    """Leaves what the real engine leaves: stems, lyrics, per-deck signals, a report."""

    def separate(self, source, track_dir, duration_s, *, log, progress):
        stems = Path(track_dir) / "stems"
        stems.mkdir()
        (stems / "vocals.wav").write_bytes(Path(source).read_bytes())
        return super().separate(source, track_dir, duration_s, log=log, progress=progress)

    def structure(self, track_dir):
        (Path(track_dir) / "lyrics_ref.json").write_text(json.dumps({"syncedLyrics": LYRIC}))
        return None

    def render(self, songs, work, out):
        rep = super().render(songs, work, out)
        (out / "deck_signals").mkdir()
        (out / "deck_signals" / "01_vocal.npy").write_bytes(SONG_MARKER)
        (out / "deck_tracks.npy").write_bytes(SONG_MARKER)
        (out / "mix_report.md").write_text(LYRIC)
        return rep


def make(tmp_path, engine=None, **kw):
    clock = Clock()
    settings = Settings(data_dir=tmp_path / "data", cleanup_interval_s=0, **kw)
    app = create_app(settings, engine or ArtefactEngine(), clock=clock)
    client = TestClient(app)
    sign_in(client)
    return client, app.state.manager, clock


def run_job(client):
    jid = post(client, SONGS).json()["id"]
    assert wait_for(client, jid, lambda j: j["status"] != "queued" and j["status"] != "running")["status"] == "done"
    return jid


def files_of(job_dir: Path) -> list[Path]:
    return [p for p in job_dir.rglob("*") if p.is_file()]


def test_two_jobs_with_the_same_song_share_no_files(tmp_path, monkeypatch):
    monkeypatch.setattr(retention, "delete_songs", keep_songs)     # compare the working files
    eng = ArtefactEngine()
    client, mgr, _ = make(tmp_path, eng)
    with client:
        a, b = mgr.job_dir(run_job(client)), mgr.job_dir(run_job(client))
    assert len(eng.separated) == 4 and len(eng.analyzed) == 4      # nothing reused
    assert not (mgr.data / "cache").exists()
    for jd in (a, b):
        assert not [p for p in jd.rglob("*") if p.is_symlink()]
        assert (jd / "work" / "tracks" / "01" / "stems" / "vocals.wav").is_file()
        assert (jd / "work" / "tracks" / "01" / "lyrics_ref.json").is_file()
        rec = json.loads((jd / "work" / "tracks" / "01" / "analysis.json").read_text())
        assert Path(rec["source"]["path"]).is_relative_to(jd)
    inodes = [{(p.stat().st_dev, p.stat().st_ino) for p in files_of(jd)} for jd in (a, b)]
    assert inodes[0] and not inodes[0] & inodes[1]


def test_expiring_one_job_leaves_no_trace_of_its_audio_while_the_other_still_works(tmp_path):
    client, mgr, clock = make(tmp_path)
    with client:
        old = run_job(client)
        clock.t += 12 * H
        new = run_job(client)
        old_dir, new_dir = mgr.job_dir(old), mgr.job_dir(new)
        wait_for(client, new, lambda j: j.get("songs_deleted_at"))          # "done" comes a moment before it
        (old_dir / "error.txt").write_text(LYRIC)
        before = {p.relative_to(new_dir) for p in files_of(new_dir)}

        clock.t += 12 * H
        assert mgr.cleanup_expired() == [old]

        left = sorted(p.relative_to(old_dir).as_posix() for p in files_of(old_dir))
        assert left == ["attestation.json", "job.json", "out/mix_report.json", "out/set_plan.json"]
        for p in files_of(old_dir):
            data = p.read_bytes()
            assert SONG_MARKER not in data and LYRIC.encode() not in data
        kept = json.loads((old_dir / "job.json").read_text())
        assert all("sha256" not in s for s in kept["songs"]) and kept["result"]["tracklist"]
        assert client.get(f"/api/jobs/{old}/mix.mp3").status_code == 410
        assert client.get(f"/api/jobs/{old}/invoice").status_code == 200

        assert before == {p.relative_to(new_dir) for p in files_of(new_dir)}
        assert client.get(f"/api/jobs/{new}/mix.mp3").status_code == 200


def test_mvsep_is_not_used_by_default_even_with_a_key(tmp_path, monkeypatch):
    used = []

    class Client:
        def __init__(self, key):
            used.append(key)

        def fetch_stems(self, source, dest, duration_s, **kw):
            return dest

    def local(source, track_dir, duration_s, *, log, progress):
        used.append("local")
        return {"stems": "local", "mvsep_dir": None}

    monkeypatch.setattr(mvsep, "MvsepClient", Client)
    monkeypatch.setitem(stems.BACKENDS, "local", local)
    monkeypatch.setenv("MVSEP_API_KEY", "a-key")
    monkeypatch.delenv("MVSEP_ENABLED", raising=False)

    def separate():
        return LeanEngine().separate(tmp_path / "s.mp3", tmp_path, 200.0, log=lambda m: None,
                                     progress=lambda f: None)

    assert separate() == {"stems": "local", "mvsep_dir": None} and used == ["local"]
    client, _, _ = make(tmp_path)
    with client:
        used.clear()
        monkeypatch.setenv("MVSEP_ENABLED", "1")                   # the opt-in, and only it, turns it on
        assert separate()["stems"] == "mvsep" and used == ["a-key"]


def test_held_mix_nobody_decides_on_is_declined_and_deleted(tmp_path):
    eng = ArtefactEngine(critique=critic_report(1.0, "reject"))
    client, mgr, clock = make(tmp_path, eng)
    with client:
        jid = post(client, SONGS).json()["id"]
        wait_for(client, jid, lambda j: j["status"] == "review")
        clock.t += 23 * H
        assert mgr.cleanup_expired() == []
        clock.t += 1 * H
        assert mgr.cleanup_expired() == [jid]
        j = detail(client, jid)
        assert j["status"] == "failed" and j["audio_deleted"]
        assert client.get(f"/api/jobs/{jid}/invoice").json()["status"] == "void"
        assert not (mgr.job_dir(jid) / "uploads").exists()


def test_a_file_that_cannot_be_deleted_is_retried_not_reported_as_deleted(tmp_path, monkeypatch):
    client, mgr, clock = make(tmp_path)
    with client:
        jid = run_job(client)
        clock.t += 48 * H
        real = retention._remove

        def locked(p):
            raise PermissionError(p)

        monkeypatch.setattr(retention, "_remove", locked)
        assert mgr.cleanup_expired() == []
        assert not detail(client, jid)["audio_deleted"]
        monkeypatch.setattr(retention, "_remove", real)
        assert mgr.cleanup_expired() == [jid]
        assert not (mgr.job_dir(jid) / "out" / "mix.mp3").exists()


def test_the_mvsep_upload_copy_is_in_a_folder_the_sweep_knows(tmp_path, monkeypatch):
    seen = []
    source = tmp_path / "big.wav"
    source.write_bytes(b"x")
    client = mvsep.MvsepClient("key", session=FakeSession(), sleep=lambda s: None)
    monkeypatch.setattr(mvsep, "MAX_UPLOAD_BYTES", 0)
    monkeypatch.setattr(mvsep.subprocess, "run", lambda cmd, check: Path(cmd[-1]).write_bytes(b"ID3"))
    monkeypatch.setattr(client, "create", lambda audio: seen.append(audio.parent.name) or "abc123.mp3")
    client.fetch_stems(source, tmp_path / "stems", 200)
    assert seen[0].startswith("mvsep_")


def test_what_no_job_record_covers_goes_after_24_hours(tmp_path, monkeypatch):
    client, mgr, _ = make(tmp_path)
    temp = tmp_path / "temp"
    temp.mkdir()
    old = time.time() - 49 * H
    with client:
        monkeypatch.setattr(tempfile, "tempdir", str(temp))          # after start, which points it at DATA_DIR/tmp
        stale = [mgr.jobs_dir / ("a" * 32), mgr.data / "cache", temp / "ears_killed", temp / "mvsep_killed"]
        fresh = [mgr.jobs_dir / ("b" * 32), temp / "ears_running", temp / "mvsep_running"]
        for d in stale + fresh:
            d.mkdir()
            (d / "song.wav").write_bytes(SONG_MARKER)
        for d in stale:
            os.utime(d, (old, old))
        jid = run_job(client)
        mgr.cleanup_expired()
        assert not any(d.exists() for d in stale)
        assert all(d.exists() for d in fresh) and mgr.job_dir(jid).exists()
