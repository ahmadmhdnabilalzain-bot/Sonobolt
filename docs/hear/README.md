# hear: the engine's ears for an agent (DJAI-298)

`src/djai/lean/hear/` lets code, and through it an agent, find out what music is playing. It takes audio and returns
numbers, the method and limits behind each number, and a short plain-English paragraph. It is our own code, written
after reading earshot (`docs/research/earshot-LESSONS.md`). No audio leaves the machine, no function opens a network
connection, every model is local and manifest-checked, and nothing is installed or downloaded at run time.

Status words used here: **implemented** (code and unit tests on synthetic audio), **measured on these clips** (run on
real audio, numbers reported, nobody listened), **not validated by listening** (everything). Heuristic scores are not
probabilities.

Learned perception (Audiobox Aesthetics, Cnn14), the taste model fitted on the owner's verdicts and the stems view
are in `docs/hear/PERCEPTION.md` (`perceive`, `judge`, `stems`).

The text-to-sound layer (LAION CLAP, our own vocabulary and calibration; `match`, `rank`, `ab`, `find --in`,
`timeline --detail`, the CLAP head of `realness`) and the function-by-function comparison with earshot are in
`docs/hear/PARITY.md`; `docs/hear/SKILL.md` says which command answers which question.

## Use

```sh
python -m djai.lean.hear describe  SONG.mp3                 # JSON on stdout; --text prints only the paragraph
python -m djai.lean.hear timeline  SONG.mp3 --per bar       # or --per seconds --window 4
python -m djai.lean.hear compare   CLIP.wav --refs REF1.wav REF2.wav   # or --refs DIRECTORY
python -m djai.lean.hear realness  CLIP.wav
python -m djai.lean.hear find      "kick drum" A.wav B.wav C.wav
python -m djai.lean.hear find      "a snare hit" --in MIX.wav          # best moments inside one recording, start/end trims
python -m djai.lean.hear match     CLIP.wav "a deep sub bass" --alts "a distorted bass"
python -m djai.lean.hear rank      "a scratch solo" A.wav B.wav C.wav
python -m djai.lean.hear ab        A.wav B.wav --query "a clean kick"
python -m djai.lean.hear timeline  MIX.wav --detail --cut 62.5         # sound events, sections, loudness curve, cue alignment
python -m djai.lean.hear doctor ; python -m djai.lean.hear parity --text
```

Flags on every command: `--text` (paragraph only), `--both` (paragraph, then JSON), `--out FILE`, `--compact`, `--names`
(show file names; off by default, see "Privacy"). In every JSON result `summary` is the first key. `describe` also takes `--no-tags --no-events --no-energy` (faster); `--start/--end` crop.
Exit code 1 and a JSON `{"error": {"code", "message"}}` on bad input.

Python: each function is in its own module and takes a path, an `(array, rate)` pair, or a `Clip`.

```python
from djai.lean.hear.describe import describe
from djai.lean.hear.timeline import timeline
from djai.lean.hear.compare import compare
from djai.lean.hear.realness import realness
from djai.lean.hear.find import find
from djai.lean.hear.api import handle          # one entry point: handle("describe", {"audio": "x.wav"})
```

## What each function returns

Every result has `kind`, `source` (`name` is `clip` unless `names` is set), `unavailable` (list of `{field, why}`),
`methods` (for each field a `method` and `limits` string) and `summary` (the paragraph).

| Function | Main fields | Needs a model? |
|---|---|---|
| `describe` | `tempo` (bpm, alternatives, beats, regularity, bars, downbeat confidence), `key` (key, Camelot, confidence margin), `loudness` (integrated LUFS, loudness range, short-term max, true peak, sample peak, RMS), `dynamics` (crest, peak-to-loudness, clipped share), `balance` (eight bands sub to air with level, share and status present/weak/empty; `empty_bands`; `bandwidth_hz`; `spectral_centre_hz`), `stereo`, `noise_floor`, `sound_classes` (family scores and top AudioSet labels), `vocals`, `genre` (engine rules, mix-based), `energy` (engine model, confidence), `notable_events` | Tagger for `sound_classes`, `vocals` and the tag part of `genre` |
| `timeline` | `windows` per bar or per N seconds (start, end, bar, LUFS, relative energy 0 to 1, low end level, spectral centre, onsets per second, silent flag, loudest and empty bands, and with the tagger `playing` families and `vocals` score), `events` (`silence`, `break`, `drop`, `bass_in`, `build`, `vocal_in`, `vocal_out`, each with `evidence`) | Tagger for `playing`, `vocals`, vocal events |
| `compare` | `differences` (biggest first, each with `words`, e.g. "Ours sits 3.5 octaves lower in spectral centre (88 Hz against 1.0 kHz in the references)"), `per_reference` (spectral-shape distance in dB, embedding cosine), `typicality`, `key` relation, `statistics` | Cnn14 only for the embedding cosine and the vocal share |
| `realness` | `synthetic_likeness` 0 to 1 (fitted score squashed to 0..1, **a heuristic, not a probability**; see `realness_weights.json` for data, held-out results and limits), `verdict` (reads as code-made, mixed or cannot tell, reads as recorded, silent), `indicators` (value, unit, direction, vote, weight, note), `not_measured` | No |
| `find` | `results` ranked, `route` (`audioset-vocabulary` or `embedding:<backend>`), `matched_classes`, `unmatched_words` | Tagger, or a registered embedding backend |

### What is missing when a model is absent

`classes.available()` says whether torch and the Cnn14 checkpoint (manifest-checked, `models/panns-cnn14` or
`DJAI_PANNS_DIR`, see `docs/SETUP.md`) are usable. If not: `describe` leaves out `sound_classes`, `vocals` and the
tags in `genre` (the genre then comes from rhythm and tempo alone); `timeline` leaves out `playing`, `vocals` and the
vocal events; `compare` leaves out the embedding cosine and the vocal share; `find` returns `available: false` with
the reason. Each omission is named under `unavailable`. Nothing else changes.

## Measured on these clips (real audio, 16 Nov 2026, CPU, no listening)

Two clips from the session's uploads, neither committed: a 5 minute 90s hip-hop mix and a 2.5 minute scratch
freestyle. No torch here, so no tagger.

- `describe` on the mix (38 s wall time, of which energy model about 10 s): tempo about 98 BPM (alternatives 49 and
  197), key A minor, margin 0.08, -19.8 LUFS, true peak -2.9 dBTP, loudness range 4.5 LU, crest 18.9 dB, genre family
  hip_hop (next rnb, pop), breaks and drops at 2:16/2:24, 4:04/4:08 and a break at 5:04. The hip-hop reading agrees with
  the clip's title. Whether the tempo, key and event times are right was not checked by ear.
- `describe` on the scratch freestyle (21 s): about 159 BPM (could be felt as 80), -11.9 LUFS, true peak +0.7 dBTP
  (a lossy decode), hip_hop.
- `compare`: the freestyle against three 40 s cuts of the mix: 5.8 LU louder, 18 BPM slower, wider loudness range,
  0.6 octaves lower spectral centre, and key clash (1A against 7A).
- `realness` on a hip-hop segment: index 0.47, "mixed or cannot tell". Honest reading: sampled hip-hop is made
  partly in code, so the heuristic cannot say much. Its noise-floor indicator was not readable because the music
  never goes quiet.

## What is implemented and tested

62 tests (`tests/test_lean_hear.py`, `tests/test_lean_hear_models.py`), all on synthetic audio (sine, noise, click
track, silence, a built song with a break and a drop, a copied loop) and a stand-in tagger. They check, among
other things: loudness against the reference BS.1770 meter and +6.02 dB per doubled amplitude; empty bands named for a
sine; tempo of click tracks; the break and drop of a built song found within one bar; vocal in and out with a stand-in
tagger; "3.5 octaves lower" for an 88 Hz tone against 1 kHz tones; code-made reading for a tone and a click track; a
copied loop caught by exact repetition; manifest, hash and licence refusal; stable error codes; file names never in the
output.

The text-to-sound layer has 40 more offline tests (`tests/test_lean_hear_parity.py`): vocabulary, calibration maths,
the numpy CLAP building blocks (front end, window partition and shift mask, tokenizer, safetensors reader), match, rank, ab,
moments with edge snapping, onset refinement, sections, cue alignment, the realness fusion, the corpus splits and the
parity gate, all with a toy word-vector backend instead of the real model. The real model was checked against an
independent export of the same weights while it was written; the figures it produced are in `docs/hear/PARITY.md`.

Not run anywhere yet: the real Cnn14 path (`classes.Cnn14Embedder`, tag windows on real songs), because this
workspace has no torch and no checkpoint. That code reuses `lean/tagger.py`'s own trunk and is covered only through a
stand-in model.

## Privacy and limits

- No network. No audio, titles, file names or paths in any output: a file's name appears only with `names=True`
  (CLI `--names`). Error messages carry no file name or path. The paragraph and numbers are safe to hand to a text
  language model; never hand it the audio (`docs/listener/RESEARCH.md`).
- Input limit: 30 minutes of audio per call; stereo 44.1 kHz in memory (about 210 MB for 10 minutes).
- Speed (CPU, measured): a 5 minute song is about 40 s for `describe`; `timeline` about 3 s on a 2.5 minute song
  without the tagger. The tagger adds roughly one Cnn14 pass per window (not measured here).
- Weights: never committed (DJAI-037). `models.verify_dir` refuses a model folder unless its `manifest.json` lists a
  commercial-use licence and every required file's size and SHA-256 match.

## Planned HTTP endpoint (not built; do not add to the web app yet)

One authenticated route, thin over `hear.api.handle`:

```
POST /v1/hear/{op}          op = describe | timeline | compare | realness | find
Authorization: Bearer <agent API token>          (per agent; stored hashed; revocable; rate limited)
Content-Type: multipart/form-data
  audio     file, required for describe, timeline, compare (the clip), realness
  refs[]    files, compare only (at most 50)
  clips[]   files, find only
  params    JSON object: the same keys as the Python call (per, window_s, tags, start, end, top, text, ...)
200  application/json   the result dict
400  {"error": {"code": "bad_audio" | "bad_request" | "unknown_parameter" | "unknown_op", "message": "..."}}
401/403  missing or bad token       413  upload over the size limit       429  rate limit       500  internal
```

Rules for the route: keep uploads in a private temp directory and delete it in a `finally`; never log audio, paths or
file names; do not accept `names` (the route gives every upload an opaque name); run one job per token at a time and
time out after a fixed limit; keep the Cnn14 model loaded in the worker process so calls do not pay a cold start;
return only what `handle` returns. The route belongs in `lean/web/` when the owner asks for it.

## Not built yet

- Free-text `find` is built (CLAP, see PARITY.md). Its numbers are for constructed probes, kit one-shots and plain signals
  only; nobody has measured it on labelled music events.
- A neural beat and downbeat tracker: `hear` uses librosa beats and a low-band vote, so bar edges can be a beat off.
  The engine's Beat This! grid is better when torch and its weights are present.
- Calibration against listener ratings: energy and event thresholds are first guesses. The realness weights are fitted
  (`realness_weights.json`) on 32 recorded sources and 50 renders of one synthesiser; held-out 25 sources: 23 right
  (window accuracy 0.82 to 0.92 over four splits). Needs other synths, other recordings (not only lossy files) and
  AI-generated audio before it means more. Room tail, noise kurtosis and codec traces are reported but weigh nothing.
- Sections (verse, chorus) for the timeline; the engine's `sections` module needs stems and lyrics.
