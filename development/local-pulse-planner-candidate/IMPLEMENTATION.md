# Earned local-overlap planner repair — GREEN pending

The actual RED gate `6826437a1e564d5db9b6688ca5b45732` ran all eleven frozen cases: three intended whole-track veto failures, eight passes, zero errors/skips, JUnit 4.151 seconds. The outer guard failed with return code 1 after 5.226576779 seconds and sampled 181.84375 MiB peak RSS. A failed guard does not establish its final unchanged-source assertion; root separately verified all 122 frozen identities after execution. `ACTUAL-RED.json` binds all four literal received files and the exact command.

All five original packet files were copied byte-exact into `initial-red/` before repair. The original `RED-FREEZE.json` and `DESIGN.md` remain historical RED records, not descriptions of the now-repaired candidate. The test module and its assertions remain byte-identical.

## Minimal source change

Only candidate `set_planner.py` changed. Production remains its original 12,107-byte source.

- `_solve` rejects an incoming deck whose original first four intervals are unstable under its existing tempo transform. This applies only to `ordered[1:]`, which actually participate in incoming overlaps.
- Each outgoing candidate exit is skipped if any of its original four intervals is unstable. This applies only to actual outgoing overlaps in `ordered[:-1]`.
- Both checks retain the original 0.08-second deviation threshold and full-array median period. The existing five paired-pulse residual checks and integer placements are unchanged.
- `plan_mix` no longer vetoes unrelated pulse intervals elsewhere in a source. It continues to retain the complete original reports, full report SHA, first source cue, original exit index and all source identities.
- Policy identity is now `local-transition-pulse-set-planner-v1`; docstring, exhausted-search reason and limitations identify this bounded scope. Timing outside the used overlaps is not corrected or validated as musical quality.

No new function or runtime dependency was added. AST changes are limited to `_solve`, `plan_mix`, and the policy assignment. Request/report validation, common tempo, source capacities, candidate/beam bounds, minimum dry content, all-source inclusion, exact target frames, no-three-deck geometry and instruction/chorus behavior remain unchanged. There is no added first-deck opening or final-tail regularity requirement and no later-ingress search.

## Verification status

Local checks were stdlib AST/compile-only, source diffs, unchanged test-byte comparison, original production-source comparison, metadata parsing and full hash checks. No target imports, tests, media/model operations or jobs ran locally. Actual GREEN and independent source review are pending.

Root's unchanged eleven-case command, under the existing sampled 600-second / 3072 MiB guard:

```text
.venv/bin/python -B scripts/run_guarded_check.py --minimum-launch-mib 256 -- .venv/bin/python -B -m pytest -q .runtime/staged-local-pulse-planner/test_local_pulse_planner.py --junitxml=.runtime/cloud-reports/local-pulse-planner-green-tests.xml
```

`GREEN-FREEZE.json` binds the current candidate, complete initial RED archive, unchanged test, all 113 original production sources, prior external regression/guard/audit sources, and four actual RED metadata receipts. Historical source pins are preserved rather than rebound to candidate bytes. A future production integration will require its own explicit source epoch and regression gate.
