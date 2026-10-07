# Build 03 working record

## Implemented and measured so far

- B04 supporting separation: torchaudio HDemucs training-only checkpoint, chunked weighted overlap/add, float stereo stems, exact frame counts, source/hash provenance and reconstruction residual. A separate worker has time/RSS/available-memory guards. Generated 2-second tone: 17.8 seconds, 776 MiB peak process-tree RSS. Generated 16-second pulse: 10.3 seconds, 816 MiB. Cold/warm timings differ and are not a performance guarantee. The tone produced vocal leakage; stem energy is explicitly not accepted as voice detection.
- Independent PANNs Cnn6: 2-second original-audio sound evidence, uncalibrated content candidates and 80 instrument labels in the checkpoint's ontology subset. None of oud/qanun/ney/darbuka/riqq is in that subset. All 16 seconds of a pure tone remained uncertain; generated speech had vocal-only candidates over 73.7%, uncertain over 24.6%, silence over 1.8%. These are controlled smoke observations, not calibrated classification results.
- B05 initial Whisper base: 99 model language tokens including Arabic; original-script text, per-30-second language hypotheses, word timing candidates, vocal-evidence gate and unknown/silence handling. Generated English speech recovered its text and used 1,265 MiB in 12.0 seconds. Singing, dialect and code-switch performance remain unverified.
- Combined analyze command can attach matching-source lyric/stem results to the music map, showing provisional sound rows, phrase-seek controls and stem playback controls.
- Latest completed suite at this point: 47 tests passed in 21.81 seconds. Newer provenance changes require the next integrated check.

## Arabic reference pilot

Acquired two FLEURS Arabic test utterances, CC-BY-4.0, as local development diagnostics with original reference transcripts and hashes. Model-training overlap is unknown. English and Spanish acquisition returned HTTP 500 after retries and is recorded as unavailable. [Manifest](../benchmarks/fleurs-pilot/manifest.json), [results](../benchmarks/fleurs-pilot/result.json), [dataset attribution and license](https://huggingface.co/datasets/google/fleurs).

Both utterances were detected as Arabic. Each had 46.67% word error under the documented language-neutral normalization. Character error was 10.59% and 16.41%. This is insufficient evidence for lyric quality and is not a broad Arabic benchmark. Preserve these results when comparing future models.

Browser policy blocked local-file navigation for interactive testing. Do not bypass it. Added UI controls remain interactively unverified; static/report tests are separate evidence.

## Arabic improvement experiment before installation

First small-INT8 comparison attempt failed both recordings at the available-memory floor. The failed results are retained in small-int8-result.json. The next implementation separates vocal evidence into its own worker so its PyTorch allocations are released before CTranslate2 loads; it does not close other applications or relax the floor.

Compare multilingual Whisper small through faster-whisper 1.2.1 with CPU INT8 execution, keeping base as the existing default. Primary converted-model revision: `536b0662742c02347bc0e980a01041f333bce120`. Download approximately 486 MB including model/tokenizer; model.bin is 483,546,902 bytes, publisher LFS SHA-256 `3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671`. [Publisher CPU benchmark](https://github.com/SYSTRAN/faster-whisper) reports 1,477 MB for small INT8 on different hardware; measure this PC under the same 3 GiB worker cap. [Model card](https://huggingface.co/Systran/faster-whisper-small) identifies the OpenAI small conversion and MIT license. The two acquired Arabic clips are development comparisons, not a held-out promotion test.

## B05 candidate before installation

Whisper multilingual base, 74M parameters, official checkpoint HEAD 145,262,807 bytes (~139 MiB). Existing CPU torch reused; openai-whisper 20250625 plus tokenizer dependencies. Publisher lists roughly 1 GB VRAM, not a measurement of this PC's CPU RAM. Use a separate worker with 3 GiB RSS ceiling, 256 MiB available-memory floor and 30-second decoded windows. Initial generated speech test is ~8 seconds; actual inference time and peak RAM to measure. Code and weights are MIT per [publisher README](https://github.com/openai/whisper). Per-window language hypotheses, original-script text and estimated word timing are the initial outputs; singing accuracy, dialects and within-window code-switch detection remain research work.

## Candidate decision before installation

B04 broad separation candidate: torchaudio 2.8 HDEMUCS_HIGH_MUSDB, 44.1 kHz stereo, drums/bass/other/vocals. Existing torch/torchaudio CPU runtime reused. Official model object identifies `models/hdemucs_high_musdbhq_only.pt`. Publisher HEAD reports 334,697,255 bytes (~319 MiB). Additional runtime/storage beyond the weights is dominated by derived float WAVs (~1.35 MiB per second for four stereo 44.1 kHz stems) and temporary decoded audio. Budget one worker, short chunks, no parallel inference. CPU time and peak RAM are unknown until measured here; initial smoke input is 2 seconds, followed by a longer boundary test if successful.

Available system RAM was only 1.65 GiB at inspection, so worker execution needs an available-memory floor and its own RSS/time caps. A resource failure must remain a failure, not a successful empty separation. No other applications are closed.

[Publisher model documentation](https://docs.pytorch.org/audio/2.8/generated/torchaudio.pipelines.HDEMUCS_HIGH_MUSDB.html) says training uses the MUSDB-HQ training set. The PLUS alternative includes its test set and was not selected. Training exclusion for other datasets remains to audit. Four output names do not establish vocal presence, a cappella classification or individual instrument identity.

Code: [torchaudio BSD-2-Clause license](https://github.com/pytorch/audio/blob/v2.8.0/LICENSE); original [Demucs MIT repository](https://github.com/facebookresearch/demucs). Record model source/provenance; this local prototype does not redistribute weights or assert a separate commercial weights license. No annotated corpus downloaded yet.

## Independent vocal/instrument evidence candidate

PANNs Cnn6 checkpoint: publisher lists 23.7 MB, MD5 e25e26b84585b14c7754c91e48efc9be, AudioSet 527-class clip tagging. It is a small CPU candidate for broad sound evidence, independent of stem energy. Initial inference windows: 2 seconds. Runtime/RAM to measure; target under 1 GiB incremental process RAM. No new deep-learning runtime required. [Primary model release](https://zenodo.org/records/3987831), [architecture source](https://github.com/qiuqiangkong/audioset_tagging_cnn/blob/master/pytorch/models.py). Exact-instrument coverage, training overlap, calibration and model-specific commercial terms remain unverified. Scores will stay raw and uncertain; no claim that every listed class is reliably identified.

## Integrated verification after pitch and repetition

Test-DJAI.ps1: 49 passed in 27.75 seconds, exit 0. One preceding run exposed an obsolete capability assertion (not implemented versus available but not selected); the assertion now checks unavailable for unselected analysis. uv pip check: all 67 installed packages compatible. Pitch CLI smoke completed in 5.6 seconds with a new JSON/HTML report. No broad musical accuracy or interactive browser verification is implied.
