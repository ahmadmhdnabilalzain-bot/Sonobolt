# Earned implementation, pending actual GREEN

## Actual preceding gate

The unchanged 24-case packet ran in guard
`45c51d4adff5448a9932618304aecd3f`. The exact JUnit result is 22 failures,
two passes, zero errors/skips, in 32.359 seconds. All 22 failures reached the
two intentionally unimplemented APIs. The independent normalized-control and
connected-render controls passed. The outer sampled guard failed with exit 1
after 37.38375705699991 seconds and observed 173.5390625 MiB peak process-tree RSS.
`ACTUAL-RED.json` records the exact four retrieved metadata identities. That
result earned these two candidate implementations; it does not verify them.

The original driver/scorer stubs, contract and RED freeze were copied to
`frozen-before-implementation-*` before editing. The original `RED-FREEZE.json`
remains the historical stub epoch. Both test files, `harness.py`, `CONTRACT.md`,
`FIXED-PROTOCOL.json` and `SOURCE-PINS.json` are unchanged. The latter still
binds the 21 original production/readiness files. Production is unchanged.

## Implemented interval observations

`scorer_candidate.score_prediction` reads the expected bounded prediction
buffer, checks its original SHA and physical identity, and derives a separate
source-to-output clock from the validated normalized controls. Its standard
library implementation does not read audio, call a model, consult selector
queries or inspect reference text.

It reports signed distances at passage entry/exit and cut-ramp endpoints,
strict interior crossings, full-band dry-zero exposure including the whole
pre-/post-cut suppression regions, scratch dry-duck spans, declared echo
source reads/returns and nominal scratch position remapping. Overlapping line
envelopes are measured independently of gain suppression; they are potential
coexistence, not proven audible clashes. Scratch mapping describes declared
position centres rather than interpolation-kernel support. Single isolated
zero-gain samples have zero duration in this continuous-envelope diagnostic.

Known coverage is the union of clipped line envelopes, not the span between
the first and last line. Every other scheduled interval remains unknown. An
empty line collection explicitly reports no observed lines and never
establishes voice absence. The scorer retains the development-reuse,
unknown-training-overlap, non-Arabic and non-population scope from the bound
reference schema. It rechecks the original prediction bytes before returning.

## Implemented one-pair runner

`driver_candidate.run_pair` retains the existing `ExecutionContext` and its
original whole 600-second/3072-MiB/256-MiB-floor policy. It prepares the exact
two-source 60-second request, calls genuine automatic analysis twice with one
shared budget, plans once, selects techniques once and renders the baseline
and selected candidate through the genuine scheduled renderer. The candidate
must retain the same source passages, timing, request identity and master
fades. No source substitution, model retry or additional render is supplied.

The runner retains original automatic maps/manifests and execution-context
dependency closures. Each rendered result passes the genuine plan/control
validator and performance contract, saved-status equality, and an independent
full carrier/frame/finiteness scan. Both complete plan/control/render
predictions are written and hash-bound before the first reference-content
read. The optional reference reader must return exactly the same parsed
object as the independently read original reference buffer.

Original protocol, request, source, plan, output, prediction, reference,
candidate-code and production-code identities remain retained through final
publication. Intended JSON bytes are fixed before calling the writer. The
terminal writer and context/render/dependency observers run before the final
original byte/membership checks and deadline check. A late output/map,
prediction/reference, code or deadline failure yields failed/incomplete with
zero evaluated transitions and no accepted scores. Unsupported planning also
retains the original pair and produces zero evaluated transitions. Failed
diagnostic files may remain for investigation; they are not accepted output
authorities and original media are never edited.

## Scope and limits

This packet has no authentic CLI or publisher-corpus execution route. Its
fixed real-source metadata is a future admission requirement, not evidence
that either recording was decoded here. The unchanged cloud fixture uses
synthetic media and explicit numerical boundaries while retaining real
analysis/planning/selection/renderer publication contracts. Its results cannot
establish actual music quality, beat matching, vocal audibility, genre or
Arabic generalization, chorus correctness, aesthetic improvement or expert-DJ
acceptance. References must remain unavailable to prediction generation and
outside Git; this source packet includes no acquired lyric text.

The existing guard is sampled external resource/deadline monitoring with
cleanup of currently observed process identities, not kernel containment.
On-disk hashes and filesystem checks do not attest loaded Python instructions
or provide an atomic snapshot against an arbitrary concurrent filesystem
writer. No byte checks are replaced by timestamps. Actual full-song cost is
unknown, and the existing budget must not be increased to manufacture success.

## Verification pending

Local validation is limited to standard-library AST/compile-without-execution,
source inspection and exact small-file identities. No local target import,
pytest, numerical execution, model job or source-media read was performed.
Independent source review and the parent's unchanged 24-case cloud GREEN are
required next. `GREEN-FREEZE.json` binds the current implementation and every
historical/current file in this folder except itself.

```sh
PYTHONPATH=src .venv/bin/python -B -m pytest --import-mode=importlib -q development/jam-alt-transition-diagnostic-candidate/test_interval_observations.py development/jam-alt-transition-diagnostic-candidate/test_connected_pair.py --junitxml=.runtime/cloud-reports/jam-alt-transition-diagnostic-green.xml
```
