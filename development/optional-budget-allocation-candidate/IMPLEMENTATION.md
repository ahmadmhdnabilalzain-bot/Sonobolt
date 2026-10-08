# Earned allocation and preflight repair

Only the two owned candidate sources changed. Production remains exact to the
initial subjects. All 21 tests remain byte-exact 040a9e7f; initial-red retains
the two original subjects, original test, proposal and RED-FREEZE unchanged.

## Observed RED

Guard e5d2776abe3f479d9ec77192a62cc86c failed with return code 1 after
1.8085634119997849 seconds, sampled peak 62.73828125 MiB. The actual JUnit XML
records 21 tests, 13 failures, 8 passes, zero errors/skips, **1.061 seconds**
(console summary 1.07 seconds). Failures match the three weighted orchestrator,
five missing finite-weight admission, and five ordinary-preflight deficiencies.
All eight retained controls passed. The failed guard has no final unchanged-
source assertion; parent separately verified all frozen identities afterward.
Four exact original raw result files are bound in GREEN-FREEZE external_files.

## Implementation boundaries

- Branch weights are fixed in the existing branch tuple: lyrics 3, all others 1.
  Branch construction rejects nonnumeric, boolean, nonfinite or nonpositive
  weights. The allowance method also rejects invalid pending mass and a branch
  weight greater than that mass. It retains the pending_branches keyword and
  default-one equal-unit behavior for positive existing callers.
- The fraction is computed before multiplication to avoid intermediate overflow.
  Actual remaining original time is recalculated after guard/registry/resource
  observations. Each saved branch records its allocation weight and remaining
  weight mass. No fresh track deadline, different reserve, startup floor, model
  parameter, conditional source identity or failure suppression was introduced.
- jobs captures started immediately after resource/module validation, before
  source resolution and all subsequent preflight. The isolated caller's earlier
  started remains authoritative. The common pre-Popen expiry check stays within
  the existing lifecycle try/finally, so an exhausted valid preflight publishes
  failed/no_worker with no process launch. Cleanup and final byte-read elapsed
  checks, original typed failures and PID/birth handling are unchanged.

Static inspection/AST compilation passed without target execution. All top-level
functions/classes outside Branch, SharedJobBudget, analyze_automatic and
run_worker remain AST-identical to the originals. Actual 21-case GREEN and an
independent review remain required. No authentic fixed-pair retry, generic model
runtime guarantee, accepted lyrics, or musical/transition result is claimed.
