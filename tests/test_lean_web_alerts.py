"""Operator alert emails (alerts.py) and the 24 hour job limit (owner's rule, 9 Nov 2026).

The mail goes to the dry-run file (conftest), so every test reads exactly what would have been sent. Alerts are only
recorded where a condition arises and sent by ``alerts.tick`` (the loop's job; ``alert_interval_s=0`` stops the loop
here), so a test says when the loop runs."""
from __future__ import annotations

import json
import logging
import threading
import time

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from djai.lean.web import alerts, background, notices, retention  # noqa: E402
from djai.lean.web.app import create_app  # noqa: E402
from djai.lean.web.jobs import JobManager, Settings  # noqa: E402
from test_lean_web import THREE, FakeEngine, detail, post, sign_in, wait_for  # noqa: E402
from test_lean_web_flow import emails  # noqa: E402
from test_lean_web_payments import order, pay, pay_for, payment, shop  # noqa: E402

H = 3600.0
OPS = "ops@example.test"
SECRETS = ("client@example.com", "Test Client", "Alpha", "Beta", "Gamma", ".mp3", "+971501234567")


class Clock:
    def __init__(self):
        self.t = time.time()

    def __call__(self):
        return self.t


class Gated(FakeEngine):
    def __init__(self):
        super().__init__(gate=threading.Event())


class Boom(FakeEngine):
    def render(self, songs, work, out):
        raise RuntimeError("the second verse of a song that must not reach an email")


def make(tmp_path, engine=None, clock=None, **kw):
    kw = {"cleanup_interval_s": 0, "alert_interval_s": 0, "alert_email": OPS, **kw}
    app = create_app(Settings(data_dir=tmp_path / "data", **kw), engine or FakeEngine(), clock=clock)
    client = TestClient(app)
    sign_in(client)
    return client, app.state.manager


def alert_mails(tmp_path) -> list[dict]:
    return [m for m in emails(tmp_path) if m["to"] == OPS]


def subjects(tmp_path) -> list[str]:
    return [m["subject"] for m in alert_mails(tmp_path)]


def no_personal_data(tmp_path):
    for m in alert_mails(tmp_path):
        for text in (m["text"], m["subject"], m["html"]):
            assert not [s for s in SECRETS if s in text], text


def fake_failed(manager, n, now, reason="the mix could not be made", **extra):
    """A failed job record without running one: only what the loop reads (and what the dump of the customer's
    details would show if it leaked)."""
    jid = f"{n:032x}"
    manager._jobs[jid] = {"id": jid, "status": "failed", "stage": "rendering", "created_at": now - H, "finished_at": now - 5,
                          "error_type": reason, "log": [], "songs": [],
                          "order": {"account_id": "acc-1", "customer": {"name": "Ann Lee", "email": "ann@example.com"}},
                          **extra}
    return manager._jobs[jid]


# ---------------------------------------------------------------- each trigger, exactly once

def test_a_failed_job_sends_one_email_with_no_personal_data_and_a_restart_does_not_repeat_it(tmp_path):
    client, mgr = make(tmp_path, Boom())
    with client:
        jid = post(client, THREE[:2]).json()["id"]
        wait_for(client, jid, lambda j: j["status"] == "failed")
        assert alert_mails(tmp_path) == []                                       # nothing is sent by the failure itself
        assert alerts.tick(mgr) == 1 and alerts.tick(mgr) == 0                   # the loop sends it, once
        (m,) = alert_mails(tmp_path)
        assert m["subject"] == f"Sonobolt alert: job failed (job {jid[:4]}…)"
        assert jid in m["text"] and "the mix could not be made" in m["text"] and "Elapsed when it failed" in m["text"]
        assert mgr._jobs[jid]["order"]["account_id"] in m["text"]
        assert "second verse" not in m["text"] and "RuntimeError" not in m["text"]
        no_personal_data(tmp_path)
    client2, mgr2 = make(tmp_path, Boom())                                       # the same data folder, a new process
    with client2:
        assert mgr2._jobs[jid]["alerts"]["failed"]["state"] == "sent"
        assert alerts.tick(mgr2) == 0 and len(alert_mails(tmp_path)) == 1


def test_a_withdrawal_and_an_abandoned_checkout_are_not_platform_failures(tmp_path):
    client, mgr = make(tmp_path)
    with client:
        now = mgr.clock()
        fake_failed(mgr, 1, now, "withdrawn by the customer", withdrawn_at=now - 3)
        fake_failed(mgr, 2, now, "payment was not completed")
        fake_failed(mgr, 3, now, "the mix could not be made", finished_at=now - 3 * 24 * H)          # not new news
        assert alerts.tick(mgr) == 0 and alert_mails(tmp_path) == []


def test_a_late_job_and_an_old_job_each_send_once_and_the_limit_fails_it_with_the_hold_released(tmp_path):
    eng = Gated()
    clock = Clock()
    client, app, gw = shop(tmp_path, eng, alert_email=OPS, alert_interval_s=0)
    mgr = app.state.manager
    mgr.clock = clock
    with client:
        jid = order(client)["id"]
        pay_for(app, gw, jid)
        wait_for(client, jid, lambda j: j["stage"] == "rendering")
        target_s = 60 * alerts.LATE_FACTOR * mgr._jobs[jid]["order"]["quote"]["minutes"]          # 1.5 times the ordered length
        t0 = clock.t
        assert alerts.tick(mgr) == 0                                              # on time
        clock.t = t0 + target_s - 60
        assert alerts.tick(mgr) == 0
        clock.t = t0 + target_s + 60
        assert alerts.tick(mgr) == 1 and alerts.tick(mgr) == 0                    # past 1.5 times the mix length: once
        assert subjects(tmp_path) == [f"Sonobolt alert: job past its target time (job {jid[:4]}…)"]
        clock.t = t0 + 19.9 * H
        assert alerts.tick(mgr) == 0
        clock.t = t0 + 20.1 * H
        assert alerts.tick(mgr) == 1 and alerts.tick(mgr) == 0                    # 20 h of the 24: once
        assert "20 h" in subjects(tmp_path)[1]
        clock.t = t0 + 24.1 * H                                                   # the limit: the job fails, the hold goes
        mgr.cleanup_expired()
        eng.gate.set()
        j = wait_for(client, jid, lambda j: j["status"] == "failed")
        while mgr.current == jid:          # the worker deletes the songs just after the job reports its end
            time.sleep(0.01)
        assert "waited too long" in j["error"] and mgr.invoices.get(jid)["status"] == "void"
        assert payment(app, jid)["status"] == "released" and len(gw.names("cancel")) == 1          # nothing is held on the card
        assert not (mgr.job_dir(jid) / "uploads").exists()                       # the songs are deleted
        assert alerts.tick(mgr) == 1 and alerts.tick(mgr) == 0                    # the failure, once
        assert len(subjects(tmp_path)) == 3 and "job failed" in subjects(tmp_path)[2]
        no_personal_data(tmp_path)


def test_the_target_comes_from_the_ordered_length_and_is_an_hour_without_a_quote(tmp_path):
    assert alerts.target_hours({"order": {"quote": {"minutes": 240}}}) == 6.0
    assert alerts.target_hours({"order": {}, "minutes_requested": 30}) == 0.75
    assert alerts.target_hours({}) == 1.5                                        # 1 h times 1.5
    assert alerts.warn_hours(24) == 20.0 and alerts.warn_hours(12) == 10.0


def test_a_capture_that_fails_sends_one_email_however_often_it_is_retried(tmp_path):
    client, app, gw = shop(tmp_path, alert_email=OPS, alert_interval_s=0)
    gw.fail["capture"] = pay.StripeError(500, "api_error")
    mgr = app.state.manager
    with client:
        jid = order(client)["id"]
        pay_for(app, gw, jid)
        wait_for(client, jid, lambda j: j["status"] == "done")
        assert payment(app, jid)["status"] == "capture_failed"
        mgr.payments.sweep()                                                     # the retry fails again
        assert alerts.tick(mgr) == 1 and alerts.tick(mgr) == 0
        (m,) = alert_mails(tmp_path)
        assert m["subject"] == f"Sonobolt alert: payment not captured (job {jid[:4]}…)" and "api_error" in m["text"]
        mgr.payments.sweep()
        assert alerts.tick(mgr) == 0
        no_personal_data(tmp_path)


def test_a_failed_capture_alerts_once_and_the_money_is_taken_only_once_when_it_works(tmp_path):
    client, app, gw = shop(tmp_path, alert_email=OPS, alert_interval_s=0)
    mgr = app.state.manager
    gw.fail["capture"] = pay.StripeError(500, "api_error")
    with client:
        jid = order(client)["id"]
        pay_for(app, gw, jid)
        wait_for(client, jid, lambda j: j["status"] == "done")
        for _ in range(3):
            mgr.payments.sweep()                                                 # retried at every run, failing each time
        assert alerts.tick(mgr) == 1 and alerts.tick(mgr) == 0                   # one alert for the lot
        failed = gw.names("capture")
        assert len(failed) == 4 and len({c[3] for c in failed}) == 1             # every try carries the same idempotency key
        assert gw.intents["pi_test_1"]["status"] == "requires_capture"            # nothing was taken
        gw.fail.clear()
        mgr.payments.sweep()                                                     # Stripe is back: taken now
        assert gw.intents["pi_test_1"]["status"] == "succeeded" and payment(app, jid)["status"] == "captured"
        amount = gw.intents["pi_test_1"]["amount_received"]
        for _ in range(2):
            mgr.payments.sweep()
            alerts.tick(mgr)
        assert len(gw.names("capture")) == 5                                      # no capture after the one that worked
        assert gw.intents["pi_test_1"]["amount_received"] == amount and len(alert_mails(tmp_path)) == 1


@pytest.mark.slow
def test_songs_that_cannot_be_deleted_send_one_email_not_one_per_run(tmp_path, monkeypatch):
    real = retention._remove
    monkeypatch.setattr(retention, "_remove", lambda p: (_ for _ in ()).throw(PermissionError(13, "in use"))
                        if p.name == "uploads" else real(p))
    client, mgr = make(tmp_path)
    with client:
        jid = post(client, THREE[:2]).json()["id"]
        wait_for(client, jid, lambda j: j["status"] == "delivering")
        while mgr.current == jid:
            time.sleep(0.01)
        for _ in range(retention.ALERT_AFTER_FAILURES + 3):
            mgr.cleanup_expired()
        assert alerts.tick(mgr) == 1 and alerts.tick(mgr) == 0
        (m,) = alert_mails(tmp_path)
        assert m["subject"] == f"Sonobolt alert: songs not deleted (job {jid[:4]}…)" and "PermissionError" in m["text"]
        no_personal_data(tmp_path)


def test_a_gap_in_the_deletion_log_sends_one_email_per_condition(tmp_path):
    client, mgr = make(tmp_path)
    with client:
        jid = "a" * 32
        mgr.deletions.append = lambda *e: (_ for _ in ()).throw(OSError("disk full"))
        for _ in range(3):
            mgr.deletions.event("hold_set", jid)
        assert alerts.tick(mgr) == 1 and alerts.tick(mgr) == 0
        (m,) = alert_mails(tmp_path)
        assert m["subject"] == "Sonobolt alert: deletion log line not written" and jid in m["text"]
        assert json.loads((tmp_path / "data" / "alerts.json").read_text())["global"]                 # kept across a restart
        mgr.deletions.event("hold_lifted", jid)                                  # another condition: another email
        assert alerts.tick(mgr) == 1


def test_an_alert_raised_before_the_alerter_exists_is_not_lost(tmp_path):
    mgr = JobManager(Settings(data_dir=tmp_path / "data", cleanup_interval_s=0, alert_email=OPS, alert_interval_s=0),
                     FakeEngine())
    mgr.deletions._alert("deletion_log_cut:2026-11-09", "deletion log cut", "cut off")          # as _load does before the alerter exists
    assert alerts.tick(mgr) == 1 and subjects(tmp_path) == ["Sonobolt alert: deletion log cut"]


# ---------------------------------------------------------------- limits, failures, switches

def test_at_most_twenty_emails_an_hour_then_one_summary_and_nothing_is_resent(tmp_path):
    client, mgr = make(tmp_path)
    with client:
        now = mgr.clock()
        ids = [fake_failed(mgr, n, now)["id"] for n in range(1, 26)]
        assert alerts.tick(mgr) == 21                                            # 20 alerts and the one summary
        mails = alert_mails(tmp_path)
        assert len(mails) == 21 and mails[-1]["subject"] == "Sonobolt alert: 5 more alerts held back"
        assert all(i in mails[-1]["text"] for i in ids[20:]) and "ann@example.com" not in mails[-1]["text"]
        assert alerts.tick(mgr) == 0
        assert sorted(j["alerts"]["failed"]["state"] for j in mgr._jobs.values()).count("summarized") == 5
        mgr.clock = lambda: now + 2 * H                                          # a new hour: the told ones stay told
        assert alerts.tick(mgr) == 0 and len(alert_mails(tmp_path)) == 21


def test_held_alerts_go_out_in_a_later_hour_when_a_summary_was_just_sent(tmp_path):
    client, mgr = make(tmp_path)
    with client:
        now = mgr.clock()
        for n in range(1, 22):
            fake_failed(mgr, n, now)
        assert alerts.tick(mgr) == 21                                            # 20 + a summary of one
        fake_failed(mgr, 100, now)
        assert alerts.tick(mgr) == 0                                             # limit reached and a summary was sent < 1 h ago
        mgr.clock = lambda: now + 1.1 * H
        assert alerts.tick(mgr) == 1                                             # held, not lost: it goes in the new hour


def test_a_mail_server_that_is_down_is_retried_a_few_times_and_never_blocks(tmp_path, monkeypatch):
    client, mgr = make(tmp_path)
    with client:
        now = mgr.clock()
        job = fake_failed(mgr, 1, now)
        calls = []
        real = alerts.mail.transport

        def flaky(settings, msg):
            calls.append(1)
            if len(calls) < 3:
                raise OSError("smtp down for client@example.com")
            return real(settings, msg)
        monkeypatch.setattr(alerts.mail, "transport", flaky)
        assert alerts.tick(mgr) == 0 and job["alerts"]["failed"]["state"] == "pending"
        assert alerts.tick(mgr) == 0 and len(calls) == 1                          # not again at once
        mgr.clock = lambda: now + 61
        assert alerts.tick(mgr) == 0 and len(calls) == 2
        mgr.clock = lambda: now + 61 + 301
        assert alerts.tick(mgr) == 1 and len(calls) == 3 and job["alerts"]["failed"]["state"] == "sent"
        assert len(alert_mails(tmp_path)) == 1


def test_a_mail_server_that_never_answers_is_given_up_on_and_logged_without_the_address(tmp_path, monkeypatch, caplog):
    client, mgr = make(tmp_path)
    with client:
        now = [mgr.clock()]
        mgr.clock = lambda: now[0]
        job = fake_failed(mgr, 1, now[0])
        calls = []
        monkeypatch.setattr(alerts.mail, "transport", lambda s, m: calls.append(1) or (_ for _ in ()).throw(
            OSError("smtp down for client@example.com")))
        for _ in range(background.MAX_TRIES + 3):
            alerts.tick(mgr)
            now[0] += 2 * H
        assert len(calls) == background.MAX_TRIES and job["alerts"]["failed"]["state"] == "gave_up"
        assert "client@example.com" not in caplog.text and "giving up" in caplog.text


def test_an_empty_address_turns_alerts_off_and_records_nothing(tmp_path):
    client, mgr = make(tmp_path, alert_email="")
    with client:
        job = fake_failed(mgr, 1, mgr.clock())
        assert alerts.tick(mgr) == 0 and "alerts" not in job and alert_mails(tmp_path) == []


def test_the_loop_thread_sends_without_a_call(tmp_path):
    client, mgr = make(tmp_path, alert_interval_s=0.05)
    with client:
        fake_failed(mgr, 1, mgr.clock())
        t0 = time.time()
        while not alert_mails(tmp_path) and time.time() - t0 < 10:
            time.sleep(0.05)
        assert len(alert_mails(tmp_path)) == 1


def test_the_default_address_is_the_owners_business_inbox_and_the_limit_is_24_hours(monkeypatch, tmp_path):
    monkeypatch.delenv("DJAI_ALERT_EMAIL", raising=False)
    monkeypatch.delenv("DJAI_MAX_JOB_AGE_HOURS", raising=False)
    s = Settings(data_dir=tmp_path)
    assert s.alert_email == "management@quotesdone.com" and s.max_job_age_hours == 24
    monkeypatch.setenv("DJAI_ALERT_EMAIL", "")
    assert Settings(data_dir=tmp_path).alert_email == ""


def test_a_failed_job_log_line_is_still_the_only_thing_the_request_path_does(tmp_path, caplog):
    """No SMTP and no waiting where a job fails: the failure only records, the loop sends."""
    caplog.set_level(logging.INFO)
    client, mgr = make(tmp_path, Boom())
    with client:
        jid = post(client, THREE[:2]).json()["id"]
        wait_for(client, jid, lambda j: j["status"] == "failed")
        assert detail(client, jid)["status"] == "failed" and alert_mails(tmp_path) == []


def test_a_slow_receipt_sender_never_delays_an_alert(tmp_path, monkeypatch):
    stuck = threading.Event()
    monkeypatch.setattr(notices, "tick", lambda manager: stuck.wait(30))          # the customer notices' loop is stuck
    client, mgr = make(tmp_path, alert_interval_s=0.05)
    with client:
        fake_failed(mgr, 1, mgr.clock())
        t0 = time.time()
        while not alert_mails(tmp_path) and time.time() - t0 < 10:
            time.sleep(0.05)
        assert len(alert_mails(tmp_path)) == 1
        stuck.set()
