"""The customer flow (owner, 5 Nov 2026): zip upload, 24 h link by email, hidden process, one line per
track, "My mixes", AED pricing up to 8 hours. The audio engine is mocked (``FakeEngine``); the clock is simulated."""
from __future__ import annotations

import io
import json
import logging
import re
import smtplib
import stat
import time
import zipfile
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from djai.lean import cli, revise_loop  # noqa: E402
from djai.lean.web import mail, pricing, zipsafe  # noqa: E402
from djai.lean.web.app import create_app  # noqa: E402
from djai.lean.web.guards import RedactDownloadTokens  # noqa: E402
from djai.lean.web.jobs import LeanEngine, Settings  # noqa: E402
from test_lean_web import ORDER, THREE, FakeEngine, sign_in, corrupt, critic_report, detail, song, wait_for  # noqa: E402

H = 3600.0
TOKEN = "x-admin"
ADMIN = {"X-Admin-Token": TOKEN}
A, B, C = song(118, tag="a"), song(120, tag="b"), song(122, tag="c")
PUBLIC_KEYS = {"id", "state", "percent", "tracks", "notes", "message", "created_at", "expires_at", "expired",
               "retention_hours", "invoice", "emailed", "withdrawn", "mix"}
TRACK_KEYS = {"title", "bpm", "camelot", "key", "energy"}
SECRET_WORDS = re.compile(r"stem|demucs|critic|whisper|mvsep|separat|model|stage|score|verdict|finding|traceback", re.I)


class Clock:
    def __init__(self, t=1_800_000_000.0):
        self.t = t

    def __call__(self):
        return self.t


def make(tmp_path, engine=None, clock=None, **kw):
    settings = Settings(data_dir=tmp_path / "data", cleanup_interval_s=0, admin_token=TOKEN,
                        public_url="https://mix.example.test", **kw)
    client = TestClient(create_app(settings, engine or FakeEngine(), clock=clock or Clock()))
    sign_in(client)
    return client


def zipped(*members, compression=zipfile.ZIP_DEFLATED) -> bytes:
    """``members``: (name, bytes) or a ready ZipInfo with its bytes."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression) as z:
        for name, data in members:
            z.writestr(name, data)
    return buf.getvalue()


def order(client, *files, **extra):
    return client.post("/api/jobs", data={**ORDER, **extra},
                       files=[("files", (n, d, "application/octet-stream")) for n, d in files])


def finished(client, *files):
    r = order(client, *(files or THREE))
    assert r.status_code == 201, r.text
    return r.json()["id"], wait_for(client, r.json()["id"], lambda j: j["status"] in ("done", "failed", "review"))


def emails(tmp_path) -> list[dict]:
    p = tmp_path / "mail.jsonl"
    return mail.read_dryrun(p)


def link_path(message: dict) -> str:
    return re.search(r"https://mix\.example\.test(/download/\S+)", message["text"]).group(1)


def fail_mail(monkeypatch):
    def nope(settings, msg):
        raise smtplib.SMTPServerDisconnected("connection lost for client@example.com")
    monkeypatch.setattr(mail, "transport", nope)


# ---------------------------------------------------------------- zip upload

def test_zip_upload_keeps_only_the_songs(tmp_path):
    z = zipped(("album/02 Two.mp3", B), ("album/01 One.mp3", A), ("__MACOSX/album/._01 One.mp3", b"junk"),
               ("album/.hidden.mp3", C), ("album/cover.jpg", b"\xff\xd8"), ("Thumbs.db", b"x"), ("album/notes.txt", b"x"))
    class Listing(FakeEngine):
        def render(self, songs, work, out):
            self.uploads = sorted(p.name for p in (Path(out).parent / "uploads").iterdir())
            return super().render(songs, work, out)

    eng = Listing()
    with make(tmp_path, eng) as client:
        jid, job = finished(client, ("songs.zip", z))
        assert job["status"] == "done"
        assert [s["title"] for s in job["songs"]] == ["01 One", "02 Two"]          # sorted, base names only
        assert eng.uploads == ["01 One.mp3", "02 Two.mp3"]
        evidence = json.loads((tmp_path / "data" / "jobs" / jid / "attestation.json").read_text(encoding="utf-8"))
        assert len(evidence["files_sha256"]) == 2


def test_zip_can_sit_beside_files_and_names_do_not_collide(tmp_path):
    with make(tmp_path) as client:
        _, job = finished(client, ("a.mp3", A), ("more.zip", zipped(("one/a.mp3", B), ("two/a.mp3", C))))
        assert sorted(s["stored"] for s in job["songs"]) == ["a (2).mp3", "a (3).mp3", "a.mp3"]


@pytest.mark.parametrize("name", ["../evil.mp3", "a/../../evil.mp3", "/etc/evil.mp3", "C:/evil.mp3", "..\\evil.mp3"],
                         ids=["up", "deep", "absolute", "drive", "backslash"])
def test_zip_with_a_climbing_path_is_rejected_whole(tmp_path, name):
    with make(tmp_path) as client:
        r = order(client, ("x.zip", zipped(("good.mp3", A), ("good2.mp3", B), (name, C))))
        assert r.status_code == 400 and "unsafe" in r.json()["detail"]
    assert not list(tmp_path.rglob("evil.mp3")) and not list(tmp_path.rglob("good.mp3"))


def test_zip_with_a_link_is_rejected(tmp_path):
    link = zipfile.ZipInfo("link.mp3")
    link.external_attr = (stat.S_IFLNK | 0o777) << 16
    with make(tmp_path) as client:
        r = order(client, ("x.zip", zipped(("a.mp3", A), ("b.mp3", B), (link, b"/etc/passwd"))))
        assert r.status_code == 400 and "unsafe" in r.json()["detail"]


@pytest.mark.parametrize("name", ["inner.zip", "inner.rar", "dir/inner.7z", "inner.tar.gz"])
def test_nested_archive_is_rejected(tmp_path, name):
    with make(tmp_path) as client:
        r = order(client, ("x.zip", zipped(("a.mp3", A), ("b.mp3", B), (name, zipped(("c.mp3", C))))))
        assert r.status_code == 415 and "another archive" in r.json()["detail"]


@pytest.mark.parametrize("fake", [zipped(("c.mp3", C)), b"this is text", corrupt("c")],
                         ids=["zip-as-mp3", "text-as-mp3", "unreadable-audio"])
def test_zip_member_must_really_be_audio(tmp_path, fake):
    with make(tmp_path) as client:
        r = order(client, ("x.zip", zipped(("a.mp3", A), ("b.mp3", B), ("c.mp3", fake))))
        assert r.status_code == 415 and "c.mp3" in r.json()["detail"]
        assert not list((tmp_path / "data" / "jobs").iterdir())          # nothing stays of a refused upload


def test_zip_bomb_by_ratio_is_refused_before_writing(tmp_path, monkeypatch):
    writes = []
    monkeypatch.setattr(zipsafe, "extract_member", lambda *a: writes.append(a))
    with make(tmp_path) as client:
        r = order(client, ("x.zip", zipped(("a.wav", b"\0" * (20 * 1024 * 1024)), ("b.mp3", B))))
        assert r.status_code == 413 and "expands" in r.json()["detail"]
    assert not writes


def test_zip_limits_on_total_and_one_file_and_entries(tmp_path, monkeypatch):
    noise = __import__("os").urandom(2 * 1024 * 1024)
    big = zipped(("a.mp3", b"ID3" + noise), ("b.mp3", b"ID3" + noise[::-1]))
    with make(tmp_path / "t", max_file_mb=100, max_total_mb=3) as client:
        r = order(client, ("x.zip", big))
        assert r.status_code == 413 and "total" in r.json()["detail"]
    with make(tmp_path / "f", max_file_mb=1) as client:
        r = order(client, ("x.zip", big))
        assert r.status_code == 413 and "size limit" in r.json()["detail"]
    monkeypatch.setattr(zipsafe, "MAX_ENTRIES", 2)
    with make(tmp_path / "e") as client:
        r = order(client, ("x.zip", zipped(("a.mp3", A), ("b.mp3", B), ("c.mp3", C))))
        assert r.status_code == 413 and "too many" in r.json()["detail"]


def test_zip_file_list_is_measured_before_it_is_loaded(monkeypatch):
    monkeypatch.setattr(zipsafe, "MAX_ENTRIES", 2)
    with pytest.raises(zipsafe.ZipRejected, match="too many"):
        zipsafe.check_directory(io.BytesIO(zipped(("a.mp3", A), ("b.mp3", B), ("c.mp3", C))))
    monkeypatch.setattr(zipsafe, "MAX_ENTRIES", 2000)
    zipsafe.check_directory(io.BytesIO(zipped(("a.mp3", A), ("b.mp3", B), ("c.mp3", C))))
    zipsafe.check_directory(io.BytesIO(b"not a zip"))
    # a small classic record cannot hide a huge Zip64 one
    record = b"PK" + bytes(28) + (10 ** 9).to_bytes(8, "little") + (10 ** 11).to_bytes(8, "little") + bytes(8)
    locator = b"PK" + bytes(4) + (0).to_bytes(8, "little") + bytes(4)
    classic = b"PK" + bytes(6) + (3).to_bytes(2, "little") + (9).to_bytes(4, "little") + bytes(6)
    with pytest.raises(zipsafe.ZipRejected, match="too many"):
        zipsafe.check_directory(io.BytesIO(record + locator + classic))


def test_zip_counts_against_the_jobs_file_limit(tmp_path):
    with make(tmp_path, max_files=2) as client:
        r = order(client, ("x.zip", zipped(("a.mp3", A), ("b.mp3", B), ("c.mp3", C))))
        assert r.status_code == 400 and "Too many" in r.json()["detail"]


def test_zip_header_cannot_lie_about_its_size(tmp_path):
    buf = io.BytesIO(zipped(("a.mp3", A + b"\0" * 5000)))
    with zipfile.ZipFile(buf) as z:
        info = z.infolist()[0]
        real = info.file_size
        with pytest.raises(zipsafe.ZipRejected):          # the running count stops at the budget
            zipsafe.extract_member(z, info, tmp_path / "out.mp3", budget=real - 1)
        info.file_size = real // 2                        # zipfile stops there, and the checksum no longer matches
        with pytest.raises((zipsafe.ZipRejected, zipfile.BadZipFile)):
            zipsafe.extract_member(z, info, tmp_path / "out.mp3", budget=real)


def test_password_protected_member_is_refused(tmp_path):
    with zipfile.ZipFile(io.BytesIO(zipped(("a.mp3", A)))) as z:
        z.infolist()[0].flag_bits |= 1
        with pytest.raises(zipsafe.ZipRejected, match="password"):
            zipsafe.audio_members(z, (".mp3",), 10 ** 9, 10 ** 9)


@pytest.mark.parametrize("body,status", [(b"not a zip at all", 400), (zipped(("a.mp3", A)), 400),
                                         (zipped(("readme.txt", b"x")), 400), (zipped(("a.mp3", A), ("b.mp3", A)), 400)],
                         ids=["garbage", "one-song", "no-songs", "same-song-twice"])
def test_zip_that_cannot_make_a_mix(tmp_path, body, status):
    with make(tmp_path) as client:
        assert order(client, ("x.zip", body)).status_code == status


def test_utf8_names_without_the_flag_keep_their_script():
    info = zipfile.ZipInfo("x")
    info.filename = "أغنية.mp3".encode().decode("cp437")          # what Python reads from such a zip
    assert zipsafe.member_name(info) == "أغنية.mp3"


# ---------------------------------------------------------------- 24 hours, from the send

def test_defaults_are_the_owners():
    s = Settings(data_dir=Path("x"))
    assert s.retention_hours == 24 and s.max_minutes == 240 and s.mail_hold_hours == 24 and s.revise_rounds == 0
    assert s.service_area == "AE" and s.analytics is False and s.production is False


def test_link_works_24_hours_from_the_email_then_410(tmp_path):
    clock = Clock()
    with make(tmp_path, clock=clock) as client:
        jid, job = finished(client)
        assert job["expires_at"] == pytest.approx(clock.t + 24 * H)
        message = emails(tmp_path)[0]
        path = link_path(message)
        clock.t += 24 * H - 60
        r = client.get(path)
        assert r.status_code == 200 and r.headers["content-type"].startswith("audio/mpeg")
        assert "attachment" in r.headers["content-disposition"] and r.headers["referrer-policy"] == "no-referrer"
        assert client.get(path, headers={"Range": "bytes=0-9"}).status_code == 206
        clock.t += 60
        for url in (path, f"/api/jobs/{jid}/mix.mp3"):
            gone = client.get(url)
            assert gone.status_code == 410 and "24 hours" in gone.json()["detail"] and "new order" in gone.json()["detail"]
        assert client.app.state.manager.cleanup_expired() == [jid]
        assert not (tmp_path / "data" / "jobs" / jid / "out" / "mix.mp3").exists()
        assert client.get(path).status_code == 410
        assert client.get(f"/api/jobs/{jid}").json()["expired"] is True


def test_email_says_what_the_owner_asked_and_only_goes_to_the_customer(tmp_path):
    with make(tmp_path) as client:
        finished(client)
    message = emails(tmp_path)[0]
    assert message["to"] == ORDER["email"] and message["subject"] == "Your mix is ready · مكسك جاهز"
    assert message["reply_to"] == "support@sonobolt.com"          # C16: always
    for part in (message["text"], message["html"]):
        for words in ("24 hours", "only copy", "no backup", "cannot be restored", "cannot be responsible", "new order",
                      "at no charge", "Gulf Standard Time", "Hello Test", "AED", "unless the fault is ours",
                      "write to support@sonobolt.com", "مكسك جاهز", "ما لم يكن الخطأ من جانبنا",
                      "E Trader (Professional) licence no. 1633275 (Dubai DET)", "رخصة تاجر (مهنية) رقم 1633275"):
            assert words in part, words
        assert "reply to this email" not in part
    assert not SECRET_WORDS.search(message["text"])


def test_email_failure_holds_the_mix_and_the_clock_starts_at_success(tmp_path, monkeypatch):
    clock = Clock()
    real = mail.transport
    fail_mail(monkeypatch)
    with make(tmp_path, clock=clock) as client:
        manager = client.app.state.manager
        jid, job = finished(client)
        assert job["status"] == "done" and job["expires_at"] is None and job["delivery"]["state"] == "pending"
        assert job["delivery"]["last_error"] == "SMTPServerDisconnected"          # no address in the record
        public = client.get(f"/api/jobs/{jid}").json()
        assert public["state"] == "ready" and public["emailed"] is False and public["expires_at"] is None
        clock.t += 12 * H                                                         # the 24 h clock has not started: nothing is lost
        assert manager.cleanup_expired() == []
        assert detail(client, jid)["delivery"]["attempts"] >= 2
        assert client.get(f"/api/jobs/{jid}/mix.mp3").status_code == 200
        monkeypatch.setattr(mail, "transport", real)
        clock.t += 5 * H
        assert manager.cleanup_expired() == []
        job = detail(client, jid)
        assert job["delivery"]["state"] == "sent" and job["expires_at"] == pytest.approx(clock.t + 24 * H)
        assert client.get(f"/api/jobs/{jid}").json()["emailed"] is True
        assert len(emails(tmp_path)) == 1


def broken_save(manager, monkeypatch, when):
    """``_save`` raises while ``when(delivery)``. Returns the switch: empty the list to mend the disk."""
    real, broken = manager._save, [True]

    def save(job):
        if broken and when(job.get("delivery") or {}):
            raise OSError("disk busy")
        real(job)

    monkeypatch.setattr(manager, "_save", save)
    return broken


def on_disk(manager, jid):
    return json.loads((manager.job_dir(jid) / "job.json").read_text(encoding="utf-8"))


def test_a_save_error_after_the_email_keeps_the_mix_and_the_job_then_saves_again(tmp_path, monkeypatch, caplog):
    clock = Clock()
    with make(tmp_path, clock=clock) as client:
        manager = client.app.state.manager
        broken = broken_save(manager, monkeypatch, lambda d: d.get("state") == "sent")
        jid, _ = finished(client)
        job = wait_for(client, jid, lambda j: manager.current is None)            # the worker has finished unwinding
        assert job["status"] == "done" and job["delivery"]["state"] == "sent"
        assert job["expires_at"] == pytest.approx(clock.t + 24 * H) and job["invoice"]["status"] != "void"
        assert client.get(f"/api/jobs/{jid}/mix.mp3").status_code == 200
        assert client.get(link_path(emails(tmp_path)[0])).status_code == 200      # the link in the customer's hands
        assert on_disk(manager, jid)["delivery"]["state"] == "pending" and "save_failed" in caplog.text
        broken.clear()
        clock.t += H
        assert manager.cleanup_expired() == []
        saved = on_disk(manager, jid)
        assert saved["delivery"]["state"] == "sent" and saved["expires_at"] == job["expires_at"]
        assert len(emails(tmp_path)) == 1 and client.get(f"/api/jobs/{jid}/mix.mp3").status_code == 200
        assert detail(client, jid)["songs_deleted_at"]                            # the deletion that was owed, too


def test_a_save_error_before_the_email_sends_no_link_it_could_lose_and_tries_again(tmp_path, monkeypatch):
    clock = Clock()
    with make(tmp_path, clock=clock) as client:
        manager = client.app.state.manager
        broken = broken_save(manager, monkeypatch, lambda d: d.get("token_sha256") and d.get("state") == "pending")
        jid = order(client, *THREE).json()["id"]
        for _ in range(500):                      # not ``wait_for``, which waits for a first send
            job = detail(client, jid)
            if job["status"] not in ("queued", "running") and not manager.current:
                break
            time.sleep(0.02)
        assert job["status"] == "done" and job["delivery"]["state"] == "pending" and emails(tmp_path) == []
        broken.clear()
        clock.t += H
        manager.cleanup_expired()
        assert on_disk(manager, jid)["delivery"]["state"] == "sent" and len(emails(tmp_path)) == 1
        assert client.get(link_path(emails(tmp_path)[0])).status_code == 200


def test_retry_queue_survives_a_restart(tmp_path, monkeypatch):
    clock = Clock()
    real = mail.transport
    fail_mail(monkeypatch)
    with make(tmp_path, clock=clock) as client:
        jid, _ = finished(client)
    monkeypatch.setattr(mail, "transport", real)
    clock.t += H
    with make(tmp_path, clock=clock) as client2:
        job = detail(client2, jid)
        assert job["delivery"]["state"] == "pending" and job["expires_at"] is None
        client2.app.state.manager.cleanup_expired()
        job = detail(client2, jid)
        assert job["delivery"]["state"] == "sent" and job["expires_at"] == pytest.approx(clock.t + 24 * H)


def test_after_the_cap_the_order_is_void_not_charged(tmp_path, monkeypatch):
    clock = Clock()
    fail_mail(monkeypatch)
    with make(tmp_path, clock=clock) as client:
        manager = client.app.state.manager
        jid, _ = finished(client)
        clock.t += 25 * H          # past the 24 h the email is retried
        assert manager.cleanup_expired() == [jid]
        public = client.get(f"/api/jobs/{jid}").json()
        assert public["state"] == "failed" and public["expired"] is True
        inv = client.get(f"/api/jobs/{jid}/invoice").json()
        assert inv["status"] == "void" and "nothing is owed" in inv["status_note"]
        assert not (tmp_path / "data" / "jobs" / jid / "out" / "mix.mp3").exists()


def test_no_mail_server_configured_never_starts_the_clock(tmp_path, monkeypatch):
    monkeypatch.delenv("DJAI_MAIL_DRYRUN")
    with make(tmp_path) as client:
        jid, job = finished(client)
        assert job["delivery"]["state"] == "pending" and job["expires_at"] is None
        assert client.get("/api/admin/health", headers=ADMIN).json()["mail_ok"] is False


def test_resend_is_the_owners_and_gives_a_new_link_and_period(tmp_path):
    clock = Clock()
    with make(tmp_path, clock=clock) as client:
        jid, _ = finished(client)
        old = link_path(emails(tmp_path)[0])
        assert client.post(f"/api/admin/jobs/{jid}/resend").status_code == 403
        clock.t += 25 * H                                                          # expired, not yet swept
        r = client.post(f"/api/admin/jobs/{jid}/resend", headers=ADMIN)
        assert r.status_code == 200 and r.json()["delivery"]["state"] == "sent"
        assert "token_sha256" not in r.json()["delivery"]
        new = link_path(emails(tmp_path)[1])
        assert new != old and client.get(old).status_code == 404 and client.get(new).status_code == 200
        job = detail(client, jid)          # a fresh period, but never past 48 hours from the order: 23 h here
        assert job["expires_at"] == pytest.approx(min(clock.t + 24 * H, job["created_at"] + 48 * H))
        assert job["expires_at"] < clock.t + 24 * H
        clock.t += 25 * H
        client.app.state.manager.cleanup_expired()
        assert client.post(f"/api/admin/jobs/{jid}/resend", headers=ADMIN).status_code == 409


def test_token_is_unguessable_hashed_and_never_logged(tmp_path, caplog):
    with caplog.at_level(logging.INFO), make(tmp_path) as client:
        jid, _ = finished(client)
        token = link_path(emails(tmp_path)[0]).rsplit("/", 1)[1]
        assert len(token) >= 43
        assert client.get("/download/" + "A" * 43).status_code == 404
    stored = [p for p in (tmp_path / "data").rglob("*") if p.is_file() and p.suffix != ".mp3"]
    assert stored and not [p for p in stored if token.encode() in p.read_bytes()]
    assert token not in caplog.text and ORDER["email"] not in caplog.text
    assert mail.token_hash(token) == json.loads((tmp_path / "data" / "jobs" / jid / "job.json").read_text(
        encoding="utf-8"))["delivery"]["token_sha256"]


def test_access_log_redacts_the_token():
    record = logging.LogRecord("uvicorn.access", logging.INFO, "", 0, '%s - "%s %s HTTP/%s" %d',
                               ("1.2.3.4:5", "GET", "/download/SECRET?x=1", "1.1", 200), None)
    assert RedactDownloadTokens().filter(record) and "SECRET" not in record.getMessage()
    assert "/download/[redacted]" in record.getMessage()


def test_smtp_is_always_encrypted(tmp_path, monkeypatch):
    calls = []

    class FakeSMTP:
        def __init__(self, host, port, timeout):
            calls.append(("connect", host, port))

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def starttls(self, context):
            calls.append("starttls")

        def login(self, user, password):
            calls.append("login")

        def send_message(self, msg):
            calls.append("send")

    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    for k, v in {"DJAI_SMTP_HOST": "smtp.example.test", "DJAI_MAIL_FROM": "m@example.test", "DJAI_SMTP_USER": "u"}.items():
        monkeypatch.setenv(k, v)
    settings = Settings(data_dir=tmp_path, mail_dryrun=None, public_url="https://mix.example.test")
    mail.transport(settings, mail.compose("to@example.test", first_name="", summary="", total="", invoice_url="",
                                          link="https://x", hours=24, expires_at=0))
    assert calls == [("connect", "smtp.example.test", 587), "starttls", "login", "send"]


# ---------------------------------------------------------------- the process stays private

def public_text(client, jid):
    r = client.get(f"/api/jobs/{jid}")
    assert set(r.json()) == PUBLIC_KEYS, set(r.json()) ^ PUBLIC_KEYS
    return r.text


def test_customer_sees_state_and_percent_only(tmp_path):
    with make(tmp_path) as client:
        r = order(client, *THREE)
        assert not SECRET_WORDS.search(json.dumps(r.json()["job"]))
        jid = r.json()["id"]
        wait_for(client, jid, lambda j: j["status"] == "done")
        job = client.get(f"/api/jobs/{jid}").json()
        assert job["state"] == "ready" and job["percent"] == 100 and job["mix"]["url"] == f"/api/jobs/{jid}/mix.mp3"
        assert not SECRET_WORDS.search(public_text(client, jid))
        config = client.get("/api/config").text
        cfg = json.loads(config)
        legal = [both["en"] for s in cfg["statements"].values() for both in s.values()] + [cfg["rights_statement"]]
        for words in legal:          # the legal wording names separating; the process is not described
            config = config.replace(json.dumps(words)[1:-1], "")
        assert not SECRET_WORDS.search(config)
        admin = client.get(f"/api/admin/jobs/{jid}", headers=ADMIN).json()          # the owner keeps the detail
        assert admin["status"] == "done" and admin["stages"]["stems"]["state"] == "done" and admin["log"] and admin["quality"]
        assert client.get(f"/api/admin/jobs/{jid}").status_code == 403


def test_states_and_percent_while_composing(tmp_path):
    import threading
    gate = threading.Event()
    with make(tmp_path, FakeEngine(gate=gate)) as client:
        jid = order(client, *THREE).json()["id"]
        wait_for(client, jid, lambda j: j["stage"] == "rendering")
        job = client.get(f"/api/jobs/{jid}").json()
        assert job["state"] == "composing" and 50 < job["percent"] < 100
        assert not SECRET_WORDS.search(public_text(client, jid))
        assert [t["title"] for t in job["tracks"]]                               # known before the mix is
        gate.set()
        wait_for(client, jid, lambda j: j["status"] == "done")


def test_held_mix_is_held_without_critic_detail(tmp_path):
    reject = critic_report(3.0, "reject", [("phrase", "bad_phrase", 60.0, 0.9)])
    with make(tmp_path, FakeEngine(critique=reject)) as client:
        jid, job = finished(client)
        assert job["status"] == "review"
        public = client.get(f"/api/jobs/{jid}").json()
        assert public["state"] == "held" and "team" in public["message"] and not emails(tmp_path)
        assert not SECRET_WORDS.search(public_text(client, jid))
        assert client.post(f"/api/admin/jobs/{jid}/review", json={"approve": True}, headers=ADMIN).status_code == 200
        assert client.get(f"/api/jobs/{jid}").json()["state"] == "ready" and emails(tmp_path)


def test_failure_and_left_out_songs_are_told_plainly(tmp_path):
    class Refuser(FakeEngine):
        def separate(self, source, track_dir, duration_s, *, log, progress):
            raise RuntimeError("htdemucs model crashed")

    with make(tmp_path, Refuser()) as client:
        jid, job = finished(client)
        assert job["status"] == "failed" and "separation" in job["error"]        # the owner sees the reason
        public = client.get(f"/api/jobs/{jid}").json()
        assert public["state"] == "failed" and "owe nothing" in public["message"]
        assert not SECRET_WORDS.search(public_text(client, jid)) and "RuntimeError" not in public_text(client, jid)


def test_withdrawal_message_is_kept(tmp_path):
    with make(tmp_path, FakeEngine(gate=__import__("threading").Event())) as client:
        jid = order(client, *THREE).json()["id"]
        assert client.post(f"/api/jobs/{jid}/withdraw").json()["id"] == jid
        job = wait_for(client, jid, lambda j: j["status"] == "failed", timeout=15)
        public = client.get(f"/api/jobs/{jid}").json()
        assert public["withdrawn"] is True and public["message"] == job["error"]


# ---------------------------------------------------------------- one line per track

def test_tracks_list_is_tidy_and_stable(tmp_path):
    with make(tmp_path) as client:
        jid, _ = finished(client)
        tracks = client.get(f"/api/jobs/{jid}").json()["tracks"]
    assert [t["title"] for t in tracks] == ["Alpha - Song", "Beta Track", "Gamma"]
    for t, bpm in zip(tracks, (118.0, 120.0, 122.0)):
        assert set(t) == TRACK_KEYS and t["bpm"] == bpm and t["camelot"] == "8A" and t["key"] == "A minor"
        assert 0.0 <= t["energy"] <= 1.0


# ---------------------------------------------------------------- My mixes

def test_my_mixes_needs_the_session_and_shows_only_its_own(tmp_path, monkeypatch):
    with make(tmp_path) as client:
        jid, _ = finished(client)
        mine = client.get("/api/me/mixes")
        assert [m["id"] for m in mine.json()["mixes"]] == [jid] and "no-store" in mine.headers["cache-control"]
        assert set(mine.json()["mixes"][0]) == PUBLIC_KEYS
        monkeypatch.setenv("DJAI_DEV_AUTH", "1")          # the old development header is gone
        anonymous = TestClient(client.app)
        assert anonymous.get("/api/me/mixes", headers={"X-Dev-User": ORDER["email"]}).status_code == 401
        sign_in(client, name="Someone", email="someone@example.test")
        assert client.get("/api/me/mixes").json()["mixes"] == []


# ---------------------------------------------------------------- AED, up to 8 hours

def test_quote_is_aed_with_one_flat_total():
    q = pricing.quote("dj", 3)
    assert q["currency"] == "AED" and q["total_amount"] == "297.00" and q["total"] == "AED 297.00" and len(q["lines"]) == 1
    assert pricing.bill_delivered(q, 172 * 60)["total_amount"] == "283.80"
    assert pricing.quote("full", 8)["total_amount"] == "792.00"


@pytest.mark.parametrize("songs", [175, 200])
def test_a_mix_longer_than_the_4_hours_this_host_renders_is_refused(tmp_path, songs):
    """B9: on a CPU, jobs over about 4.3 hours of songs fail, so the order stops at 4 hours by default. The length
    is estimated from the songs: 175 songs make about 4 h 10 min."""
    with make(tmp_path) as client:
        assert client.get("/api/config").json()["pricing"]["max_hours"] == 4
        r = client.post("/api/quote", json={"preset": "dj", "song_seconds": [200.0] * songs})
        assert r.status_code == 400 and "the longest we make is 4 h" in r.json()["detail"]
        many = [(f"{i}.mp3", song(120, tag=str(i))) for i in range(songs)]
        r = order(client, *many)
        assert r.status_code == 400 and "the longest we make is 4 h" in r.json()["detail"]
    assert not list((tmp_path / "data" / "jobs").iterdir())


def test_a_mix_longer_than_8_hours_is_refused_at_quote_and_order(tmp_path):
    with make(tmp_path, max_minutes=480, max_files=500) as client:
        r = client.post("/api/quote", json={"preset": "dj", "song_seconds": [200.0] * 340})
        assert r.status_code == 400 and "the longest we make is 8 h" in r.json()["detail"]
        many = [(f"{i}.mp3", song(120, tag=str(i))) for i in range(340)]
        assert order(client, *many).status_code == 400
    assert not list((tmp_path / "data" / "jobs").iterdir())


def test_invoice_has_no_dollars_and_no_vat(tmp_path):
    with make(tmp_path) as client:
        jid, _ = finished(client)
        page = client.get(f"/api/jobs/{jid}/invoice.html").text
        assert "AED" in page and "US$" not in page and "USD" not in page and "VAT" not in page
        assert client.get(f"/api/jobs/{jid}/invoice").json()["currency"] == "AED"


def test_eight_hour_job_is_refused_when_the_disk_cannot_hold_it(tmp_path, monkeypatch):
    import djai.lean.web.jobs as jobs
    usage = jobs.shutil.disk_usage(tmp_path)
    monkeypatch.setattr(jobs.shutil, "disk_usage", lambda p: usage._replace(free=120 * 1024 ** 3))
    with make(tmp_path) as client:
        manager = client.app.state.manager
        assert manager.disk_ok(songs=3, minutes=60)
        assert not manager.disk_ok(songs=220, minutes=480)
        manager.settings.max_minutes = 480          # a host measured to render 8 hours
        many = [(f"{i}.mp3", song(120, tag=str(i))) for i in range(220)]
        r = order(client, *many)
        assert r.status_code == 507 and not list((tmp_path / "data" / "jobs").iterdir())


def test_decoded_check_copy_of_a_long_mix_is_not_cut_at_4_gb(tmp_path, monkeypatch):
    """A plain WAV header stops at 4 GB (3.4 h here): the check heard only the start of a longer mix."""
    from djai.lean.ears import stream
    seen = []
    monkeypatch.setattr(stream.subprocess, "run", lambda cmd, **k: seen.append(cmd))
    monkeypatch.setattr(stream, "WavFrames", lambda path: path)
    _, tmp = stream.decoded_wav(tmp_path / "mix.mp3", 44100)
    tmp.cleanup()
    assert seen[0][seen[0].index("-rf64") + 1] == "auto"


# ---------------------------------------------------------------- the DJ preset revises itself

def test_dj_preset_runs_the_revise_loop_with_the_settings_rounds(tmp_path, monkeypatch):
    seen = {}

    def loop(args):
        seen.update(rounds=args.revise, style=args.style)
        (tmp_path / "mix_report.json").write_text('{"duration_s": 1}')

    monkeypatch.setattr(revise_loop, "revise_render", loop)
    monkeypatch.setattr(cli, "render_songs", lambda args: {"rendered": args.style})
    assert LeanEngine(3).render([], tmp_path, tmp_path) == {"duration_s": 1}
    assert seen == {"rounds": 3, "style": "djedit"}
    assert LeanEngine(0).render([], tmp_path, tmp_path) == {"rendered": "djedit"}


def test_worse_round_is_never_the_output(tmp_path):
    scores = iter([7.0, 5.0, 6.0])

    def render(args, overrides=None, cache=None):
        Path(args.out).mkdir(parents=True, exist_ok=True)
        (Path(args.out) / "mix.mp3").write_text(str(args.out))
        return {"tracks": []}

    def critique(out):
        return {"score": next(scores), "verdict": "revise", "worst_severity": 0.5,
                "findings": [{"critic": "level", "code": "loud", "time_s": 1.0, "severity": 0.9, "title": "t", "note": "n",
                              "evidence": {}}]}

    args = __import__("argparse").Namespace(songs=[], work=tmp_path, out=tmp_path / "o", revise=2)
    log = revise_loop.revise_render(args, critique=critique, render=render)
    assert log["best_round"] == 0 and log["best_score"] == 7.0
    assert "round_0" in (tmp_path / "o" / "mix.mp3").read_text()
