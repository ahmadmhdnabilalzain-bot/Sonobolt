# Earned clock ordering and absolute-deadline repair

The original 24-case implementation passed its actual cloud gate before the
supplemental tests were added. The combined 29-case RED then observed exactly
three failures and 26 passes, zero errors/skips, in 57.810 seconds. Guard
`26573372bb4948caba86cf606932abf3` failed with exit 1 after
58.684656517 seconds and observed 196.38671875 MiB peak process-tree RSS.
The two clock callbacks reached genuine completed renders/predictions; one
changed an output after the final proof, and the other changed a prediction
before the old code nevertheless opened the reference. The legitimate
absolute-deadline case was rejected by subtraction rounding. The original 24
tests all remained passing. `ACTUAL-CLOCK-ADMISSION-RED.json` binds the four
retrieved metadata files and exact XML result.

Only `driver_candidate.py` changes. Its original `b0ad4c48...` bytes and
`b6c06594...` GREEN freeze remain in the previously created
`frozen-before-clock-admission-*` archives. The scorer, all 29 test cases,
original harness, protocol, contract and source pins remain unchanged.

The admission comparison now uses the same absolute expression as the real
`ExecutionContext`: `deadline > started + 600`. It does not grant extra time
or change the original start/deadline. The valid binary-floating-point
representation is accepted and an actually larger interval remains invalid.

At the two reference boundaries and terminal publication, the supplied
caller clock now runs before the final original byte/membership proof. Its
observed scalar is retained, and the original clock identity/deadline are
checked by that proof. No caller clock, supervisor, resource, model, writer
or reference callback follows the last proof. A `time.monotonic` callable
captured before work measures the clock-call/proof duration, and that elapsed
cost is conservatively added to the observed caller time for the final pure
deadline comparison. This retains the synthetic fixture clock while
preventing a slow final proof from receiving uncounted time. A stored context
failure also remains fatal. Nonfinite clock values are rejected.

The monotonic accounting assumes the original trusted Python/native runtime;
it is not loaded-instruction attestation or protection against an arbitrary
in-process replacement before capture. Filesystem checks remain bounded
read/check operations, not an atomic filesystem snapshot. The same sampled
outer guard and original 600-second/3072-MiB limits remain required.

No authentic publisher reference parser, corpus acquisition, model run,
default-route change or real-music quality claim is part of this repair.
The current API still accepts an already derived JSON reference. A future
source-pinned publisher JSONL admission seam, with reference content parsed
only after prediction freezing, remains separate and unimplemented.

Only standard-library AST/compile-without-execution and exact small-file
identity checks were performed locally. The unchanged 29-case actual cloud
GREEN and independent source review are pending. Historical release files
intentionally name their original source epoch; the new
`CLOCK-ADMISSION-GREEN-FREEZE.json` is the complete current-folder identity
map, excluding itself.

```sh
PYTHONPATH=src .venv/bin/python -B -m pytest --import-mode=importlib -q development/jam-alt-transition-diagnostic-candidate/test_interval_observations.py development/jam-alt-transition-diagnostic-candidate/test_connected_pair.py development/jam-alt-transition-diagnostic-candidate/test_clock_admission.py --junitxml=.runtime/cloud-reports/jam-alt-transition-clock-admission-green.xml
```
