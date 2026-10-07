# Worker lifecycle candidate after actual RED

Date: 2026-10-07. Ownership is limited to `development/worker-lifecycle-candidate/`. Original `development/staged-worker-lifecycle` source, tests, review and preserved hash manifest remain untouched. The candidate began as exact copies of jobs.py, its 22-case test file and REVIEW.md. Only candidate jobs.py is implemented; the copied regression file is unchanged.

## Actual failing evidence

Parent cloud run `37629210017`, main `95bf6b9`, completed the preserved worker gate: **all 22 worker cases failed**. The full staged run had 39 failures, 225 passes and 3 skips; that broader count is not the candidate result. Read from `.runtime/cloud-verification/staged-red/staged-tests.xml` and `.runtime/staged-ci-log.txt`.

The worker failures included a live child after successful root exit, root PID reuse leaving its known child alive, descendant RSS after root exit escaping the limit, missing exact fatal classes, final-source/code/request/result mutations returning success, and final journal errors replacing the original resource failure. These are executed RED observations, not predictions.

## Implemented candidate

- Public `WorkerFatalError`, `WorkerIntegrityError`, `WorkerResourceError`, and `WorkerCleanupError` classes. Their intended production export is **djai.jobs**. Invalid requested module/resource options remain ValueError; operational source/header/code/publication failures now have explicit fatal identities. Unclassified nonzero child exits remain fatal. No message or arbitrary child exception-name classification grants model-local recovery.
- Source stat/hash frozen before header probing and checked afterward; full source-code inventory plus the executing jobs.py snapshot, exact job request bytes/object and source binding rechecked before launch and on both successful/unsuccessful exit.
- PID/birth map retaining observed child identities after root exit. Discovery does not adopt a reused root PID. Memory sampling includes retained descendants at the root-exit boundary; memory/floor/deadline violations use WorkerResourceError.
- Unconditional independent cleanup before successful result publication. Every remembered identity is freshly checked before termination, the root wait and descendant exit checks use a five-second deadline, denied/unknown ownership fails closed, and the receipt records observed identities and cleanup outcome.
- Bound JSON reads reject nonfinite constants, oversized/nonobject/aliased records and byte changes during semantic reads. Result bytes are bound before cleanup, checked after cleanup, and checked again after supervisor fields and final status publication. Intended objects are copied into a finite JSON value before comparing written records, so publication side effects cannot redefine the intended value.
- Result SHA before supervisor augmentation is retained in the receipt. The final result SHA binds the persisted result after augmentation. Original raw JSON bytes are not separately archived by this candidate.
- First fatal/cancellation exception is preserved across cleanup, invalid-result retraction and two bounded failure-journal attempts. Secondary failures are retained on receipts/exceptions. A failed owned result is removed only through the unchanged owned directory; source files and logs remain intact. Locked/aliased results produce explicit cleanup failure evidence, not a successful return.
- Existing run_worker signature, module allowlist, named output artifact, source/status/result_path and resource fields remain available. Successful results add a supervision block; caller-specific music/timeline validation remains necessary.

## Verification boundary

No candidate tests, inference, FFmpeg, Python import or compile process has run locally. Local review consisted of source inspection, actual RED XML/log inspection, file edits and hashing. The parent subsequently executed the original 22 candidate cases remotely: all 22 passed in its 73-case combined GREEN. This establishes that specific synthetic gate, not Windows execution, whole-tree containment or production promotion.

## Independent review regressions and second actual RED

Read-only review identified gaps beyond the original cases. Ten additional
cases were prepared and the parent executed cloud RED run `37632977280` at
`ddeac54`: the combined 84-case gate had 73 passes, 11 failures and zero errors
in 6.431 seconds. Six failures belong to the worker implementation; four are
the independently owned production optional-branch propagation gap; the final
failure is the separate core serialization-cleanup regression.

- One races root PID replacement during the second child enumeration, after a
  genuine child is already remembered. Replacement-root children must neither
  be recorded as owned nor killed. A fresh parent birth check must occur after
  enumeration, rather than relying on the earlier observation or cached identity.
- Five mutate the source, private implementation copy, request, result or final
  status artifact during the resource observation after terminal publication.
  Final success must follow resource observations with source/request/code/result
  checks and a bound final status authority. These tests alter only private test
  files, not candidate or production code.
- Four load a clone of the actual production `OptionalBranches` source and bind
  `djai.jobs` temporarily to the exact candidate module. Its base fatal type and
  all three subclasses must propagate unchanged instead of becoming an optional
  failed warning/partial map. The attachment boundary is explicitly substituted;
  no fusion/model/decoder execution is claimed by these cases.

The observed six worker failures are repaired in this candidate only:

- Discovery now enumerates children into a temporary snapshot, then obtains a
  fresh root Process object and verifies its birth identity/running state before
  adopting snapshot rows. A replacement discards that discovery while retaining
  earlier genuine child identities for cleanup.
- The final resource observation now precedes the last authority checks. The
  exact terminal status bytes/object are bound after the actual terminal write
  and rechecked together with source/code/request/result after that observation.
  A final observer mutation therefore cannot retain successful publication.

The candidate's 32-case test file is unchanged by these repairs. Production
optional-branch integration and the four exact-class propagation fixes are
owned by the parent. No new local execution/import/test/compile process has run;
these six fixes await fresh parent cloud GREEN. Preserved stage files and their
hash manifest remain unchanged. Local verification is static source inspection
and file hashing, not an AST execution or parser gate.

## Additional final-read deadline RED

The parent confirmed cloud run `37634192346`: all 84 candidate cases passed in
7.688 seconds, including the preceding identity/final-observation/failure-cleanup
repairs. Independent source review then found that moving resource observations
before the final authority pass moved the deadline check before its potentially
expensive file reads too. Completion can therefore occur after `timeout_seconds`
if those final reads consume the remaining allowance.

One new deterministic test arms only after the complete terminal journal is
written, then advances the private harness clock by four seconds while the
final original-source hash is read. Source bytes remain unchanged. The harness
has a three-second timeout; the expected outcome is exact `WorkerResourceError`,
failed status with verified owned cleanup, and retraction of the result artifact.
This distinguishes a deadline failure from source-integrity damage and proves
the intended final-read phase was reached.

The parent executed this exact test remotely in Codespaces: one failure,
32 deselected, 0.12 seconds. Test SHA
`d0aa005c24cb9099389132dd43578fbd1abf4d02ef9694c922bbd3b294bab29c`
and worker SHA
`f3adc67b2bc6da336125618647cebbacec0d4f6061f05517e8ff9ac099b65d8b`
matched the intended inputs. The worker completed without the required fault.
The remote RED receipt is
`.runtime/cloud-verification/final-read-deadline-red.xml`.

After that observed RED, the candidate adds a deadline-only monotonic check
immediately after the final source/code/request/result/status authority pass.
An exceeded allowance raises exact `WorkerResourceError` through the existing
failure/retraction path. No new process or memory observation runs after those
bindings. Test source remains unchanged; no local tests/imports were launched.
The current 33-case worker GREEN and production integration await the root.
With the 52 core cases, the combined candidate gate has 85 cases.

## Retained limits

- `containment_mode=observed_pid_birth` and `unobserved_descendants_excluded=True` are explicit. Successful cleanup covers remembered identities only. Fast-root/unseen-child and teardown/unseen-grandchild gaps remain until the separately reviewed pre-execution Windows Job Object boundary is implemented and tested. This candidate does not prove whole-tree containment or a security sandbox.
- RSS is a sampled remembered-process value, not a continuous kernel maximum. Source/implementation hashing and final JSON writes are checked before/after finite operations, not interruptible halfway through each hash. Final deadline/floor checks reject success if the sampled total budget has expired.
- The real Windows Popen handle, AccessDenied behavior, root launch/discovery race, unclassified real worker failures, and actual installed-model execution remain runtime gates. The deterministic cloud harness substitutes those process/audio boundaries.
- Fatal worker types must be propagated by R5 adapters and by any legacy optional-branch wrapper before branch-isolation acceptance. Adding types alone does not correct wrappers that catch every Exception and mark the failure partial.
- Runtime/model-file inventory closure is owned by the R5 adapter's separate final physical-asset checks; the generic worker code/source/request/result contract does not assert every model or external library file was immutable.
- Initial source/header or owned-directory/status preparation failures can occur before a running job receipt exists; the raised exact fatal exception is authoritative. A failed journal may leave stale on-disk running state. Consumers must require a successful execution result plus bound final artifacts, not infer success from the existence of a JSON file.

The parent retains production integration, workflow and remote-gate ownership. Full musical understanding, autonomous artistic selection and full-target readiness are unchanged by this infrastructure candidate.
