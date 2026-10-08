# Bound v3 inventory preflight and original alias derivation

This packet is an exact copy of the reviewed v2 inventory entrypoint, 27,900
bytes / SHA-256 `27feda92c436b284933f7e90ab74328e2e0bb0563b1caf9e989b728fef61e7cd`,
plus three unimplemented narrow helpers. The preserved original is unchanged.
The original main, package inventory, loader contexts, native observations,
vendored metadata, publication and cleanup operations are initially unchanged.
No genuine inventory operation or interpreter query runs from this packet.

The parent separately observed the authentic v3 clone complete with 19,147
original files, 19,148 final files and 63 packages. Its 3,410,685-byte receipt has
SHA-256 `9dd1e7e889a8c04b82e81532cf6931582920367f271938b028f555a1f56d4088`.
The outer guard was `130545d228054ceba241edb146a0e47d`: complete, return code
zero, 279.049636891 seconds, 118.56640625 MiB peak, production source unchanged.
The receipt's 219.139153702-second elapsed value precedes final audits; it is
distinct from the outer elapsed value. This establishes copied prefix bytes,
not a v3 runtime seal or model execution.

## Reused authority and test boundaries

The coordinator is the earned metadata clone, 25,219 bytes / SHA-256
`d1b8b4973d9200de8bcc0b8b3252318991a388bf0e0d81f3d503a3494a382317`.
Its `validate_clone_for_seal()` validates complete original v2 source,
external assets, released helpers, copied prefix, retained original manifest
and saved clone receipt before deriving the expected new file map. The new
inventory must reuse that authority rather than accepting an arbitrary map.

`_load_clone()` will pin that source before importing it and recheck afterward.
`validate_v3_clone()` will bind fixed inventory/coordinator paths and release
identities, call that genuine validator, and return `expected_files` plus
original `source_identities` for the existing final inventory fence. Source and
receipt identities must be captured before the validator call and checked
again afterward: a trusted callback boundary must not rebase expected bytes.
This preflight cannot adopt a preexisting v3 runtime manifest.

Tests reuse the original clone fixture with reduced explicit root/file/package
counts and actual released helper bytes. Each case first performs a genuine
tiny clone and successful genuine seal preflight. Mutable helper inputs are
owned temporary copies. The loader seam supplies that genuine configured clone
module because its fixture source geometry differs from the production roots.
Full file/hash/tree/copy/JSON operations remain actual implementation code.
Separate loader cases exercise the real loader itself against the exact
project coordinator source and a deliberately wrong pin, without invoking a
clone operation. The main-route case runs real inventory main only up to the
first wheel-receipt read; it stops before package inventory, subprocess or
native traversal. It must reach new preflight first.

## Original alias authority is distinct from clone source

The parent read the original bound `alias-review.json`. It has top-level
`removed_alias`, `target`, `target_preserved`, `reason`, `prefix`, `base_prefix`
and `sysconfig`. Its prefix is the original runtime **v1**, while the new clone
source is runtime **v2**. Substituting v2 paths in that original alias record
would leave all v1 paths unchanged and incorrectly reject the valid v3 query.

`derive_v3_sysconfig(alias)` must therefore use a separate fixed original v1
alias prefix. It derives `platstdlib`, `purelib`, `platlib`, `scripts` and `data`
to v3. Original `/usr/local/lib/python3.11` stdlib, `/usr/local` base and
`/usr/local/include/python3.11` include/platinclude remain exact. The caller's
record remains unchanged; wrong prefix, non-string values or a v2 path in the
original alias are rejected.

## Implementation only after actual RED

The initial packet has 16 cases, statically expected to produce 15 failures and
one preservation control. Seven cases cover preflight acceptance, four damaged
authorities and two late validator mutations; a main case reaches that real
preflight boundary; one case rejects an already-present manifest; two cases
bind the source loader; and four cases cover original alias derivation. The
last case verifies original schema/loader/publication operations are retained.
These are static expectations, not execution evidence.

After actual RED, the minimum connected repair may change v3 prefix/setup paths,
the d1b8 coordinator pin, retained original v2 manifest binding and original
alias-prefix derivation. The seven execution helpers come from the optimized
connected runtime directory; publisher configuration remains separately pinned
in the original runtime-candidate directory. Exact original v2 manifest file
map plus three replacements and one addition remains the expected inventory.
Original 63-package wheel receipts, environment producer, loader/bundled/
vendored contexts and all full original/final byte checks remain necessary.

The staged inventory script must run from its documented `.runtime` location,
because its root calculation uses that layout. No v3 manifest pin will be
invented before an actual successful inventory. The unchanged 480-second
internal and 600-second/3,072-MiB outer allowances remain in force. No actual
model, musical role or separation accuracy claim follows from these tests.
