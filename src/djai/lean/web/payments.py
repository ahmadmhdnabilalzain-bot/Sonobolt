"""Customer payment through Stripe-hosted Checkout (docs/PAYMENTS-PLAN.md, Terms 10; ledger DJAI-064, DJAI-067).

Authorise, then capture (not charge, then refund)
* Terms 10.2: the quote is the most a customer can pay and the final price is the delivered length. Terms 10.5:
  a mix we do not deliver costs nothing. So the quote is only HELD on the card when the customer pays
  (``payment_intent_data[capture_method]=manual``) and the delivered length is CAPTURED when the mix is ready
  (``amount_to_capture`` smaller than the hold releases the rest). A void order is a cancelled hold: no money moved,
  no refund, no fee, no statement line. Charge-then-refund would take AED 99/h from the card for an order that may
  fail, then give back the difference "within 14 days" (Terms 10.6), and every refund is a second statement line.
* Limit: a card hold lasts 7 days (5 for a Visa merchant-initiated one; checkout is customer-initiated), and a job
  lives at most ``max_job_age_hours`` (24 h), so a hold always outlives its job. ``sweep`` retries a failed capture.

Order of events (the job is never queued before step 3)
1. ``POST /api/jobs`` stores the upload, issues the invoice and makes the job ``awaiting_payment``; a Checkout
   Session for the quote is created and its URL returned. No audio is read.
2. The customer pays on Stripe's page (cards, Apple Pay and Google Pay come with it).
3. Stripe's signed ``payment_intent.amount_capturable_updated`` event is the proof of the hold: the job is queued.
4. At delivery the invoice is finalized, and the delivered amount is captured once the download link has been emailed
   (``settle``, called by ``mail.attempt``): a mix that cannot be delivered is cancelled before anything was taken.
5. A failed, withdrawn, declined or expired order releases the hold (``release``); invoice and job record the ids.

The webhook (routes/payments.py) verifies the signature with the endpoint secret, answers a replayed event id
without acting, and every transition is guarded by the job's current state, so a late, early or repeated event
changes nothing it should not. Stripe is called with ``requests`` and the documented signature scheme (stdlib
``hmac``): the one extra dependency the SDK would add is not worth it, and CI installs a fixed package list.
Customer songs and titles are never sent to Stripe: it sees the amount, the job id, and the account email.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import re
import threading
import time
from decimal import Decimal

from . import alerts, notices
from .util import atomic_write_json, event

log = logging.getLogger(__name__)

API = "https://api.stripe.com"
API_VERSION = "2026-09-30.endive"
INTEGRATION = "sonobolt-checkout-vhqtmwze"          # integration_identifier: a fixed label with a random suffix
SIGNATURE_TOLERANCE_S = 300
CHECKOUT_MIN_S, CHECKOUT_MAX_S = 30 * 60, 24 * 3600          # Stripe's limits for a session's life
EXPIRY_GRACE_S = 600          # after the session's end a lost "expired" event no longer matters
CURRENCY = "aed"
EVENT_ID = re.compile(r"evt_[A-Za-z0-9_]{1,200}")
JOB_ID = re.compile(r"[0-9a-f]{32}")
LIVE_KEY = ("sk_live_", "rk_live_")          # a restricted key is what the Stripe docs advise
DESCRIPTOR_SUFFIX = "SONOBOLT"
APP = "sonobolt"          # metadata.app on every hold we make: the Stripe account is shared with another business
CARD_HOLD_HOURS = 168          # a card authorisation lasts 7 days (customer-initiated; Visa merchant-initiated 5)
UNPAID = ("The payment was not completed, so this order was cancelled. Nothing was charged and nothing is owed.")
HOLD_CANCELLED = "The hold on your card was cancelled, so this order was stopped. Nothing is owed."
SUBMIT_NOTE = ("This is a hold for the most you can pay. You are charged only for the length of the mix we "
               "deliver, and nothing if we cannot deliver it.")
# Stripe's hosted page carries the account's QuotesDone name and logo unless a session overrides them
# (``branding_settings``, API 2025-09-30.clover and later; API_VERSION above is later). Light theme of the brand kit
# (docs/brand/kit/tokens.css): off-white ground, near-black button, hard corners. Martian Mono and Host Grotesk are not
# among Stripe's fonts; Inter is the nearest grotesque. Receipts, statements and the terms on that page still name the
# account (Stripe's own rule), so Sonobolt's emails and invoice are the customer's record (DJAI-249).
BRANDING = {"display_name": "Sonobolt", "background_color": "#F4F4F2", "button_color": "#0B0B0C",
            "border_style": "rectangular", "font_family": "inter"}
HTTPS_URL = re.compile(r"https://[A-Za-z0-9.\-]+(:\d+)?/[^\s\"'<>]*")
AWAITING, AUTHORIZED, CAPTURED, RELEASED, REFUNDED, CAPTURE_FAILED = (
    "awaiting", "authorized", "captured", "released", "refunded", "capture_failed")


class SignatureError(ValueError):
    """The webhook body is not signed by our endpoint secret, or the signature is too old."""


class StripeError(Exception):
    """Stripe refused a call, or could not be reached (``status`` 0). Only its code is kept, never a message."""

    def __init__(self, status: int, code: str = ""):
        super().__init__(f"stripe {status} {code}".strip())
        self.status, self.code = status, code


def key_problems(settings) -> list[str]:
    """What is wrong with the Stripe settings (empty: fine). Production needs live keys; a half-set pair is never
    accepted, since a key without its webhook secret would take holds that nothing could start."""
    key, whsec = settings.stripe_secret_key, settings.stripe_webhook_secret
    out = []
    if not key and not whsec and not settings.production:
        return out
    if not key.startswith(("sk_", "rk_")):
        out.append("DJAI_STRIPE_SECRET_KEY (a Stripe secret or restricted key)")
    elif settings.production and not key.startswith(LIVE_KEY):
        out.append("DJAI_STRIPE_SECRET_KEY must be a live key (sk_live_ or rk_live_); a test key is refused in "
                   "production")
    if not whsec.startswith("whsec_"):
        out.append("DJAI_STRIPE_WEBHOOK_SECRET (the endpoint's signing secret, whsec_...)")
    return out


def hold_window_problems(settings) -> list[str]:
    """A hold is captured when the download link has been emailed: a job is decided (delivered, or failed) within
    ``max_job_age_hours`` of the order, a held review included, and the email is retried for ``mail_hold_hours`` after
    that. ``retention_hours`` is added as well, in case it is the longer of the review timeout and the link window. Past
    the card hold's 7 days the money could not be taken."""
    total = settings.max_job_age_hours + settings.mail_hold_hours + settings.retention_hours
    if total <= CARD_HOLD_HOURS:
        return []
    return [f"DJAI_MAX_JOB_AGE_HOURS ({settings.max_job_age_hours:g}) + DJAI_MAIL_HOLD_HOURS "
            f"({settings.mail_hold_hours:g}) + DJAI_RETENTION_HOURS ({settings.retention_hours:g}) must be at most "
            f"{CARD_HOLD_HOURS} (a card hold lasts 7 days)"]


def fils(amount) -> int:
    """AED amount (``"283.80"``) in the currency's smallest unit (two decimals)."""
    return int((Decimal(str(amount)) * 100).to_integral_value())


def verify_signature(payload: bytes, header: str, secret: str, now: float,
                     tolerance: float = SIGNATURE_TOLERANCE_S) -> None:
    """Stripe's scheme: ``Stripe-Signature: t=<unix>,v1=<hex>[,v1=...]`` where v1 is HMAC-SHA256, keyed with the
    endpoint secret, of ``"<t>.<raw body>"``. Raises ``SignatureError``; the replay window is ``tolerance``."""
    pairs = [p.split("=", 1) for p in (header or "").split(",") if "=" in p]
    stamp = next((v for k, v in pairs if k.strip() == "t"), "")
    sigs = [v.strip() for k, v in pairs if k.strip() == "v1"]
    if not stamp.isdigit() or not sigs or not secret:
        raise SignatureError("missing or malformed signature")
    if abs(now - int(stamp)) > tolerance:
        raise SignatureError("timestamp outside the tolerance")
    expected = hmac.new(secret.encode(), stamp.encode() + b"." + payload, hashlib.sha256).hexdigest()
    if not any(hmac.compare_digest(expected, s) for s in sigs):
        raise SignatureError("no matching signature")


def branding(settings) -> dict:
    """The Checkout Session's ``branding_settings``: Sonobolt's name and colours, and the logo and icon by URL when
    they are https addresses (``{"type": "url", "url": ...}``; Stripe wants a PNG or JPG of at least 128 px under
    512 KB)."""
    images = {kind: {"type": "url", "url": url} for kind, url in (("logo", settings.stripe_logo_url),
                                                                  ("icon", settings.stripe_icon_url))
              if HTTPS_URL.fullmatch(url or "")}
    return {**BRANDING, **images}


def flatten(params: dict, prefix: str = "") -> list[tuple[str, str]]:
    """Stripe's form encoding: ``{"a": {"b": [1]}}`` -> ``a[b][0]=1``."""
    out: list[tuple[str, str]] = []
    for key, value in params.items():
        name = f"{prefix}[{key}]" if prefix else str(key)
        if isinstance(value, dict):
            out += flatten(value, name)
        elif isinstance(value, (list, tuple)):
            out += flatten({str(i): v for i, v in enumerate(value)}, name)
        elif value is not None:
            out.append((name, str(value).lower() if isinstance(value, bool) else str(value)))
    return out


class StripeGateway:
    """The few Stripe calls the shop makes. Tests replace this class's instance with a fake of the same methods."""

    def __init__(self, secret_key: str, session=None, timeout: tuple[float, float] = (5.0, 20.0)):
        self._key, self._session, self._timeout = secret_key, session, timeout

    def _call(self, method: str, path: str, params: dict | None = None, idem: str | None = None) -> dict:
        if self._session is None:
            import requests      # deferred: a caller-supplied session never needs it
            self._session = requests.Session()
        headers = {"Authorization": f"Bearer {self._key}", "Stripe-Version": API_VERSION}
        if idem:
            headers["Idempotency-Key"] = idem
        try:
            r = self._session.request(method, API + path, data=flatten(params or {}) or None, headers=headers,
                                      timeout=self._timeout)
        except Exception as exc:          # noqa: BLE001 - a network failure; its text could carry the URL or headers
            raise StripeError(0, type(exc).__name__) from None
        try:
            body = r.json()
        except ValueError:
            body = {}
        if r.status_code >= 400 or not isinstance(body, dict):
            err = body.get("error") if isinstance(body, dict) else None
            raise StripeError(r.status_code, str((err or {}).get("code") or (err or {}).get("type") or ""))
        return body

    def create_checkout(self, params: dict, idem: str) -> dict:
        return self._call("POST", "/v1/checkout/sessions", params, idem)

    def expire_checkout(self, session_id: str) -> dict:
        return self._call("POST", f"/v1/checkout/sessions/{session_id}/expire")

    def retrieve_intent(self, intent: str) -> dict:
        return self._call("GET", f"/v1/payment_intents/{intent}")

    def capture(self, intent: str, amount: int, idem: str) -> dict:
        return self._call("POST", f"/v1/payment_intents/{intent}/capture", {"amount_to_capture": amount}, idem)

    def cancel(self, intent: str, idem: str) -> dict:
        return self._call("POST", f"/v1/payment_intents/{intent}/cancel", None, idem)

    def refund(self, intent: str, idem: str) -> dict:
        return self._call("POST", "/v1/refunds", {"payment_intent": intent}, idem)


def _background(fn, *args) -> None:
    threading.Thread(target=fn, args=args, daemon=True).start()


class Payments:
    """Payment state of the shop's jobs. ``manager.payments`` is this object, or None (development without keys: the
    old behaviour, every invoice unpaid and every job queued at once)."""

    def __init__(self, settings, manager, gateway, now=time.time, background=_background):
        self.settings, self.manager, self.gateway = settings, manager, gateway
        self.now, self.background = now, background
        self.live = settings.stripe_secret_key.startswith(LIVE_KEY)
        self._events = manager.data / "payments" / "events"
        self._lock = threading.Lock()          # one webhook at a time: a replay never overlaps its original
        self.checkout_s = int(min(CHECKOUT_MAX_S, max(CHECKOUT_MIN_S, settings.checkout_minutes * 60)))

    # ------------------------------------------------------------ small helpers
    def payment(self, job_id: str) -> dict:
        job = self.manager._jobs.get(job_id) or {}
        return dict((job.get("order") or {}).get("payment") or {})

    def _set(self, job_id: str, **fields) -> dict:
        return self.manager.set_payment(job_id, **fields)

    def _job(self, obj: dict) -> dict | None:
        """The job an event's object belongs to: its metadata names it (we put it there), and it must exist."""
        jid = str((obj.get("metadata") or {}).get("job_id") or obj.get("client_reference_id") or "")
        job = self.manager._jobs.get(jid) if JOB_ID.fullmatch(jid) else None
        if job is None:
            event("payment_unknown_job")
        return job

    def _discard(self, job_id: str, message: str, reason: str) -> None:
        job = self.manager._jobs[job_id]
        self.manager.stop_job(job, message, reason)

    # ------------------------------------------------------------ checkout (order time)
    def start_checkout(self, job_id: str, email: str, base_url: str) -> str:
        """Create the Checkout Session for the quote and return its URL. Raises ``StripeError``."""
        job = self.manager._jobs[job_id]
        quote = job["order"]["quote"]
        now = int(self.now())
        params = {
            "mode": "payment", "client_reference_id": job_id, "customer_email": email,
            "success_url": f"{base_url}/#job={job_id}", "cancel_url": f"{base_url}/#job={job_id}",
            "expires_at": now + self.checkout_s, "integration_identifier": INTEGRATION,
            "line_items": [{"quantity": 1, "price_data": {
                "currency": CURRENCY, "unit_amount": fils(quote["total_amount"]),
                "product_data": {"name": f"Sonobolt mix, up to {quote['length']} (maximum price)"}}}],
            # the account is the owner's QuotesDone one (its descriptor QUOTESDONE): the suffix makes the statement
            # read "QUOTESDONE* SONOBOLT"; ``app`` marks our holds among the other business's
            "payment_intent_data": {"capture_method": "manual", "statement_descriptor_suffix": DESCRIPTOR_SUFFIX,
                                    "metadata": {"job_id": job_id, "app": APP},
                                    "description": f"Sonobolt mix {job.get('invoice', {}).get('number', '')}".strip()},
            "metadata": {"job_id": job_id, "app": APP}, "custom_text": {"submit": {"message": SUBMIT_NOTE}},
            "branding_settings": branding(self.settings)}
        session = self.gateway.create_checkout(params, f"checkout-{job_id}")
        self._set(job_id, status=AWAITING, session=session["id"], checkout_url=session["url"],
                  session_expires_at=params["expires_at"])
        return session["url"]

    def checkout_url(self, job_id: str) -> str | None:
        """The open session's URL, while it can still be paid."""
        pay = self.payment(job_id)
        if pay.get("status") == AWAITING and pay.get("checkout_url") and self.now() < pay.get("session_expires_at", 0):
            return pay["checkout_url"]
        return None

    # ------------------------------------------------------------ webhook
    def handle(self, payload: bytes, header: str) -> dict:
        """Verify, then act once per event id. Raises ``SignatureError``; any other exception means "not handled"
        (the route answers 500 and Stripe retries, and the event id is not recorded)."""
        verify_signature(payload, header, self.settings.stripe_webhook_secret, self.now())
        evt = json.loads(payload)
        eid = str(evt.get("id", ""))
        if not EVENT_ID.fullmatch(eid):
            raise SignatureError("event without a valid id")
        if bool(evt.get("livemode")) != self.live:          # a test event at a live key, or the reverse
            event("payment_event_wrong_mode")
            return {"received": True, "ignored": "livemode"}
        with self._lock:
            marker = self._events / f"{eid}.json"
            if marker.exists():
                return {"received": True, "duplicate": True}
            self._dispatch(str(evt.get("type", "")), (evt.get("data") or {}).get("object") or {})
            self._events.mkdir(parents=True, exist_ok=True)
            # ponytail: one small file per event, kept for ever (ids and types only); prune when the folder is big
            atomic_write_json(marker, {"type": evt.get("type"), "at": self.manager.clock()})
        return {"received": True}

    def _dispatch(self, kind: str, obj: dict) -> None:
        if kind == "payment_intent.amount_capturable_updated":
            self._authorized(obj)
        elif kind == "checkout.session.expired":
            self._expired(obj)
        elif kind == "payment_intent.canceled":
            self._canceled(obj)
        # every other event is acknowledged and ignored

    def _authorized(self, pi: dict) -> None:
        """The hold is in place: the order may start. Anything but the one expected first authorisation of an
        order still waiting for it is released at once (a late hold on a withdrawn order, a second hold)."""
        job = self._job(pi)
        intent = str(pi.get("id", ""))
        if not re.fullmatch(r"pi_[A-Za-z0-9_]{1,200}", intent):
            return
        if job is None:
            return self._release_orphan(pi, intent)
        jid, pay = job["id"], self.payment(job["id"])
        if pay.get("intent") == intent and pay.get("status") in (AUTHORIZED, CAPTURED):
            return          # the same hold again
        waiting = job.get("status") == "awaiting_payment" and not (pay.get("intent") and pay["intent"] != intent)
        # The hold is read back from Stripe, not taken from the event: a signed event is a snapshot, and one that
        # arrives late (after the hold was cancelled) must not start a job nobody can be charged for.
        live = self.gateway.retrieve_intent(intent) if waiting else {}
        right = (live.get("status") == "requires_capture" and str(live.get("currency")).lower() == CURRENCY
                 and live.get("amount_capturable") == fils(job["order"]["quote"]["total_amount"])
                 and (live.get("metadata") or {}).get("job_id") == jid)
        if not (waiting and right):
            event("payment_hold_refused", job=jid, status=job.get("status"), right=right)
            self._cancel_intent(intent, f"cancel-{intent}")
            return
        self._set(jid, status=AUTHORIZED, intent=intent)
        notices.queue_receipt(self.manager, job)          # sent by the background loop, never on this request
        self.manager.begin(jid)

    def _release_orphan(self, pi: dict, intent: str) -> None:
        """A hold of ours for a job this server does not know (its data was lost, say) must not stay on a customer's
        card. Only a hold we made is touched: it names a job id AND carries ``app`` (the Stripe account is shared with
        another business, whose payments also reach this endpoint and are none of our business)."""
        if not JOB_ID.fullmatch(str((pi.get("metadata") or {}).get("job_id") or "")):
            return
        live = self.gateway.retrieve_intent(intent)
        if live.get("status") == "requires_capture" and (live.get("metadata") or {}).get("app") == APP:
            event("payment_orphan_hold_released")
            self._cancel_intent(intent, f"cancel-{intent}")

    def _expired(self, session: dict) -> None:
        job = self._job(session)
        if job is None or job.get("status") != "awaiting_payment" or self.payment(job["id"]).get("session") != session.get("id"):
            return          # paid already, or an old session of an order that moved on
        self._discard(job["id"], UNPAID, "payment was not completed")

    def _canceled(self, pi: dict) -> None:
        job = self._job(pi)
        if job is None:
            return
        pay = self.payment(job["id"])
        if pay.get("intent") != pi.get("id") or pay.get("status") != AUTHORIZED:
            return          # our own release (already recorded), or a hold we never accepted
        self._set(job["id"], status=RELEASED)
        if job.get("status") in ("awaiting_payment", "queued", "running", "review"):
            self._discard(job["id"], HOLD_CANCELLED, "payment hold cancelled")

    # ------------------------------------------------------------ capture and release
    def _cancel_intent(self, intent: str, idem: str) -> None:
        """Cancel a hold. Already cancelled is fine; already captured is refunded (it cannot be taken back otherwise)."""
        try:
            self.gateway.cancel(intent, idem)
        except StripeError as exc:
            if exc.code != "payment_intent_unexpected_state":
                raise
            if self.gateway.retrieve_intent(intent).get("status") == "succeeded":
                self.gateway.refund(intent, f"refund-{intent}")

    def settle(self, job_id: str) -> None:
        """The mix is delivered: capture what the finalized invoice says (never more than the hold). Never raises
        for Stripe; a failure is recorded, alerted and retried by ``sweep``."""
        pay, inv = self.payment(job_id), self.manager.invoices.get(job_id)
        if pay.get("status") not in (AUTHORIZED, CAPTURE_FAILED) or inv is None or inv.get("billing") != "final":
            return
        if inv.get("status") == "void":
            return self.release(job_id)
        intent, amount = pay["intent"], fils(inv["total_amount"])
        try:
            if amount <= 0:          # nothing delivered: nothing owed
                self._cancel_intent(intent, f"cancel-{intent}")
                self._set(job_id, status=RELEASED)
                return
            try:
                self.gateway.capture(intent, amount, f"capture-{intent}-{amount}")
            except StripeError as exc:
                if exc.code != "payment_intent_unexpected_state" or \
                        self.gateway.retrieve_intent(intent).get("amount_received") != amount:
                    raise          # a capture the earlier try made, lost before it was recorded, is accepted
            self._set(job_id, status=CAPTURED, captured_amount=inv["total_amount"], capture_error=None)
        except StripeError as exc:
            self._set(job_id, status=CAPTURE_FAILED, capture_error=exc.code or str(exc.status))
            log.error("ALERT: the payment for job %s could not be captured (%s); it is retried every cleanup run "
                      "and the hold ends 7 days after payment", job_id, exc.code or exc.status)
            event("payment_capture_failed", job=job_id, status=exc.status)
            if job := self.manager._jobs.get(job_id):          # once per job, whatever the retries
                alerts.job_alert(self.manager, job, "capture_failed", f"payment not captured (job {job_id[:4]}…)", [
                    f"The payment for job {job_id} could not be captured ({exc.code or exc.status}).",
                    "It is retried at every cleanup run; the card hold ends 7 days after payment."])

    def release(self, job_id: str) -> None:
        """A void order owes nothing (Terms 10.5, 10.10): end the open session, cancel the hold, or refund what
        was taken. Recorded only when Stripe accepted it, so ``sweep`` retries the rest."""
        pay = self.payment(job_id)
        status = pay.get("status")
        try:
            if status == AWAITING and pay.get("session"):
                try:
                    self.gateway.expire_checkout(pay["session"])
                except StripeError as exc:
                    if exc.status != 400:          # 400: already expired or already paid; a late hold is cancelled above
                        raise
                self._set(job_id, status=RELEASED)
            elif status in (AUTHORIZED, CAPTURE_FAILED):
                self._cancel_intent(pay["intent"], f"cancel-{pay['intent']}")
                self._set(job_id, status=RELEASED)
            elif status == CAPTURED:
                self.gateway.refund(pay["intent"], f"refund-{pay['intent']}")
                self._set(job_id, status=REFUNDED)
        except StripeError as exc:
            event("payment_release_failed", job=job_id, status=exc.status)

    # ------------------------------------------------------------ reconciliation
    def sweep(self) -> None:
        """Run with the cleanup: what a lost event or a crash left behind."""
        now = self.manager.clock()
        for job in list(self.manager._jobs.values()):
            jid, pay = job["id"], self.payment(job["id"])
            status, p = job.get("status"), pay.get("status")
            try:
                if status == "awaiting_payment":
                    if p == AUTHORIZED:          # a crash between the hold and the start
                        self.manager.begin(jid)
                    elif now > float(job.get("created_at") or now) + self.checkout_s + EXPIRY_GRACE_S:
                        self._discard(jid, UNPAID, "payment was not completed")
                elif status == "failed" and p in (AWAITING, AUTHORIZED, CAPTURED, CAPTURE_FAILED):
                    self.release(jid)
                elif status == "done" and p in (AUTHORIZED, CAPTURE_FAILED) and (
                        job.get("delivery") or {}).get("state", "sent") == "sent":          # not while its link is unsent
                    self.settle(jid)
            except Exception as exc:          # noqa: BLE001 - one job never stops the others
                event("payment_sweep_error", job=jid, error=type(exc).__name__)
