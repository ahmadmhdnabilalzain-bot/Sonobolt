# Observed word boundaries: initial connected RED scaffold

## Scope

This candidate uses source-bound threshold-accepted word estimates already in
full analysis reports. It has no chorus provider, functional labels, reference
gold, phrase inference or new model. It does not establish transcription or
word timing accuracy, voice absence, voice duration, or musical improvement.

The candidate sources copy the current 127-file production epoch.
`SOURCE-ORIGIN.json` preserves that exact inventory. `originals/` retains the
current planner, job core, cut projection, performance contract and selector.
The private `cut_boundaries.py` is the separately earned accepted-only repair:
14,731 bytes, SHA-256
`2d339e3eeddd8972ae37d1c4dbfbe33aa6e9433dd98b959f4f2278b45b6edd24`.
Production files and the earned prerequisite folder remain unchanged.

## Deliberately missing protection before RED

`set_planner._solve` and its pulse-index search are unchanged. The existing
tempo limits, source capacities, first-pulse cue, exact target frame count,
beam/candidate caps, local residual rules and master fades remain unchanged.
The planner currently chooses the original schedule even when its ingress or
dry exit falls strictly inside an observed word, or a fade intersects a word.
Only reached causal RED may authorize filtering those choices.

`word_execution.verify_observed_word_execution` initially verifies original
performance controls and normalized source geometry, original input identities,
the full original report hashes, the actual output and source bytes. It does
not reject word crossings or word-bearing fade regions yet. Therefore an
unsafe but otherwise valid render can still return complete in this epoch.

## Public source evidence and observation shape

`observe_word_plan(request, reports, plan)` uses the actual private
`prepare_cut_evidence` and `observe_cut_boundaries` functions. Rejected rows
remain in projected provenance but cannot become accepted word events or borrow
coverage. The original legacy omitted-status behavior is retained. Separate
decoder diagnostics are not projected as words.

The returned record is saved under
`plan.planning_evidence.observed_word_boundaries` with these fields:

- `policy`: `observed-word-boundary-planner-v1`;
- `request_sha256` and `report_sha256_by_track_id`: complete original identities;
- `tracks`: ordered source identities, original `cut_observations` for named
  `ingress` and `dry_exit` source times, and `fade_regions`;
- `protection_status`: `observations_only_initial_red`;
- explicit accuracy, unknown-coverage and musical-role limitations.

Each fade region contains its kind, exact half-open output frame bounds,
transformed original source times, status, observed accepted-word intersection
count, covered seconds and unknown seconds. Positive counts remain observations
even when some requested coverage is unknown. Zero observed counts or low voice
scores cannot establish content absence. Missing word timing remains unknown.

Ingress and dry exit are computed from the actual original cue, frames and
tempo. Fade observations cover the full nonzero master-fade interval rather
than only its endpoints, so a word entirely inside a fade remains observable.
No rule forbids all word-bearing bass overlaps: overlap audibility, vocal clash
and perceived suppression have not been established by these observations.

## Connected core and terminal interface

The private library `create_mix` keeps genuine request preparation, basic
analysis, canonical map saving and validation, original planning, selection,
rendering and original performance verification. After canonical maps, it
captures private deep copies of the original request and full reports, plus a
finite canonical digest. Planner and selector receive separate copies.

The real selector runs in the original supervised route and also when explicit
lyric evidence is supplied in this controlled library route. With no supplied
lyric branch, its original context-free selection behavior is retained. The
planner records explicit unknown word observations rather than fabricating
protection for the default missing-evidence case.

The terminal API is:

```text
verify_observed_word_execution(plan, rendered, *, request, reports)
```

It uses those original snapshots after the actual renderer and again after
the original completion observers. The snapshot digest and original saved map,
source, chosen plan and output proofs finish the return boundary. Existing
owned WAV cleanup and durable failure journals remain in force. No new budget,
worker, discovery, resource grant or analysis allocation is introduced.

## Verification ownership

Cloud-ci owns only these initial sources, design and original snapshots. Audio
owns new fixture tests and RED/GREEN freezes. Parent owns actual guarded
execution and any eventual production integration. No local project imports,
tests, model operations, numeric rendering or media acquisition have run while
preparing this scaffold. The initial RED must preserve all source identities
and distinguish genuine reached protection failures from setup failures.

The next software target is observed-word avoidance through the genuine core.
A later retained singing comparison must separately establish the actual
source-bound decision change. Passing this scaffold's tests alone cannot claim
musical quality or reliable unseen-song preservation.
