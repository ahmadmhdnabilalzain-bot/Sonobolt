# Earned historical metadata diagnostic implementation

Parent's actual RED ran all 23 cases: 23 intended `NotImplementedError` failures,
zero errors/skips, 1.14-second test duration. Outer guard
`4d6c1ee0f41c4d7babd59e5609c80e71` failed with exit 1 after 2.008944676 seconds,
125.2265625 MiB peak. Original two stubs are preserved byte-exact under
`frozen-original-*.py`; original test b8a207 remains unchanged. GREEN execution and
real local pre/post witnesses are pending parent, not performed here.

## Implemented route

`local_witness.py` has standard-library-only helpers for bounded finite JSON,
duplicate-key rejection, exact embedded original bytes, physical/stable streaming
file identity, source/manifest/annotation/prediction/witness association, exclusive
owned publication and original-host pre/post witnesses. It never imports DJAI,
NumPy or a media decoder. JSON buffers are capped at 2 MiB; each embedded metadata
buffer is capped at 1 MiB. Original media are streaming hash inputs only on this
host; their expected byte count is checked before hashing.

`cloud_scorer.py` loads those sibling helpers and only imports the actual installed
DJAI evaluator after original packet/witness/code and pinned evaluator source
checks. The loaded module origins must match the pinned source paths. Guarded and
raw policies remain separate; all predictions and annotators are preserved. No
media, activation arrays, stems or old worker code are executed. The cloud never
opens original-host media paths: their original metadata is compared logically to
the local witness. Current diagnostic source bytes are checked against the
witness's source digests, using local cloud source paths rather than Windows paths.

After the optional publication hook, immutable intended output, original in-memory
buffers/API functions, current diagnostic/evaluator files, packet/witness and saved
output are checked. Failure removes only the same reserved inode, preserving old
and unrelated files. Callback arguments are independent decoded copies; canonical
intended bytes remain private. Partial-write-then-raise cleanup is owned from
creation onward. No stdout callback follows the final proof: saved artifact and
actual outer guard are the protocol.

Postflight requires the parent-supplied four exact hashes, complete zero-exit
unchanged-source guard and matching evaluator inventory, every expected
comparison/policy/annotator/source/reference/prediction identity, and literal false
claims for cloud media execution/current producer acceptance. All original files
and original code are rehashed against preflight byte/stamp identities after
postflight publication. It does not rerun numerical scoring locally. Its result
means only stable-original historical metadata comparison, with unresolved
edition/training/legacy-supervision scope retained.

## Parent execution, after GREEN and independent review

Use fresh output paths; neither original data nor old receipts are overwritten.
Original packet and authority list are pinned by `PACKET-IDENTITIES.json` and stay
ignored. The 27-file authority list retains local media, labels, manifests,
predictions, old requests/statuses, separation metadata and activations. CLI
preflight additionally retains that original authority-list file itself, so its
actual `original_count` will be 28; synthetic direct-API tests have 12 originals.

```text
.venv/Scripts/python.exe -B development/salami-historical-comparison-candidate/local_witness.py preflight PACKET ORIGINALS NEW_WITNESS
```

Root records fresh witness/packet hashes and copies only the small ignored packet,
witness and reviewed diagnostic source to cloud. Use the existing actual fixed
600-second / 3072-MiB guard for:

```text
.venv/bin/python -B development/salami-historical-comparison-candidate/cloud_scorer.py PACKET WITNESS NEW_RESULT --packet-sha256 HASH --witness-sha256 HASH
```

Root copies exact result and genuine outer guard back, records both hashes, then:

```text
.venv/Scripts/python.exe -B development/salami-historical-comparison-candidate/local_witness.py postflight WITNESS PACKET RESULT GUARD NEW_RECEIPT --witness-sha256 HASH --packet-sha256 HASH --result-sha256 HASH --guard-sha256 HASH
```

No source upload, production CLI override, new inference or current producer
acceptance is implied. These are developmental historical measurements. Neither
source/edition qualification nor customer second-chorus accuracy is established
by this infrastructure or synthetic checks. Loaded-instruction/runtime package
proof and atomic filesystem snapshots are not claimed.
