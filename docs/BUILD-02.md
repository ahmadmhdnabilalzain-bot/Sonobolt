# Build 02 — evaluated adapters and local rhythm option

Date: 15 September 2026. Engine/schema: 0.2.0.

## Implemented

- B01 foundation: checked adapter evidence, source identity, finite timestamps, uncertainty semantics, model provenance, atomic cache keyed by content, configuration, source code, library versions and decoder binaries.
- Evaluation: reference provenance, recording-family/content split leakage checks, time tolerances, one-to-one event matching, failed/unsupported coverage, positive and negative cases. Predictions cannot serve as reference labels.
- B02 partial: sequential folder analysis, atomic progress ledger, per-file errors, cache-based resume, sampled peak process memory and elapsed time. Memory measurement excludes decoder children and does not enforce a hard RAM budget.
- B03 partial: installed Beat This! small0 CPU inference, estimated beats/downbeats and inter-beat tempo. Explicit setup downloads the model; analysis loads a verified local checkpoint. No meter or groove labels yet.
- HTML downbeat markers, with local tempo intervals in JSON.
- B02 source quality: EBU R128 integrated loudness, loudness range and oversampled true peak, using the local FFmpeg scanner with a decoder deadline. Silence/below-gate loudness is null. Measurements retain native channel interpretation; report values are rounded by FFmpeg to 0.1 LU/dB. This does not perform normalization or modify audio.

## Measured synthetic benchmark

Four 16-second generated recordings: 120/90 BPM pulses, silence and a sustained tone. Beat matching tolerance: 70 ms. Positive macro F1 averages the two pulse cases; negatives are separate. No implicit introduction trimming.

| Method | Positive macro F1 | Negatives passed | Coverage | Failed files |
|---|---:|---:|---:|---:|
| Baseline | 0.9878 | 2/2 | 4/4 | 0 |
| Beat This! small0 | 0.7105 | 2/2 | 4/4 | 0 |

These results establish synthetic behavior only. `auto` retains the baseline pending independent music evaluation. Select the neural model explicitly with `--rhythm-method beat-this`. Downbeat accuracy was not scored here.

Artifacts: [manifest](../benchmarks/synthetic-v1/manifest.json), [baseline result](../benchmarks/synthetic-v1/baseline-result.json), [neural result](../benchmarks/synthetic-v1/beat-this-result.json). Results record the exact implementation fingerprint and resource measurements from their runs.

## Verification and installation

Final verification: **34 tests passed in 20.61 seconds** using Test-DJAI.ps1. Added tests cover timestamp contracts, matching, split leakage, renamed-content cache reuse, cache corruption, configuration invalidation, batch failure continuation, offline missing-model behavior, checkpoint integrity and loudness. An intermediate run exposed a Windows report-name timestamp collision; unique random suffixes fixed it before the final passing run.

Actual four-file folder analysis completed with all files successful. The latest full synthetic demo completed in 6.8 seconds using the default detector and new loudness scan. All 47 installed packages passed dependency compatibility checking. Interactive browser behavior for the added downbeat/loudness display has not been re-exercised; report generation and escaping tests pass.

Actual CPU inference completed the existing 32-second synthetic demo in 17.5 seconds including full analysis and estimated 120 BPM. This is one timing observation. Installed torch/torchaudio 2.8.0 CPU, beat-this 1.1.0, mir_eval 0.8.2 and psutil 7.2.2. The model is 8,451,101 bytes with SHA-256 `6074be2c4d490c5f6101fcc374a1ec72ae93456e23bb6019783b849f5dc7d47b`. This digest records the TLS download; no independent publisher checksum was checked.

Setup-Rhythm.ps1 reproduces CPU package setup and model download. A fresh-machine run of the new script has not been exercised. Earlier footprint figures predate PyTorch.

## Remaining gates

B01 needs independent real-music references and acceptance policies. B02 needs stronger resource scheduling and richer diagnostics. B03 needs music/Arabic evaluation, meter, groove, ambiguity and drift checks. B04–B16 remain planned: no implemented lyrics, vocal classification, instrument recognition, separation or mixing yet. No user listening/annotation is required; independent references must supply that evidence.

Primary sources inspected: [Beat This! publisher repository and license](https://github.com/CPJKU/beat_this), [inference implementation](https://github.com/CPJKU/beat_this/blob/main/beat_this/inference.py). Scoring uses installed mir_eval 0.8.2 maximum one-to-one event matching; its chosen pairing is not claimed to minimize timing error.

Loudness method checked against installed FFmpeg filter help and [FFmpeg's primary filter documentation](https://github.com/FFmpeg/FFmpeg/blob/master/doc/filters.texi) (ebur128 section). Tests use an independently known 6.02 dB gain change and known sine peak, plus silence abstention. This is not a full standards-conformance certification.
