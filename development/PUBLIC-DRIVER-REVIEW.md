# Complete-set experiment: actual public CLI coverage

7 October 2026. Owner scope: `scripts/verify_autonomous_mix.py`, this note, and the new `development/public-driver-candidate/test_public_driver.py`. No workflow, application, model, source recording, prior receipt or historical frozen-code archive was changed.

## Corrected coverage statement

The earlier driver was labeled a public-path exercise but its worker imported `djai.mix_job.create_mix` and called it without an execution context. That exercised the context-free library baseline, not the newly supervised customer CLI and installed-only automatic-analysis path.

The pre-change driver SHA-256 was:

`afdc504ac8382ff375bcef0b0cd80d814010b8c4e0589a50c576f49ef474b5fb`

Existing receipts and their frozen archives remain evidence of that original snapshot. They must not be relabeled as proof of the later automatic/context route. The coordinator identified Actions run `37644395000` at source `2b1af5f` as potentially exercising that earlier driver; its actual saved code identity and outcome must determine its coverage. This note does not claim a result for that run.

## New invocation

For each 2-, 3- and 20-source case, the worker now launches the actual customer command in a subprocess:

```text
python -m djai create-mix SOURCE_1 SOURCE_2 ... --duration SECONDS --output OWNED_CASE_ROOT
```

The driver does not substitute the analyzer, planner, renderer, controller, context or CLI. It captures the complete argv, return code, UTF-8 stdout JSON, stderr log and their identities. Public stdout must equal the saved authoritative core manifest. A successful receipt must come from the actual supervisor and its bound private worker launch. The command uses only files and duration; no caller-authored plan or detector selection is supplied.

Protocol/result discriminator: `actual-public-cli-supervised-automatic-analysis-v2`.

## Newly required evidence from existing production fields

The driver checks actual fields present in the released source; it does not fabricate an `execution_context_passed` marker:

- Exactly one completed `ui-job-*/controller-result.json` per case; strict Boolean `cleanup_complete`; the unchanged 600-second, 3072-MiB process-tree and 256-MiB available-memory policies; controller/core/output identity agreement.
- `worker_launch_path` and `worker_launch_sha256`; the real launch's source order, duration, source hashes/sizes, owned worker root, original start/deadline and fixed budgets.
- One `automatic_analysis` closure and one map per uploaded recording, preserving track/source identity.
- Each map's real `processing.automatic_policy`, `automatic_manifest_path`, `automatic_branches`, partial coverage and `full_music_understanding=False`.
- Each automatic manifest's actual policy, source identity, partial status, remaining-track count and deadline equality with the worker launch. All sources in a case therefore refer to the same enclosing deadline.
- Every declared branch in production `BRANCHES`, retaining complete/failed/unavailable/dependency-unavailable/deferred states honestly; no missing model becomes successful understanding.
- Saved automatic-map agreement and all captured dependency hashes/sizes, including original linked worker/model artifacts when such branches actually execute.

These checks establish routing and recorded control/evidence integrity. They do not establish detector accuracy, successful optional-model coverage, chorus compliance or artistic quality. Installed-only analysis can legitimately report unavailable or deferred branches; this experiment acquires no model assets.

## Preserved independent audio checks

The same synthetic inputs and requested durations remain: 2 sources / 12.123 seconds, 3 sources / 18.321 seconds, and 20 sources / 120.456 seconds. The driver retains:

- Exact requested output frame count at 44,100 Hz and stereo output.
- Every original source unchanged by SHA-256 and represented in the plan and prepared-deck set.
- Finite decoded output, bounded sample peak, no unintended silent one-second/final-partial blocks, and exactly one whole-set gain application.
- Independent FFT carrier detection for every uploaded source in its dry output interval, with the existing minimum measurement length and carrier-to-background ratio threshold.
- Live and archived implementation hashes before/after execution, retained protocol identity and separate partial-case records.

Per-case `validation_status` begins as `pending` and becomes `complete` only after the CLI, automatic-context and audio checks pass. A complete core manifest by itself cannot establish successful experiment validation. The main receipt requires all requested cases and all validation statuses to be complete.

## Resource/cleanup boundary

The experiment retains 1536 MiB launch headroom, a 600-second total experiment deadline, 3072 MiB sampled process-tree budget and a 256 MiB available-memory floor. Each CLI wait is also bounded by the worker's remaining experiment allowance. No limits were relaxed.

The sampler now remembers observed PID/creation-time pairs and continues accounting for observed reparented children. Cleanup targets only matching remembered identities, has a five-second bound, records remaining processes/errors, and refuses successful experiment publication if observed descendants survive the experiment worker. Linux zombies are treated as exited processes. This is sampled observation, not kernel containment or a guarantee about every transient/unobserved descendant. The application controller separately retains its own lifecycle contract.

## Verification and next command

The first corrected CLI driver had SHA-256:

`bbeb9706557c9bdff0e2f54aa3a37f0999a59760f9dc548e44a9425a1b02abb6`

The coordinator reports that its actual 2/3/20-source run completed in 254.588
seconds, with 781.656 MiB sampled process-tree RSS and 14127 MiB minimum available
memory. Preserve that result with its own frozen source: a subsequent review
found publication/cleanup gaps that it did not exercise.

### Publication and cleanup RED, then repair

The new deterministic regression suite reproduced all identified gaps on the
cloud: **29 collected, 25 failed, 4 passed, zero skips/errors, 0.590 seconds**.
The passing controls were a clean completed-child publication and three
nonfinite JSON rejections. Expensive process/audio boundaries were replaced;
disk bytes, hashes, JSON parsing, main publication and cleanup logic were real.

Unchanged RED test SHA-256:

`0a76cd1ac836855da45bdef7c30dfd294ddd74f63f7e0c74a65eaf982c957a9a`

The candidate repair now:

- Hashes the actual parsed JSON buffer as well as comparing on-disk identities,
  so an A-to-B-to-A read cannot certify B with A's hash.
- Retains the original verified worker-summary hash rather than adopting a later
  rehash. Each case retains an `artifact_identities` map with path, SHA-256 and
  size for output, core/controller/launch/request/planning receipts, copied maps,
  automatic maps/manifests/dependencies and public stdout/stderr.
- Rechecks those original identities across later cases and again in the parent
  after cleanup and the actual terminal writer. The published result is read
  back and compared with the intended result before final acceptance.
- Checks the original 600-second deadline after final verification and terminal
  writing; a late callback cannot leave a complete result.
- Retains discovery failures while still attempting cleanup of every remembered
  matching PID/creation-time pair. Reused PIDs are excluded.

Repaired driver SHA-256:

`7359bf5078aab815a89871d4a8b76d68bee6d30536b183eb16afcd400e308ac9`

Local verification remains standard-library AST parsing and static review only.
**No local audio/model run or heavy test was launched. The repaired driver still
requires the unchanged 29-test cloud GREEN and a fresh actual CLI experiment.**

First run under the existing guard:

```bash
.venv/bin/python scripts/run_guarded_check.py -- \
  .venv/bin/python -m pytest -q development/public-driver-candidate/test_public_driver.py
```

Run once in the existing cloud environment under its established guard:

```bash
.venv/bin/python scripts/run_guarded_check.py -- \
  .venv/bin/python scripts/verify_autonomous_mix.py
```

The driver preserves a fresh `benchmarks/autonomous-mix/evaluation-*/protocol.json`, `worker-results.json`, `results.json`, `worker.log`, per-case public stdout/stderr, real controller/core/automatic artifacts and source archive. Inspect the guard receipt and all case validation outcomes before recording this as a passing actual public-CLI experiment. Retain failures normally. Existing workflow invocation remains compatible; workflow files were not edited.
