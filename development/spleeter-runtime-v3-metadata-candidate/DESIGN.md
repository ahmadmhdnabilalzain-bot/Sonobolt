# Explicit metadata-verifier release adaptation

This new packet preserves the earned v3 clone coordinator at 25,222 bytes,
SHA-256 `62297479e382fb967a768f78a9d1288d2ac47467e1384b934c5b24c410fdaa2d`.
Both `clone_candidate.py` and `frozen-original-clone_candidate.py` initially have
those exact bytes. The original v3 folder and its 26 tests remain unchanged.
There is no actual prefix clone, runtime seal, model import or inference here.

## Dependencies before an actual RED packet

The metadata verifier is an explicit new release: 15,507 bytes, SHA-256
`0b365a3e800d87535e3296f31c01403ac9da4f6459b0f32ba3d9ca5b8ab7e3a3`.
It is not interchangeable with the template's 8,266-byte `964154` verifier.
The helper owner prepared the connected copy in
`development/spleeter-optimized-connected-candidate/runtime`. Its actual
29-case RED produced 23 failures and six controls; the earned source-only repair
now pins the metadata verifier. The prospective backend is 17,246 bytes,
SHA-256 `754be056dc367ff52932d9382eabe5a7fba3b85c89647dee9fa983c988531d5d`.
That repair's actual GREEN is still pending. These tests may be frozen against
the explicit prospective bytes, but their cloud gate must wait for the parent's
confirmation of that GREEN. This coordinator remains unchanged and cannot
clone those prospective sources successfully with its old release authorities.
No accepted backend pin is computed from current files or a caller dictionary.

The helper owner confirmed the intended prefix delta relative to the earned
v3 template: replace the backend's verifier pin and the verifier bytes only.
The entry remains 5,950 bytes / `aef51eb19ab657608836e4191741d51e701a42681f8887fccb4b85fcf8d82c90`;
the worker remains 29,434 bytes / `8e12e3dad4c1d171cdf7b2c258d5af233470aed4fca3dc1faa2221e1c860ddf4`.
Runtime `d50e5c`, external contract `edbe80`, dispatcher `582955`, publisher
configuration, all original packages, native members and external assets retain
their original authorities. The parent's jobs helper-directory adaptation stays
outside the isolated prefix.

## Connected regression boundary

After the backend release passes its independent gate, new tests will run this literal clone API
on a tiny physical v2 fixture using the actual original and newly released
helper bytes. Only the fixture root, original manifest and package/file counts
are substituted. Copying, original byte proofs, source/destination membership,
exclusive ownership, callback fences, receipt writing and seal preflight remain
the genuine coordinator operations.

The intended first failures are the old hard-coded helper directory and old
backend/verifier release pins. A successful intended clone must contain the
exact new backend and metadata verifier, preserve the complete original v2
fixture, retain all unchanged helper/configuration bytes and produce the exact
derived file map in its receipt and seal preflight. The v3 manifest remains
unknown; a clone receipt cannot declare an installed-runtime seal.

Separate negative controls will keep an old verifier, pair the old backend with
the metadata verifier, corrupt the new verifier/backend, and mutate an original
or copied member during the callback boundary. These must fail without a
complete receipt or a newly blessed manifest. No test should obtain its expected
new release hashes from the coordinator's own constants.

The new `test_metadata_release.py` has nine cases: three intended new-pair
clone/seal assertions, four stale/damaged-helper controls, and two post-receipt
mutations of the copied new verifier or declared backend authority. The original
23-case clone file and three publication/scaling cases are copied byte-exact
into this new folder. Initial expected scope is 35 cases, with five failures
from the unchanged old release and 30 controls. This is a static expectation;
no execution has established it yet.

## Later actual operation

After actual RED, a minimal repair may change only the declared helper source
path, backend release row and verifier addition row. The original 480-second
copy allowance and full source/helper/external/destination proofs stay intact.
An authentic v3 inventory remains a separate parent-controlled gate with a new
measured manifest identity. The measured 8.934746-second metadata repeat is a
single audit observation; it does not prove full PJS inference fits the whole
600-second budget.
