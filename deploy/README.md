# DJAI mix — customer web app

One web page: the client uploads ordinary songs (MP3, WAV, M4A, FLAC), picks a
style (**DJ mix** or **Full songs**), a length in hours (live price quote), answers
"Clean mix?" (DJ mix only), optionally types a request ("start high energy, end calm",
"start with Say It Right", "keep my order"), enters name + email, confirms the rights
to the songs, presses **Create mix**, watches progress per stage (upload → stems →
analysis → planning → rendering), then plays or downloads the MP3 (with its expiry
time), opens the invoice and sees the tracklist with transition times.

Code: `src/djai/lean/web/` (`app.py` HTTP, `jobs.py` queue + engine adapter (incl. the
Full-songs deck adapter), `pricing.py` prices/presets/song estimates, `invoices.py`,
`retention.py` 48 h audio deletion + IP hash, `mvsep.py` optional cloud stems,
`request_parse.py` request text, `static/index.html`).

## Orders (ledger DJAI-064)

* **Price:** US$50 per hour of mix, pro-rata to the minute (length rounded to the
  nearest minute). DJ mix only: clean = +US$10 per hour. `POST /api/quote` gives the
  quote before ordering; the page shows it live.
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
* **Rights:** the order needs the rights checkbox; `job.json` stores the statement,
  its version, the time and an HMAC-SHA256 of the client IP (secret in
  `DATA_DIR/ip_salt.key` or `DJAI_IP_SALT`; the raw IP is not stored, the hash is never
  served by the API).
* **Delivery:** the mix is available for `DJAI_RETENTION_HOURS` (48) after it is ready;
  then `GET …/mix.mp3` answers **410 Gone** (friendly HTML page for browsers, JSON
  otherwise) and a cleanup thread (every `DJAI_CLEANUP_INTERVAL_S`, and at start)
  deletes the audio permanently: `uploads/`, `songs/`, `work/`, all audio in `out/`, and
  `cache/<sha256>/` of each song unless a job whose audio is still kept uses it. Failed
  jobs follow the same clock. Kept: `job.json`, `set_plan.json`, `mix_report.json`,
  invoices. (So the analysis cache now lives at most 48 h after the last job using a song.)
* **Invoice:** issued with the order in `DATA_DIR/invoices/<job id>.json`, sequential
  number `DJAI-<year>-<NNNNNN>`, customer name/email, preset, hours, clean flag, unit
  prices, lines, total USD, job id; status **unpaid (payment integration pending)**, or
  **void** when the mix could not be made. Printable page: `/api/jobs/{id}/invoice.html`.
  No tax lines yet.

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

Tests (pipeline mocked, takes seconds):
`PYTHONPATH=src python -m pytest -q tests/test_lean_web.py tests/test_lean_web_business.py -p no:cacheprovider`

## Environment variables

| Variable | Default | Meaning |
| --- | --- | --- |
| `DJAI_DATA` | `./djai-data` | Jobs (`jobs/<id>/`, originals kept in `uploads/`) and the analysis cache (`cache/<sha256>/`). Put it on persistent disk. |
| `MVSEP_API_KEY` | unset | When set, stems come from MVSEP (BS-RoFormer SW 6-stem, model 63, MP3 output); otherwise HTDemucs runs locally. Never logged or stored. |
| `MVSEP_MAX_USD_PER_SONG` | `0.10` | Cost guard. MVSEP charges `max(1, floor(seconds/60))` credits; at $10/600 credits the default allows ≤ 6 credits (songs under 7 min). Longer songs (and anything over 10 min) use local HTDemucs instead. |
| `MVSEP_ORIGIN` | `https://de2.mvsep.com` | API host (the one the repo's acquisition client uses). |
| `DJAI_MAX_UPLOAD_MB` | `100` | Per-file limit. |
| `DJAI_MAX_TOTAL_MB` | `4000` | Per-request limit (also checked from `Content-Length`). |
| `DJAI_MAX_FILES` | `150` | Files per mix (a 4 h DJ mix needs ≈110 songs). |
| `DJAI_RETENTION_HOURS` | `48` | Download validity; then the audio is deleted. |
| `DJAI_CLEANUP_INTERVAL_S` | `600` | How often the cleanup runs (`0` disables the thread, for tests). |
| `DJAI_IP_SALT` | unset | Secret for the IP hash; else a random one is created in `DATA_DIR/ip_salt.key`. |
| `DJAI_TRUST_PROXY` | unset | `1` behind Caddy: take the client IP from the last `X-Forwarded-For` entry. |
| `DJAI_MAX_SONG_MINUTES` | `15` | Longer songs are skipped (reported on the page). |
| `DJAI_MAX_QUEUE` | `10` | Waiting + running jobs; beyond that `POST /api/jobs` answers 503. |
| `DJAI_KEEP_INTERMEDIATE` | unset | `1` keeps `mix.wav`, prepared decks and diagnostics in `out/`. |
| `TORCH_HOME`, `HF_HOME` | library defaults | Where model weights are downloaded on first use (set to the volume in the Docker image). |

## API

| Method | Path | |
| --- | --- | --- |
| `GET` | `/` | the page |
| `GET` | `/api/config` | limits, allowed types, stage names, `mvsep_enabled` |
| `POST` | `/api/parse` | `{"text", "titles": [filenames]}` → what the request means (live preview) |
| `POST` | `/api/quote` | `{"preset", "hours", "clean", "uploaded", "song_minutes"}` → `{"quote", "estimate"}`; 400 for clean + Full songs or a bad length |
| `POST` | `/api/jobs` | multipart: `files` (repeat), `preset` (`dj`/`full`), `hours` (or `minutes`), `clean`, `rights` (required), `name`, `email`, `request`, `song_minutes` → `201 {"id", "status_url", "job", "quote", "estimate", "invoice"}`; 400/413/415/503 with `{"detail"}` |
| `GET` | `/api/jobs/{id}` | `status` (queued/running/done/failed), `stage`, `stages{…}` / `stage_list[…]` with progress 0–1, `progress`, `queue_position`, `log`, `songs`, `request` (understood), `preset`, `clean`, `order`, `invoice`, `expires_at`, `expired`, `audio_deleted`, `result` |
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
     --memory 7g --cpus 4 \
     -e MVSEP_API_KEY="$(cat /root/mvsep.key)" -e DJAI_TRUST_PROXY=1 \
     djai-web
   ```

   Leave out the `MVSEP_API_KEY` line to separate stems locally. The first mix
   also downloads ~2.5 GB of model weights into the volume.

3. Caddy (automatic HTTPS) — `/etc/caddy/Caddyfile`, with DNS `mix.example.com` → the VPS:

   ```caddyfile
   mix.example.com {
       encode gzip
       request_body {
           max_size 4100MB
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
   job state and the analysis cache live in the volume. A job that was running
   during a restart is reported as interrupted (press Create mix again; songs
   already analysed are cached by SHA-256 and are fast). Queued jobs resume.

5. Disk: until it expires each job keeps its originals and the MP3 (~2.4 MB per minute
   at 320 kbps); each analysed song caches stems (~4 × 40 MB WAV for a 4-minute song).
   The built-in cleanup deletes all of it 48 h after the job finishes; do not add a cron
   job that deletes `jobs/` — `job.json` and `invoices/` must be kept.

There is no login: anyone with the URL can make mixes. Add Caddy `basic_auth`
or put it behind your own account system before sharing the link publicly.

## Processing time (rough, not measured on the target box)

Per **new** song on 4 vCPU — estimates, to be replaced by measurements:

| Step | Local (HTDemucs) | With MVSEP |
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
whisper + HTDemucs for one song at a time; very long sets (> 25 songs) may need
more memory during rendering.
