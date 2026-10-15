# Serial MVSEP provider acquisition

This cloud-only client submits the thirty already admitted originals to the
existing MVSEP account, serially. The default first pilot creates **at most one
job**. It captures typed private result links; it does not download output
audio, perform separation locally, analyze a track, render an intro/outro or
claim listening quality. Originals are uploaded unchanged, with ordinal-only
upload names. There is no clip, sample-rate conversion or audio processing.

## Command and dependencies

```text
python development/playlist24-batch/provider.py \
  --local-manifest PRIVATE_INTAKE_ROOT/PRIVATE-LOCAL-INPUTS.json \
  --intake-result PRIVATE_INTAKE_ROOT/INTAKE-RESULT.json \
  --work-root PRIVATE_PERSISTENT_PROVIDER_ROOT \
  --max-new-jobs 1 --max-poll-seconds 300
```

`MVSEP_API_KEY` is environment-only. Outer whitespace is stripped once; missing
or internally whitespace-containing keys refuse. No key is a CLI argument,
saved field, stdout value or exception string. Use pinned `requests==2.34.2`
and the reviewed sibling `intake.py`; ffprobe is required only to repeat header
admission before a new upload. The original workflow process-tree guard must
enforce 600 seconds, 3072 MiB and the existing CPU policy. This client adds no
resource allowance and performs no model installation.

Private local/input manifests must be the complete exact-order thirty-item
intake outputs. Each source must remain an absolute, non-symlink file in that
intake's `inputs/` directory with its ordinal/hash filename. Public and private
hash/header records must agree. Before a new POST, complete bytes are rehashed
and bounded ffprobe header facts must exactly reproduce intake. The exact
admitted bytes are held in memory for multipart upload, preventing a later
filesystem change from changing those upload bytes. Header duration is not a
decoded native sample-clock measurement.

## Fixed service and cost contract

Only HTTPS `de2.mvsep.com` is used. Allowed routes are GET `/api/app/user`, GET
`/api/app/algorithms`, GET `/api/separation/get`, and POST
`/api/separation/create`. Environment proxies, redirect following and HTTP
retries are disabled. JSON is bounded to 2 MiB with duplicate/non-finite literal
refusal; private record reads are bounded to 128 KiB. Transport errors never
include server text, key, URL or request details in the public report.

The existing account must report successful authentication, enabled existing
credit use, sufficient finite balance and an empty queue before each new job.
The public algorithm list must admit exactly model63 with orientation0 and
price coefficient1. No toggle, purchase, preset, alternate model, mirror1 or
fallback exists. Submission fields are exactly `sep_type="63"`,
`output_format="0"`, `is_demo="0"`, API token and binary `audiofile`; no additional
options are sent. Output0 is the documented 320 kbps MP3 format.

The published formula is `max(1, floor(duration_seconds / 60))` for coefficient1.
Each full input must cost at most six credits: at the conservative $10/600 pack
rate this is at most US$0.10 per song. For example 380 seconds costs six credits;
420 seconds costs seven and refuses **before POST**. No credits are purchased.
The account's enabled flag is observed, never changed. A balance snapshot is
saved before submission and after creation/terminal GET. Any observed debit
outside zero..planned, or a terminal debit unequal to the exact plan, stops
further submissions. This is conservative account-balance accounting, not an
independent itemized billing statement; unrelated account activity can cause a
refusal. Use this client alone while the serial batch runs.

Primary contracts: [MVSEP API](https://mvsep.com/en/full_api), including
algorithm pricing, create, result and account fields; [credit packs](https://mvsep.com/en/credits).
Root's actual read-only account probe established the available balance and
enabled state; the client rechecks those live instead of hardcoding them.

## Durable once-only submission and GET-only resume

The same persistent private work root is mandatory for every continuation.
Linux `flock` gives one process ownership of that root and is automatically
released on process death. Per ordinal, `INTENT.json` is exclusively written,
file-fsynced and directory-fsynced **before** the one POST. It records source
hash/extent, account-before snapshot, fixed plan and the explicit possibility
that the POST happened. An incomplete/invalid intent is a stop condition too.

Only a valid successful response hash permits exclusive durable `ACCEPTED.json`.
That handle is saved before subsequent account or result checks. If the POST
times out, an HTTP error or malformed response occurs, the process dies, or an
accepted record is incomplete, do not resubmit. The existing intent blocks the
ordinal and therefore the next ordinal. Preserve the work root for authorized
manual reconciliation; this source has no history-based guess or automatic
retry. Never switch to a fresh root to evade an unresolved intent.

With a complete intent plus accepted handle, a continuation uses GET only;
`--max-new-jobs 0` prevents any new creation. Pending states remain pending and
block the next ordinal. Polling has a shared 300-second maximum by default,
five-second spacing and bounded HTTP calls; a final in-flight GET can extend
callback accounting by its existing 30-second request timeout. The hard outer
600-second guard remains authoritative. No queue-time fit is promised. Failed,
expired, unavailable or unrecognized states stop without automatic replay.

`ACCOUNT-AFTER-CREATE.json` and numbered terminal-account snapshots are saved
before debit-policy refusals. Poll observations are exclusive numbered files.
`DONE.json` is created only after an admitted completed result and exact terminal
balance delta. A previous done ordinal is skipped on later runs; original
failure evidence is retained. At most `--max-new-jobs` new POSTs occur in one
invocation, and there is no new ordinal while the current job is unresolved.

## Observed completed-result schema and private boundary

The supplied known completed-job metadata was inspected without downloading
audio. Its documented envelope is `success=true`, `status="done"`, `data` with
the exact algorithm label `BS Roformer SW (vocals, bass, drums, guitar, piano,
other)` and `output_format="mp3 (320 kbps)"`. `data.files` contains the six named
stems plus `Instrum`, an auxiliary instrumental result. The client accepts that
seven-role set once each, validates positive integer byte extents, and keeps
only role, bytes, MP3 format and vetted URL. No arbitrary tags, messages,
download filenames, unknown keys or response body is persisted.

Input URLs must be HTTPS de2 storage/temp, and output URLs storage/processed,
with a two-hex-digit shared folder and the exact accepted job basename plus
the observed model/role suffix. Queries, ports, credentials, fragments, encoded
paths, alternate origins and unexpected role paths refuse. The job hash and
these URLs are private capabilities. The code contains no original job handle.

**Keep the entire provider work root in a private, access-controlled artifact**
when a cloud continuation needs it. Do not publish its INTENT/ACCEPTED/POLL/DONE
records or private manifest. The machine-readable stdout summary is redacted:
only ordinal, original SHA-256, typed state, new-POST boolean and numeric budget
facts. It contains no original filename, local path, job hash, URL or credential.

`known_job_pending_GET_resume_only` means a saved live handle, not completion.
`selected_jobs_acquired` or `all30_provider_jobs_acquired` means typed completed
provider metadata, not downloaded/hashed audio. Returned MP3 bodies, native
geometry, alignment and listening quality remain unverified. Keep those scope
limits explicit before any later input/output acquisition or analysis stage.

This source proposal and independent software controls require guarded cloud
execution. No local target/API/audio/model execution is part of preparation.
