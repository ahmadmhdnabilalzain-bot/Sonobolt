# Experimental voice activity integration

## Scope

The dedicated detector supplies an additional, source-bound stream of voice scores. The short-clip diagnostic already shows why it cannot simply replace the existing lyric gate: positive coverage and guitar false passes move together. A full-recording implementation must preserve this uncertainty and leave general sound labels and lyric acceptance separate.

The streaming module and worker are installed as `veracity_streaming.py` and `veracity_activity_worker.py`, with an explicit experimental `voice-activity` command. Twenty-one focused checks passed in 9.98 seconds, including global spectrum/logit parity, a 31-second synthetic timeline, input integrity and cancellation. The complete integrated suite passed 901 tests in 111.20 seconds, exit 0; the complete 216.55525-second source then processed in 27.015 seconds at 234.160 MiB peak sampled worker RSS, with all 15,159 frames and final source/model/output identities verified. See [the full-recording resource probe](VERACITY-STREAMING-PROBE.md). These checks do not establish voice accuracy.

## Output contract

Use the distinct evidence kind `dedicated_voice_activity`, source and canonical SHA-256 identities, exact model manifest, implementation fingerprint and recorded configuration. Store raw logits, sigmoid scores and author-smoothed scores separately. Preserve the canonical frame clock with `1 + floor(N/315)` values, centers `k/70` seconds and complete output length checks.

The author threshold is a diagnostic policy, strictly greater than 0.51 after the 56-frame upper median. It is not a locally calibrated probability or a classification of the recording as instrumental. Do not turn one above-threshold frame into a claim that all of a lyric window contains speech. Do not fabricate AudioSet/PANN class scores from this evidence.

An exact-hop recording may end on a frame center. That terminal score remains part of the raw model output but has no following positive-duration interval. Passage queries need an explicit interval convention and coverage validation before they can drive a production gate.

## Resource and integrity boundaries

The proposed worker accepts a single recording up to 1,200 seconds, decodes once to mono 22,050 Hz FLOAT and reads bounded windows. It preserves true waveform-edge reflection and real context across internal chunks. Source, canonical audio and model identities are checked before and after inference. The parent job controller retains the process-tree memory budget, deadline and available-memory floor.

The first complete-source probe should use the existing first English full canonical from the frozen Jam-ALT preparation manifest, preserving its original 16 kHz bandwidth. Bind the exact prepared manifest, source identity, all installed source modules, driver, model, runtime and decoder identities before running. This is a resource and complete-timeline check, not a full-song accuracy evaluation. It does not infer voice absence in unannotated parts of the song.

Keep the first resource run serial with a 600-second deadline and 3 GiB process budget. Record failure evidence if it cannot finish; do not silently truncate, weaken memory guards or substitute successful short excerpts for complete-source execution.

## Future transcription policy

Any explicit experimental lyric-gate option must record its detector, threshold, temporal rule and behavior for missing evidence. It must retain whether the decoder was skipped, produced no accepted text, returned candidate text or failed. Existing decoder acceptance checks remain independent from voice detection.

Before adopting such an option as the default, evaluate both omitted real lyrics and hallucinated text on verified controls. The fixed short-clip detector diagnostic alone does not establish that tradeoff. The current default remains unchanged.
