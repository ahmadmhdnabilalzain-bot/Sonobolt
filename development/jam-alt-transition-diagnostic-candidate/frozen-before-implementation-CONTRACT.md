# Fixed-pair transition diagnostic — initial RED contract

This is one timing/exposure comparison: the first two already retained JAM-ALT
recordings, a 60-second output, one baseline and one selected-technique render.
The published readiness protocol remains the authority. There is no artistic
judge, new acquisition, policy tuning, retry, alternate pair search or claimed
Arabic coverage. This packet supplies two unimplemented APIs and causal tests.
It does not supply an authentic `--run` launcher or authorize a model job.

## Original references and independence

`FIXED-PROTOCOL.json` retains source and small-metadata identities from
`development/TRANSITION-REFERENCE-COMPARISON-READINESS.md`, publisher revision
`28302224954ef050fe752d1628dd9bac4fc8c02b`. Original stereo MP3s, complete line
annotations, derived predictions/audio and actual-run receipts stay outside
Git. The two recordings retain their CC BY 3.0 attribution and change-notice
requirements; this packet does not relicense song/annotation rights.

Use all full-song line rows for exactly these source hashes, never the eight
previous ASR excerpts. The material was already reused in development;
pretraining overlap is unknown. Lines are not independent recording families.
The source ledger is fixed before predictions. Reference *contents* may be
opened only after both validated predictions and original hashes are saved.
No reference text, language hint, timing, cue or interval enters analysis,
planning, technique choice or rendering. Scoring needs interval IDs/times,
not lyric text. Actual corpus parsing/availability and fixed-source CLI
admission remain a separate cloud gate after this synthetic contract gate.

## Connected runner seam

`run_pair(protocol, output_root, *, execution_context, adapters=None,
reference_reader=None)` takes one existing `ExecutionContext` whose original
deadline is at most start+600 seconds, memory is 3072 MiB and floor is 256 MiB.
The external guard samples resources/deadline and currently observed process
identities; this API does not provide OS/kernel containment.

The protocol has exactly two ordered `source_rows` (absolute path, bytes, SHA),
duration 60, maximum_renders 2, no pair substitution, fixed limits and one
original reference identity (path/bytes/SHA). Synthetic protocols in the tests
are explicitly labelled and are not authentic-source admission. A future fixed
launcher must admit only `FIXED-PROTOCOL.json`, original media/metadata and the
actual source/runtime/notice closure, before using this seam.

Required execution order:

1. Retain immutable protocol and own code identities before observer callbacks.
   Validate the two originals through genuine `prepare_mix_request` with no
   manual instruction or synthetic rhythm in an authentic run.
2. Call genuine `analyze_automatic` once per full source with the **same**
   `execution_context.analysis_budget()` and remaining_tracks 1 then 0. Use the
   existing optional-model/default-adapter path; do not force unadmitted v3
   stems. Retain each genuine analysis closure and all branch abstentions.
3. Call real `plan_mix` once, then `select_techniques` once on that baseline and
   source-ID-bound reports. Assert unchanged order, cues, tempo, target and
   passage geometry. Unsupported/infeasible planning produces zero evaluated
   transitions, zero renders, no reference read and no pair substitution.
4. Use genuine `_validate_plan`, `render_scheduled_plan` and
   `verify_performance_execution` for both baseline and candidate. The same
   original whole deadline covers both renders; do not replenish the allowance.
   Bind saved renderer status, complete source geometry, finite stereo FLOAT
   output, exact 2,646,000 frames, original output hashes and normalized
   controls. Each source must remain represented.
5. Save `predictions/baseline.json` and `predictions/candidate.json`, retaining
   their original physical byte identities. Each contains schema
   `jam-alt-transition-prediction-v1`, label, complete plan/plan SHA, genuine
   rendered result and normalized target/tracks/transitions/master_fades/
   effect_automation. The normalized controls come from the real validator,
   including its source-time scratch knots; selector protection queries are
   never the scoring oracle. Recheck retained analysis and saved predictions
   **before** invoking the optional reference_reader observer.
6. Only now read the reference under its original bytes/SHA, parse the same
   bounded buffer, and verify any reader-returned object equals that parsed
   original. Call the independent scorer for each original frozen prediction.
7. Write `summary.json`, then finish resource/writer callbacks before the final
   pure original protocol/source/code/map/closure/plan/render/prediction/
   reference/summary byte checks and original deadline check. A late mutation
   cannot publish complete scores. Keep failure/incomplete status with
   evaluated_transitions=0 and scores={} and the fixed pair/error, not a hidden
   successful replacement or an artistic success.

Successful status is `complete_technical_diagnostic`, evaluated_transitions=1
(one edge compared twice), prediction_references keyed baseline/candidate,
scores with both raw observations, reference_scope, summary_path and the fixed
source rows. No automatic scalar ranking or improvement claim is produced.
`evidence_of_artistic_improvement` remains false. Deadline failure is
`incomplete`; authority failure is `failed`; unsupported planning is explicit.
All retain zero evaluated transitions when no complete paired result exists.

## Independent standard-library scorer

`score_prediction(prediction_path, *, expected_sha256, reference)` reads the
original bounded finite JSON buffer, checks its expected raw SHA before use,
and rechecks it before return. It does not import project/numerical modules,
open media or models, rerun the selector, change controls or modify references.
It verifies the frozen plan's semantic SHA and the declared normalized finite
geometry. The runner, not a self-asserted JSON label, establishes actual
renderer validation/publication. Pure fixture predictions explicitly claim
only genuine control validation, not DSP.

Reference schema `jam-alt-line-envelope-reference-v1` contains the exact two
source SHA identities, full duration and unique line IDs with finite
0 <= start < end <= duration. `scope` declares lyric_line_envelope,
unannotated_time=unknown, development_reuse=true,
pretraining_overlap=unknown, population_acceptance=false and arabic=false.
Different source identities or malformed/nonfinite intervals are rejected.
Rows may overlap; union durations avoid silently double-counting them.

For a passage with output origin O frames, source cue C and tempo multiplier M:

    source_seconds = C + (output_frame - O) / 44100 * M
    output_seconds = O / 44100 + (source_seconds - C) / M

Clip mapped line envelopes to the actual half-open passage. Retain source
intervals and output intervals separately. Use the following raw observations:

- `dry_events`: passage_entry at O and passage_exit at O+frames, plus
  cut_ramp_start and cut_ramp_end for both participating tracks. Ramp end is
  cut_start_frame+cut_frames-1, matching the actual endpoint-inclusive control.
  These are *control boundaries*, not asserted audible attacks or instantaneous
  hard cuts. Every event retains original source/output seconds and each line's
  signed `from_line_start_seconds` and `to_line_end_seconds`. Strict interior
  requires both >0; annotation-edge equality is not interior. Line timing
  uncertainty is visible in the signed distances, not hidden by a tolerance.
- `zero_gain_exposures`: union positive-duration intervals where the dry full
  band is mathematically zero. For cuts, incoming suppression extends from
  passage entry to ramp start; outgoing suppression starts at ramp end and
  extends to passage exit. Include constant-zero scratch dry-gain knot segments
  and combine causes without double-counting. Single zero-valued sample points
  at fade endpoints have zero duration in this continuous control-envelope
  diagnostic; this is not an exact sample-audibility measure. Each affected
  track/line retains output_seconds and causes.
- `effect_reads`: separate exciter-window source-line intersections from dry
  boundaries. For echo, map intersecting line intervals into each declared
  delayed return (delay, 2*delay, etc.); do not call them dry cuts. For scratch,
  invert each piecewise-linear nominal source-position segment, preserving
  repeated/reverse traversals; constant positions inside a line cover the
  corresponding output segment. Keep full declared source-window intersections
  even if the nominal centre path does not visit one. The output field
  `nominal_output_intervals` measures centre-path geometry, not bandlimited
  kernel support or perceived audibility; mapping_scope says so explicitly.
- `potential_line_overlap`: intersect the two clipped mapped dry line envelopes
  within their actual overlap, retain each line-pair interval and union seconds.
  This is potential envelope coexistence, even if gain suppresses a deck; it
  is not a claim of audible vocal clash. No voices-absent claim follows from
  zero overlaps or suppression.
- `coverage`: per-track union known mapped line seconds and complementary
  unknown_scheduled_seconds. Empty line rows yield no_observed_lines, not a
  safe/no-vocal label. Other coverage is line_envelopes_only; every row has
  voice_absence_established=false.

Result schema is `jam-alt-transition-observations-v1`. Always retain
artistic_quality_established=false, evidence_of_artistic_improvement=false,
potential_line_overlap.audible_clash_established=false and each effect's
perceived_audibility_established=false. Do not infer phrase, beat, semantic
completion, vocal level, harmonic fit, preference or calibrated risk from
these line intervals. Report raw paired differences; an added strict-interior
cut or suppression exposure is a concrete regression to review, not a complete
ranking of the mixes. Same baseline/fallback observations show no improvement.

## What the initial tests can establish

Twenty-four cases: two independent genuine-fixture controls, thirteen pure
scorer cases and nine connected feature cases (parameterizations included).
The expected unimplemented RED is 22 failures and two controls; actual cloud
collection/results remain authoritative. The fixtures use invented intervals
and physical 40-second PCM headers. They do not open acquired annotations.

Numeric baseline, deck preparation, block mixing and true-peak measurement
are controlled. Genuine automatic admission/fusion/closure, shared budget,
request/header checks, planner, selector, control validation, render file
publication, finite output loop and final source identities remain active.
The independent connected control proves the pair can genuinely plan and
publish both outputs before relying on the new missing runner API. No tests,
project imports or numerical work run locally; the parent owns guarded RED.
