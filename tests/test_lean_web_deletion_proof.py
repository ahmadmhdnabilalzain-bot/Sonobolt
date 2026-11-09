"""The deletion proof (docs/legal/DELETION-PROOF.md, CODE-CHANGES D1 to D11): what the software records when it deletes
audio, and what it checks about where audio may land. Real files in temp folders, the real job flow.

What these do not show: that the host has backups and snapshots off, or that its swap is encrypted. Those are in
deploy/README.md and are evidenced from the host (Terms 9.4)."""
from __future__ import annotations

import contextlib
import hashlib
import json
import logging
import os
import tempfile
import threading
import time
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402
from djai.lean.web import deletion_log, mail, retention, self_audit  # noqa: E402
from djai.lean.web.jobs import JobManager, Settings  # noqa: E402
from test_lean_web import THREE, FakeEngine, post, wait_for  # noqa: E402
from test_lean_web_flow import emails, link_path  # noqa: E402
from test_lean_web_retention import (  # noqa: E402
    READY, TOKEN, H, RealFilesEngine, listing, make, run_to_end, worker_done)

NAMES = ("Alpha", "Beta", "Gamma", "Song", "Track", "Official", ".mp3", ".wav", "mix.mp3", "uploads/", "songs/")
FIELDS = {"seq", "at", "prev", "op", "job", "kind", "sha256", "bytes", "created", "mtime", "method", "reason", "hash_error",
          "since", "audio_files", "found", "deleted", "chain_ok"}
HEADERS = {"Cache-Control": "private, no-store, no-transform", "CDN-Cache-Control": "no-store"}
admin = {"X-Admin-Token": TOKEN}


def lines(mgr, **where) -> list[dict]:
    return [x for x in mgr.deletions.read() if all(x.get(k) == v for k, v in where.items())]


@contextlib.contextmanager
def delivered(tmp_path):
    """A running app and a finished job whose email went out: (client, manager, clock, job id, link path)."""
    client, mgr, clock = make(tmp_path, public_url="https://mix.example.test")
    with client:
        jid, j = run_to_end(client)
        assert j["status"] == "done"
        yield client, mgr, clock, jid, link_path(emails(tmp_path)[-1])


# ---------------------------------------------------------------- D1, D2: the log

def test_every_file_is_logged_with_its_hash_size_and_class_and_the_mix_at_expiry(tmp_path):
    with delivered(tmp_path) as (client, mgr, clock, jid, link):
        att = json.loads((mgr.job_dir(jid) / "attestation.json").read_text())
        first = lines(mgr)
        assert {x["op"] for x in first} == {"deleted"} and {x["reason"] for x in first} == {"render_ready"}
        assert {"upload", "song", "stem", "work"} <= {x["kind"] for x in first}
        for x in first:
            assert x["job"] == jid and isinstance(x["bytes"], int) and x["created"] and x["mtime"]
            assert x["reason"] in deletion_log.REASONS
            if x["kind"] in deletion_log.HASHED_KINDS:
                assert len(x["sha256"]) == 64          # hashed: uploads, songs, the mix, records
            else:
                assert x["sha256"] is None          # stems, working files, temp: size, mtime and class only
            assert x["method"] in ("unlink", "rmtree") and x["seq"] and x["prev"] and x["at"].endswith("Z")
        uploads = {x["sha256"]: x["bytes"] for x in first if x["kind"] == "upload"}
        assert set(att["files_sha256"]) <= set(uploads)          # every upload hash of the attestation has its line
        assert uploads[hashlib.sha256(THREE[0][1]).hexdigest()] == len(THREE[0][1])          # and it is the real hash
        assert not lines(mgr, kind="mix")          # the mix waits for its link

        mix = mgr.job_dir(jid) / "out" / "mix.mp3"
        mix_sha, mix_size = hashlib.sha256(mix.read_bytes()).hexdigest(), mix.stat().st_size
        clock.t += 24.1 * H
        assert mgr.cleanup_expired() == [jid]
        (m,) = lines(mgr, kind="mix")
        assert m["sha256"] == mix_sha and m["bytes"] == mix_size
        assert m["reason"] == "link_expired" and m["method"] == "unlink"
        (t,) = lines(mgr, op="token_cancelled")
        assert t["job"] == jid and t["reason"] == "link_expired" and t["seq"] > m["seq"]
        assert deletion_log.verify(mgr.deletions.path)["ok"]


def test_a_failed_job_loses_its_mix_at_once_and_says_why(tmp_path):
    class Unreadable(RealFilesEngine):
        def verify_mix(self, mix, duration_s):
            raise ValueError("not a readable audio file")

    client, mgr, _ = make(tmp_path, Unreadable())
    with client:
        jid, j = run_to_end(client)
    assert j["status"] == "failed"
    assert {x["reason"] for x in lines(mgr, op="deleted")} == {"job_failed"}
    assert {"upload", "mix"} <= {x["kind"] for x in lines(mgr)}


def test_a_file_that_would_not_go_is_not_claimed_and_is_logged_when_it_does(tmp_path, monkeypatch):
    real = retention._remove

    def locked_uploads(p):
        if p.name == "uploads":
            raise PermissionError(13, "in use")
        real(p)

    monkeypatch.setattr(retention, "_remove", locked_uploads)
    client, mgr, _ = make(tmp_path, public_url="https://mix.example.test")
    with client:
        jid = post(client, THREE[:2]).json()["id"]
        wait_for(client, jid, lambda j: j["status"] == "delivering")
        worker_done(client, jid)
        assert lines(mgr, kind="song") and not lines(mgr, kind="upload")          # the rest went, the locked folder did not
        monkeypatch.setattr(retention, "_remove", real)
        mgr.cleanup_expired()
        assert len(lines(mgr, kind="upload")) == 2 and mgr._jobs[jid]["status"] == "done"


def test_no_file_name_or_title_is_ever_in_the_log_or_the_report(tmp_path):
    with delivered(tmp_path) as (client, mgr, clock, jid, link):
        clock.t += 25 * H
        mgr.cleanup_expired()
        self_audit.run(mgr)
        data = tmp_path / "data"
        text = (data / "deletions.jsonl").read_text()
        pack = json.dumps(deletion_log.report(data, job=jid))
        for name in NAMES:
            assert name not in text and name not in pack, name
        assert all(set(x) <= FIELDS for x in mgr.deletions.read())          # nothing but the known fields


# ---------------------------------------------------------------- the chain

def make_log(tmp_path, n=6):
    log = deletion_log.DeletionLog(tmp_path / "deletions.jsonl")
    for i in range(n):
        log.append({"op": "deleted", "job": "a" * 32, "kind": "song", "sha256": f"{i:064x}", "bytes": i, "reason": "x"})
    return log


def test_the_chain_verifies_and_a_new_process_continues_it(tmp_path):
    log = make_log(tmp_path)
    res = deletion_log.verify(log.path)
    assert res["ok"] and res["lines"] == 6 and res["last_hash"] == log.tail()[1]
    again = deletion_log.DeletionLog(log.path)
    again.append({"op": "audit", "job": None})
    assert deletion_log.verify(log.path)["lines"] == 7 and again.tail()[0] == 7


@pytest.mark.parametrize("tamper", ["edit", "remove", "insert", "reorder", "blank", "garbage"])
def test_a_tampered_log_fails_verify(tmp_path, tamper):
    log = make_log(tmp_path)
    rows = log.path.read_text().splitlines()
    if tamper == "edit":
        rows[2] = rows[2].replace('"bytes":2', '"bytes":9')
    elif tamper == "remove":
        del rows[2]
    elif tamper == "insert":
        rows.insert(3, rows[2])
    elif tamper == "reorder":
        rows[2], rows[3] = rows[3], rows[2]
    elif tamper == "blank":
        rows.insert(2, "")
    else:
        rows[1] = "not json"
    log.path.write_text("\n".join(rows) + "\n")
    res = deletion_log.verify(log.path)
    assert not res["ok"] and res["error"].startswith("line ")


def test_a_torn_last_line_fails_verify_and_is_cut_off_by_the_next_append(tmp_path, caplog):
    log = make_log(tmp_path)
    with open(log.path, "ab") as f:
        f.write(b'{"seq":7,"op":"del')          # a crash in the middle of a write
    assert not deletion_log.verify(log.path)["ok"]
    fresh = deletion_log.DeletionLog(log.path)
    fresh.append({"op": "audit", "job": None})
    assert deletion_log.verify(log.path)["ok"] and fresh.tail()[0] == 7 and "partial line" in caplog.text


def test_the_command_line_verifies_and_reports(tmp_path, capsys):
    with delivered(tmp_path) as (client, mgr, clock, jid, link):
        clock.t += 24.1 * H
        mgr.cleanup_expired()
        data = str(tmp_path / "data")
        assert deletion_log.main(["--data", data, "verify"]) == 0
        capsys.readouterr()
        assert deletion_log.main(["--data", data, "report", "--job", jid]) == 0
        pack = json.loads(capsys.readouterr().out)
        (section,) = pack["jobs"]
        checks = section["checks"]
        assert pack["chain"]["ok"] and section["job"] == jid and section["attestation"]["files_sha256"]
        assert checks["every_upload_hash_has_an_upload_deletion_line"] and not checks["upload_hashes_without_a_deletion_line"]
        assert checks["token_cancelled"] and checks["non_record_files_in_the_job_folder"] == 0
        assert 24 <= checks["mix_deleted_hours_after_the_email"] <= 24.2
        day = deletion_log.iso(clock.t)[:10]
        assert deletion_log.main(["--data", data, "report", "--from", day, "--to", day]) == 0          # by date range
        assert json.loads(capsys.readouterr().out)["jobs"][0]["job"] == jid
        log = Path(data) / "deletions.jsonl"
        log.write_text(log.read_text().replace('"reason":"render_ready"', '"reason":"nothing_to_see"', 1))
        assert deletion_log.main(["--data", data, "verify"]) == 1


# ---------------------------------------------------------------- D3, D8: the link

def test_the_token_is_cancelled_when_the_mix_goes_and_the_link_says_expired(tmp_path):
    with delivered(tmp_path) as (client, mgr, clock, jid, link):
        token = link.rsplit("/", 1)[1]
        known = mgr._jobs[jid]["delivery"]["token_sha256"]
        assert known == mail.token_hash(token) and client.get(link).status_code == 200
        clock.t += 24.1 * H
        mgr.cleanup_expired()
        on_disk = (mgr.job_dir(jid) / "job.json").read_text()
        d = json.loads(on_disk)["delivery"]
        assert "token_sha256" not in d and d["token_cancelled_at"] and known not in on_disk
        r = client.get(link)
        assert r.status_code == 410 and r.json()["expired"] is True          # from the record, not from a missing file
        assert client.get("/download/" + "A" * 43).status_code == 404          # a link that never existed


def test_a_takedown_cancels_the_token_and_logs_it(tmp_path):
    with delivered(tmp_path) as (client, mgr, clock, jid, link):
        r = client.post(f"/api/admin/jobs/{jid}/takedown", json={"notice": "N-1", "note": "x"}, headers=admin)
        assert r.status_code == 200, r.text
        assert "token_sha256" not in mgr._jobs[jid]["delivery"] and client.get(link).status_code == 404
        (t,) = lines(mgr, op="token_cancelled")
        assert t["reason"] == "takedown"
        assert lines(mgr, kind="mix")[0]["reason"] == "takedown"


def no_store(r, url):
    assert all(r.headers.get(k.lower()) == v for k, v in HEADERS.items()), (url, r.status_code, dict(r.headers))


def test_nothing_under_a_job_link_an_account_or_a_download_is_ever_cached_or_transformed(tmp_path):
    with delivered(tmp_path) as (client, mgr, clock, jid, link):
        for url in (f"/api/jobs/{jid}/mix.mp3", f"/api/jobs/{jid}/mix.mp3?download=1", link):
            for headers, status in (({}, 200), ({"Range": "bytes=0-9"}, 206)):
                r = client.get(url, headers=headers)
                assert r.status_code == status, url
                no_store(r, url)
        for url in (f"/api/jobs/{jid}", f"/api/jobs/{jid}/invoice", f"/api/jobs/{jid}/invoice.html"):
            r = client.get(url)
            assert r.status_code == 200, url
            no_store(r, url)
        for status, r in ((401, TestClient(client.app).get("/api/me/mixes")), (404, client.get("/api/jobs/" + "0" * 32)),
                          (404, client.get("/download/" + "A" * 43)), (409, client.post(f"/api/jobs/{jid}/withdraw")),
                          (400, client.post("/api/jobs", data={"minutes": "10"}))):          # errors too
            assert r.status_code == status, (r.url, r.status_code)
            no_store(r, r.url)
        created = post(client, THREE[:2])          # the 201 of an order
        assert created.status_code == 201
        no_store(created, "POST /api/jobs")
        clock.t += 25 * H
        for url in (f"/api/jobs/{jid}/mix.mp3", link):
            for accept in ("*/*", "text/html"):
                r = client.get(url, headers={"accept": accept})
                assert r.status_code == 410, url
                no_store(r, url)
        assert "cache-control" not in client.get("/health").headers          # only what carries a link


def test_responses_the_security_layer_builds_itself_are_not_cached_either(tmp_path):
    """A CSRF refusal or a signed-out order is answered before any route runs; it must still say no-store."""
    with delivered(tmp_path) as (client, mgr, clock, jid, link):
        stranger = TestClient(client.app)
        for r in (stranger.post("/api/jobs", data={"minutes": "10"}),
                  client.post("/api/jobs", data={"minutes": "10"}, headers={"Origin": "https://evil.example"})):
            assert 400 <= r.status_code < 500, r.status_code
            no_store(r, f"POST /api/jobs -> {r.status_code}")


def test_the_pages_and_files_outside_those_paths_are_left_alone(tmp_path):
    with delivered(tmp_path) as (client, mgr, clock, jid, link):
        assert "cdn-cache-control" not in client.get("/api/config").headers


# ---------------------------------------------------------------- D6: temp files inside the job

def test_separation_temp_files_are_inside_the_job_and_go_with_it(tmp_path):
    seen = {}

    class Probe(RealFilesEngine):
        def separate(self, source, track_dir, duration_s, *, log, progress):
            tmp = Path(os.environ["TMPDIR"])
            (tmp / "scratch.bin").write_bytes(b"x" * 10)
            seen.setdefault("tmp", tmp)
            seen["is_dir"] = tmp.is_dir()
            seen["python"] = tempfile.gettempdir()
            return super().separate(source, track_dir, duration_s, log=log, progress=progress)

    before = os.environ.get("TMPDIR"), tempfile.tempdir
    client, mgr, _ = make(tmp_path, Probe())
    with client:
        data = (tmp_path / "data").resolve()
        outside = os.environ["TMPDIR"]
        jid, j = run_to_end(client)
        assert j["status"] == "done"
        assert Path(outside).resolve() == data / "tmp"          # the process: the data volume
        assert os.environ["TMPDIR"] == outside          # restored after the job
    assert seen["tmp"].resolve() == mgr.job_dir(jid).resolve() / "work" / "tmp" and seen["is_dir"]          # the job: inside it
    assert Path(seen["python"]).resolve() == data / "tmp"          # in-process tempfile: the data volume
    assert listing(mgr.job_dir(jid)) == READY          # work/tmp went with the working files
    assert (os.environ.get("TMPDIR"), tempfile.tempdir) == before          # stop() puts the process back


def test_start_checks_where_audio_may_land(tmp_path, monkeypatch):
    data = tmp_path / "data"
    data.mkdir()
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    blocking, _ = self_audit.runtime_problems(data, str(elsewhere))          # TMPDIR as the operator left it
    assert any("TMPDIR is set outside" in b for b in blocking)
    assert not any("TMPDIR" in b for b in self_audit.runtime_problems(data, str(data / "tmp"))[0])
    assert not any("TMPDIR" in b for b in self_audit.runtime_problems(data, None)[0])          # unset: the app sets it


def test_core_dumps_are_switched_off_and_read_back(tmp_path):
    resource = pytest.importorskip("resource")          # POSIX only; the production container is Linux
    (tmp_path / "tmp").mkdir()
    old = resource.getrlimit(resource.RLIMIT_CORE)
    try:
        self_audit.runtime_problems(tmp_path)
        assert resource.getrlimit(resource.RLIMIT_CORE)[0] == 0
    finally:
        resource.setrlimit(resource.RLIMIT_CORE, old)          # only the soft limit was lowered


def test_production_refuses_to_start_on_a_problem_and_leaves_nothing_changed(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(self_audit, "runtime_problems", lambda data, tmpdir=None: (["core dumps are on"], ["swap is on"]))
    before = (os.environ.get("TMPDIR"), tempfile.tempdir)
    prod = JobManager(Settings(data_dir=tmp_path / "p", cleanup_interval_s=0, production=True), FakeEngine())
    with pytest.raises(RuntimeError, match="core dumps are on"):
        prod.start()
    assert (os.environ.get("TMPDIR"), tempfile.tempdir) == before and not (tmp_path / "p" / "worker.lock").exists()
    dev = JobManager(Settings(data_dir=tmp_path / "d", cleanup_interval_s=0), FakeEngine())
    dev.start()          # development: a warning, and it runs
    try:
        assert "core dumps are on" in caplog.text and "swap is on" in caplog.text and dev.alive()
    finally:
        dev.stop()
    assert (os.environ.get("TMPDIR"), tempfile.tempdir) == before


# ---------------------------------------------------------------- D10: the self-audit

def leftover(path: Path, kind: str = "wav") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"RIFF\0\0\0\0WAVE" + b"x" * 64 if kind == "wav" else b"ID3\x04\0\0" + b"x" * 64)
    return path


def test_the_self_audit_finds_leftover_audio_deletes_it_logs_it_and_raises_an_error(tmp_path, caplog):
    with delivered(tmp_path) as (client, mgr, clock, jid, link):
        jd = mgr.job_dir(jid)
        a = leftover(jd / "work" / "tracks" / "01" / "left.wav")
        b = leftover(jd / "notes.json", "id3")          # audio under a name that says it is not
        mix = jd / "out" / "mix.mp3"
        assert mix.is_file()
        caplog.set_level(logging.ERROR)
        rec = self_audit.run(mgr)
        assert not a.exists() and not b.exists() and mix.is_file()          # the strays go, the live mix stays
        assert len(rec["findings"]) == 2 and all(f["deleted"] and f["job"] == jid for f in rec["findings"])
        assert {f["why"] for f in rec["findings"]} == {"job_past_deletion"} and rec["chain"]["ok"]
        stray = lines(mgr, reason="stray_24h")
        assert len(stray) == 2 and {x["kind"] for x in stray} == {"work"}
        assert lines(mgr, op="audit")[-1]["found"] == 2
        assert any(r.levelno == logging.ERROR and "ALERT" in r.getMessage() for r in caplog.records)
        assert "left.wav" not in json.dumps(rec) and "notes.json" not in json.dumps(rec)
        clean = self_audit.run(mgr)          # nothing left: no error
        assert clean["findings"] == [] and clean["audio_files"] >= 1


def test_the_self_audit_leaves_what_is_allowed(tmp_path, monkeypatch):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "systemtemp"))          # not the machine's real temp folder
    (tmp_path / "systemtemp").mkdir()
    mgr = JobManager(Settings(data_dir=tmp_path / "data", cleanup_interval_s=0), FakeEngine())
    now = mgr.clock()
    ids = {k: f"{i:032x}" for i, k in enumerate(("running", "held", "failed", "orphan_old", "orphan_new"), 1)}
    mgr._jobs[ids["running"]] = {"id": ids["running"], "status": "running"}
    mgr._jobs[ids["held"]] = {"id": ids["held"], "status": "failed", "legal_hold": {"at": now}}
    mgr._jobs[ids["failed"]] = {"id": ids["failed"], "status": "failed"}
    files = {k: leftover(mgr.jobs_dir / v / "uploads" / "01.wav") for k, v in ids.items()}
    old = time.time() - 30 * H
    os.utime(files["orphan_old"], (old, old))
    elsewhere = leftover(mgr.data / "cache" / "x" / "a.wav")
    os.utime(elsewhere, (old, old))
    found, counts = self_audit.scan(mgr, now)
    flagged = {f["path"] for f in found}
    assert flagged == {files["failed"], files["orphan_old"], elsewhere}          # not running, held, or brand new
    assert counts["held_by_legal_hold"] == 1


def test_the_daily_audit_runs_once_a_day_and_emails_the_anchor(tmp_path):
    with delivered(tmp_path) as (client, mgr, clock, jid, link):
        anchors = lambda: [m for m in emails(tmp_path) if "deletion log anchor" in m["subject"]]  # noqa: E731
        rec = self_audit.run_daily(mgr)
        day = deletion_log.iso(clock.t)[:10]
        (mail_,) = anchors()
        seq, tail = mgr.deletions.tail()
        assert rec["anchor_emailed"] and mail_["to"] == "management@quotesdone.com"
        assert rec["log_tail"] == {"seq": seq, "sha256": tail} and mail_["subject"].endswith(f"seq {seq}")
        assert tail in mail_["text"]
        stored = json.loads((tmp_path / "data" / "audits" / f"{day}.json").read_text())
        assert stored["chain"]["ok"] and stored["findings"] == []
        assert self_audit.run_daily(mgr) is None and len(anchors()) == 1          # once a day
        clock.t += 86400
        assert self_audit.run_daily(mgr) and len(anchors()) == 2


def test_a_finding_or_a_broken_chain_is_emailed_to_the_owner(tmp_path):
    with delivered(tmp_path) as (client, mgr, clock, jid, link):
        leftover(mgr.job_dir(jid) / "work" / "left.wav")
        self_audit.run_daily(mgr)
        alerts = [m for m in emails(tmp_path) if "ACTION NEEDED" in m["subject"]]
        assert len(alerts) == 1 and alerts[0]["to"] == "management@quotesdone.com" and "left.wav" not in alerts[0]["text"]
        log = mgr.deletions.path
        log.write_text(log.read_text().replace('"kind":"song"', '"kind":"sung"', 1))
        clock.t += 86400
        rec = self_audit.run_daily(mgr)
        assert not rec["chain"]["ok"]
        assert len([m for m in emails(tmp_path) if "ACTION NEEDED" in m["subject"]]) == 2


# ---------------------------------------------------------------- D11 and the record purges

def test_a_legal_hold_leaves_lines_when_it_is_set_and_lifted(tmp_path):
    with delivered(tmp_path) as (client, mgr, clock, jid, link):
        assert client.post(f"/api/admin/jobs/{jid}/hold", json={"hold": True, "note": "a claim"}, headers=admin).status_code == 200
        clock.t += 25 * H
        assert mgr.cleanup_expired() == [] and (mgr.job_dir(jid) / "out" / "mix.mp3").exists()
        assert client.post(f"/api/admin/jobs/{jid}/hold", json={"hold": False}, headers=admin).status_code == 200
        (s,), (u,) = lines(mgr, op="hold_set"), lines(mgr, op="hold_lifted")
        assert s["job"] == u["job"] == jid and u["since"] and s["seq"] < u["seq"] and "claim" not in json.dumps([s, u])
        assert mgr.cleanup_expired() == [jid]
        (mix,) = lines(mgr, kind="mix")
        assert mix["seq"] > u["seq"] and mix["reason"] == "legal_hold_lifted"          # it outlived its time, and says why


def test_the_six_year_and_seven_year_purges_are_logged(tmp_path):
    with delivered(tmp_path) as (client, mgr, clock, jid, link):
        clock.t += 6.1 * retention.YEAR_S
        mgr.cleanup_expired()
        purged = lines(mgr, op="record_purged")
        assert {x["kind"] for x in purged} == {"record"} and {x["job"] for x in purged} == {jid}
        assert not mgr.job_dir(jid).exists()
        clock.t += 2.1 * retention.YEAR_S
        mgr.cleanup_expired()
        assert "invoice" in {x["kind"] for x in lines(mgr, op="record_purged")}
        assert deletion_log.verify(mgr.deletions.path)["ok"]


# ---------------------------------------------------------------- D9: nothing private in logs

def test_a_billing_error_puts_no_text_in_the_job_log_or_any_log(tmp_path, caplog):
    caplog.set_level(logging.INFO)
    client, mgr, _ = make(tmp_path)

    def boom(job_id, seconds):
        raise ValueError("Alpha - Song (Official Video).mp3 lyrics words")
    mgr.invoices.finalize = boom
    with client:
        jid, j = run_to_end(client)
        assert j["status"] == "done"
        assert any("could not be finalized (ValueError)" in x for x in mgr._jobs[jid]["log"])
        ops = "\n".join(r.getMessage() for r in caplog.records if r.name.startswith("djai"))
        deletions = (tmp_path / "data" / "deletions.jsonl").read_text()
        assert not any("lyrics words" in x or "Official" in x for x in mgr._jobs[jid]["log"])
        for private in ("Alpha", "Beta", "Official", "lyrics words", ".mp3"):
            assert private not in ops and private not in deletions, private


def test_songs_are_gone_and_logged_before_the_job_is_ready_and_before_any_email(tmp_path):
    with delivered(tmp_path) as (client, mgr, clock, jid, link):
        job = mgr._jobs[jid]
        assert job["songs_deleted_at"] <= job["finished_at"] <= job["delivery"]["sent_at"]
        assert {x["kind"] for x in lines(mgr)} >= {"upload", "song"}          # logged by the time it was ready


# ---------------------------------------------------------------- anchors: what the chain alone cannot show

def put(path: Path, rows) -> None:
    """Write lines with plain newlines (text mode would turn them into CRLF on Windows and change every hash)."""
    path.write_bytes(("\n".join(rows) + "\n").encode())


def anchored(tmp_path):
    log = make_log(tmp_path)
    return log, *log.tail()


def rechain(path: Path, edit) -> None:
    """Rewrite the whole file as someone with access could: change a line, then recompute every ``prev``."""
    recs = [json.loads(x) for x in path.read_text().splitlines()]
    prev, out = deletion_log.GENESIS, []
    for rec in recs:
        text = json.dumps({**edit(rec), "prev": prev}, sort_keys=True, separators=(",", ":"))
        prev = hashlib.sha256(text.encode()).hexdigest()
        out.append(text)
    put(path, out)


def test_an_honest_log_matches_its_anchor_and_a_malformed_anchor_is_refused(tmp_path):
    log, seq, tail = anchored(tmp_path)
    ok = deletion_log.verify(log.path, [(seq, tail)])
    assert ok["ok"] and ok["anchors_checked"] == 1
    for bad in ("", "7", "7:xyz", "0:" + "a" * 64, "x:" + "a" * 64):
        with pytest.raises(ValueError):
            deletion_log.parse_anchor(bad)
    assert deletion_log.parse_anchor(f"{seq}:{tail.upper()}") == (seq, tail)


@pytest.mark.parametrize("attack", ["edit the last line", "cut the tail off", "rewrite it all and recompute the chain"])
def test_an_anchor_catches_what_the_chain_alone_cannot(tmp_path, attack):
    log, seq, tail = anchored(tmp_path)
    rows = log.path.read_text().splitlines()
    if attack == "edit the last line":
        rows[-1] = rows[-1].replace('"bytes":5', '"bytes":0')
        put(log.path, rows)
    elif attack == "cut the tail off":
        put(log.path, rows[:-2])
    else:
        rechain(log.path, lambda r: {**r, "bytes": 0} if r["seq"] == 2 else r)
    assert deletion_log.verify(log.path)["ok"]          # the chain is consistent: on its own it sees nothing
    res = deletion_log.verify(log.path, [(seq, tail)])
    assert not res["ok"] and res["error"].startswith("line ")
    data = str(tmp_path)
    assert deletion_log.main(["--data", data, "verify"]) == 0
    assert deletion_log.main(["--data", data, "verify", "--anchor", f"{seq}:{tail}"]) == 1


def test_the_daily_audit_and_the_report_check_every_emailed_anchor(tmp_path):
    with delivered(tmp_path) as (client, mgr, clock, jid, link):
        first = self_audit.run_daily(mgr)
        seq, tail = first["log_tail"]["seq"], first["log_tail"]["sha256"]
        data = tmp_path / "data"
        pack = deletion_log.report(data, job=jid)
        assert pack["chain"]["ok"] and pack["chain"]["anchors_checked"] == 1
        assert pack["anchors"] == [{"seq": seq, "emailed_sha256": tail, "sha256_now": tail, "match": True}]
        mgr.deletions.event("hold_set", jid)          # more lines after the anchor are fine
        clock.t += 86400
        assert self_audit.run_daily(mgr)["chain"]["ok"]
        log = mgr.deletions.path
        rows = log.read_text().splitlines()
        rows[seq - 1] = rows[seq - 1].replace('"found":0', '"found":9')          # edit the anchored line itself
        assert rows[seq - 1] != log.read_text().splitlines()[seq - 1]
        put(log, rows)
        pack = deletion_log.report(data, job=jid)
        assert not pack["chain"]["ok"] and pack["anchors"][0]["match"] is False and pack["anchors"][0]["sha256_now"] != tail
        assert deletion_log.main(["--data", str(data), "verify"]) == 1          # the anchors in audits/ are used by default
        clock.t += 86400
        bad = self_audit.run_daily(mgr)
        assert not bad["chain"]["ok"] and bad["chain"]["error"].startswith("line ")
        assert any("ACTION NEEDED" in m["subject"] for m in emails(tmp_path))


# ---------------------------------------------------------------- several processes

def test_two_processes_appending_at_once_do_not_fork_the_chain(tmp_path):
    import subprocess
    import sys
    path = tmp_path / "deletions.jsonl"
    code = "\n".join([
        "import sys",
        "from djai.lean.web.deletion_log import DeletionLog",
        "log = DeletionLog(sys.argv[1])",
        "for i in range(40):",
        "    log.append({'op': 'audit', 'job': None, 'found': i, 'who': sys.argv[2]})"])
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src"), "PYTHONUTF8": "1"}
    procs = [subprocess.Popen([sys.executable, "-c", code, str(path), who], env=env) for who in "ab"]
    assert [p.wait(120) for p in procs] == [0, 0]
    res = deletion_log.verify(path)
    assert res["ok"], res
    rows = [json.loads(x) for x in path.read_text().splitlines()]
    assert res["lines"] == 80 and [r["seq"] for r in rows] == list(range(1, 81)) and {r["who"] for r in rows} == {"a", "b"}
    mine, other = deletion_log.DeletionLog(path), deletion_log.DeletionLog(path)
    mine.append({"op": "audit", "job": None})
    other.append({"op": "audit", "job": None})
    mine.append({"op": "audit", "job": None})          # `mine` is stale: the size changed, so it reads the tail again
    assert deletion_log.verify(path)["lines"] == 83


# ---------------------------------------------------------------- hashing off the lock

def test_status_submit_and_download_do_not_wait_for_the_hashing_before_a_deletion(tmp_path, monkeypatch):
    started, release = threading.Event(), threading.Event()
    real = deletion_log.file_sha256

    def slow(p):
        started.set()
        assert release.wait(60)
        return real(p)

    monkeypatch.setattr(deletion_log, "file_sha256", slow)
    client, mgr, clock = make(tmp_path, public_url="https://mix.example.test")
    with client:
        jid = post(client, THREE[:2]).json()["id"]
        assert started.wait(60)          # the worker is hashing the finished job's uploads
        assert mgr.current == jid and mgr._jobs[jid]["status"] == "running"
        assert mgr._lock.acquire(timeout=1)          # the lock that status, downloads and submits need is free
        mgr._lock.release()
        t0 = time.monotonic()
        assert client.get(f"/api/jobs/{jid}").status_code == 200
        assert post(client, THREE[1:]).status_code == 201 and time.monotonic() - t0 < 5
        release.set()
        wait_for(client, jid, lambda j: j["status"] == "done")
        uploads = [x for x in lines(mgr) if x["kind"] == "upload"]
        assert uploads and all(len(x["sha256"]) == 64 for x in uploads) and lines(mgr, kind="song")


def test_a_hash_taken_ahead_is_reused_only_while_size_and_mtime_are_unchanged(tmp_path):
    f = tmp_path / "up" / "a.mp3"
    f.parent.mkdir()
    f.write_bytes(b"ID3" + b"x" * 50)
    cache: dict = {}
    (first,) = deletion_log.inventory(f, tmp_path, "upload", cache)
    assert cache and first["sha256"] == hashlib.sha256(f.read_bytes()).hexdigest()
    cache[next(iter(cache))] = "f" * 64          # a marker: used while the file is unchanged ...
    assert deletion_log.inventory(f, tmp_path, "upload", cache)[0]["sha256"] == "f" * 64
    f.write_bytes(b"ID3" + b"y" * 60)          # ... and ignored once the file has changed
    assert deletion_log.inventory(f, tmp_path, "upload", cache)[0]["sha256"] == hashlib.sha256(f.read_bytes()).hexdigest()
    (stem,) = deletion_log.inventory(f, tmp_path, "stem", cache)          # intermediates are not hashed
    assert stem["sha256"] is None and stem["bytes"] == f.stat().st_size and stem["mtime"]


# ---------------------------------------------------------------- one door for deletions

def test_log_deletion_is_the_door_for_code_with_no_manager_and_knows_its_reasons(tmp_path, monkeypatch):
    monkeypatch.setattr(deletion_log, "ACTIVE", None)
    mgr = JobManager(Settings(data_dir=tmp_path / "data", cleanup_interval_s=0), FakeEngine())
    assert deletion_log.ACTIVE is mgr.deletions
    a, b, c = (tmp_path / "data" / n for n in ("a.wav", "b.wav", "c.wav"))
    for f in (a, b, c):
        f.parent.mkdir(exist_ok=True)
        f.write_bytes(b"RIFF\0\0\0\0WAVE")
    deletion_log.log_deletion(a, "account_deleted", kind="upload")
    retention.log_deletion(mgr, b, "account_deleted", job_id="b" * 32, kind="upload")
    with pytest.raises(ValueError):
        deletion_log.log_deletion(c, "because I felt like it")
    assert c.exists() and not a.exists() and not b.exists()
    first, second = lines(mgr)
    assert first["reason"] == second["reason"] == "account_deleted" and len(first["sha256"]) == 64
    assert second["job"] == "b" * 32 and {"account_deleted", "legal_hold_lifted"} <= deletion_log.REASONS


def test_mvsep_discards_go_through_the_log(tmp_path, monkeypatch):
    from djai.lean.web import mvsep
    from test_lean_web import FakeSession
    log = deletion_log.DeletionLog(tmp_path / "deletions.jsonl")
    monkeypatch.setattr(deletion_log, "ACTIVE", log)
    client = mvsep.MvsepClient("key", session=FakeSession(), sleep=lambda s: None)
    source = tmp_path / "big.wav"
    source.write_bytes(b"x")
    monkeypatch.setattr(mvsep, "MAX_UPLOAD_BYTES", 0)
    monkeypatch.setattr(mvsep.subprocess, "run", lambda cmd, check: Path(cmd[-1]).write_bytes(b"ID3"))
    monkeypatch.setattr(client, "create", lambda audio: "abc123.mp3")
    client.fetch_stems(source, tmp_path / "stems", 200)
    (copy,) = log.read()
    assert copy["kind"] == "temp" and copy["reason"] == "temp_discarded" and copy["bytes"] == 3 and copy["sha256"] is None
    monkeypatch.setattr(mvsep, "MAX_STEM_BYTES", 2)          # a stem that turns out too large is discarded half written
    with pytest.raises(mvsep.MvsepRefused):
        client.download("https://de2.mvsep.com/storage/p/x_a.mp3", tmp_path / "a.mp3")
    stem = log.read()[-1]
    assert not (tmp_path / "a.mp3.part").exists() and stem["kind"] == "stem" and stem["reason"] == "temp_discarded"
    assert deletion_log.verify(log.path)["ok"]


# ---------------------------------------------------------------- upload spool files and the raw TMPDIR

def test_upload_spool_files_live_under_the_data_volume_and_a_leftover_is_swept_and_logged(tmp_path):
    client, mgr, clock = make(tmp_path)
    with client:
        data = (tmp_path / "data").resolve()
        seen = []
        t = threading.Thread(target=lambda: seen.append(Path(tempfile.gettempdir()).resolve()))          # a request thread
        t.start()
        t.join()
        assert seen == [data / "tmp"]
        with tempfile.NamedTemporaryFile(delete=False) as f:          # what a killed upload leaves: a named temp file
            f.write(b"ID3" + b"x" * 64)
        leftover_ = Path(f.name)
        assert leftover_.parent.resolve() == data / "tmp"
        old = time.time() - 2 * 3600
        os.utime(leftover_, (old, old))
        mgr.current = "a" * 32          # a running job's own temp files are left alone
        assert self_audit.run(mgr)["findings"] == [] and leftover_.exists()
        mgr.current = None
        rec = self_audit.run(mgr)
        assert not leftover_.exists()
        assert [(x["kind"], x["why"], x["deleted"]) for x in rec["findings"]] == [("temp", "outside_jobs", True)]
        (line,) = lines(mgr, reason="stray_24h")
        assert line["kind"] == "temp" and line["job"] is None and leftover_.name not in mgr.deletions.path.read_text()


def test_production_refuses_a_tmpdir_outside_the_data_volume_and_starts_with_one_inside(tmp_path, monkeypatch):
    monkeypatch.setenv("TMPDIR", str(tmp_path / "elsewhere"))
    prod = JobManager(Settings(data_dir=tmp_path / "data", cleanup_interval_s=0, production=True), FakeEngine())
    with pytest.raises(RuntimeError, match="TMPDIR is set outside DJAI_DATA"):
        prod.start()
    assert os.environ["TMPDIR"] == str(tmp_path / "elsewhere") and not (tmp_path / "data" / "worker.lock").exists()
    monkeypatch.setenv("TMPDIR", str(tmp_path / "data" / "tmp"))
    prod.start()
    try:
        assert prod.alive()
    finally:
        prod.stop()


# ---------------------------------------------------------------- engine temp files go through the log too

def active_log(tmp_path, monkeypatch):
    log = deletion_log.DeletionLog(tmp_path / "deletions.jsonl")
    monkeypatch.setattr(deletion_log, "ACTIVE", log)
    return log


def test_the_engines_scratch_folder_is_logged_when_it_is_dropped(tmp_path, monkeypatch):
    import gc
    from djai.lean.discard import ScratchDir
    log = active_log(tmp_path, monkeypatch)
    scratch = ScratchDir("ears_")
    folder = Path(scratch.name)
    (folder / "mix.wav").write_bytes(b"RIFF\0\0\0\0WAVE" + b"x" * 100)
    del scratch
    gc.collect()
    assert not folder.exists()
    (line,) = log.read()
    assert line["kind"] == "temp" and line["reason"] == "temp_discarded" and line["bytes"] == 112 and line["sha256"] is None
    monkeypatch.setattr(deletion_log, "ACTIVE", None)          # outside the web app: a plain delete
    other = ScratchDir("ears_")
    path = Path(other.name)
    other.cleanup()
    assert not path.exists() and len(log.read()) == 1


def test_the_critics_decoded_mix_is_discarded_through_the_log(tmp_path, monkeypatch):
    import gc
    import numpy as np
    import soundfile as sf
    from djai.lean.ears import stream
    log = active_log(tmp_path, monkeypatch)
    monkeypatch.setattr(stream.subprocess, "run", lambda cmd, check: sf.write(
        cmd[-1], np.zeros((4410, 2), np.float32), 22050, subtype="FLOAT"))
    wav, tmp = stream.decoded_wav(tmp_path / "mix.mp3", 22050)
    folder = Path(tmp.name)
    assert folder.name.startswith("ears_") and folder.exists()
    del wav, tmp
    gc.collect()
    assert not folder.exists()
    (line,) = log.read()
    assert line["kind"] == "temp" and line["reason"] == "temp_discarded" and line["bytes"] > 0


def test_a_revise_rounds_audio_is_discarded_through_the_log(tmp_path, monkeypatch):
    from djai.lean import revise_loop
    log = active_log(tmp_path, monkeypatch)
    rd = tmp_path / "round_1"
    (rd / "decks").mkdir(parents=True)
    (rd / "decks" / "01.npy").write_bytes(b"\x93NUMPY" + b"0" * 40)
    (rd / "prepared_1.wav").write_bytes(b"RIFF\0\0\0\0WAVE")
    keep = next(iter(revise_loop.KEEP_FILES))
    (rd / keep).write_text("{}")
    revise_loop._strip(rd)
    assert [p.name for p in rd.iterdir()] == [keep]
    assert sorted(x["bytes"] for x in log.read()) == [12, 46] and {x["reason"] for x in log.read()} == {"temp_discarded"}


def test_engine_deletions_without_a_log_in_production_warn_once(tmp_path, monkeypatch, caplog):
    from djai.lean import discard as discard_mod
    monkeypatch.setattr(deletion_log, "ACTIVE", None)
    monkeypatch.setattr(discard_mod, "_warned", False)
    monkeypatch.setenv("DJAI_PRODUCTION", "1")
    for n in range(3):
        f = tmp_path / f"{n}.wav"
        f.write_bytes(b"RIFF")
        discard_mod.discard(f)
        assert not f.exists()
    assert caplog.text.count("deletion log not active; engine temp deletions unlogged") == 1
    caplog.clear()
    monkeypatch.setattr(discard_mod, "_warned", False)
    monkeypatch.delenv("DJAI_PRODUCTION")
    discard_mod.discard(tmp_path)          # development: no warning
    assert "not active" not in caplog.text


def test_starting_the_app_makes_its_log_the_active_one(tmp_path, monkeypatch):
    monkeypatch.setattr(deletion_log, "ACTIVE", None)
    mgr = JobManager(Settings(data_dir=tmp_path / "data", cleanup_interval_s=0), FakeEngine())
    monkeypatch.setattr(deletion_log, "ACTIVE", None)
    mgr.start()
    try:
        assert deletion_log.ACTIVE is mgr.deletions
    finally:
        mgr.stop()
    assert deletion_log.ACTIVE is None


def test_the_hash_cache_is_bounded(tmp_path, monkeypatch):
    monkeypatch.setattr(deletion_log, "HASH_CACHE_MAX", 3)
    cache: dict = {}
    for n in range(6):
        f = tmp_path / f"f{n}.mp3"
        f.write_bytes(b"ID3" + bytes([n]) * 10)
        deletion_log.inventory(f, tmp_path, "upload", cache)
    assert len(cache) == 3
