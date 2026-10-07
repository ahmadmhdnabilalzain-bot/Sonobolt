# Build 14 — source cuts and bounded stretch recovery

## Outcome

Transition candidates now carry observations at their actual source entry and exit cuts. A bounded recovery addresses an observed short-output failure in the local time-stretch path while preserving the original target and 50 ms guard. All three real reference alternatives now render with consistent output audits. These are improvements to evidence and technical execution; artistic selection and full autonomous set planning remain unfinished.

## Source-cut observations

The shared `cut_boundaries` module prepares immutable source-bound note/word timing evidence once per report. It observes explicitly named cuts on the original source timeline. Each cut has separate note and word status, nullable count and bounded event indices. Strict interior intersections are `start < cut < end`; exact endpoints do not cross. Missing timing coverage remains unknown, and zero observed predictions is not verified absence.

Search attaches outgoing entry/exit and incoming entry/exit. Incoming source exit is `second_start + second_duration`, without tempo division. Overlap automation boundaries are not substituted for source cuts. Observations do not automatically reject or recommend a plan.

Existing loop-region interval/coverage helpers now share this implementation. The loop output, consumed-input digest and backward validator retain their prior semantics. Thirty-five new cut tests and 39 existing loop tests passed together; candidate/comparison integration passed 25 checks.

A saved guitar/Karissa search produced 135 plans and 13 Pareto alternatives. Across repeated candidate-cut observations, 270 note statuses were estimated and 270 unknown; all 540 word statuses were unknown. There were 203 candidate-cut observations intersecting predicted notes. These are reused estimates across related plans, not 203 independent events or accuracy measurements. Artifact: `outputs/transition-search-ebf4496c98bb463fabf5f4bd572e8580/search.json`.

## Time-stretch failure and counterexample

The incoming real cue was within its source, but FFmpeg 9.0.1 returned 351888 frames against a 355035-frame target: a 3147-frame / 71.3605 ms deficit. The existing guard rejected it. The matching upstream filter's EOF behavior and exact native block length support an EOF flush hypothesis, without an instrumented internal trace.

A frozen five-case A/B experiment found that adding one native zero sample fixed the failed cue and an exact-block synthetic case. It also broke a previously successful case whose native sample count was 1023 modulo 1024. Unconditional padding was therefore rejected. See [the investigation and primary-source references](DECK-EOF-INVESTIGATION.md).

## Bounded recovery

The original decode is attempted first. Exactly one retry is allowed only for stretched, nonempty output that is short by more than 2205 frames. The retry adds one native zero sample before Rubber Band, keeps the original output target and must pass the unchanged 2205-frame guard. Empty, overlong, unstretched and already-valid outputs are not retried. A failed retry still rejects publication.

Deck provenance retains initial/retry counts and errors, padding count and recovery method. Sources are hashed before attempts and before/during publication. Failure messages preserve the measured counts. This is a bounded recovery for observed failures, not a universal filter fix.

Five production replays published their exact targets. Both original failures recovered with one output sample trimmed; all three originally successful cases skipped retry and retained identical decoded samples. The final-code Gaussian pulse control detected all 15 expected peaks with maximum error 6.802721 ms against the existing 20 ms operational gate. Its source and target were preserved. This synthetic configuration does not establish general musical timing.

## Real alternatives

The repeated Karissa/Vibe three-candidate run completed successfully:

| Candidate | Stereo frames at 44100 Hz | Sample peak | Incoming attempts | Output audit |
|---|---:|---:|---:|---|
| 1 | 538811 | 0.570038 | 1 | Consistent |
| 2 | 534235 | 0.625040 | 2 | Consistent |
| 3 | 547958 | 0.603831 | 1 | Consistent |

Candidates 1 and 3 are sample-for-sample identical to the earlier successful renders. Candidate 2 records recovery from -3147 to +1 raw frame and final exact-length publication. All outputs are provisional musical candidates, with no artistic winner.

Artifacts: `outputs/transition-alternatives-bb90a518f279405bb1e032511f8b7071/alternatives.json` and `.runtime/verification/build14-real-verification.json`. The earlier partial run is preserved.

## Verification status

Fresh integrated verification passed **702 tests in 92.08 seconds**, exit 0 (`.runtime/verification/build14-tests.txt`). Focused deck checks passed 27 tests in 6.75 seconds, shared cut/loop checks passed 74 tests in 24.02 seconds, and candidate/comparison checks passed 25 tests in 3.41 seconds. Runtime remains 0.9.0 and music-map schema 0.2.0 during ongoing development. Subsequent turbo-model acquisition/probe work is separate from this verified snapshot.
