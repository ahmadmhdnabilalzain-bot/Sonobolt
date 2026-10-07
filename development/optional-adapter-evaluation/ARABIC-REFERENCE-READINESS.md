# Arabic reference readiness — exact owned source and remaining singing gap

Checked 7 October 2026. Read-only file/metadata/hash/header review and primary
publisher web verification. No audio acquisition, model inference, dataset API
request, environment change or external message. Only this document was created.

## Decision

The smallest inspected **already owned full Arabic human-vocal recording** is
FLEURS `ar_eg/test` row0, item1993: **8.16seconds / 522298bytes**. It has a
publisher-supplied Arabic-script sentence independent of DJAI's ASR predictions.
It is usable for an explicitly scoped **Arabic read-speech development diagnostic**.
It supplies neither sung lyrics nor independent word/voice timestamps. No
already-owned Arabic singing recording with an independently verified performed
lyric and word-clock reference was found in the inspected benchmark manifests.

Choose this source by smallest full recording/file size among the two owned
Arabic speech cases, before any new prediction; do not select by historic WER.
No new media is necessary for the next bounded speech-only check. The Arabic
singing/timing acceptance gap remains open and cannot be closed by relabeling
speech, recitation, subtitle cues or model-derived alignment.

## Exact immutable source and matched reference

| Field | Selected owned source |
|---|---|
| Full path | `C:\Users\Opera\Projects\DJAI\benchmarks\fleurs-pilot\ar_eg-0.wav` |
| SHA-256, freshly verified | `40d979a6239fc08951f387c671fb5fc46fffdc5df823ed1dbdb809bc75e26620` |
| Bytes, freshly inspected | 522298 |
| Header, read without decoder | RIFF/WAVE format3, mono IEEE float32, 16000Hz, block alignment4 |
| Data geometry | 522240 audio bytes / 130560frames / 8.16seconds |
| Dataset | `google/fleurs` |
| Exact edition | `70bb2e84b976b7e960aa89f1c648e09c59f894dd` |
| Configuration / source split / row | `ar_eg` / `test` / row0 |
| Item / recording family | 1993 / `fleurs-ar_eg-1993` |
| Original publisher filename in saved row | `10019390257075855641.wav` |
| Local split | Development; already inspected and scored historically |
| Reference clocks | None: no line, word, phoneme or activity-boundary annotation |

The full raw publisher sentence, retained in the original row, is:

> تشكلت في المحيط الأطلسي اليوم عاشر عاصفة مُسماة لموسم الأعاصير الأطلسية، العاصفة شبه الاستوائية جيري.

The existing manifest's `reference_text` removes the sentence punctuation but
retains Arabic script and the vowel mark. Preserve both the raw and normalized
fields; normalization must be preregistered independently of predictions. Do
not remove diacritics, merge Arabic letter forms or transliterate silently.

The text/audio association comes from the **same saved publisher row**, not a
song title lookup, lyric website or model prediction. Reference provenance:

- `benchmarks/fleurs-pilot/manifest.json`, SHA-256
  `6a66973feb814f35dab2af8dab718538386ff212c0080322b19d19b66d397e42`.
- `benchmarks/fleurs-pilot/arabic-metadata.json`, SHA-256
  `cf77c5fd21d021aec9eb7eca288169661fa90b8a9a710813d43cca794de5f39a`.
  Its row0 contains item1993,130560samples, original-script text and a cached
  audio URL whose path includes that exact edition. Signed URL expiry is not an
  alternative acquisition authority; use retained bytes, never a stale URL.
- `scripts/fetch_fleurs_pilot.py` shows text and media were obtained from one
  dataset row and audio bytes hashed into the manifest. **Caveat:** its old
  dataset-row request did not explicitly pass the revision; its manifest wrote
  a fixed revision string. The retained actual media URL independently contains
  the same revision and the current publisher card resolves to it. This audit
  relies on that retained row/path evidence, not the hardcoded string alone.
- `benchmarks/veracity-vocals/protocol.json` independently retains this source
  hash/frame geometry and calls it human speech, not singing/exact voice times.

Header and SHA inspection establishes file identity/geometry, not sample
finiteness or a fresh decoding receipt. Those belong to the next guarded run.

The second owned example is a separate family, useful only after the first:

| File | Bytes | Frames / duration | SHA-256 |
|---|---:|---|---|
| `C:\Users\Opera\Projects\DJAI\benchmarks\fleurs-pilot\ar_eg-1.wav` | 906298 | 226560 at16000Hz / 14.16s | `318e95704f15e5050d5f3703172415c5e9d7f83495c3589590e8c4ca8b2628f6` |

Both full files match the recorded hashes. They are float32 cached dataset-viewer
editions; do not claim byte equivalence to an original packaged WAV merely from
matching frame counts. No new conversion/excerpt is needed.

## Primary publisher rights, edition and alignment verification

The [Google publisher card](https://huggingface.co/datasets/google/fleurs)
declares **CC BY4.0**. The successful [raw card route](https://huggingface.co/datasets/google/fleurs/resolve/main/README.md)
resolved to revision`70bb2e84b976b7e960aa89f1c648e09c59f894dd`, matching the retained
row edition. Its `ar_eg` schema lists audio at16000Hz, sample count,
`transcription` and `raw_transcription`; it has no word timestamps. The card
identifies read-speech as its domain and documents multiple recordings per
sentence. Its top-level annotation-origin tags mix expert, crowd and machine
origins; they do not establish independently reviewed timing for this item.
The [authors' paper](https://arxiv.org/abs/2205.12446) describes a multilingual
speech benchmark built from FLoRes; it is not an Arabic song corpus.

The [CC BY4.0 terms](https://creativecommons.org/licenses/by/4.0/) permit copying,
adaptation and commercial use with attribution and change indication. Retain
Google/contributor/FLEURS attribution, the source/edition and license link when
making the authorized private cloud copy; a dataset license does not establish
all unrelated personality/privacy rights. No additional licence restriction was
identified in the inspected publisher card. Do not apply those terms to a
different Arabic song, Commons recording or third-party annotation collection.

This is sufficient publisher permission evidence for reusing these existing
dataset bytes with notices. It is not an exhaustive legal review or a guarantee
of independently checked performed-word accuracy. Direct pinned `blob`/`raw`
card URLs were inaccessible through the web tool; the separate official
`resolve/main` route returned the exact revision above. No media or API endpoint
was requested to bypass those failures.

## Independence and honest measurement limits

- The publisher sentence predates the local ASR run and is independent of that
  run's decoding. FLEURS is read-speech: supplied sentence text can still differ
  from a performed utterance; no new audio/listening audit is asserted.
- `ar_eg` is a dataset configuration, not evidence that this exact formal news
  sentence tests Egyptian dialect, code-switching, singing, melisma, rap, chorus
  repetition, backing voices or accompaniment.
- A source `test` split prevents neither overlap with a different model's
  pretraining nor earlier project inspection. The project labels both files
  development and already has saved ASR/voice results. Upstream overlap with
  Whisper/PANNs/Veracity and new model candidates remains **unknown**.
- Multiple FLEURS recordings of one sentence must share a text-family group;
  the selected row is one family, not multiple independent test cases.
- Whole-utterance original-script WER/CER and detected-language observations can
  be measured. Accepted text, rejected candidate diagnostics and no-attempt
  states must remain separate; no invented reference words on failed decoding.
- Word/line timing error, exact vocal-boundary accuracy and safe word cutting
  cannot be measured from these fields. Forced alignment is a model estimate,
  not an independent reference; never add its output to the reference as truth.
- Prior `result.json` contains scored development results, including WER7/15
  for row0 and14/30 for row1. They are historical receipts, not freshly rerun
  accuracy or release acceptance; do not tune thresholds toward these examples.

## Smallest next bounded evidence-producing step

1. Reuse the unchanged full row0 bytes and original manifests on the guarded
   private cloud host with the retained FLEURS/CC BY4 notice. Bind all copied
   bytes/edition/text hashes before and after the run. No acquisition needed.
2. Freeze a **speech-only** condition before scores. Use the real public
   supervised automatic-analysis route with its one remaining whole-job
   allowance, existing memory/floor guard and actual source identities; no
   language/transcript prompt, ASR gate override or retry resetting the deadline.
3. Require actual decoded/voice/sound/lyric attempts to be reported separately.
   Preserve abstention and rejected decoder text. Compute original-script
   whole-utterance metrics only for actual accepted text with the frozen reference.
   Echo/scratch/chorus decisions do not gain musical authority from this speech
   diagnostic. Do not claim a one-source diagnostic is a usable DJ set test.
4. Keep no-timing and training-overlap limits visible. Word protection tests may
   exercise estimated ASR timestamps, but this file cannot validate them against
   independent ground truth.

## Singing-specific route still conditional

The existing [Arabic singing audit](../../docs/ARABIC-SINGING-REFERENCE-AUDIT.md)
already identifies a small Commons Lebanese choir edition:50s/876765B,
publisher SHA-1`08de5413566bcaa1d8156ed22d20079844ec24c1`, with a separately licensed
Arabic seven-cue SRT. Its exact
[publisher file revision](https://commons.wikimedia.org/w/index.php?title=File:256277_the_sound_side_kids-chorus-singing-lebanese-national-anthem.ogg&oldid=1092754631)
was inaccessible during this bounded refresh; no media was acquired. Its size,
hash and separate CC0 audio/CC BY-SA subtitle conditions are **previous-audit
evidence, not freshly verified metadata**. Arrangement/right applicability and
performed-text/timing review remain unresolved. Seven line subtitles supply no
word-boundary truth. Do not promote it as cleared or aligned merely because the
speech reference above is reusable.

The older [Arab-Andalusian review](../../docs/ARABIC-EVALUATION-READINESS.md)
likewise retains noncommercial audio/repository annotation/edition limitations.
Text-only lyrics corpora, Qur'anic recitation and automatically aligned material
do not close the missing Arabic singing gate. No acquisition, contact or user
coaching is requested here. This scoped task found a ready **owned Arabic speech
reference**, and a still-open **Arabic sung-lyric plus independent-timing gap**.
