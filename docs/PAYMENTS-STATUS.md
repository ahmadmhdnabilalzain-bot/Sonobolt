# Payments status (branch claude/payments-stripe-20261109, PR #230)

Updated 9 Nov 2026. Test mode only; Stripe is mocked in every test; no account, sign-in or real key was used.

## Decision

Authorise, then capture. Checkout holds the quote (`capture_method=manual`); delivery captures the delivered length; a void, withdrawn, failed or unpaid order cancels the hold. Fits Terms 10.2 (quote is the maximum), 10.5 (void owes nothing). A card hold lasts 7 days; production refuses to start unless `DJAI_MAX_JOB_AGE_HOURS + DJAI_RETENTION_HOURS <= 168`.

Account: the owner's existing QuotesDone Stripe account, no new account. Its statement descriptor is QUOTESDONE; every session sends `statement_descriptor_suffix=SONOBOLT`, so statements read "QUOTESDONE* SONOBOLT". The account also serves another business, so the app marks its holds `metadata.app=sonobolt` and ignores everything else that reaches the webhook.

## Done

`web/payments.py`, `routes/payments.py` (webhook, `/api/jobs/{id}/pay`), mandatory `Idempotency-Key` on `POST /api/jobs` when Stripe is on, `awaiting_payment` status (nothing processed before the hold is confirmed), capture at delivery, release and sweep, Stripe ids on the invoice, production checks (live restricted key, webhook secret, hold window), events of the other mode ignored, an orphan hold of ours (unknown job) cancelled, `deploy/README.md` env rows, order page redirect to Checkout.

## Tests

`tests/test_lean_web_payments.py` (signature, replay, reordering, key, capture, release, orphan, livemode, clock), plus the hardening and legal production-start tests. Local: the whole web suite passes except two e2e tests that need ffmpeg (`/health` 503; same on main). CI is the gate.

## Left

- `site-v3/src/create/app.js` is a simulation with no call to `/api/jobs`, so nothing to change there yet; the real order page (`static/index.html`) sends the key and follows `checkout_url`. Whatever page calls the API for real must send `Idempotency-Key`.
- Terms 10.4 wording ("until online checkout is switched on") and a native check of the Arabic invoice strings: a legal pass.
- Not handled: disputes (`charge.dispute.*`) arrive in the dashboard.

## Dashboard steps for the owner (existing QuotesDone account, in order)

1. Sign in to the QuotesDone Stripe account. Do not create an account.
2. Settings > Business > Public details: confirm the statement descriptor is QUOTESDONE (the app adds the SONOBOLT suffix). Checkout shows the account's public business name (shared with the other business, so leave it as is, "Quotesdone Technologies" matching the Terms and invoices); the line item reads "Sonobolt mix, up to ... (maximum price)".
3. Developers > API keys > Create restricted key (live): Checkout Sessions Write, PaymentIntents Write, Refunds Write, nothing else. Copy `rk_live_...` into the host's secret store as `DJAI_STRIPE_SECRET_KEY`.
4. Developers > Webhooks > Add endpoint (live mode): URL `https://<DJAI_PUBLIC_URL host>/api/stripe/webhook`, events `payment_intent.amount_capturable_updated`, `payment_intent.canceled`, `checkout.session.expired`. Copy the signing secret `whsec_...` as `DJAI_STRIPE_WEBHOOK_SECRET`.
5. Settings > Payment methods: leave cards, Apple Pay and Google Pay on; the app sets no payment-method list.
6. Before launch, do one test-mode order end to end with a test key on a non-production deployment, then switch the two secrets to live.
