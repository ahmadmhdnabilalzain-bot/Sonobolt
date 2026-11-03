# DJAI mix — customer web app

One web page: the client uploads ordinary songs (MP3, WAV, M4A, FLAC), picks a
total length, optionally types a request ("start high energy, end calm",
"start with Say It Right", "keep my order"), presses **Create mix**, watches
progress per stage (upload → stems → analysis → planning → rendering), then
plays or downloads the MP3 and sees the tracklist with transition times.

Code: `src/djai/lean/web/` (`app.py` HTTP, `jobs.py` queue + engine adapter,
`mvsep.py` optional cloud stems, `request_parse.py` request text, `static/index.html`).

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
`PYTHONPATH=src python -m pytest -q tests/test_lean_web.py -p no:cacheprovider`

## Environment variables

| Variable | Default | Meaning |
| --- | --- | --- |
| `DJAI_DATA` | `./djai-data` | Jobs (`jobs/<id>/`, originals kept in `uploads/`) and the analysis cache (`cache/<sha256>/`). Put it on persistent disk. |
| `MVSEP_API_KEY` | unset | When set, stems come from MVSEP (BS-RoFormer SW 6-stem, model 63, MP3 output); otherwise HTDemucs runs locally. Never logged or stored. |
| `MVSEP_MAX_USD_PER_SONG` | `0.10` | Cost guard. MVSEP charges `max(1, floor(seconds/60))` credits; at $10/600 credits the default allows ≤ 6 credits (songs under 7 min). Longer songs (and anything over 10 min) use local HTDemucs instead. |
| `MVSEP_ORIGIN` | `https://de2.mvsep.com` | API host (the one the repo's acquisition client uses). |
| `DJAI_MAX_UPLOAD_MB` | `100` | Per-file limit. |
| `DJAI_MAX_TOTAL_MB` | `1500` | Per-request limit (also checked from `Content-Length`). |
| `DJAI_MAX_FILES` | `40` | Files per mix. |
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
| `POST` | `/api/jobs` | multipart: `files` (repeat), `minutes`, `request` → `201 {"id", "status_url", "job"}`; 400/413/415/503 with `{"detail"}` |
| `GET` | `/api/jobs/{id}` | `status` (queued/running/done/failed), `stage`, `stages{…}` / `stage_list[…]` with progress 0–1, `progress`, `queue_position`, `log`, `songs`, `request` (understood), `result` |
| `GET` | `/api/jobs/{id}/mix.mp3` | the mix (`Range` supported; `?download=1` for attachment); 409 until done |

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
     -e MVSEP_API_KEY="$(cat /root/mvsep.key)" \
     djai-web
   ```

   Leave out the `MVSEP_API_KEY` line to separate stems locally. The first mix
   also downloads ~2.5 GB of model weights into the volume.

3. Caddy (automatic HTTPS) — `/etc/caddy/Caddyfile`, with DNS `mix.example.com` → the VPS:

   ```caddyfile
   mix.example.com {
       encode gzip
       request_body {
           max_size 1600MB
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

5. Disk: each job keeps its originals and the MP3 (~2.4 MB per minute at 320 kbps);
   each analysed song caches stems (~4 × 40 MB WAV for a 4-minute song). Clean old
   `jobs/` directories with a cron job if needed (`find /var/lib/docker/volumes/djai-data/_data/djai/jobs -maxdepth 1 -mtime +30 -exec rm -rf {} +`).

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

So a first 10-song mix is roughly 30–80 minutes locally (20–60 with MVSEP);
a mix of songs that were all analysed before only needs the render, about
5–10 minutes. The first-ever job adds the model downloads. 8 GB RAM fits
whisper + HTDemucs for one song at a time; very long sets (> 25 songs) may need
more memory during rendering.
