# Veracity local resource probe

## Outcome

The pinned CPJKU/veracity checkpoint loaded successfully with CPU `weights_only=True` and exact network-state validation. The guarded worker completed the known 1.51-second English Jam-ALT line with all frozen code/model/source and output hashes verified. This is compatibility/resource evidence, not a new accuracy benchmark.

| Measurement | Observed |
|---|---:|
| Worker elapsed | 4.485 seconds |
| Peak sampled process-tree RSS | 233.051 MiB |
| Decode stage | 0.860 seconds |
| Restricted load and network setup | 0.140 seconds |
| Inference and smoothing | 0.141 seconds |
| Loaded state entries | 54 |
| Total tensor scalars, including buffers/counters | 1,853,833 |
| Output frame centers | 106 |
| Maximum raw sigmoid score | 0.987466 |
| Maximum author-smoothed score | 0.979174 |
| Frames strictly above author threshold 0.51 | 76/106 |

Scores are uncalibrated. The last row is a model decision count, not a count of correctly detected vocal frames; no independent frame labels are scored.

The 16 kHz source was converted with the existing FFmpeg path to 33,296 mono float samples at 22,050 Hz, duration 1.510022676 seconds. Conversion does not restore frequencies absent from the prepared source. Each prediction has 9–57 zero spectrum frames in its 115-frame context because this excerpt is shorter than the complete context. Centered-STFT waveform reflection is separately preserved. No parity with the legacy librosa/resampy `kaiser_best` resampler is claimed.

## Implementation checks

The exact audited source configuration is retained: custom mel arithmetic, natural log floor, saved frequency-normalization statistics, first-convolution kernel mean subtraction with unused bias, time-dilated pooling, unused legacy state entries, and chunk context without internal zero-padding seams. Synthetic checks match the reviewed upstream network operations and current torchaudio magnitude transform; they do not establish equivalence to every numerical behavior of the old runtime. Smoothing uses the author's 56-frame upper median, replicated 28/27-frame edges and strict `> 0.51`.

Sixteen focused tests passed in 4.54 seconds, including the existing 48 kHz decoder test and the new 16→22.05 kHz sample-clock/source-preservation check. The earlier 14-test run passed but emitted the previously known shared temporary-directory cleanup warning; the later run used the project's TEMP/TMP and completed cleanly. No failure was hidden or an unsafe checkpoint loader substituted.

## Frozen artifacts

- Protocol SHA256: `f4863dce3219b1692a831df2658f0f2890508ea19f3df19cd98cf3b04b1f588d`.
- Result: `evaluation-580f47f6a1d641d6b1f9648eea5dcfe4/results.json`, SHA256 `736d3153024086daf0cf1e9cb16eb3f091c8055282d969702638796e3f02f41e`.
- Exact source inventory and copies: `frozen-code/`; all source modules were fixed during this probe.
- Worker trace retains raw logits, sigmoid scores, smoothed scores, frame centers, edge-context counts and canonical identity.
- Acquisition, license and exact configuration are documented in [adapter plan](../../docs/VERACITY-SVD-ADAPTER-PLAN.md).

Next: a separately frozen comparison on the existing eight accompanied vocal clips and six guitar/silence controls. No production gate, model default, interpretation of low scores as absence, or all-language capability is promoted by this single source.
