# Sonobolt — customer web app (code name DJAI)

One web page: the client uploads ordinary songs (MP3, WAV, M4A, FLAC), picks a
style (**DJ mix** or **Full songs**), a length in hours (live price quote), answers
"Clean mix?" (DJ mix only), optionally types a request ("start high energy, end calm",
"start with Say It Right", "keep my order"), enters name + email, confirms the rights
to the songs, presses **Create mix**, watches progress per stage (upload → stems →
analysis → planning → rendering), then plays or downloads the MP3 (with its expiry
time), opens the invoice and sees the tracklist with transition times.

Code: `src/djai/lean/web/` (`app.py` HTTP, `jobs.py` queue + engine adapter (incl. the
Full-songs deck adapter), `pricing.py` prices/presets/song estimates, `invoices.py`,
`retention.py` audio deletion (songs when the mix is ready, the mix 24 h after its email) + IP hash, `stems.py` the stem separator switch, `mvsep.py` optional cloud stems,
`request_parse.py` request text, `static/index.html`).

## Orders (ledger DJAI-064)

* **Price:** AED 99 per hour of mix (`pricing.RATE_PER_HOUR`), pro-rata to the minute (length rounded to the
  nearest minute), at most `DJAI_MAX_MINUTES` (4 h by default, which needs a GPU host: on a CPU an order whose songs add up to more than about
  43 minutes is refused before payment, about an 18 minute DJ mix of 12 songs). DJ mix only: clean = +AED 20 per hour, hidden until priced. `POST /api/quote`
  gives the quote before ordering; the page shows it live.
* **Presets:** `dj` = trimmed songs, switch after chorus 2 (`cli.render_songs`, style
  `chorus`). `full` = every song from its first bar to its end, joined through a
  generated 8-bar intro under the previous song's generated 8-bar outro
  (`jobs.full_song_deck`, a thin adapter around `cli.build_deck` + `mix.add_outro`;
  trailing silence / fade tail > 20 dB below the song's median bar level is cut before
  the outro). Implemented and unit-tested with mocks; **not yet rendered on real songs
  or listening-tested**.
* **Clean:** stored on the job and invoiced, shown as "clean: requested". Clean audio
  processing is a later feature; the mix is rendered from the songs as uploaded.
* **Song-count estimate:** DJ mix ≈ 2.2 min per song before analysis
  (`cli.played_minutes` per song after analysis); Full songs = sum of durations (the
  browser reads them; 3.5 min assumed when unknown). The page says "upload ≈N more
  songs" when too few are uploaded; the order is still accepted, and a short mix says
  so in its result note.
* **Ticks:** rights, age, residence (`DJAI_SERVICE_AREA`) and Terms (Terms 4.5, 6.1). The page renders their words, English
  and Arabic, from `/api/config` (`statements.py`) and sends back `statements_sha256`; a stale hash is 409.
  The order's country comes from `geo.py`: Cloudflare's `CF-IPCountry`, believed only with
  `DJAI_BEHIND_CLOUDFLARE=1` and from Cloudflare's own addresses, or a local GeoIP table (`DJAI_GEOIP_DB`).
  A country other than AE is 403; in production an unknown one is 403 too. The record says which source
  decided, or `unverified` (development only). `job.json` and `attestation.json` store the statements,
  their version and hash, the country, the time and an HMAC-SHA256 of the client IP (secret in
  `DATA_DIR/ip_salt.key` or `DJAI_IP_SALT`; the raw IP is not stored, the hash is never
  served by the API).
* **Delivery:** the songs, stems and working files go as soon as the mix is ready. The mix is available for
  `DJAI_RETENTION_HOURS` (24) from the moment its email is sent; then `GET …/mix.mp3` answers **410 Gone**
  (friendly HTML page for browsers, JSON otherwise) and a cleanup thread (every `DJAI_CLEANUP_INTERVAL_S`, and
  at start) deletes it. A failed job's audio, mix included, goes at once; only its status page stays for the
  period. Kept: `job.json` (with only the kind of any error), `attestation.json`, `set_plan.json`,
  `mix_report.json`, invoices.
* **Invoice:** issued with the order in `DATA_DIR/invoices/<job id>.json`, sequential
  number `DJAI-<year>-<NNNNNN>`, the seller (Quotesdone Technologies, licence, address, phone, email),
  customer name/email, preset, hours, clean flag, unit prices, lines, total AED, job id, the date the link was
  emailed; status **unpaid (payment integration pending)**, or **void** when the mix could not be made.
  Printable page in English and Arabic: `/api/jobs/{id}/invoice.html`. Titled "Invoice", no VAT line (not
  VAT-registered).
* **Takedown (B8):** `POST /api/admin/jobs/{id}/takedown` stops the job, deletes its audio and mix, ends its
  link and puts the files' SHA-256 in `DATA_DIR/blocklist.jsonl`; an upload of an identical file is 451.

## Run locally

```sh
python -m venv .venv && . .venv/bin/activate          # Python 3.11–3.12
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu
pip install demucs beat-this faster-whisper librosa soundfile soxr scipy numpy matplotlib \
            pyloudnorm requests fastapi uvicorn python-multipart
# FFmpeg with librubberband on PATH (`ffmpeg -filters | grep rubberband`)

export PYTHONPATH=$PWD/src DJAI_DATA=$PWD/djai-data
uvicorn djai.lean.web.app:app --host 127.0.0.1 --port 8000 --workers 1
# open http://127.0.0.1:8000
```

Always run **one** worker process (`--workers 1`): the job queue is in-process
and deliberately runs one mix at a time, because one mix already uses every CPU.
A second process on the same `DJAI_DATA` stops at start (`worker.lock`).

Tests (pipeline mocked, takes seconds):
`PYTHONPATH=src python -m pytest -q tests/test_lean_web.py tests/test_lean_web_business.py tests/test_lean_web_e2e.py -p no:cacheprovider`

The real thing, over HTTP with the real engine (minutes per song; test values only, no payment):
`python tools/qa/e2e_job.py job corrupt kill full --data <folder> --inputs <folder with 31.mp3, 34.mp3, 36.mp3>`

## Country table (GeoIP) in the image

`app.sonobolt.com` stays DNS only, so Cloudflare's `CF-IPCountry` never reaches the app (see the Pages section
below); the country check (B5) uses DB-IP "IP to Country Lite" instead. The first stage of `deploy/Dockerfile` runs
`tools/ops/geoip_dbip.py fetch`: it downloads `https://download.db-ip.com/free/dbip-country-lite-YYYY-MM.csv.gz`
for the build month (the previous month if that is not published yet), refuses a file with fewer than 200 000 rows
or any line that is not `first_ip,last_ip,CC`, and the final image holds it at `/opt/geoip/dbip-country-lite.csv`
with `DJAI_GEOIP_DB` set. The file already has the form `web/geo.py` reads, so nothing is converted. A build with
no usable download fails; it never ships without the table. Nothing is looked up online: the lookup is local.

* **The data is as of the image's build month.** A monthly re-publish refreshes it: rebuild (and redeploy) the
  image once a month, with `--build-arg GEOIP_MONTH=$(date +%Y-%m)` so Docker does not reuse the cached
  download layer from an earlier month.
* Lite is approximate: some ranges are wrong or missing. An address not in the table counts as outside the
  service area (production refuses an unknown country, B5).
* Licence: CC BY 4.0, attribution "IP Geolocation by DB-IP" (https://db-ip.com), in `third_party/dbip/NOTICE.md`
  and in the Privacy Policy, section 3.

## Reliability (DJAI-120)

* **Restart:** a job running when the process died is resumed once, skipping the songs whose stems and analysis
  had finished. A second interruption fails it with a clear message and a void invoice. Queued jobs stay queued.
  Needs a supervisor (`--restart unless-stopped`): a crash or a stall simply ends the process.
* **Stall:** no sign of life for `DJAI_JOB_STALL_S` makes the process exit, and the restart rule applies.
* **Retry:** a failed step runs once more, unless the input is at fault (`ValueError`).
* **One at a time:** one worker thread, one owner of the data folder, so two jobs cannot exhaust memory together.
* **Disk:** an upload needs `DJAI_MIN_FREE_GB` free after 30 times its size (HTTP 507, refused before the body is
  read); a queued job checks again at start and fails with a void invoice.
* **Age:** a job still queued, running or held for review after `DJAI_MAX_JOB_AGE_HOURS` (24 h from the order) fails, which starts its audio clock.
* **Health:** `GET /health` is 503 when the worker thread is dead; it reports `running`, `queued`, `disk_ok`.
* **Logs:** JSON lines on stderr, logger `djai.jobs`: `job_queued`, `job_started`, `step` (seconds per step and song),
  `job_done`, `job_failed`, `job_resumed`, `job_stalled`, `job_withdrawn`, `upload_refused`, `worker_error`. Only ids,
  stages, times, counts, error types: no titles, file names, customer details or engine messages (a test checks).
  Run uvicorn with `--no-access-log` (the image does): access lines hold client addresses. The path of an emailed
  link is its secret. The app redacts it in uvicorn's access log, so do not turn on Caddy's `log` for this host without doing the same.
* **Numba:** each worker process uses its own `DATA_DIR/numba-cache/worker-<pid>`, whatever `NUMBA_CACHE_DIR` says;
  a shared cache crashed the engine with access violations.
* **Ceiling:** the worker is a thread in the web process, so a crash in native code also takes the API down until the
  restart. Outside a container, a killed server can leave its demucs child running until that song ends.

## Environment variables

| Variable | Default | Meaning |
| --- | --- | --- |
| `DJAI_DATA` | `./djai-data` | Jobs (`jobs/<id>/`, originals kept in `uploads/`) and the analysis cache (`cache/<sha256>/`). Put it on persistent disk. |
| `DJAI_ALLOWED_ORIGINS` | unset | Comma-separated website origins allowed to call the API from a browser (see "Website on Cloudflare Pages"). Unset: same host only. `*` is ignored. |
| `DJAI_STEMS_BACKEND` | `local` | An entry of `stems.BACKENDS` (`local`, `htdemucs`, `mvsep`, `aiode`); the command line reads it too (`lean/splitter.py`). An unknown name stops the server at start. Licence risk of `local`: `third_party/bs-roformer/NOTICE.md`. |
| `DJAI_AIODE_API_KEY` | unset | Aiode's key, needed only for `aiode`. A paid service: 10 tokens per stem-minute |
| `DJAI_AIODE_IN_LEGAL_TEXTS` | unset | `1` once the legal texts name Aiode. Without it customers' songs are never sent there and the server does not start on `aiode` |
| `DJAI_STEM_WEIGHTS` | `~/.cache/djai/stem_weights` | Where `local` keeps its 1.9 GB of pinned weights. Download them at setup with `python -m djai.lean.stems_local --fetch`; otherwise the first job does. |
| `DJAI_STEM_DEVICE` | unset | `cpu` or `cuda` for `local`. Unset: the GPU when torch sees one, else the CPU. A GPU needs the image built with `--build-arg TORCH_INDEX=` a CUDA wheel index and `docker run --gpus all`; its speed is not measured yet. |
| `DJAI_STEM_CPU_RATE` | `30` | Minutes per audio minute for `local` on a CPU: 1.5 times the launch recipe's 20 measured end to end on one shared laptop, from per-chunk timings of the cascade; the cascade itself is not yet timed end to end. On a CPU a job whose songs would take over 90% of `DJAI_MAX_JOB_AGE_HOURS` fails at once with a void invoice, so about 43 minutes of songs at the defaults (0.9 x 24 h / 30; about 12 songs of 3.5 minutes, a DJ mix of about 18 minutes). The order page refuses such an order before payment (`pipeline.stems_overrun_hours`), with nothing held. The songs of every queued or running job are added to the sum: behind a backlog the order is refused with 503 "We are busy right now" (English and Arabic, `Retry-After` one hour), also before payment. Orders still awaiting payment are not counted. With the 24 hour limit real orders need a GPU host; on a GPU nothing is measured, so nothing is refused up front. Three times this rate, ten minutes at the least, is the hard limit on one song on any device. Set it after measuring your server. |
| `DJAI_JOB_STALL_S` | `7200` | A running job silent this long makes the process exit (checked with the cleanup, so needs `DJAI_CLEANUP_INTERVAL_S` > 0). |
| `DJAI_MAX_JOB_AGE_HOURS` | `24` | A job still queued or running after this fails: the invoice goes void, the card hold is released and the songs are deleted. The owner's rule is that no order takes longer than 24 hours, so production refuses to start above 24. |
| `DJAI_ALERT_EMAIL` | `management@quotesdone.com` | Where the operator alerts go (`alerts.py`): a job failed (except a withdrawal or an abandoned checkout), is past 1.5 times its mix length, or reaches 20 h; a payment could not be captured; songs could not be deleted; the deletion log has a gap. One plain-text email per job and kind (kept in the job record, so a restart never repeats it), at most 20 an hour and then one summary; no customer name, email address or file name in it. Sent with the same SMTP settings as customer mail. Empty turns alerts off; production refuses to start without an address. |
| `DJAI_ALERT_INTERVAL_S` | `30` | How often the background loop looks for failed, late and old jobs and sends what is pending: the alert emails, the customer's receipt at payment (with a copy to `DJAI_ALERT_EMAIL`, else support: same text plus job and account id, no customer address, audio or download link) and the one reminder to a customer whose mix has not been downloaded and whose link closes within 4 hours (never after it closed). 0 stops all of it. Downloads of the emailed link are counted in the job record (`downloads`: count, first and last time) and logged as `mix_downloaded`, without address or link. |
| `DJAI_MIN_FREE_GB` | `5` | Disk to keep free, see Reliability. |
| `DJAI_JOBS_PER_HOUR` | `20` | Orders per client address per hour (429 beyond it). |
| `MVSEP_ENABLED` | unset | `1` plus `MVSEP_API_KEY` turns MVSEP on. Off for customers (DJAI-110, 114; Terms 9.5). |
| `MVSEP_API_KEY` | unset | With `MVSEP_ENABLED=1`, stems come from MVSEP (BS-RoFormer SW 6-stem, model 63, MP3 output); otherwise the local BS-Roformer separator runs. Never logged or stored. |
| `MVSEP_MAX_USD_PER_SONG` | `0.10` | Cost guard. MVSEP charges `max(1, floor(seconds/60))` credits; at $10/600 credits the default allows ≤ 6 credits (songs under 7 min). Longer songs (and anything over 10 min) use the local separator instead. |
| `MVSEP_ORIGIN` | `https://de2.mvsep.com` | API host (the one the repo's acquisition client uses). |
| `DJAI_MAX_UPLOAD_MB` | `100` | Per-file limit. |
| `DJAI_MAX_TOTAL_MB` | `8000` | Per-request limit (also checked from `Content-Length`). |
| `DJAI_MAX_FILES` | `250` | Songs per mix, a zip's contents included (an 8 h DJ mix needs ≈220). |
| `DJAI_RETENTION_HOURS` | `24` | Download validity from the email's send, and the longest a mix waits for a review decision; then the audio is deleted. Never later than 48 hours after the order: a late send gets a shorter link, and the email states its exact closing time. Production refuses to start above 24. |
| `DJAI_MAIL_HOLD_HOURS` | `24` | How long the "ready" email is retried. If it still cannot be delivered the order is cancelled: the invoice goes void, the card hold is released (the amount is captured only after the link was emailed, so nothing is charged), the mix is deleted with its deletion-log lines, and the operator is emailed (`DJAI_ALERT_EMAIL`). |
| `DJAI_PUBLIC_URL` | (required) | The host in the emailed link, for example `https://app.example.com`. |
| `DJAI_STRIPE_SECRET_KEY` | (required in production) | A live **restricted** key `rk_live_...` of the owner's existing QuotesDone Stripe account (no new account; its statement descriptor QUOTESDONE becomes "QUOTESDONE* SONOBOLT" through the `SONOBOLT` suffix the app sends). Create it in Dashboard > Developers > API keys > Create restricted key, with exactly these permissions and no others: **Checkout Sessions: Write** (create, expire), **PaymentIntents: Write** (retrieve, capture, cancel), **Refunds: Write** (the refund fallback of a captured, then voided order). A `sk_live_` key also works; a test key (`sk_test_`, `rk_test_`) is refused when `DJAI_PRODUCTION=1`. Put it in the host's secret store, never in the image, the repo or a log. Unset outside production: no payment, every job starts at once and every invoice stays unpaid. Set with the next row or the app will not start. |
| `DJAI_STRIPE_WEBHOOK_SECRET` | (required in production) | The signing secret `whsec_...` of a webhook endpoint added to that account (Developers > Webhooks > Add endpoint): URL `{DJAI_PUBLIC_URL}/api/stripe/webhook`, live mode, events exactly `payment_intent.amount_capturable_updated`, `payment_intent.canceled` and `checkout.session.expired`. The account also serves another business: its events are ignored unless the PaymentIntent carries `metadata.app=sonobolt` (the app never touches the others). Events of the other mode (test vs live) are ignored. A bad signature answers 400. The handler keeps no state in memory (jobs and `DATA_DIR/payments/events/` are on disk), so any instance owning `DJAI_DATA` can take Stripe's retries; the cleanup run reconciles lost events at every start. |
| `DJAI_CHECKOUT_MINUTES` | `60` | How long a customer has to pay on Stripe's page (30 to 1440). After that the unpaid order is cancelled with a void invoice. |
| `DJAI_STRIPE_LOGO_URL` | `https://sonobolt.com/assets/sonobolt-logo-stripe.png` | The logo Stripe's payment page shows in place of the account's QuotesDone one (Checkout `branding_settings`, with the name "Sonobolt" and the brand colours). A public https PNG or JPG of at least 128 px under 512 KB; the default is built into the marketing site by `site-v3/build.mjs`, so publish the site before the app sends it. Empty sends no logo. |
| `DJAI_STRIPE_ICON_URL` | `https://sonobolt.com/assets/sonobolt-icon-stripe.png` | The square icon (the page's favicon) on Stripe's payment page; same rules. Empty sends none. Stripe's receipt emails, if switched on in the Dashboard (Settings > Customer emails), still carry the account's QuotesDone branding. |
| `DJAI_MAX_JOB_AGE_HOURS` + `DJAI_MAIL_HOLD_HOURS` | `24` + `24` | The owner's rule: a mix and its songs live 48 hours at most from the order. Production refuses to start when the two add up to more than 48. With payment on, these two plus `DJAI_RETENTION_HOURS` must also be at most 168 (a card hold lasts 7 days and is captured when the link is emailed); the 48 and 24 limits keep that true. |
| `DJAI_SMTP_HOST` `DJAI_SMTP_PORT` `DJAI_SMTP_USER` `DJAI_SMTP_PASSWORD` | (required) | Any SMTP provider; port 587 STARTTLS or 465 TLS, never plain. `/health` shows `mail_ok`. |
| `DJAI_MAIL_FROM` | (required) | Sender. |
| `DJAI_MAIL_REPLY_TO` | `support@sonobolt.com` | Reply-To of every email (Terms 9.8, 9.9). Empty stops mail. |
| `DJAI_PRODUCTION` | `1` in the image | Refuses to start while any owner value below, or real email, is missing. |
| `DJAI_REVIEW_EMAIL` `DJAI_REVIEW_CODE` `DJAI_REVIEW_UNTIL` | unset | App Review sign-in (CODE-CHANGES M7): that one email signs in with the fixed 6-digit code, which is never mailed. The code is a shared password, so production needs `DJAI_REVIEW_UNTIL` (UTC, ISO 8601, for example `2026-11-24T00:00:00Z`) at most 30 days ahead, or refuses to start; after that moment the code is ignored and the account gets mailed codes. Unset all three when the review ends (docs/SECURITY-CWE-REVIEW.md, F1). |
| `DJAI_OPERATOR_ADDRESS` `DJAI_OPERATOR_ADDRESS_AR` | the owner's address | Replace the business address of `invoices.OPERATOR` (Botanica, JVC, Dubai) on the invoice, the emails and the page footer. |
| `DJAI_HOSTING_PROVIDER` `DJAI_SERVER_COUNTRY` `DJAI_EMAIL_PROVIDER` `DJAI_EMAIL_PROVIDER_COUNTRY` | (owner) | Fill the placeholders of Privacy section 3 on `/privacy`. |
| `DJAI_MAX_MINUTES` | `240` | Longest mix offered; must equal `MAX_HOURS` in `site-v3/src/limits.js`. 240 needs a GPU host; on a CPU the songs themselves decide (see `DJAI_STEM_CPU_RATE`). Raise it only on a host measured to render more (Terms 10.1 allows 8 h). |
| `DJAI_SERVICE_AREA` | `AE` | Who may order (Terms 4.5): `AE` (UAE residents) or `AE-DU` (Dubai residents in the UAE). Sets the residence tick; the address check stays at country level (AE). |
| `DJAI_BEHIND_CLOUDFLARE` | unset | `1` when Cloudflare proxies the engine: `CF-IPCountry` is then believed from the addresses in `src/djai/lean/web/cloudflare_ips.txt` (its header says how to refresh it). Needs `DJAI_TRUST_PROXY=1` behind Caddy. |
| `DJAI_GEOIP_DB` | `/opt/geoip/dbip-country-lite.csv` in the image | A local DB-IP "IP to Country Lite" CSV (`first_ip,last_ip,CC`, IPv4 and IPv6, CC BY 4.0) for the country check without Cloudflare. Production needs this or the line above. The image carries one (next section); set it only to use another file. |
| `DJAI_LYRICS_REF` | on | `off` stops the engine asking LRCLIB for timed lyrics (only title, artist and length are sent, never audio); it then uses the transcribed words only. |
| `DJAI_ANALYTICS` | unset | Off. The order and job pages load no analytics; the consent banner (CODE-CHANGES B11) must exist first. |
| `DJAI_MAIL_DRYRUN` | | A file to write messages to instead of sending. Development only: it holds live links. |
| `DJAI_REVISE_ROUNDS` | `0` | One render by default: the critic checks and does not steer (engine plan section 2). A rejected mix is held for a person, and the customer sees that a team member is reviewing it. Rounds above 0 re-render on the critic's advice. |
| `DJAI_CLEANUP_INTERVAL_S` | `600` | How often the cleanup runs (`0` disables the thread, for tests). |
| `DJAI_IP_SALT` | unset | Secret for the IP hash; else a random one is created in `DATA_DIR/ip_salt.key`. |
| `DJAI_TRUST_PROXY` | unset | `1` behind Caddy: take the client IP from the last `X-Forwarded-For` entry. |
| `DJAI_CLAMD` | (required in production) | The ClamAV daemon (clamd) that scans every uploaded file and every song unpacked from a zip for malware, after the name, zip and first-bytes checks and before ffprobe or any decoder reads it: `host:port` (for example `127.0.0.1:3310`) or an absolute unix socket path. The app talks to it over clamd's INSTREAM protocol with the standard library (no new package). clamd runs on our own machine, in the UAE with the rest: no cloud scanner is used, because their public APIs forbid commercial use and share the files with third parties. A file clamd flags, and any scan error, timeout or unreachable daemon, refuses the whole order (fail closed): nothing is kept (deletion-log reason `malware_refused` or `scan_failed`), nothing is charged (no job or checkout exists yet), `POST /api/jobs` answers 422 (flagged) or 503 (could not scan) with a plain message, and the operator log gets an event without file names. Unset, `DJAI_PRODUCTION=1` refuses to start; in development nothing is scanned and the app logs that once. Run clamd next to the web app (a sidecar container in the same replica, or the same host) and keep it off the public network. ClamAV's own guide asks for at least 3 GiB of memory for the daemon (about 1.2 GiB to hold the signatures, about 2.4 GiB briefly during a reload): count that in the size of the host or replica. clamd needs ~3 GiB while awake and loads signatures on cold start (expect the first scan after idle to wait ~30-60 s; the upload page must show a 'checking your files' state). The app retries the connection to clamd (never the scan) for up to 90 s before it refuses the order, so an upload request can take that long to answer: nothing in this setup cuts it short (uvicorn has no request timeout; `deploy/Caddyfile` sets none on `reverse_proxy`), but the engine host must stay DNS-only, because Cloudflare's proxy gives up on a silent origin after 100 s. |
| clamd's own `clamd.conf` | (set on the clamd side, not an app variable) | `TCPSocket 3310` with `TCPAddr 127.0.0.1` (or `LocalSocket`), never the default of every address. `StreamMaxLength`, `MaxFileSize` and `MaxScanSize` at least as large as `DJAI_MAX_UPLOAD_MB` (the app streams one song per scan; set `200M` for the 100 MB default; the samples' defaults are 100M, 100M and 400M). **`AlertExceedsMax yes`**: without it clamd answers OK for a file over a limit it did not scan, which would let it through; with it such a file is reported as found and the order is refused. `ScanArchive no`: the app unpacks zips itself and scans each song, and a zip is never sent. `ReadTimeout` at its default 120 (the app waits 120 s for the answer to one song). `MaxThreads` at least the 8 songs the app scans at once. Check these after every upgrade of the ClamAV image or package. |
| `freshclam` (ClamAV's updater) | (on the clamd side) | The signature database goes stale in days, so freshclam must run next to clamd and update it daily (its default is once a day; `FRESHCLAM_CHECKS=1` in the official image) and clamd must reload it. A host that cannot update its signatures should be treated as one that does not scan. |
| `DJAI_MAX_SONG_MINUTES` | `15` | Longer songs are skipped (reported on the page). |
| `DJAI_MAX_QUEUE` | `10` | Waiting + running jobs; beyond that `POST /api/jobs` answers 503. |
| `DJAI_KEEP_INTERMEDIATE` | unset | `1` keeps `mix.wav`, prepared decks and diagnostics in `out/`. |
| `TORCH_HOME`, `HF_HOME` | library defaults | Where model weights are downloaded on first use (set to the volume in the Docker image). |
| `TMPDIR` | `/data/djai/tmp` in the image | Every temporary file goes here (D6). The app sets it itself at start and, in production, refuses to start when `TMPDIR` is set outside `DJAI_DATA`. **If you move `DJAI_DATA` away from `/data/djai`, set `TMPDIR` to a folder inside the new one (or unset it), or production will not start.** |
| `DJAI_AUDIT_EMAIL` | `management@quotesdone.com` | Where the daily deletion-log anchor and any self-audit alert go (needs working email). |
| `DJAI_SWAP_ENCRYPTED` | unset | `1` states that the host's swap is encrypted. With swap on and this unset, start-up logs a warning (Terms 9.4). |

## Deletion proof (docs/legal/DELETION-PROOF.md, CODE-CHANGES D1 to D11)

What the code does, and what only the host can do. Terms 9.4 and Privacy 7 promise both.

**In the code (tested in `tests/test_lean_web_deletion_proof.py`):**

* `DATA_DIR/deletions.jsonl`: an append-only, hash-chained line for every file deleted (size, path class, times, method,
  reason; SHA-256 for uploads, songs, the mix and records, taken off the lock before the deletion; never a name or title), for the token cancelled when a mix is deleted, legal holds
  set and lifted, record purges and each daily audit. Check it:
  `docker exec djai python -m djai.lean.web.deletion_log verify`, and against an anchor email: `... verify --anchor SEQ:SHA`
  (it also checks every anchor the service has sent; it is what catches an edited last line, a cut tail or a rewritten file).
* The evidence pack for a regulator: `... deletion_log report --job JOB_ID` or `report --from 2026-11-01 --to 2026-11-30`
  (JSON: attestation hashes, the job's lines, the checks, the chain result, the daily audits, what the folder holds now).
* Once a day (`self_audit.run_daily`, from the cleanup thread): scan `DJAI_DATA` for audio by extension and signature,
  delete strays through the logged path, check the chain, write `audits/YYYY-MM-DD.json`, and email the latest log line
  number and hash to `DJAI_AUDIT_EMAIL` (the anchor; keep these emails 6 years). Findings log an ERROR and are emailed.
* Temp files: `TMPDIR=/data/djai/tmp` (Dockerfile), also set by the app. While a job runs, child processes get `TMPDIR`
  inside the job's `work/tmp`, which is deleted with its songs.
* Core dumps: the app sets `RLIMIT_CORE` to 0 and reads it back. At start it also warns when swap is on. With
  `DJAI_PRODUCTION=1` it refuses to start if core dumps cannot be switched off or `TMPDIR` is set outside `DJAI_DATA`.
* One middleware (`no_store.py`) sets `Cache-Control: private, no-store, no-transform` and `CDN-Cache-Control: no-store`
  on every response under `/api/jobs`, `/api/me` and `/download`, errors and the 201 included. Also set a Cloudflare
  cache rule to bypass the cache for those paths.
* No access log (`--no-access-log`); no file names or titles in events or logs (a test fails if one appears).

**At the host (the code cannot see these; save the evidence monthly, DELETION-PROOF.md 2.3 and 3):**

1. Automatic server backups off, and no scheduled snapshots of the data volume, at the provider. Save the provider's
   API or CLI output for the server and the volume (for Hetzner: `hcloud server describe <name> -o json` and
   `hcloud volume describe <name> -o json`) and a dated control-panel screenshot, once at launch and then each month,
   with the monthly audit.
2. Any backup tool copies record files only, by name (`signups.jsonl`, `deletions.jsonl`, `notices.jsonl`,
   `strikes.jsonl`, `blocklist.jsonl`, `invoices/`, each job's `job.json` and `attestation.json`), never
   `jobs/*/uploads`, `songs`, `work` or `out`, and never `tmp/` or `cache/` (R1, optional).
3. `--ulimit core=0` on the container, and no core-dump handler on the host (`sysctl kernel.core_pattern` set to `|/bin/false`).
4. Swap off (`swapoff -a`, and remove it from `/etc/fstab`), or encrypted swap with `DJAI_SWAP_ENCRYPTED=1`.
5. The data volume's mount point is outside every path the host's own backup agent includes.

## API

| Method | Path | |
| --- | --- | --- |
| `GET` | `/` | the page |
| `GET` | `/api/config` | limits, allowed types, stage names, `mvsep_enabled` |
| `POST` | `/api/parse` | `{"text", "titles": [filenames]}` → what the request means (live preview) |
| `POST` | `/api/quote` | `{"preset", "hours", "clean", "uploaded", "song_minutes"}` → `{"quote", "estimate"}`; 400 for clean + Full songs or a bad length |
| `POST` | `/api/jobs` | multipart: `files` (repeat), `preset` (`dj`/`full`), `hours` (or `minutes`), `clean`, `rights` `age` `residence` `terms` (required), `statements_sha256` (from `/api/config`), `name`, `email`, `request`, `song_minutes` → `201 {"id", "status_url", "job", "quote", "estimate", "invoice"}`; 400/403/409/413/415/451/503 with `{"detail"}` |
| `GET` | `/api/jobs/{id}` | `status` (queued/running/done/failed), `stage`, `stages{…}` / `stage_list[…]` with progress 0–1, `progress`, `queue_position`, `log`, `songs`, `request` (understood), `preset`, `clean`, `order`, `invoice`, `expires_at`, `expired`, `audio_deleted`, `result` |
| `POST` | `/api/jobs/{id}/withdraw` | until delivery: stops the job, invoice void, nothing owed; 409 once delivered |
| `GET` | `/health` | also `/api/health`; `{"ok", "running", "queued", "disk_ok"}`, 503 when the worker is dead |
| `POST` | `/api/admin/jobs/{id}/hold` | `{"hold", "note"}` with `X-Admin-Token`: legal hold, stops the job's deletion timers |
| `GET` | `/api/jobs/{id}/mix.mp3` | the mix (`Range` supported; `?download=1` for attachment); 409 until done; 410 after expiry |
| `GET` | `/api/jobs/{id}/invoice` | invoice JSON (kept after the audio is deleted); `/invoice.html` printable page |

`result` = `duration`, `tracklist[]` (`position`, `title`, `start_s`/`start`, `end_s`, `bpm`, `key`),
`transitions[]` (`from_title`, `to_title`, `start`–`end` of each blend), `skipped[]` with reasons,
`note` (e.g. mix shorter than requested), `download_url`. Times come from the `enter` and
`exit_after_chorus2` events of `mix_report.json`.

## Deploy on a small VPS (e.g. Hetzner CPX31: 4 vCPU, 8 GB RAM, 160 GB disk)

1. Ubuntu 24.04, `apt install docker.io caddy` (or Caddy from its own repo).
2. Build and start (from the repository root):

   ```sh
   docker build -f deploy/Dockerfile -t djai-web .
   docker volume create djai-data
   docker run -d --name djai --restart unless-stopped \
     -p 127.0.0.1:8000:8000 -v djai-data:/data \
     --memory 7g --cpus 4 --ulimit core=0 \
     -e DJAI_TRUST_PROXY=1 \
     djai-web
   ```

   Then `docker exec djai python -m djai.lean.stems_local --fetch` downloads the 1.9 GB of stem weights into the volume. The first mix also downloads ~2.5 GB of other model weights there.

3. Caddy (automatic HTTPS) — `/etc/caddy/Caddyfile`, with DNS `mix.example.com` → the VPS:

   ```caddyfile
   mix.example.com {
       encode gzip
       request_body {
           max_size 8100MB
       }
       reverse_proxy 127.0.0.1:8000 {
           transport http {
               read_timeout 30m
               write_timeout 30m
           }
       }
   }
   ```

   `systemctl reload caddy`. Open ports 80/443 only; 8000 stays on localhost.

4. Updates: `git pull && docker build … && docker rm -f djai && docker run …` —
   job state lives in the volume, and a job that was running resumes (see Reliability).

5. Disk: until it expires each job keeps its originals and the MP3 (~2.4 MB per minute
   at 320 kbps); each analysed song caches stems (~4 × 40 MB WAV for a 4-minute song).
   The built-in cleanup deletes the songs when the mix is ready and the mix 24 h after its email; do not add a cron
   job that deletes `jobs/` — `job.json` and `invoices/` must be kept.

There is no login: anyone with the URL can make mixes (limited per address by
`DJAI_JOBS_PER_HOUR`). Add Caddy `basic_auth` or put it behind your own account
system before sharing the link publicly.

## Website on Cloudflare Pages, engine on its own server (DJAI-098)

The page is one static file; the browser uploads straight to the engine, so nothing large passes through Cloudflare.

1. **Engine** (a VPS or GPU server, as above) on its own name, e.g. `engine.example.com`, with
   `-e DJAI_ALLOWED_ORIGINS=https://your-site.pages.dev,https://www.example.com -e DJAI_TRUST_PROXY=1`.
   GPU: build with `--build-arg TORCH_INDEX=https://download.pytorch.org/whl/cu124`, run with `--gpus all`.
   Keep that DNS record **DNS only** (grey cloud): Cloudflare's proxy limits a request body to 100 MB on the
   free and Pro plans. Then no `CF-IPCountry` header reaches the engine: set `DJAI_GEOIP_DB` for the country
   check (B5), or a production start refuses.
2. **Website:** a Pages project holding a copy of `src/djai/lean/web/static/index.html` as `index.html`, with
   `<meta name="djai-api" content="https://engine.example.com">`, and this `_redirects` beside it, as the legal
   pages and the notice form stay on the engine:

   ```
   /terms https://engine.example.com/terms 302
   /privacy https://engine.example.com/privacy 302
   /copyright https://engine.example.com/copyright 302
   ```

The API has no cookies, so CORS allows no credentials. The admin header is not allowed from browsers. Nothing here
has been deployed.

## Plugging in another stem separator

`stems.py`: write one function with the signature in its docstring, add one line to `BACKENDS`, set
`DJAI_STEMS_BACKEND`. HTDemucs and MVSEP sit behind the same interface. The Dockerfile must install what it needs.

## Processing time

Measured 5 Nov 2026, real job over HTTP (`tools/qa/e2e_job.py`), 3 songs (2.6 to 3.5 min) into a 5-minute DJ mix, 8-core
desktop CPU shared with other work, no GPU: **21.5 min in all**. Per song: stems 108 s, analysis 243 s (mostly Whisper),
upgrade 17 s, structure 9 s, profile 5 s. Per mix: render with MP3 122 s, critic 11 s. Other runs of the same job took 26
to 31 min under heavier load.

Per **new** song on 4 vCPU — estimates, to be replaced by measurements:

| Step | Local stems | With MVSEP |
| --- | --- | --- |
| Stems | 2–5 min | 1–4 min waiting for MVSEP + download |
| Beats + lyrics (Beat This!, faster-whisper large-v3-turbo) + choruses | 1–3 min | same |
| Key/energy profile | < 15 s | same |
| Render (intro, beat check, stretch, mix), per song in the mix | 20–60 s | same |

Multi-hour orders: a 3–4 h DJ mix needs ≈80–110 new songs, i.e. roughly 8–15 hours of
processing on 4 vCPU (estimate, not measured). The renderer holds the whole mix in
memory (float32 stereo at 48 kHz ≈ 1.4 GB per hour, plus the master copy), so 3–4 h
mixes need more than the 8 GB box above — not yet tested at that length.

So a first 10-song mix is roughly 30–80 minutes locally (20–60 with MVSEP);
a mix of songs that were all analysed before only needs the render, about
5–10 minutes. The first-ever job adds the model downloads. 8 GB RAM fits
Whisper and the stem model for one song at a time; very long sets (> 25 songs) may need
more memory during rendering.
