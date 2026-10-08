# Earned clock-metadata admission repair

## Actual causal RED

Guard `20acf0cb254c4cc0b40c1b5039f44bdd` executed the unchanged original ten cases
plus eight supplemental cases: **18 collected, 6 failed, 12 passed, no errors or
skips, 32.182 seconds**. The outer sampled guard finished failed/exit1 in
33.165536957 seconds with 193.6328125 MiB peak tree RSS. The failed guard does
not supply a final source-inventory assertion; the parent separately verified
25 candidate and 21 production/readiness identities before and after.

The six feature failures were the published quantized-clock positive, three
ignored explicit clock-authority corruptions, the missing connected deferred
clock read and the reached terminal clock-file mutation returning stale
complete scores. All original ten cases and both new rejection controls passed.
`ACTUAL-CLOCK-QUANTIZATION-RED.json` binds all four raw receipts exactly.

## Two changed candidate files

`publisher_reference.py` adds a bounded optional `_clock_proof` admission. It
reads the original preparation buffer with the same full SHA, size and physical
identity checks as the existing JSONL reader. It requires one selected item for
each original source SHA and compares both stored original byte identities with
the caller's original source byte count/SHA. Saved local paths remain provenance
inside the immutable metadata buffer; they are not treated as portable current
filesystem authority.

The saved analysis report's native sample rate and six-decimal clock must equal
the prepared header evidence. A rational rounding interval identifies candidate
integer frame counts; the actual report's six-decimal rounding rule must admit
exactly one. This count is labelled inferred, not decoder-observed. Exact integer
ceiling then relates that count to the declared retained 16 kHz frames. Retained
duration, item duration and the rounded recorded difference must agree. There is
no global floating-point tolerance, gold-time adjustment or material-mismatch
exception.

The parser preserves all existing selected line IDs and times. New provenance
keeps the original clock-file identity and ordered `source_clocks` rows with
both clocks/rates, retained frames, explicitly inferred native frames and an
unknown interval between the two declared endpoint clocks. The interval is a
clock discrepancy, not evidence of audible samples, silence or voice absence.
The clock file is rechecked against its original bytes and physical identity
before returning admission.

`driver_candidate.py` adds only two conditional operations for this descriptor:
capture the original saved report's sample rate with its source SHA/duration;
then, after both actual render publications and frozen predictions, require the
returned clock reference to equal the original descriptor and retain that file
in the existing byte/physical authority map. The original terminal callback
ordering rechecks it before accepting scores. No early raw-reference read is
added. The legacy derived JSON and publisher exact-clock routes are unchanged.

## Preserved epochs and validation scope

The prior parser, driver, original GREEN freeze and supplemental RED freeze are
byte-exact in `frozen-before-clock-quantization-*`. All 18 test cases and both
fixtures remain byte-identical, along with the scorer, fixed protocol and source
pins. Historical freezes intentionally describe their historical source epoch;
`CLOCK-QUANTIZATION-GREEN-FREEZE.json` is the new full-folder current map.

Local checks were limited to source AST/compile-without-execution, exact small
file hashes, receipt parsing and integer arithmetic. No project module imports,
test execution, audio decode/read, model execution, acquisition, environment
change, production edit or cloud launch occurred locally. Parent actual GREEN
and independent source review remain required before promotion.

This repair does not prove that the authentic decoder will match the prepared
header. Any genuine mismatch must be rejected using the original source pair;
no replacement source or alternate clock is sought. The authentic launcher,
original supervisor grant, cold-budget fit and musical quality remain separate
gates. The original 600-second/3072 MiB/256 MiB policy is unchanged.

```text
PYTHONPATH=src .venv/bin/python -B -m pytest --import-mode=importlib -q development/jam-alt-publisher-reference-candidate/test_publisher_reference.py development/jam-alt-publisher-reference-candidate/test_clock_quantization.py --junitxml=.runtime/cloud-reports/jam-alt-clock-quantization-green.xml
```
