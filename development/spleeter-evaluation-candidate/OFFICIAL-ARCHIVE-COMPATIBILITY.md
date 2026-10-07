# Exact official archive sidecar — repair after actual RED

The first actual official acquisition passed the complete compressed byte count
and SHA256 but failed closed on `./._checkpoint`. Acquisition guard:
`ab6236e98c93425683410016a70d3c45`. No successful installation is claimed.
The installer used for that first attempt was source SHA256
`305f3c4b804dd38ae2fd84e70f2caeddca38612b41a41134a8bbd7d05f899be5`.

The parent then ran a separately guarded, read-only inventory against the exact
official archive. Guard `012c455143bf4160a69b53a0fdddf804`, exit0; retained JSON
`.runtime/cloud-reports/spleeter-official-archive-inventory.json`. Compressed bytes
146308147, SHA256 `3adb4a50ad4eb18c7c4d65fcf4cf2367a07d48408a5eb7d03cd20067429dfaa8`;
expanded bytes158832640; five ordinary regular members:

| Original name | Bytes | SHA256 |
|---|---:|---|
| `./._checkpoint` | 176 | `1fc5679ab90cd6e07975eed56c55571531149277999dc80158cc394ce7141bb2` |
| `checkpoint` | 67 | `011c96b970c1f56137037924fe1a0f0851369b0ee6692e120aea798615326f48` |
| `model.data-00000-of-00001` | 157228152 | `3823e0ef50835cca3907c386dc9667a6a9af77b40a20c3ab845a8d6c9592255d` |
| `model.index` | 10368 | `99ea41b3ef9bfbc6a34520409427af5ba7a883173e57ea25d6c487584b891b18` |
| `model.meta` | 1588447 | `f2c2843e3c8c84c737d0ba642fef798d24056f8dbb0b2e2d58a19de55b20034e` |

The model paths have **no leading `./`**. No path normalization is needed or
proposed. The exception is only the exact observed sidecar name/type/size/hash,
and only after complete official compressed identity verification. Do not write
or execute its payload. Keep the original model-path allowlist, duplicate check,
link rejection and strict all-zero tar-tail check.

## Proposed internal seam

The actual RED authorized extending `_extract(expanded, staging, limit, *, official_archive_verified=False,
discarded_members=None)`. Its existing return value
remains the extracted-file identity mapping. After the actual `_receive` succeeds,
`install_archive` passes True only when both declared compressed size and SHA
match the fixed official constants. There is no CLI override. Tiny generic
archives retain the strict rejection, even if they contain these exact176bytes.

Append the accepted discarded identity to `discarded_members`, with reason
`verified_official_macos_metadata_sidecar`. Include this list in the installed
receipt/manifest while excluding it from extracted `files`. Runtime compatibility
must be checked against the existing unchanged39 runtime contract cases; no
checkpoint/configuration behavior is broadened by a discarded metadata record.

## Frozen tests

`test_official_sidecar.py` adds **20 cases**, with the exact176-byte observed
payload embedded as inert fixture data. The unchanged58 acquisition cases stay
frozen. The new cases test exact discard without a written sidecar; generic
rejection; wrong name/type/size/hash; duplicate sidecar or model; continued flat
model paths; tar-tail rejection; and verification-before-parser/install-audit
wiring. Wiring spies are explicitly not real official acquisition evidence.

Actual RED matched the predicted count: the combined78 had **17 failures,
61 passes, no errors/skips, 0.444 seconds**, guard
`c7e7c34b861543be9d2941861a7167b1`; inspected JUnit
`.runtime/cloud-reports/spleeter-official-sidecar-red.xml`. The original58 and
three new controls passed. The unimplemented private keyword produced the parser
failures; this RED is not individual evidence that each new rejection branch was
already enforced.

```bash
python scripts/run_guarded_check.py -- \
  python -m pytest -q \
  development/spleeter-evaluation-candidate/test_acquire.py \
  development/spleeter-evaluation-candidate/test_acquire_integrity.py \
  development/spleeter-evaluation-candidate/test_official_sidecar.py \
  --junitxml=.runtime/cloud-reports/spleeter-official-sidecar-red.xml
```

## Frozen implementation release

After actual RED, the minimal repair was implemented in `acquire_candidate.py`,
21284bytes, SHA256
`532585df232640d1612ace742f81cbaaed621a861239e3d425db1e257a8030a9`.
All78 tests remain byte-identical. The exact sidecar is read in at most177bytes,
verified and discarded without a filesystem write. Its payload contributes to
the member budget; its header contributes to the existing strict tar-tail check.
Duplicate/name/type/size/hash rejection and flat model names remain explicit.
The installed manifest retains the discard audit. No CLI policy override exists.

Only AST/hash inspection occurred locally. The parent completed the unchanged78
plus39 original runtime compatibility cases: **117 passed, zero failures/errors/
skips,1.600seconds**, guard `2acbd8bae9d24dfab1110db839fd9652`. Independent read-only
review found no new blocker; all78 test bytes and six provenance identities
remain unchanged. The already
verified cloud archive is retained at
`.runtime/spleeter-archive-inspection/official-4stems.tar.gz`; the next guarded
installation should reuse those bytes with a fresh destination and full core
size/SHA verification, without another download. Successful real installation,
isolated TensorFlow execution and separation accuracy remain separate gates.
