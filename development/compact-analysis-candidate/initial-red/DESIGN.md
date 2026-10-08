# Lossless compact analysis publication — frozen RED proposal

## Exact scope

This ignored packet contains byte-exact current production copies of
`automatic_analysis.py` and `mix_job.py`. Neither subject has been repaired.
Only a successful actual causal RED authorizes a subsequent source change.
The proposed implementation has two serialization sites:

1. Retain `automatic_analysis.write_json(path, value)` and its two-argument
   signature, temporary file, atomic replacement, finally cleanup, UTF-8 and
   finite-JSON rules. Replace indentation with compact separators.
2. Reuse that writer only for `mix_job.create_mix`'s canonical source-report
   copy. Explicitly create its parent directory, preserving the directory
   creation that the current `cache.atomic_json` call supplies.

Do not change the global cache serializer, request/result/planning serializers,
driver or launcher summary formatting, any parser cap, source/model options,
branch policies, resource budgets, or artifact semantics. The earned summary
proofs depend on their original indented serialization. No fields, frames,
unknowns, alternatives or diagnostics may be dropped or projected.

## Causal connected checks

The first feature case constructs an invented schema-0.2 report with 14,000
strictly ordered in-duration timbre rows. Finite feature vectors and explicit
unknown diagnostic values are scale data, not measured music. Both `pretty >
16 MiB` and `compact < 16 MiB` must be observed inside the test, not assumed
from a filename or production recording. Real `validate_report`, the unchanged
candidate writer, true saved byte/semantic hashes, actual
`capture_dependency_closure` and `verify_dependency_closure` execute. All seven
optional branches remain explicitly unavailable. No recurrence artifact is
invented and no validation function is replaced.

The second feature case isolates the canonical-copy defect. Its controlled
analysis boundary explicitly uses an independent compact encoder for the
original saved automatic report, then the genuine candidate `create_mix` and
real shared `ExecutionContext` retain and verify that report. Existing
`test_mix_automatic_job.automatic_boundary` supplies only its established
analysis setup, planned geometry and render facade; the test replaces its
analysis publisher with the explicit source-bound scale publication. Actual
source headers, report validation, technique selection, canonical publication,
output geometry/hash checks, planning and final authority checks remain real.
The test requires two analyses and a real core render publication before
calling the actual `MixController._verify_context_publication` method. That
method verifies both original and canonical JSON, exact source association,
byte and semantic hashes, closure membership and the unchanged 16 MiB limit.

The controller's expected source rows are independently captured from the two
owned tiny WAV files. This is its genuine metadata admission method contract,
not a process-launch/PID/runtime-provenance qualification. No native worker or
model executes. The existing planner/render fixture is an explicit expensive
boundary; a passing gate is not planner, detector, renderer DSP or artistic
acceptance. The synthetic source durations are unrelated to actual JAM-ALT
recordings. No gold/reference text is opened or embedded.

The same small core/parent route must pass unchanged. A reference-compact map
whose actual bytes exceed 16 MiB must still raise the real
`WorkerIntegrityError` in capture. Existing unknown and Unicode values must
survive exactly. Parent checks must reject later original/canonical byte
changes after successful admission. Nonfinite values and replacement failures
must preserve an existing destination and clean up the owned temporary file.
Saved request, planning and core result keep their original indented format.

## Frozen expectation and execution boundary

Static count: **11 cases: two intended feature failures and nine compatibility
or rejection controls**. This is a prediction, not an executed result. No
target imports, tests, numerical/audio operations or large report allocation
were run locally. Only source reads, byte copies, SHA-256 identities, AST
parsing and compile-without-execution were performed.

Root runs the supplied pytest command through the existing sampled outer
600-second / 3072-MiB / 256-MiB-floor guard. The large invented dictionaries are
constructed only there, inside tests. Assertions do not print the full large
payload. The freeze binds the current entire production Python source tree
and two unchanged fixture modules because their actual contracts are reused.
It is a source epoch, not loaded-instruction attestation or OS containment.

Separately, root's authentic serialization-only observation found original
map sizes 15,732,147 and 17,082,786 bytes, and compact sizes 9,044,275 and
9,993,395 bytes, with exact parsed equality and original semantic hashes.
Those are context for the defect only. Neither recording's content or size is
hardcoded as a fixture exception, and this proposal does not establish that
the subsequent complete musical comparison fits its runtime allowance.
