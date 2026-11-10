"""A mix and its songs live 48 hours at most from the order (owner's rule, 9 Nov 2026): the job age limit (24 h, a held
review included) plus the 24 h the "ready" email is retried; an undeliverable mix is cancelled with nothing charged."""
from __future__ import annotations

import threading
import time

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from djai.lean.web import alerts  # noqa: E402
from djai.lean.web.pipeline import backlog_audio_seconds, remaining_audio_seconds  # noqa: E402
from test_lean_web import FakeEngine, critic_report, wait_for  # noqa: E402
from test_lean_web_alerts import OPS, Clock, H, alert_mails, subjects  # noqa: E402
from test_lean_web_payments import OFF, order, pay_for, payment, shop, upload  # noqa: E402


def customer_mail_fails(monkeypatch):
    """The customer's mail server is down; the owner's address still works."""
    real = alerts.mail.transport

    def transport(settings, msg):
        if msg["To"] != OPS:
            raise OSError("smtp down for client@example.com")
        return real(settings, msg)
    monkeypatch.setattr(alerts.mail, "transport", transport)


def test_a_mix_that_cannot_be_emailed_in_24_hours_is_cancelled_with_nothing_charged_and_the_owner_told(tmp_path, monkeypatch):
    customer_mail_fails(monkeypatch)
    client, app, gw = shop(tmp_path, alert_email=OPS, alert_interval_s=0)
    mgr = app.state.manager
    with client:
        jid = order(client)["id"]
        pay_for(app, gw, jid)
        wait_for(client, jid, lambda j: j["status"] == "done")
        assert payment(app, jid)["status"] == "authorized" and gw.names("capture") == []          # not taken before the link went
        mgr.payments.sweep()
        assert gw.names("capture") == []                                                          # nor by the sweep
        clock = Clock()
        mgr.clock = clock
        clock.t += 23 * H
        mgr.cleanup_expired()
        assert mgr._jobs[jid]["status"] == "done"                                                 # still being retried
        clock.t += 2 * H                                                                          # 25 h: past the mail hold
        mgr.cleanup_expired()
        job = mgr._jobs[jid]
        assert job["status"] == "failed" and mgr.invoices.get(jid)["status"] == "void"
        assert payment(app, jid)["status"] == "released" and len(gw.names("cancel")) == 1 and gw.names("capture") == []
        assert not (mgr.job_dir(jid) / "out" / "mix.mp3").exists()                                # the mix is gone...
        assert any(x.get("kind") == "mix" and x.get("job") == jid for x in mgr.deletions.read())  # ...with its proof
        assert alerts.tick(mgr) == 1 and alerts.tick(mgr) == 0
        (m,) = alert_mails(tmp_path)
        assert "job failed" in m["subject"] and "the download link could not be delivered" in m["text"]


def test_the_amount_is_taken_when_the_link_finally_goes(tmp_path, monkeypatch):
    real = alerts.mail.transport
    down = [True]

    def transport(settings, msg):
        if down[0]:
            raise OSError("smtp down")
        return real(settings, msg)
    monkeypatch.setattr(alerts.mail, "transport", transport)
    client, app, gw = shop(tmp_path, alert_email=OPS, alert_interval_s=0)
    mgr = app.state.manager
    with client:
        jid = order(client)["id"]
        pay_for(app, gw, jid)
        wait_for(client, jid, lambda j: j["status"] == "done")
        assert gw.names("capture") == []
        down[0] = False
        clock = Clock()
        mgr.clock = clock
        clock.t += 2 * H                                                                          # the retry is due
        mgr.cleanup_expired()
        assert mgr._jobs[jid]["delivery"]["state"] == "sent"
        assert payment(app, jid)["status"] == "captured" and len(gw.names("capture")) == 1
        mgr.cleanup_expired()
        assert len(gw.names("capture")) == 1                                                      # once


def test_a_mix_held_for_review_counts_inside_the_24_hours_and_is_cancelled_with_the_hold_released(tmp_path):
    client, app, gw = shop(tmp_path, FakeEngine(critique=critic_report(1.0, "reject")), alert_email=OPS,
                           alert_interval_s=0)
    mgr = app.state.manager
    with client:
        jid = order(client)["id"]
        mgr.settings.retention_hours = 72          # a review timeout longer than the day (set after the order, whose wording says 24): the age limit still decides
        pay_for(app, gw, jid)
        wait_for(client, jid, lambda j: j["status"] == "review")
        while mgr.current == jid:
            time.sleep(0.01)
        assert (mgr.job_dir(jid) / "out" / "mix.mp3").is_file() and payment(app, jid)["status"] == "authorized"
        clock = Clock()
        mgr.clock = clock
        clock.t += 23 * H
        mgr.cleanup_expired()
        assert mgr._jobs[jid]["status"] == "review"                                               # inside the day: the reviewer may decide
        clock.t += 2 * H
        mgr.cleanup_expired()
        assert mgr._jobs[jid]["status"] == "failed" and mgr.invoices.get(jid)["status"] == "void"
        assert payment(app, jid)["status"] == "released" and gw.names("capture") == [] and len(gw.names("cancel")) == 1
        assert not (mgr.job_dir(jid) / "out" / "mix.mp3").exists()
        assert alerts.tick(mgr) == 1 and "job failed" in subjects(tmp_path)[0]


class SlowCpu(FakeEngine):
    """A CPU server: separating the songs takes ``hours`` hours, whatever they are."""

    def __init__(self, hours):
        super().__init__()
        self.hours = hours

    def stems_seconds(self, audio_s):
        return self.hours * 3600.0


def test_an_order_this_server_cannot_finish_in_the_age_limit_is_refused_before_anything_is_held(tmp_path):
    client, app, gw = shop(tmp_path, SlowCpu(hours=0.9 * 24 + 1))
    with client:
        r = upload(client, OFF)
        assert r.status_code == 400 and "Nothing was charged" in r.json()["detail"] and "24 hours" in r.json()["detail"]
        assert gw.names("create_checkout") == [] and not app.state.manager._jobs                # no session, no job
        assert not list((tmp_path / "data" / "jobs").glob("*/uploads"))                       # and the uploads are gone


def test_an_order_that_fits_the_age_limit_is_accepted(tmp_path):
    client, app, gw = shop(tmp_path, SlowCpu(hours=0.9 * 24 - 1))
    with client:
        assert upload(client, OFF).status_code == 201


class SeparationBound(FakeEngine):
    """A CPU server: separating takes ``rate`` seconds per second of song, and waits for the gate until it is opened."""

    def __init__(self, rate):
        super().__init__(gate=threading.Event())
        self.rate = rate

    def stems_seconds(self, audio_s):
        return self.rate * audio_s

    def separate(self, *args, **kwargs):
        assert self.gate.wait(60)
        return super().separate(*args, **kwargs)


def test_an_order_is_refused_while_the_songs_already_waiting_leave_no_room_for_it(tmp_path):
    eng = SeparationBound(rate=100)          # THREE is 600 s of songs: 60 000 s each, and 0.9 x 24 h is 77 760 s
    client, app, gw = shop(tmp_path, eng)
    mgr = app.state.manager
    with client:
        first = order(client)["id"]
        pay_for(app, gw, first)                                                  # paid, so it holds its place
        wait_for(client, first, lambda j: j["stage"] == "stems")
        checkouts = len(gw.names("create_checkout"))
        r = upload(client, OFF)
        assert r.status_code == 503 and r.headers["Retry-After"] and \
            "We are busy right now" in r.json()["detail"] and "مشغولون" in r.json()["detail"]
        assert len(gw.names("create_checkout")) == checkouts and len(mgr._jobs) == 1          # nothing held, no job
        eng.gate.set()
        wait_for(client, first, lambda j: j["status"] == "done")
        assert upload(client, OFF).status_code == 201                            # the backlog is gone


def test_the_backlog_counts_what_waiting_and_running_jobs_still_need_stems_for():
    probed = {"status": "running", "songs": [{"duration_s": 200, "stems": "x"}, {"duration_s": 300},
                                             {"duration_s": 99, "status": "refused"}]}
    unprobed = {"status": "queued", "songs": [{"id": "01"}], "order": {"estimate": {"audio_seconds": 700}}}
    assert remaining_audio_seconds(probed) == 300                               # the song without stems; the refused one is out
    assert remaining_audio_seconds(unprobed) == 700                             # its order's total, until it is probed
    manager = type("M", (), {"_lock": threading.RLock(), "_jobs": {
        "a": probed, "b": unprobed, "c": {"status": "awaiting_payment", "order": {"estimate": {"audio_seconds": 5000}}},
        "d": {"status": "done", "songs": [{"duration_s": 400}]}}})()
    assert backlog_audio_seconds(manager) == 1000                               # unpaid and finished jobs hold nothing up
