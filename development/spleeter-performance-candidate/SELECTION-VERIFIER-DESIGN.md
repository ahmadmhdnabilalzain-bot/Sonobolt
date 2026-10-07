# Repeated original-selection verification: connected RED packet

Status: **implemented after actual RED; unchanged 41 tests await fresh GREEN**.
The original `runtime_candidate.py` SHA `d50e5c1a...`, sealed v2 environment,
original runtime/worker tests, source recording and model stay unchanged.

## Earned cost evidence

Actual guard `3b7decfbe9094c57b5e3fa70de192b67` completed the unchanged two-pass
probe in 119.535 seconds, peak 101.922 MiB, with source inventory unchanged and
no numerical imports. The retained receipt is
`.runtime/cloud-reports/spleeter-audit-profile-first-stdout.json`.

| Original call | Profiled wall time | `_file` calls | `_path` calls | `_file` cumulative | `_path` cumulative |
|---|---:|---:|---:|---:|---:|
| `installed_selection` | 61.912 s | 41696 | 84524 | 55.185 s | 34.989 s |
| `assert_frozen` | 57.204 s | 41696 | 84524 | 50.728 s | 34.508 s |

The cumulative times overlap. Profiling and cache effects prevent interpreting
these numbers as unprofiled prediction times. They do establish expensive
repeated full-verifier work on the genuine original asset inventory.

## Candidate interface and lifecycle

```python
verifier = FrozenSelectionVerifier(selection, contract=original_contract)
verifier.assert_frozen(selection)
```

The contract argument is an internal trusted-module/test seam, not a CLI choice.
The object belongs to one process and **one exact immutable original selection**.
It is not a module-global cache, a content cache, a path-only approval cache or
permission to admit a new selection by updating dictionaries.

### First baseline — still the genuine full proof

1. Bind the candidate, original runtime helper and external helper source-file
   bytes and physical identities before invoking the original verifier.
2. Capture canonical immutable original selection bytes before that call.
3. Call the genuine original `contract.assert_frozen(selection)`, which invokes
   the full original schema, checkpoint, provenance, runtime, external and
   exact-tree verifier. A forged or inconsistent selection never earns a baseline.
4. Recheck original caller expectations and helper/code authority after the
   verifier callback. Retain immutable original asset identities, exact model/
   runtime file membership and physical root/file identities. Do not refresh
   expected hashes from files after a callback.

### Every repeat — all original bytes, one pass

1. Require caller selection JSON to equal the original baseline. Independently
   equal dictionaries are allowed; a different valid installation needs its own
   genuinely verified baseline.
2. Require physical original roots and files; retain pre-pass stamps including
   device/inode, size, mtime and ctime for race detection. Enforce original exact
   model/runtime file membership and the original linked/unsupported-file rules.
3. Verify **every original `local_assets` row using the original full `_file`
   byte/hash reader exactly once per repeat**. This includes both receipts,
   model weights/index/pointer/meta, notices, runtime code/native files and all
   declared external assets. Also verify candidate/helper source authorities,
   deduplicating any that are already selected assets.
4. Recheck original expected JSON, physical identities and complete tree
   membership after reads, including read-observer mutations to an earlier
   checked asset or helper. A changed stamp causes failure; it never certifies
   byte equality or replaces the mandatory full byte read.
5. Fail closed without rebasing or silently constructing a new baseline. An
   original read failure remains the failure; no retry or model invocation.

No callback gets the private immutable expectation bytes as a mutable object.
Do not cache file contents or skip bytes based on size/mtime. Same-length
mutation with restored mtime must fail. A mutation-and-restoration during an
observed read must fail the physical/race checks even if bytes were restored.
As with the original runtime, source-file verification is not proof of every
loaded instruction or privileged-kernel immutability.

This candidate changes only repeated `assert_frozen` mechanics after an earned
baseline. It does not batch across arbitrary model/provider/writer callbacks,
relax any resource or band/gain/source policy, skip terminal authority, or claim
that the full pipeline will fit 600 seconds. The actual integration lifecycle
and separately measured performance remain later reviewed gates.

## Why this RED is causal

The preserved `frozen-original-selection_verifier_candidate.py` delegated both initialization and
every repeat to the genuine unchanged `contract.assert_frozen`. Thus its tests
exercise real original schema/tree/hash behavior, including strict negative
controls. There is no NotImplementedError or substituted successful verifier.

`test_selection_verifier.py` builds tiny real installations using the existing
runtime/external fixtures, and loads private byte-copies of the original helpers
and new candidate. No acquired media, real checkpoint or installed numerical
package is needed. Transparent `_file` observers count genuine full reads.

The 41 statically expanded cases cover:

- Genuine first full verification and valid equal-selection compatibility.
- Avoiding repeated full-schema reconstruction; exactly one full read of every
  original asset on each of one and three repeat calls.
- Hash rejection for eight asset roles despite unchanged length and mtime.
- Consistent file/receipt/caller updates being rejected by an older baseline.
- Forged initial selections, added tree members, replaced physical assets,
  linked roots and a valid different installation requiring its own baseline.
- Candidate/runtime/external helper code changes and changes inside the genuine
  baseline callback.
- Read callbacks mutating earlier bytes, doing an ABA write/restore, adding a
  late model member, changing helper source or rebasing caller expectations.
- Original failure propagation and no numerical imports.

Actual `.runtime/cloud-reports/spleeter-selection-verifier-red.xml` confirms
**41 tests, 19 intended failures, 22 passes, zero errors/skips, 3.225 seconds**;
guard `a7579a5e1f5f4b4ca0e2df619a0c1004`. Failure groups were three performance,
four consistently rebased selections, three replaced physical files, one
different selection, three helper-source changes, two baseline callbacks and
three late read-callback ABA/tree/helper changes. These match the preregistered
prediction. The original 41 test bytes remain unchanged for GREEN.

## Implemented candidate and proof scope

The initializer retains original selection JSON before the genuine original
verifier, pins the exact reviewed d50/edbe helper sources, captures its own code
identity and all original physical file/ancestor identities, then checks those
same expectations after the baseline callback. Only a successfully verified
instance retains the serialized original baseline.

Every repeat compares the caller with that baseline, checks exact trees and
physical identities, hashes each original local asset once through the genuine
`_file`, checks tree membership again, and checks all original physical/JSON
identities again. Helper code is read first and deduplicated when already in
the asset set. A read observer receives a separate expected dictionary whose
unchanged contents are checked; it cannot refresh the retained expected row.
The method also retains its original private state/contract references locally
and rejects replacement during a read callback.

Physical snapshots inspect every selected file and each distinct ancestor
directory once per phase. This avoids repeatedly resolving the same ancestors
for the snapshot itself while retaining link/reparse rejection and original
device/inode binding. File snapshots include size, mtime and ctime; atime and
directory timestamps are excluded. Full original asset bytes are still read
on every accepted repeat. These stamps are mutation/race alarms, not cached
content attestations. The original `_file` reader itself remains unchanged.

The candidate is not connected to the sealed v2 helpers or backend. Code-file
identity does not attest every loaded instruction; the trusted caller/outer
launch still owns pre-execution source binding. Actual repeated-check wall
time, memory and full model completion remain unmeasured for this candidate.

Frozen implementation identities:

| File | Bytes | SHA-256 |
|---|---:|---|
| `selection_verifier_candidate.py` | 8266 | `964154a842eba4847bc0a08027fd8b0db89db839b9fde40b48d5b0083164eaff` |
| `frozen-original-selection_verifier_candidate.py` | 1040 | `49b3d4a03561b4a7730ca50f4bd7b9635956ad09fc935169558236401c5fbbe4` |
| `test_selection_verifier.py` | 11474 | `102c2a0c2a95af45d33f4cb78f0e7a3989b1dc1f4a059ae97450c9f2a1ada3f2` |

Local checks were AST parsing/compilation without execution and byte identities.
No pytest, project module import, runtime/model operation or cloud action was
performed locally.

## Parent gate and later promotion boundary

```text
.venv/bin/python -B -m pytest -q development/spleeter-performance-candidate/test_selection_verifier.py --junitxml=.runtime/cloud-reports/spleeter-selection-verifier-green.xml
```

Keep the existing fixture and provenance source files available. The source and
test packet now freeze for the parent's actual GREEN. GREEN must use unchanged assertions and retain the
original runtime/worker suites. No sealed-v2 edit, monkeypatch of the live model
runtime, or new full PJS run is authorized by this packet alone.

If the candidate passes, measure its first-baseline and repeat lifecycle on the
same original physical asset inventory under the existing whole cap. Report
profiled/unprofiled scope clearly. A faster helper alone does not prove the
actual source-complete model-and-publication route completes.
