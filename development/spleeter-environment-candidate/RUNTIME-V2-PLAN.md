# Preserve sealed v1 and prepare a separately sealed v2 runtime

The authentic v1 inventory is sealed. Its original 3,626,548-byte manifest SHA
is `6af75cad58fa41e6b2863a88b46ad91be8416f30889dbdbe4479a584d5325822`.
It covers 19,147 prefix files and 63 packages, including original helper
`runtime_candidate.py` (`93c556...`) and `external_contract.py` (`259743...`).
The complete original prefix, manifest and `.runtime/spleeter-setup` provenance
remain read-only. No v1 receipt is rewritten, removed or invalidated.

The first PJS preflight found a compatibility mismatch: the authentic inventory
retains three empty declared stdlib files, while the old external consumer
required every declared file to have positive bytes. The frozen 90-case RED
recorded 10 failures and 80 passes. The narrow replacement contract admits zero
bytes only for genuine declared stdlib files with matching original identities.
Empty base/native/wheel assets remain invalid, and model checkpoint members are
explicitly nonempty. The original 65 tests and all new 25 tests remain unchanged.

## New-only source packet

| File | SHA-256 | Purpose |
|---|---|---|
| `clone_spleeter_runtime_v2.py` | `54172eda5df6d0a9edeed662f60e14cb437145e407af853458eebeaca6db4160` | Original-manifest-bound physical copy and two reviewed replacements |
| `prepare_spleeter_runtime_inventory_v2.py` | `27feda92c436b284933f7e90ab74328e2e0bb0563b1caf9e989b728fef61e7cd` | Fresh v2 inventory, original provenance and original wheelhouse reused |
| `../spleeter-runtime-candidate/evaluate_pjs_v2.py` | `b62033145b8dade067587478c457ca8aa5fc2e3533ad4441ef3bbf9aa8b593f9` | Original diagnostic body with only the runtime prefix literal changed |
| `../spleeter-runtime-candidate/test_evaluate_pjs_v2_publication.py` | `003763cb273c886d830902a9086079d45b7bba9e706f2110c064535e88b23360` | Original test bodies/decorators/assertions, driver-source fixture path adapted |

Replacement runtime helper:
`d50e5c1a2e591213422767cb348d4e1a6afc0ae4acaf4a3cd6e116a718de23ef`.
Replacement external helper:
`edbe80bea14fddb8148d6a177f63bf58f6edd6b6d31ff9ae67f5b9901eba03e2`.
Environment producer remains the verified `11bb30ca...` source. Original v1 setup
`1d1bdf1b...`, original PJS driver `286756fe...` and original publication tests
`87a477b5...` remain byte-identical. No default source route is promoted to v2.

## 1. Bounded copy, before a new seal

The clone runs directly from its development path in the reviewed Linux x86_64
workspace. It has one original 480-second internal deadline and must run under
the existing external resource guard. It accepts only `--run`; the source,
destination, output directory, original manifest, source count and replacement
hashes are fixed in the source. No network, installer, numerical/model import,
shell command, hardlink copy or recursive deletion exists in the script.

The original manifest parse read is capped at its original expected size plus
one byte. Length/SHA checks and parsing use the same buffer, followed by an
original identity recheck before clone writes. The four-case actual RED recorded
two failures and two controls passing in 0.073 seconds; the minimum repaired
reader passed the actual unchanged four cases in 0.048 seconds and cleared
independent review. The parent has launched the actual bounded clone; completion
and a new seal remain unverified. Exact original clone
`b738f174...` and previous setup `359cc334...` remain in named frozen archives.
See [the buffer regression record](CLONE-BUFFER-RED.md).

Before creating either new directory, it requires:

- Both `.runtime/spleeter-runtime-v2` and `.runtime/spleeter-setup-v2` absent,
  including dangling links.
- The exact original v1 manifest bytes/SHA and complete original file inventory:
  all 19,147 listed prefix files plus only `runtime-manifest.json`.
- Physical regular files and directories, no symlink/hardlink aliases, no unknown
  members, and complete original SHA/size validation.
- The two original helper hashes match v1's manifest; replacement source files
  match the reviewed new hashes.

It creates exclusive new directories, retains directory identities before each
writer/unlink, and copies original bytes with `xb` writers and streaming hashes.
Opened source identities and destination ownership remain checked. File modes,
including copied CPython executable bits, are preserved. Every original file is
copied before changes. The old copied manifest is also preserved exactly under
the new setup folder as `original-runtime-v1-manifest.json`.

It removes only the **owned copied** old manifest from v2, and replaces only the
two **owned copied** helper files, each after original SHA/size and inode checks.
New helper writers are exclusive; no unknown destination is overwritten. All
other prefix bytes remain identical to v1. Source geometry/stamps/full hashes and
the entire resulting v2 file set are checked again before and after the clone
receipt publication. A failed complete-receipt audit retracts only that owned
receipt; partial v2 copies remain for explicit review. The script never deletes
directories or broadens a cleanup scope.

The clone receipt status is `copied_not_sealed_not_inference_verified`. It
records the original manifest, retained exact copy, complete new file identities,
two replacements, clone source identity and limitations. A partial failure is
not reusable automatically: a repeat refuses existing v2 paths.

## 2. Fresh v2 inventory with original provenance

The v2 setup file must be staged at `.runtime/prepare_spleeter_runtime_inventory_v2.py`,
with exact source bytes. Like the original setup, its `ROOT` derives from that
staged location; direct development-source execution is unsupported.

It reads the original four pinned setup receipts and setuptools wheel from
`.runtime/spleeter-setup`, preserving their actual original paths. It does not
duplicate the 824,821,505-byte wheelhouse or reinstall packages. Its new outputs
are exclusively:

- `.runtime/spleeter-runtime-v2/runtime-manifest.json`.
- `.runtime/spleeter-setup-v2/external-assets.json`.
- `.runtime/spleeter-setup-v2/runtime-inventory.json`.

It independently binds the clone source and receipt, the exact retained/original
v1 manifest, and both new helper sources. It derives the expected complete v2
file map from the original manifest plus exactly those two replacements and
checks it before setup work and again in the final manifest.

Actual copied CPython still runs the original read-only `-I -B` sysconfig query.
Only sysconfig values beginning with the exact old v1 prefix derive new v2
expectations. Base interpreter, stdlib, version and isolation observations remain
fixed. Both original and derived sysconfig records are retained; original
provenance is not rewritten to pretend its original paths were v2.

The original guarded native traversal and SHA-bound framework/bundled loader
contexts remain. The new external/summary receipts retain the clone authority
and original wheel/source identities. The producer verifies the full prefix,
declared external files, vendor metadata and saved new manifest. No successful
v2 seal is asserted until that actual bounded run completes.

## 3. Actual PJS through the separate v2 diagnostic

`evaluate_pjs_v2.py` differs from original driver `286756fe...` by exactly one
constant: `.runtime/spleeter-runtime-v1` becomes `.runtime/spleeter-runtime-v2`.
AST comparison confirms all other executable syntax is identical. The original
driver and its original tests remain unchanged. The copied v2 test fixture only
selects the new source filename; all test function bodies, decorators and
assertions are AST-identical to the originals.

The full licensed PJS source, original geometry, production supervisor, original
whole deadline, publication/dependency/request/terminal authorities and summary
retraction behavior remain. There is no new resource allowance, truncation,
download, DSP normalization, model/provider selection or accuracy claim.

## Execution order and verification status

The parent must review this packet and confirm the unchanged 90-case GREEN before
any actual copy. The adapted diagnostic publication tests and independent
copy/seal source review precede actual inference. The parent owns all serial
cloud launches. Example commands, to be run only after those prerequisites:

```sh
.venv/bin/python scripts/run_guarded_check.py -- .venv/bin/python development/spleeter-environment-candidate/clone_spleeter_runtime_v2.py --run
.venv/bin/python scripts/run_guarded_check.py -- .venv/bin/python .runtime/prepare_spleeter_runtime_inventory_v2.py
.venv/bin/python scripts/run_guarded_check.py -- .venv/bin/python development/spleeter-runtime-candidate/evaluate_pjs_v2.py --run
```

At this source release, only AST/compile and exact-original comparisons were
performed locally. No clone, v2 seal, local/cloud test, install or actual model
execution was launched by this agent. V1 remains preserved. Successful inventory
or synthetic tests alone do not establish finite real stems, reconstruction
quality, instrument accuracy, musical generalization or DJ acceptance.
