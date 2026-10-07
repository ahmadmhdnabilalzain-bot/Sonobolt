# Fixed verifier lifecycle measurement

Status: **source-only probe; parent-owned actual run pending**. The candidate's
unchanged 41 cases passed actual GREEN: 41 passes, zero errors/skips, 3.000 seconds,
guard `2ad8fe179df448edb4ae8a8eae44c847`. This establishes those behavioral tests,
not authentic large-inventory performance or model execution.

`measure_verifier_lifecycle.py` performs exactly three separately profiled phases:

1. Genuine original `installed_selection` on the sealed v2 runtime/model.
2. `FrozenSelectionVerifier` construction, including its genuine original full
   schema/tree/hash verification. This baseline is not a populated content cache.
3. One candidate repeat, which reads every original selected asset's full bytes
   once and retains physical identities, exact trees and original expectations.

The returned selection's original canonical JSON is retained throughout phases,
report preparation and stdout/flush. No current file can refresh that expectation.
Phase times and function-call/self/cumulative statistics are reported distinctly;
initial verification cost must not be hidden inside a reported fast repeat.

## Original authorities and supervision

The new script pins and reuses the original `measure_audits.py`, exactly 9538 bytes
and SHA `a149c8f096ce8e7fb4b9a7112a012d5bf9408710126ad73965661a1ac1deb657`.
It retains that probe's exact six original v2 model/runtime/setup/helper pins.
Before loading the candidate, it requires exactly 8266 bytes and SHA
`964154a842eba4847bc0a08027fd8b0db89db839b9fde40b48d5b0083164eaff`.
The original probe, candidate and all 41 tests are unchanged by this measurement.

The command is fixed; it provides no paths, versions, limits or policy overrides:

```text
.venv/bin/python -B development/spleeter-performance-candidate/measure_verifier_lifecycle.py --run
```

Run it only inside the existing serialized project guard, retaining the original
600-second whole cap and 3072 MiB process-tree ceiling. The script verifies the
authentic ancestor's project guard path and original `/proc` PID/parent/birth
identity, and rechecks it through return. Its timer starts before bootstrap
source reads and helper loading. No model/numerical import, source decode,
package operation, environment mutation or file write is included. JSON goes
only to guard-owned stdout. A nonzero return or failed outer guard invalidates
any earlier printed measurement object.

After stdout writes and flush complete, the probe rechecks original small
code/receipt pins, original in-memory selection bytes, numerical-import absence,
guard identity and deadline. This is deliberately **not an unreported fourth
full asset audit**. The last full selected-asset byte proof is the measured
candidate repeat. The measurement report states that scope; actual future model
publication still requires its separately defined full terminal closure.

## Reading the result

The earlier unchanged probe observed original discovery at 61.912 seconds and
original repeated verification at 57.204 seconds under cProfile, each making
41696 `_file` calls. Its entire guarded run took 119.535 seconds. The new probe
does not overwrite that receipt or imply the same cache state.

Expected evidence is actual original-discovery, genuine-baseline and repeat
costs on the same pinned inventory. Report the distinct totals and function call
counts; do not sum overlapping cumulative times or present profiled timings as
unprofiled inference time. Profiling adds overhead and later filesystem reads
can benefit from caches. Logical byte verification does not measure physical
disk traffic.

File hashes do not attest every loaded instruction or immutable callable
identity. The outer launch must bind the new development script before it runs.
The inherited declared external-file inventory remains nonexhaustive for OS,
loader and other dynamically loaded dependencies.

Even a materially faster repeat does not establish that full-source PJS
separation and connected section analysis fit the original budget. Integration
into a distinct reviewed runtime and actual end-to-end execution remain separate
gates; the sealed v2 runtime is untouched.

Local verification is limited to AST parsing/compilation without execution and
small source byte hashes. The parent owns the actual cloud measurement.
