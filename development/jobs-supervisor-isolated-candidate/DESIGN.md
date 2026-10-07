# Direct isolated launch through the existing supervisor

The new jobs.py is an exact copy of production src/djai/jobs.py, original SHA
7614a7f07d76b9c4d9066305444052dea16412353b05a61d0338e0bb2e849e14,
with only a new run_isolated_worker NotImplementedError stub appended. Existing
job functions/classes and behavior remain unchanged. Production is not edited.

## API and approved launch

run_isolated_worker(source,output_root,selection=...,timeout_seconds=...,
memory_mib=...,scan_audio=None) accepts the reviewed installed selection, not an
arbitrary executable, module or caller command. Deadline/memory remain bounded
by the caller's remaining allowance and the fixed600s/3072MiB ceiling. The real
default observer must independently validate original/stem FLOAT data; the
optional test observer does not establish supervision or actual audio truth.

After actual RED, refactor minimally within the same jobs supervisor to derive:

`[selected_interpreter, '-B', selected_worker, '--request-sha256', original_sha,
  original_request_path]`

from the frozen selection. Use one Popen and the existing observed PID/birth
owner, resource sampling,256MiB available floor, cancellation/cleanup deadline,
typed fatal exceptions and journal-independent cleanup. Do not forward through
a second worker/subprocess or create a new supervisor. The selected worker's
future __main__ delegates to isolated_entry; all backend/entry/runtime/helper
sources and native/prefix/external dependencies remain frozen in the manifest.
Set GPU hidden/CPU2/no-bytecode environment before the initial numerical import.

Check full original sample geometry independently before launching and require
the returned source geometry plus allfive derivatives to agree. This closes the
consistently truncated canonical+fourstem case even if every derivative agrees
with a falsified record. Reuse the reviewed runtime selection/publication helper
for model/configuration/named finite stem validation and original dependencies.

## Publication authority

Return isolated_execution with the original selection_sha256 and exact physical
dependency closure. Model/runtime/helper/code/source/request/output expectations
must remain their originals after decoder/scanner/process/resource and terminal
journal callbacks. Do not recompute expected hashes to accept changed assets.
Apply the final deadline-only check after the last file-authority reads.

Raw separation.json identity belongs to the existing
worker_result_sha256_before_supervisor_fields authority. Once supervisor fields
are written, final JSON is bound by the supervisor result/status publication
chain; do not place a stale raw hash of that same mutable result path into a
post-decoration file closure and then claim it is the final file hash. Derivative
and installation file hashes remain unchanged. Late failures retract the owned
result while preserving original input/logs; no output is advertised as complete.

## New23 RED cases

Tests reuse the actual production lifecycle Harness, real unchanged cache
identity/journal implementation and candidate jobs copy. Only Popen/psutil/time,
source header/scanner and external worker inference are explicit synthetic
boundaries. Real tiny original/canonical/stem WAV and JSON bytes are created.

Cases cover one exact selected launch/CPU/closure, resource widening rejection,
stale asset preflight, descendant RSS after root exit, memory floor, deadline,
nonzero child exit, cleanup failure, failed-journal independence, root PID reuse,
eight terminal source/code/dependency/artifact mutations, late scanner model-receipt
rebase and consistently shortened full derivatives. No local tests or imports
executed; actual RED is pending the parent guard.

This retains the existing observed-process ownership limitation: a descendant
never seen during sampling is outside this cleanup proof. It adds no Windows
Job Object/pre-execution containment claim. Actual installed PJS inference and
resource measurements are separate acceptance gates.
