# Payments status (branch claude/payments-stripe-20261109, PR #230)

Updated 9 Nov 2026. Test mode only; Stripe is mocked in every test; no account, sign-in or real key was used.

## Decision

Authorise, then capture. Checkout holds the quote (`capture_method=manual`); delivery captures the delivered length; a void, withdrawn, failed or unpaid order cancels the hold. Fits Terms 10.2 (quote is the maximum), 10.5 (void owes nothing). A card hold lasts 7 days, jobs at most 96 h.

## Done (code complete, pushed)

`web/payments.py`, `routes/payments.py` (webhook, `/api/jobs/{id}/pay`), `Idempotency-Key` on `POST /api/jobs`, `awaiting_payment` status (nothing processed before the hold is confirmed), capture at delivery, release and sweep, Stripe ids on the invoice, production key checks, `deploy/README.md` env rows, order page redirect to Checkout. 28 new tests in `tests/test_lean_web_payments.py`.

## Tests

Local: whole `tests/test_lean_web*.py` passes except two e2e tests that need ffmpeg (`/health` 503; same on main). CI on head 2cdd6b8: lint fixed, `image` and `site` pass, `test` was still running when this was written.

## Left

- Confirm CI `test` green on the head, independent review, then merge (owner rule: after review and green CI on the exact head).
- `site-v3/src/create/app.js`: send `Idempotency-Key`, follow `checkout_url`, handle `awaiting_payment`.
- Terms 10.4 wording ("until online checkout is switched on") and a native check of the Arabic invoice strings.
- Dashboard steps (owner): Sonobolt Stripe account under the same login, public business name and statement descriptor SONOBOLT, restricted live key, webhook `{DJAI_PUBLIC_URL}/api/stripe/webhook` with events `payment_intent.amount_capturable_updated`, `payment_intent.canceled`, `checkout.session.expired`; secrets into the host's secret store.
- Not handled: disputes (`charge.dispute.*`).
