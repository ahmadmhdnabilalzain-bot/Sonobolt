"""The whole web job path with fake engines, for CI speed; ``tools/qa/e2e_job.py`` is the same path
with the real engine. Reliability (restart, retry, one worker, limits, health, logs), hosting split
(CORS, stems backend) and the legal timers (withdrawal, retention, legal hold)."""
from __future__ import annotations

import json
import logging
import os
import re
import threading
import time

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from djai.lean import ModelError  # noqa: E402
from djai.lean.web import compliance, jobs, retention, stems, views  # noqa: E402
from djai.lean.web.app import create_app  # noqa: E402
from djai.lean.web.jobs import MAX_ATTEMPTS, JobManager, Settings  # noqa: E402
from djai.lean.web.routes import orders  # noqa: E402
from test_lean_web import ORDER, THREE, FakeEngine, sign_in, corrupt, critic_report, keep_songs, post, detail, wait_for  # noqa: E402
from test_lean_web_compliance import NOTICE  # noqa: E402

YEAR = retention.YEAR_S
SECRET_WORDS = "the words nobody may log"


class Clock:
    def __init__(self):
        self.t = time.time()

    def __call__(self):
        return self.t


def make(tmp_path, engine=None, clock=None, **kw):
    kw.setdefault("cleanup_interval_s", 0)
    settings = Settings(data_dir=tmp_path / "data", **kw)
    app = create_app(settings, engine or FakeEngine(), clock=clock)
    client = TestClient(app)
    sign_in(client)
    return client, app.state.manager


def done(j):
    return j["status"] in ("done", "failed", "review")


def job_file(tmp_path, jid):
    return tmp_path / "data" / "jobs" / jid / "job.json"


def as_if_killed_while_running(tmp_path, jid, **fields):
    """job.json as a killed process leaves it (a clean stop would do the same: nothing marks it)."""
    p = job_file(tmp_path, jid)
    rec = json.loads(p.read_text(encoding="utf-8"))
    rec.update(status="running", finished_at=None, expires_at=None, result=None, **fields)
    p.write_text(json.dumps(rec), encoding="utf-8")


# ---------------------------------------------------------------- the whole path

def test_order_to_download_to_expiry(tmp_path):
    clock = Clock()
    client, manager = make(tmp_path, clock=clock)
    with client:
        jid = post(client, THREE).json()["id"]
        j = wait_for(client, jid, done)
        assert j["status"] == "done" and len(j["result"]["tracklist"]) >= 2
        mix = client.get(j["result"]["download_url"])
        assert mix.status_code == 200 and mix.headers["content-type"].startswith("audio/mpeg")
        assert client.get(j["result"]["download_url"], headers={"Range": "bytes=0-9"}).status_code == 206
        inv = client.get(f"/api/jobs/{jid}/invoice").json()
        assert inv["billing"] == "final" and "customer" not in inv

        clock.t += 49 * 3600
        assert manager.cleanup_expired() == [jid]
        jd = tmp_path / "data" / "jobs" / jid
        assert client.get(f"/api/jobs/{jid}/mix.mp3").status_code == 410
        assert client.get(f"/api/jobs/{jid}/invoice").status_code == 200
        assert not (jd / "uploads").exists() and not (jd / "work").exists() and not (jd / "out" / "mix.mp3").exists()
        assert json.loads((jd / "attestation.json").read_text(encoding="utf-8"))["files_sha256"]


def test_one_corrupt_file_is_refused_and_the_mix_still_completes(tmp_path):
    client, _ = make(tmp_path)
    with client:
        jid = post(client, [*THREE[:2], ("damaged.mp3", corrupt("x"))]).json()["id"]
        j = wait_for(client, jid, done)
    assert j["status"] == "done"
    bad = next(s for s in j["songs"] if s["filename"] == "damaged.mp3")
    assert bad["status"] == "refused" and "not a readable audio file" in bad["error"]


# ---------------------------------------------------------------- restart

def test_killed_job_resumes_at_the_first_unfinished_song_and_is_delivered(tmp_path, monkeypatch):
    with monkeypatch.context() as m:          # not ``monkeypatch.undo``: that also undoes conftest's disk and mail patches
        m.setattr(retention, "delete_songs", keep_songs)           # as a kill leaves it: all files there
        client, _ = make(tmp_path)
        with client:
            jid = post(client, THREE).json()["id"]
            wait_for(client, jid, done)
    as_if_killed_while_running(tmp_path, jid, attempts=1)
    p = job_file(tmp_path, jid)
    rec = json.loads(p.read_text(encoding="utf-8"))
    rec["songs"][2].pop("stems")                    # killed during the third song's stems
    rec["songs"][2].pop("analysed")
    p.write_text(json.dumps(rec), encoding="utf-8")

    eng = FakeEngine()
    client2, _ = make(tmp_path, eng)
    with client2:
        j = wait_for(client2, jid, done)
    assert j["status"] == "done" and j["attempts"] == 2
    assert eng.separated == ["03"] and eng.analyzed == ["03"]          # the finished songs are not repeated
    assert any("resuming" in line for line in j["log"])


def test_second_kill_fails_cleanly_with_void_invoice_and_a_message(tmp_path):
    client, _ = make(tmp_path)
    with client:
        jid = post(client, THREE).json()["id"]
        wait_for(client, jid, done)
    as_if_killed_while_running(tmp_path, jid, attempts=MAX_ATTEMPTS)
    client2, _ = make(tmp_path)
    with client2:
        j = detail(client2, jid)
        assert j["status"] == "failed" and "restarted" in j["error"] and "Nothing is owed" in j["error"]
        assert j["expires_at"] and client2.get(f"/api/jobs/{jid}/invoice").json()["status"] == "void"


def test_withdrawal_made_before_a_kill_is_honoured_at_restart(tmp_path):
    client, _ = make(tmp_path)
    with client:
        jid = post(client, THREE).json()["id"]
        wait_for(client, jid, done)
    as_if_killed_while_running(tmp_path, jid, attempts=1, stop={"message": jobs.WITHDRAWN, "reason": "withdrawn"})
    client2, _ = make(tmp_path)
    with client2:
        j = detail(client2, jid)
        assert j["status"] == "failed" and j["error"] == jobs.WITHDRAWN


def test_stalled_job_exits_the_process_so_the_supervisor_restarts_it(tmp_path):
    _, manager = make(tmp_path, job_stall_s=60)
    codes = []
    manager._exit = codes.append
    manager.check_stall()
    assert codes == []                              # nothing is running
    manager.current = "a" * 32
    manager._jobs[manager.current] = {"stage": "stems"}
    manager.check_stall()
    assert codes == []                              # it has moved recently
    manager._beat -= 61
    manager.check_stall()
    assert codes == [70]


# ---------------------------------------------------------------- retry

class FlakyEngine(FakeEngine):
    def __init__(self, exc):
        super().__init__()
        self.exc, self.calls = exc, 0

    def analyze(self, source, track_dir, mvsep_dir):
        self.calls += 1
        if self.calls == 1:
            raise self.exc
        return super().analyze(source, track_dir, mvsep_dir)


def test_a_failed_step_is_retried_once(tmp_path):
    eng = FlakyEngine(OSError("a moment of trouble"))
    client, _ = make(tmp_path, eng)
    with client:
        j = wait_for(client, post(client, THREE[:2]).json()["id"], done)
    assert j["status"] == "done" and eng.calls == 3 and all(s["status"] == "in_mix" for s in j["songs"])
    assert any("trying once more" in line for line in j["log"])


def test_bad_input_is_not_retried(tmp_path):
    eng = FlakyEngine(ValueError("not music"))
    client, _ = make(tmp_path, eng)
    with client:
        wait_for(client, post(client, THREE).json()["id"], done)
    assert eng.calls == 3                           # 1 + the two good songs: the bad one once


def test_step_that_keeps_failing_refuses_the_song_and_the_message_hides_the_engine_text(tmp_path):
    class Broken(FakeEngine):
        def analyze(self, source, track_dir, mvsep_dir):
            raise RuntimeError(f"C:/secret/path {SECRET_WORDS}")

    client, _ = make(tmp_path, Broken())
    with client:
        j = wait_for(client, post(client, THREE[:2]).json()["id"], done)
    assert j["status"] == "failed"
    text = job_file(tmp_path, j["id"]).read_text(encoding="utf-8")
    assert SECRET_WORDS not in text and "secret/path" not in text


def test_unexpected_failure_voids_the_invoice_with_a_plain_message(tmp_path):
    class BadRender(FakeEngine):
        def render(self, songs, work, out):
            raise RuntimeError(f"C:/secret/path {SECRET_WORDS}")

    client, _ = make(tmp_path, BadRender())
    with client:
        j = wait_for(client, post(client, THREE[:2]).json()["id"], done)
        assert j["status"] == "failed" and "RuntimeError" in j["error"] and SECRET_WORDS not in j["error"]
        assert client.get(f"/api/jobs/{j['id']}/invoice").json()["status"] == "void"


def test_worker_survives_a_failure_in_the_failure_path(tmp_path, monkeypatch):
    class BadRender(FakeEngine):
        def render(self, songs, work, out):
            raise RuntimeError("render")

    client, manager = make(tmp_path, BadRender())
    with client:
        monkeypatch.setattr(manager, "_fail", lambda *a: (_ for _ in ()).throw(OSError("disk full")))
        jid = post(client, THREE[:2]).json()["id"]
        t0 = time.time()
        while manager.current or manager._pending:          # the job ends, whatever became of its record
            assert time.time() - t0 < 10
            time.sleep(0.02)
        assert manager.alive() and client.get("/health").status_code == 200
        monkeypatch.undo()
        assert jid


# ---------------------------------------------------------------- one worker, one job at a time

def test_no_two_workers_on_one_data_dir(tmp_path):
    client, _ = make(tmp_path)
    with client:
        second = JobManager(Settings(data_dir=tmp_path / "data", cleanup_interval_s=0), FakeEngine())
        with pytest.raises(RuntimeError, match="another worker"):
            second.start()
        assert not second.alive()
    third = JobManager(Settings(data_dir=tmp_path / "data", cleanup_interval_s=0), FakeEngine())
    third.start()                                   # the lock goes with its owner
    third.stop()


def test_two_jobs_never_run_at_once(tmp_path):
    class Counting(FakeEngine):
        active = peak = 0
        guard = threading.Lock()

        def render(self, songs, work, out):
            with self.guard:
                Counting.active += 1
                Counting.peak = max(Counting.peak, Counting.active)
            time.sleep(0.1)
            try:
                return super().render(songs, work, out)
            finally:
                with self.guard:
                    Counting.active -= 1

    client, _ = make(tmp_path, Counting())
    with client:
        a = post(client, THREE[:2]).json()["id"]
        b = post(client, THREE[1:]).json()["id"]
        wait_for(client, a, done)
        wait_for(client, b, done)
    assert Counting.peak == 1


def test_each_worker_gets_its_own_numba_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("NUMBA_CACHE_DIR", str(tmp_path / "shared"))
    stale = tmp_path / "data" / "numba-cache" / "worker-1"
    stale.mkdir(parents=True)
    client, _ = make(tmp_path)
    with client:
        assert os.environ["NUMBA_CACHE_DIR"] == str((tmp_path / "data" / "numba-cache" / f"worker-{os.getpid()}"))
    assert not stale.exists() or os.getpid() == 1


# ---------------------------------------------------------------- limits

def test_disk_guard_refuses_before_the_upload_is_read(tmp_path):
    client, manager = make(tmp_path)
    with client:
        manager.settings.min_free_gb = 1e9
        r = post(client, THREE[:2])
        assert r.status_code == 507 and "disk" in r.json()["detail"]
        manager.settings.admin_token = "t"          # the details are admin-only
        assert client.get("/api/admin/health", headers={"X-Admin-Token": "t"}).json()["disk_ok"] is False


def test_low_disk_fails_a_waiting_job_with_a_void_invoice(tmp_path, monkeypatch):
    client, manager = make(tmp_path)
    with client:
        allowed = iter([True, True, True])          # the three checks of the upload (stored, priced, submitted); then the job's own
        monkeypatch.setattr(manager, "disk_ok", lambda *a, **k: next(allowed, False))
        j = wait_for(client, post(client, THREE[:2]).json()["id"], done)
        assert j["status"] == "failed" and "disk space" in j["error"]
        assert client.get(f"/api/jobs/{j['id']}/invoice").json()["status"] == "void"


def test_upload_without_a_length_is_refused(tmp_path):
    client, _ = make(tmp_path)
    with client:
        r = client.post("/api/jobs", content=iter([b"x"]), headers={"Content-Type": "multipart/form-data; boundary=x"})
        assert r.status_code == 411


def test_orders_are_rate_limited_per_address(tmp_path):
    client, _ = make(tmp_path, jobs_per_hour=2)
    with client:
        answers = [client.post("/api/jobs", data=ORDER).status_code for _ in range(3)]
    assert answers == [400, 400, 429]


# ---------------------------------------------------------------- health and logs

def test_health(tmp_path):
    client, manager = make(tmp_path)
    with client:
        h = client.get("/health").json()
        assert h == {"ok": True}          # needs ffmpeg on PATH; the details are admin-only (test_lean_web_hardening.py)
        assert client.get("/api/health").json() == h
    assert client.get("/health").status_code == 503          # the worker is gone


def test_operations_log_has_no_names_titles_or_engine_text(tmp_path, caplog):
    class Talkative(FakeEngine):
        def render(self, songs, work, out):
            print(f"prepared 1/2 {SECRET_WORDS}", flush=True)
            return super().render(songs, work, out)

    caplog.set_level(logging.INFO, logger="djai.jobs")
    client, _ = make(tmp_path, Talkative())
    with client:
        j = wait_for(client, post(client, THREE[:2]).json()["id"], done)
    assert j["status"] == "done"
    lines = [json.loads(r.getMessage()) for r in caplog.records if r.name == "djai.jobs"]
    names = [x["event"] for x in lines if x["event"] != "account_created"]
    assert names[0] == "job_queued" and "job_done" in names and "mail_sent" in names and "job_started" in names
    assert names.index("songs_deleted") < names.index("job_done") < names.index("mail_sent")          # Terms 9.1
    assert {x["step"] for x in lines if x["event"] == "step"} >= {"probe", "stems", "analysis", "profile", "render", "critic"}
    text = caplog.text
    for private in (ORDER["name"], ORDER["email"], SECRET_WORDS, "Alpha", "Beta", ".mp3"):
        assert private not in text


def test_the_engines_json_report_stays_out_of_the_clients_log(tmp_path):
    class Reporting(FakeEngine):
        def render(self, songs, work, out):
            print('{' + chr(10) + '  "vocal_overlap": {' + chr(10) + '}' + chr(10) + 'wrote the mix', flush=True)
            return super().render(songs, work, out)

    client, _ = make(tmp_path, Reporting())
    with client:
        j = wait_for(client, post(client, THREE[:2]).json()["id"], done)
    assert any("wrote the mix" in line for line in j["log"]) and not any("vocal_overlap" in line for line in j["log"])


def crashed_critic_report(verdict="pass"):
    return {**critic_report(9.6, verdict), "errors": {"beats": "RuntimeError", "beats_trace": "..."}}


def test_a_crashed_critic_holds_the_mix_and_never_claims_a_pass(tmp_path):
    client, manager = make(tmp_path, FakeEngine(critique=crashed_critic_report()))
    with client:
        j = wait_for(client, post(client, THREE[:2]).json()["id"], done)
        assert j["status"] == "review" and j["quality"]["status"] == "in_review"
        assert "could not finish" in j["quality"]["summary"] and "passed" not in json.dumps(j["quality"])
        assert client.get(f"/api/jobs/{j['id']}/mix.mp3").status_code == 409
        assert manager._jobs[j["id"]]["review"]["critic_errors"] == ["beats"]
        approved = manager.resolve_review(j["id"], approve=True)
        assert approved["status"] == "done" and approved["quality"]["status"] == "approved"


def test_a_crashed_critic_is_not_reported_as_checked_when_holds_are_off(tmp_path):
    client, _ = make(tmp_path, FakeEngine(critique=crashed_critic_report("revise")), hold_unchecked=False)
    with client:
        j = wait_for(client, post(client, THREE[:2]).json()["id"], done)
    assert j["status"] == "done" and j["quality"]["status"] == "not_checked" and "passed" not in json.dumps(j["quality"])


# ---------------------------------------------------------------- hosting split

def test_cors_only_for_the_configured_website(tmp_path):
    site = "https://mix.example.pages.dev"
    client, _ = make(tmp_path, allowed_origins=[site])
    with client:
        ok = client.options("/api/jobs", headers={"Origin": site, "Access-Control-Request-Method": "POST"})
        assert ok.status_code == 200 and ok.headers["access-control-allow-origin"] == site
        assert "access-control-allow-credentials" not in ok.headers
        evil = client.get("/api/config", headers={"Origin": "https://evil.example"})
        assert "access-control-allow-origin" not in evil.headers
        admin = client.options("/api/admin/reviews", headers={"Origin": site, "Access-Control-Request-Method": "GET",
                                                              "Access-Control-Request-Headers": "x-admin-token"})
        assert admin.status_code == 400          # the admin header never comes from a browser page
        refused = post(client, []) if False else client.post("/api/jobs", headers={"Origin": site}, content=iter([b"x"]))
        assert refused.status_code == 411 and refused.headers["access-control-allow-origin"] == site


def test_no_cors_by_default_and_a_wildcard_is_ignored(tmp_path, monkeypatch):
    monkeypatch.setenv("DJAI_ALLOWED_ORIGINS", "*, https://a.example/")
    assert Settings().allowed_origins == ["https://a.example"]
    monkeypatch.delenv("DJAI_ALLOWED_ORIGINS")
    client, _ = make(tmp_path)
    with client:
        assert "access-control-allow-origin" not in client.get("/api/config", headers={"Origin": "https://a.example"}).headers


def test_the_site_pages_call_only_their_own_host(tmp_path):
    """The pages the app serves (site-v3, static/site/) are same-origin by design: no engine-host setting, no absolute
    URL in a call, so the cookies, the CSRF token and the CSP of security.py are all there is."""
    client, _ = make(tmp_path)
    with client:
        for path in ("/create/", "/sign-in/", "/sign-up/", "/my-mixes/", "/account"):
            script = re.findall(r"<script>(.*?)</script>", client.get(path).text, re.S)[-1]
            assert "djai-api" not in script and not re.search(r"""(fetch|open)\([^)]*["'`]https?://""", script), path
            assert "connect-src 'self'" in client.get(path).headers["content-security-policy"]


def test_stems_backend_switch(tmp_path, monkeypatch):
    monkeypatch.delenv("DJAI_STEMS_BACKEND", raising=False)
    monkeypatch.delenv("MVSEP_ENABLED", raising=False)
    assert stems.backend() is stems.local
    monkeypatch.setenv("DJAI_STEMS_BACKEND", "nonsense")
    with pytest.raises(ValueError, match="nonsense"):
        stems.backend()
    with pytest.raises(ValueError):                 # a bad setting stops the server at start
        JobManager(Settings(data_dir=tmp_path / "d", cleanup_interval_s=0), FakeEngine()).start()

    calls = []
    monkeypatch.setitem(stems.BACKENDS, "local", lambda src, d, dur, *, log, progress: calls.append(src) or {
        "stems": "local", "mvsep_dir": None})
    monkeypatch.setenv("DJAI_STEMS_BACKEND", "local")
    out = jobs.LeanEngine().separate("s.mp3", tmp_path, 1.0, log=print, progress=print)
    assert out["stems"] == "local" and calls == ["s.mp3"]


def test_mvsep_stays_off_without_the_opt_in(tmp_path, monkeypatch):
    monkeypatch.delenv("MVSEP_ENABLED", raising=False)
    monkeypatch.setenv("MVSEP_API_KEY", "not-a-real-key")
    monkeypatch.setenv("DJAI_STEMS_BACKEND", "mvsep")
    monkeypatch.setitem(stems.__dict__, "local", lambda *a, **k: {"stems": "local", "mvsep_dir": None})
    assert stems.backend()("s.mp3", tmp_path, 1.0, log=print, progress=print)["stems"] == "local"


# ---------------------------------------------------------------- withdrawal

class Gated(FakeEngine):
    def __init__(self):
        super().__init__(gate=threading.Event())


def test_withdraw_a_waiting_order(tmp_path):
    eng = Gated()
    client, manager = make(tmp_path, eng)
    with client:
        first = post(client, THREE[:2]).json()["id"]
        waiting = post(client, THREE[1:]).json()["id"]
        wait_for(client, first, lambda j: j["stage"] == "rendering")
        r = client.post(f"/api/jobs/{waiting}/withdraw")
        assert r.status_code == 200 and r.json()["state"] == "failed" and r.json()["message"] == jobs.WITHDRAWN
        assert client.get(f"/api/jobs/{waiting}/invoice").json()["status"] == "void"
        assert waiting not in manager._pending
        assert client.post(f"/api/jobs/{waiting}/withdraw").status_code == 200          # asking twice is fine
        eng.gate.set()
        assert wait_for(client, first, done)["status"] == "done"
    assert eng.rendered[1:] == []                   # the withdrawn order never ran


def test_withdraw_a_running_order_stops_it_at_the_next_step(tmp_path):
    eng = Gated()
    client, _ = make(tmp_path, eng)
    with client:
        jid = post(client, THREE[:2]).json()["id"]
        wait_for(client, jid, lambda j: j["stage"] == "rendering")
        assert client.post(f"/api/jobs/{jid}/withdraw").json()["state"] == "composing"
        eng.gate.set()
        j = wait_for(client, jid, done)
        assert j["status"] == "failed" and j["error"] == jobs.WITHDRAWN and j["withdrawn_at"]
        assert client.get(f"/api/jobs/{jid}/invoice").json()["status"] == "void"
        assert client.get(f"/api/jobs/{jid}/mix.mp3").status_code == 409


def test_a_delivered_or_failed_order_cannot_be_withdrawn(tmp_path):
    class BadRender(FakeEngine):
        def render(self, songs, work, out):
            raise RuntimeError("render")

    client, _ = make(tmp_path)
    with client:
        jid = post(client, THREE[:2]).json()["id"]
        wait_for(client, jid, done)
        r = client.post(f"/api/jobs/{jid}/withdraw")
        assert r.status_code == 409 and "ready" in r.json()["detail"]
        assert client.get(f"/api/jobs/{jid}/mix.mp3").status_code == 200
        assert client.post("/api/jobs/" + "a" * 32 + "/withdraw").status_code == 404
        assert client.post("/api/jobs/not-an-id/withdraw").status_code == 404
    client2, _ = make(tmp_path / "other", BadRender())
    with client2:
        jid = post(client2, THREE[:2]).json()["id"]
        wait_for(client2, jid, done)
        assert client2.post(f"/api/jobs/{jid}/withdraw").status_code == 409


# ---------------------------------------------------------------- retention timers

def test_waiting_job_older_than_the_limit_fails_and_starts_the_audio_clock(tmp_path):
    clock = Clock()
    eng = Gated()
    client, manager = make(tmp_path, eng, clock=clock, max_job_age_hours=48)
    with client:
        first = post(client, THREE[:2]).json()["id"]
        waiting = post(client, THREE[1:]).json()["id"]
        wait_for(client, first, lambda j: j["stage"] == "rendering")
        clock.t += 49 * 3600
        manager.cleanup_expired()
        j = detail(client, waiting)
        assert j["status"] == "failed" and "waited too long" in j["error"] and j["expires_at"] > clock.t
        assert manager._jobs[first]["stop"]["message"] == retention.TOO_OLD          # the running one stops at its next step
        eng.gate.set()
        assert wait_for(client, first, done)["status"] == "failed"
        clock.t += 49 * 3600
        assert set(manager.cleanup_expired()) == {first, waiting}


def test_records_are_deleted_at_their_periods_unless_held(tmp_path):
    clock = Clock()
    client, manager = make(tmp_path, clock=clock)
    with client:
        jid = post(client, THREE[:2]).json()["id"]
        held = post(client, THREE[1:]).json()["id"]
        wait_for(client, jid, done)
        wait_for(client, held, done)
        assert client.post("/copyright", data=NOTICE).status_code == 201
        strikes = compliance.Strikes(tmp_path / "data")
        strike = strikes.add("x@example.com", clock.t, job_id=jid)
        strikes.remove(strike["id"], clock.t + 5 * YEAR)          # the case's last event: 5 years on
        admin = {"X-Admin-Token": "t"}
        manager.settings.admin_token = "t"
        assert client.post(f"/api/admin/jobs/{held}/hold", json={"hold": True, "note": "a claim"}, headers=admin).status_code == 200
        assert client.post(f"/api/admin/jobs/{held}/hold", json={"hold": True}).status_code == 403
        data = tmp_path / "data"

        clock.t += 3 * 86400
        assert manager.cleanup_expired() == [jid]          # the held job keeps its audio past the 24 hours
        assert (data / "jobs" / held / "out" / "mix.mp3").exists()
        assert client.get(f"/api/jobs/{held}/mix.mp3").status_code == 410          # but its link still expires
        assert (data / "notices.jsonl").read_text(encoding="utf-8").strip()          # a young notice stays

        clock.t += 6 * YEAR
        manager.cleanup_expired()
        assert not (data / "jobs" / jid).exists() and client.get(f"/api/jobs/{jid}").status_code == 404
        assert not (data / "notices.jsonl").read_text(encoding="utf-8").strip()
        assert len((data / "strikes.jsonl").read_text(encoding="utf-8").splitlines()) == 2          # its last event is younger
        assert (data / "invoices" / f"{jid}.json").exists()          # 7 years after the end of its year
        assert (data / "jobs" / held / "attestation.json").exists() and held in manager._jobs

        clock.t += 2.1 * YEAR
        manager.cleanup_expired()
        assert not (data / "invoices" / f"{jid}.json").exists()
        assert (data / "invoices" / f"{held}.json").exists()

        client.post(f"/api/admin/jobs/{held}/hold", json={"hold": False}, headers=admin)
        manager.cleanup_expired()
        assert not (data / "jobs" / held).exists() and not (data / "invoices" / f"{held}.json").exists()
        assert (data / "invoices" / "sequence.json").exists()          # numbering never restarts

        clock.t += 3 * YEAR
        manager.cleanup_expired()
        assert not (data / "strikes.jsonl").read_text(encoding="utf-8").strip()


# ---------------------------------------------------------------- upload path

@pytest.mark.parametrize("stdout, seconds", [
    ('{"format": {"format_name": "mp3", "duration": "210.5"}}', 210.5),
    ('{"format": {"format_name": "mov,mp4,m4a,3gp,3g2,mj2", "duration": "60"}}', 60.0),
    ('{"format": {"format_name": "hls", "duration": "10"}}', None),          # a playlist behind an ID3 header
    ('{"format": {"format_name": "mp3"}}', None),
    ("", None),
])
def test_probe_accepts_only_audio_containers(monkeypatch, stdout, seconds):
    import subprocess
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, stdout=stdout))
    if seconds is None:
        with pytest.raises(ValueError, match="not a readable audio file"):
            jobs.LeanEngine().probe("x.mp3")
    else:
        assert jobs.LeanEngine().probe("x.mp3") == seconds


def test_a_job_that_got_past_the_order_check_but_cannot_finish_fails_plainly(tmp_path, monkeypatch):
    """The job's own check is the net under the order's (test_lean_web_life.py): a server slower than estimated."""
    monkeypatch.setattr(orders, "stems_overrun_hours", lambda *a: None)
    class Slow(FakeEngine):
        def stems_seconds(self, audio_s):
            return 400 * 3600.0
    eng = Slow()
    client, _ = make(tmp_path, eng)
    with client:
        j = wait_for(client, post(client, THREE[:2]).json()["id"], done)
        assert j["status"] == "failed" and eng.separated == []
        assert client.get(f"/api/jobs/{j['id']}/invoice").json()["status"] == "void"
        said = views.public_job(j)["message"]             # not swapped for the generic line
        assert "about 400 hours" in said and "at most 24" in said


def test_a_job_that_fits_or_has_no_estimate_runs(tmp_path):
    class Fine(FakeEngine):
        def stems_seconds(self, audio_s):
            return 0.5 * 24 * 3600.0
    for eng in (Fine(), type("Gpu", (Fine,), {"stems_seconds": lambda self, s: None})()):
        client, _ = make(tmp_path / type(eng).__name__, eng)
        with client:
            assert wait_for(client, post(client, THREE[:2]).json()["id"], done)["status"] != "failed"


def test_a_weights_failure_blames_nobody_to_the_customer_and_tells_admins_the_truth(tmp_path):
    class NoWeights(FakeEngine):
        calls = 0

        def separate(self, source, track_dir, duration_s, *, log, progress):
            self.calls += 1
            raise ModelError("w.ckpt: SHA-256 is not the pinned value; file removed")
    eng = NoWeights()
    client, _ = make(tmp_path, eng)
    with client:
        j = wait_for(client, post(client, THREE[:2]).json()["id"], done)
    assert eng.calls == 2                              # retried once, then the job stops: no song is blamed
    assert views.public_job(j)["message"] == views.GENERIC_FAILURE
    saved = json.loads(job_file(tmp_path, j["id"]).read_text(encoding="utf-8"))
    assert "SHA-256" in saved["error"] and "damaged" not in json.dumps(saved["songs"])


@pytest.mark.parametrize("rate, runs_locally", [("100000", False), ("0.001", True)])
def test_mvsep_refusing_a_song_goes_through_the_cpu_check_first(tmp_path, monkeypatch, rate, runs_locally):
    from djai.lean import stems_local

    class Engine(FakeEngine):
        before_local = None
        separate = jobs.LeanEngine.separate
        stems_seconds = jobs.LeanEngine.stems_seconds

    class Refusing:
        def __init__(self, key):
            pass

        def fetch_stems(self, *a, **k):
            raise stems.mvsep.MvsepRefused("not enough MVSEP credits")
    ran = []

    def fake_local(source, track_dir, duration_s, *, log, progress):
        ran.append(source)
        return {"stems": "local", "mvsep_dir": None}
    monkeypatch.delenv("DJAI_STEMS_BACKEND", raising=False)
    monkeypatch.setenv("DJAI_STEM_CPU_RATE", rate)
    monkeypatch.setattr(stems.mvsep, "api_key", lambda: "key")
    monkeypatch.setattr(stems.mvsep, "MvsepClient", Refusing)
    monkeypatch.setattr(stems, "local", fake_local)
    monkeypatch.setattr(stems_local, "pick_device", lambda s=None: "cpu")
    assert stems.seconds_needed(60.0) is None                    # MVSEP may still take it: nothing to refuse yet
    client, _ = make(tmp_path, Engine())
    with client:
        j = wait_for(client, post(client, THREE[:2]).json()["id"], done)
    assert bool(ran) is runs_locally
    if not runs_locally:
        assert j["status"] == "failed" and "hours on this server" in views.public_job(j)["message"]
