# Direct isolated launch through the existing supervisor

The new jobs.py is an exact copy of production src/djai/jobs.py, original SHA
7614a7f07d76b9c4d9066305444052dea16412353b05a61d0338e0bb2e849e14,
with only a new run_isolated_worker NotImplementedError stub appended for RED.
Production is not edited. The implementation described below follows actual
RED; legacy calls still use their original module launch route.

## API and approved launch

run_isolated_worker(source,output_root,selection=...,timeout_seconds=...,
memory_mib=...,scan_audio=None) accepts the reviewed installed selection, not an
arbitrary executable, module or caller command. Deadline/memory remain bounded
by the caller's remaining allowance and the fixed600s/3072MiB ceiling. The real
default observer must independently validate original/stem FLOAT data; the
optional test observer does not establish supervision or actual audio truth.

After actual RED, refactor minimally within the same jobs supervisor to derive:

`[selected_interpreter, '-I', '-B', selected_worker, '--request-sha256', original_sha,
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

## Actual RED and candidate implementation

The parent inspected23test/23fail, zero errors/skips,1.104s; guard
a50ce50503cd40229fd466f500d0e017. Original RED XML and guard receipt are retained
at .runtime/cloud-reports/direct-supervisor-red.xml and its -guard.json sibling.
The unchanged test file SHA remains
515e4fa842af69c06572591d71f332a3d1edc8a07ebd0e4737d89b38f9f6bd48.

After that RED, run_isolated_worker now prepares original selection/helper-code/
full-source geometry authorities and routes into the existing run_worker body.
Only an internal fixed Spleeter route uses the selected interpreter and script;
all legacy calls retain their existing module argv, limits and owner. -I excludes
user site/PYTHONPATH script import changes; sibling helpers load by fixed file
paths and are inventoried. All supervision/cleanup remains in one Popen owner.

The wrapper starts the allowance before helper imports and original decoding;
the shared supervisor retains that start, checks it again immediately before
launch, and reuses its existing final deadline check. The shared authority pass
also retains original selected assets, helper source hashes, caller selection
JSON and the measured derivative closure after observers and terminal writers.
Full-source geometry is compared before the reviewed publication helper scans
the five actual files. Its raw JSON hash is kept separate from the final decorated
result publication; the remaining original dependencies are immutable.

Only this candidate jobs.py was changed. No production integration, local tests,
process execution or numerical imports occurred. The default audio observer
uses the existing original WAV inspector and therefore allocates source arrays;
actual cold-run parent/child resource costs require the later bounded PJS gate.
The selected worker still requires reviewed __main__ activation after its own
backend/entry GREEN. A fake-process pass cannot establish real interpreter or
TensorFlow execution, process containment or separation quality.
