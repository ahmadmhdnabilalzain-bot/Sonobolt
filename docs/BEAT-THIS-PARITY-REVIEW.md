# Beat This! adapter and frontend parity review

Date: 2026-09-16. Initial scope: read-only inspection of the installed Beat This! 1.1.0 implementation, DJAI's adapter, and one saved GuitarSet prediction. The later bounded frontend experiment is reported separately below. No dependency or default change was made.

## Conclusion

**No tuple-order, missing-sigmoid, frame-rate or log-mel implementation defect was found in the inspected DJAI call path.** DJAI calls the installed `Audio2Beats` implementation directly and consumes its `(beats, downbeats)` return correctly.

There is a **real frontend parity difference**: DJAI first decodes/downmixes/resamples with FFmpeg to 22,050 Hz, whereas the installed upstream file path loads native-rate audio and uses `soxr` when resampling is necessary. The follow-up experiment below measures differences in prepared audio, log-mels and predictions. Native preparation did not repair the questioned recording's half-tempo and dense-downbeat result.

The upstream minimal postprocessor independently detects downbeat peaks, then moves every detected downbeat to its nearest detected beat **without a maximum distance or metrical-spacing constraint**. Consequently, a high fraction of beats marked as downbeats is possible by design. The new cycle observer exposes that behavior; it does not demonstrate a time signature.

## Saved evidence

Recording: `00_BN1-129-Eb_solo_mic.wav`, mono, native 44,100 Hz, duration 22.324399 seconds. [Saved DJAI prediction](../benchmarks/guitarset-pilot/timing-evaluation-4ab6e3665d6a4c25b2852fe786da94f8/00_BN1-129-Eb_solo-beat-this.json).

| Observation | Saved value |
|---|---:|
| Predicted beats | 25 |
| Predicted downbeats | 22 |
| Downbeats exactly coinciding with a predicted beat | 22 |
| Adjacent predicted downbeat cycles | 21 |
| Cycles containing one observed pulse interval | 18 |
| Cycles containing two observed pulse intervals | 3 |
| Median predicted pulse interval | 0.9200000000000008 seconds |
| Median predicted pulse rate | 65.21739130434777 per minute |
| Stored half/double alternatives | 32.609 / 130.435 |

The [existing evaluation record](../benchmarks/guitarset-pilot/timing-evaluation-4ab6e3665d6a4c25b2852fe786da94f8/results.json) has 48 reference beats, 12 reference downbeats and a 129 BPM reference median for this item. At its 70 ms event tolerance, beat F1 is 0.6301369863 and downbeat F1 is 0.2352941176. The predicted pulse rate is approximately half the reference rate. These are replayed historical results, not a fresh inference run.

That reference is a provided template metrical grid, not independent human beat-feel annotation. The pilot recordings share a lead sheet, and its existing overlap record identifies GuitarSet as part of small0's training data while leaving exact recording inclusion unverified. This review does not promote the pilot to held-out accuracy.

Prediction-file SHA-256: `55df794c5c93acde606ec6b684b0c96e1c1a7e2f26f741b473e87b86168ec0c0`.

## Primary installed-source checks

| Concern | Inspection result | Source |
|---|---|---|
| Output tuple order | `Postprocessor.__call__` returns `postp_beat, postp_downbeat`; DJAI assigns `beats, downbeats`. Correct. | [DJAI models.py](../src/djai/models.py), lines 84–101; [installed postprocessor](../.venv/Lib/site-packages/beat_this/model/postprocessor.py), lines 69–83 |
| Logits versus probabilities | The minimal processor peak-picks logits and thresholds at `>0`, equivalent to sigmoid probability `>0.5`. DJAI correctly does not apply a second sigmoid. | Installed postprocessor, lines 85–111 |
| Time conversion | Installed postprocessor divides frame indexes by 50. Installed frontend uses 22,050 Hz / 441-sample hop = 50 frames per second. DJAI retains returned seconds. | Installed postprocessor, lines 24–27 and 125–126; [preprocessing.py](../.venv/Lib/site-packages/beat_this/preprocessing.py), lines 30–39 |
| Log-mel settings | DJAI uses upstream `Audio2Beats` → `Audio2Frames` → `LogMelSpect`; it does not substitute its baseline chroma or spectral features. Settings include FFT 1024, 128 Slaney mel bins, `normalized='frame_length'`, magnitude power 1 and `log1p(1000 * mel)`. | [Installed inference.py](../.venv/Lib/site-packages/beat_this/inference.py), lines 260–313; installed preprocessing, lines 26–59 |
| Checkpoint construction | Upstream reads model hyperparameters from the checkpoint, builds the corresponding model, loads its state dict and calls `.eval()`. DJAI passes the verified small0 file path rather than a mismatched hardcoded architecture. | Installed inference, lines 57–86; DJAI models.py, lines 80–87 |
| Precision and inference mode | DJAI uses CPU and upstream's default `float16=False`; upstream frame inference enters `torch.inference_mode()`. | Installed inference, lines 236–255 and 298–311 |
| Amplitude normalization | DJAI's float PCM route does not add peak/RMS normalization before this call. Upstream also does not introduce per-recording normalization in `signal2spect`; frontend normalization is the installed transform's setting. | [DJAI audio.py](../src/djai/audio.py), lines 95–101 and 214–234; installed inference, lines 269–277 |
| Resampling | **Not bitwise-parity-preserving:** DJAI supplies FFmpeg-resampled 22,050 Hz data; upstream native file input uses `soxr.resample` when native rate differs. The installed frontend therefore skips its own resampler on DJAI input. | DJAI audio.py, lines 99–100; [DJAI engine.py](../src/djai/engine.py), rhythm-selection block; installed inference, lines 269–279 |
| Downbeat projection | Minimal mode moves raw downbeat peaks to the nearest surviving beat, then deduplicates. No distance cap or count-of-pulses constraint is imposed. This explains why identical beat/downbeat timestamps are not independent agreement evidence. | Installed postprocessor, lines 113–136 |

An apparent reversal in the installed `File2File` helper's local variable names does not establish an output-order bug: `Audio2Beats` and the postprocessor return beat-first; `save_beat_tsv` expects beat-first. DJAI does not use that helper. Follow actual values and called function contracts rather than those local names.

The original saved record contains final event times, not raw beat/downbeat logits or pre-projection downbeat positions. It cannot identify which component dominates the failure. The follow-up workers below retain those intermediate values.

## Experiment design from the initial review

1. **Establish identical-input parity.** On one saved recording, feed the same mono 22,050 Hz array and checkpoint into the adapter and installed `Audio2Beats`. Compare final arrays after accounting for DJAI's range filtering, deduplication and six-decimal serialization. This isolates wrapper behavior from waveform preparation.
2. **Compare waveform preparation separately.** Compare DJAI's FFmpeg path with native decoding followed by upstream `soxr` preparation. Measure sample count, timing, amplitude error and log-mel differences before spending an inference run on each. For this mono source, channel downmix is not a possible explanation.
3. **Retain pre-projection evidence.** For the controlled inference comparison, save beat/downbeat logits, raw peak times and downbeat-to-beat snap distances as diagnostic artifacts. Evaluate the same historical event protocol afterward. Do not describe snapped coincidence as independently corroborated downbeats.
4. **Keep processing comparisons explicit.** A DBN comparison is a separate model/decision-policy experiment. The installed DBN constrains counts to `[3,4]` and tempo to 55–215 BPM; enabling it globally would conflict with broad meter/tempo coverage. It must not silently repair every recording by forcing those assumptions.

Do not swap beat/downbeat outputs, insert sigmoid before minimal postprocessing, delete every second prediction, or impose four-pulse cycles based solely on this one result. None is justified by the inspected evidence. The baseline remains the default until an evaluated comparison supports a change.

## Inspected implementation identities

- Installed package metadata: `beat-this` 1.1.0; publisher repository [CPJKU/beat_this](https://github.com/CPJKU/beat_this).
- Verified local checkpoint record: `small0.ckpt`, 8,451,101 bytes; SHA-256 `6074be2c4d490c5f6101fcc374a1ec72ae93456e23bb6019783b849f5dc7d47b` as recorded in [manifest.json](../models/beat-this-small0/manifest.json). This review read the manifest; it did not load the checkpoint tensors.
- Installed `inference.py`: `ccccff4665399b931ebf181b73d264a6ad64fc1fe8acb4d3b950df825c47ce2d`.
- Installed `preprocessing.py`: `5aaeefa811c2fd1340c8a45233af4c2e814720b65c2124e59e78538fed03b3bc`.
- Installed `model/postprocessor.py`: `431d6aeef41a8e9e9e63ee2577e895a5e214e0dbbcd2d505458cdfec02a611ee`.
- DJAI `models.py`: `f88a4db17c53df518c4f6cb1cb5dbcb3ebe7aa45334433aed7d926fedba77858`.
- DJAI `audio.py`: `4bc2365cd4def4b56a8ad50041103e72ba4862f65df3b01093fa7307a0d4ae0e`.

These hashes identify the static files inspected, not completed runtime parity or broad musical accuracy.

## Completed native versus FFmpeg experiment

[Frozen protocol](../benchmarks/guitarset-pilot/frontend-evaluation-d74656fb3be846288165df8c32a9d543/frozen-protocol.json) and [complete results](../benchmarks/guitarset-pilot/frontend-evaluation-d74656fb3be846288165df8c32a9d543/results.json) record **16/16 successful fresh serial workers and 8/8 paired comparisons**. Each frozen GuitarSet clip was processed once per frontend using the same verified small0 checkpoint and unchanged installed minimal postprocessor. Native soundfile mono float64 at 44,100 Hz went through upstream's internal soxr; the other path used existing DJAI FFmpeg mono float32 at 22,050 Hz. Every source was shorter than 30 seconds. Each worker had a 3,072 MiB memory limit and 600-second deadline, with a 256 MiB available-memory launch floor.

| Reference metric | Native / soxr | DJAI FFmpeg |
|---|---:|---:|
| Macro beat F1, 70 ms matching tolerance | 0.664393 | 0.663975 |
| Macro downbeat F1, 70 ms matching tolerance | 0.487569 | 0.504547 |
| Tempo within 4% of reference | 5/8 | 5/8 |
| Tempo within 4%, allowing half or double reference | 7/8 | 7/8 |
| Maximum observed worker process-tree RSS | 335.48 MiB | 326.83 MiB |

The questioned `00_BN1-129-Eb_solo` still produced **25 beats, 22 downbeats and median pulse rate 65.217/min on both paths**. Their event arrays differed slightly, but both interfrontend beat and downbeat F1 were 1.0 at 70 ms. Native preparation produced 25 raw downbeat peaks with a maximum 460 ms snap; FFmpeg produced 23 raw downbeat peaks with a maximum 440 ms snap. Across all eight recordings, a raw downbeat peak was moved as far as **1,000 ms** under either frontend. Seventeen native and sixteen FFmpeg downbeat peaks moved more than 70 ms. These are diagnostics of the installed projection policy, not independently measured musical errors.

Prepared PCM and actual log-mels differed on every pair. Exact final beat arrays matched on only 1/8 pairs; exact downbeat arrays matched on 2/8. Each worker retained prepared PCM, the actual upstream log-mel, raw beat/downbeat logits, pre-snap peak timestamps and every snap offset while delegating the unchanged postprocessor. There was exactly one model inference per worker. The driver also records bidirectional nearest-event offsets and a separate one-to-one event agreement measure; nearest-event offsets alone allow many-to-one matching and are not accuracy scores.

**Decision:** retain the existing frontend/default. This small comparison shows a tiny beat-metric difference and a lower native downbeat macro F1; it does not support a switch or establish why this model misses the intended pulse. The eight recordings are related GuitarSet examples with dataset-level training overlap, and the references are template metrical grids. Results do not establish performance for other genres, instruments or Arabic music. Runtime totals are descriptive because frontend execution order was fixed. Compilation, driver help and lightweight helper checks passed; this experiment did not run the full project suite.
