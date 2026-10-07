# Empty original stdlib dependency regression

The fourth authentic runtime inventory succeeded without importing the numerical
runtime or model: 63 installed packages, 19,147 complete prefix files, 1,126
declared external files and 441 native targets. The first subsequent PJS
preflight rejected an external row with zero bytes before inference, through
`external_contract.validate_external_assets`'s positive-byte restriction.

The environment inventory correctly records original empty files as zero bytes
with SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
A declared, physical, hash-bound empty stdlib file must remain a dependency.
Omitting it or inventing positive bytes would falsify the original inventory.
This compatibility rule does not authorize empty base interpreters, native
libraries, checkpoint assets or retained wheel archives.

The new tests invoke genuine external validation, installed selection, frozen
checks, installed-only provider and publication closure. The expensive scanner
and supervisor remain the existing declared fixture boundaries. All files are
tiny synthetic physical fixtures; no interpreter, decoder, numerical package,
installer, model or subprocess is executed.

Positive cases require preservation of exact empty stdlib identities through
selection and publication. Negative cases cover absent/changed bytes, wrong
hash, negative/boolean/noninteger count, unsupported role, owned-tree escape,
duplicate/symlink/hardlink aliases and changes at the final execution or audio
observation boundary. Empty base/native/wheel assets must remain rejected. The
new checkpoint controls use matching original empty hashes, so they also test
whether the existing generic checkpoint inventory is too permissive independently
of external stdlib support.

Original external source `259743...`, runtime source `93c556...` and all existing
tests remain unchanged until actual RED. The only initial packet changes are
this document and `test_empty_stdlib.py`. A frozen original-source archive may
be retained as a noncollecting recovery record. Authentic empty file identities
and the first preflight failure belong to separate exact evidence receipts.

Passing these synthetic cases will not prove TensorFlow/Spleeter inference,
finite real stems, correct reconstruction or actual resource behavior. Those
remain a separate guarded PJS experiment after the original authority checks.
## Actual RED, minimal repair and unchanged GREEN

The actual combined 90-case RED recorded **10 failures, 80 passes, zero
errors/skips, 2.658 seconds**, parent-reported guard
`ff2ecbef5deb4601a27345281aea8235`. The old external and runtime source
archives remain exact. The ten failures include the three genuinely empty
checkpoint controls and the positive/later-boundary cases blocked by the old
external positive-byte restriction.

The minimal repair changes only those two contracts: zero bytes are permitted
only for a declared stdlib row, while all hash/type/path/alias/audit rules remain.
Every model checkpoint member is explicitly nonempty. The original 65 tests
and all 25 new cases remain byte-identical.

The unchanged 90-case GREEN then passed all cases, zero failures/errors/skips,
**2.591 seconds**. Guard `e2d518f6d094416fa23ca1784f342428` completed/exit 0,
source unchanged, 3.017909037 seconds / 40.890625 MiB peak. Runtime source SHA
`d50e5c1a2e591213422767cb348d4e1a6afc0ae4acaf4a3cd6e116a718de23ef`;
external source SHA
`edbe80bea14fddb8148d6a177f63bf58f6edd6b6d31ff9ae67f5b9901eba03e2`.

The retrieved original authentic manifest exactly matches its sealed
3,626,548-byte SHA `6af75cad...`. It contains three original zero-sized declared
stdlib files under `/usr/local/lib/python3.11`: `email/mime/__init__.py`,
`pydoc_data/__init__.py` and `urllib/__init__.py`. All have the original empty
SHA-256; none is omitted or assigned invented bytes. The first failed PJS guard
and exact stderr are retained separately. No numerical/stem success is inferred.

V1 remains immutable. New-only v2 copy, seal and diagnostic sources are prepared
for independent review, using the original sealed file map and replacing only
the two reviewed helper copies. Those scripts are not execution receipts. See
[the bounded v2 plan](../spleeter-environment-candidate/RUNTIME-V2-PLAN.md).
