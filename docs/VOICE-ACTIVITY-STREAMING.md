# Full-recording voice activity: next adapter contract

Status: the separate `veracity_streaming.py` adapter and `veracity_activity_worker.py` implement this contract. The original short probe remains bounded to 30 seconds. Twenty-one focused streaming/worker checks passed in 9.98 seconds; the integrated suite passed 901 tests in 111.20 seconds, exit 0, and the 216.55525-second guarded whole-song run completed in 27.015 seconds at 234.160 MiB peak sampled RSS with complete frame and final identity verification. The completed 22-source diagnostic shows both improved positive coverage and guitar false passes, so production gate selection remains unresolved.

## Keep the original frame clock

The reviewed model consumes magnitude-spectrum context and emits one score per STFT frame. On the canonical 22,050 Hz waveform, frame k is centered at k × 315 samples (k/70 seconds). The complete source has 1 + floor(N/315) frames. Its last center can equal the source duration. Preserve frame centers explicitly; they are model sample locations, not independently verified onset/offset boundaries.

Compute one canonical source and preserve its sample count/hash. Do not independently decode, normalize, reflect or zero-pad each musical passage. That would make a voice decision near a processing seam depend on where the software split the file.

## Required context for a chunk

For output frame indexes [i, j), retain spectrum indexes i−57 through j+56. Spectrum indexes within the full recording must come from actual source context; only indexes outside the complete spectrum timeline receive the author's zero spectrum padding. The network's convolution contracts this input by 114 frames, yielding exactly j−i outputs.

Each spectrum frame k uses the 1,024-sample periodic Hann window centered at k × 315. A bounded implementation can read the necessary contiguous waveform span, apply the same reflection as the centered STFT only at the true recording edges, then compute the local transform without new centering. Reading a chunk with `center=True` and reflecting its own ends is not equivalent. Zero waveform padding is also not the author's zero spectrum padding before mel/log.

Preserve exact custom mel arithmetic, log floor, saved BN statistics and eval mode. The supplied first-convolution weight projection is per kernel, not per-recording mean normalization. No chunk-dependent normalization may be added.

## Smoothing and interval views

The author's 56-frame upper median needs 28 score positions to the left and 27 to the right. Smooth with neighboring raw scores across internal chunk seams. Replicate only at the real score-sequence ends. Retain raw logits/scores, smoothed scores and the fixed diagnostic threshold as separate data.

A display can derive bins from adjacent frame centers, but must name this as a display convention. A terminal frame at the source duration has no positive-length following bin. Its handling in whole-clip versus passage queries must be explicit. Never silently create out-of-track or zero-length activity intervals.

## Relationship to lyric gating

Keep dedicated voice evidence separate from general AudioSet sound scores. PANN's .2 gate and the dedicated detector's author-selected .51 threshold are different operating policies; the numbers are not interchangeable or jointly calibrated probabilities. A future gate adapter must identify its model, target label, threshold, temporal rule and missing-evidence behavior explicitly. It must not fabricate a PANN `vocal_score` or instrumental classification from the dedicated detector.

Record whether a lyric decoder was skipped, invoked with empty accepted output, failed, or returned candidate text. A low voice score does not establish instrumental audio, authentic acapella, intelligible lyrics or absence of human voice. Retain conflicting evidence and uncertainty. The silence shortcut, if applied, must be separate from the detector's raw result.

## Required implementation checks

- Compare bounded-stream and complete-input spectra/logits/scores on identical finite arrays, including an impulse or vocal-like signal spanning every seam.
- Test exact-hop lengths, partial final hops, shortest supported sources and real global edges. Validate complete frame accounting with no duplicates or gaps.
- Compare full and streaming 56-frame upper-median results, including threshold equality and short sequences.
- Preserve exact source/model/code identities; detect changes during streaming.
- Exercise worker deadlines and measured peak memory on a longer known source before changing full-song limits.
- Test positive voice, voice-like instrument and silence controls separately. Synthetic numerical parity does not establish vocal accuracy.

No production default or full-recording accuracy claim follows from this design. The current 22-source dedicated-detector diagnostic remains a separate, frozen development evaluation.
