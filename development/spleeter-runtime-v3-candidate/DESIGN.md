# Exact v2 to v3 clone and seal preflight

Status: **implementation frozen after actual RED; unchanged23-case GREEN
pending. No clone, seal, install or inference.** Actual RED receipt
`.runtime/cloud-reports/spleeter-v3-clone-seal-red.xml`:23 failures, zero errors
or skips,0.430 seconds. All failures were the intended unimplemented clone
entrypoint. Guard `d442a2f1f74b4fbf88190f4639e4b41e` returned exit1,
elapsed1.405886 seconds, peak47.144531 MiB. Original RED scaffold58f8c65c is
retained byte-for-byte as `frozen-red-clone_candidate.py`.
The parent has verified the unchanged 26 connected-context tests (26 passed,
74.914 seconds; guard elapsed75.944970 seconds, peak56.730469 MiB). That gate
earns preparing a fresh runtime; it does not prove real PJS completion in600s.

## Fixed smallest change

Original source: `.runtime/spleeter-runtime-v2`, manifest3626548 bytes,
SHA `daebf3f9cfc8579ceeba38e01994f38bc38a6165f022e8a2e5786fd600e8a975`.
This pin is the existing measured v2 probe authority, not a future v3 seal.

Fresh exclusive roots: `.runtime/spleeter-runtime-v3` and
`.runtime/spleeter-setup-v3`. No existing destination is adopted, overwritten,
recursively deleted or hardlinked. Original v2 files and directories remain
physical and unchanged before/through final publication. Partial v3 copies
remain on failure; only an owned complete clone receipt can be retracted.

Copy all19147 original prefix files plus the original manifest first. Preserve
all original package files, licenses, native payloads, modes, `pyvenv.cfg`,
configuration and wheel provenance. Retain the exact original manifest outside
the new prefix as `original-runtime-v2-manifest.json`, then remove only its
owned copy from the v3 prefix. Replace only these three **owned copied** files:

| Prefix member | Original v2 SHA-256 | New bytes and SHA-256 |
|---|---|---|
| isolated_backend.py | `43b7ab1a989bd076b27df6187f47182bd6de4a43263ee932946f15c859ab08fd` |17245 / `25a1033f34fba1ade3ed14fd80987100467c425d50b965bbdf562f5b2c81e1be`|
| isolated_entry.py | `aad8284b7bbfe1722f8f9ee54e6773c72122034da0138d96d35b00edee02536c` |5950 / `aef51eb19ab657608836e4191741d51e701a42681f8887fccb4b85fcf8d82c90`|
| isolated_worker.py | `a4fedccc3814cd4cd70c823c22a5135daae95383c8b46a1a3eaed524da403596` |29434 / `8e12e3dad4c1d171cdf7b2c258d5af233470aed4fca3dc1faa2221e1c860ddf4`|

Add the previously absent sibling `selection_verifier_candidate.py`,8266 bytes,
SHA `964154a842eba4847bc0a08027fd8b0db89db839b9fde40b48d5b0083164eaff`.
It is required by the earned backend's pinned import. The new complete prefix
therefore has19148 files before its manifest is published. The original d50
runtime, edbe external helper, 5829 dispatcher and publisher4stems configuration
stay byte-identical. The changed **parent** jobs021dbc implementation remains
outside the isolated prefix; cloning does not promote it to production.

All replacement/addition sources come from the frozen earned integration
runtime directory. Both size and full SHA are fixed before any destination
creation and rechecked after copying and publication. No hash is derived from
arbitrary current files and then treated as an approved release.

Original manifest external assets are checked before any copy and through the
final audit; their paths/roles/bytes/SHA are retained rather than rewritten for
v3. Original wheel provenance and63 packages are unchanged. A v3 runtime seal
must use the existing environment producer and original reviewed receipts, not
a clone receipt or cached expected manifest as runtime acceptance.

## New source and frozen tests

`clone_candidate.py` reuses only the original reviewed v2 standard-library
ownership, tree, byte hashing, exclusive copying and receipt primitives. Their
function bodies were preserved verbatim from the archived v2 source54172eda
for the original23-case gate. The separately observed3-case publication/scaling
RED now earns creation tracking in `save_new`; the other11 original primitive
bodies remain identical. See `PUBLICATION-SCALING-RED.md` for exact evidence.
The new `clone_runtime()` and `validate_clone_for_seal()` now implement the
observed23-case contract. They take no caller authority arguments; the
real command uses the fixed constants above. `V3_MANIFEST_PIN = None` remains
explicitly unknown before an actual successful v3 inventory.

`test_clone_candidate.py` uses actual tiny files and actual old/new released
helper bytes. It substitutes only source-prefix/package counts and a bounded
fixture manifest; all byte/hash/tree/copy/ownership/receipt operations remain
genuine. It imports no numerical/model code and runs no interpreter/tool.
Cases exercise the connected clone and subsequent seal preflight, including:

- Exact three replacements/one addition, complete file map, preserved v2 and
  retained manifest; positive seal preflight derives the map without a seal.
- Existing roots; malformed/changed source manifest, unknown member, changed
  binary, changed unchanged-helper authority, missing/changed release source.
- Changed original external asset before copying and during a copy callback.
- Original source mutation during a copy and an extra member after receipt
  writing; no complete receipt remains on failed final validation.
- Seal preflight rejects late member/helper/notice/receipt/retained-manifest/
  external corruption and refuses an existing purported seal.

Parent command for the actual RED, inside the existing600s/3072MiB/floor256
guard, with no local execution:

```text
.venv/bin/python -B -m pytest -q --import-mode=importlib development/spleeter-runtime-v3-candidate/test_clone_candidate.py --junitxml=.runtime/cloud-reports/spleeter-v3-clone-seal-red.xml
```

For the fresh unchanged GREEN, use the same command with
`spleeter-v3-clone-seal-green.xml` as the output. Only AST/hash/static checks ran
locally: original23 test bytes9468bdf8 and all12 original primitive bodies remain
unchanged. The implementation binds immutable source/release expectations,
checks original source/external authorities before copying and after callbacks,
derives the new complete map, and rejects source/clone/receipt changes before
returning a map to the future inventory route. It does not perform inventory,
sysconfig/ldd observation or model execution.

## Exact seal integration following RED/GREEN

The existing reviewed v2 inventory script supplies authentic sysconfig,
original wheel/package metadata verification, complete prefix membership,
base/stdlib/native external assets and bounded ldd observations. Its new v3
adaptation will make only the necessary declared changes: originalsourcev2,
newprefix/setupv3, newclone source/hash/schema, originalv2manifest/retainedname,
three replacement sources plus one addition, and expected19148 file map.
No installed package/config/model is changed. Original setup provenance stays
in `.runtime/spleeter-setup`, with existing root-confined read-only loader
contexts; v2 original receipts remain untouched.

The earned seal-preflight must recompute its expected map from the original v2
manifest and fixed new source pins, compare the clone receipt and exact current
prefix, and recheck original source/external authorities. It returns only that
expected map to the existing inventory route. The v3 manifest has its **own
measured identity** after actual sealing. It must never reuse the v2 hash.

An actual root-owned clone, authentic v3 inventory, installed selection and
out-of-band parent context are required before the separately planned v3 PJS
driver can run. No weights are copied or acquired here. No source geometry,
600s/3072MiB budget, CPU2 policy, full-byte checkpoint or publication predicate
is changed. This packet makes no native ABI, inference speed, separation
accuracy, instrument truth or chorus/Arabic capability claim.
