# Build 15 — local lyric model resource checks and a new comparison cohort

## Checkpoint status

The prequantized turbo model has completed one bounded local resource probe. The 36-job matched comparison is complete: turbo improved this small singing/speech cohort but also produced false text on instrumental controls when forced to decode. Neither result establishes general singing accuracy, Arabic coverage, or completion of the music-understanding engine.

The integrated baseline passed **739 tests in 96.18 seconds**, exit 0. This suite preceded the new INT8 installer and subsequent profile additions; it is not a claim that those later changes were covered by that full run. The preserved FP16 and new INT8 installer focused suites subsequently passed **21 tests in 0.30 seconds**.

Evidence: [integrated test log](../.runtime/verification/build15-tests.txt).

## Preserved FP16 load failure

The first turbo conversion was acquired and verified successfully, but its bounded worker stopped during model loading at the **system available-memory floor**. Its measured peak RSS was **1,624.09 MiB**, elapsed time **7.562 seconds**, and final freeze verification passed. It did not reach the 3 GiB RSS ceiling. The original artifact, manifest, and loader remain preserved; the failed evaluation also retains its frozen source-code evidence.

This failure distinguishes an intact checkpoint from a usable local runtime. No unchanged retry or relaxation of the guards was used.

Evidence: [FP16 resource result](../benchmarks/turbo-resource-probe/evaluation-3a739fe748fd427baad24d4596a67f08/results.json) and [original setup](TURBO-LOCAL-SETUP.md).

## Separate prequantized artifact

A distinct publisher INT8 conversion was installed under `models/whisper-large-v3-turbo-int8/`. Its six files total **817,839,047 bytes**. The **814,054,531-byte** checkpoint and all small assets matched their pinned publisher identities. Its own config/tokenizer/vocabulary audit verified the expected 128-mel frontend and **100 language tokens**, including Arabic and Japanese. Vocabulary availability is not transcription accuracy.

The offline loader returns the model and its verified manifest, requests CPU INT8 with two threads and one worker, and prohibits implicit downloads. No dependency changes were required.

Evidence: [INT8 manifest](../models/whisper-large-v3-turbo-int8/manifest.json), [setup and focused tests](TURBO-INT8-LOCAL-SETUP.md), and [publisher readiness audit](TURBO-INT8-READINESS.md).

## Successful INT8 resource probe

The new artifact completed the bounded probe on the already-known **22.15-second PJS song** under the existing guards:

| Measurement | Observed result |
|---|---:|
| Worker elapsed time | 35.875 seconds |
| Peak RSS | 1,467.90234375 MiB |
| Model loading | 3.4511 seconds |
| Decoder stage | 28.623 seconds |
| Runtime compute type | `int8_float32` |
| Detected language | `ja` |
| Accepted segments | 3 |
| Final freeze verified | true |

This establishes feasibility for this bounded input under the observed system conditions. It does not establish feasibility for every track length or system-memory state, and the already-used source is not held-out accuracy evidence. The prequantized artifact's success does not prove a precise allocation-level cause for the earlier failure.

Evidence: [INT8 resource result](../benchmarks/turbo-int8-resource-probe/evaluation-ff712ff3a3624a2592060d4a022c8ba0/results.json).

## Frozen six-pair PJS cohort

The completed comparison uses **pjs025, pjs069, pjs066, pjs015, pjs056, and pjs083**, each with song and speech recordings. Selection was fixed without prediction access using seed `DJAI-PJS-validation-v1`, SHA-256 ordering, and a 30-second maximum for each paired WAV. It excludes the previous six sentence IDs and normalized duplicate source sentences.

The manifest preserves source hashes, WAV metadata, original Japanese script, publisher readings, phonemes, and original annotations. Text references are independent publisher source sentences, not human verification of every performed omission or repetition. No word-timing reference is claimed. The six sentence pairs are the grouping unit; multiple backends do not create independent observations, and the cohort remains within the same corpus and performer context.

Evidence: [frozen selection](../benchmarks/pjs-validation/selection-frozen.json) and [prepared audio/reference manifest](../benchmarks/pjs-validation/selection.json).

## Completed forced-decoding comparison

The matched comparison runs **18 cases across two backends**, or 36 jobs: twelve paired Japanese song/speech recordings plus six reused instrumental/silence controls, each decoded with small INT8 and prequantized turbo. Its code, models, sources, policies, and evaluation rules were frozen before predictions. Protocol SHA-256: `c3b6cf2738712b33c3897c8262538a78018e0789342422bd57bf36c996f5a6e0`. Report resource failures, gated or empty outputs, language hypotheses, and case-level raw and normalized character error rates alongside paired summaries. Earlier developmental cases must remain separate.

All 36 jobs completed with no truncation and final frozen identities verified. With outer vocal/silence gates bypassed, normalized character errors were:

| Cases | Small INT8 | Prequantized turbo |
|---|---:|---:|
| Six Japanese songs | 157/187 (83.96%) | 33/187 (17.65%) |
| Six paired speech recordings | 33/187 (17.65%) | 20/187 (10.70%) |
| Six negative controls producing text | 0/6 | 4/6 |

All four turbo false-text cases were guitar recordings, totaling 45 characters; both silence controls were empty. These forced-control outcomes are **not the full production false-positive rate**. All six singing cases improved; one speech case regressed despite the aggregate improvement. Small/turbo maximum worker RSS was 705.19/1601.80 MiB; summed worker elapsed time was 222.609/618.452 seconds. See [complete comparison and evidence](../benchmarks/pjs-turbo-comparison/RESULTS.md).

The original result and all protocol-bound source files are preserved, along with a separately hashed coverage-aware summary. Optional production integration and full-gate replay are documented below. Production lyric gates and defaults have not been promoted on the basis of this experiment. Universal language support, reliable singing transcription, instrument-role understanding, and autonomous high-quality DJ mixing remain unfinished.


## Production integration and final integrated check

The optional prequantized backend is integrated into `transcribe` and `analyze --lyrics`, with default base and original gates preserved. Bounded shared CT2 output projection, source/model/derived-audio stability and vocal-evidence validation are covered by **852 tests passed in 105.66 seconds**, exit 0. Log: `.runtime/verification/build15-integrated-tests.txt`.

The subsequent twelve-case production replay completed with no failures: all six songs retained exact forced-decoder text (33/187 normalized errors), all four guitars were gate-skipped, and both silence controls were silent. Maximum lyric-worker RSS was 1639.773 MiB. See [production-gate evidence](../benchmarks/turbo-production-gates/RESULTS.md). This is not broad vocal recall or a population false-positive estimate; previously measured vocal-classifier weaknesses remain. The first saved lyric result also attached successfully to a fresh, contract-validated analyzer report.

Source-bound word-overlap observations and coverage-aware comparison summaries are included in this integrated check. The separately prepared Jam-ALT accompanied-song pilot is next; no claim of four-language lexical accuracy follows from its vocable-containing line selection.
