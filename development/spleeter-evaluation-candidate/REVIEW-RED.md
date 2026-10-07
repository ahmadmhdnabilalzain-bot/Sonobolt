# Independent acquisition integrity regressions

The original 48 tests and initial implementation SHA-256
`827f17c8a7d83c2120af145ff0f0951b7bf13fa50433032ff533a0d0d6d17e24`
were frozen for the first implementation gate. Actual result: 48 passed, no
skips/failures/errors, 0.330 seconds, guard
`a07de8679f1a4e629df6b036d0c60ccc`.

`test_acquire_integrity.py` adds **10** small deterministic cases from independent
review. No model, package or network is involved:

- Three mutations after the real atomic rename: retained checkpoint file,
  original license, or saved manifest. A stale successful receipt is forbidden;
  a rejected directory still owned by the installer must be removed.
- Cleanup failure after a source I/O error: preserve the primary exception and
  retain cleanup diagnostics instead of replacing the original failure.
- Three ignored-tar-tail cases: an unsafe second tar, a duplicate second tar,
  or nonzero trailing junk after a valid first tar's end markers.
- Replace the originally owned staging path with an unrelated regular directory
  before a source error: cleanup must preserve the replacement and refuse to
  hunt down the renamed original by guess.
- Replace an existing ancestor with a link before a source error: cleanup must
  refuse recursive removal through the changed ancestor chain.
- An already dangling destination link must fail before reading transport and
  remain intact. This is expected to pass the current implementation.

Actual new RED matched the static prediction: nine integrity failures and one
dangling-link control pass. All original 48 remained passing. The parent combined
these with 39 separately owned runtime stub cases, giving 97 collected, 48 failed,
49 passed, no skips/errors, 0.856 seconds. Guard:
`1e359c1ef5dd4686ba16420ecd199c5c`; inspected JUnit:
`.runtime/cloud-reports/spleeter-review-and-runtime-red.xml`.

The original independent RED command was:

```bash
python scripts/run_guarded_check.py -- \
  python -m pytest -q development/spleeter-evaluation-candidate/test_acquire.py \
  development/spleeter-evaluation-candidate/test_acquire_integrity.py \
  --junitxml=.runtime/cloud-reports/spleeter-acquisition-integrity-red.xml
```

## Repair released after actual RED

Implementation SHA-256:
`305f3c4b804dd38ae2fd84e70f2caeddca38612b41a41134a8bbd7d05f899be5`.

- Check all remaining expanded bytes after the last accepted member: require
  at least two complete zero end blocks and only zero padding thereafter.
  `ignore_zeros=True` is deliberately not used because it can skip invalid headers.
- Bind the original staging directory device/inode and full ancestor chain;
  verify them before cleanup or publication. Preserve replacements and renamed
  roots when ownership cannot be established.
- Preserve the primary exception and attach secondary cleanup diagnostics.
- Re-audit the actual published checkpoint, notice inventory and hashes, and
  manifest before returning success. If this fails, remove only a still-owned
  publication using the same directory/ancestor checks.

All 58 tests remain byte-identical. Independent read-only review confirmed the
original findings are closed, all frozen tests and six provenance identities
match, and no new concrete blocker was found.

Actual fresh cloud GREEN is now verified: **97 passed, zero failures/errors/skips,
1.510 seconds**, guard `88e860ca6baf4ef48d88d3cc9d1c0029`, inspected JUnit
`.runtime/cloud-reports/spleeter-acquisition-runtime-green.xml`. The acquisition
subset is all 58 cases; the other 39 are separately owned runtime contract cases
at source SHA-256
`158c4d09e2e687a2b895115bae74a8734263e19fc4ffa47c08de89b506dd5ac4`.

No local runtime or actual acquisition was performed. These are acquisition and
contract boundaries, not authentic TensorFlow execution or separation-quality
evidence. The original archive, isolated environment and real PJS experiment
remain separate gates.
