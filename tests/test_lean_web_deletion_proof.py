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
import time
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from djai.lean.web import deletion_log, mail, retention, self_audit  # noqa: E402
from djai.lean.web.jobs import JobManager, Settings  # noqa: E402
from test_lean_web import THREE, FakeEngine, post, wait_for  # noqa: E402
from test_lean_web_flow import emails, link_path  # noqa: E402
from test_lean_web_retention import (  # noqa: E402
    READY, TOKEN, H, RealFilesEngine, listing, make, run_to_end, worker_done)

NAMES = ("Alpha", "Beta", "Gamma", "Song", "Track", "Official", ".mp3", ".wav", "mix.mp3", "uploads/", "songs/")
FIELDS = {"seq", "at", "prev", "op", "job", "kind", "sha256", "bytes", "created", "method", "reason", "hash_error",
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
            assert x["job"] == jid and len(x["sha256"]) == 64 and isinstance(x["bytes"], int) and x["created"]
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
    assert all(r.headers.get(k.lower()) == v for k, v in HEADERS.items()), (url, dict(r.headers))


def test_every_response_that_carries_a_link_is_never_cached_or_transformed(tmp_path):
    with delivered(tmp_path) as (client, mgr, clock, jid, link):
        for url in (f"/api/jobs/{jid}/mix.mp3", f"/api/jobs/{jid}/mix.mp3?download=1", link):
            r = client.get(url)
            assert r.status_code == 200, url
            no_store(r, url)
            r = client.get(url, headers={"Range": "bytes=0-9"})
            assert r.status_code == 206, url
            no_store(r, url)
        for url in (f"/api/jobs/{jid}", f"/api/jobs/{jid}/invoice", f"/api/jobs/{jid}/invoice.html"):          # the job id is a bearer link
            r = client.get(url)
            assert r.status_code == 200, url
            no_store(r, url)
        clock.t += 25 * H
        for url in (f"/api/jobs/{jid}/mix.mp3", link):
            r = client.get(url)
            assert r.status_code == 410, url
            no_store(r, url)
            no_store(client.get(url, headers={"accept": "text/html"}), url)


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
    monkeypatch.setattr(tempfile, "tempdir", str(elsewhere))
    blocking, _ = self_audit.runtime_problems(data)
    assert any("temporary files" in b for b in blocking)
    monkeypatch.setattr(tempfile, "tempdir", str(data / "tmp"))
    (data / "tmp").mkdir()
    assert not any("temporary files" in b for b in self_audit.runtime_problems(data)[0])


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
    monkeypatch.setattr(self_audit, "runtime_problems", lambda data: (["core dumps are on"], ["swap is on"]))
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
        assert lines(mgr, kind="mix")[0]["seq"] > u["seq"]          # the mix outlived its time, and the log says why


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
