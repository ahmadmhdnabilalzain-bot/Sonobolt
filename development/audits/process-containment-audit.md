# Windows process containment: ownership gap and required boundary

Date: 2026-10-07. Independent static review plus Microsoft primary documentation. No process, test, inference, compile, dependency installation, or containment implementation was launched. Production and staged source files were read only. The staged worker RED checkpoint remains unchanged.

## Conclusion

**Remembered PID/creation-time cleanup proves exit only for identities that were observed. It cannot prove the whole launched process tree has exited.** For DJAI's ordinary local subprocesses on Windows, a Job Object assigned before the worker executes is the coherent next containment boundary. Creating a process suspended, assigning it, and resuming only after successful assignment closes the launch/discovery gap. This recommendation is an engineering inference from Microsoft's documented suspended-thread and inherited-job behavior; it has not been implemented or verified locally. [Process creation flags](https://learn.microsoft.com/en-us/windows/win32/procthread/process-creation-flags), [Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects).

## Exact local gap

| Current path | Observed mechanism | Remaining gap |
| --- | --- | --- |
| `src/djai/jobs.py:45` | Popen starts immediately; first Process lookup follows; sampling stops at root exit | A fast launcher can create a surviving child and exit before lookup. No identity survives to cleanup. |
| `src/djai/mix_controller.py:431` | Popen followed by root birth capture; children sampled below the current identical root | Root birth capture and child discovery both occur after execution begins. More frequent polling cannot remove this interval. |
| `.runtime/staged-r6/mix_controller.py:510` | Same launch interval; improved remembered-child cleanup and explicit cleanup status | Retaining known children repairs orphan tracking but cannot recover children never seen. `refresh_cleanup()` verifies the remembered set, not every possible descendant. |
| `scripts/run_guarded_check.py:59` | Immediate Popen; sampled root descendants; final traversal only while root is live | A successful check root can exit while an unseen child remains; its retained peak RSS is a sampled value, not a continuous tree-wide maximum. |

PID plus birth time is still necessary when inspecting or signalling individual processes: it prevents selecting a reused PID. It is not a membership registry. A child can spawn a grandchild between the last discovery and termination; killing the child first can make that grandchild undiscoverable. An empty remembered set, a stopped supervisor thread, and a stopped root handle do not close this gap. The native functional driver's additional identity checks are correspondingly limited to remembered identities.

## Minimal local Windows strategy

Use one small shared Windows launcher/owner abstraction through ctypes and Kernel32; no new installed dependency is required in principle. A feasible interface is `launch(argv, cwd, env, std_handles)`, `poll_root()`, `query_accounting()`, `terminate_and_verify(deadline)`, and idempotent `close()`. Its implementation must own the job/process/thread handles explicitly; callers must not close them independently.

1. Create an unnamed private Job Object. Set `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`; set neither breakaway flag. Do not give its handle to the child. This constrains ordinary children to inherited job membership and makes the last job-handle close a crash-cleanup mechanism. [Basic job limits](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_limit_information).
2. Create the exact approved executable with `CREATE_SUSPENDED`, `CREATE_NO_WINDOW` and a Unicode environment, retaining both returned process and primary-thread handles. Assign the process to the private job, verify success, and only then resume its primary thread. If creation, assignment, accounting setup, cancellation checks or resume fail, terminate/wait the owned suspended process, close every owned handle, and fail without executing it uncontained. [Process creation flags](https://learn.microsoft.com/en-us/windows/win32/procthread/process-creation-flags), [AssignProcessToJobObject](https://learn.microsoft.com/en-us/windows/win32/api/jobapi2/nf-jobapi2-assignprocesstojobobject), [ResumeThread](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-resumethread).
3. Observe root exit separately from job membership. On cancellation, timeout, resource failure, publication failure or ordinary root exit with residual members, use `TerminateJobObject`. Keep the job handle open while verifying the job becomes empty within a fixed deadline. A successful termination call requests termination; it is not the final empty-job receipt. [TerminateJobObject](https://learn.microsoft.com/en-us/windows/win32/api/jobapi2/nf-jobapi2-terminatejobobject).
4. Query `JobObjectBasicAccountingInformation.ActiveProcesses` until zero; preserve final accounting before closing the job handle. Publish cleanup success only after a successful query confirms zero, root exit is verified, and no launcher/cleanup thread remains active. Query/permission/timeout failures prohibit completion. Do not assume waiting on the job handle is a general all-processes-exited signal. [Job accounting](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_accounting_information).

Windows 10 and Server 2016 also document creation-time `PROC_THREAD_ATTRIBUTE_JOB_LIST` assignment through STARTUPINFOEX. It may avoid a separate assign/resume interval, but needs its own attribute-list allocation, cleanup and compatibility tests. It is an alternative to evaluate, not a proven drop-in Python setting. [UpdateProcThreadAttribute](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-updateprocthreadattribute).

Local CPython `C:/jcad-ci/toolcache/Python/3.11.9/x64/Lib/subprocess.py:1538` obtains the thread handle from `_winapi.CreateProcess`, then closes it at line 1561. Its shown startup attribute handling uses `handle_list`. Therefore adding `CREATE_SUSPENDED` to today's Popen call alone would leave no retained public thread handle to resume; post-launch job assignment alone still races. A dedicated owner must retain the creation handles or use a properly supported creation-time job-list path. Do not obtain a primary-thread handle later by sampling threads.

## Nested jobs, handles and resource semantics

- DJAI may itself run below Codex or a guarded runner's job. Windows 8+ supports nested jobs when a valid hierarchy can form; UI restrictions and other assignment conditions can cause failure. Test this host's real hierarchy. Do not solve assignment errors by silently enabling breakaway or launching uncontained. A failed assignment must stop the still-suspended child and retain its Windows error. Do not terminate an inherited outer job; DJAI owns only its private inner job. [AssignProcessToJobObject](https://learn.microsoft.com/en-us/windows/win32/api/jobapi2/nf-jobapi2-assignprocesstojobobject), [Nested Jobs](https://learn.microsoft.com/en-us/windows/win32/procthread/nested-jobs).
- Last-handle kill depends on handle ownership. An inherited/duplicated job handle retained by a child delays that mechanism. Keep job/process/thread handles private; inherit only explicitly required log/pipe handles. Use an exact application path, mutable Unicode command buffer, correct argument quoting, and an explicit handle list for stdio in a multithreaded GUI. [CreateProcessW](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw).
- Job memory limits constrain committed virtual memory, which differs from today's summed RSS. Preserve separate fields for job commit limits/peak and sampled RSS; do not rename one as the other. A commit denial can manifest as a child allocation error, so record the containment policy and available violation evidence instead of guessing from error text. System available-memory floor and wall-clock deadlines still need explicit supervisor checks. [Extended job limits and peaks](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_extended_limit_information).
- Completion-port messages are useful observations; general message delivery is not guaranteed, and PID messages can refer to reused IDs. Subscribe while the job is inactive if used, but verify actual accounting rather than promoting a missed or observed message into proof. [Job completion-port notifications](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_associate_completion_port).
- Cancellation can race with launch, assignment, resume, cleanup and journal publication. Serialize owner state transitions. A cancelled request must not resume its suspended worker. A failed status write must not prevent termination; a termination/empty-query failure must not leave `cleanup_complete=True`. Keep the original typed error and record secondary cleanup/persistence failures.

## Scope boundary

Microsoft specifies inherited membership for ordinary CreateProcess children and explicitly excludes children created through Win32_Process.Create. Thus Job Objects are a containment mechanism for the approved direct local subprocess execution path, not proof against every possible external broker/service launch. The worker contract must exclude such delegation or explicitly account for it. This is not a security sandbox. [Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects).

Suggested receipts distinguish `containment_mode`, `assigned_before_execution`, `breakaway_permitted`, `final_job_active_processes`, `remembered_identity_checks`, `root_exited`, `cleanup_complete`, and unavailable evidence. Existing historical receipts remain sampled tracking evidence; do not retroactively label them complete kernel containment.

## Required tests before promotion

### Deterministic API/fault cases

- Job creation/configuration/assignment/query/resume failure: the child is never resumed uncontained, all owned handles close, first failure survives journal failure.
- Cancellation before CreateProcess, while suspended, after assignment, at resume, and during cleanup: no unintended resume or successful publication.
- Resume occurs only after assignment; no breakaway flags or child job-handle inheritance; cleanup is idempotent without duplicate-handle close.
- Nonzero root exit, late source/request/code/result mutation, and status-journal failure still terminate/verify the job before returning.
- TerminateJobObject failure, nonzero ActiveProcesses until deadline, dropped completion notifications and unavailable accounting all fail closed.
- Correct ctypes structure sizes, pointer widths, Windows errors, Unicode paths/arguments and handle lifetime on the actual architecture.

### Guarded real Windows subprocess cases

- A tiny root immediately spawns a sleeping child and exits before the first psutil sample; a surviving child must remain in the job, then be terminated and counted to zero.
- A child creates a grandchild during cancellation; neither survives, even if PID discovery misses it.
- Forcefully terminate the supervisor holding the sole noninherited job handle; the contained tree exits. This is crash cleanup, not persistent resume.
- Run below the actual guarded runner/desktop hierarchy and verify nested membership, parent limits, failure behavior, and that an unrelated sentinel stays alive.
- Attempt explicit breakaway in a tiny owned fixture; confirm it fails or remains contained under the selected no-breakaway policy.
- Verify logging/pipes/Arabic file paths, commit-budget accounting, available floor, deadlines and final empty-job checks. Keep allocations tiny until a specific guarded memory slot is available.

Fake ownership tests and these tiny runtime cases are infrastructure evidence only. They do not establish real-model success, comprehensive branch isolation, artistic DJ performance or full-target readiness.
