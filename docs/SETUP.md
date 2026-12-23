# Setting up a new machine

From zero to a working development environment for the engine (code name DJAI, product Sonobolt): Windows with Git Bash, or Linux. The commands follow what CI does (`.github/workflows/lean-tests.yml`), so a green local run means the same as a green CI run. Section 10 says exactly what was run to check this page and what was not.

What you get: the engine importable, `ruff` and the unit tests runnable, ffmpeg with rubberband on `PATH`, the folders the helper scripts expect. What you do not get from Git: model weights, the owner's test songs, analysis results and rendered mixes. Sections 5 to 8 say where those come from.

## 1. Prerequisites

| Tool | Version | Why |
|---|---|---|
| Git | any recent | clone |
| Python | **3.11** | `pyproject.toml` allows `>=3.11,<3.13`, but `constraints-lean.txt` says it holds exact versions "on Python 3.11" and CI uses 3.11 |
| ffmpeg and ffprobe | any build **with the `rubberband` filter** | the code calls plain `ffmpeg` from `PATH` (`src/djai/lean/audio_io.py`, `stretch.py`); tempo changes use `-af rubberband=...` |
| GitHub CLI `gh` | any | only to download the private test songs (section 6) |
| Git Bash (Windows) | from Git for Windows | the helper scripts are bash |

Windows: Python 3.11 from `winget install Python.Python.3.11` or `uv python install 3.11`. If `python` opens the Microsoft Store, that is the Windows app alias; use the full path to the interpreter or set `PYTHON=...` for `setup.sh`. ffmpeg: download an "essentials" build from <https://www.gyan.dev/ffmpeg/builds/> (it includes rubberband) and put `ffmpeg.exe` and `ffprobe.exe` in `<LEAN_ROOT>\bin`.

Linux (Debian or Ubuntu, as in CI): `sudo apt-get install -y ffmpeg libsndfile1` (Debian's ffmpeg is built with librubberband). Check with `ffmpeg -hide_banner -filters | grep rubberband`.

## 2. Clone and run the setup script

```sh
git clone https://github.com/ahmadmhdnabilalzain-bot/Sonobolt.git
cd Sonobolt
bash tools/local/setup.sh            # LEAN_ROOT defaults to $HOME/djai-lean; or: bash tools/local/setup.sh /path/you/like
```

`tools/local/setup.sh` is idempotent. It: finds Python 3.11 (`PYTHON=/path/to/python` overrides), creates `<LEAN_ROOT>/.venv`, installs packages with the same two `pip install` commands CI uses and the same `constraints-lean.txt`, checks ffmpeg and its rubberband filter, creates `work/` and `hf-cache/` folders, writes `<LEAN_ROOT>/local.env` (the clone's `PYTHONPATH`), and prints what is still manual. `SKIP_TORCH=1` skips the CPU torch step (about 200 MB; the stem model code needs it, the other tests do not).

`LEAN_ROOT` ("lean root") is the folder holding `.venv`, `work/`, `hf-cache/` and `bin/`. On the owner's PC it is `C:\Users\Opera\Projects\DJAI-lean`; elsewhere pick anything outside the clone.

### The same thing by hand

```sh
python3.11 -m venv .venv                       # Windows Git Bash: .venv/Scripts/python.exe and .venv/Scripts/pip.exe
. .venv/bin/activate                           # Windows Git Bash: . .venv/Scripts/activate
pip install -c constraints-lean.txt numpy scipy librosa soundfile soxr pyloudnorm matplotlib pytest fastapi uvicorn python-multipart httpx ruff
pip install -c constraints-lean.txt --index-url https://download.pytorch.org/whl/cpu --extra-index-url https://pypi.org/simple torch einops rotary-embedding-torch pyyaml packaging
```

The README suggests `pip install -c constraints-lean.txt -e .` instead; that also works, but it is not what CI runs, so this page uses the CI commands and `PYTHONPATH=src`.

## 3. Check it works

```sh
export PYTHONPATH=src                          # CI sets exactly this
ruff check src/djai/lean
python -m pytest -q tests/test_lean_grid.py tests/test_lean_fx.py -p no:cacheprovider
```

**Test tiers (DJAI-338).** `lean-tests.yml` has two tiers. The required check is the job `test`: the fast tier, `pytest -m "not slow"` with xdist (`-n auto`), plus ruff, on every PR and push to main; target 10 minutes or less on `ubuntu-latest`. Tests that take more than about 5 s (measured with `--durations`, not guessed) carry `@pytest.mark.slow` (registered in `pyproject.toml`). The job `test-full` (not required, red on failure) runs everything, slow tests and the browser end-to-end included, on push to main, nightly (02:17 UTC) and by hand (`workflow_dispatch`); on PRs the browser end-to-end runs as `site-e2e`, beside `test`. Locally: `python -m pytest -n auto -m "not slow" tests` for the fast tier, no `-m` for everything. A new test that takes more than 5 s must be marked slow.

## 4. Environment variables

`tools/local/env.sh` sets the first block for the helper scripts (`. tools/local/env.sh`, after `export DJ=<LEAN_ROOT>`). The second block is read by `src/`.

| Variable | Meaning | Default / note |
|---|---|---|
| `DJ` | lean root for the helper scripts | PC path in `env.sh`; set it yourself elsewhere |
| `PYTHONPATH` | where `djai` is imported from | `<clone>/src` (written to `local.env` by `setup.sh`) |
| `PYTHONUTF8=1` | UTF-8 text on Windows | set by `env.sh` |
| `HF_HOME` | Hugging Face cache (HTDemucs, audiobox-aesthetics, faster-whisper) | `$DJ/hf-cache` |
| `OMP_NUM_THREADS`, `MKL_NUM_THREADS` | CPU threads | 8 in `env.sh` (the owner's CPU); lower on a small machine |
| `NUMBA_CACHE_DIR` | numba cache | per-shell folder under `$DJ/numba-cache` |
| `DJAI_WORK` | work folder used by `djai.lean.music.validate` | `.` unless set; `$DJ/work` in `env.sh` |
| `DJAI_SOUND_LIB` | sound library root (`fills.py`) | `$DJ/work/sounds/lib` in `env.sh` |
| `DJAI_STEM_WEIGHTS` | folder with the four stem-model files | `~/.cache/djai/stem_weights` |
| `DJAI_STEM_DEVICE` | `cuda` or `cpu` | GPU if torch sees one |
| `DJAI_STEM_CPU_RATE` | CPU minutes per audio minute used for time limits | module constant |
| `DJAI_PANNS_DIR`, `DJAI_EARS_PYLIB`, `AUDIOBOX_CKPT` | optional model and asset locations for genre and the learned ears | unset |
| `DJAI_AUDIOBOX_DIR` | the hear perception layer (`hear perceive/judge/stems`): Audiobox Aesthetics `model.safetensors` (415 MB, CC-BY-4.0, sha256 a5a3c241..., from huggingface.co/facebook/audiobox-aesthetics) plus a `manifest.json` of SHA-256; code `audiobox_aesthetics==0.0.4` installed `--no-deps` into `DJAI_EARS_PYLIB` | unset (perception fields are reported as unavailable) |
| `DJAI_CLAP_DIR` | the hear text-to-sound layer (`hear match/rank/find --in/ab`, calibrated `describe`, the CLAP head of `realness`): LAION `larger_clap_general` at Hub revision 16c8cc3, `model.safetensors` (776 MB, card licence apache-2.0, sha256 c3d0e564...) with `config.json`, `preprocessor_config.json`, `vocab.json`, `merges.txt`, `README.md` and a `manifest.json` written by `python -m djai.lean.hear.clap manifest DIR`; run in plain numpy, no torch; the pickle on main is not used | `models/laion-larger-clap-general` (unset: text-to-sound fields are reported as unavailable) |
| `DJAI_LYRICS_REF` | `on` (default) / `off`: allow the LRCLIB reference-lyrics request (title, artist, duration only; text stays in the job work dir, never in the record, logs or Git); `off` = transcribed words only (`lyrics_ref.py`) | on |
| `DJAI_LYRICS_REF_TIMEOUT_S` | per-request timeout of that lookup; failure or timeout falls back to ASR-only | 15 |
| `DJAI_BUILD_SHA` | commit recorded in the manifest of an image built without git | falls back to the checkout's commit |
| `DJAI_DATA`, `DJAI_PUBLIC_URL`, `DJAI_SITE_URL`, `DJAI_LEGAL_DIR`, `DJAI_ADMIN_TOKEN`, `DJAI_ALLOWED_ORIGINS`, `DJAI_TRUST_PROXY`, `DJAI_DEV_AUTH` | web app: data folder (`./djai-data`), links in emails, marketing site origin, legal documents folder (`docs/legal`), admin token, CORS origins, proxy trust, development sign-in (refused in production) | see `web/settings.py` and `deploy/README.md` |
| `DJAI_PRODUCTION`, `DJAI_OPERATOR_ADDRESS`, `DJAI_OPERATOR_ADDRESS_AR`, `DJAI_HOSTING_PROVIDER`, `DJAI_SERVER_COUNTRY`, `DJAI_EMAIL_PROVIDER`, `DJAI_EMAIL_PROVIDER_COUNTRY`, `DJAI_SWAP_ENCRYPTED`, `DJAI_AUDIT_EMAIL` | `DJAI_PRODUCTION=1` refuses to start without the owner's facts and working mail, scanner, country check and payment keys (`web/app.py`) | unset in development |
| `DJAI_MAX_MINUTES`, `DJAI_MAX_SONG_MINUTES`, `DJAI_MAX_UPLOAD_MB`, `DJAI_MAX_TOTAL_MB`, `DJAI_MAX_FILES`, `DJAI_MAX_QUEUE`, `DJAI_JOBS_PER_HOUR`, `DJAI_JOB_STALL_S`, `DJAI_MAX_JOB_AGE_HOURS`, `DJAI_MIN_FREE_GB`, `DJAI_CHECKOUT_MINUTES` | order and queue limits (`web/settings.py`) | order length cap 240 minutes (4 h; the owner's 8 h target is DJAI-138, open), song 15 minutes, upload 100 MB |
| `DJAI_RETENTION_HOURS`, `DJAI_MAIL_HOLD_HOURS`, `DJAI_CLEANUP_INTERVAL_S`, `DJAI_KEEP_INTERMEDIATE`, `DJAI_IP_SALT` | retention and deletion (`web/retention.py`) | retention 24 h; a mix waits at most 72 h for its email |
| `DJAI_MIX_STYLE` | how the app builds a mix: `djedit`, or `groove` (each song at one exact tempo with its own 8-bar intro; keep it off for customers until the owner has approved the mixes) | `djedit` |
| `DJAI_QUALITY_CHECK`, `DJAI_HOLD_REJECTED`, `DJAI_HOLD_UNCHECKED`, `DJAI_REVISE_ROUNDS` | the critic gate and what happens to a rejected or unchecked mix | gate on, both holds on, 0 revision rounds |
| `DJAI_SMTP_HOST`, `DJAI_SMTP_PORT`, `DJAI_SMTP_USER`, `DJAI_SMTP_PASSWORD`, `DJAI_MAIL_FROM`, `DJAI_MAIL_REPLY_TO`, `DJAI_MAIL_DRYRUN` | mail (`web/mail.py`); `DJAI_MAIL_DRYRUN=<file>` appends messages to a file and sends nothing (tests) | port 587; secrets go in the deployment, never in Git |
| `DJAI_STRIPE_SECRET_KEY`, `DJAI_STRIPE_WEBHOOK_SECRET` | card payments; a live key is required in production (`web/payments.py`) | unset |
| `DJAI_CLAMD` | `host:port` or absolute socket path of the clamd that scans every upload for malware (`web/avscan.py`) | unset: uploads are not scanned, logged once; required in production |
| `DJAI_BEHIND_CLOUDFLARE`, `DJAI_GEOIP_DB`, `DJAI_SERVICE_AREA` | country check for the service area (`web/geo.py`) | area `AE` |
| `DJAI_ALLOWED_COUNTRIES` | who may open the app at all (see "UAE-only access" below) | unset: everyone |
| `DJAI_ANALYTICS` | echoed to the site through `/api/config` | off |
| `DJAI_STEMS_BACKEND`, `MVSEP_ENABLED`, `MVSEP_API_KEY`, `MVSEP_ORIGIN`, `MVSEP_MAX_USD_PER_SONG` | stem backend choice; the paid MVSEP route is off unless enabled | `local` unless an MVSEP key is set |

The variable names above come from `grep os.environ src/`. Never put values for the secret ones in a file in the repository.

### UAE-only access

`DJAI_ALLOWED_COUNTRIES=AE` opens the web app to visitors in the UAE only (`web/country_gate.py`, DJAI-473). It takes
two-letter codes, comma-separated; anything else stops the start (`UAE` is not a code). Leave it unset for development
and tests. A production start without it logs one warning and serves everyone.

* **What is covered:** every page, API route, upload, download and file. A refused visitor gets status 403: a short
  English and Arabic page, or JSON under `/api/`.
* **What stays open:** `/health`, `/api/health` and `/api/stripe/webhook` (`EXEMPT_PATHS`).
* **What the host must also set:** `DJAI_TRUST_PROXY=1` behind a proxy, and one country source, the same as for orders:
  `DJAI_GEOIP_DB` (the image carries the table) or `DJAI_BEHIND_CLOUDFLARE=1` when Cloudflare proxies the app. With
  neither, or an unreadable table, everyone is refused.
* **Seeing why:** each refusal is a `country_blocked` log line with `reason` = `other_country`, `unknown_country` or
  `lookup_failed`. With the GeoIP table an address it does not list counts as `other_country`.
* **After deploying:** open the site from the UAE, then check the log. To switch it off, unset the variable and restart.

## 5. Stem models

```sh
PYTHONPATH=src python -m djai.lean.stems_local --fetch
```

Downloads the pinned checkpoints and configs (BS-Roformer 4-stem and Mega53 from `github.com/ZFTurbo/Music-Source-Separation-Training` releases, SYH Mel-Band Big v1 from a pinned Hugging Face commit) into `DJAI_STEM_WEIGHTS` (default `~/.cache/djai/stem_weights`), checking each file's SHA-256 and deleting any that does not match. About 3.4 GB (the module's own figure, not re-measured). `python -m djai.lean.stems_local MIX OUT` then separates one file. Needs the torch step of the install. CPU time is set at 30 minutes per audio minute for the default cascade (1.5 times the launch recipe's 20 measured end to end on the owner's CPU; the cascade itself is not yet timed end to end); GPU figures are in `docs/GPU-TEST.md`. The licence position of these weights is the owner's decision: `third_party/bs-roformer/NOTICE.md`.

Other models are fetched by the libraries that use them on first use into `HF_HOME` (the owner's `hf-cache` holds HTDemucs, audiobox-aesthetics and faster-whisper large-v3-turbo).

## 6. Test songs (private draft releases)

The owner's test songs and his MVSEP reference stems are not in Git. They are assets of three **draft** (private) releases of `ahmadmhdnabilalzain-bot/Sonobolt`. You need `gh auth login` as an account with access to the repository; that login is the account owner's action, not something a script does for you. Draft releases are visible to `gh release list` and `gh release view` for such an account; if a tag does not resolve, list them through the API: `gh api repos/ahmadmhdnabilalzain-bot/Sonobolt/releases --jq '.[] | select(.draft) | .tag_name'`.

| Tag | Assets (listed 5 Nov 2026) | Total |
|---|---|---|
| `djai-private-playlist24-inputs-20261015` | 30 MP3s named `NN-<64 hex>.mp3` for NN 01 to 30 (3.2 to 9.4 MB each), `playlist24-inputs.json` (13,539 bytes), `forced-vocal-alignment-input-05-v2.json` (1,679 bytes) | 32 assets, 153,323,496 bytes |
| `djai-private-mvsep-stems-20261104` | `NN-stems.tar` for NN 01 to 24 and 29 (32 to 79 MB each); each tar holds `NN/{drums,bass,guitar,piano,other,vocals}.mp3` | 25 assets, 1,440,030,720 bytes |
| `djai-claude-handover-20261016` | `djai-source-recovery.zip` (37,926,369 bytes), `djai-handover-cleanup-audit.zip` (2,066,212), `djai-handover-final-verification.json` (280,302), `djai-handover-final-content-review.json` (4,690), and 32 `actions-<run id>-<hash>.zip` CI artifact bundles (0.2 MB to 1.8 GB) | 36 assets, 4,793,356,654 bytes |

Fetch (do this only when you need them; the totals above are real):

```sh
R=ahmadmhdnabilalzain-bot/Sonobolt; W=<LEAN_ROOT>/work
gh release download djai-private-playlist24-inputs-20261015 -R $R -p '*.mp3' -p '*.json' -D $W/inputs
# the scripts expect inputs/NN.mp3: drop the hash from the names
cd $W/inputs && for f in [0-9][0-9]-*.mp3; do mv "$f" "${f%%-*}.mp3"; done
gh release download djai-private-mvsep-stems-20261104 -R $R -p '*-stems.tar' -D $W/stems-tar
mkdir -p $W/mvsep && for t in $W/stems-tar/*-stems.tar; do tar -xf "$t" -C $W/mvsep; done     # gives mvsep/NN/*.mp3
gh release download djai-claude-handover-20261016 -R $R -p 'djai-source-recovery.zip' -D <somewhere outside the clone>
```

The handover release is a recovery archive of the October 2026 session (source snapshot, audits and CI artifacts), not needed to run the engine; pull only the small files you need. The release asset names, counts and sizes above were read with `gh release view <tag> -R ... --json assets`; nothing was downloaded to produce this page. The extraction layout was confirmed by listing a tar on the owner's PC (`tar tf work/stems-tar/01-stems.tar`). The `NN.mp3` renaming and the `mvsep/NN` layout are what `analyze_song.sh` and `render_set.sh` assume (`--mvsep-root mvsep`); the PC has 40 inputs (01 to 40), of which 31 to 40 are in none of these releases.

### The owner's own songs for the intro tests (DJAI-386, DJAI-387)

The `stems-batch` RunPod job reads only the private draft release `djai-private-intro-test-inputs` (index `intro-inputs.json`, one asset `NN-<sha12>.<ext>` per song; song id = its number). No existing song release is used. To fill it from a share link, nobody opens GitHub: a session dispatches the workflow `.github/workflows/intro-inputs-fetch.yml` (input `url`; optional `dry_run` lists the audio and uploads nothing). It runs on a GitHub-hosted runner with the workflow's own token, takes ONE OR MANY links in the `url` input (whitespace or newlines between them; each is downloaded in order, a failed one is skipped and named by its number, the run fails only if none gave audio; the links are read from the event file and masked, never printed; Dropbox temporary links `*.dropboxusercontent.com` count as direct files named by the server) of these kinds: a Google Drive file or folder (gdown lists at most 50 files of a folder: send a zip or two folders), Dropbox (shared links and Transfer links `dropbox.com/t/<id>`: `dl=1` first, then the download link inside the page; a zip is unpacked and its subfolders flattened), OneDrive (a file or zip) or a direct https link to a zip or audio file, and keeps audio only (mp3, flac, wav, m4a, aac, ogg, aiff), also from inside zips. WeTransfer links fail with a message (they need a browser session). Numbering and the index are `tools/stemtrain/intro_inputs.py` (the same tool uploads a local folder: `python tools/stemtrain/intro_inputs.py FOLDER --dry-run`); a second run adds only new songs and keeps every earlier number. The log shows counts, names and durations only; audio never goes in Git or in a workflow artifact. A `stems-batch` dispatch is refused with no pod and no spend while the release is empty.

### Intro benchmark songs (PR-0, INTROS-V2 plan 8.4)

Five edge cases, read by address by `python -m djai.lean.intro_bench --inputs <folder> [--fetch]` (refuses in CI; output to a folder outside Git). Release `djai-private-playlist24-inputs-20261015`. The picks come from song titles by the plan's author and are **unverified**; the runner keeps the first candidate that meets the case criterion, otherwise the case is synthetic-only.

| Case | Pick (asset) | Backup |
|---|---|---|
| 1 clean 4/4 house | `30-87184f57f336287374289bb6bee725c1fc6ed61547867dbe9e4aabc0e29426fd.mp3` | `22-931686d67d04e3f60b33bce1e5846f31019aa5e9647a1e6e9d1812a5e36eb37c.mp3` |
| 2 2-beat vocal pickup | `16-2c77520cfa5ff937999a81132a90a6b6aadef3d7b54bcd569d3c2b15f354e169.mp3` | `06-5d31a5ddbff4e4b70b9181941715312f2ed0787b983cc25f5f152468725c1d30.mp3` |
| 3 15 s skit or pad | `05-d0a3cd7fc93187991266b6244c0b408fa0444950fd17179f43a9b196f0f7fb23.mp3` | `27-e050dc7fc9c1764ebe6fd57f6f5b969917bc4d6f5675497ce8a58acc84282e12.mp3` |
| 4 live funk with drift | `26-b242b8f98e34edebca73e1b524a468a44b33f95235e25585ae7002f447deb385.mp3` | `27-e050dc7fc9c1764ebe6fd57f6f5b969917bc4d6f5675497ce8a58acc84282e12.mp3` |
| 5 already has a 16-bar DJ intro | none (synthetic-only) | |

Then analyse and render with the helper scripts: `tools/local/analyze_song.sh 06 mvsep`, `tools/local/render_set.sh myset <worktree folder under $DJ containing src/> 1 06 19 22`.

## 7. What exists only on the owner's PC

Under `C:\Users\Opera\Projects\DJAI-lean\` (sizes from `du -sh`, 5 Nov 2026). None of this is in Git. Treat the PC disk as the only copy of anything marked "no".

| Path | Size | What | In a release? | How to regenerate |
|---|---|---|---|---|
| `work/inputs/` | 198 MB | 40 songs `NN.mp3` | 01 to 30 yes (playlist24 release); 31 to 40 no | section 6; 31 to 40 are not recoverable from the repo (`tools/local/fetch_cc.py` downloads openly licensed songs from the `jamendolyrics/jamendolyrics` dataset, but whether it produced 31 to 40 was not verified) |
| `work/mvsep/`, `work/stems-tar/` | 1.4 GB (tars) | MVSEP reference stems, extracted and as tars | yes (mvsep release, 01 to 24 and 29) | section 6; MVSEP is paid and not allowed for customer songs |
| `work/tracks/` | 16 GB | per-song analysis (`analysis*.json`, beats, structure, ASR, waveform, stems) for 40 songs | no | `tools/local/analyze_song.sh NN [mvsep]` per song (CPU, minutes to tens of minutes each; ASR needs faster-whisper in `hf-cache`). `work/structure_reference.json` and `work/energy_reference.json`, which some steps import, are also PC-only generated data |
| `work/out/` | 14 GB | 162 folders of rendered mixes, critiques, reports, scratch | no | `tools/local/render_set.sh`; mixes depend on the code version, so old ones are not exactly reproducible. `tools/local/clean_sonobolt.py` lists scratch that is safe to delete |
| `work/sounds/lib/` | 519 MB | built sound library (22 category folders) | no | `python -m djai.lean.sounds fetch RAW`, `synth RAW`, `build RAW LIB`, with `RAW` = `work/sounds/raw` (709 MB: `vcsl`, `djai-synth` on the PC); procedure and licences in `docs/SOUND-LIBRARY.md`; set `DJAI_SOUND_LIB` to `LIB` |
| `work/fonts/` | 9.2 MB | 18 font families as static TTFs plus `GOOGLE_FONTS_COMMIT.txt` | no | fetch those family folders from the `google/fonts` repository at the commit named in that file (`bbda7253...`); I did not verify what consumes them (the website and brand work) |
| `hf-cache/` | 3.6 GB | Hugging Face cache: `adefossez/HTDemucs`, `facebook/audiobox-aesthetics`, `mobiuslabsgmbh/faster-whisper-large-v3-turbo` | no | re-downloaded automatically on first use with `HF_HOME` pointing at an empty folder (needs internet) |
| `stemlab/weights/` | 3.9 GB | stem experiment weights: `mega53` 1.6 GB, `bsr4` 503 MB, `kj_melband` 871 MB, `hugescnet` 627 MB, `scnetxl` 205 MB, `bsconformer` 143 MB | no | `mega53` and `bsr4` are exactly what `stems_local --fetch` downloads (section 5; checksums in `docs/stems-lab/BUILD-REPORT.md`); the other four were research candidates, are not used by the product and are not reproducible from this repo |
| `bin/` | small | `ffmpeg.exe`, `ffprobe.exe` (gyan.dev essentials 9.0.1, includes rubberband) | no | section 1 |
| `.venv/` | | Python 3.11.15 environment | no | `tools/local/setup.sh` |

Scripts, text results and the report from `stemlab/` are in `docs/stems-lab/`; the helper scripts are in `tools/local/`.

Website images (10 Nov 2026, `docs/brand/SITE-10.md`): the five site photographs are in Git as graded AVIF and WebP (`site-v3/assets/photos/`); their full-size originals are not, and are re-downloaded from the `image` addresses in `site-v3/assets/photos/photos.json`, then `python3 site-v3/tools/photos.py <folder>` (Pillow 11.3 or later, for AVIF). DJ Zaino's press kit is not in Git or in a release yet; its two photos go into `site-v3/assets/press/` as `zaino-portrait.webp` and `zaino-expo2020.webp`.

## 8. Not covered here

GPU or RunPod work (`tools/qa/gpu_test`, `docs/GPU-TEST.md`), Docker and deployment (`deploy/`), the website, and payments or mail settings. Their set-up needs accounts and secrets that belong to the owner.

## 9. Troubleshooting

- `python` prints "Python was not found; run without arguments to install from the Microsoft Store": that is the Windows app alias. Install Python 3.11 or point `PYTHON` at it.
- `py -3.11` fails with "Unable to create process": the Python launcher has a registry entry for an interpreter that no longer exists. Use the interpreter's full path.
- Tempo or pitch changes fail with "No such filter: 'rubberband'": the ffmpeg build lacks rubberband (section 1).
- `import djai` fails: `PYTHONPATH` must be `<clone>/src` (`export PYTHONPATH=src` from the clone root).

## 10. Verified

Run on **5 Nov 2026** by Claude (agent), on the owner's PC: Windows 11 Pro 10.0.26300, Git Bash, no GPU used.

**What was run**, in a fresh clone of branch `claude/setup-docs-20261105` (commit `ae9c0758`, cloned from the local work tree because the page was not on `main` yet) with an empty lean root:

1. `bash tools/local/setup.sh <empty folder>` with no `PYTHON` variable set: found `python3.11` on `PATH` (Python 3.11.15), created the venv, ran the two CI `pip install` commands with `constraints-lean.txt` (torch `2.15.0+cpu`, 126.6 MB wheel, from the PyTorch CPU index), wrote `local.env`, and printed the manual list. Wall time **4 min 58 s** on a fast connection. With ffmpeg missing from `PATH` it printed the "MISSING" message and still finished with exit code 0.
2. The same command a second time, with the owner's `bin` folder on `PATH`: skipped venv creation and package installation ("already installed for this constraints file"), found ffmpeg and reported `rubberband filter: present`. Idempotent.
3. Resulting versions: numpy 2.4.6, scipy 1.17.1, librosa 0.11.0, numba 0.68.1, soundfile 0.14.0, fastapi 0.162.0, pytest 9.2.0, ruff 0.17.3, torch 2.15.0+cpu. These match `constraints-lean.txt`.
4. With `PYTHONPATH=src` and the venv's tools: `ruff check src/djai/lean` gave **All checks passed**. `pytest -q tests/test_lean_grid.py tests/test_lean_fx.py tests/test_lean_sounds.py tests/test_lean_energy.py` gave **123 passed in 72.5 s**. I chose these four because they are quick and need no models; they exercise grid, effects, the sound library and energy code with synthetic audio only.
5. `python -m djai.lean.stems_local --help` runs (imports torch, shows `--fetch`).
6. `. tools/local/env.sh` with `DJ` set to the fresh root picked up `local.env`: `PYTHONPATH` pointed at the clone, `PY` at the new venv, and `import djai.lean` resolved to the clone's `src`.
7. `shellcheck` 0.11.0 (from the `shellcheck-py` wheel) reports no findings for `tools/local/setup.sh` and `tools/local/env.sh`.
8. Release asset names, counts and sizes in section 6 were read live with `gh release view` (all three tags resolved as drafts for the owner's logged-in account). Sizes under `du` in section 7 were measured the same day.

**Found while testing and fixed in this page:** `python` on this PC is the Microsoft Store alias, and `py -3.11` points at a deleted interpreter; `setup.sh` skips both and found `python3.11`. Both are in the troubleshooting list.

**Not tested**, so treat as unverified:

- **Linux itself.** The Linux steps (apt packages, `bin/python` venv path, `.venv/bin/activate`) are taken from CI (`ubuntu-latest`, `apt-get install ffmpeg`) and `deploy/Dockerfile`; `setup.sh` was only run on Windows.
- **The literal `git clone` from GitHub.** Not possible before this page is merged.
- **The by-hand pip block in section 2**; `setup.sh` runs the same two commands, plus a `pip install --upgrade pip` first.
- **The full test suite** (the long `pytest` line in CI), `tests/test_lean_golden.py` and the web tests: only the four files above were run. The golden test is sensitive to library versions; the constraints file is meant to keep it steady.
- **Model download** (`stems_local --fetch`, 1.9 GB), and any actual stem separation, analysis or render with real songs.
- **Release downloads.** Nothing was downloaded; the `gh release download` commands, the renaming loop and the tar extraction are written from the asset names and one `tar tf` listing on the PC, not executed.
- **GPU, RunPod, Docker, the web app, mail**, and anything that only runs in CI.
- **The PC-only regeneration commands** in section 7 (`sounds fetch/build`, fonts, `analyze_song.sh`, `render_set.sh`): the commands are from the code and docs, not re-run.
