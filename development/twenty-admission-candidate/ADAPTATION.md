# Actual staged gate and permanent regression adaptation

The original ten cases ran under the unchanged enclosing 600-second/3072-MiB
guard. RED had five intended policy failures and five passing controls, zero
errors/skips, JUnit 0.471 seconds. The single staged sound declaration then added
`minimum_startup_seconds=10.`. GREEN had **10 passed, zero failures/errors/skips**,
JUnit 0.398 seconds; guard `763bc10e46fe40ad9477f8aa3fda8331` completed with exit
zero and `source_inventory_unchanged=true`, elapsed 1.210943990998203 seconds,
sampled tree peak 61.34765625 MiB.

`ACTUAL-GREEN.json` and the exact four `actual-green/` files preserve this result.
The copied staged packet, its RED epoch, all tests and prior freezes remain
byte-exact. The original `README.md` and `GREEN-FREEZE.json` describe the pending
GREEN epoch at the time they were frozen; this document and `ACTUAL-GREEN.json`
record the later actual result. Historical pins are evidence, not future-CI pins.

## Permanent test changes

`../../tests/test_twenty_admission.py` keeps all **six original test-function
ASTs, assertions and decorators**, preserving the same ten parametrized cases.
The adaptation changes only the module description, ROOT/HERE/ORIGINALS path
constants, and the `case` fixture:

- ROOT points to the repository and both subjects load the current production
  `src/djai/automatic_analysis.py` and `src/djai/jobs.py`.
- Before importing its subject, each case snapshots every current core Python
  file's name, byte count and full SHA-256. A `finally` check compares the same
  inventory after the case. There is no fixed historical membership or hash
  that would prevent a legitimate future source change between CI runs.
- The existing worker lifecycle fixture's HERE binding uses current `src/djai`.
  The genuine adapter and worker supervisor continue to execute; only the
  declared expensive learned, decoder and OS process boundaries are controlled.

No production source was changed by this adaptation. The parent will integrate
the earned staged sound minimum together with the separately earned planner
change, then run the permanent regression against that exact production epoch.
The adapted test itself has AST/compile and identity checks only so far; the
staged ten-case GREEN does not claim the adapted production test has run.

The ten-second minimum remains a conservative admission policy, not a measured
startup guarantee. These tests establish controlled scheduling/fatal-cleanup
behavior, not actual 20-track cold fit, native inference accuracy, a rendered mix
or expert DJ quality. No local project imports, tests, numerics or model work ran.
