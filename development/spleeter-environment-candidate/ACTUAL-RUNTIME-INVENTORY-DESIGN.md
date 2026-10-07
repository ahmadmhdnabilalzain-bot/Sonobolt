# Authentic runtime inventory preparation

The parent runs `.runtime/prepare_spleeter_runtime_inventory.py` serially under the existing resource guard in the reviewed Linux x86_64 Codespace. The preserved copy beside this note has identical bytes and must be restored to that exact `.runtime` location before use: its root calculation deliberately expects `.runtime/<script>`.

This script prepares an installed runtime inventory. It does not install packages, download files, import TensorFlow/Spleeter/NumPy, separate audio, or establish inference quality. The fresh prefix remains `.runtime/spleeter-runtime-v1`; setup receipts remain `.runtime/spleeter-setup`.

## Original authorities

The script pins the released environment producer, all six reviewed runtime helpers, and the exact publisher four-stem configuration. It copies only those seven files into the prefix, exclusively creating missing files; existing files must already match the original size and SHA-256. It pins the original pip resolution, reviewed 63-package closure, wheel receipt, and alias review. Actual installed METADATA and every physical prefix file are checked by the reviewed inventory API. Package licenses/METADATA are therefore retained in the exact prefix inventory.

The isolated interpreter's read-only `-I -B` sysconfig query must match the original setup receipt, Python 3.11, `/usr/local` base prefix, and the actual selected prefix. The script records the physical `/usr/local/bin/python3.11` base executable and every regular physical base standard-library file under `/usr/local/lib/python3.11`, including existing bytecode and native modules, excluding site-packages. OS link aliases are resolved and separately observed; records use canonical physical paths and deduplicate device/inode identities.

It records recursive read-only `ldd` observations for the base interpreter and ELF shared objects in the prefix and base standard library. The tool itself is hash-bound. Recognized static-loader observations record the actual tool exit code and static status. Missing or unfamiliar dependency observations fail the attempt. These declared files and observations are **not an exhaustive operating-system or loaded-library dependency guarantee**. Optional plugin dependency failures require examination of the actual receipt before any policy change.

## Budgets and publication

The internal deadline is 480 seconds; individual read-only commands have at most 10 seconds. JSON/aggregate native observations are capped at 16 MiB, individual command output is checked at 256 KiB after the bounded command returns, standard-library files at 100,000, and native targets at 4,096. Hashing streams 1 MiB chunks and checks the shared deadline and physical file identity. The parent guard supplies whole-attempt process/memory supervision. The output check bounds accepted/read output; it does not prove a strict temporary-disk bound during a command.

Publication exclusively creates `runtime-manifest.json`, `external-assets.json`, and `runtime-inventory.json`, then checks the saved manifest, original sources, external assets, tool, and all publication hashes again. Failure retracts only receipts created by this attempt whose device/inode ownership still matches, preserving the primary error. Valid copied helper/config files remain available for inspection; they do not create a valid installed selection without a complete verified manifest. Existing environment files, original setup/model receipts, and primary environment remain intact.

## Known acceptance boundary

The 197-case combined contract gate passed with zero failures/errors/skips in 10.764 seconds, guard `830eb69d1e7845829278b99376e22197`. That gate uses controlled runtime/process/model boundaries and does not establish actual installed-library loading, inference, memory/time cost, full-source musical quality, or complete descendant containment.

A concrete format incompatibility remains for actual inventory review: `environment_candidate._file` accepts zero-byte regular files, but `external_contract.validate_external_assets` rejects external rows with `bytes <= 0`. Authentic standard-library inventories may contain empty package files. This script retains those files without inventing positive sizes or silently omitting them. Actual setup/selection must expose and resolve that contract mismatch through a separate regression if such files are observed. No original runtime contract is changed by this packet.

No local execution of this script or model code was performed. The parent must retain the actual guarded setup result before declaring the runtime inventoried; actual licensed full-recording separation is a later, distinct gate.
