# Earned local-transition planner archive

This directory preserves all **13 observed files** from `.runtime/staged-local-pulse-planner` byte-exact, including the complete five-file initial RED archive. `ACTUAL-GREEN.json` is the fourteenth record; this note and `ARCHIVE-FREEZE.json` are additional archive metadata. No source, test, original design, manifest or original receipt was rewritten during archival.

The exact staged implementation passed eleven tests under guard `0321fe987d9c44ae8206b66850f0b0d2`: 11 passes, zero failures/errors/skips, JUnit 7.127 seconds. The complete guard reported 8.043527153 seconds and 180.55859375 MiB sampled peak process-tree RSS, with its original 113-source inventory unchanged. Four literal returned metadata files, exact command and stream hashes are bound in `ACTUAL-GREEN.json`. The root's separate 134-identity postcheck and independent source review were clear.

The repair checks local interval stability only in used incoming/outgoing overlap windows and preserves the existing paired-pulse residual tolerance. It does not change pulse arrays, cues, indices, full-report identities, tempo/capacity/search rules, requested frames, all-source inclusion, no-three-deck geometry or unsupported chorus instructions. The real-media tests exercise request preparation, report validation, planning, technique selection and actual rendering with controlled estimated rhythms. They do not establish musical accuracy, expert taste or completion of the authentic fixed pair.

## Permanent regression adaptation

`tests/test_local_pulse_planner.py` was prepared separately from the frozen candidate test. All ten test-function ASTs and all eleven parameterized cases/assertions are unchanged. Only `ROOT`/`HERE` and the `planner` fixture differ: it loads the current production `set_planner.py` and snapshots the current `src/djai/*.py` membership and full byte identities before execution, then verifies them afterward. It does not require historical release hashes or a fixed module count in future CI. At preparation, that production snapshot covers 113 files. The candidate test's original historical pin behavior remains archived unchanged here.

The permanent test has only been statically parsed/compiled during this archive task. Root owns exact planner integration and the production regression run. No production planner edit, local test/import, audio/model operation, cloud job, Git change or deletion was performed by this archive task.

## Historical authority semantics

`RED-FREEZE.json`, `GREEN-FREEZE.json`, `SOURCE-PINS.json`, the initial archive and their original source-path records belong to their recorded epochs. In particular, the old production planner hash was correct while the repaired candidate was being tested. A later integration intentionally changes the live production file; this archive does not rebase old pins or assert that historical external rows still describe a future checkout. `ARCHIVE-FREEZE.json` binds preserved archive contents, the literal returned GREEN metadata and the newly prepared permanent regression source; it is an archive identity record, not fresh production admission.
