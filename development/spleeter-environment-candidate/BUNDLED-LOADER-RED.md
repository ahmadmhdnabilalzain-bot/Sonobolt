# Frozen RED: bounded wheel-bundled loader context

Actual second authentic inventory attempt failed on standalone `ldd` for the
selected SciPy wheel's `scipy.libs/libgfortran-040039e1.so.5.0.0`: its
`libquadmath-96973f99.so.0.0.0` sibling was reported `not found`. This receipt does
not establish that the sibling is absent or that inference failed. PyPA
[auditwheel documentation](https://github.com/pypa/auditwheel) describes vendoring
shared libraries into wheels and adjusting RPATH for runtime discovery. Reading
one vendored DSO alone does not necessarily reproduce its importing extension's
loader context. No RPATH, package, inference environment or global environment
change is authorized by this test packet.

## Proposed narrow interface, frozen before repair

`bundled_loader_context(target)` derives a context only for an immediate
physical `PREFIX/lib/python3.11/site-packages/<wheel>.libs` target directory.
Every immediate ELF DSO is retained, including an unused sibling; target must
be a member. Other selected-prefix target geometry receives no bundled context.
Linked paths/ancestors/members, incomplete or duplicate identities, new members,
noncanonical expectations and unreviewed directories fail closed. The bounded
context has at most 64 DSOs and should cap aggregate declared size at 256 MiB;
actual file identities remain part of the full existing prefix inventory.

`command([...], bundled_context=context)` accepts this context only for the
original two-argument `ldd target` query. Context shape is `directory`, `target`
and `libraries`; file identities are exact `path`, `bytes`, `sha256`. A separate
valid TensorFlow framework context may coexist; only these exact selected
directories enter that single tool environment. Ambient loader paths are not
copied, and `os.environ` and inference launches are unchanged. The original
target, all context DSOs, fixed loader tool and immutable context expectations
must be authenticated before and after query. New files or rebased callback
expectations cannot become authority. Existing timeout/output/deadline bounds
and the `not found` fatal policy stay unchanged.

The actual traversal must retain every bundled DSO in its final runtime file
inventory and all target-specific tool contexts in its native observation
receipt. The framework context remains independently pinned; no library may be
omitted to make the inventory pass. That final connection still requires actual
inventory inspection after the contract GREEN; these subprocess tests do not
claim exhaustive OS/loaded-library closure or actual TensorFlow inference.

## Frozen source and tests

Released framework-only script SHA:
`5ec3b316d417564a0820f4a022e09247a3007a2ded62c28278f61e953d515866`.
Its exact bytes are archived as `frozen-framework-only-inventory.py`.
Existing nine TensorFlow context tests remain unchanged, SHA:
`3160d4afeddd9a6932c4ca3781ceb63f421b458c942816ccd16a0f0b802028d3`.

New tests use actual tiny ELF-shaped source/DSO files and genuine identity
helpers; only subprocess execution is fake. No local test execution, native
tool execution, package/model import, model downloads or inference occurred.
Root must run the new file against the unchanged script under the existing
cloud resource guard and inspect actual RED before authorizing repair.

## Actual RED and authorized source release

The parent retrieved actual cloud35RED: **26 new cases failed, all nine original
TF cases passed, zero errors/skips, in 0.550 seconds**. Original guard
`3fabce387d404323910cf22026a071db` exited one. Only then was implementation
repaired. Both frozen test files and archived framework-only source remain
unchanged. [Original receipts](../../evidence/cloud/2026-10-07/README.md#761-candidate-contracts-passed-bundled-loader-red-authorized-a-separate-repair)
retain RED separately from the earlier761candidateGREEN.

Released script and ignored runtime copy are byte-equal, SHA
`04dac8a830f2506c05d29a89d874f8e9047a9b712b232889f4c5341339288d1a`.
New bounded context derives every immediate physical ELF sibling, including
unreferenced ones, authenticates all originals and the fixed tool before/after
query, and checks physical file/ancestor identity plus immutable context. Only
the exact original target's ldd invocation receives the selected tool-only
directory. Valid original TF context may coexist; global and inference
settings remain unchanged. All context libraries must appear byte-equal in the
complete runtime manifest; each target context is retained in original native
observations and the external receipt. Existing caps and not-found failure
policy stay intact. No local runtime execution occurred.

The parent's unchanged35GREEN and third authentic inventory were still pending
at this release. Neither earlier761GREEN nor this source release establishes
actual model inference or an authentic inventory seal.
