# Security review against the owner's CWE list

10 November 2026, on `main` at `ed8263d3` plus this branch. Scope: the web app (`src/djai/lean/web/`), the engine code
it calls on customer files (`src/djai/lean/audio_io.py`, `stems_local.py`, `lyrics_ref.py`, `energy.py`), the app's
browser code (`site-v3/src/app/*.js`, served built from `static/site/`), `deploy/Dockerfile`, `deploy/Caddyfile`,
`infra/modules/apps.bicep` and `.github/workflows/`. Earlier work this builds on: `docs/PRODUCTION-READINESS.md`
(9 Nov, written before accounts existed), `docs/legal/RED-TEAM.md`, and the tests named below.

**Method and limits.** Each finding comes from reading the code path from where the input arrives to where it is used,
plus the existing tests. The code fixes (F1 to F3) have regression tests that fail on the old code and pass on the
new one (`tests/test_lean_web_security_cwe.py`: 19 of its 23 tests fail on `main`; the other 4 check that working
setups still work). Nothing was run against the live Azure app, Stripe or a real clamd. No fuzzing, and no dependency audit
(PRODUCTION-READINESS row 65 covers that). A verdict of "not affected" means that the code path the CWE needs was looked
for and is absent. The evidence column shows where.

Verdicts: **not affected**: the vulnerable construct does not exist here. **Mitigated**: the construct exists and is
defended, as described. **Fixed here**: it was weak, and this branch changes it.

## Summary

| CWE | Verdict | Evidence (file:line) | Fix / test |
|---|---|---|---|
| 78 OS command injection | Not affected | Every subprocess call passes an argv list. No `shell=True`, `os.system` or `os.popen` anywhere in `src/` or `tools/`. Calls on customer files: `web/engine.py:23,37`, `audio_io.py:29,44,50,56,69`, `web/mvsep.py:207`. Uploaded names never reach a command: they are sanitised (`web/util.py:27-43`, no `:` or separators), stored under `DATA/jobs/<32-hex>/uploads/` (`web/jobs.py:89,360-363`), and the engine works on `songs/<id><ext>` (`web/pipeline.py:97-98`). A path always starts with the data directory, so a leading `-` cannot become an option. | Existing: `tests/test_lean_web.py:411` (traversal name), PRODUCTION-READINESS "What was tested" (hostile names through real ffprobe). |
| 77 Command injection | Not affected | Same call sites as CWE-78. No templated command strings, and no customer text is placed in an ffmpeg filter graph (filters are constants: `audio_io.py:56,69`). Workflows: no `${{ }}` of untrusted input inside `run:`. The dispatch inputs (`app-domain.yml:44`, `site-production.yml:52-53,140`, `gpu-test.yml:62`) pass through `env:`, and only users with write access can dispatch. | None needed. |
| 94 Code injection (owner wrote 78) | Not affected | No `eval`, `exec`, `compile` or `pickle` in `src/`. `torch.load(..., weights_only=True)` on pinned, SHA-256-checked weights (`stems_local.py:96-112,191`, `tagger.py:93`). YAML uses a `SafeLoader` subclass with only a tuple constructor added (`stems_local.py:183-186`). `np.load` keeps its default `allow_pickle=False` and reads only files the engine wrote. `importlib` appears only in a QA tool loader that takes fixed paths (`music/validate.py:323-328`), never on the web path. No server-side templates: pages are filled by plain string replacement with escaping (`web/sitepage.py:29-36`). | None needed. |
| 918 SSRF | Not affected (app); mitigated (decoders) | No URL comes from a customer. Outbound hosts are fixed: Stripe `https://api.stripe.com` (`web/payments.py:44,148-167`); MVSEP fixed origin, https, redirects off, download host allow-list (`web/mvsep.py:115,150-164`), off by default; LRCLIB fixed API (`lyrics_ref.py:31`), off in production; ReccoBeats fixed base (`energy.py:416`), not on the web path; model weights from pinned URLs and hashes (`stems_local.py:96-112`); SMTP and clamd from operator settings only. Decoders: a playlist hidden in an "audio" upload is the ffmpeg SSRF route. FFmpeg refuses HLS under a non-playlist extension and allows only `file,crypto,data` inside a local playlist (checked on 6.1.1 with an ID3-prefixed HLS file and a local listener: no request arrived). The probe accepts only `mp3`/`wav`/`flac`/`m4a` demuxers (`web/engine.py:22-31`, `web/util.py:16`) before any decode, and uploads are refused unless their first bytes match (`web/util.py:59-70`). | None needed. FFmpeg is kept current by the weekly Dependabot PRs (see 120, F4). |
| 862 Missing authorization | Mitigated | Every route was checked. **Account routes:** orders need a session, checked before the body is read (`web/guards.py:139`) and again in the handler (`web/routes/orders.py:223-239`). Withdraw and pay require the order's own account (`web/routes/mixes.py:56-63`, `web/routes/payments.py:38-47`). `/api/me/mixes` lists only the account's own jobs, matched by account id (`web/routes/mixes.py:49-53`, `web/accounts.py` `jobs_of`). **Admin routes:** every handler calls `_require_admin` (`web/routes/admin.py:40-55,64-165`). **Job-link routes** (`GET /api/jobs/{id}`, `mix.mp3`, `invoice`, `invoice.html`): the 128-bit random id (`web/jobs.py:358`) is the capability, by design. Name and email are never shown there (`web/routes/mixes.py:23-29`, `views.public_job`). **Emailed link:** 256-bit token, only its hash is stored (`web/jobs.py:502-512`). | Existing: `test_lean_web_accounts.py:743` (withdraw), `test_lean_web_compliance.py:240`, `test_lean_web_hardening.py:127`, `test_lean_web_isolation.py:77,95`. Owner decision D2 below. |
| 863 Incorrect authorization | Mitigated | Ownership is compared by account id, not by email, so a new account on a deleted account's email sees nothing (`web/accounts.py` `jobs_of`). A deletion code is bound to the signed-in account and needs both the session and the code (`web/routes/auth.py:166-182`). Order keys are hashed with the account id, so one account cannot replay or block another's (`web/routes/orders.py:345-359`). Stripe events act only on a job named in our own metadata, and the hold is read back from Stripe instead of trusted from the event (`web/payments.py:212-218,286-311`). Strike and blocklist decisions are admin-only. | Existing tests as above, plus `test_lean_web_payments.py:367`. |
| 306 Missing authentication for a critical function | Mitigated | Production refuses to start without an admin token of at least 32 characters (`web/app.py:105-106`). Without a token the admin routes answer 404 (`web/routes/admin.py:44-45`). The Stripe webhook verifies the signature and refuses an empty secret (`web/payments.py:112-125,259`), and a half-configured key pair stops the app (`web/app.py` `create_app`). Placing an order, withdrawing, paying and deleting an account all need a session (above). Public by design: the takedown form (legal requirement, rate limited: `web/routes/public.py:125-145`), `/health` (only `{"ok"}`), quote, parse and config. The old development sign-in (`DJAI_DEV_AUTH`) no longer exists in code, and production refuses the variable (`web/app.py:97-99`). | Existing: `test_lean_web_hardening.py:181`, `test_lean_web_payments.py:218,227`. |
| 287 Improper authentication | **Fixed here** (F1, F3); otherwise mitigated | One-time codes: 6 digits from `secrets` (`web/accounts.py:590`), only an HMAC is stored, 10 minutes, 5 tries per code (`:92`). Each code is bound to the browser that asked for it (`:575-583`). Caps: 20 wrong guesses an hour per email, 5 codes an hour and 20 a day per inbox (`:93-95,605-651`), and, since F3, a 24-hour lock after 10 wrong codes for an email in 24 hours from unknown browsers; known browsers keep their hourly cap (`:96-103`). Admin token: compared as a constant-time hash; 5 failures lock the address for 15 minutes (`web/guards.py` `tokens_equal`, `FailureLockout`; `web/routes/admin.py:40-55`). **F1, the handover's open item:** `DJAI_REVIEW_CODE` gave `DJAI_REVIEW_EMAIL` a fixed code that was never mailed and never expired, also in production (`web/accounts.py` `_review_code`, before this branch). That is a standing shared password: it is written in the store review notes, and if the variable is left set after a review, or set to a real customer's email, anyone holding the code signs in as that account. | `review_problems` / `review_open` (`web/accounts.py:153-195`), `_review_code` (`:529-540`), start check (`web/app.py:125`). Production now refuses to start with the code unless `DJAI_REVIEW_UNTIL` is a UTC date at most 30 days ahead. The code stops working at that moment without a restart, after which the account gets ordinary mailed codes. Development is unchanged. Tests: `tests/test_lean_web_security_cwe.py` (F1, 9 tests). Documented in `deploy/README.md`. **F3 (decision D3):** the daily lock for unknown browsers, 12 tests. |
| 501 Trust boundary violation | Mitigated | Client address: `X-Forwarded-For` only with `DJAI_TRUST_PROXY=1`, and then its last entry, which our own proxy wrote (`web/guards.py:39-45`). uvicorn ignores proxy headers (`deploy/Dockerfile:81`). `CF-Connecting-IP` and `CF-IPCountry` are believed only from Cloudflare's published ranges (`web/guards.py:48-60`, `web/geo.py:47-57`), the same list Caddy trusts (`deploy/Caddyfile:102-103`). Price: the server probes the songs itself; the browser's lengths are only a preview, and its `quote_total` is compared, never used (`web/routes/orders.py:399-433`). Ticks are checked against the hash of the server's own wording (`:187-202`). Stripe: signed, deduplicated, livemode-checked, and the hold re-read from Stripe (`web/payments.py:256-311`). Production has no Host-header-derived URL: `DJAI_PUBLIC_URL` must be https and is used first (`web/app.py:110`, `web/routes/orders.py:365`). | Existing: `test_lean_web_legal.py:440`, `test_lean_web_attestation.py:155,173`. |
| 269 Improper privilege management | Mitigated | The container runs as UID 1000, not root (`deploy/Dockerfile:63-65`). Accounts have no role field, and no route can change one: there are two roles, the customer (session) and the owner (admin token), and the request models carry fixed fields only (`web/routes/auth.py:33-65`, `web/routes/admin.py:19-37`). Workflows default to `contents: read`, and the deploy jobs sit behind GitHub environments (`app-domain.yml:16,34,67,98`, `site-production.yml:32,46`). There is no `pull_request_target` or `workflow_run` anywhere. Azure: secrets are `secretRef`s, not plain values (`infra/modules/apps.bicep:61-78`). Open from PRODUCTION-READINESS row 50: the VPS run still uses default capabilities and a writable root filesystem. | Existing: `test_lean_web_hardening.py:293-298` (image). |
| 384 Session fixation | Mitigated | Each sign-in creates a new random session token and ends the one the browser held (`web/accounts.py:796-807`, `web/routes/auth.py:145-147`). The code binding is rotated too (`web/routes/auth.py:143-148`, `web/accounts.py:653-661`). Cookies are `__Host-` prefixed, `Secure`, `HttpOnly` (session and binding) and `SameSite=Lax`, so a sibling host such as `sonobolt.com` cannot plant them (`web/security.py:32-34`, `web/routes/auth.py:68-69`). Sign-out ends the session on the server. Sessions expire after 30 days, or after 7 days unused (`web/accounts.py` `SESSION_TTL_S`, `SESSION_IDLE_S`). Sign-in is CSRF-protected, which blocks login CSRF (`web/security.py:103-108`). | Existing: `test_lean_web_accounts.py:250,659`. |
| 89 SQL injection | Not affected | No database driver or SQL anywhere in `src/`, `tools/` or `site-v3/`. A search for `sqlite`, `psycopg`, `sqlalchemy`, `.execute(` and `cursor(` finds only a comment (`web/accounts.py:490`). State is JSON files written atomically. | None. Re-check if SQLite arrives (that comment plans it). |
| 120 Buffer overflow | Not affected (our code); residual in third-party decoders | No C, C++, Cython, `ctypes` or `cffi` of our own. Untrusted bytes do reach native code: FFmpeg (probe, decode), libsndfile (`audio_io.py:22-25` reads `.wav` directly), zlib (zip) and ClamAV. Before any decoder: size caps (`web/guards.py:127-145`, `web/routes/orders.py:278-292`), a magic-byte check, a ClamAV scan (`web/routes/orders.py:295`, `:121`), a demuxer allow-list at probe (`web/engine.py:22-31`), probe and decode timeouts (60 s and 120 s), and a non-root container. | Weekly Dependabot PRs for the pinned base image and the actions (F4, `.github/dependabot.yml`), since a decoder CVE is patched by Debian, not by us. |
| 79 XSS | **Fixed here** (F2, defence in depth); otherwise mitigated | Server sinks escape every customer value: invoice (`web/invoices.py:218`, every field through `e()`), email HTML (`web/mail.py:91-105`), legal markdown (`web/compliance.py:57-58`, escaped before marks), notice answer (`web/routes/public.py:128`), filled page values (`web/sitepage.py:33`). Browser code writes customer text (file names, ID3 titles, invoice numbers) through `esc()`, which escapes `& < > " '` (`site-v3/src/app/api.js:8`; uses in `create.js:24,102,230,298-336` and `mixes.js:22-42`), or through `textContent`. Every response carries a CSP (`web/security.py:52-55,136`), and the app's pages allow only their own inline scripts, by hash. **F2:** the doc pages (Terms, Privacy, Copyright, the notice answer) computed their CSP from the finished page (`web/context.py:29-31` called `sitepage.csp(content)`), so any `<script>` that reached the page through a filled value would have been allowed by its own hash, and the CSP would not have helped in exactly the case it exists for. No such injection was found, since all filled values are escaped. | The policy now comes from the template file (`sitepage.doc_csp`, `web/sitepage.py:46-50`; `web/context.py:29-33`). Tests: `tests/test_lean_web_security_cwe.py` (F2, 2 tests). Existing: `test_lean_web_compliance.py:144,291`, `test_lean_web_accounts.py:300,642`. |

**Uploads and zips (asked alongside 120 and 22):** the request is capped by its declared length before the body is
read, and chunked bodies are refused (`web/guards.py:117-142`). Per-file and total caps apply while streaming
(`web/routes/orders.py:278-292`). Zips: the central directory is sized from the tail before opening, then members that
climb out, are absolute, are links, are encrypted or are nested archives are refused. The entry count and the
compression ratio are capped (20), and the real bytes are counted against the header (`web/zipsafe.py:39-119`). Names
are written only as sanitised base names, checked to stay inside `uploads/` (`web/routes/orders.py:140-147,276`).
Tests: `test_lean_web_flow.py:117-215`. The static `/assets/{path}` route resolves the path and checks containment
(`web/routes/public.py:102-108`).

**Caddyfile (VPS path):** `/api/admin` and `/api/admin/*` answer 404 to everyone outside `DJAI_ADMIN_ALLOW_IPS`. That
variable defaults to a documentation address, so admin starts shut (`deploy/Caddyfile:137-144`). Caddy matches on the
decoded, cleaned path, and uvicorn routes on the decoded path too, so `%2F` and `..` forms reach the same matcher. The
app checks the token behind it anyway. Bodies are capped (64 KiB, 8100 MiB on uploads only), the headers are set, and
there is no access log. **This protection does not exist on the Azure deployment** (see D1).

**GitHub workflows:** there is no `pull_request_target`, `workflow_run` or `issue_comment` trigger. No `${{ }}` of
event or input data is used inside a `run:` script; the only `${{ }}` in scripts are `runner.temp` (`lean-tests.yml:54,62,65`).
Secrets go only to the dispatch-only jobs behind environments. Checkout uses `persist-credentials: false` in the site
workflows. `lean-tests.yml` uses tag-pinned (not SHA-pinned) `actions/checkout@v4` and `setup-python@v5`. That is
hardening, not a vulnerability, and is left as is.

**GPU worker receipt and attestation path:** not on `main`. `DJAI_WORKER_RECEIPT_KEY` is wired as a secret in
`infra/modules/apps.bicep:67,78`, but no code reads it. Review it when the worker PR lands: in particular, how the
receipt is signed, what is compared in constant time, and whether a replayed receipt is refused. The `attestation`
tests on `main` cover the customer's rights record (`retention.write_attestation`), not the worker.

## The fixes

**F1: the fixed App Review code is gated in production** (`web/accounts.py`, `web/app.py`).
`DJAI_REVIEW_EMAIL` with `DJAI_REVIEW_CODE` (6 digits) now also needs `DJAI_REVIEW_UNTIL` in production:

- Missing, unreadable, or more than 30 days ahead: production refuses to start and names the variable, never the code.
- Already past: the app starts and the code is ignored, so a forgotten variable cannot stop the service.
- At run time, the code works only while `now < until <= now + 30 days`, without needing a restart.
- Half a setup (an email without a valid code, or the reverse) is refused.
- Development keeps the old behaviour, which the existing test `test_lean_web_accounts.py:239` covers.

**F2: the doc pages' CSP comes from the template, not the response** (`web/sitepage.py`, `web/context.py`).
`sitepage.csp(page)`, which hashed every `<script>` in the finished HTML, is replaced by `sitepage.doc_csp()`. It hashes
the scripts of `static/site/doc/index.html`, whose one script (the menu) holds no `{{token}}`, so the legitimate hash is
unchanged.

**F3: a daily lock on code guessing for unknown browsers** (decision D3, amended: `web/accounts.py` `LOCK_WRONG`,
`KNOWN_BROWSER_S`, `known_browser`, `check_code`, `locked`). 10 wrong sign-in or sign-up codes for one email within 24
hours, from unknown browsers, lock that email for 24 hours for every unknown browser:

- Every verify attempt from an unknown browser gets 429, the right code included.
- Sign-in and sign-up requests from an unknown browser get the same 202 answer as always, but no code is mailed and
  nothing is kept. Emails without an account count and lock the same way (their decoy codes), so the lock reveals
  nothing about whether an account exists.
- **Known browsers are exempt.** A known browser is one that completed a sign-in to the account with its current
  `__Host-sb_pending` binding within the last 90 days. The server records this against the account at that sign-in,
  as `{sha, at}`; it is never a client claim. The binding is HttpOnly, host-only and rotated at each sign-in and
  sign-out. A known browser is neither counted nor locked: it keeps only its own hourly cap of 10 wrong codes, and
  can still ask for a code and use it while the email is locked. Without this exemption the lock would be a
  denial-of-service: anyone who knows an email could keep its owner out for 24 hours with 10 wrong tries.
- A browser whose last sign-in is older than 90 days counts as unknown. So does an entry stored before sign-in times
  were recorded (a bare hash): it becomes known again at the next sign-in.
- The lock is held in the sign-in state file, so it survives a restart or a scale to zero. A state file written before
  this change still loads.
- The signed-in account-deletion code is neither counted nor locked.
- With 6 digits this bounds a stranger to 10 tries a day per email: about 1 in 100,000 a day, about 0.4% a year (was
  about 3.6%). Remaining cost: a new device, or a browser that has not signed in for 90 days, cannot sign in to an
  email that strangers keep locked, until the lock ends.

Tests: `tests/test_lean_web_security_cwe.py` (F3, 12 tests, including: an attacker locks the email from unknown
browsers while the customer's known browser still asks for and uses a code; a known browser over 90 days old is
treated as unknown; a known browser keeps its hourly cap). The existing guessing tests in `test_lean_web_accounts.py`
and `test_lean_web_signin_state.py` were updated, since the lock now trips before the hourly cap of 20.

**F4: Dependabot** (`.github/dependabot.yml`, decision D5). Weekly update PRs:

- Docker in `/deploy`: patch releases and new digests of `python:3.11.x-slim-trixie` only. Minor and major Python
  versions are ignored, because 3.11 is the tested runtime.
- GitHub Actions.
- There was no Dependabot config before. pip and npm are left for a later decision (PRODUCTION-READINESS row 65).

## Owner decisions (decided 10 Nov 2026)

- **D1. Admin on Azure: token and lockout for launch.** On Container Apps the ingress is public. Caddy is not in front,
  and Container Apps IP restrictions apply to the whole app, not to a path (`infra/modules/apps.bicep:133-138`). So
  `/api/admin/*` is reachable from the internet, guarded by the token (32 or more characters, enforced) and the lockout
  (5 tries, then 15 minutes, per address). A 32-character random token cannot be guessed. Decided: this stays for
  launch. A second layer (an internal-only admin app, or Front Door with a path rule) can come later.
- **D2. The job link stays a bearer capability.** Whoever holds `/api/jobs/<id>` or the invoice link from the email can
  see the status and tracklist, and stream the mix until it is deleted (24 hours from the email). Withdraw and pay need
  the account. Decided: "serve the invoice from its own token" stays on the readiness list (PRODUCTION-READINESS rows
  44 and 48).
- **D3. Code guessing: 6 digits with a daily lock for unknown browsers.** Browsers that signed in within 90 days are
  exempt, so the lock cannot keep a customer out. Implemented as F3 above.
- **D4. App Review window.** When a store review opens, set `DJAI_REVIEW_EMAIL` to a dedicated address (never a
  customer's), choose the code, and set `DJAI_REVIEW_UNTIL` to the end of the review (30 days at most). Unset all three
  afterwards.
- **D5. Third-party decoders (CWE-120): Dependabot.** Weekly Docker and Actions update PRs, implemented as F4 above.
  Each one merges only with green CI.
