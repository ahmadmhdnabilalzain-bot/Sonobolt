"""Customer payment (payments.py, routes/payments.py): Stripe is mocked everywhere, no network, test keys only.

Covers: webhook signature, idempotent handling by event id, replayed and out-of-order events, the order key on
``POST /api/jobs``, nothing processed before the hold is confirmed, capture of the delivered amount, release of a
void order, and the Stripe ids on the invoice."""
from __future__ import annotations

import hashlib
import hmac
import json
import sys
import time
import uuid
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
from test_lean_web import ORDER, THREE, FakeEngine, detail, post, sign_in, wait_for  # noqa: E402

from djai.lean.web import payments as pay  # noqa: E402
from djai.lean.web.app import create_app  # noqa: E402
from djai.lean.web.jobs import Settings  # noqa: E402
from djai.lean.web.routes import orders  # noqa: E402

WHSEC = "whsec_" + "t" * 24
KEY = "sk_test_" + "t" * 24          # a made-up test key: nothing here can reach Stripe
OFF = "idem-" + "0123456789abcdef"


class FakeGateway:
    """Stands in for ``payments.StripeGateway``: records calls and keeps a tiny model of Stripe's side."""

    def __init__(self):
        self.calls, self.intents, self.fail = [], {}, {}

    def _do(self, name, *args):
        self.calls.append((name, *args))
        if err := self.fail.get(name):
            raise err

    def names(self, name):
        return [c for c in self.calls if c[0] == name]

    def create_checkout(self, params, idem):
        self._do("create_checkout", params, idem)
        n = len(self.names("create_checkout"))
        return {"id": f"cs_test_{n}", "url": f"https://checkout.stripe.com/c/pay/cs_test_{n}"}

    def expire_checkout(self, session_id):
        self._do("expire_checkout", session_id)

    def retrieve_intent(self, intent):
        self.calls.append(("retrieve_intent", intent))
        return self.intents.get(intent, {"status": "canceled"})

    def capture(self, intent, amount, idem):
        self._do("capture", intent, amount, idem)
        self.intents[intent] = {**self.intents.get(intent, {}), "status": "succeeded", "amount_received": amount}

    def cancel(self, intent, idem):
        self._do("cancel", intent, idem)
        if self.intents.get(intent, {}).get("status") != "requires_capture":
            raise pay.StripeError(400, "payment_intent_unexpected_state")
        self.intents[intent]["status"] = "canceled"

    def refund(self, intent, idem):
        self._do("refund", intent, idem)

    def hold(self, intent, job):
        """The customer paid on Stripe's page: the PaymentIntent now holds the quote."""
        quote = pay.fils(job["order"]["quote"]["total_amount"])
        self.intents[intent] = {"id": intent, "status": "requires_capture", "currency": "aed",
                                "amount_capturable": quote, "metadata": {"job_id": job["id"], "app": "sonobolt"}}


def shop(tmp_path, engine=None, gateway=None, key=KEY, **kw):
    gw = gateway or FakeGateway()
    settings = Settings(data_dir=tmp_path / "data", stripe_secret_key=key, stripe_webhook_secret=WHSEC,
                        cleanup_interval_s=0, **kw)
    app = create_app(settings, engine or FakeEngine(), gateway=gw)
    app.state.manager.payments.background = lambda fn, *a: fn(*a)          # release at once, not on a thread
    client = TestClient(app)
    sign_in(client)
    return client, app, gw


def webhook_client(app):
    return TestClient(app)          # Stripe: no cookie, no CSRF token


def signed(event, secret=WHSEC, stamp=None):
    body = json.dumps(event).encode()
    t = str(int(time.time()) if stamp is None else stamp)
    sig = hmac.new(secret.encode(), t.encode() + b"." + body, hashlib.sha256).hexdigest()
    return body, {"Stripe-Signature": f"t={t},v1={sig}", "Content-Type": "application/json"}


def send(app, event, **kw):
    body, headers = signed(event, **kw)
    return webhook_client(app).post("/api/stripe/webhook", content=body, headers=headers)


def intent_event(eid, job_id, intent="pi_test_1", kind="payment_intent.amount_capturable_updated"):
    return {"id": eid, "type": kind, "livemode": False,
            "data": {"object": {"id": intent, "object": "payment_intent", "metadata": {"job_id": job_id}}}}


def session_event(eid, job_id, session, kind="checkout.session.expired"):
    return {"id": eid, "type": kind, "livemode": False,
            "data": {"object": {"id": session, "object": "checkout.session", "client_reference_id": job_id,
                                "metadata": {"job_id": job_id}}}}


def upload(client, key=None, files=THREE):
    """``POST /api/jobs`` the way the page does it, with an ``Idempotency-Key`` when given."""
    return client.post("/api/jobs", data={**ORDER},
                       files=[("files", (n, d, "audio/mpeg")) for n, d in files],
                       headers={"Idempotency-Key": key} if key else {})


def order(client, files=THREE):
    r = upload(client, str(uuid.uuid4()), files)
    assert r.status_code == 201, r.text
    return r.json()


def pay_for(app, gw, job_id, eid="evt_1", intent="pi_test_1"):
    gw.hold(intent, app.state.manager._jobs[job_id])
    r = send(app, intent_event(eid, job_id, intent))
    assert r.status_code == 200, r.text
    return r


def payment(app, job_id):
    return app.state.manager._jobs[job_id]["order"]["payment"]


class Exploding(FakeEngine):
    """No mix at all can be rendered (a song alone no longer fails a job, DJAI-658)."""

    def render(self, *a, **k):
        raise ValueError("cannot make this mix")


# ------------------------------------------------------------------ the order waits for payment

def test_an_order_waits_for_payment_and_nothing_is_processed(tmp_path):
    eng = FakeEngine()
    client, app, gw = shop(tmp_path, eng)
    with client:
        body = order(client)
        jid = body["id"]
        assert body["checkout_url"].startswith("https://checkout.stripe.com/")
        assert body["job"]["state"] == "awaiting_payment" and body["invoice"]["status"] == "unpaid"
        time.sleep(0.4)
        job = detail(client, jid)
        assert job["status"] == "awaiting_payment" and job["stage"] == "upload"
        assert eng.separated == eng.analyzed == eng.rendered == []          # no audio was read
        assert app.state.manager._pending == [] and app.state.manager.current is None
        assert client.get(f"/api/jobs/{jid}").json()["state"] == "awaiting_payment"


def test_the_checkout_session_is_a_manual_capture_hold_for_the_quote(tmp_path):
    client, app, gw = shop(tmp_path)
    with client:
        body = order(client)
        (_, params, idem), = gw.names("create_checkout")
        assert idem == f"checkout-{body['id']}"
        assert params["mode"] == "payment" and "payment_method_types" not in params
        assert params["payment_intent_data"]["capture_method"] == "manual"
        assert params["payment_intent_data"]["metadata"] == {"job_id": body["id"], "app": "sonobolt"}
        assert params["payment_intent_data"]["statement_descriptor_suffix"] == "SONOBOLT"          # "QUOTESDONE* SONOBOLT"
        item = params["line_items"][0]["price_data"]
        assert item["currency"] == "aed" and item["unit_amount"] == pay.fils(body["quote"]["total_amount"]) == 825
        assert params["customer_email"] == "client@example.com" and params["client_reference_id"] == body["id"]
        assert 1800 <= params["expires_at"] - time.time() <= 86400
        assert not any(isinstance(v, (bytes, bytearray)) for v in json.dumps(params).encode())
        for song in ("Beta", "Alpha", "Gamma"):          # the customer's songs never go to Stripe
            assert song not in json.dumps(params)
        # Stripe's page is Sonobolt's, not the account's QuotesDone one (DJAI-249)
        assert params["branding_settings"] == {
            "display_name": "Sonobolt", "background_color": "#F4F4F2", "button_color": "#0B0B0C",
            "border_style": "rectangular", "font_family": "inter",
            "logo": {"type": "url", "url": "https://sonobolt.com/assets/sonobolt-logo-stripe.png"},
            "icon": {"type": "url", "url": "https://sonobolt.com/assets/sonobolt-icon-stripe.png"}}
        assert "receipt_email" not in json.dumps(params)          # no Stripe receipt is asked for by the app


def test_the_stripe_page_branding_follows_the_settings(tmp_path):
    from types import SimpleNamespace
    own = SimpleNamespace(stripe_logo_url="https://sonobolt.ae/assets/logo.png", stripe_icon_url="")
    assert pay.branding(own)["logo"] == {"type": "url", "url": "https://sonobolt.ae/assets/logo.png"}
    assert "icon" not in pay.branding(own) and pay.branding(own)["display_name"] == "Sonobolt"
    for bad in ("http://sonobolt.com/logo.png", "javascript:alert(1)", "https://sonobolt.com/a b.png", ""):
        assert set(pay.branding(SimpleNamespace(stripe_logo_url=bad, stripe_icon_url=bad))) == set(pay.BRANDING), bad


def test_a_confirmed_hold_queues_the_job_which_is_then_captured_for_the_delivered_length(tmp_path):
    eng = FakeEngine()
    client, app, gw = shop(tmp_path, eng)
    with client:
        jid = order(client)["id"]
        pay_for(app, gw, jid)
        job = wait_for(client, jid, lambda j: j["status"] == "done")
        inv = app.state.manager.invoices.get(jid)
        (_, intent, amount, idem), = gw.names("capture")
        assert intent == "pi_test_1" and amount == pay.fils(inv["total_amount"]) and idem == f"capture-pi_test_1-{amount}"
        assert amount <= 990 and inv["billing"] == "final"          # the delivered length, never above the hold (Terms 10.2)
        assert inv["status"] == "paid" and inv["payment"] == {
            "provider": "stripe", "state": "captured", "session": "cs_test_1", "intent": "pi_test_1",
            "captured_amount": inv["total_amount"]}
        assert payment(app, jid)["status"] == "captured" and "checkout_url" not in payment(app, jid)
        assert eng.rendered
        assert gw.names("cancel") == []
        # the link holder sees the state, not the Stripe ids
        shown = client.get(f"/api/jobs/{jid}/invoice").json()
        assert shown["payment"] == {"provider": "stripe", "state": "captured"} and "pi_test" not in json.dumps(shown)
        assert "pi_test" not in client.get(f"/api/jobs/{jid}/invoice.html").text


def test_without_stripe_keys_nothing_changes_for_development(tmp_path):
    client = TestClient(create_app(Settings(data_dir=tmp_path / "data", cleanup_interval_s=0), FakeEngine()))
    sign_in(client)
    with client:
        r = post(client, THREE)
        assert r.status_code == 201 and "checkout_url" not in r.json()
        wait_for(client, r.json()["id"], lambda j: j["status"] == "done")
        assert client.post("/api/stripe/webhook", content=b"{}").status_code == 404


def test_a_key_without_its_webhook_secret_is_never_run(tmp_path):
    with pytest.raises(RuntimeError, match="half set up"):
        create_app(Settings(data_dir=tmp_path / "d", stripe_secret_key=KEY, stripe_webhook_secret=""), FakeEngine())
    assert KEY not in repr(Settings(data_dir=tmp_path, stripe_secret_key=KEY, stripe_webhook_secret=WHSEC))


# ------------------------------------------------------------------ webhook signature

@pytest.mark.parametrize("mutate", ["wrong_secret", "stale", "tampered", "no_header", "garbage_header"])
def test_a_bad_signature_is_refused_and_changes_nothing(tmp_path, mutate):
    client, app, gw = shop(tmp_path)
    with client:
        jid = order(client)["id"]
        gw.hold("pi_test_1", app.state.manager._jobs[jid])
        evt = intent_event("evt_bad", jid)
        body, headers = signed(evt, secret="whsec_other" if mutate == "wrong_secret" else WHSEC,
                               stamp=time.time() - 3600 if mutate == "stale" else None)
        if mutate == "tampered":
            body = body.replace(b"pi_test_1", b"pi_test_2")
        if mutate == "no_header":
            headers = {"Content-Type": "application/json"}
        if mutate == "garbage_header":
            headers["Stripe-Signature"] = "t=abc,v1="
        r = webhook_client(app).post("/api/stripe/webhook", content=body, headers=headers)
        assert r.status_code == 400
        assert detail(client, jid)["status"] == "awaiting_payment" and not (tmp_path / "data" / "payments").exists()


def test_signature_check_accepts_any_matching_v1_and_rejects_the_rest():
    body, secret, t = b'{"id":"evt_1"}', "whsec_x", 1_700_000_000
    good = hmac.new(secret.encode(), f"{t}.".encode() + body, hashlib.sha256).hexdigest()
    pay.verify_signature(body, f"t={t},v1=deadbeef,v1={good},v0=ignored", secret, now=t + 10)
    for header, now in ((f"t={t},v1=deadbeef", t), (f"t={t},v1={good}", t + 301), (f"v1={good}", t), ("", t)):
        with pytest.raises(pay.SignatureError):
            pay.verify_signature(body, header, secret, now=now)
    with pytest.raises(pay.SignatureError):
        pay.verify_signature(body, f"t={t},v1={good}", "", now=t)


# ------------------------------------------------------------------ idempotent handler, replay, order

def test_a_replayed_event_id_acts_once(tmp_path):
    client, app, gw = shop(tmp_path)
    with client:
        jid = order(client)["id"]
        gw.hold("pi_test_1", app.state.manager._jobs[jid])
        first = send(app, intent_event("evt_same", jid))
        again = send(app, intent_event("evt_same", jid))
        assert first.json() == {"received": True} and again.json() == {"received": True, "duplicate": True}
        wait_for(client, jid, lambda j: j["status"] == "done")
        assert len(gw.names("capture")) == 1 and len(gw.names("retrieve_intent")) == 1
        # the same hold under a NEW event id (Stripe sent it twice for one change) is also harmless
        assert send(app, intent_event("evt_other", jid)).status_code == 200
        assert len(gw.names("capture")) == 1 and gw.names("cancel") == []
        assert (tmp_path / "data" / "payments" / "events" / "evt_same.json").exists()


def test_an_event_that_failed_is_not_recorded_so_stripe_retries_it(tmp_path):
    client, app, gw = shop(tmp_path)
    with client:
        jid = order(client)["id"]
        gw.hold("pi_test_1", app.state.manager._jobs[jid])
        real = gw.retrieve_intent
        gw.retrieve_intent = lambda i: (_ for _ in ()).throw(pay.StripeError(503, "api_error"))
        assert send(app, intent_event("evt_retry", jid)).status_code == 500
        assert detail(client, jid)["status"] == "awaiting_payment"
        gw.retrieve_intent = real
        assert send(app, intent_event("evt_retry", jid)).status_code == 200          # Stripe's retry
        wait_for(client, jid, lambda j: j["status"] == "done")


def test_out_of_order_events(tmp_path):
    client, app, gw = shop(tmp_path)
    with client:
        # 1. "expired" arriving after the hold: a paid order is not cancelled
        jid = order(client)["id"]
        pay_for(app, gw, jid, "evt_a")
        assert send(app, session_event("evt_b", jid, "cs_test_1")).status_code == 200
        assert wait_for(client, jid, lambda j: j["status"] == "done")["error"] is None
        # 2. the cancel of a hold delivered BEFORE the hold's own event: the late hold starts nothing
        jid2 = order(client)["id"]
        gw.hold("pi_test_2", app.state.manager._jobs[jid2])
        gw.intents["pi_test_2"]["status"] = "canceled"          # what Stripe now says
        assert send(app, intent_event("evt_c", jid2, "pi_test_2", "payment_intent.canceled")).status_code == 200
        assert send(app, intent_event("evt_d", jid2, "pi_test_2")).status_code == 200
        assert detail(client, jid2)["status"] == "awaiting_payment" and len(gw.names("capture")) == 1
        # 3. an event for an order we do not know: acknowledged, nothing happens
        assert send(app, intent_event("evt_e", "f" * 32)).status_code == 200
        assert send(app, intent_event("evt_f", "not-a-job-id")).status_code == 200
        # 4. a hold with the wrong amount never starts a job and is released
        jid3 = order(client)["id"]
        gw.hold("pi_test_3", app.state.manager._jobs[jid3])
        gw.intents["pi_test_3"]["amount_capturable"] = 1
        send(app, intent_event("evt_g", jid3, "pi_test_3"))
        assert detail(client, jid3)["status"] == "awaiting_payment" and ("cancel", "pi_test_3", "cancel-pi_test_3") in gw.calls


def test_a_hold_of_ours_for_an_unknown_job_is_released_and_recorded(tmp_path):
    client, app, gw = shop(tmp_path)
    with client:
        ghost = "e" * 32
        gw.intents["pi_ghost"] = {"id": "pi_ghost", "status": "requires_capture", "metadata": {"job_id": ghost, "app": "sonobolt"}}
        assert send(app, intent_event("evt_ghost", ghost, "pi_ghost")).status_code == 200
        assert gw.names("cancel") == [("cancel", "pi_ghost", "cancel-pi_ghost")] and gw.intents["pi_ghost"]["status"] == "canceled"
        assert (tmp_path / "data" / "payments" / "events" / "evt_ghost.json").exists()
        assert send(app, intent_event("evt_ghost", ghost, "pi_ghost")).json()["duplicate"] is True          # replay: no second cancel
        assert len(gw.names("cancel")) == 1


def test_another_business_payment_on_the_shared_account_is_left_alone(tmp_path):
    client, app, gw = shop(tmp_path)
    with client:
        # same shape of event, a job-like id, but no ``app`` tag: not ours
        gw.intents["pi_other"] = {"id": "pi_other", "status": "requires_capture", "metadata": {"job_id": "d" * 32}}
        assert send(app, intent_event("evt_o1", "d" * 32, "pi_other")).status_code == 200
        # no job id at all: not even looked up
        other = {"id": "evt_o2", "type": "payment_intent.amount_capturable_updated", "livemode": False,
                 "data": {"object": {"id": "pi_other2", "metadata": {"order": "1234"}}}}
        assert send(app, other).status_code == 200
        assert gw.names("cancel") == [] and gw.names("retrieve_intent") == [("retrieve_intent", "pi_other")]
        assert gw.intents["pi_other"]["status"] == "requires_capture"


def test_events_of_the_other_mode_are_ignored(tmp_path):
    client, app, gw = shop(tmp_path)          # a test key
    with client:
        jid = order(client)["id"]
        gw.hold("pi_test_1", app.state.manager._jobs[jid])
        live = {**intent_event("evt_live", jid), "livemode": True}
        assert send(app, live).json() == {"received": True, "ignored": "livemode"}
        assert detail(client, jid)["status"] == "awaiting_payment" and gw.names("retrieve_intent") == []
        assert not (tmp_path / "data" / "payments" / "events" / "evt_live.json").exists()
    client2, app2, gw2 = shop(tmp_path / "live", key="sk_live_" + "t" * 24)
    with client2:
        jid2 = order(client2)["id"]
        gw2.hold("pi_test_1", app2.state.manager._jobs[jid2])
        assert send(app2, intent_event("evt_test", jid2)).json()["ignored"] == "livemode"          # livemode False at a live key
        assert send(app2, {**intent_event("evt_live2", jid2), "livemode": True}).json() == {"received": True}
        wait_for(client2, jid2, lambda j: j["status"] == "done")


def test_the_signature_window_uses_the_payments_clock(tmp_path):
    client, app, gw = shop(tmp_path)
    with client:
        jid = order(client)["id"]
        app.state.manager.payments.now = lambda: time.time() + 3600
        assert send(app, intent_event("evt_late", jid)).status_code == 400          # stamped now, an hour "old" by that clock


def test_a_hold_that_arrives_after_the_order_was_withdrawn_is_released(tmp_path):
    client, app, gw = shop(tmp_path)
    with client:
        jid = order(client)["id"]
        r = client.post(f"/api/jobs/{jid}/withdraw")
        assert r.status_code == 200 and r.json()["state"] == "failed"
        assert gw.names("expire_checkout") == [("expire_checkout", "cs_test_1")]          # the page can no longer be paid
        inv = app.state.manager.invoices.get(jid)
        assert inv["status"] == "void" and "nothing is owed" in inv["status_note"]
        pay_for(app, gw, jid)          # the customer paid in the same second
        assert detail(client, jid)["status"] == "failed" and ("cancel", "pi_test_1", "cancel-pi_test_1") in gw.calls
        assert gw.names("capture") == [] and gw.intents["pi_test_1"]["status"] == "canceled"


# ------------------------------------------------------------------ void order releases the payment

def test_a_failed_job_cancels_the_hold(tmp_path):
    client, app, gw = shop(tmp_path, Exploding())
    with client:
        jid = order(client)["id"]
        pay_for(app, gw, jid)
        wait_for(client, jid, lambda j: j["status"] == "failed")
        # The job turns "failed" first; the worker thread then calls the gateway and only afterwards records "released".
        # Wait for that last step (a ceiling, not a delay), not for the gateway call alone.
        t0 = time.time()
        while payment(app, jid)["status"] != "released" and time.time() - t0 < 30:
            time.sleep(0.02)
        assert gw.names("cancel") == [("cancel", "pi_test_1", "cancel-pi_test_1")] and gw.names("capture") == []
        assert app.state.manager.invoices.get(jid)["status"] == "void"
        assert payment(app, jid)["status"] == "released"


def test_an_unpaid_order_expires_with_a_void_invoice(tmp_path):
    client, app, gw = shop(tmp_path)
    with client:
        jid = order(client)["id"]
        assert send(app, session_event("evt_x", jid, "cs_old")).status_code == 200          # an old session: ignored
        assert detail(client, jid)["status"] == "awaiting_payment"
        assert send(app, session_event("evt_y", jid, "cs_test_1")).status_code == 200
        job = detail(client, jid)
        assert job["status"] == "failed" and "Nothing was charged" in job["error"]
        assert app.state.manager.invoices.get(jid)["status"] == "void"
        assert not (tmp_path / "data" / "jobs" / jid / "uploads").exists()          # the uploads are gone


def test_a_lost_expiry_event_is_caught_by_the_sweep(tmp_path):
    client, app, gw = shop(tmp_path)
    with client:
        jid = order(client)["id"]
        app.state.manager.payments.sweep()
        assert detail(client, jid)["status"] == "awaiting_payment"          # still inside the checkout window
        app.state.manager.clock = lambda: time.time() + 3600 + 700
        app.state.manager.payments.sweep()
        assert detail(client, jid)["status"] == "failed"


def test_stripe_down_at_order_time_places_no_order(tmp_path):
    client, app, gw = shop(tmp_path)
    gw.fail["create_checkout"] = pay.StripeError(0, "ConnectionError")
    with client:
        r = upload(client, OFF)
        assert r.status_code == 503 and "nothing was charged" in r.json()["detail"]
        (job,) = app.state.manager._jobs.values()
        assert job["status"] == "failed" and app.state.manager.invoices.get(job["id"])["status"] == "void"
        assert not (tmp_path / "data" / "jobs" / job["id"] / "uploads").exists()


def test_a_capture_that_fails_is_alerted_and_retried_and_never_blocks_the_mix(tmp_path, caplog):
    client, app, gw = shop(tmp_path)
    gw.fail["capture"] = pay.StripeError(500, "api_error")
    with client:
        jid = order(client)["id"]
        pay_for(app, gw, jid)
        wait_for(client, jid, lambda j: j["status"] == "done")
        assert payment(app, jid)["status"] == "capture_failed" and "ALERT" in caplog.text
        assert app.state.manager.invoices.get(jid)["status"] == "unpaid"
        gw.fail.clear()
        app.state.manager.payments.sweep()
        assert payment(app, jid)["status"] == "captured" and app.state.manager.invoices.get(jid)["status"] == "paid"


def test_a_capture_already_made_before_a_crash_is_recognised(tmp_path):
    client, app, gw = shop(tmp_path)
    with client:
        jid = order(client)["id"]
        pay_for(app, gw, jid)
        wait_for(client, jid, lambda j: j["status"] == "done")
        amount = gw.names("capture")[0][2]
        app.state.manager.set_payment(jid, status="authorized")          # the record was lost, Stripe has the capture
        gw.fail["capture"] = pay.StripeError(400, "payment_intent_unexpected_state")
        app.state.manager.payments.settle(jid)
        assert payment(app, jid)["status"] == "captured" and amount == gw.intents["pi_test_1"]["amount_received"]


# ------------------------------------------------------------------ order key on POST /api/jobs

def test_a_retried_upload_with_the_same_key_makes_no_second_order(tmp_path):
    client, app, gw = shop(tmp_path)
    with client:
        first, again = upload(client, OFF), upload(client, OFF)
        assert first.status_code == again.status_code == 201
        assert again.headers["Idempotent-Replayed"] == "true" and "Idempotent-Replayed" not in first.headers
        assert again.json()["id"] == first.json()["id"] and again.json()["checkout_url"] == first.json()["checkout_url"]
        assert again.json()["quote"] == first.json()["quote"] and again.json()["invoice"] == first.json()["invoice"]
        assert len(app.state.manager._jobs) == 1 and len(gw.names("create_checkout")) == 1
        assert len([p for p in (tmp_path / "data" / "invoices").glob("*.json") if p.stem != "sequence"]) == 1
        other = upload(client, OFF + "-second")          # a different key is a different order
        assert other.json()["id"] != first.json()["id"] and len(app.state.manager._jobs) == 2


def test_the_order_key_is_per_account_checked_and_a_parallel_retry_waits(tmp_path):
    client, app, gw = shop(tmp_path)
    with client:
        for bad in ("short", "x" * 129, "has space in it 123456", "semi;colon;colon;colon"):
            assert upload(client, bad).status_code == 400
        account = app.state.accounts.by_email("client@example.com")
        fp = hashlib.sha256(f"{account['id']}:{OFF}".encode()).hexdigest()
        orders._inflight.add(fp)          # the first request is still uploading
        try:
            assert upload(client, OFF).status_code == 409
        finally:
            orders._inflight.discard(fp)
        assert app.state.manager._jobs == {}
        a = upload(client, OFF)          # another account sending the same key gets its own order
        sign_in(client, "Second", "second@example.com", "+971501234568")
        b = upload(client, OFF)
        assert a.status_code == b.status_code == 201 and a.json()["id"] != b.json()["id"]


def test_a_failed_order_does_not_hold_its_key(tmp_path):
    client, app, gw = shop(tmp_path)
    with client:
        a = upload(client, OFF)
        client.post(f"/api/jobs/{a.json()['id']}/withdraw")
        b = upload(client, OFF)
        assert b.status_code == 201 and b.json()["id"] != a.json()["id"] and "Idempotent-Replayed" not in b.headers


def test_the_order_key_is_required_when_stripe_is_on_and_optional_without(tmp_path):
    client, app, gw = shop(tmp_path)
    with client:
        r = upload(client)
        assert r.status_code == 400 and "Idempotency-Key is required" in r.json()["detail"]
        assert app.state.manager._jobs == {} and gw.calls == []
    dev = TestClient(create_app(Settings(data_dir=tmp_path / "dev", cleanup_interval_s=0), FakeEngine()))
    sign_in(dev)
    with dev:
        assert upload(dev).status_code == 201


# ------------------------------------------------------------------ the way back to checkout

def test_only_the_ordering_account_gets_the_checkout_link_again(tmp_path):
    client, app, gw = shop(tmp_path)
    with client:
        body = order(client)
        jid = body["id"]
        assert client.post(f"/api/jobs/{jid}/pay").json() == {"checkout_url": body["checkout_url"]}
        stranger = TestClient(app)
        assert stranger.post(f"/api/jobs/{jid}/pay").status_code in (401, 403)
        sign_in(stranger, "Other", "other@example.com", "+971501234569")
        assert stranger.post(f"/api/jobs/{jid}/pay").status_code == 403
        pay_for(app, gw, jid)
        assert client.post(f"/api/jobs/{jid}/pay").status_code == 409


# ------------------------------------------------------------------ the Stripe client itself (fake HTTP session)

class FakeResponse:
    def __init__(self, status=200, body=None):
        self.status_code, self._body = status, body if body is not None else {}

    def json(self):
        return self._body


class FakeSession:
    def __init__(self, *responses):
        self.sent, self.responses = [], list(responses)

    def request(self, method, url, data=None, headers=None, timeout=None):
        self.sent.append((method, url, data, headers, timeout))
        return self.responses.pop(0)


def test_the_gateway_form_encodes_and_sends_the_documented_headers():
    s = FakeSession(FakeResponse(200, {"id": "cs_1", "url": "u"}), FakeResponse(200, {}))
    gw = pay.StripeGateway(KEY, session=s)
    gw.create_checkout({"mode": "payment", "line_items": [{"quantity": 1, "price_data": {"currency": "aed"}}],
                        "payment_intent_data": {"capture_method": "manual", "metadata": {"job_id": "j"}}}, "k1")
    gw.capture("pi_1", 1234, "k2")
    (m1, url1, data1, h1, t1), (m2, url2, data2, h2, _) = s.sent
    assert (m1, url1) == ("POST", "https://api.stripe.com/v1/checkout/sessions")
    assert ("line_items[0][price_data][currency]", "aed") in data1 and ("line_items[0][quantity]", "1") in data1
    assert ("payment_intent_data[capture_method]", "manual") in data1 and ("payment_intent_data[metadata][job_id]", "j") in data1
    assert h1 == {"Authorization": f"Bearer {KEY}", "Stripe-Version": pay.API_VERSION, "Idempotency-Key": "k1"}
    assert pay.API_VERSION >= "2025-09-30"          # branding_settings exists from 2025-09-30.clover on
    assert url2.endswith("/v1/payment_intents/pi_1/capture") and data2 == [("amount_to_capture", "1234")]
    assert h2["Idempotency-Key"] == "k2" and t1[1] >= 10


def test_the_stripe_logo_files_the_site_publishes_meet_stripes_limits():
    """site-v3/build.mjs copies these two brand-kit PNGs to the default URLs: PNG, at least 128 px, under 512 KB."""
    import struct
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    build = (root / "site-v3" / "build.mjs").read_text(encoding="utf-8")
    for src, name in (("logo/png/horizontal/sonobolt-horizontal-on-light-1280w.png", "sonobolt-logo-stripe.png"),
                      ("app/web/icon-512.png", "sonobolt-icon-stripe.png")):
        assert f"['{src}', '{name}']" in build
        data = (root / "docs" / "brand" / "kit" / src).read_bytes()
        width, height = struct.unpack(">II", data[16:24])
        assert data[:8] == b"\x89PNG\r\n\x1a\n" and min(width, height) >= 128 and len(data) < 512 * 1024, src


def test_branding_settings_are_form_encoded_as_stripe_documents_them():
    s = FakeSession(FakeResponse(200, {"id": "cs_1", "url": "u"}))
    pay.StripeGateway(KEY, session=s).create_checkout({"branding_settings": {
        **pay.BRANDING, "logo": {"type": "url", "url": "https://sonobolt.com/l.png"}}}, "k")
    data = s.sent[0][2]
    for pair in (("branding_settings[display_name]", "Sonobolt"), ("branding_settings[background_color]", "#F4F4F2"),
                 ("branding_settings[button_color]", "#0B0B0C"), ("branding_settings[border_style]", "rectangular"),
                 ("branding_settings[font_family]", "inter"), ("branding_settings[logo][type]", "url"),
                 ("branding_settings[logo][url]", "https://sonobolt.com/l.png")):
        assert pair in data, pair


def test_the_gateway_reports_a_stripe_error_by_code_only():
    s = FakeSession(FakeResponse(400, {"error": {"code": "payment_intent_unexpected_state", "message": "pi_secret x"}}))
    with pytest.raises(pay.StripeError) as err:
        pay.StripeGateway(KEY, session=s).cancel("pi_1", "k")
    assert err.value.status == 400 and err.value.code == "payment_intent_unexpected_state" and "secret" not in str(err.value)

    class Down:
        def request(self, *a, **k):
            raise ConnectionError("https://api.stripe.com with Bearer " + KEY)
    with pytest.raises(pay.StripeError) as err:
        pay.StripeGateway(KEY, session=Down()).retrieve_intent("pi_1")
    assert err.value.status == 0 and KEY not in str(err.value) and err.value.__cause__ is None


def test_fils_is_exact():
    assert [pay.fils(x) for x in ("16.50", "283.80", "0.01", "297", "0")] == [1650, 28380, 1, 29700, 0]
