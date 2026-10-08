# Authentic v3 inventory seal: scoped receipt review

The authentic inventory command completed under the original guard. The saved manifest is now an earned runtime inventory authority. This is **not inference verification**.

## Actual execution

- Guard: `087c426d3a5f45dba1aa15744da4e5db`, complete, return code 0, source inventory unchanged.
- Outer elapsed time: 303.512144453 seconds; peak sampled process-tree RSS: 137.23046875 MiB.
- Guard limits: 600 seconds, 3072 MiB process tree, 256 MiB available-memory floor; minimum launch availability 1536 MiB.
- Summary elapsed time: 250.744569356 seconds before the final audit work. This differs from the outer elapsed time.
- Status: `inventoried_not_inference_verified`.

## Exact authorities

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| Runtime manifest | 3,626,674 | `8bfb4c58780a44352b81942b652be026849911f5662964ab1a58cb8d050e80be` |
| Inventory summary | 8,424 | `b07f264902075601eda61840d5a4b254e39e032664a068b618dbc5f7c04d01d2` |
| External inventory | 556,922 | `fca8b28133d6074e3a4d9066636ebf3bcbf9d5d038fa9f69ad16707b81a3a964` |
| Original v2 manifest | 3,626,548 | `daebf3f9cfc8579ceeba38e01994f38bc38a6165f022e8a2e5786fd600e8a975` |
| Authentic clone receipt | 3,410,685 | `9dd1e7e889a8c04b82e81532cf6931582920367f271938b028f555a1f56d4088` |

The manifest records 19,148 prefix files (2,256,250,580 bytes), 63 packages and 1,126 external files (82,357,632 bytes). External roles are one base interpreter, 1,074 stdlib files and 51 native libraries. All 441 saved native-target observations report tool exit code 0.

## Independent full-map comparison

The complete v3 file map equals the authentic clone receipt map. Relative to the complete original v2 manifest, no files were removed, exactly three were replaced (`isolated_backend.py`, `isolated_entry.py`, `isolated_worker.py`), and exactly one was added (`selection_verifier_candidate.py`). The backend and verifier are the earned `754be056...` / `0b365a3e...` pair. All other original manifest fields, including all 63 package versions, wheel provenance, vendored metadata and external-asset rows, are identical.

The external receipt contains exactly the manifest's external rows. The measured eight sysconfig paths equal the derived v3 expectation: prefix-dependent paths use v3; base interpreter, stdlib and include paths remain external. The source identities bind the original v2 manifest, authentic clone receipt, inventory810685, clone d1b8, immutable publisher configuration, reviewed original setup receipts and exact helper releases. Full identities are retained in `ACTUAL-SEAL.json`.

## Scope and remaining work

This local review compared complete saved receipt contents and their hashes. It did not rehash remote runtime files or execute `installed_selection`. The authentic inventory command's own file checks and guard completion remain the execution evidence.

The declaration remains `explicit-reviewed-files; operating-system-dependencies-not-exhaustive`. Read-only dependency observations do not attest every loaded library or loaded Python instruction. Setup imported no numerical runtime/model and performed no inference. The next genuine v3 supervised stem execution requires its separate earned bootstrap and actual whole-job guard result; stem accuracy, role/chorus accuracy and musical quality remain unaccepted.

Original source810685, tests203634 and their existing RED/GREEN/freeze records were not modified by this receipt review.
