# Production readiness audit against the owner's checklist

> **28 Dec 2026:** the other separators were removed; only our splitter runs (`lean/splitter.py`). Rows below that name MVSEP, `web/mvsep.py`, `MVSEP_*` or `DJAI_STEMS_BACKEND` describe code that is gone (last commit with it: `cdbf8e9b`).

Written 9 November 2026 against `main` at `25d8b54d` (PR #221 merged). Read-only audit: the only file changed is this one. Nothing is deployed yet, so "production" below means the planned shape: one VPS, Docker, Caddy, Cloudflare in front of the static site, JSON files on one volume, one worker.

**In progress, not audited here:** accounts with email one-time code (`claude/accounts-signup-20261109`) and the deletion-proof log (`claude/deletion-proof-20261109`). Rows they will change are marked **†**. They are counted as MISSING or PARTIAL because `main` has none of it today.

## How to read this

- **status:** HAVE, PARTIAL, MISSING, NOT NEEDED (now), NOT APPLICABLE.
- **evidence:** file and line on `main`, a workflow, or the probe that was run. `web/` means `src/djai/lean/web/`.
- **launch need:** BLOCKER (do not open to the public before it), BEFORE PAID LAUNCH, LATER, NO.
- Findings that say **reproduced** were run against the real FastAPI app with the real `ffprobe` (scratch scripts, not committed). Everything else was read in code, not run.

## What was tested

| Probe | Result |
| --- | --- |
| 21 hostile upload names (`../../evil.mp3`, `..\..\`, `/etc/passwd.mp3`, `C:\Windows\x.mp3`, `a;touch pwned;.mp3`, `$(touch pwned).mp3`, backticks, `&`, `\|`, `-i.mp3`, `--help.mp3`, `con.mp3`, newline, NUL, RTL override, `<img onerror>`, 400 characters, double extension) through `POST /api/jobs` | Every name was reduced to a safe base name inside `jobs/<id>/uploads/` (`web/util.py:27`). Nothing written outside `jobs/`, no marker file created. `x.mp3.exe` got 415. |
| 20,000 random names through `sanitize_filename` (NFKC, controls, separators, shell characters) | 0 outputs with a separator, `:*?"<>\|;$` or backtick, leading dot or `..`. A leading `-` is kept (`-i.mp3`); harmless today because every subprocess gets an absolute path, but see Command Injection. |
| Real `ffprobe` through `LeanEngine.probe` on names containing `;`, `$()`, `&`, `'`, `%PATH%`, leading `-` | All probed normally, no shell, no injected command (argv lists everywhere, `grep shell=True` finds none). |
| Zip uploads: `../`, `..\`, absolute, drive letter, symlink member, nested zip, text renamed `.mp3`, video renamed `.m4a`, 50 MB of zeros deflated to kilobytes, 2001 entries, HLS playlist behind an ID3 header, garbage | All refused with 400, 413 or 415 before extraction or after the probe (`web/zipsafe.py`, `web/routes/orders.py:74-116`). A 2-song zip was accepted. |
| `ffprobe` 9.0.1 on a playlist file named `.mp3` pointing at `file:///C:/Windows/win.ini` | "Invalid data": current FFmpeg will not open a local playlist by extension. The format-name check in `web/engine.py:28` is a second guard. |
| Route probes: `%2e%2e%2f`, `..%5c`, 32 zeros, a real id with the last digit changed, uppercase id, `%00`, `/static/../app.py`, `/terms?lang=../../etc/passwd` | 404 or the normal page. The job id must match `[0-9a-f]{32}` before any path is built (`web/jobs.py:85,298`). |
| IDOR: two jobs, ask for job B's status, invoice, invoice page, mix with only job A's id; `/api/me/mixes` with a forged `X-Dev-User`; admin routes with no token set | No cross-reading. Public JSON holds no name, email, IP hash, token hash or file hash (`web/views.py:43`, `web/jobs.py:359-380`, `web/routes/mixes.py:29`). `/api/me/mixes` is 401 and admin is 404 until a token is set. |
| Mass assignment: 17 extra form fields (`status=done`, `total_amount=0.01`, `order=…paid`, `expires_at`, `legal_hold`, `id`, `delivery`…) on `POST /api/jobs`; extra keys on the three JSON bodies | All ignored. Job stayed `queued`, payment `unpaid`, price AED 99.00, id server-made. Forms are an explicit parameter list (`web/routes/orders.py:310-317`); JSON bodies are Pydantic models that drop unknown keys. |
| Price tampering: `nan`, `inf`, `-1`, `0`, `1e309`, `0x10`, `4.01`, negative `uploaded`, huge `song_minutes` | 400 or harmless. Price comes only from the server (`web/pricing.py`). |
| XSS: `<script>` in a takedown notice, in the customer name (admin invoice page), `<img onerror>` as a song name | Notice page escapes (`web/routes/public.py:89-90`); invoice page escapes every field (`web/invoices.py:195`); the order page writes server text with `textContent` only (no `innerHTML` in `web/static/index.html`). Stored titles keep `<`, `>` as text; every sink escapes. |
| Security headers on `/`, `/api/config`, job status, invoice page | **None** except on the three legal pages (`web/compliance.py:37`). |
| CORS from an allowed origin, a foreign origin, `null` | Allowed origin answered without credentials; foreign and `null` got 400. |
| 300 wrong admin tokens in a row | 300 × 403 in 2.5 s. No lockout, no 429. |
| IP handling: forged `X-Forwarded-For`, forged `CF-Connecting-IP` from a non-Cloudflare peer, real Cloudflare peer | Forgeries ignored; the real address is used only from Cloudflare's published ranges (`web/guards.py:34-61`). |
| 20 / 5 / 1 MB `title` in `POST /api/parse` | **Reproduced.** 20 MB: 14.0 s of CPU, 221 MB peak heap (11× the body). No size cap on this route. |
| `parse_request` with 180 × "start with " plus 200 titles | 1.0 to 1.3 s of CPU per request, unauthenticated, not rate limited. |
| `RateLimit` with 10 addresses × 20 orders | **Reproduced.** 200 accepted, then the 11th address is refused for 24 h (overall cap). |
| Real `GET /api/jobs/{id}/mix.mp3` | **Reproduced.** Response has `ETag`, `Last-Modified`, **no `Cache-Control`**. Range requests work (206); malformed ranges are 400 or harmless. |
| `pip-audit` on `constraints-lean.txt` (89 pins); `npm audit` on `site-v3` | Pip: 5 advisories, all `setuptools 78.1.0` (build tool). npm: 0. GitHub's Dependabot shows 4 open alerts, all `torch` pins in `pyproject.toml` extras (`torch==2.8.0`), not in the image's `torch==2.15.0`. |
| Web test suite on this commit (7 files) | 224 passed, 1 skipped (needs ffmpeg), 97 s. 2,126 tests collected in all. |

## Real findings

None of these are remote code execution, injection, path traversal or cross-customer reading. Those were attacked and held. What was found:

1. **Unauthenticated CPU and memory exhaustion on the JSON routes** (reproduced). The body gate in `web/guards.py:63-79` only covers `POST /api/jobs`. `POST /api/parse` and `/api/quote` read the whole body into Pydantic with no limit, and `ParseIn.titles` items have no length cap (`web/routes/public.py:22-31,129`). A 20 MB title costs 14 s of CPU and 221 MB; the Caddy example in `deploy/README.md` allows 8,100 MB on every path. The render worker is a thread in the same process, so this stalls a running mix and an OOM kill ends it. **BLOCKER.**
2. **Admin token can be guessed at full speed and nothing requires it to be strong** (reproduced). 120 tries a second, no lockout; `refuse_unready_production` (`web/app.py:62-74`) does not even require a token. Admin shows names, emails, takedown and strikes. Fix is configuration plus one check.
3. **Mix response is cacheable** (reproduced). `web/routes/mixes.py:68-76` sets no `Cache-Control`. Cloudflare caches `.mp3` by extension if the engine host is ever proxied. A cached copy outlives the 24 h deletion that the Terms promise (`docs/legal/CODE-CHANGES.md` D8 already names it; open on `main`).
4. **No security headers on the order page, API or invoice** (reproduced). Clickjacking of "Create mix" is possible; no CSP, no HSTS, no nosniff outside the legal pages.
5. **One global daily cap can lock everyone out** (reproduced). `compliance.RateLimit` has `overall=200` per 24 h across all clients and counts every accepted request; refused ones return before they are counted (`web/compliance.py:278-292`, used at `web/guards.py:76`), so 200 accepted requests from any mix of addresses fill it for 24 h. Ten addresses lock out all orders for a day. It resets on restart.
6. **The queue holds 10 and nothing gates who fills it.** `DJAI_MAX_QUEUE=10` (`web/settings.py:32`; 503 beyond it, seen in the probe), 20 orders an hour per address, no payment, no verified email. One address can occupy the whole queue with 10 valid orders of two tiny songs; each is hours of CPU on a single box. Accounts (†) and pay-before-process close this.
7. **Two restarts void an order.** `MAX_ATTEMPTS = 2` (`web/jobs.py:87`): a job resumes once, a second interruption fails it with a void invoice. An 8 hour mix takes 17 to 27 hours (`docs/GPU-TEST.md`), so two deploys in that window lose it.
8. **`DJAI_DEV_AUTH=1` is not refused in production** (`web/auth.py:21-25`, `web/app.py:62-74`). It trusts a typed header and would let anyone list anyone's mixes. Replaced by the accounts work (†), but the guard should land first.
9. **`DJAI_TRUST_PROXY` is not required in production.** Behind Caddy without it every visitor is the Docker gateway address: one shared rate-limit bucket and every order fails the country check. It fails closed (loud), so it would be found on the first test order.

## Verdict counts

103 items: 21 HAVE, 42 PARTIAL, 17 MISSING, 12 NOT NEEDED (now), 11 NOT APPLICABLE. Details in the tally before the ranked list.

---

## 1. Traffic, hosting, delivery

| # | Item | status | evidence | launch need |
| --- | --- | --- | --- | --- |
| 1 | Load Balancing | NOT NEEDED (now) | One worker by design: `--workers 1` (`deploy/Dockerfile:70`), `worker.lock` (`web/jobs.py:175-191`), in-process queue (`web/jobs.py:162`). | NO: one box renders one mix at a time; a balancer adds nothing until there are several render hosts. |
| 2 | Reverse Proxies | PARTIAL | Caddy sample only, inside a README (`deploy/README.md` "Deploy on a small VPS"). No `Caddyfile` in the repo. The sample has no headers, a single 8,100 MB body cap on every path, no admin path restriction. App trusts the proxy only with `DJAI_TRUST_PROXY=1` (`web/guards.py:34-40`). | BLOCKER: commit a tested `deploy/Caddyfile` with per-path body limits, headers, admin allow-list. |
| 3 | API Gateways | NOT NEEDED (now) | One FastAPI app behind Caddy; Cloudflare covers the static site. | NO: Caddy rules do the job at this size. |
| 4 | CDNs | PARTIAL | Static site on Cloudflare Pages (`.github/workflows/site-preview.yml`, `site-v3/src/_headers:1-4` immutable caching for fonts and `/js/*`). Engine host is meant to be DNS-only because Cloudflare limits a request body to 100 MB (`deploy/README.md`). Mix response has no `Cache-Control` (reproduced); `/download/{token}` has `no-store` (`web/routes/mixes.py:79-90`). `/js/create.js`, `mixes.js`, `forms.js` are unhashed but cached as immutable for a year (`site-v3/build.mjs:16`): returning visitors can run stale code after a deploy. | BLOCKER for the mix header (one line). BEFORE PAID LAUNCH for the stale-JS cache rule. |
| 5 | HTTPS/TLS | PARTIAL | Caddy gives automatic certificates (README sample). SMTP is refused unless STARTTLS or implicit TLS (`web/mail.py:173-195`). Emailed links use `DJAI_PUBLIC_URL`, never the request host (`web/mail.py:10`). No HSTS anywhere (`grep Strict-Transport` is empty). Nothing is live to test. | BEFORE PAID LAUNCH: HSTS in the Caddyfile and on the Cloudflare zone; check `DJAI_PUBLIC_URL` starts with `https://` at start. |
| 6 | Encryption in Transit | PARTIAL | Browser to Caddy: TLS (planned). Caddy to app: loopback only (`-p 127.0.0.1:8000:8000`, `deploy/README.md`). App to SMTP: enforced TLS. App to MVSEP: https only, host allow-list, off by default (`web/mvsep.py:148-155`). Model downloads over https. | BEFORE PAID LAUNCH: confirmed by the live check in row 5. |
| 7 | Horizontal vs Vertical Scaling | NOT NEEDED (now) | Vertical by design: JSON on a local volume, one process owns the data folder, queue and rate limits in memory (`web/jobs.py:175`, `web/compliance.py:269`). GPU option in the Dockerfile header. | NO: scale the one box (CPU or GPU); multiple servers need a real queue and storage first. |
| 8 | Stateless Services | MISSING | State is in memory (queue, `_jobs`, rate limits, `_mail_busy`) and on one disk. Restart rebuilds jobs from `job.json` (`web/jobs.py:259-293`) but forgets rate limits. | NO: by design for one box. LATER if a second server is ever wanted. |
| 9 | Read Replicas | NOT APPLICABLE | No database. | NO |
| 10 | Connection Pooling | NOT APPLICABLE | No database. The MVSEP client keeps one `requests.Session` (off by default). | NO |
| 11 | Docker | PARTIAL | `deploy/Dockerfile`: pinned base `python:3.11-slim` (not by digest, line 14), pinned installs through `PIP_CONSTRAINT` (33), non-root `USER djai` (59), `tini` (38,69), `HEALTHCHECK` (63), one worker (70), `DJAI_PRODUCTION=1` set (not a secret). No `.dockerignore`, no `TMPDIR` on the volume (D6), no `--log-opt max-size` in the run command. **The image has never been built or run on Linux** (`HANDOVER.md` section 3) and CI has no docker job. | BLOCKER: build it in CI and smoke-test `/health` and one fake order. |
| 12 | Infrastructure as Code | MISSING | Server setup is a numbered README list (`deploy/README.md`). No Caddyfile, compose file, systemd unit, firewall or Terraform. Cloudflare Pages deploy is scripted (`site-preview.yml`). | BEFORE PAID LAUNCH: a `compose.yaml` plus `Caddyfile` plus a 10-line firewall script is enough; no Terraform. |
| 13 | Staging Environments | PARTIAL | Site: `sonobolt-preview.pages.dev` (public to anyone with the link, noindex). Engine: none; `DJAI_MAIL_DRYRUN` and fake engines exist for tests. | LATER: run the same compose file locally or on a small second VPS before each release. |
| 14 | Feature Flags | PARTIAL | Env switches: `MVSEP_ENABLED`, `DJAI_STEMS_BACKEND`, `DJAI_ANALYTICS`, `DJAI_QUALITY_CHECK`, `DJAI_HOLD_REJECTED` (`web/settings.py`); `CLEAN_AVAILABLE` constant (`web/pricing.py`). No runtime flag service. | NO: env vars are enough for one server. |
| 15 | Health Checks | HAVE | `GET /health`, `/api/health`: worker alive, queue, `disk_ok`, `mail_ok`; 503 when the worker is dead (`web/routes/public.py:111-118`); Docker `HEALTHCHECK` (`deploy/Dockerfile:63`). Stall guard exits the process for the supervisor (`web/jobs.py:213-218`). Docker does not restart an unhealthy container by itself; only a crash does. | BEFORE PAID LAUNCH: pair with an external check (row 59) so "unhealthy" reaches a person. |
| 16 | Graceful Shutdown | PARTIAL | Lifespan calls `manager.stop()` (`web/app.py:83-88`); worker joins 5 s then dies as a daemon thread (`web/jobs.py:247-257`). By design a running job is resumed at the next start, skipping finished songs (`web/jobs.py:259-293`, tests in `test_lean_web_e2e.py`). Limits: a second interruption fails the job (`MAX_ATTEMPTS = 2`); `docker stop` gives 10 s by default; killed native code takes the API down with it (`deploy/README.md` "Ceiling"). | BEFORE PAID LAUNCH: deploy only when the queue is empty, or raise the attempt cap for long jobs. |
| 17 | Cost Monitoring | MISSING | No billing alarm, no per-job cost record. Paid services are off (MVSEP off by default, `MVSEP_MAX_USD_PER_SONG` guard `web/mvsep.py:69`); RunPod only by manual workflow with an explicit input (`.github/workflows/gpu-test.yml`). | BEFORE PAID LAUNCH: a hosting-provider budget alert and a monthly look; one VPS is a fixed cost. |
| 18 | Disaster Recovery | MISSING | No runbook, no restore test. Audio is deliberately never backed up (Terms 9.4). Record files (invoices kept 7 years, attestations 6 years) have no copy (`docs/legal/CODE-CHANGES.md` R1 "recommended"). | BEFORE PAID LAUNCH: two-page runbook (rebuild box from compose, restore records, re-point DNS) and one restore drill. |
| 19 | Backups | MISSING | No backup anywhere in `deploy/`. Invoices (Commercial Transactions law, 5 years; the code keeps 7) and rights evidence live on one disk. The legal text wants audio excluded from backups, so records only. | BEFORE PAID LAUNCH: nightly encrypted copy of `invoices/`, `jobs/*/job.json`, `attestation.json`, `*.jsonl` off the server; exclude `uploads/`, `songs/`, `work/`, `out/`. |

## 2. Data

| # | Item | status | evidence | launch need |
| --- | --- | --- | --- | --- |
| 20 | Database Indexing | NOT APPLICABLE | JSON files. Lookups: job by id is a dict; job by download token and jobs by email are linear scans under a lock (`web/jobs.py:395-411`). | LATER: fine for thousands of jobs; add a token index when `/download` latency shows it. |
| 21 | Database Migrations | NOT APPLICABLE | No database. Files carry no schema version; `job.json` readers use `.get` and `setdefault` defaults (`web/invoices.py` "issued before DJAI-067"). | BEFORE PAID LAUNCH if accounts (†) add a store: a `schema_version` key in each file kind. |
| 22 | Database Normalization | NOT APPLICABLE | One JSON per job; the invoice repeats the customer by design (`web/invoices.py:90-125`). | NO |
| 23 | Soft Deletes | NOT NEEDED (now) | Deletion is real and wanted: songs at ready, mix 24 h after the email (`web/retention.py:126-248`). Strikes and blocks are append-only with later "removes" lines (`web/compliance.py:298-339`); legal hold flag stops timers. | NO |
| 24 | SQL Injection | NOT APPLICABLE | No SQL anywhere (`grep -ri "sqlite\|psycopg\|execute("` finds none in `src/djai/lean/web`). | NO (re-check when accounts store users) |
| 25 | Caching | PARTIAL | Analysis is cached per sha256 in the engine (`cache/`) but each job is isolated by design (`web/jobs.py` docstring; `test_lean_web_isolation.py`). Page: `no-cache`; downloads: `no-store`. Mix response lacks `Cache-Control` (finding 3). | BLOCKER (mix header, see row 4). |
| 26 | Cache Invalidation | PARTIAL | The only cache that matters is the CDN/browser copy of a deleted mix; nothing purges or forbids it today. Site caches are filename-hashed except three scripts (row 4). | BLOCKER with row 4. |
| 27 | Encryption at Rest | MISSING | Nothing encrypts the volume or the JSON; `job.json` and `attestation.json` hold name and email for 6 years. Host disk encryption is not configured or documented; D7 (swap, core dumps) open. | BEFORE PAID LAUNCH: encrypted volume or provider encryption, swap off, `ulimit -c 0`; encrypted off-site backups (row 19). |
| 28 | Hashing vs Encryption | HAVE | IPs stored as HMAC-SHA256 with a random secret (`web/retention.py:287-307`); strike emails keyed hash (`web/compliance.py:302`); download token is 256 random bits, only its SHA-256 is stored, compared in constant time (`web/mail.py:239,60`, `web/jobs.py:395-403`); admin token `hmac.compare_digest` (`web/routes/admin.py:38-44`). No passwords exist yet (†). | NO |
| 29 | Data Privacy | PARTIAL | Strong: no access log (`--no-access-log`), token path redacted anyway (`web/guards.py:18-31`), logs carry ids and counts only (`web/util.py:21-28`, test checks), songs deleted at ready, analytics off (`DJAI_ANALYTICS`), consent banner and EU-region PostHog optional on the site (`site-v3/src/consent.js`), PDPL record (`docs/legal/PDPL-RECORD.md`). Gaps: no lawyer has read the legal text (HANDOVER); four provider placeholders block production start by design (`web/app.py:62-74`); deletion proof is in the parallel PR (†); backups and disk encryption (rows 19, 27). | BEFORE PAID LAUNCH: lawyer review and the placeholders filled. |
| 30 | Audit Logs | PARTIAL | Append-only JSONL for notices, strikes, blocks (`web/compliance.py:138-185`), signed attestation per order (`web/retention.py:281`), invoice history array. Admin actions (hold, review, resend) leave a note on the record but no who/when/from-where log. Deletion log: † (`claude/deletion-proof-20261109`). | BEFORE PAID LAUNCH: depends on the deletion-proof PR. |
| 31 | Time Zones | HAVE | Stored as epoch seconds; ISO text always `Z` (`web/invoices.py:66`, `web/compliance.py:317`); invoice dates print "UTC" (`web/invoices.py:238`); the email states the expiry in a fixed UTC+4 (`web/mail.py:34`, UAE has no DST); the order page formats in the visitor's own zone (`web/static/index.html:451`). Only the admin job log uses server-local `time.strftime` (`web/jobs.py:340-348`); containers run UTC. Site: expiry shown in the browser's zone without a label (`site-v3/src/app/create.js`). | LATER: add a zone label on the page. |
| 32 | Character Encoding | HAVE | UTF-8 everywhere: `ensure_ascii=False` JSON (`web/util.py:93`), `read_text(encoding="utf-8")`, `<meta charset="utf-8">` on every page; names NFKC-normalised (`web/util.py:27`, `web/compliance.py:59`); Arabic names, RTL override and NUL tested above. Zip names handle CP437 vs UTF-8 (`web/zipsafe.py:60-68`). | NO |

## 3. Identity and access

`web/auth.py` is a stub that fails closed. Customers have no login: the 122-bit random job id is the only capability (status, invoice, mix, withdraw), and the emailed `/download/{token}` is a second, independent secret for the mix. Accounts are being built in parallel (†).

| # | Item | status | evidence | launch need |
| --- | --- | --- | --- | --- |
| 33 | Authentication | MISSING † | Customer: none by design today (`web/auth.py:1-25`). Admin: one shared header token (`web/routes/admin.py:38`). | BLOCKER: the accounts PR (†); with it, an order needs a verified email (finding 6). |
| 34 | Authorization | PARTIAL | Job routes check only that the id exists and is well-formed (`web/context.py:28-36`); admin routes check the token on every handler (`web/routes/admin.py`, tests `test_admin_routes_need_the_token`). No per-user ownership yet (†). | BEFORE PAID LAUNCH: ownership checks arrive with accounts. |
| 35 | Session Management | MISSING † | No cookies or sessions on `main`. | BEFORE PAID LAUNCH (with accounts) |
| 36 | Two-Factor Authentication | MISSING † | Email one-time code is the plan; none on `main`. | LATER: email code is enough at launch; add TOTP or passkeys for admin later. |
| 37 | Password Reset Flows | NOT APPLICABLE | No passwords planned (email code, Apple, Google). | NO |
| 38 | Magic Links | PARTIAL | The emailed download link is a magic link: 256-bit token, hash stored, cancelled with the mix (`web/mail.py:239`; token cancellation is D3, †). | NO |
| 39 | Passkeys | MISSING | None. | LATER |
| 40 | SSO | MISSING † | Apple and Google sign-in are described in `web/auth.py:3-9` as to-do. Redirect URIs and `state`/nonce checks must be exact when built. | BEFORE PAID LAUNCH only if the accounts PR ships it. |
| 41 | RBAC | NOT NEEDED (now) | Two roles: customer (holds an id) and owner (admin token). | NO |
| 42 | Row-Level Security | NOT APPLICABLE | No database; isolation is per folder `jobs/<id>/` and tested (`test_lean_web_isolation.py:75,93`). | NO |
| 43 | API Keys | NOT APPLICABLE | No public API. Third-party keys (`MVSEP_API_KEY`, SMTP) are server-side, never logged (`web/mvsep.py:61-69`, `web/mail.py:14-15`). | NO |
| 44 | Token Expiration and Refresh | PARTIAL | Download token dies with the mix (24 h from the email; 410 after, `web/routes/mixes.py:79-90`). The job id has no expiry for status/invoice (invoice kept 7 years by design) and works for the mix too until deletion. Admin token never expires. Refresh tokens: accounts (†). | BEFORE PAID LAUNCH: decide whether the invoice link should stop exposing the mix (it contains the job id, `web/mail.py:203-217`); rotate the admin token on a schedule. |
| 45 | Cookie Flags | NOT APPLICABLE † | No cookies yet. The API already allows no credentials in CORS (`web/app.py:99-102`). | BEFORE PAID LAUNCH: `HttpOnly; Secure; SameSite=Lax` plus a CSRF token when sessions land. |
| 46 | Account Lockout | MISSING † | No accounts. | BEFORE PAID LAUNCH (code-attempt limit with accounts) |
| 47 | Brute Force Protection | PARTIAL | Orders: 20 per hour per real client (`web/guards.py:76`, test `test_orders_are_rate_limited_per_address`). Job ids are 122 random bits, so guessing is infeasible. Admin token and `/download/{token}`: unthrottled (reproduced: 300 guesses in 2.5 s). | BEFORE PAID LAUNCH: ≥32-character admin token enforced at start, plus a Caddy allow-list for `/api/admin/*`. |
| 48 | IDOR | HAVE | Reproduced above: no cross-job read; ids from `uuid4().hex` (`web/jobs.py:295`) and validated before use (`web/jobs.py:298`). Design note: the id is a bearer. Whoever has the invoice URL (it is in the email) can stream the mix and withdraw the order for its 24 h. | LATER: serve the invoice from a second token, or accept it. |
| 49 | Mass Assignment | HAVE | Reproduced above; no request object is merged into a stored record. | NO |
| 50 | Principle of Least Privilege | PARTIAL | Container runs as UID 1000, not root (`deploy/Dockerfile:59`); port bound to loopback; admin routes 404 when no token; the app can only write `DJAI_DATA`. Gaps: container has default capabilities and a writable root filesystem; the SMTP password and admin token are passed as `-e` flags (visible in `docker inspect` and shell history). | BEFORE PAID LAUNCH: `--env-file` mode 600, `--cap-drop ALL --read-only --tmpfs /tmp --security-opt no-new-privileges`. |

## 4. Input and application security

| # | Item | status | evidence | launch need |
| --- | --- | --- | --- | --- |
| 51 | Input Validation | PARTIAL | Orders: every field checked before a byte is stored (`web/routes/orders.py:208-224`); length, preset, ticks and statement hash (`:129-173`); extension, magic bytes, size (`:227-252`); zip rules (`web/zipsafe.py`); text cleaned (`web/compliance.py:59`). JSON routes: no size or length caps (finding 1). Email regex accepts a comma in the local part (`web/compliance.py:32`); harmless, the mail goes to the customer's own typed address. | BLOCKER for the JSON routes. |
| 52 | Data Validation on the Server | HAVE | The browser is never trusted: price from the server, country from Cloudflare/GeoIP not the client (`web/geo.py:47-57`), ticks plus the SHA-256 of the exact wording shown (`web/routes/orders.py:171`), upload re-sniffed and ffprobed. | NO |
| 53 | File Upload Security | HAVE | Size caps per file, total and from `Content-Length` before the body is read (`web/guards.py:63-79`), disk guard (507), extension allow-list, magic bytes (`web/util.py:59-71`), ffprobe format check (`web/engine.py:22-35`), random server-side names (`jobs/<id>/uploads/<sanitised>`), numeric ids for engine files, zip-slip/bomb/symlink/nested/encrypted refused (`web/zipsafe.py`), copyright blocklist by SHA-256 (451, `web/routes/orders.py:331`). Open: ffmpeg decode has no `-protocol_whitelist` and no timeout (rows 63, 79); direct uploads are probed in the worker, not at upload (zips are probed at upload). | LATER: add `-protocol_whitelist file,pipe` to every ffmpeg/ffprobe call. |
| 54 | Path Traversal | HAVE | Reproduced above: 21 names, 14 zip cases, 14 URL forms. Defence in depth: `dest.resolve().parent != up.resolve()` (`web/routes/orders.py:104,233`), job id regex, no static file mount (only `index.html` is served from a fixed path, `web/routes/public.py:66-68`), `lang` only equals `ar`. | NO |
| 55 | Command Injection | HAVE | All 14 subprocess call sites use argv lists, none uses `shell=True`, `os.system` or `eval` (grep over `src/`). Uploaded names never reach a command: engine files are `songs/NN.ext`; the probe gets an absolute path; leading `-` names stay absolute. Reproduced with hostile names against real `ffprobe`. | LATER: refuse a stored name that starts with `-` as a belt-and-braces step. |
| 56 | XSS | HAVE | See "What was tested". Order page: `textContent` and an `el()` helper only. Legal pages: escape then mark up, CSP `default-src 'none'` (`web/compliance.py:37`). Invoice and email: `html.escape` on every field (`web/invoices.py:195`, `web/mail.py:90`). Site: `esc()` where `innerHTML` is used (`site-v3/src/app/create.js`). Open: no CSP on the order page or invoice page (row 58). | BEFORE PAID LAUNCH: CSP (row 58). |
| 57 | CSRF | NOT NEEDED (now) | No cookies, no ambient credentials: foreign sites cannot act as a user. `withdraw` is a bearer-id POST. CORS allows no credentials (`web/app.py:99`). | BEFORE PAID LAUNCH when sessions exist (†). |
| 58 | Content Security Policy | PARTIAL | Legal pages: strict (`web/compliance.py:37`). Order page, invoice, gone page: none. Site: none; it uses inline `<style>`, inline `<script>` and `style=""` (`site-v3/src/chrome.mjs:155,165`, `create/app.js:74-94`), so a CSP needs script hashes and `style-src-attr`. | BEFORE PAID LAUNCH: CSP on engine pages via Caddy; site `_headers` CSP with hashes. |
| 59 | Security Headers | PARTIAL | Site `_headers`: nosniff, Referrer-Policy, X-Frame-Options DENY (`site-v3/src/_headers:5-8`). Engine: only legal pages and `/download` (nosniff, no-referrer, noindex). No HSTS, no Permissions-Policy anywhere. | BLOCKER: part of the Caddyfile (row 2). |
| 60 | Clickjacking | PARTIAL | Legal pages and the site have `frame-ancestors 'none'` or `X-Frame-Options: DENY`. The engine order page and invoice page can be framed (reproduced: no header). | BLOCKER: same Caddyfile header block. |
| 61 | SSRF | HAVE | No user-supplied URL anywhere. Outbound calls are fixed: MVSEP host allow-list, https, redirects off (`web/mvsep.py:148-170`), off by default; the lyrics reference lookup (LRCLIB, fixed host; title, artist and duration only; `DJAI_LYRICS_REF`, default on since 3 Dec 2026, DJAI-339); energy lookups are not on the web path. | NO |
| 62 | Open Redirects | NOT APPLICABLE | The engine issues no redirects (`grep -i redirect` finds only a comment). Site `_redirects` targets are fixed. | BEFORE PAID LAUNCH: re-check when Apple and Google sign-in (†) add `redirect_uri`. |
| 63 | Dependency Vulnerabilities | PARTIAL | `pip-audit` on the 89 pins: only `setuptools 78.1.0` (build-time). `npm audit`: 0. Dependabot lists 4 open alerts on `torch==2.8.0` in `pyproject.toml` extras (the image uses 2.15.0), one high: untrusted-checkpoint RCE. The code loads checkpoints with `weights_only=True` (`stems_local.py:159`, `tagger.py:93`) and a SafeLoader (`stems_local.py:155`). No `dependabot.yml`, no audit step in CI, image not scanned. | BEFORE PAID LAUNCH: bump the extras, add `dependabot.yml` (pip, npm, actions) and a weekly `pip-audit`. |
| 64 | Environment Variables | HAVE | One typed `Settings` read at start (`web/settings.py`), documented table in `deploy/README.md`, fail-fast on missing owner facts or mail (`web/app.py:62-74`), unknown stem backend stops the server (`web/stems.py:84`). Not checked: token strength, https public URL, `DJAI_TRUST_PROXY`, `DJAI_DEV_AUTH` (findings 2, 8, 9). | BEFORE PAID LAUNCH: four more checks in `refuse_unready_production`. |
| 65 | Secrets Management | PARTIAL | No secret in Git (pattern scan: none; `.env`, `*.pem`, `*.key` ignored). GitHub Actions secrets hold Cloudflare, MVSEP, RunPod and old pilot keys (`HANDOVER.md` section 7; five old ones still to delete, DJAI-151). Server secrets will be env flags. IP salt is generated into the data volume (`web/retention.py:287`). | BEFORE PAID LAUNCH: delete the old secrets; use `--env-file` or Docker secrets. |
| 66 | Secret Rotation | MISSING | No procedure for the admin token, SMTP password, `DJAI_IP_SALT` (rotating the salt breaks strike and IP matching by design), Cloudflare token. | LATER: a dated checklist in the runbook. |
| 67 | Rate Limiting | PARTIAL | Orders per client and a global cap (`web/compliance.py:269`, `web/guards.py:76`); notices 10/h/client (`web/routes/public.py:88-93`). None on `/api/parse`, `/api/quote`, `/api/config`, `withdraw`, `/download`, admin. In-memory: resets on restart. The 200/day global cap is itself a lockout lever (finding 5). Cloudflare is not in front of the engine host. | BEFORE PAID LAUNCH: Caddy rate limits on the cheap routes; lift or key the global cap by verified account. |

## 5. Reliability and runtime

| # | Item | status | evidence | launch need |
| --- | --- | --- | --- | --- |
| 68 | HTTP Status Codes | HAVE | 400 invalid, 401 not signed in, 403 country/strike/admin, 404, 409 wrong state, 410 expired, 411 no length, 413, 415, 429, 451 blocked file, 503 queue full / worker dead, 507 disk (`web/routes/orders.py`, `web/guards.py`, `web/routes/mixes.py`). Customer wording only. | NO |
| 69 | Error Handling | HAVE | Failures never raise past the worker (`web/jobs.py:457-465`); engine exceptions become a generic message, details only in `error.txt` and admin (`web/jobs.py:496-517`, `web/views.py:12-17`); every failed order voids its invoice; failed steps retry once unless the input is at fault. | NO |
| 70 | Timeouts | PARTIAL | `ffprobe` 60 s and 30 s (`web/engine.py:24`, `lyrics_ref.py:77`); SMTP 30 s (`web/mail.py:33`); MVSEP `(10, 180/30)` and 1,800 s poll (`web/mvsep.py:114,184`); job stall guard 7,200 s exits the process (`web/jobs.py:213`); a job older than 96 h fails. Not bounded: `ffmpeg` decode and stretch calls (`audio_io.py:29,44`, `stretch.py:39`), uvicorn has no request deadline, Caddy sample sets only upstream timeouts. | LATER: `timeout=` on the ffmpeg calls; the stall guard is the backstop. |
| 71 | Exponential Backoff | HAVE | Email retry 5 min, 15 min, 1 h, 3 h, 6 h, giving up after `DJAI_MAIL_HOLD_HOURS` (`web/mail.py:32,232-285`). Failed deletion retried every cleanup and alerted after 5 (`web/retention.py:155`). | NO |
| 72 | Idempotency | PARTIAL | Safe: invoice create/finalize/void are idempotent (`web/invoices.py:90-175`), delivery state machine, deletion, cleanup, resend. Not safe: `POST /api/jobs` has no idempotency key, so a retry after a dropped response makes a second job and invoice. | BEFORE PAID LAUNCH: client-generated order key, returned job reused (matters once a payment is attached). |
| 73 | Circuit Breakers | NOT NEEDED (now) | The only remote services are SMTP (retry with a cap) and MVSEP (off). | NO |
| 74 | Race Conditions | PARTIAL | One `RLock` guards job state; withdraw vs start checked under the lock (`web/jobs.py:467-470`); invoice sequence under a lock (`web/invoices.py:79-88`); single-writer file lock (`web/jobs.py:175`). Disk guard is check-then-write, so concurrent uploads can overshoot it; bounded by the rate limit and the worker's own check. | NO |
| 75 | Concurrency | HAVE | One worker thread, a cleanup thread, request threads for sync routes. A second process on the same data folder refuses to start. Numba cache per process (`web/jobs.py:193`). | NO |
| 76 | Async/Await | PARTIAL | Order upload is `async` but writes each 1 MB chunk to disk on the event loop (`web/routes/orders.py:236-247`) and runs the invoice and attestation writes inline, so the loop stalls during large uploads (health checks can lag). Zip expansion is correctly moved to a thread (`:260`). | LATER: wrap the chunk write and `_submit` in `run_in_threadpool`. |
| 77 | Memory Leaks | PARTIAL | `gc.collect()` before deletes, per-process numba cache, `_StdoutRouter` removes its sinks (`web/jobs.py:510-513`). All job records stay in memory for the process lifetime (a few KB each). No soak test: a 24 h run with repeated jobs has not been done. Peak RAM of an 8 hour render is unmeasured (render is disk-backed, `mix/buffer.py`; HANDOVER's RAM figure predates it). | BEFORE PAID LAUNCH: one measured 4 hour job with RSS sampled; set the container `--memory` from it. |
| 78 | Message Queues | NOT NEEDED (now) | In-process `queue.Queue` plus `job.json` as the durable record; queued jobs reload at start (`web/jobs.py:259-293`). | NO |
| 79 | Background Jobs | HAVE | Worker thread, cleanup thread every 600 s (retention, mail retries, stall check, stray sweep) (`web/retention.py:250-280`), withdrawal mail on a thread. | NO |
| 80 | Cron Jobs | NOT NEEDED (now) | The cleanup thread is the scheduler; a cron that deletes `jobs/` is explicitly forbidden (`deploy/README.md`). The daily self-audit and the daily anchor mail are in the deletion-proof PR (†). | NO |
| 81 | Webhooks | NOT NEEDED (now) | No payment provider connected; none received or sent. | BEFORE PAID LAUNCH: when Stripe or Tap is wired (`docs/PAYMENTS-PLAN.md`): signature check, idempotent handler keyed by event id, replay and out-of-order tests. |

## 6. Observability

| # | Item | status | evidence | launch need |
| --- | --- | --- | --- | --- |
| 82 | Logging | PARTIAL | Operations log: one JSON line per event on stderr, ids and counts only (`web/util.py:21-28`); no access log; Docker's default `json-file` driver has no rotation (unbounded growth on a small disk). Admin-only per-job log in `job.json`. | BEFORE PAID LAUNCH: `--log-opt max-size=20m --log-opt max-file=5`. |
| 83 | Structured Logging | HAVE | `event()` emits JSON with `time`, `event`, fields (`web/util.py:21`); event names listed in `deploy/README.md`. No request id or correlation id (job id plays that part). | NO |
| 84 | Monitoring | MISSING | No metrics endpoint, no dashboard. `/health` reports worker, queue, disk, mail. | BEFORE PAID LAUNCH: a 5-minute check of `/health` plus disk percent from the host. |
| 85 | Alerting | PARTIAL | An `ALERT:` ERROR log line when deletion keeps failing (`web/retention.py:155`); held mixes wait for a person but nothing tells the person. Nothing pages anyone. | BEFORE PAID LAUNCH: email or phone alert on: health down, a mix in `review`, a mail send failing, disk under 20%. |
| 86 | Distributed Tracing | NOT NEEDED (now) | One process. | NO |
| 87 | Error Tracking | MISSING | Tracebacks go to `error.txt` per job and stderr; no aggregator. | LATER: Sentry (EU region) with `send_default_pii=False` once there is traffic; mind the no-lyrics rule in messages. |
| 88 | Uptime Monitoring | MISSING | None. The preview site has none either. | BEFORE PAID LAUNCH: free external pinger on `/health` and the site, alert to the owner's phone. |
| 89 | Debugging | PARTIAL | `error.txt`, `mix_report.json` with a manifest of versions and settings, `GET /api/admin/jobs/{id}` (log, stages), `docs/ARCHITECTURE.md` "Where to look, by symptom". Customer audio is gone by design, so a failed mix cannot be replayed from the server. | NO |
| 90 | Profiling | PARTIAL | Seconds per step and song are logged (`step` events); GPU and CPU rates measured in `docs/GPU-TEST.md`. No profiler run on the web layer. | NO |
| 91 | Load Testing | MISSING | None. The only end-to-end run is 3 songs on a Windows desktop (`tools/qa/e2e_job.py`, 49 of 49 checks). No 8 hour render, no concurrent-upload test, no Linux/Docker run. | BEFORE PAID LAUNCH: one 4 hour job on the real box, 5 parallel uploads of 1 GB, and a 100-request burst on the cheap routes. |

## 7. Process and delivery

| # | Item | status | evidence | launch need |
| --- | --- | --- | --- | --- |
| 92 | Automated Testing | HAVE | 2,126 tests; 224 web tests pass on this commit; security tests exist for zip-slip, bombs, symlinks, traversal, admin token, rate limit, CORS, escaping, token redaction (`tests/test_lean_web_flow.py:115-221`, `test_lean_web_compliance.py:139-285`). Missing: JSON body size, response headers, ffmpeg-less hosts (one skip). | BEFORE PAID LAUNCH: add tests with the fixes for findings 1, 3, 4. |
| 93 | Unit vs Integration vs E2E Tests | PARTIAL | Unit and API-level with a fake engine in CI; real-engine HTTP run by hand (`tools/qa/e2e_job.py`); golden-sound test (`tests/test_lean_golden.py`). Site: 2 test files (markdown renderer, analytics filter). No browser test of the order page, no Docker test. | BEFORE PAID LAUNCH: one Playwright path (open page, upload two files, see progress) against a fake engine. |
| 94 | CI/CD | PARTIAL | `lean-tests.yml`: Ruff (bugs only) and the lean suite on every PR and `main`, pinned versions, `contents: read`, 40-minute cap. `site-tests.yml`: tests plus two builds plus greps. `site-preview.yml`: deploys `site-v3/` to Pages on `main`. No engine deploy job, no Docker build, no image scan, no dependency audit. Branch protection: `test` required and branch must be up to date; **0 approving reviews required**. | BEFORE PAID LAUNCH: Docker build job (blocker, row 11), audit job, deploy script that waits for an empty queue. |
| 95 | Code Review | PARTIAL | `AGENTS.md`: separate branch and PR, independent review before merge clearance. GitHub does not enforce it (`required_approving_review_count: 0`); solo owner. No CODEOWNERS, no PR template. | LATER |
| 96 | Branching Strategies | HAVE | Short-lived `claude/` and `codex/` branches to `main` by PR; auto-merge and delete-branch-on-merge on; archived work kept as `archive/*` tags (`HANDOVER.md` section 6). | NO |
| 97 | Semantic Versioning | PARTIAL | `__version__ = "0.9.0"` (`src/djai/__init__.py:3`), `pyproject.toml` 0.9.0. No release tags, no changelog; the manifest in each `mix_report.json` records code version. | BEFORE PAID LAUNCH: tag each deploy so a bad release can be rolled back by tag. |
| 98 | API Versioning | NOT NEEDED (now) | The only client is our own page; routes are `/api/...` unversioned. | LATER: before a mobile app (`docs/legal/CODE-CHANGES.md` section 7). |
| 99 | API Documentation | PARTIAL | Hand-written table in `deploy/README.md` and the module docstring (`web/app.py:1-36`); OpenAPI and docs UI are off (`docs_url=None`, `web/app.py:90`). | NO |
| 100 | Technical Debt | PARTIAL | Tracked: `docs/CODE-AUDIT.md`, `docs/ARCHITECTURE.md` "known layering breaks", `ponytail:` markers, stale `deploy/README.md` text (HANDOVER notes 48 h and US$ leftovers), `pyproject.toml` torch pins that disagree with the image. Ruff checks bugs only. | LATER |
| 101 | Performance Budgets | PARTIAL | Engine: seconds-per-minute rates are measured and used to refuse impossible jobs (`web/pipeline.py:81`, `DJAI_STEM_CPU_RATE`). Site: no byte, Lighthouse or Web Vitals budget in CI; the home page loads three.js lazily (`site-v3/build.mjs`, `concepts/journey.js`). | BEFORE PAID LAUNCH: a size budget and one Lighthouse run in `site-tests.yml`. |

## 8. Front end and accessibility (site-v3 and the order page)

`site-v3/` is a static preview: upload, order, sign-in, contact and download are mock (`site-v3/README.md`). There is no `fetch` in its source, so API base URL, CORS and offline states are NOT APPLICABLE until it is wired. The working order page is `web/static/index.html` (served by the engine).

| # | Item | status | evidence | launch need |
| --- | --- | --- | --- | --- |
| 102 | Accessibility | PARTIAL | Site: `lang`/`dir` set per page, hreflang alternates (`site-v3/src/chrome.mjs:141,152`), skip link, `:focus-visible`, keyboard handling on the file chooser, native `<dialog>`, `prefers-reduced-motion` (`site.css:207`). Arabic exists only for the legal pages. Order page: labels, radiogroups, `role="alert"`, 4 `aria-*` uses, English/Arabic toggle with RTL (`web/static/index.html:2,204-277`). No axe or Lighthouse run; contrast unmeasured; some touch targets are 36 px. | BEFORE PAID LAUNCH: axe run on both, Arabic for the order flow. |
| 103 | Mobile Responsiveness | PARTIAL | Viewport with `viewport-fit=cover` on both; media queries at 900 px and 560 px. Phone speed unverified (README); the single 8 GB `XMLHttpRequest` upload cannot resume (`web/static/index.html:653`), which matters on a phone connection. | BEFORE PAID LAUNCH: test a real 500 MB upload from a phone on UAE mobile data. LATER: resumable or chunked upload. |

---

## Tally

103 items audited (every item of the owner's list, one row each).

| status | count |
| --- | --- |
| HAVE | 21 |
| PARTIAL | 42 |
| MISSING | 17 |
| NOT NEEDED (now) | 12 |
| NOT APPLICABLE | 11 |

| launch need (first need named in each row) | count |
| --- | --- |
| BLOCKER | 9 rows (6 separate fixes below) |
| BEFORE PAID LAUNCH | 43 |
| LATER | 15 |
| NO | 36 |

Six rows carry **†**: their gap is the subject of the accounts or deletion-proof PRs. Security that was attacked and held: path traversal, zip-slip and zip bombs, command injection, IDOR between jobs, mass assignment, XSS, SSRF, CSRF (no cookies), SQL injection (no SQL). The weak spots are operational (headers, proxy, limits, monitoring, backups, a Docker image nobody has built) plus the unbounded JSON routes.

## Ranked list

### BLOCKERS (do not open to the public before these)

1. **Cap the JSON routes** (finding 1, reproduced). Smallest fix: in `limit_body` (`web/guards.py:63`) answer 413 to any `POST` other than `/api/jobs` and `/copyright` whose `Content-Length` is missing or over 64 KB; give `ParseIn.text` and each `titles` item a `max_length` (`web/routes/public.py:22`); in the Caddyfile put `request_body max_size 8100MB` inside a matcher for `POST /api/jobs` only and 1 MB everywhere else. Test: a 2 MB `/api/parse` body gets 413.
2. **Commit a tested `deploy/Caddyfile`** (rows 2, 59, 60, 47). Smallest fix: the README sample plus `header` (HSTS, `X-Content-Type-Options`, `Referrer-Policy: no-referrer`, `Content-Security-Policy: default-src 'self'; frame-ancestors 'none'`), the per-path body limits above, `@admin path /api/admin/*` allowed only from the owner's address, no `log` directive, `DJAI_TRUST_PROXY=1` in the run command. Put the same headers on `/`, invoice and gone pages (or add one middleware).
3. **Build and run the Docker image once, in CI** (row 11). Smallest fix: a `docker build -f deploy/Dockerfile .` job in `lean-tests.yml`, then `docker run` with `DJAI_PRODUCTION=0` and `curl /health`. The image has never been built on Linux.
4. **`Cache-Control: private, no-store` on the mix response** (rows 4, 25, 26; finding 3, reproduced). One line in `job_mix` (`web/routes/mixes.py:68`) and a Cloudflare cache-bypass rule if the engine host is ever proxied. The deletion-proof branch may already carry it (its item D8); check after that merge.
5. **A gate in front of CPU hours** (row 33; findings 6, 8). Anonymous orders can fill the 10-slot queue from one address. Smallest fix: ship the accounts PR (verified email before an order is accepted) and refuse `DJAI_DEV_AUTH=1` when `DJAI_PRODUCTION=1` (`web/app.py:62`); until payment exists, keep the URL invite-only (an `X-Invite` token checked in the upload gate).
6. **Production start must check its own safety** (findings 2, 9; rows 47, 64). Smallest fix: extend `refuse_unready_production` to demand `DJAI_ADMIN_TOKEN` of 32 characters or more, `DJAI_TRUST_PROXY=1`, and a `DJAI_PUBLIC_URL` starting with `https://`.

### BEFORE PAID LAUNCH

1. **Payment and its webhook** (rows 72, 81; `docs/PAYMENTS-PLAN.md`): provider chosen, signature verified, handler idempotent on event id, replay and out-of-order tests, and an idempotency key on `POST /api/jobs` so a retried upload does not make a second order.
2. **Backups and a recovery drill** (rows 18, 19, 27): nightly encrypted off-site copy of `invoices/`, `job.json`, `attestation.json`, `*.jsonl` (never audio); disk encryption; swap off; one restore test; a two-page runbook.
3. **See and be told** (rows 15, 82, 84, 85, 88): external pinger on `/health` and the site; alert on a dead worker, a mix in `review`, a failed email, disk under 20%; Docker log rotation (`max-size`, `max-file`).
4. **Measure an 8 hour order before selling one** (rows 16, 77, 91): peak RAM and disk (the code budgets about 155 GB for 8 hours on a 160 GB box, `web/jobs.py:88-90`), wall time, and a restart in the middle. Set `DJAI_MAX_MINUTES` to what was measured and make the Terms say the same. Decide the restart rule for long jobs: today a second interruption voids the order (`MAX_ATTEMPTS = 2`); deploy only when the queue is empty.
5. **Limits that do not lock customers out** (finding 5; row 67): rate limits on `/api/parse`, `/api/quote`, `/download` and admin in Caddy; replace the 200-a-day global cap with one keyed by verified account.
6. **Dependencies and secrets** (rows 50, 63, 65): `dependabot.yml` for pip, npm and actions; weekly `pip-audit`; bump the `torch==2.8.0` extras in `pyproject.toml`; delete the five old Actions secrets (DJAI-151); `--env-file` mode 600; `--cap-drop ALL --read-only --security-opt no-new-privileges`.
7. **Site headers and caching** (rows 4, 58): CSP with script hashes in `site-v3/src/_headers`, HSTS on the Cloudflare zone, hash or no-cache the three unhashed scripts, a production deploy workflow (today only `sonobolt-preview`).
8. **Legal and records** (rows 29, 30): lawyer review, the four provider placeholders, merge the deletion-proof log, and an admin-action log (who, what, when).
9. **Tests with the fixes and one browser path** (rows 92, 93): tests for findings 1, 3 and 4, one Playwright run of upload to progress against a fake engine, a 100-request burst on the cheap routes, 5 parallel 1 GB uploads.
10. **Accessibility and phones** (rows 102, 103): axe on the order page and the site, Arabic for the order flow, a 500 MB upload from a phone on UAE mobile data.
11. **Releases and rollback** (rows 12, 17, 97): a `compose.yaml` and firewall script in the repo, tag each deploy, hosting budget alert.

### LATER

- Defence in depth for ffmpeg: `-protocol_whitelist file,pipe`, `timeout=` on decode and stretch calls, refuse stored names that start with `-` (rows 53, 55, 70).
- Event loop hygiene: move the chunk write and `_submit` into a thread (row 76).
- Serve the invoice from its own token so it cannot open the mix (rows 44, 48).
- Resumable uploads for multi-gigabyte orders (row 103).
- Error tracking (Sentry, EU, no personal data), a staging engine, secret rotation checklist (rows 66, 87, 13).
- Token index and per-account job lists once jobs reach the thousands (row 20); a time-zone label on the expiry (row 31).
- TOTP or passkeys for the admin; API versioning before any mobile app; CODEOWNERS and an enforced review (rows 36, 39, 95, 98).
- Stateless, multi-box design only if one box stops being enough (rows 1, 7, 8).
