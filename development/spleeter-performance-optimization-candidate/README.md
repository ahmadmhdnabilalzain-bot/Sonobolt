# Full-byte descriptor reader: causal RED packet

Status: **unfixed candidate; actual cloud RED has not run**. This packet is
development-only. It does not edit the original 41-case verifier, the earned
26-case connected helpers, either probe, production or either runtime prefix.

## Measured reason and bounded change

The authentic unprofiled lifecycle finished under guard
`cc913585b55d4b95b63b008a28186549`: discovery 37.492060 seconds, genuine baseline
41.313836 seconds, one repeat 20.573592 seconds; outer 100.451804 seconds and
136.789063 MiB sampled tree RSS. Original selection c1b204… remained 8,358,375
bytes / 20,285 asset rows. Root retained the stdout with SHA-256
`db16e4a6b44b8f670db147d72b756f224dd9eb32b6a6ff3af67b704836773765`.

The mechanical connected call graph contains 42 repeats. Multiplying its count
by that measured single repeat gives about 864 seconds, before DSP. This is a
static estimate, not a measured complete path. Retrying that route unchanged
would not resolve the observed overhead under the existing 600-second limit.

The proposed change is confined to the repeated file reader. It retains each
existing checkpoint and genuine original initial schema verification. It does
not coalesce across a decoder, provider, writer, resource callback or file read.
No file contents are cached. No timestamp becomes proof of bytes.

## Fixed public contract and implementation after earned RED

The API stays `FrozenSelectionVerifier(selection, contract=original)` and
`context.assert_frozen(selection) -> None`. The current candidate and
`frozen-original-selection_verifier_candidate.py` are exact byte copies of
the earned 8,266-byte 964154 verifier. This is an intentionally slow, functioning
scaffold: compatibility controls can pass using genuine original checks.

The proposed Linux-only repeat will:

1. Retain immutable original selection/authority JSON, original d50/edbe/source
   identities and one genuine original full schema baseline. Require the same
   exact selection; reject rebased caller or private expectations.
2. Check original file stamps, original physical ancestors and exact complete
   model/runtime file membership before and after reading. Preserve existing
   unsupported-member/link rejection, receipt bytes and helper source checks.
3. Open a physical directory chain from `/`, relative to verified parent
   descriptors, with `O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC`. Check each opened
   directory's `fstat` device/inode against the original ancestor authority.
   Reuse at most 16 directory handles during that audit; bound temporary handles
   to two more. Close every owned descriptor on success and every error path.
4. Open each original leaf relative to its verified immediate parent descriptor
   with `O_RDONLY | O_NOFOLLOW | O_CLOEXEC` (and nonblocking protection against
   an unexpected nonregular leaf). Require a regular file with the original
   device, inode, size, mtime and ctime in `fstat` before and after the read.
   Stream at most 1 MiB per read, hash all bytes, enforce the original byte bound
   and SHA. Check the current leaf binding relative to its physical parent.
5. Retain all original before/after tree, source and immutable-buffer checks.
   File stamps detect changes surrounding reads; the freshly streamed SHA is
   the actual content proof. Do not call original `_file`/`_path` for every
   repeat asset, which currently re-traverses all ancestors twice per file.

A retained physical directory handle prevents a transient alias from selecting
some other file. The tests require that an alias is never followed, even if a
later audit rejects the operation. They do not claim that a userspace audit can
observe every external path mutation that is fully restored between observations.
Persistent path/identity changes and observed byte-read mutations must fail.
Directory timestamps remain outside the original ancestor identity contract;
unrelated sibling activity is not a selected dependency. Loaded Python
instruction/callable attestation remains outside this file-byte contract.

No alternate implementation, fallback to an unsafe absolute open, global module
patch, production promotion, package acquisition or model run is authorized by
this packet. Unsupported descriptor primitives must fail explicitly. Later
integration needs separately earned new source pins and actual v3 sealing.

## What the new tests establish

`test_descriptor_verifier.py` uses the original tiny installed model/runtime and
external-asset fixture. The original d50/edbe contract performs the real schema,
tree, receipt and full SHA checks. Only actual I/O is observed, or one explicit
filesystem mutation/read failure is introduced. There are no numerical imports,
process mocks, model calls, empty byte checks or replacement schema validators.

The fixture copies helpers and the candidate privately before intentional code
damage. Stream observers support the current legacy reader as well as proposed
`os.open`/`os.read` descriptors. Negative callback cases require the intended
observer to have run; open/read-error cases require the exact original error.

Static count: **33 cases**, pending actual collection. Expected RED is **8
failures / 25 compatibility controls**, subject to actual cloud execution:

- One trace proves repeated original per-file ancestry work is still present.
- Two cases prove there are currently no bounded, descriptor-relative no-follow
  full-byte reads (including 40 separate parent directories and repeated calls).
- Two races expose opening another inode through a transient leaf or ancestor
  alias, even when the pathname is restored after the open.
- Three fault cases expose absence of the proposed owned-descriptor lifecycle
  and its primary-error-preserving cleanup boundaries.

Controls retain genuine initial validation; every original byte read exactly
once per repeat (including a multi-chunk member and an empty member); changed
size/mtime-preserved bytes; replacement inode; extra tree member; prior-file ABA;
late helper/caller/private-authority changes; post-open replacement; distinct
selection rejection; and no numerical imports. Original 41 and 26 test bytes
remain frozen independently. Tests do not prove authentic speed or model fit.

## Parent-only execution and release sequence

Copy only the four files named in `RED-FREEZE.json`. The existing original runtime
fixture and six provenance files are already present in the parent cloud source
tree. Use the existing serialized 600-second / 3072-MiB guard, from the project
root, with this inner command:

```text
.venv/bin/python -B -m pytest development/spleeter-performance-optimization-candidate/test_descriptor_verifier.py -q --junitxml=.runtime/cloud-reports/spleeter-descriptor-verifier-red.xml
```

After actual RED, implement only this new candidate and release source for an
independent read-only review and unchanged-test GREEN. Then measure one genuine
baseline and one repeat against the authentic original v2 selection, without
models, before deciding whether integration is fast enough to attempt. Do not
infer fit from these tiny-file tests or raise the 600-second / 3072-MiB ceiling.

Local preparation is source reading, hashes and AST/compile-without-execution
only. No local test, target import, package/model acquisition, inference, cloud
operation or Git action has been performed for this packet.
