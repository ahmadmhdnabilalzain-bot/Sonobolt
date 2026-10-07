# Legacy inference worker lifecycle: prepared RED checkpoint

Date: 2026-10-07. Exclusive staging ownership: `.runtime/staged-worker-lifecycle/`. Production `src/djai/jobs.py`, scripts, and production tests have not been edited. No test, Python import, inference, FFmpeg, compile, or profiling process was launched. The clone is **unchanged baseline code**; fixes are deliberately pending the parent's guarded RED execution slot.

Baseline jobs.py SHA-256: `ec0d4c93fa46638444ae4918a657b65a8fcb934834c9386efd5f108d64f25211`.

## Current defects visible in the baseline

- `run_worker` loops only while the launched root's `poll()` is None. Children discovered in an earlier iteration are not retained by PID/creation-time identity. Their memory is no longer sampled when the root exits.
- The finally block skips process cleanup entirely after root exit, even when a previously observed descendant remains. When the root is live, the final traversal does not verify the root's birth identity. It kills discovered children without waiting for their verified exit; the root's `wait()` is unbounded.
- Source hash/stat validation occurs before result loading/publication. There is no frozen implementation inventory or job-request binding, no result hash recheck, and no source/code/result check after the final status journal write. Mutations during publication can return success with stale evidence.
- A final `atomic_json(status_path, status)` failure can replace a resource/source failure. Status is set complete before finally performs cleanup; no explicit cleanup-complete evidence is published.
- Resource/source/supervisor failures are ordinary ValueError or OSError. Callers cannot distinguish fatal integrity/ownership failures from model-local faults through exception identity.
- Existing matching tests substitute `run_worker`; they cover caller wiring, not its real process ownership. Copies are retained in `caller-tests-reference/` as reference only. Some rely on helpers elsewhere in production tests; this folder is not the worker gate.

## Prepared tests

`test_worker_lifecycle.py` defines **22 deterministic cases**, not an executed pass/fail count. Each loads a private temporary clone of staged jobs.py. Source/header probing and process APIs are substituted; no child process or decoder launches. Mutation tests modify only private test files. Harness process identities distinguish the launched Windows-style handle, a remembered child, a reused root PID, and an unrelated process.

Cases cover:

- Root success while a remembered descendant remains; cleanup must complete before success.
- Root PID reuse; the unrelated replacement and its child are never adopted or killed, while the previously owned child still exits.
- A remembered descendant's RSS rising after the root exits.
- Typed memory, available-floor and deadline failures, all with cleanup.
- Terminal-journal I/O failure preserving the original resource failure.
- Result-publication I/O failure after root exit still cleaning the owned child.
- Source, implementation, request and result mutation at result-publication and terminal-journal boundaries.
- Typed source mutation during execution and a descendant refusing to exit.
- Unclassified nonzero worker exit remaining fatal, rather than becoming model-local through a string/type-name guess.
- Source/implementation/request validation even when the worker exits unsuccessfully.

These tests require the proposed fatal classes to be introduced after RED: `WorkerFatalError`, `WorkerIntegrityError`, `WorkerResourceError`, and `WorkerCleanupError`. They catch the actual exception before asserting its exact shared class identity, rather than classifying exception messages. No failure text is used to decide recovery.

## Minimal shared ownership design

Retain one process-tree owner with an original Popen handle and a map of PID -> creation time. Capture the root's birth time immediately after launch. Discover new descendants only under the still-identical root; retain known child identities after root exit. Sampling iterates fresh identity checks across the remembered set. Memory/floor/deadline checks must still cover the final root-exit boundary before descendant cleanup, and retained peak measurements remain in failure receipts.

Cleanup must run independently of journal writes and result validation. Recheck birth identity before each kill; the original Windows Popen handle can stop its launched root without selecting a reused PID. Use a monotonic cleanup deadline and verify root plus all remembered identities have exited. AccessDenied or an identity/exit check that cannot be completed is a typed cleanup failure. Failed cleanup publishes `cleanup_complete=False` when possible and prevents successful return. The same mechanism can later replace duplicate controller logic, but avoid simultaneously refactoring working controller code during this dependency closure.

Freeze the source hash/stat/header binding, the exact canonical job request and its file hash, and the executing implementation inventory before launch. Check them on both success and child failure. Validate the worker artifact's complete/source binding before adding supervisor resource fields; retain its hash across cleanup and re-read the final persisted artifact after publication. Capture the final artifact hash and recheck source/request/code/result after provenance and status recording immediately before returning. A failed late check must retract a complete status/artifact owned by this job or rewrite failure when possible; preserve source originals and logs.

Preserve the first typed failure across cleanup and persistence attempts, recording secondary faults separately. A journal failure with no earlier failure is fatal publication failure. No successful-looking snapshot may be returned because logging or cleanup failed. Publication checks include the job-request identity even when the child's error is otherwise unclassified.

## Shared exception and R5 adapter contract

- `WorkerFatalError`: common fatal supervisor boundary.
- `WorkerIntegrityError`: source/header, request, implementation, result or publication binding failures.
- `WorkerResourceError`: process-tree memory, available-memory floor and total deadline failures.
- `WorkerCleanupError`: ownership, access or bounded-exit verification failure.
- An unclassified child execution failure is fatal. Legacy `worker-error.json` stores arbitrary `type`/`error` text; source/model/code failures can share ValueError. It cannot establish model-local recovery.
- Missing/unavailable installed model registry entries can be recorded as unknown **before launch**. Recoverable execution faults require a future validated failure-kind schema; no such classification is invented here.

R5 automatic-analysis adapters must import and use these exact shared class identities with `isinstance`, including through injected independent producers. They must propagate fatal supervisor errors and any remaining cleanup failure. The staged bridge cannot claim branch-isolation acceptance until this dependency and its own adapter/source/provenance gates execute successfully. This conservative policy may produce fewer useful branches; it does not establish calibrated music decisions.

## Remaining limitations

### Import isolation prepared before guarded RED

The harness now registers a clearly synthetic `djai.audio` module before loading either cache.py or its private jobs.py copy. Its ROOT is the actual DJAI root; probe and hidden-window settings are explicitly substituted. `executable()` raises if unexpectedly used, so no decoder discovery or fingerprint decoding is silently simulated. This avoids importing the production audio module's NumPy dependency for these narrow process-lifecycle cases.

The harness loads the unchanged production `src/djai/cache.py` under a temporarily registered `djai.cache` name. Its real `file_hash` and `atomic_json` execute; real lightweight `djai.contracts` remains available. The temporary module registrations are restored by pytest's monkeypatch teardown, so a cached synthetic executable reference cannot contaminate later gates. Each private jobs module is registered before execution to support normal module introspection. No hash/JSON implementation is replaced; only the intentional audio boundary and process/time APIs are substituted.

Static import inspection finds cache.py imports only standard libraries plus `.audio` and `.contracts`; contracts.py imports standard dataclasses/json/math/re, and djai's package initializer defines its version only. This is static evidence, not a measured imported-module/RSS receipt. No test or Python import has yet run. The worker clone remains unchanged, and all 22 cases remain prepared rather than executed.

No fixes or RED/GREEN execution are claimed. Fake-process cases do not prove Windows kill/wait behavior, child discovery before the first sampling interval, actual AccessDenied behavior, escaped grandchildren created between snapshots, or real model execution. Those require guarded runtime cases after the bounded shared owner is reviewed. Unknown process identities must fail closed; unrelated processes must remain untouched. Full DJAI and artistic acceptance remain separate.
