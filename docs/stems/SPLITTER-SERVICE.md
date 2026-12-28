# The splitter service

Code: `src/djai/lean/splitter_service/`; image: `deploy/splitter/Dockerfile`. Not yet run on a graphics card with this
recipe.

Per song, from Mega53 alone (the owner's choice, DJAI-626): **the song** (the upload, never changed), **instrumental**
(the song less the vocal head) and **beat_bass** (the song less the vocals and the melody). The service returns
`instrumental.wav` and `beat_bass.wav`, so song - instrumental = vocals and instrumental - beat_bass = melody. When the
report's `gain_db` is below 0, apply that gain to the song first. Melody, drums and bass are not delivered.

Recipe: `clean_hits_floor` (`recipes.py`): the melody is the song less vocals, drums/percussion and bass, with the hits
the beat heads hold lowered, never below the held sound. `residual` (no lowering) is kept for comparison. Audio over two
minutes is split in pieces that cross-fade and still add up. It reads 51 heads (host memory about 85 MB per head for 4
minutes of one piece).

## Limits

- **Short, sharp melody notes can be lost** (known, open). Where the melody is itself what sounds at the drum "hits"
  (plucked strings: oud, qanun, guitar), the recipe can take some of it. One of seven comparison songs
  lost (melody SDR 7.3 to 5.9 and 6.5 dB); one of the same seven gained a lot (11.5 to 14.5).
- **Tried and rejected, 28 December 2026:** (1) keeping sounds whose narrow partials ring on after the hit: helped only
  very short notes that no head knows (made-up sound, -1.3 to -0.4 dB) and let 2-4 dB more snare and darbuka through;
  "a pitched head rises with it" did about nothing. (2) Cleaning only when the drums head measures too quiet (its
  least-squares gain k against the song less vocals and bass): the losing song had k 2.21 and was cleaned anyway, the
  gaining song had k 1.00 and was not. A high k means "drums head too quiet" or "melody moves with the drums", and it
  cannot tell which.
- When the drums head itself holds melody notes, plain subtraction already loses them.

## Start

    docker build -f deploy/splitter/Dockerfile -t sonobolt-splitter .
    docker run --rm --gpus all -e SPLITTER_KEY -p 127.0.0.1:8000:8000 sonobolt-splitter

**`SPLITTER_KEY` is a secret** (24 characters or more). Set it in the host's secret store or environment; never in the
image, the repository, a command line that is logged, or a URL. Every request sends `Authorization: Bearer <key>`.
Put TLS in front of the service. The image holds the weights: do not publish it.

| Request | What |
|---|---|
| `POST /jobs` (body = the audio file) | whole song; `?windows=0-25,60-85` for parts of it, in seconds. Answers `{"id"}` |
| `POST /jobs?stems=1` | also `measuring/` vocals, melody, raw drums and bass: for our own engine, not for customers |
| `GET /jobs/{id}` | `receiving`, `queued`, `running`, `done` or `failed`, and the report |
| `GET /jobs/{id}/parts` | zip of 24-bit 44.1 kHz WAV files |
| `DELETE /jobs/{id}` | forget the job and its files |
| `GET /health` | `loading`, `ready` or `broken` |

Accepted: wav, mp3, flac, ogg, m4a, aac, aiff. If a file would pass -1 dBTP, both are lowered by one gain, given
in the report.

## From our own code

`djai.lean.splitter_service.client.split_song(source, out)` writes `instrumental`, `beat_bass`, `drums`, `bass`, `other`
and `vocals` WAVs. With `DJAI_SPLITTER_URL` (https) and `DJAI_SPLITTER_KEY` set it uses the server, otherwise it splits
in process with the weights in `DJAI_STEM_WEIGHTS`.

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
