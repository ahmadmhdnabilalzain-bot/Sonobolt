"""DJAI-157: customers' songs and stems are deleted when the mix is ready; the mix stays for its link.

Real files in temp folders, and real kills: every proof lists the job's folder. What it does not show:
deletion removes files from storage, it does not overwrite the disk (Terms 9.4)."""
from __future__ import annotations

import gc
import json
import logging
import os
import subprocess
import sys
import textwrap
import threading
import time
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from djai.lean.web import jobs, retention  # noqa: E402
from djai.lean.web.app import create_app  # noqa: E402
from djai.lean.web.jobs import JobManager, LeanEngine, Settings  # noqa: E402
from test_lean_web import THREE, FakeEngine, sign_in, critic_report, detail, post, wait_for  # noqa: E402
from test_lean_web_flow import emails, link_path  # noqa: E402

H = 3600.0
TOKEN = "s3cret"
RECORDS = ["attestation.json", "job.json", "out/mix_report.json", "out/set_plan.json"]
READY = sorted([*RECORDS, "out/mix.mp3"])
SECRET_NAME = "Alpha"          # in THREE's file names; no log line may hold it


class Clock:
    def __init__(self):
        self.t = time.time()

    def __call__(self):
        return self.t


def leave_scratch(out: Path) -> None:
    """All a real render leaves in out/ (``mix.render``, ``cli.render_songs``, ``revise_loop``)."""
    for d in ("decks", "deck_signals", "_deck_cache", "round_1"):
        (out / d).mkdir(exist_ok=True)
    np.save(out / "decks" / "01_01_mix.npy", np.zeros((64, 2), np.float32))
    np.save(out / "deck_signals" / "01_vocal.npy", np.zeros(64, np.float32))
    np.save(out / "_deck_cache" / "abc_mix.npy", np.zeros(64, np.float32))
    np.save(out / "vocal_tracks.npy", np.zeros((2, 64), np.float32))
    np.save(out / "deck_tracks.npy", np.zeros((2, 64), np.float32))
    np.savez(out / "deck_envelopes.npz", starts=np.zeros(2))
    (out / "round_1" / "critique.json").write_text("{}")
    (out / "prepared_1_01.wav").write_bytes(b"RIFF")
    (out / "deck_spans.json").write_text("{}")
    (out / "critique.md").write_text("words of the song")
    (out / "revise_log.json").write_text(json.dumps({"best_round": 0, "rounds": [{"score": 9.6}]}))


class RealFilesEngine(FakeEngine):
    """Leaves the real engine's files, and checks at each step that what it needs is still there."""

    def __init__(self, fail_first_render=False, **kw):
        super().__init__(**kw)
        self.fail_first_render = fail_first_render
        self.renders = 0

    def separate(self, source, track_dir, duration_s, *, log, progress):
        stems = Path(track_dir) / "stems" / "htdemucs" / "01"
        stems.mkdir(parents=True, exist_ok=True)
        for name in ("drums", "bass", "other", "vocals"):
            (stems / f"{name}.wav").write_bytes(Path(source).read_bytes())
        (Path(track_dir) / "beats.json").write_text("[]")
        (Path(track_dir) / "lyrics_ref.json").write_text('{"syncedLyrics": "words of the song"}')
        return super().separate(source, track_dir, duration_s, log=log, progress=progress)

    def render(self, songs, work, out):
        self.renders += 1
        for s in songs:                    # revise rounds and retries re-read all of these
            assert Path(s).is_file()
            assert (Path(work) / Path(s).stem / "stems" / "htdemucs" / "01" / "vocals.wav").is_file()
        if self.renders == 1 and self.fail_first_render:
            raise RuntimeError("a transient failure")
        rep = super().render(songs, work, out)
        leave_scratch(Path(out))
        return rep

    def critique(self, out, work_dirs):
        assert (Path(out) / "vocal_tracks.npy").is_file() and (Path(out).parent / "uploads").is_dir()
        return super().critique(out, work_dirs)


def make(tmp_path, engine=None, clock=None, **kw):
    settings = Settings(data_dir=tmp_path / "data", cleanup_interval_s=0, admin_token=TOKEN, **kw)
    clock = clock or Clock()
    app = create_app(settings, engine or RealFilesEngine(), clock=clock)
    client = TestClient(app)
    sign_in(client)
    return client, app.state.manager, clock


def listing(job_dir: Path) -> list[str]:
    return sorted(p.relative_to(job_dir).as_posix() for p in job_dir.rglob("*") if p.is_file())


def settled(j):
    return j["status"] in ("done", "failed", "review")


def worker_done(client, jid):
    """The worker deletes just after the job reports its end, and only then lets go of it."""
    mgr = client.app.state.manager
    while mgr.current == jid:
        time.sleep(0.01)


def run_to_end(client, files=THREE[:2]):
    jid = post(client, files).json()["id"]
    j = wait_for(client, jid, settled)
    worker_done(client, jid)
    return jid, j


def review(client, jid, approve):
    return client.post(f"/api/admin/jobs/{jid}/review", json={"approve": approve}, headers={"X-Admin-Token": TOKEN})


# ---------------------------------------------------------------- ready

def test_at_ready_only_the_mix_and_the_records_are_left_then_the_mix_goes_at_24_hours(tmp_path):
    client, mgr, clock = make(tmp_path)
    with client:
        jid, j = run_to_end(client)
        assert j["status"] == "done"
        jd = mgr.job_dir(jid)
        assert listing(jd) == READY
        assert sorted(p.name for p in jd.iterdir()) == ["attestation.json", "job.json", "out"]
        assert client.get(j["result"]["download_url"]).status_code == 200          # the link still works
        clock.t += 23.9 * H
        assert mgr.cleanup_expired() == []
        assert listing(jd) == READY
        clock.t += 0.2 * H
        assert mgr.cleanup_expired() == [jid]
        assert listing(jd) == RECORDS
        assert client.get(j["result"]["download_url"]).status_code == 410


def test_zip_contents_go_too(tmp_path):
    import io
    import zipfile
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in THREE[:2]:
            z.writestr(f"album/{name}", data)
    client, mgr, _ = make(tmp_path)
    with client:
        jid, j = run_to_end(client, [("songs.zip", buf.getvalue())])
        assert j["status"] == "done" and listing(mgr.job_dir(jid)) == READY


def test_the_critic_and_a_retried_render_still_have_everything(tmp_path):
    eng = RealFilesEngine(fail_first_render=True)          # asserts its inputs, so a missing file fails the job
    client, mgr, _ = make(tmp_path, eng)
    with client:
        jid, j = run_to_end(client)
    assert j["status"] == "done" and eng.renders == 2 and len(eng.critiqued) == 1
    assert listing(mgr.job_dir(jid)) == READY


def test_an_unreadable_mix_is_not_ready_and_never_delivered(tmp_path):
    class Unreadable(RealFilesEngine):
        def verify_mix(self, mix, duration_s):
            raise ValueError("not a readable audio file")

    client, mgr, _ = make(tmp_path, Unreadable())
    with client:
        jid, j = run_to_end(client)
        assert j["status"] == "failed" and "readable" in j["error"]
        assert client.get(f"/api/jobs/{jid}/invoice").json()["status"] == "void"
        assert not any(p.endswith(".mp3") for p in listing(mgr.job_dir(jid)))


def test_an_empty_mix_is_not_ready(tmp_path):
    class Empty(RealFilesEngine):
        def render(self, songs, work, out):
            rep = super().render(songs, work, out)
            (Path(out) / "mix.mp3").write_bytes(b"")
            return rep

    client, _, _ = make(tmp_path, Empty())
    with client:
        _, j = run_to_end(client)
    assert j["status"] == "failed"


@pytest.mark.skipif(not __import__("shutil").which("ffmpeg"), reason="needs ffmpeg")
def test_lean_engine_verifies_a_real_mp3_and_its_length(tmp_path):
    mp3 = tmp_path / "mix.mp3"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=60", "-b:a", "128k",
                    str(mp3)], check=True)
    eng = LeanEngine(0)
    eng.verify_mix(mp3, 60.0)
    eng.verify_mix(mp3, None)
    with pytest.raises(ValueError):
        eng.verify_mix(mp3, 120.0)                         # shorter than the render reports
    (tmp_path / "bad.mp3").write_bytes(b"ID3 not audio" * 100)
    with pytest.raises(ValueError):
        eng.verify_mix(tmp_path / "bad.mp3", 60.0)


def test_debug_flag_keeps_the_scratch_but_never_the_songs(tmp_path):
    client, mgr, clock = make(tmp_path, keep_intermediate=True)
    with client:
        jid, _ = run_to_end(client)
        jd = mgr.job_dir(jid)
        assert (jd / "out" / "decks").is_dir() and not (jd / "uploads").exists() and not (jd / "work").exists()
        clock.t += 25 * H
        assert mgr.cleanup_expired() == [jid]
        assert listing(jd) == RECORDS


# ---------------------------------------------------------------- failure

def test_failure_deletes_the_audio_at_once_and_the_customer_still_sees_why(tmp_path):
    class Broken(RealFilesEngine):
        def render(self, songs, work, out):
            super().render(songs, work, out)
            raise RuntimeError(f"engine text about {songs[0].name}")

    client, mgr, clock = make(tmp_path, Broken())
    with client:
        jid, j = run_to_end(client)
        jd = mgr.job_dir(jid)
        assert j["status"] == "failed" and not j["expired"]
        assert listing(jd) == sorted(["attestation.json", "error.txt", "job.json", "out/set_plan.json",
                                      "out/mix_report.json"])
        assert client.get(f"/api/jobs/{jid}").json()["message"]
        clock.t += 25 * H
        assert mgr.cleanup_expired() == [jid]
        assert "error.txt" not in listing(jd)


def test_undelivered_mix_goes_at_the_mail_cap(tmp_path, monkeypatch):
    from djai.lean.web import mail

    def down(settings, msg):
        raise OSError("mail is down")

    monkeypatch.setattr(mail, "transport", down)
    client, mgr, clock = make(tmp_path, mail_dryrun=tmp_path / "m.jsonl")
    with client:
        jid, j = run_to_end(client)
        assert j["status"] == "done" and listing(mgr.job_dir(jid)) == READY          # held while mail retries
        clock.t += 73 * H
        mgr.cleanup_expired()
        assert listing(mgr.job_dir(jid)) == RECORDS


# ---------------------------------------------------------------- withdrawal

class Gated(RealFilesEngine):
    def __init__(self, **kw):
        super().__init__(gate=threading.Event(), **kw)


def test_withdrawing_a_waiting_order_deletes_at_once(tmp_path):
    eng = Gated()
    client, mgr, _ = make(tmp_path, eng)
    with client:
        first = post(client, THREE[:2]).json()["id"]
        waiting = post(client, THREE[1:]).json()["id"]
        wait_for(client, first, lambda j: j["stage"] == "rendering")
        assert client.post(f"/api/jobs/{waiting}/withdraw").status_code == 200
        assert listing(mgr.job_dir(waiting)) == ["attestation.json", "job.json"]
        eng.gate.set()
        wait_for(client, first, settled)


def test_withdrawing_a_running_order_deletes_when_it_stops(tmp_path):
    eng = Gated()
    client, mgr, _ = make(tmp_path, eng)
    with client:
        jid = post(client, THREE[:2]).json()["id"]
        wait_for(client, jid, lambda j: j["stage"] == "rendering")
        assert (mgr.job_dir(jid) / "uploads").is_dir()
        client.post(f"/api/jobs/{jid}/withdraw")
        eng.gate.set()
        j = wait_for(client, jid, settled)
        worker_done(client, jid)
        assert j["status"] == "failed" and j["error"] == jobs.WITHDRAWN
        assert not any(p.endswith((".mp3", ".wav", ".npy")) for p in listing(mgr.job_dir(jid)))


def test_withdrawal_made_as_the_render_ends_is_not_held(tmp_path):
    client, mgr, _ = make(tmp_path, RealFilesEngine(critique=critic_report(1.0, "reject")))
    eng = mgr.engine
    real = eng.critique

    def withdraw_during_the_critic(out, work_dirs):
        job = mgr._jobs[next(iter(mgr._jobs))]
        mgr.withdraw(job["id"])
        return real(out, work_dirs)

    eng.critique = withdraw_during_the_critic
    with client:
        jid, j = run_to_end(client)
        assert j["status"] == "failed" and j["error"] == jobs.WITHDRAWN


# ---------------------------------------------------------------- held mixes

def held(tmp_path):
    return make(tmp_path, RealFilesEngine(critique=critic_report(1.0, "reject")))


def test_held_mix_keeps_only_the_mix_for_the_reviewer_then_approval_delivers_it(tmp_path):
    client, mgr, _ = held(tmp_path)
    with client:
        jid, j = run_to_end(client)
        assert j["status"] == "review" and listing(mgr.job_dir(jid)) == READY
        rv = client.get("/api/admin/reviews", headers={"X-Admin-Token": TOKEN}).json()["reviews"]
        assert Path(rv[0]["mix"]).is_file() and rv[0]["review"]["verdict"] == "reject"          # all the reviewer needs
        assert review(client, jid, True).status_code == 200
        j = detail(client, jid)
        assert j["status"] == "done" and client.get(f"/api/jobs/{jid}/mix.mp3").status_code == 200


def test_declined_mix_goes_at_once(tmp_path):
    client, mgr, _ = held(tmp_path)
    with client:
        jid, _ = run_to_end(client)
        assert review(client, jid, False).status_code == 200
        assert detail(client, jid)["status"] == "failed" and listing(mgr.job_dir(jid)) == RECORDS


def test_held_mix_nobody_decides_on_goes_at_24_hours_not_later(tmp_path):
    client, mgr, clock = held(tmp_path)
    with client:
        jid, _ = run_to_end(client)
        clock.t += 23.9 * H
        assert mgr.cleanup_expired() == [] and listing(mgr.job_dir(jid)) == READY
        clock.t += 0.2 * H
        assert mgr.cleanup_expired() == [jid] and listing(mgr.job_dir(jid)) == RECORDS


def test_withdrawing_a_held_mix_deletes_it(tmp_path):
    client, mgr, _ = held(tmp_path)
    with client:
        jid, _ = run_to_end(client)
        assert client.post(f"/api/jobs/{jid}/withdraw").status_code == 200
        assert listing(mgr.job_dir(jid)) == RECORDS


def test_legal_hold_stops_the_deletion_until_it_is_lifted(tmp_path):
    eng = Gated()
    client, mgr, _ = make(tmp_path, eng)
    with client:
        jid = post(client, THREE[:2]).json()["id"]
        wait_for(client, jid, lambda j: j["stage"] == "rendering")
        mgr.set_hold(jid, True, "a court order")
        eng.gate.set()
        wait_for(client, jid, settled)
        worker_done(client, jid)
        assert (mgr.job_dir(jid) / "uploads").is_dir()
        mgr.cleanup_expired()
        assert (mgr.job_dir(jid) / "uploads").is_dir()
        mgr.set_hold(jid, False)
        mgr.cleanup_expired()
        assert listing(mgr.job_dir(jid)) == READY


def test_a_cleanup_run_never_touches_a_job_still_running(tmp_path):
    eng = Gated()
    client, mgr, clock = make(tmp_path, eng, max_job_age_hours=96)          # this is about the 24 h retention, not the age limit
    with client:
        jid = post(client, THREE[:2]).json()["id"]
        wait_for(client, jid, lambda j: j["stage"] == "rendering")
        # the running job rewrites job.json through a short-lived job.json.<thread>.tmp, so leave those out
        steady = lambda: [f for f in listing(mgr.job_dir(jid)) if not f.endswith(".tmp")]
        before = steady()
        clock.t += 25 * H
        assert mgr.cleanup_expired() == [] and steady() == before
        eng.gate.set()
        assert wait_for(client, jid, settled)["status"] == "done"


# ---------------------------------------------------------------- real kills

KILLED_WORKER = textwrap.dedent("""
    import os, sys
    from pathlib import Path
    sys.path.insert(0, sys.argv[3])
    from test_lean_web_retention import RealFilesEngine, kill_at, order_on_disk
    from djai.lean.web import retention
    from djai.lean.web.jobs import JobManager, Settings
    data, where = Path(sys.argv[1]), sys.argv[2]
    mgr = JobManager(Settings(data_dir=data, cleanup_interval_s=0, min_free_gb=0), kill_at(where, RealFilesEngine()))
    if where == "delete":
        real, n = retention._remove, [0]
        def remove_then_die(p):
            real(p)
            n[0] += 1
            if n[0] == 2:
                os._exit(9)
        retention._remove = remove_then_die
    mgr.start()
    if not list((data / "jobs").glob("*/job.json")):
        order_on_disk(mgr)
    mgr._thread.join(120)
    os._exit(3)                        # it should have been killed before this
""")


def kill_at(where, engine):
    if where == "render":
        real = engine.render

        def die_in_render(songs, work, out):
            real(songs, work, out)
            os._exit(9)
        engine.render = die_in_render
    return engine


def order_on_disk(mgr, jid="a" * 32):
    jd = mgr.job_dir(jid)
    (jd / "uploads").mkdir(parents=True)
    files = []
    for name, data in THREE[:2]:
        (jd / "uploads" / name).write_bytes(data)
        files.append({"filename": name, "stored": name, "sha256": name, "bytes": len(data)})
    (jd / "attestation.json").write_text("{}")
    mgr.submit(jid, files, minutes=None, request_text="")


def killed_run(data: Path, where: str) -> None:
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(Path(jobs.__file__).parents[3]), os.environ.get("PYTHONPATH", "")])}
    r = subprocess.run([sys.executable, "-c", KILLED_WORKER, str(data), where, str(Path(__file__).parent)], env=env,
                       capture_output=True, text=True, timeout=180)
    assert r.returncode == 9, r.stderr[-2000:]


def restart(data: Path, engine=None) -> JobManager:
    mgr = JobManager(Settings(data_dir=data, cleanup_interval_s=0, min_free_gb=0), engine or RealFilesEngine())
    mgr.start()
    return mgr


def wait_settled(mgr, jid):
    for _ in range(600):
        if mgr.current is None and mgr._jobs[jid]["status"] in ("done", "failed", "review") and not mgr._pending:
            return mgr._jobs[jid]
        time.sleep(0.05)
    raise AssertionError(mgr._jobs[jid]["status"])


def test_kill_during_the_render_resumes_with_every_file_there(tmp_path):
    data = tmp_path / "data"
    killed_run(data, "render")
    jd = data / "jobs" / ("a" * 32)
    disk = json.loads((jd / "job.json").read_text(encoding="utf-8"))
    assert disk["status"] == "running" and (jd / "uploads").is_dir() and (jd / "work").is_dir()

    eng = RealFilesEngine()
    mgr = restart(data, eng)
    try:
        job = wait_settled(mgr, "a" * 32)
        assert job["status"] == "done" and job["attempts"] == 2 and eng.renders == 1          # its asserts held
        assert listing(jd) == READY
    finally:
        mgr.stop()


def test_two_kills_fail_the_job_and_delete_its_audio(tmp_path):
    data = tmp_path / "data"
    killed_run(data, "render")
    killed_run(data, "render")
    jd = data / "jobs" / ("a" * 32)
    mgr = restart(data)
    try:
        job = mgr._jobs["a" * 32]
        assert job["status"] == "failed" and job["error"] == jobs.RESTARTED
        assert not any(p.endswith((".mp3", ".wav", ".npy")) for p in listing(jd))
    finally:
        mgr.stop()


def test_kill_during_the_deletion_is_finished_by_the_restart_and_renders_nothing(tmp_path):
    data = tmp_path / "data"
    killed_run(data, "delete")
    jd = data / "jobs" / ("a" * 32)
    disk = json.loads((jd / "job.json").read_text(encoding="utf-8"))
    assert disk["status"] == "delivering" and not disk.get("songs_deleted_at")          # not "done" before the songs go
    assert listing(jd) != READY                            # really interrupted
    assert (jd / "out" / "mix.mp3").is_file()

    eng = RealFilesEngine()
    mgr = restart(data, eng)
    try:
        assert listing(jd) == READY and eng.renders == 0
        assert mgr._jobs["a" * 32]["songs_deleted_at"] and mgr._jobs["a" * 32]["status"] == "done"
    finally:
        mgr.stop()


# ---------------------------------------------------------------- a file that will not go

def test_a_deletion_failure_is_logged_retried_and_spares_nothing_else(tmp_path, monkeypatch, caplog):
    caplog.set_level(logging.INFO, logger="djai.jobs")
    real = retention._remove

    def locked_uploads(p):
        if p.name == "uploads":
            raise PermissionError(13, "in use", str(p / THREE[0][0]))
        real(p)

    monkeypatch.setattr(retention, "_remove", locked_uploads)
    client, mgr, _ = make(tmp_path, public_url="https://mix.example.test")
    with client:
        jid = post(client, THREE[:2]).json()["id"]
        wait_for(client, jid, lambda j: j["status"] == "delivering")
        worker_done(client, jid)
        jd = mgr.job_dir(jid)
        assert mgr._jobs[jid]["status"] == "delivering" and (jd / "uploads").is_dir()
        assert not (jd / "work").exists() and not (jd / "songs").exists() and not (jd / "out" / "decks").exists()
        assert not mgr._jobs[jid].get("songs_deleted_at")
        failed = [json.loads(r.getMessage()) for r in caplog.records if "delete_failed" in r.getMessage()]
        assert failed and failed[0]["job"] == jid and failed[0]["error"] == "PermissionError"
        # Terms 9.1: with the songs on disk the mix is not ready, nothing is sent, and nothing can be downloaded
        page = client.get(f"/api/jobs/{jid}").json()
        assert page["state"] == "composing" and page["mix"] is None and not page["emailed"]
        assert mgr.mix_path(jid) is None and "delivery" not in mgr._jobs[jid] and not emails(tmp_path)
        mgr.cleanup_expired()                          # the disk is still failing: still held back
        assert mgr._jobs[jid]["status"] == "delivering" and not emails(tmp_path)

        monkeypatch.setattr(retention, "_remove", real)
        mgr.cleanup_expired()          # the retry: the deletion works, the job is ready, and its email goes
        assert listing(jd) == READY and mgr._jobs[jid]["songs_deleted_at"] and mgr._jobs[jid]["status"] == "done"
        assert client.get(f"/api/jobs/{jid}").json()["state"] == "ready"
        sent = emails(tmp_path)
        assert len(sent) == 1 and mgr._jobs[jid]["delivery"]["state"] == "sent"
        assert client.get(link_path(sent[0])).status_code == 200
    assert SECRET_NAME not in caplog.text and ".mp3" not in caplog.text            # no file names in the log


def test_a_job_held_back_by_a_failing_deletion_can_still_be_withdrawn(tmp_path, monkeypatch):
    """Not ready, so Terms 10.10 applies: the customer withdraws, owes nothing, and the songs go with the failure."""
    real = retention._remove
    monkeypatch.setattr(retention, "_remove", lambda p: (_ for _ in ()).throw(PermissionError(13, "in use"))
                        if p.name == "uploads" else real(p))
    client, mgr, _ = make(tmp_path)
    with client:
        jid = post(client, THREE[:2]).json()["id"]
        wait_for(client, jid, lambda j: j["status"] == "delivering")
        worker_done(client, jid)
        assert client.post(f"/api/jobs/{jid}/withdraw").status_code == 200
        assert mgr._jobs[jid]["status"] == "failed" and mgr._jobs[jid]["error"] == jobs.WITHDRAWN
        monkeypatch.setattr(retention, "_remove", real)
        mgr.cleanup_expired()
        assert not (mgr.job_dir(jid) / "uploads").exists() and not (mgr.job_dir(jid) / "out" / "mix.mp3").exists()


@pytest.mark.slow
def test_a_deletion_that_never_works_alerts_the_operator_once_and_fails_the_job_at_the_age_limit(
        tmp_path, monkeypatch, caplog):
    real = retention._remove
    monkeypatch.setattr(retention, "_remove", lambda p: (_ for _ in ()).throw(PermissionError(13, "in use"))
                        if p.name == "uploads" else real(p))
    client, mgr, clock = make(tmp_path)
    with client:
        jid = post(client, THREE[:2]).json()["id"]
        wait_for(client, jid, lambda j: j["status"] == "delivering")
        worker_done(client, jid)
        for _ in range(retention.ALERT_AFTER_FAILURES + 3):          # more runs than the alert needs
            mgr.cleanup_expired()
        alerts = [r for r in caplog.records if r.levelno == logging.ERROR and "ALERT" in r.getMessage()]
        assert len(alerts) == 1 and jid in alerts[0].getMessage() and "PermissionError" in alerts[0].getMessage()
        assert mgr._jobs[jid]["status"] == "delivering"          # inside the age limit: still held back

        clock.t += (mgr.settings.max_job_age_hours + 1) * H
        mgr.cleanup_expired()
        assert mgr._jobs[jid]["status"] == "failed" and mgr.invoices.get(jid)["status"] == "void"
        assert client.get(f"/api/jobs/{jid}").json()["state"] == "failed"
        monkeypatch.setattr(retention, "_remove", real)
        mgr.cleanup_expired()
        assert not (mgr.job_dir(jid) / "uploads").exists()


def test_a_failure_at_the_24_hour_deletion_is_logged_too(tmp_path, monkeypatch, caplog):
    caplog.set_level(logging.INFO, logger="djai.jobs")
    client, mgr, clock = make(tmp_path)
    with client:
        jid, _ = run_to_end(client)
        real = retention._remove

        def locked(p):
            raise PermissionError(13, "in use", str(p))

        monkeypatch.setattr(retention, "_remove", locked)
        clock.t += 25 * H
        assert mgr.cleanup_expired() == []
        assert '"what": "audio"' in caplog.text and "mix.mp3" not in caplog.text
        assert not detail(client, jid)["audio_deleted"]
        monkeypatch.setattr(retention, "_remove", real)
        assert mgr.cleanup_expired() == [jid] and listing(mgr.job_dir(jid)) == RECORDS


def test_a_failed_save_deletes_nothing_so_a_restart_can_still_resume(tmp_path, monkeypatch):
    client, mgr, _ = make(tmp_path)
    with client:
        jid, _ = run_to_end(client)
        jd = mgr.job_dir(jid)
        job = mgr._jobs[jid]
        job.pop("songs_deleted_at")
        (jd / "out" / "decks").mkdir()
        real = mgr._save

        def full_disk(job):
            raise OSError(28, "No space left on device")

        monkeypatch.setattr(mgr, "_save", full_disk)
        assert retention.delete_songs(mgr, job) is False
        assert (jd / "out" / "decks").is_dir()
        monkeypatch.setattr(mgr, "_save", real)


class Cycle:
    """What keeps a memory map alive after the job has let go of it: a reference cycle, so only gc frees it."""


@pytest.mark.skipif(os.name != "nt", reason="only Windows refuses to delete a mapped file")
def test_windows_memory_maps_are_released_before_the_deletion(tmp_path):
    client, mgr, _ = make(tmp_path)
    with client:
        jid, _ = run_to_end(client)
        jd = mgr.job_dir(jid)
        job = mgr._jobs[jid]
        job.pop("songs_deleted_at")
        f = jd / "out" / "deck_tracks.npy"
        np.save(f, np.zeros(64, np.float32))
        gc.disable()
        try:
            c = Cycle()
            c.me, c.arr = c, np.load(f, mmap_mode="r")
            del c
            with pytest.raises(PermissionError):           # the problem is real
                f.unlink()
            assert retention.delete_songs(mgr, job) is True
        finally:
            gc.enable()
        assert not f.exists()


@pytest.mark.skipif(os.name != "nt", reason="only Windows refuses to delete an open file")
def test_windows_open_file_is_retried_for_real(tmp_path, caplog):
    caplog.set_level(logging.INFO, logger="djai.jobs")
    client, mgr, _ = make(tmp_path)
    with client:
        jid, _ = run_to_end(client)
        jd = mgr.job_dir(jid)
        job = mgr._jobs[jid]
        job.pop("songs_deleted_at")
        (jd / "uploads").mkdir()
        f = jd / "uploads" / "locked.mp3"
        f.write_bytes(b"x")
        (jd / "uploads" / "free.mp3").write_bytes(b"x")
        with open(f, "rb"):
            assert retention.delete_songs(mgr, job) is False
            assert f.exists() and not (jd / "uploads" / "free.mp3").exists()          # one lock saves nothing else
            assert "locked.mp3" not in caplog.text
        mgr.cleanup_expired()
        assert listing(jd) == READY
