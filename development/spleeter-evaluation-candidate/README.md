# Spleeter acquisition: exact-archive compatibility gate passed

Current repair source is `532585df232640d1612ace742f81cbaaed621a861239e3d425db1e257a8030a9`.
It follows an actual official-archive format failure and a separate78-case RED
(17 failed,61 passed, no errors/skips). Fresh compatibility GREEN is verified:
**117 passed, zero failures/errors/skips, 1.600 seconds**, guard
`2acbd8bae9d24dfab1110db839fd9652`: all78 acquisition cases plus all39 original
runtime compatibility cases. Independent read-only review found no new blocker.
The earlier
97-case GREEN below describes the earlier305f3c source. See
`OFFICIAL-ARCHIVE-COMPATIBILITY.md` for exact inventory, source/test provenance and
the narrow official-only sidecar discard. No successful real installation is
claimed at this release; the next guarded installation will reuse the retained
verified archive and a fresh destination.

Status: **all 58 acquisition cases passed after independent repair review**.
The original stub RED had
47 failures and one constants control pass, no skips/errors, 0.578 seconds,
guard `fd64c7e5bda24788a21d2ac4dda1e226`. The first implementation then passed all
48 cases, no skips/errors, 0.330 seconds, guard
`a07de8679f1a4e629df6b036d0c60ccc`.

Independent review added ten cases. Actual combined acquisition/runtime RED
at `.runtime/cloud-reports/spleeter-review-and-runtime-red.xml` recorded 97 cases,
48 failures and 49 passes, no skips/errors, 0.856 seconds, guard
`1e359c1ef5dd4686ba16420ecd199c5c`. Its acquisition subset was precisely the
original 48 passes plus nine new integrity failures and one dangling-link
control pass. The 39 runtime stub failures belong to a separate implementation.
The acquisition repairs below follow that observed RED. All 58 acquisition test
bytes remain unchanged. At that gate no actual model acquisition or inference
had occurred. The later official archive download and failed installation are
recorded above; this directory is not an installed adapter.

Fresh combined GREEN: **97 passed, zero failures/errors/skips, 1.510 seconds**,
guard `88e860ca6baf4ef48d88d3cc9d1c0029`; inspected JUnit
`.runtime/cloud-reports/spleeter-acquisition-runtime-green.xml`. This consists of
58 acquisition cases and 39 separately owned runtime contract cases. Acquisition
source SHA-256 is `305f3c4b804dd38ae2fd84e70f2caeddca38612b41a41134a8bbd7d05f899be5`;
runtime contract source SHA-256 is
`158c4d09e2e687a2b895115bae74a8734263e19fc4ffa47c08de89b506dd5ac4`.
Independent read-only review confirmed the original integrity findings are closed
without changing frozen tests or provenance. The gate does not establish actual
archive acquisition, installed TensorFlow operation, or separation accuracy.

Ownership is restricted to this new development directory. Production code,
current `models/`, current environments and original test suites remain untouched.

## Frozen interface

- `acquire_official(destination, *, open_url=None)` requests only the pinned
  official 4stems URL with a bounded timeout, invoke the installer with the fixed
  official policy, and close the response on success or failure.
- `install_archive(stream, destination, *, spec=OFFICIAL_SPEC)` is the offline
  installation core. `ArchiveSpec` is a trusted internal seam allowing tiny real
  tar/gzip fixtures in pure tests. An eventual explicit acquisition CLI must
  offer no alternate URL, digest, size, member list or budget option.
- Return a JSON-serializable receipt with `status: installed`, verified compressed
  `archive` bytes/SHA-256, per-file `files` bytes/SHA-256, and exact copied
  `provenance` identities. Save the same receipt as `install-manifest.json`.

Official compressed identity: **146308147 bytes**,
SHA-256 **`3adb4a50ad4eb18c7c4d65fcf4cf2367a07d48408a5eb7d03cd20067429dfaa8`**.
The maximum fully expanded gzip byte stream is **512 MiB**, including tar
headers/padding and concatenated gzip members. A lower test bound is permitted;
an increased bound is not.

## Required behavior

1. Refuse an existing destination (including dangling links) and linked parent
   paths. Create only fresh, owned temporary paths below the verified parent.
2. Stream compressed input using reads of at most 1 MiB; stop at the expected
   byte count plus one detection byte. Verify the complete exact length and
   SHA-256 before any gzip decompression or tar inspection.
3. Decompress under the hard total-expanded-byte budget. Do not allow ignored
   trailing padding or a second gzip member to evade the bound.
4. Accept only regular flat files named `checkpoint`, `model.index`,
   `model.data-00000-of-00001`, and optional `model.meta`. Require the first three.
   Reject duplicate names, extra names, traversal, drive paths, nested paths,
   platform path aliases, links, devices and other nonregular entries. Require
   complete zero end markers and only zero padding after the last accepted tar
   member, so a hidden second tar or nonzero junk cannot evade the inventory.
5. Validate the small `checkpoint` text so its only model references use the
   literal relative prefix `model`. It may not redirect a TensorFlow loader to
   another path. Do not import TensorFlow, Torch or Spleeter, load a graph,
   deserialize model objects or execute archive contents during acquisition.
6. Write data files without executable permission. Verify and preserve the
   original primary notice/metadata bytes. A changed license must not be accepted
   just because a new local hash can be computed for it.
7. Audit the actual retained files, notices and manifest again after publication
   before returning success. On failure remove only a directory still bound to
   the original owned inode and full ancestor chain. Refuse cleanup if ownership
   or any ancestor changed, preserve replacements, and attach cleanup diagnostics
   to the original error. Do not search for renamed paths. Invalid input raises
   an informative `ValueError`; original source-read failures retain their I/O
   exception, even when cleanup also fails.

The actual original archive is now independently inventoried after the initial
strict parser failed on `./._checkpoint`. The retained guarded inventory binds
the full compressed identity and exactly five regular members. The current
candidate allows only this exact observed176-byte sidecar with its recorded
SHA256, and only after verification of the fixed official compressed identity.
It records the discard and never extracts the sidecar. Generic archives retain
strict rejection. Model paths were already flat: no path normalization is added.

## Unchanged pure gate for the parent to run

Copy this entire directory, including `provenance/`, into the existing private
cloud checkout. No model, external media or TensorFlow package is required.

```bash
python scripts/run_guarded_check.py -- \
  python -m pytest -q development/spleeter-evaluation-candidate/test_acquire.py \
  development/spleeter-evaluation-candidate/test_acquire_integrity.py \
  --junitxml=.runtime/cloud-reports/spleeter-acquisition-integrity-green.xml
```

The repaired 58-case GREEN is included in the combined receipt above. The tests use tiny
real compressed archives and filesystem temp directories, not a mocked parser.
The explicit official-entry spies test fixed transport/policy wiring separately.
Symlink cases are intended for the Linux cloud gate and are not skipped.

Preserve test bytes: SHA-256
`b9531ba0e9f6a3753ec929a409daa79f314ae5a39490822560dd4720a55da2d1`.
Additional integrity tests: SHA-256
`4a373d1dc5befa9a7c6c01f98a768e18f179ff8ac7de16c2af1b16d37b70a021`.
Run this unchanged combined gate against the repair. The pure gate proves installer
behavior; it does not prove a real checkpoint was acquired or inference works.

## Explicit official acquisition entry point

The candidate CLI offers only an explicit `--acquire` action and a new destination
path. URL, digest, compressed size, member allowlist and expansion cap have no
CLI overrides. Running the module without `--acquire` cannot fetch the model.
Publication uses an atomic rename that refuses replacement: Windows native
rename or Linux `renameat2(RENAME_NOREPLACE)`. Unsupported platforms fail closed.
Parent paths reject links/reparse points; cleanup rechecks the original directory
inode and every ancestor before recursive removal. A failed publication audit
cleans a still-owned destination using those same checks.

After the parent reviews the repaired 58-case GREEN and independent review, a separately authorized
actual acquisition could use the existing outer guard and a fresh path such as:

```bash
python scripts/run_guarded_check.py -- \
  python development/spleeter-evaluation-candidate/acquire_candidate.py \
  --acquire --destination .runtime/spleeter-4stems-candidate
```

The first actual acquisition failed safely at archive compatibility, as recorded
above. Reuse its retained verified archive through the offline installation core
for the next guarded attempt after compatibility GREEN; no second download is
needed. This is not an inference or production-model registration command. A
successful install receipt binds the exact archive,
expanded-byte count, each extracted file and every preserved notice. The original
review-time provenance remains unchanged; its historical `model_downloaded: false`
field describes that review, while the separate installation receipt records a
later acquisition if one succeeds.

The reviewed rights basis and CPU/dependency limits are in
`../optional-adapter-evaluation/STEM-ALTERNATIVE-READINESS.md`.
The future smallest installed-only experiment is described in
`EVALUATION-DESIGN.md`. It is not implemented here.
