# Failed incoming deck: exact-block EOF investigation

## Reproduction (one authorized render)

Candidate `5e48e77d238f88b1cb19251a8feaa57984b7b70f38ec97462ab46081d90af276` failed in incoming deck preparation. The outgoing `deck-a.wav` was already present. Source: Kevin_MacLeod_-_Vibe_Ace.ogg, mono Vorbis at 22,050 Hz, 61.458866 seconds. Source SHA256 `6c23aed3dd5aa57f2b1652ecab68d15d9b82ad257f54e639eb2880ca09bc118a` was unchanged after reproduction.

Cue 18.274104 seconds, input duration 9.798821 seconds, tempo 1.2171430385491104. End 28.072925 seconds is safely within the source. Identical existing FFmpeg filters (only logging verbosity changed) returned exit 0 but produced 351,888 stereo 44,100 Hz frames instead of 355,035: **short by 3,147 frames / 71.360544ms**. The existing 50 ms guard correctly rejected this. Recorded elapsed time including metadata probing was 0.953 seconds; this is wall-clock work, not signal-processing latency.

Artifacts: `benchmarks/deck-failure-diagnostic/result.json`, `raw.wav`, `ffmpeg.log`. Original failed and successful transitions remain untouched. No renderer/deck code or guard changed.

## Likely precise cause: final-block flush omission

The bundled binary reports FFmpeg 9.0.1. Its [matching tagged rubberband filter source](https://raw.githubusercontent.com/FFmpeg/FFmpeg/n9.0.1/libavfilter/af_rubberband.c) uses fixed `s->nb_samples` input blocks. `rubberband_process(..., s->eof)` is called only while processing a returned input frame (lines86–117). `activate()` consumes a block, acknowledges EOF, calls `filter_frame` only if a frame was returned, then directly signals downstream EOF (lines149–163). If the final complete block is consumed before EOF is known, the next activation can see EOF without any frame and omit a final Rubber Band processing call.

The failed duration rounds to 216,064 native samples, exactly 211*1024. The two successful nearby candidates round to 216,576 and 218,624 native samples, both leaving 512 modulo 1024. This is strong evidence consistent with exact-block EOF/flush behavior. The actual `rubberband_get_samples_required` value was not instrumented; this remains a source-supported causal hypothesis rather than a proven internal trace.

[Rubber Band integration notes](https://breakfastquay.com/rubberband/integration.html) explain variable local input/output rates and the need to handle processor output availability; a requested tempo does not imply every processing block emits its exact ratio immediately.

## Safe next diagnostic, not yet executed

After root releases the heavy slot, test an explicit **one-native-sample zero tail before RubberBand**, recording that padding separately while retaining original requested duration, original output-frame target and unchanged 50 ms guard. A tiny partial final input frame may trigger the existing final-processing path without hiding 71 ms of lost output behind added output silence. This is a hypothesis to verify; do not deploy it without actual frame/timing checks, including exact-block and neighboring non-block durations. An upstream or direct-library final flush would be a more general fix.

Canonical 44,100Hz preprocessing alone is not a proven fix: doubling 216,064 still preserves divisibility by typical block sizes. It may change processing behavior but needs separate evidence. Do not loosen the guard or add 71 ms of output padding merely to pass the contract.

## Frozen A/B protocol (not yet executed)

Prepared `scripts/diagnose_deck_eof.py` and `benchmarks/deck-eof-ab/protocol.json` while the ASR agent owns the heavy slot. Five cases are frozen: the failing real cue, one previously successful real cue, and synthetic native lengths with remainders 0, 1 and 1023 modulo 1024. Each receives original filtering and exactly one native zero sample via `apad=pad_len=1` immediately before Rubber Band. The 1023 case tests whether a fixed +1 workaround can create the same exact-block condition it aims to avoid.

A separate unstretched trim measures the actual native decoded sample count/rate for each case. All variants retain the original requested target frame count and unchanged 2205-frame guard. Raw outputs, exact commands, logs and source/output hashes are retained; no post-output padding or trim is applied by the experiment. Synthetic controls use the same deterministic tone/transient prefix, differing only in requested source length.

Run only after root releases the heavy slot: `python scripts/diagnose_deck_eof.py --run`. Freezing the protocol performed no decoding, synthesis or rendering. This experiment does not modify production code or original recordings.

## Executed A/B result

Run `evaluation-b59b044736ff4de9965cc92aa83a2df4` completed all five cases and ten variants, exit0, in8.54seconds shell wall time. Unstretched trims confirmed actual native counts rather than relying on duration rounding. All inputs were22,050Hz; errors below refer to44,100Hz stereo output.

| Case | Actual native frames | Native N mod1024 | Target output | Original raw/error | +1 native zero raw/error |
|---|---:|---:|---:|---:|---:|
| Failed real cue |216064|0|355035|351888 /-3147|355036 /+1|
| Successful real cue |216576|512|356470|356470 /0|356472 /+2|
| Synthetic mod0 |216064|0|355035|351950 /-3085|355036 /+1|
| Synthetic mod1 |216065|1|355036|355036 /0|355038 /+2|
| Synthetic mod1023 |217087|1023|356716|356716 /0|353572 /-3144|

The counterexample is decisive: unconditional+1 padding **creates a71.29ms shortfall** in the initially correct mod1023 case. It must not be promoted as a general fix. The failed real cue and mod0 control improve to a one-output-sample surplus, strongly supporting exact-block EOF behavior. Output lengths alone do not prove preserved internal timing or sound quality.

The experiment applied no final trimming/padding. A later production correction would need to report the one-input-sample marker separately and retain the original target/2205-frame guard. A narrow fallback could preserve all successful unpadded outputs and only retry a verified complete native input after an original short-output guard failure; it must still pass the unchanged guard and independent timing/pulse tests. Do not hard-code modulo1024 for arbitrary sample rates/engines without obtaining the actual Rubber Band processing requirement. A direct, correctly finalized offline/library path is the more general design.

Final verification matched protocol, script, FFmpeg executable, all real/synthetic source hashes, and all ten output/log hashes. Real sources and original failed/successful artifacts remain unchanged. Full measurements: `benchmarks/deck-eof-ab/evaluation-b59b044736ff4de9965cc92aa83a2df4/results.json`; log: `.runtime/verification/deck-eof-ab-run.txt`. No production edits or guard relaxation occurred.

## Bounded production recovery and replay

After review, `prepare_deck` now preserves its original first decode and retries **once only** when tempo is not1 and the nonempty raw output is short by more than2205frames. Empty output, overlong output, tempo1 and already-valid output never trigger a retry. The recovery appends exactly one native zero sample before RubberBand; it retains the original requested target and original50ms guard. A retry outside that guard still fails. Source hashes are checked before each attempt and before/during publication.

`decode_recovery` provenance records attempt count, initial raw frames/error, retry raw frames/error, native padding count, method and unchanged guard. The final existing tail correction still records actual padding/trimming independently. This is bounded recovery, not a universal EOF flush fix or a timing-quality guarantee.

All five frozen cases were replayed through real `prepare_deck`: **5/5 succeeded**. Failed real cue recovered from-3147 to+1 raw output frames; synthetic exact-block case recovered from-3085 to+1. Both published the original target with exactly one output sample trimmed. The three originally successful cases did not retry and were sample-for-sample identical to their previous unpadded outputs, including the dangerous1023-remainder countercase. Every source hash was unchanged. Replay: `benchmarks/deck-eof-ab/production-replay-ca4e807599c5424e9339debb173967b9/results.json`.

Focused tests additionally exercise exact50ms acceptance, failed short/overlong retry rejection, initially overlong/empty/no-tempo cases with no retry, and source mutation blocking the second attempt. No jobs/audio/CLI code was changed.

### Final diagnostic refinements and independent pulse control

Fixed the cue-range error text to ASCII `0.8-1.25` using explicit UTF-8 I/O. Guard-rejection exceptions now retain expected, initial and retry frame counts and native padding count. The five-case replay hash predates these error-message-only changes; it must not be described as the final code hash. Final focused verification: **27 tests passed in 6.75 seconds**. Related diagnostic script/doc/test files were checked for common mojibake markers; none found.

Over the common prefix between the initial short decode and recovered published output, failed-real-cue maximum absolute difference was0.0002358630 and RMS difference0.0000003987161 across351,888frames. Synthetic mod0 maximum difference was0.0009975843 and RMS difference0.000001702800 across351,950frames. These tiny but nonzero differences do not establish timing preservation.

A separate frozen exact-block Gaussian-carrier pulse control reused the existing `evaluate_rendered_pulses.py` measurement function and its unchanged20ms operational gate (221-sample mean-square envelope,80ms search radius,0.0001 minimum peak RMS). Native source length216,064 at22,050Hz triggered recovery: initial deficit3149outputframes, retry surplus1, published original355,035frame target. All15 known prepared pulse peaks were detected; maximum timing error was **6.802721ms**, passing the pre-existing gate. The source hash was unchanged. This establishes only the specified synthetic pulse configuration, not general musical timing or quality.

Final-code pulse evidence: `benchmarks/deck-eof-ab/recovery-pulse-control/results.json` (includes final deck implementation hash and frozen protocol); prefix comparison: `benchmarks/deck-eof-ab/production-replay-ca4e807599c5424e9339debb173967b9/prefix-comparison.json`.
