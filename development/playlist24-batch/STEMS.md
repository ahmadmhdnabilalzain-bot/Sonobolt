# Completed-job stem acquisition

`download_stems.py` acquires a single already completed MVSEP SW63 six-stem job
on Ubicloud. It makes no provider submission, account change, purchase, model
installation, audio transcode, analysis request or Git mutation. Acquisition
remains separate from the saved-stem analysis/render adapter.

Inputs are a private complete `status=done` JSON response, the authorized saved
original's local path/SHA-256/byte count, playlist order and a new private output
directory. No API key or other credential is accepted. No raw URL, job hash,
tag, original filename or provider string is logged.

The actual caller supplies `provider.py`'s private per-song `01/DONE.json`
through `30/DONE.json`, whose typed projection contains `order`,
`source_sha256`, `source_bytes`, `source_header`, `status`, `input_url`,
`outputs`, `charge`, and the two false download/native-clock flags. Order,
source hash/bytes and the returned original's header must match. The seven
lowercase output records each contain only `url`, `bytes` and `format=mp3`.
The accepted-job basename is privately derived from `input_url` to validate
all role paths; no excluded raw tags/body/job field is required. Full raw
completed JSON remains supported for the independently saved known fixture.

The response must contain a returned original URL under the fixed HTTPS
`de2.mvsep.com/storage/temp` origin, with its filename equal to the returned
job hash and its shard consistent with that hash. The six actual role rows are
vocals, bass, drums, guitar, piano and other; an optional seventh Instrum row is
recognized but not acquired. Each stem URL must use the exact same job's
`storage/processed` path and its corresponding `_bs6stem_mt_0_ROLE.mp3` suffix.
Unknown/duplicate roles, missing rows, changed hosts, credentials, ports, query
parameters, encoded paths and redirects refuse. Only the primary `url` fields
are used; provider download names and UI metadata are never path authorities.

Before cloud downloads, the local authorized original must match the supplied
complete identity. The returned provider original downloads first and must
match that exact SHA-256 and byte count before a stem is downloaded. This binds
the provider job to the right recording independently of filenames and tags.
Each subsequent role's complete saved bytes must match its declared count and
receive a recorded SHA-256. No locally fabricated or zero stem is constructed.
Silent instruments can still be genuine provider outputs; purity is not inferred.

All requests use the fixed HTTPS origin without credentials, environment proxies,
redirect following or automatic retries. Each file is bounded to 20 MiB; the
seven acquired files have a 140 MiB cap and a checked 300-second allowance under
the outer cloud resource supervisor. Files and reports are exclusively created
with mode0600 inside a new mode0700 private directory. Partial files remain
private on refusal and never become an accepted manifest.

The existing same-folder `intake.py` bounded ffprobe header helper inspects each
fully downloaded file on Ubicloud. Channel count must match the source; header
duration may differ by at most100ms for MP3 encoder metadata. Each saved native
sample rate is preserved. The provider may return44.1kHz stems for a48kHz source;
this is reported as `sample_rate_mismatch_observed`, with the source and all six
stem rates recorded. It is not grounds for acquisition refusal or permission to
alter any saved bytes.

This is explicitly **not decoded sample-clock alignment** or common-clock
normalization. Both flags remain false even when headers have equal rates. A
separate downstream analysis admission must establish a shared decoded timeline
and verify any explicit normalization. The acquisition adapter performs no
padding, cropping or resampling. Header inspection adds no processing to music.

`PRIVATE-LOCAL-STEMS.json` contains local paths and identities for the next stage;
keep it and all seven MP3s out of logs, Git and report artifacts. Only
`STEMS-RESULT.json` is suitable for a compact report artifact: role, size, SHA-256,
header measurements and explicit limits, with no path or URL. A source/stem
acquisition pass does not establish clean separation, vocal entry, donor choice,
musical quality or a completed intro/outro.

Pure seams are `completed_files`, `approved_url` and an injected downloader
opener. Cloud tests can inject `native_header` and `download` to verify call order
and input-preservation checks. No target code or media processing should run on
the laptop.
