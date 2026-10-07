# Connected supervised technique integration: RED preparation

Status: tests prepared against current production public APIs. No production
module or caller was changed here, and no local tests/inference were launched.
The parent must record actual RED before authorizing the integration.

The first actual cloud attempt stopped during importlib-mode collection:
three helper import errors, zero executed tests (guard
`2ed1a7e31ca149f9811cb5edcdff5ce9`). It is not behavioral RED.
The scoped `conftest.py` now loads the owned helper by exact sibling path under
the unique `_djai_technique_integration_harness` alias, and the three test import
lines use that alias. Test bodies/assertions and `harness.py` remain unchanged.
Fresh actual execution is still required.

The second actual 25-case run executed but reported 22 failures and 3 passes
in 13.615 seconds (guard `74001950a5884d27bda6c1a67c9d6a7b`). It exposed
invalid fixture voice summaries before selection: the helper queried with
`start_seconds=0.0`, whereas production attachment uses integer `0`, yielding
different canonical query hashes despite equal numeric times. Therefore that
run is not the requested feature RED, and its three early-rejection passes are
not evidence of selector defenses. The helper now calls production
`validate_activity` to build the exact summary and `validate_report` to check
each rebound fixture before the job begins. Test functions/assertions remain
unchanged; another actual run must establish behavioral RED.

## Production seam under test

Keep `set_planner.plan_mix` and context-free `create_mix` baseline-compatible.
After genuine baseline planning in supervised `create_mix`, and before its
first `save_planning`, call the promoted selector with the prepared request's
track IDs mapped to their original reports. The selector resolves any scheduled
order through IDs. Invoke existing whole-job guards around selection; do not
create another budget or reset the deadline. Original request/map/source and
dependency authority checks remain in force before selected plan publication.

Promote the independently verified staged selector as `djai.technique_selection`
only after integration RED. Its actual 28-case GREEN source identity reported by
the coordinator is
`f8fb5a8bfeee4d7fdfe4637405833602673a9320f0f8abcad865afe9a686c9d6`.
The repaired cut policy protects the full overlap on both participating decks.

No schema relaxation is required: the core and parent already share v1/v2
performance validation. Their persisted planning and copied/original map
authority checks bind the chosen controls through publication. The source code
inventory automatically includes the new promoted module.

## Test boundaries and expected RED

`harness.py` copies the preserved `test_selection.py` synthetic evidence, then
rebinds every source SHA and the dedicated voice whole-source query to real
60-second temporary PCM WAVs. It emits owned partial automatic-map publications
with no claimed worker branches: the entire analyzer is a test substitution,
not model evidence. Actual request preparation, `ExecutionContext`, baseline
planner, source/map closure hashing, scheduled control validation and core job
publication execute. The ordinary fake renderer writes chunked zero audio and
a canonical normalized execution manifest; it cannot establish DSP quality.

The preserved candidate fixture and source remain unchanged. The integration
tests never call candidate `subject`/selection to manufacture a chosen plan.

`test_public_selection.py` checks public supervised cut/echo/scratch selection,
three-source local choices, authoritative saved plan/control hashes, full
source geometry, the original shared budget, missing/protected evidence,
context-free baseline compatibility and unsupported-instruction behavior.
Separate selector substitutions test stale hashes, missing/wrong source
authority and selection deadline expiry. Render and late saved-plan damage must
fail and remove the owned WAV. Current production has no selector caller, so
new selection/audit and guard cases should fail at their behavioral assertions;
existing context-free and unsupported controls should pass.

`test_parent_publication.py` consumes the actual core-produced selected receipt
through the real controller receipt validators and terminal publication logic.
Process sampling and source/runtime archive checks are explicitly substituted:
these are publication boundary tests, not process lifecycle verification. The
controller has no launched worker, so its initial literal cleanup completion is
legitimate. Damaged v2 execution, saved planning or a terminal-writer mutation
must prevent output exposure. Existing full lifecycle tests remain necessary.

`test_real_selection_render.py` has two optional connected cases under existing
`DJAI_TECHNIQUES_REAL=1`: two-source scratch and three-source cut+echo. They call
the production `create_mix` first, use real FFmpeg preparation/EBU scanning/DSP,
and compare affected samples to the same baseline schedule. Exact frames,
normalized control agreement, finite stereo samples, one final gain, measured
headroom, unchanged sources and each source's nonzero solo region are required.
Analyzer evidence remains synthetic. An enclosing parent-granted guarded runner
owns hard supervision; the optional cases retain the original finite 600-second
cooperative context and never imply that a callable supplies hard containment.

## Execution instructions and acceptance limits

Parent-owned cloud pure gate:

```text
python -m pytest -q development/technique-integration-candidate/test_public_selection.py development/technique-integration-candidate/test_parent_publication.py
```

Run the optional real cases only in the serialized guarded slot with
`DJAI_TECHNIQUES_REAL=1`; default collection skips them. Preserve the existing
controller/core/planner/performance/renderer regression gate after promotion.

No test here establishes actual detector inference, calibrated voice absence,
language/chorus understanding, professional DJ taste or artistic acceptance.
A later real installed-adapter customer run can correctly retain bass exchange
if optional protection coverage remains unknown. Never force an effect or
override the vocal gate to make that run appear more capable.
