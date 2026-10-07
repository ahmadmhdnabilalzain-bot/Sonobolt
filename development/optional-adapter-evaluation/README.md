# Installed-only optional-adapter execution

This directory contains a bounded cloud execution gate. Its initial authoring did not install packages or run inference. Subsequent private Codespace exercises copied existing assets outside Git and executed the production adapters, as recorded below. Use the existing acquired assets and manifests; missing assets fail explicitly.

## Smallest useful gate

Start with **Basic Pitch only**: its existing ONNX asset is 230,444 bytes and the worker uses the actual CPU ONNX runtime, streaming decode/resampling, bounded activation windows, note postprocessing, production fusion and saved dependency closure. Add CNN6 serially next. Whisper base is larger and its production gate may intentionally skip decoding synthetic tones. Completing its branch therefore does not prove that Whisper executed; the receipt separately reports whether actual decoding was attempted.

| Profile | Existing model/support bytes required | Runtime packages beyond base |
|---|---:|---|
| `notes` | Basic Pitch ONNX 230,444 B plus acquisition manifest | `onnxruntime`, `soxr` |
| `notes-sound` | Above plus CNN6 checkpoint 23,698,321 B, labels 14,675 B, ontology 342,780 B and manifest | Above plus CPU `torch` |
| `notes-sound-lyrics` | Above plus multilingual Whisper base 145,262,807 B and manifest | Above plus `openai-whisper`, `tiktoken` and compatible decoder dependencies |

Read-only local package metadata during planning showed ONNX Runtime 1.30.0, soxr 1.1.0, torch/torchaudio 2.8.0+cpu, openai-whisper 20250625 and tiktoken 0.14.0. This is local inventory, not evidence that a cloud environment has those packages. Package installation is a separate explicit setup step; these scripts never install software or acquire assets.

## Offline inventory

`inventory.py` uses standard-library package metadata and manifest reads; it does not import model runtimes. Without `--hash-assets`, status is only `present_bytes_unverified`. Hash verification streams existing bytes and binds pinned assets; it is not a benchmark or rights-clearance operation.

```bash
python development/optional-adapter-evaluation/inventory.py --profile notes --hash-assets
```

Keep the assets in the established `models/basic-pitch`, `models/panns-cnn6` and `models/whisper-base` locations with their original acquisition manifests and notices. Provision only the selected profile's existing assets into an authorized private execution workspace. Do not commit weights or introduce a new download endpoint into this gate. Basic Pitch's pinned registry includes Apache-2.0 notice/license. Whisper's retained manifest states MIT code and weights. CNN6's retained acquisition manifest is unchanged; the separate [rights review](CNN6-RIGHTS-REVIEW.md) now binds its exact publisher-deposited CC BY 4.0 model-release declaration, MIT code terms and separately attributed AudioSet metadata. Carry those notices with an authorized unchanged asset copy.

## Actual guarded adapter exercise

The driver refuses execution without an actual `run_guarded_check.py` ancestor. The outer guard supplies hard preemption: 600 seconds, 3 GiB process-tree RSS, 256 MiB available-memory floor and 1.5 GiB launch headroom. The production shared analysis budget retains its rendering reserve. Six seconds of deterministic synthetic tones/pulses avoid customer uploads and reference-rights dependencies.

```bash
python scripts/run_guarded_check.py -- \
  python development/optional-adapter-evaluation/evaluate.py --run --profile notes
```

Enable `notes-sound` or `notes-sound-lyrics` only after their assets, packages and resource admission are ready. Model discovery is narrowed by explicit evaluation profile; excluded branches remain recorded as unavailable within that evaluation scope. This is an evaluation adapter subclass, not a changed customer policy. Actual baseline, workers, transcription thresholds, fusion and saved-map/worker/model dependency closure execute unchanged. No synthetic gate override, fake checkpoint or mocked inference is used. Offline library flags are set, but they are not an operating-system network sandbox.

Receipts live under `benchmarks/optional-adapter-evaluation/evaluation-*`: frozen protocol, existing asset identities, selected branch outcomes, actual Whisper-attempt status, saved map/worker receipts and dependency closure. Export only selected JSON and logs, plus the outer guard receipt. WAV fixtures, weight files and compressed activation arrays can remain in the execution workspace. A successful receipt means selected technical paths completed; empty notes, low scores, uncertain language or skipped lyrics never establish instrument/vocal absence.

## Musical evaluation after technical execution

1. **GuitarSet**: reuse already acquired matched recording/JAMS editions and known-error exclusions. The [publisher's version 1.1.0 page](https://zenodo.org/records/3371780) provides audio and aligned pitch/note/chord/beat references and known annotation errors. The local acquisition manifest retains CC-BY-4.0. Basic Pitch lists GuitarSet among training data, so these comparisons remain development measurements, not held-out generalization. The [Basic Pitch publisher](https://github.com/spotify/basic-pitch) describes its audio-to-note scope; it does not provide instrument identity or universal tuning recognition.
2. **PJS**: reuse separately audited original audio plus [manual-label provenance](https://github.com/UtaUtaUtau/pjs-manual-labels). Retain audio and annotation rights separately. Existing CC-BY-SA-4.0 pilot records cover one Japanese singer and paired speech/singing; phoneme labels alone do not supply an independently certified orthographic lyric or word-time reference. Freeze exact editions and paired comparisons before predictions.
3. **Accompanied lyrics**: reuse the existing Jam-ALT excerpt protocol and per-song retained rights, editions and line references. Preserve unspecified license-version and training-overlap limitations. Line timestamps are not word timestamps. Do not inflate excerpt count into independent recording count.
4. **Arabic singing**: the existing [reference audit](../../docs/ARABIC-SINGING-REFERENCE-AUDIT.md) is conditional, not acquisition approval or a closed benchmark. Matched references and rights gaps remain before claiming Arabic quality.

Freeze metrics, abstention accounting, recording-group splits and source identities before any comparison. Report false vocal evidence and missed vocals separately; CNN6's 527-class vocabulary is not proven fine-instrument accuracy. Chorus, maqam, instrument roles and artistic transition quality remain outside this tiny technical gate. Consult the [full acceptance requirements](../../docs/PRODUCT-ACCEPTANCE.md).

## First actual note-only execution

The first cloud profile completed the actual Basic Pitch worker, fusion, saved map and dependency closure on the six-second synthetic fixture. Guard elapsed 20.6941 seconds, peak sampled process-tree RSS 456.746 MiB, minimum available memory 14,462.344 MiB. [Preserved evidence](../../evidence/cloud/2026-10-07/README.md) retains the protocol, closure, results and guard. This establishes actual inference execution; musical accuracy remains unverified.

## Actual sound and singing execution

The `notes-sound` synthetic profile completed both actual CNN6 and Basic Pitch branches, including fusion and saved dependency verification. The outer guard completed in 8.2461 seconds with 503.262 MiB sampled peak tree RSS.

The `notes-sound-lyrics` profile then processed the unchanged full `pjs100` Japanese singing recording described in [REAL-LYRIC-REFERENCE.md](REAL-LYRIC-REFERENCE.md). CNN6, Basic Pitch and Whisper base completed under the unchanged resource guard: 20.1150 seconds, 1,027.309 MiB sampled peak tree RSS and 13,711.238 MiB minimum available memory. The normal production gate admitted actual Whisper decoding without a reference prompt or forced language. Its Japanese language hypothesis scored 0.97796; this is an uncalibrated model score.

Both decoded segments were rejected for `high_no_speech_prob` (0.63173). The accepted segment list is empty and the window is `unintelligible_or_uncertain`. Diagnostic candidate text remains distinct from accepted lyrics. This is actual execution and an abstention on a required singing example, not successful lyric coverage. No thresholds were changed. One previously used recording from one singer does not establish unseen, Arabic, multilingual or accompanied-song accuracy. The evidence directory retains the frozen protocol, model/source identities, closure, decoded diagnostics and guard.
