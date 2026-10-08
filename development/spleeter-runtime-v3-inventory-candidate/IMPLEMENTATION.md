# V3 inventory repair after actual RED

The parent ran the unchanged 16-case packet. The original JUnit record reports
**16 tests, 15 failures, one preservation control, zero errors and zero skips,
2.808 seconds**. The guard `6626cfc522374965a6e7d5ae50dbd41a` reports failed
child return code 1, 3.816036562 seconds and 51.65625 MiB peak process-tree RSS.
These were intended missing preflight/loader/alias capabilities and the missing
main connection; no fixture collection error or model execution occurred.

The earned candidate is **30,571 bytes**, SHA-256
`810685a5953fa7bf5b02431bcb0fba59a5f06c4a39b55a53ac153ace3a8914b9`.
Its original 27,900-byte v2 source remains preserved byte-exact. All 16 test
cases retain SHA-256 `203634726a6fdb67b1bb4c7723b354c17a277f72975aee515f57ee853387a733`.

## Changes and retained operations

- V3 prefix/setup paths now bind the successful original-v2 clone and exact
  `d1b8b497` coordinator source. The original v2 manifest pin remains
  `daebf3f9`, 3,626,548 bytes.
- `_load_clone()` verifies the exact coordinator source before and after
  loading only its standard-library implementation. It performs no package
  inventory, numerical import, model call or native dependency query.
- `validate_v3_clone()` captures independent original manifest, retained
  manifest, clone receipt and four changed/added helper identities before the
  genuine `validate_clone_for_seal()` callback. Its expected map and source
  identities are retained in finite private JSON. It then checks the returned
  map, original loaded configuration, callback identity and all original bytes.
- Main uses this preflight before original wheel-receipt processing. Execution
  helper pins refer to the seven optimized connected files; the publisher
  configuration retains its separate original source directory and exact pin.
- Original bound alias-review paths refer to v1. `derive_v3_sysconfig()` checks
  that original prefix/base/eight-path geometry and derives only the v3-owned
  paths. It retains `/usr/local` base, stdlib and include paths exactly.
- The report labels the new runtime instance and derived sysconfig as v3.

AST comparison against the preserved source confirms all ten original functions
other than `main` remain exact: budget, physical path checks, file identity,
bounded pinned/JSON reads, canonical JSON, bundled-loader context and stamps,
command supervision and owned publication. Main's existing wheel resolution,
63-package checks, setuptools vendored metadata, TF/bundled loader context,
recursive read-only native observations, full runtime inventory/verification,
original/final byte proofs, owned publication cleanup and 480-second internal
deadline remain in place. Three narrow helpers replace the obsolete v2-only
receipt/sysconfig block; this does not remove its required authority checks.

## Next parent-controlled gates

Repeat the exact 16 cases under the existing guard before an authentic seal.
For the authentic operation, stage this candidate byte-exact at
`.runtime/prepare_spleeter_runtime_inventory_v3.py`. Its root calculation
requires that `.runtime` location; running the tracked development copy
directly is not the documented operation. Verify the staged hash against the
candidate before launch.

From the Codespace project root, the intended guarded command after GREEN is:

```text
.venv/bin/python -B scripts/run_guarded_check.py -- .venv/bin/python -B .runtime/prepare_spleeter_runtime_inventory_v3.py
```

The fresh v3 prefix/setup must already be the exact successful clone. Existing
inventory publication paths cause failure; no current manifest is adopted.
The 600-second/3,072-MiB outer guard and 480-second internal setup allowance
remain unchanged. This script performs a read-only isolated sysconfig query
and native dependency observations; it does not import TF/Spleeter, install
packages, download assets or infer stems.

An authentic successful inventory will produce a new observed v3 manifest and
its exact physical/byte identity. No v3 manifest pin or inference acceptance is
declared by this implementation or its fixture tests. Root owns cloud staging,
launching, recovery and final artifact inspection.
