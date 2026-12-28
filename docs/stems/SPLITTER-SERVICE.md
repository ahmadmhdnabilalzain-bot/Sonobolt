# The splitter service

Three parts that add up to the song and never overlap, from Mega53 alone: **beat_bass** (kick, snare, hats,
percussion, bass), **melody** and **vocals**. Three recipes in `recipes.py`, all starting from the same subtraction: **`residual`** (default), `clean_hits` (then
takes what is still a hit out of the melody) and `clean_hits_floor` (the same, never below the held sound). The default
waits for the owner's choice. `clean_hits_gated` cleans only when the drums head
is clearly too quiet (measured per song), so short melody notes are otherwise left alone. Players that keep drums and bass apart get four files that add up: `drums` = beat_bass
less the bass head, `bass`, `melody`, `vocals`. Audio over two minutes is split in pieces that cross-fade and still add up.
The two hit recipes read 51 heads (host memory about 85 MB per head for 4 minutes of one piece).

## Start

    docker build -f deploy/splitter/Dockerfile -t sonobolt-splitter .
    docker run --rm --gpus all -e SPLITTER_KEY -p 127.0.0.1:8000:8000 sonobolt-splitter

**`SPLITTER_KEY` is a secret** (24 characters or more). Set it in the host's secret store or environment; never in the
image, the repository, a command line that is logged, or a URL. Every request sends `Authorization: Bearer <key>`.
Put TLS in front of the service. The image holds the weights: do not publish it.

| Request | What |
|---|---|
| `POST /jobs` (body = the audio file) | whole song; `?windows=0-25,60-85` for parts of it, in seconds. Answers `{"id"}` |
| `GET /jobs/{id}` | `receiving`, `queued`, `running`, `done` or `failed`, and the report |
| `GET /jobs/{id}/parts` | zip of 24-bit 44.1 kHz WAV files |
| `DELETE /jobs/{id}` | forget the job and its files |
| `GET /health` | `loading`, `ready` or `broken` |

Accepted: wav, mp3, flac, ogg, m4a, aac, aiff. If a part would pass -1 dBTP, all parts are lowered by one gain, given
in the report.

## Environment

| Name | Default | Meaning |
|---|---|---|
| `SPLITTER_KEY` | none: it will not start | the key |
| `PORT` | 8000 | |
| `SPLITTER_WORK` | /tmp/splitter | job files; **emptied at start and stop** |
| `SPLITTER_MAX_BYTES` | 209715200 | largest upload |
| `SPLITTER_MAX_SECONDS` | 900 | longest audio |
| `SPLITTER_MAX_WINDOWS` | 20 | |
| `SPLITTER_MAX_WAITING` | 4 | jobs queued or running; more get "busy" (503) |
| `SPLITTER_MAX_UPLOADS` | 4 | uploads arriving at once |
| `SPLITTER_UPLOAD_SECONDS` | 300 | an upload not complete by then is refused (408) |
| `SPLITTER_MAX_KEPT` | 8 | finished jobs waiting to be collected |
| `SPLITTER_KEEP_SECONDS` | 900 | how long uncollected parts stay |
| `DJAI_STEM_WEIGHTS` | /opt/weights in the image | weights folder |

## What is deleted when

- The upload: when its job ends, done or failed; at once if it is refused, too slow or cut off.
- The parts: after they have been sent once completely (byte ranges are refused; a cut-off download keeps them), or
  15 minutes after the job ended. A `DELETE` while the upload is arriving or the job runs answers 409.
- Everything: when the service stops or starts.
- Logs carry job ids, times and error types. No file names reach the server, and no titles are logged.

## Weights and licence

`mvsep_mega_model_bs_roformer_53_stems_v1.ckpt` (ZFTurbo, release v1.0.21), fetched by pinned address and SHA-256, never
committed. In issue 245 of his repository the author says he released these weights under the **MIT licence**, that he
does not hold copyright in all the training audio, that he gives no legal guarantee or indemnity, and that commercial
use is at your own risk. That is a comment, not a licence file beside the weights. Keep the credit and
`third_party/bs-roformer/NOTICE.md` (with `LICENSE.ZFTurbo` for the model code) with the service.
