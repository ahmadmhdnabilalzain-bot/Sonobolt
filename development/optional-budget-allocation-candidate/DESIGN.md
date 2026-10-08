# Optional branch allocation and worker preflight accounting

Status: minimal candidate implementation after the actual 13-failure/8-control
RED. The initial byte-exact production subjects, tests and proposal are retained
under initial-red. Actual GREEN is pending. No tests, target imports, models or
processes ran locally. See IMPLEMENTATION.md for the exact earned scope.

## Narrow implemented change after observed RED

1. Add a finite, positive, non-boolean `Branch.allocation_weight`, default 1;
   set only `lyrics` to 3. Keep branch ordering, dependencies, startup floors,
   resource admission, model discovery/parameters and fatal exceptions intact.
2. Keep `SharedJobBudget.allowance(track_deadline, pending_branches, *, weight=1)`
   compatible with existing positive equal-unit callers and their keyword. The
   existing parameter now also accepts remaining weight mass; a branch weight
   larger than that mass is rejected. Within `analyze_automatic`,
   use current branch weight / sum of remaining branch weights against the
   remaining ORIGINAL track deadline. Validate finite positive weight mass;
   never construct a fresh budget. Recalculate after registry/resource callbacks.
   Expose the fixed policy in source and the retained branch allocation record.
3. Capture ordinary `run_worker` start once after valid module/resource settings,
   before source resolve/hash/probe, code inventory and request/status writes.
   Preserve the caller's original `_isolated['started']` exactly. Remove the
   later ordinary reset and apply the existing pre-Popen elapsed check to both
   routes inside the current lifecycle try/finally. Exhaustion must produce a
   typed `WorkerResourceError`, durable failed/no-worker cleanup state and no
   launch. Existing final proof, cleanup, identity/fatal behavior remain intact.

No increase to the enclosing 600 s / 3072 MiB, 256 MiB memory floor, 90 s render
reserve, 10 s later-source baseline reserve, JSON limits or cleanup policy.
Optional unfunded or dependent-unavailable branches stay explicit unknown;
this is not permission to swallow fatal timeout/memory/integrity errors.

## Causal tests and substituted boundaries

The one unchanged focused module has **21 cases**. Actual initial RED produced
**13 failures and 8 controls**, zero collection errors/skips. Candidate GREEN
is pending; the cases remain:

- Three real `analyze_automatic` cases measure lyric 3/7 allocation, spend all
  seven grants to conserve a 250 s first-source window, and charge registry plus
  final resource callbacks before granting time. Actual saved JSON/source/code
  checks, recurrence fusion and final publication run. Existing numerical
  adapter fixtures alone are substituted. Five invalid Branch weights expose
  the absent validated field. Two controls retain equal-unit/20-source reserves
  and explicit unfunded/dependency-unknown outcomes.
- Three current ordinary worker preflight cases consume time separately in the
  probe, implementation hash, or request writer before Popen. Two more expose
  published elapsed time omitting preflight and spending that time a second
  time after launch. Physical source/request/result/status bytes and actual
  lifecycle/remembered PID-birth cleanup checks run.
- Two isolated controls traverse genuine selected-runtime and full tiny-WAV
  preflight with original helper/schema/file checks. One expires within helper
  preflight; one expires after delegation to ordinary source probing. They must
  retain the original start and never launch. Synthetic checkpoint/runtime
  bytes are explicit test data, not installed-model acceptance.
- Source corruption, cleanup cost, final authority-read cost, and exact shared
  worker-fatal propagation remain controls. The latter binds the candidate's
  actual exception class into the real LocalAdapters import slot, so a class
  mismatch cannot masquerade as an optional model-local error.

The lifecycle fixture's shared Python/psutil/subprocess monkeypatches are scoped
to construction and restored before the test action. Only its private candidate
module keeps the process/resource/time facades. No real process, audio decode,
model, installation or runtime prefix executes in this packet.

## Why this experiment; what it does not prove

The exact earlier recording/base-model attempt received 44.6376 s at the worker
and timed out after 44.7064 s. A separately guarded unchanged-model full-recording
observation completed public transcription in 72.9507 s under the existing
223.930925659 s first-track remaining pool. Its measurement identity is pinned
as context, not consumed by the scheduler or tests. Three lyric units out of
the seven remaining units would offer about 95.9704 s at that same moment. This
is an arithmetic comparison, not a runtime bound for another recording, cold
start, machine, callback cost or a later source. No 73-second/source-SHA special
case is permitted. The whole original budget still decides actual completion.

`lyrics.transcribe` already deducts its own preflight before calling jobs. This
jobs change charges the remaining worker-side preflight. It does not establish
that every other public wrapper's pre-run_worker discovery is separately
deducted; e.g. separation has an existing lookup covered by the outer analysis
deadline. That separate unobserved seam is not expanded in this experiment.

Current tests do not establish genuine model inference fit, successful fixed
pair completion, musical/lyric accuracy or transition quality. The known
sampled-guard and filesystem TOCTOU/loaded-instruction limits remain unchanged.

## Parent-only GREEN gate

From the repository root, under the existing single 600 s / 3072 MiB / 256 MiB
guard and current primary environment:

```text
.venv/bin/python -B -m pytest -q .runtime/staged-optional-budget-allocation/test_optional_budget_allocation.py --junitxml=.runtime/cloud-reports/optional-budget-allocation-green-tests.xml
```

Verify GREEN-FREEZE identities before and after. Actual counts, reached branches,
setup defects and any guard failure must be reported literally. RED-FREEZE is
an unchanged historical manifest whose owned paths resolve under initial-red;
its former current-source rows must not be claimed to describe the new subjects.
No automatic production promotion follows a synthetic GREEN.
