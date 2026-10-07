# Public automatic-analysis integration proposal

7 October 2026. This is a read-only design proposal based on current production
`mix_job.py`, `cli.py`, `mix_controller.py`, `jobs.py`, and the candidate bridge
and DESIGN. No source, tests, models, workflows, or public routes are changed.
Candidate execution results and promotion authority belong to the parent gate.

## Current route and concrete missing connection

- `cli.main`, command `create-mix`, calls `mix_job.create_mix` directly. That
  function explicitly delegates hard wall-time/resource supervision to its
  caller. Public CLI currently supplies no enclosing process supervisor.
- `MixController._run` supplies the GUI's enclosing supervisor by spawning that
  public CLI. Its `_progress` discovers `worker/mix-job-*/result.json`; `_result`
  binds the child core result to stdout, request/plan digests, output, sources,
  and implementation identities. Cleanup precedes verified GUI success.
- `create_mix` currently calls `engine.analyze` with baseline rhythm and optional
  evidence disabled, once per uploaded track. The candidate
  `analyze_automatic` instead requires one caller-owned `SharedJobBudget` and a
  `remaining_tracks` count. There is no production automatic-analysis module.

Simply constructing a 600-second budget inside each track call is incorrect.
Calling the existing controller from public CLI without changing its child entry
would recurse; nesting another supervisor/job folder also breaks the GUI's
direct core-job progress discovery. Make one supervised route with one private
worker entry before enabling the evidence bridge.

## Smallest coherent route

1. Add a private `djai.mix_job_worker` entry. It receives one owned launch JSON
   path, verifies its bounded finite schema/path/hash/context, then calls
   `create_mix` once and writes the existing core result JSON to stdout. It is
   internal plumbing, not a new customer option or detector-selection form.
2. Change `MixController._run` to launch that private worker instead of public
   `create-mix`. Keep its worker root and the direct `mix-job-*/result.json`
   placement, progress stages, cancellation, remembered-identity cleanup, logs,
   and existing `_result` verification. Retain the core result separately from
   the supervisor receipt.
3. Route public `cli.main/create-mix` through this same controller/supervisor
   implementation. GUI continues using `MixController` directly. CLI waits for
   actual terminal cleanup and uses the same verified receipt access path;
   interruption requests cancellation and waits for bounded owned cleanup.
4. For a verified worker result, public CLI prints the exact saved core object,
   not a modified copy with a stale `manifest_path`. Preserve exit code 0 only
   for verified complete, 2 for recorded noncomplete. On supervisor failure or
   interrupted worker, publish an owned finite failed core-shaped envelope with
   its own actual `manifest_path`, `job_schema_version`, stage, map paths and
   supervisor reference; do not relay an unverified child complete receipt.
   No output is advertised on that path. Keep evidence of persistence/cleanup
   failure when durable storage or termination cannot be verified.

A thin `run_supervised_mix` helper can perform CLI waiting and receipt access;
it should reuse the controller, not implement a second process owner. It must
not import Tk. Existing CLI parsing/Unicode output remains in `cli.py`.

## Internal whole-job execution context

Add a small `mix_execution.py` boundary and an optional internal
`execution_context` parameter to `create_mix`. The context is a process-local
object reconstructed from the controller's bound launch JSON, not a serialized
callable and not user instructions. Required data:

- context schema/policy version, owned job identifier and launch request digest;
- the enclosing start and absolute monotonic deadline, fixed memory/floor policy
  (600 seconds, 3072 MiB, 256 MiB for this pilot);
- render reserve 90 seconds and later-baseline reserve 10 seconds each;
- source identities, prelaunch implementation inventory and runtime identities;
- owned supervisor/worker roots and provenance paths, plus parent identity if
  used for cooperative parent-exit detection.

The worker rejects malformed, future/reset, expired, mismatched or wider budgets.
Elapsed prelaunch preparation counts against the original deadline. Absolute
monotonic values stay on the same machine/boot; they must never be reused as a
deadline after transfer, restart or remote execution. Test this transport on the
supported Windows and cloud/Linux runtimes rather than assuming cross-host
clock equivalence.

`ExecutionContext.guard` observes deadline, available memory and the owned worker
tree, and raises a typed fatal signal on an observed stop. The outer controller
still performs hard polling/termination during synchronous baseline decoding,
checkpoint hashing, fusion, planner and renderer calls. A callable in the worker
alone cannot interrupt such calls. Optional cooperative cancellation must not
make termination depend on a writable journal or cancellation-marker file.

Construct exactly one `SharedJobBudget` when the supervised core job begins,
using this context's fixed deadline and live guard. Reuse its object identity for
all tracks. For `enumerate(request['tracks'])`, pass
`remaining_tracks = len(request['tracks']) - index - 1`. This counts upload
occurrences even when paths repeat: every requested track remains required.
Guard before/after preparation, each analysis, planning, rendering and final
publication; use the full deadline for planning/rendering and the bridge's
analysis admission reservation for optional analysis. Reserves are policy
allowances, not measured guarantees that a long baseline or render finishes.

For minimal library compatibility, context-free `create_mix` may retain its
documented baseline-only, caller-supervised behavior. It must not silently enable
automatic models with a fabricated supervisor. Public CLI/GUI must always use
the verified supervised context. Tests and documentation should make this
distinction explicit; passing core tests without context is not public routing
acceptance.

## Core analysis and exact existing contracts

Inside `create_mix`'s existing track loop, replace only the supervised analysis
call with `analyze_automatic(source, output_root=folder/'analysis', budget=budget,
remaining_tracks=remaining)`. Preserve `validate_report`, source SHA/timeline
checks, source guards, canonical `maps/<track_id>.json` writes, `completed_analyses`
and progress notification behavior. Retain upload-specific track IDs.

Keep the customer request schema/digest, instruction interpretation, planned
status, all-required source identities, 44100-Hz target frames and exact plan
digest unchanged. Keep the production v1 planner/renderer and controller v1
acceptance for this integration. Effects v2 is a separate reviewed change.
Richer reports may remain `partial`; that does not authorize new instruction
syntax or transform unknown chorus/lyrics/instrument evidence into supported
planning. Baseline timing remains the current authority.

Add only small references to the core result's analysis provenance: each track's
automatic manifest/map paths and byte/semantic identities, branch states and
policy/limits. Do not duplicate large artifacts into stdout or mutate the plan
after its digest. Bind canonical copied maps and automatic originals to the same
report. Recheck successful artifacts, physical model/support/registry files and
implementation identities at the whole-job completion boundary: a branch from
track 1 may change while later tracks/rendering run. Deduplicate repeated model
paths by exact identity; contradictory identities are fatal. Retain finite JSON
and existing bounded result/log contracts. Missing/failed/deferred evidence stays
explicit in maps and manifests and never implies instrumental audio or absence.

## Dependency closure and admission checks

- Bind the entire prelaunch `src/djai/*.py` inventory, private entry,
  `mix_execution`, automatic bridge, `jobs`, registry modules, actual workers,
  lyrics/separation adapters, fusion, contracts, engine/cache/audio and final
  planner/renderer to the same unchanged inventory. Check the worker against
  the controller inventory before optional execution and again before completion.
  A post-import disk hash alone is not proof that already loaded code matched
  that identity at import time; retain the prelaunch binding and fresh-process
  execution boundary.
- Require the actual shared `djai.jobs.WorkerFatalError` class identity and
  subclasses before model execution. Source, integrity, cleanup, resource stops
  and unclassified nonzero child exits stop the whole job, even if a later
  observation looks healthy. Do not recover by exception text matching.
- Apply installed-only registry discovery. Check transitive physical assets and
  registry manifests, required import/dependency availability, supported
  selection, headroom and remaining allowance immediately before execution.
  An installed checkpoint alone does not prove its package/runtime can execute.
  Missing optional assets/packages remain explicit unavailable/failed evidence;
  never install or download on the customer route.
- Lyrics requires an unchanged successful source-bound `sound_candidates`
  artifact; sections requires corresponding verified stems. Validate dependency
  identity immediately before reuse, not merely a key's presence in `outputs`.
  Reject failed/corrupt/mismatched dependency receipts; do not rerun dependencies
  under a fresh budget or bypass the existing vocal gate.
- Worker and automatic-manifest success means execution/publication success,
  not calibrated confidence, language completeness, reliable chorus counting,
  isolated instrument identity or artistic validity. Selected-model failure
  remains conservative fatal where the worker schema cannot prove local recovery.

Disk-space/generated-media budgets, kernel-enforced whole-tree containment and
actual interruption/resume remain separate unclosed requirements. Record observed
PID/birth scope explicitly; hard polling is not proof of unseen-child containment.

## Meaningful integration regressions before promotion

1. Public CLI and GUI each start one private worker and create exactly one direct
   core job, with identical source/request/instruction/plan/output binding.
   Neither route recurses or resets the deadline; CLI returns the exact saved
   result and existing Unicode/exit-code behavior.
2. A 2-, 3- and 20-upload harness captures the actual bridge calls: the same
   budget object, monotonically shrinking allowance, and remaining counts
   `[1,0]`, `[2,1,0]`, and `[19,...,0]`. A duplicate source path still retains
   distinct IDs and upload counts. Delay track 1 and verify later allowances
   shrink rather than returning to 600 seconds.
3. Advance time during prelaunch, baseline, model lookup, fusion, planner, render
   and final hashing. A genuinely supervised outer timeout interrupts a blocked
   private worker; final deadline-only checks catch time spent in the last hash
   pass. Exhausted admission defers optional work without claiming evidence.
4. Installed-but-missing execution dependency, absent checkpoint, failed sound
   gate and absent stems produce distinct retained states and no illicit worker
   launch/download. An exact typed worker fatal error propagates to durable core
   failure; no plan/render follows it. Later restored resources/source cannot
   erase an already observed stop.
5. Mutate a track-1 branch artifact/model/support file or implementation after
   its map returns but during track 2/planning/rendering. Whole-job completion
   rejects it, removes owned published WAV through existing core cleanup, and
   does not enable GUI/CLI output. Include final journal/progress callback mutation
   and journal failure so cleanup remains independent of persistence.
6. Returned enriched maps retain partial/uncalibrated status, original source and
   baseline timing. Existing v1 exact frames, all-upload identities and request/
   map/planning/output hash checks continue to pass; unsupported chorus text
   still stops explicitly. Technical evidence never upgrades unknown to supported.
7. Execute reviewed real local adapters with tiny licensed inputs and installed
   bounded assets under the actual resource gate, then public 2/3/20 cases and
   hidden native success/cancel/retry/new-job checks. Fake adapter passes alone
   cannot establish real model/fusion compatibility or public product readiness.

Implement and verify these boundaries in order: shared context/private entry,
single public supervisor route, bridge/core map binding, final dependency closure,
then real adapter and public/native acceptance. Evidence-aware musical planning
and independent listening/artistic acceptance remain subsequent required work.

## Connected implementation checkpoint (remote verification pending)

The parent reports actual initial route RED: 22 failures, zero errors, 0.85
seconds, receipt `.runtime/cloud-verification/automatic-route-red.xml`. Source
changes now implement the private worker/shared supervisor route, bound
`ExecutionContext`, one `SharedJobBudget`, sticky fatal stops and automatic
analysis on the supervised core path. Context-free library behavior stays
baseline. Whole-job closure retains automatic maps/manifests, completed branch
artifacts, physical selected model/support/registry files, and linked original
worker/journal identities; controller completion retains these hashes as well.
This is the selected evidence/source/runtime closure, not a hash inventory of
every third-party installed package or a security sandbox.

The private worker has no extra resource/model callbacks after `create_mix`
returns: the core owns the final callback-free context/dependency pass and its
independent owned-output failure cleanup. Stdout encoding is configured before
launch validation. Final controller checks and CLI receipt access remain separate
verified-return boundaries. Launch JSON reads are bounded at 2 MiB plus one byte;
closure JSON reads use a hashed finite buffer bounded at 16 MiB plus one byte.

The released shared performance helper is wired into core/controller acceptance,
including after owned-render capture and after the completion callback. It
allows validated v1/v2 execution agreements; the default planner still chooses
v1 bass exchange. No automatic scratch/effect selection or musical promotion is
introduced by the evidence bridge.

The new execution tests remain byte-for-byte at their RED freeze. Parent-directed
fixture correction changes only the new automatic-job fake planner to allocate
all 2/3/20 uploads inside the target timeline with consecutive overlap edges.
The original shared fixture had only two-track geometry, so it could not test a
valid 20-track performance contract. Requested budget/source/uncertainty/mutation
assertions remain unchanged. Legacy CLI fake boundaries now substitute the shared
supervisor, and legacy controller fake Popen reads the bound private launch JSON;
test names and existing request/plan/output/cleanup assertions are retained.

All ten changed Python files passed standard-library AST parsing. No local
project imports, suites, workers, models, downloads or audio execution occurred.
Full connected/legacy/performance remote GREEN and real public/native cases are
pending; this checkpoint is not target acceptance.

Frozen source/test SHA-256:

| Path | SHA-256 |
| --- | --- |
| src/djai/mix_execution.py | f41a964430457a3f30f9e07ec1d8d3e83eda77d4efbd63042cd244ab61cb17a0 |
| src/djai/mix_job_worker.py | 8f0eba42c23543867070b97a61f99df6e617a71297492ddb9795712856d7b7b0 |
| src/djai/cli.py | 99f5e5e5c4a0212f409588f2f08c2a7e53ea4ec1890e761cc9c51ad872561885 |
| src/djai/mix_controller.py | 1d912fdc54e0dad2c6d3d61b945a0a7171a514dee5bc862aa8fee507b1295c94 |
| src/djai/mix_job.py | d02c5dca03b8e6edc79b6f1402732b582d33608a048f7d1f0bb60f7ea7b3ee29 |
| src/djai/automatic_analysis.py | 333ecad55e6a69a11e10c67f666074e63d78c3009a6eeb442c4a24a178c9ae59 |
| tests/test_mix_execution.py | 1bc6dbd2c9fe7f1587c67581803cc33b2d59cfe25aee438375cb08ad5378339c |
| tests/test_mix_automatic_job.py | f1def973efe932dec9fc1a8b946ebc88a97fb421a5223b745f8ba2cabc20cd0b |
| tests/test_mix_controller.py | e1bec500f4b597144237210c0870ccd8f2d37f4a24a262a7cd4d7199490a8fa2 |
| tests/test_create_mix_cli.py | 5b8e35505bc5424f96ea241c3490b27e50a3d7969c8254f93844dc6542f263f9 |

## Final publication regressions and repair freeze

Parent reported actual Actions run 37644395000, source 2b1af5f:
1367 collected, 1341 passed, 6 skipped, 20 failed in 81.301 seconds.
Seven new publication failures reproduced: the genuine final v2 source-header
probe could change output, canonical plan metadata or saved planning after
their last check; the parent did not reject copied-map or persisted-planning
changes before acceptance or after its actual terminal write. The earlier-source
mutation preservation control and genuine context-core parent positive passed.
All 25 performance-contract cases passed. Twelve unrelated integrity-fixture
import failures were assigned elsewhere; the old controller archive fake argv
was adapted to the launch JSON path without changing its archive rejection.

After that observed RED, the final performance audit now precedes the core's
last source/saved/output/plan authority pass, then pure context dependencies
and deadline. The private launch carries mandatory `supervised-automatic-mix-v1`
policy. Every actual controller receipt must retain that policy; deleting an
automatic field cannot downgrade it to context-free library compatibility.

Context core receipts bind ordered canonical map raw and semantic identities
to the original automatic maps retained in source closures. Persisted planning
has a raw and semantic identity matching its embedded chosen object. Parent
acceptance validates these records and retains copied maps, planning and all
original dependencies through terminal publication and public return. Controller
JSON reads are bounded to 16 MiB plus one byte before decoding, including
concurrent file growth. Context-free library behavior remains separate.

The historical fake private-worker boundary now publishes valid explicit policy,
source-bound partial maps/closures and persisted planning. It executes no models;
existing request/plan/output/cleanup tests and names are retained. The nine new
regression assertions are unchanged from the observed RED. Four edited Python
files passed AST parsing only; fresh remote GREEN is pending. This does not prove
artist-quality analysis, autonomous technique choice, whole-tree kernel process
containment or full target acceptance.

| Current edited path | SHA-256 |
| --- | --- |
| src/djai/mix_execution.py | 29694a86508ae0b5aa0aaac309fb6c3c39a231ddba365f85b8e69e2fefd6d531 |
| src/djai/mix_job.py | c3cdd4673da611530b36b2fcd426a3c6f4479bf9e2d115ac1031c7c8b1376fa7 |
| src/djai/mix_controller.py | 7c9fbcc1eccff950fd13e48300368fa4b1128e0124fdb00811696abb5b8de90d |
| tests/test_mix_controller.py | 202d952289ae690c1cf611b24c07c8581ec76132a4eb09b331b76a7d32964047 |
| tests/test_mix_automatic_job.py | 0bf61d07c1ed37c9b9dba9ccdd3b32715a8a349746528b0c0205fc0b95f17c89 |
