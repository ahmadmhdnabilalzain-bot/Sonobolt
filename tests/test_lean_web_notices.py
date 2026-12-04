"""The receipt at payment (with the owner's copy), the download count and the expiry reminder (notices.py).

Mail goes to the dry-run file (conftest) and the background loop is off there, so a test says when it runs."""
from __future__ import annotations

import logging
import time
from datetime import datetime

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from djai.lean.web import mail, notices  # noqa: E402
from djai.lean.web.mail import GST  # noqa: E402
from djai.lean.web.app import create_app  # noqa: E402
from djai.lean.web.jobs import Settings  # noqa: E402
from test_lean_web import THREE, FakeEngine, post, sign_in, wait_for  # noqa: E402
from test_lean_web_flow import emails, link_path  # noqa: E402
from test_lean_web_payments import order, pay_for, payment, shop  # noqa: E402

H = 3600.0
OPS = "ops@example.test"
CUSTOMER = "client@example.com"


class Clock:
    def __init__(self):
        self.t = time.time()

    def __call__(self):
        return self.t


def to(tmp_path, who) -> list[dict]:
    return [m for m in emails(tmp_path) if m["to"] == who]


def make(tmp_path, clock=None, **kw):
    settings = Settings(data_dir=tmp_path / "data", cleanup_interval_s=0, alert_interval_s=0,
                        public_url="https://mix.example.test", **kw)
    app = create_app(settings, FakeEngine(), clock=clock or Clock())
    client = TestClient(app)
    sign_in(client)
    return client, app.state.manager


def delivered(client, mgr, tmp_path):
    jid = post(client, THREE[:2]).json()["id"]
    wait_for(client, jid, lambda j: j["status"] == "done")
    (m,) = to(tmp_path, CUSTOMER)
    return jid, link_path(m)


# ---------------------------------------------------------------- receipt

def test_the_receipt_goes_out_once_in_the_background_with_a_copy_to_the_owner(tmp_path):
    client, app, gw = shop(tmp_path, alert_email=OPS, alert_interval_s=0)
    mgr = app.state.manager
    with client:
        jid = order(client)["id"]
        assert to(tmp_path, CUSTOMER) == []                                       # unpaid: no receipt
        pay_for(app, gw, jid)                                                     # the webhook confirms the hold
        wait_for(client, jid, lambda j: j["status"] == "done")
        before = len(emails(tmp_path))
        assert notices.tick(mgr) == 2 and notices.tick(mgr) == 0                  # the loop sends them, once
        new = emails(tmp_path)[before:]
        mine = next(m for m in new if m["to"] == CUSTOMER)
        copy = next(m for m in new if m["to"] == OPS)
        quote = mgr._jobs[jid]["order"]["quote"]
        number = mgr._jobs[jid]["invoice"]["number"]
        for text in (mine["text"], copy["text"]):
            assert number in text and quote["length"] in text and quote["total"] in text
            assert "only for the exact length" in text and "24 hours" in text and "only copy" in text
            assert f"/api/jobs/{jid}/invoice.html" in text
            assert "مكس" in text and "الطلب" in text                                # Arabic, with the word mix
            assert "/download/" not in text and ".mp3" not in text and "Alpha" not in text
        assert copy["subject"].startswith("[Copy] Receipt for order ") and jid in copy["subject"]
        assert jid in copy["text"] and mgr._jobs[jid]["order"]["account_id"] in copy["text"]
        assert CUSTOMER not in copy["text"] and "Test Client" not in copy["text"]      # no address, only the greeting's first name
        assert mgr._jobs[jid]["notices"]["receipt"]["state"] == "sent"


def test_a_replayed_payment_event_or_a_restart_sends_no_second_receipt(tmp_path):
    client, app, gw = shop(tmp_path, alert_email=OPS, alert_interval_s=0)
    with client:
        jid = order(client)["id"]
        pay_for(app, gw, jid)
        pay_for(app, gw, jid, eid="evt_2")                                        # the same hold again
        assert notices.tick(app.state.manager) == 2
    client2, app2, _ = shop(tmp_path, alert_email=OPS, alert_interval_s=0)        # a restart on the same data
    with client2:
        assert notices.tick(app2.state.manager) == 0
        assert len([m for m in emails(tmp_path) if "Your Sonobolt order" in m["subject"]]) == 1


def test_a_mail_server_that_is_down_delays_the_receipt_but_never_the_job(tmp_path, monkeypatch):
    client, app, gw = shop(tmp_path, alert_email=OPS, alert_interval_s=0)
    mgr = app.state.manager
    with client:
        jid = order(client)["id"]
        pay_for(app, gw, jid)
        wait_for(client, jid, lambda j: j["status"] == "done")
        clock = Clock()
        mgr.clock = clock
        real, calls = mail.transport, []

        def flaky(settings, msg):
            calls.append(1)
            if len(calls) < 2:
                raise OSError(f"down for {CUSTOMER}")
            return real(settings, msg)
        monkeypatch.setattr(mail, "transport", flaky)
        assert notices.tick(mgr) == 0 and len(calls) == 1                         # one failed attempt (the receipt), then it waits
        assert notices.tick(mgr) == 1 and len(calls) == 2                         # the owner's copy is due on its own and goes
        assert notices.tick(mgr) == 0 and len(calls) == 2                         # the customer's receipt waits its minute
        clock.t += 61
        assert notices.tick(mgr) == 1 and len(calls) == 3                         # and goes once the server is back
        assert to(tmp_path, CUSTOMER)[-1]["subject"].startswith("Your Sonobolt order")
        assert payment(app, jid)["status"] in ("authorized", "captured")


def test_no_receipt_for_an_order_that_failed_before_it_was_sent(tmp_path):
    client, app, gw = shop(tmp_path, alert_email=OPS, alert_interval_s=0)
    mgr = app.state.manager
    with client:
        jid = order(client)["id"]
        pay_for(app, gw, jid)
        wait_for(client, jid, lambda j: j["status"] == "done")
        mgr._jobs[jid]["status"] = "failed"          # the order did not go on
        assert notices.tick(mgr) == 0
        assert not [m for m in emails(tmp_path) if "Your Sonobolt order" in m["subject"]]


# ---------------------------------------------------------------- download count

def test_a_download_is_counted_with_its_first_and_last_time_and_logs_no_link(tmp_path, caplog):
    caplog.set_level(logging.INFO)
    clock = Clock()
    client, mgr = make(tmp_path, clock)
    with client:
        jid, link = delivered(client, mgr, tmp_path)
        assert "downloads" not in mgr._jobs[jid]
        t1 = clock.t
        assert client.get(link).status_code == 200
        clock.t += 90
        assert client.get(link).status_code == 200
        d = mgr._jobs[jid]["downloads"]
        assert d == {"count": 2, "first_at": t1, "last_at": t1 + 90}
        assert client.get(link, headers={"Range": "bytes=100-"}).status_code == 206          # a player's later range: same download
        assert mgr._jobs[jid]["downloads"]["count"] == 2
        assert client.get(link, headers={"Range": "bytes=0-99"}).status_code == 206          # a bounded range is a peek, not a play
        assert mgr._jobs[jid]["downloads"]["count"] == 2
        assert client.get(link, headers={"Range": "bytes=0-"}).status_code == 206          # a media element's first fetch
        assert mgr._jobs[jid]["downloads"]["count"] == 3
        lines = [r.getMessage() for r in caplog.records if "mix_downloaded" in r.getMessage()]
        assert len(lines) == 3 and all(jid in x for x in lines)
        ours = "".join(r.getMessage() for r in caplog.records if r.name.startswith("djai"))          # not the test client's own log
        assert link.rsplit("/", 1)[1] not in ours and "testclient" not in ours and "127.0.0.1" not in ours


def test_a_dead_link_is_not_counted(tmp_path):
    client, mgr = make(tmp_path)
    with client:
        assert client.get("/download/" + "x" * 43).status_code == 404
        assert all("downloads" not in j for j in mgr._jobs.values())


# ---------------------------------------------------------------- expiry reminder

def test_one_reminder_when_the_link_closes_within_four_hours_and_the_mix_was_not_taken(tmp_path):
    clock = Clock()
    client, mgr = make(tmp_path, clock)
    with client:
        jid, link = delivered(client, mgr, tmp_path)
        sent = mgr._jobs[jid]["delivery"]["sent_at"]
        clock.t = sent + 19 * H
        assert notices.tick(mgr) == 0                                             # 5 h left: too early
        clock.t = sent + 20.5 * H                                                 # 3.5 h left
        assert notices.tick(mgr) == 1 and notices.tick(mgr) == 0                  # once
        (first, reminder) = to(tmp_path, CUSTOMER)
        assert reminder["subject"].startswith("Your mix link closes soon")
        assert "closes at" in reminder["text"] and "We keep no copy" in reminder["text"] and "مكس" in reminder["text"]
        assert "/download/" not in reminder["text"] and ".mp3" not in reminder["text"]
        clock.t = sent + 23 * H
        assert notices.tick(mgr) == 0 and len(to(tmp_path, CUSTOMER)) == 2


def test_no_reminder_for_a_mix_that_was_downloaded_or_whose_link_has_closed(tmp_path):
    clock = Clock()
    client, mgr = make(tmp_path, clock)
    with client:
        jid, link = delivered(client, mgr, tmp_path)
        sent = mgr._jobs[jid]["delivery"]["sent_at"]
        assert client.get(link).status_code == 200
        clock.t = sent + 21 * H
        assert notices.tick(mgr) == 0 and "notices" not in mgr._jobs[jid]           # taken: nothing to remind
        mgr._jobs[jid]["downloads"] = None
        clock.t = sent + 24.5 * H                                                 # closed: never after the expiry
        assert notices.tick(mgr) == 0 and "notices" not in mgr._jobs[jid]


def test_a_reminder_that_waited_too_long_or_was_overtaken_by_a_download_is_dropped(tmp_path, monkeypatch):
    clock = Clock()
    client, mgr = make(tmp_path, clock)
    with client:
        jid, link = delivered(client, mgr, tmp_path)
        sent = mgr._jobs[jid]["delivery"]["sent_at"]
        clock.t = sent + 21 * H
        notices.queue(mgr, mgr._jobs[jid], "reminder")                            # owed...
        assert client.get(link).status_code == 200                                # ...then the customer downloads
        assert notices.tick(mgr) == 0 and mgr._jobs[jid]["notices"]["reminder"]["state"] == "skipped"
        job2 = mgr._jobs[jid]
        job2["notices"]["reminder"] = {"state": "pending", "tries": 0, "next_at": 0}
        job2["downloads"] = None
        clock.t = sent + 24.1 * H                                                 # ...or the link closes first
        assert notices.tick(mgr) == 0 and job2["notices"]["reminder"]["state"] == "skipped"
        assert len(to(tmp_path, CUSTOMER)) == 1                                   # only the delivery email


def test_a_late_send_cannot_keep_the_mix_past_48_hours_from_the_order(tmp_path, monkeypatch):
    clock = Clock()
    real = mail.transport
    monkeypatch.setattr(mail, "transport", lambda s, m: (_ for _ in ()).throw(OSError("down")))
    client, mgr = make(tmp_path, clock)
    with client:
        jid = post(client, THREE[:2]).json()["id"]
        wait_for(client, jid, lambda j: j["status"] == "done")
        t0 = clock.t
        mgr._jobs[jid]["created_at"] = t0 - 30 * H                                # ordered 30 hours ago
        monkeypatch.setattr(mail, "transport", real)
        clock.t = t0 + H
        mgr.cleanup_expired()                                                     # the retry goes out
        expires = t0 - 30 * H + 48 * 3600                                         # not now + 24 h: the 48 hour cap
        assert mgr._jobs[jid]["expires_at"] == pytest.approx(expires)
        (delivery,) = to(tmp_path, CUSTOMER)
        until = datetime.fromtimestamp(expires, GST)
        assert "17 hours" in delivery["text"] and f"{until:%H:%M}" in delivery["text"]          # the exact time it states
        assert client.get(f"/api/jobs/{jid}").json()["expires_at"] == pytest.approx(expires)     # the page agrees
        clock.t = expires - 3 * H
        assert notices.tick(mgr) == 1                                             # the reminder uses the same time
        assert f"{until:%H:%M}" in to(tmp_path, CUSTOMER)[-1]["text"]
        clock.t = expires + 60
        assert mgr.cleanup_expired() == [jid]                                     # and the mix goes then


def test_a_failed_send_is_never_seen_while_the_job_is_still_marked_busy(tmp_path, monkeypatch):
    """The flake of ``test_a_late_send_cannot_keep_the_mix_past_48_hours_from_the_order``: ``mail.attempt`` counted a failed
    try under the lock, but released the job's busy mark only afterwards (in ``finally``). A reader that saw the new attempt
    count and called ``attempt`` again in that gap was refused as busy, so its retry did nothing and ``expires_at`` stayed
    None. The count and the release now change together; the failure event fires after both."""
    seen = []
    real_event = mail.event

    def spy(name, **kw):
        if name == "mail_failed":
            seen.append(kw["job"] in mgr._mail_busy)
        return real_event(name, **kw)
    monkeypatch.setattr(mail, "event", spy)
    monkeypatch.setattr(mail, "transport", lambda s, m: (_ for _ in ()).throw(OSError("down")))
    client, mgr = make(tmp_path)
    with client:
        jid = post(client, THREE[:2]).json()["id"]
        wait_for(client, jid, lambda j: j["status"] == "done")
        assert seen and not any(seen)
        assert jid not in mgr._mail_busy and mgr._jobs[jid]["delivery"]["attempts"] >= 1
