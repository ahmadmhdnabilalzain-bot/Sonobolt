# Frozen vendored metadata regression

The third authentic inventory attempt reached the installed-package inventory
after native dependency queries. It failed closed on metadata included inside
setuptools. Its runtime prefix contains twelve immediate
`setuptools/_vendor/<distribution>.dist-info/METADATA` records from the selected
setuptools 84.0.0 wheel. Those records are bundled files belonging to setuptools;
they cannot become twelve additional installed distributions or silently vanish
from the complete prefix inventory.

The existing producer and 39 original tests remain unchanged for the initial RED
gate. `frozen-original-environment_candidate.py` preserves the original producer.
The new test file uses tiny synthetic wheel ZIPs and the genuine producer APIs.
No model, installer, package import, native dependency command, or network is
executed by these cases.

## Proposed explicit authority

`vendored_metadata_context(wheel_path, wheel_receipt=...)` will read the one
selected setuptools wheel only after its physical path, complete byte count,
SHA-256, and original reviewed wheel row agree. It will never extract the ZIP.
The returned `djai.spleeter-vendored-metadata.v1` context records the original
owner/version, exact wheel identity and URL, and every admitted immediate
setuptools vendor METADATA member's ZIP name, installed relative path, byte
count, and SHA-256.

`inventory_runtime(..., vendored_metadata=context)` will retain that context
under `vendored_metadata`. It must authenticate the complete member set again,
retain each file and original notice in the existing `files` inventory, and
compare installed bytes with the original ZIP member bytes. Top-level package
names and versions must still equal the complete original wheel receipt. A
top-level packaging 24.2 fixture coexists with bundled packaging 26.0 to catch
accidental duplicate-package or vendor-version promotion.

`verify_runtime` must repeat original wheel, member, prefix, expectation, and
saved-manifest checks. The default API with no context must retain the original
unvendored manifest shape. Arbitrary nested metadata remains an error. No
general `_vendor` skip or path normalization is authorized.

ZIP validation must reject unsafe names, duplicates, unsupported nested metadata,
foreign owners, ambiguous owner metadata and decompression beyond the explicit
limits. Proposed bounds are a 64 MiB owner wheel, 10,000 ZIP members, 64 admitted
vendor METADATA members, 1 MiB per METADATA and 4 MiB aggregate METADATA. Existing
16 MiB JSON limits remain unchanged. All original ZIP bytes are authenticated
before any decompression; file and expected-input identities must remain bound
after reading.

The setup command will select the original owner wheel through its existing
SHA-locked wheel receipt, supply the explicit context, and retain the context in
the runtime manifest and setup receipt. It may not omit any library, prefix file,
native observation, original notice, or top-level package to obtain a manifest.

## Limits of this packet

This packet freezes a proposed API and synthetic filesystem behavior. It does
not prove the actual owner wheel has been inventoried successfully, that an
authentic runtime manifest exists, or that TensorFlow/Spleeter inference works.
The third inventory failure is a distinct real setup result. Production repair
must wait for the actual unchanged RED gate, then be checked with the original
39 cases and the new cases before another bounded authentic inventory attempt.
## Actual RED and source repair release

The unchanged combined packet ran in the Codespace: **73 collected, 33 failed,
40 passed, zero errors or skips, 1.360 seconds**. All original 39 cases and the
legacy unvendored control passed. Guard `78805a50d14249f388baf227340d948e`
failed with exit 1, 1.808583789 seconds and 36.93359375 MiB peak. Its failed
receipt has no final source-unchanged field; no such result is inferred.

The authorized source repair now implements the explicit owner-wheel context.
The complete original wheel is hashed before ZIP inspection. The opened file,
physical path and ancestors remain bound during and after reading. Unsafe or
duplicate names, links, encrypted/unsupported entries and unsupported nested
metadata fail closed. Owner and immediate vendor METADATA are parsed under the
fixed expanded-size/count bounds and their header identity agrees with the
original distribution directory. No ZIP member is extracted or executed.

Inventory rederives the exact context, compares every admitted installed member
with its original ZIP bytes, and keeps every file/notice in the existing full
prefix inventory. The original top-level wheel/package closure remains exact.
Runtime verification repeats the original wheel, context, saved manifest and
prefix checks. The no-context manifest retains its original shape.

The setup command selects only the reviewed setuptools 84.0.0 filename from the
fixed `.runtime/spleeter-setup/wheelhouse` directory. It records the original
wheel identity and explicit context with the native observations and runtime
manifest. `ENV_SHA` binds the released producer before helper loading.

Released producer SHA: `11bb30ca688c5678611babd638c429c7ef85f138c42cf3a85be30262b08020f2`.
Released setup SHA: `1d1bdf1bf4c474d7656fc9000f91d0f200e6f040b292920c628a5427a52f55fd`.
Original producer/archive `fb59a9...`, original 39-case file `979c07...` and new
34-case file `09e3a0...` remain preserved byte-for-byte. AST/compile-only checks
and scoped documentation diff checks passed. The unchanged 73-case GREEN and
next authentic inventory attempt remain pending at this source release. No
successful authentic manifest, inference or model-quality result is claimed.
