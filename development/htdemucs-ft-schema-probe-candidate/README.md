# Restricted official FT checkpoint schema probe

Inactive source-only diagnostic, direct parent `0d4bae0be29d1ee0a05ecb98d6487d1db41b591f`. The preceding actual FT trial safely loaded a checkpoint but refused the exact package-schema/class predicate before any learned forward. It did not retain the rejected field detail. This probe collects that missing evidence; it does not guess which field caused refusal, loosen the predicate or retry separation.

Reuse the frozen `ft_runner.py` and its exact `SOURCE.json`, original official e976 Demucs source inventory, original MDX source, four FT assets and original asset admission. Assets retain exact84,141,271-byte sizes, official MD5 and filename SHA8 witnesses, plus actual full SHA256 and physical identity frozen before loading. Setup may reacquire those exact assets through the original helper on Ubicloud; no new model/version or source is selected.

```sh
python development/htdemucs-ft-schema-probe-candidate/schema_probe.py --mode assets --work-root "$ASSET_ROOT"
python development/htdemucs-ft-schema-probe-candidate/schema_probe.py --mode inspect --work-root "$NEW_SCHEMA_ROOT" --asset-work "$ASSET_ROOT"
```

Inspection uses the SAME exact restricted globals-name allowlist and original official class identity, `weights_only=True,mmap=True,map_location=cpu`. Unknown globals still refuse before load. Importing the pinned HTDemucs class is necessary to satisfy this existing allowlist; **the probe never constructs it or performs a forward**. No MDX model is built or run. There is no unrestricted-pickle fallback, general-purpose object serializer, automatic allowlist expansion or hidden schema repair.

For each of the fixed four official packages, record only:

- Top-level dictionary/key types and exact string field names/value types.
- `klass` presence/type and whether it is the exact expected official class. Only that known class gets its module and qualified name recorded.
- `args` type/length/item types; `kwargs` type/keynames/value types.
- `training_args` presence and type, preserving missing versus explicit `None`.
- State dictionary size/string keynames/key types, tensor count/all-tensor status, non-tensor type labels and quantized-marker presence/type/literal-True status.

Do not serialize tensor contents or dimensions, arbitrary training settings, string field values, object `repr` or object `str`. Unknown restricted values receive a fixed descriptive type label. The current exact production schema is not called or altered, so an unexpected but safely loaded shape can be reported without being admitted for inference.

Original source and asset owners/hashes are reverified before and after each load. After release/gc, retain `SCHEMA-drums.json`, `SCHEMA-bass.json`, `SCHEMA-other.json`, `SCHEMA-vocals.json` individually; each is explicitly a one-package result with `all_four_complete=false`. A later refusal preserves these earlier proven diagnostic rows. Only after all four does `SCHEMA-PROBE-RESULT.json` report `status=inspected`, four packages, zero constructions and zero model calls. Finality failure removes only the still-owned completion JSON. The actual original600second guard encloses the entire inspection; an internal600 deadline uses the same initial start, with existing3072MiB/CPU2/floor256/launch1536 limits.

Twelve prospective controls cover missing/null/dictionary training metadata, non-dictionary roots, non-string keys, quantized/non-tensor state, no object stringification, the real safe-load API keywords/allowlist and unknown-global pre-load refusal, and the original600 deadline. Model/tensor markers and loader seams are explicitly synthetic and provide no learned-model evidence. They remain unexecuted locally; source checks are AST/JSON/Git/hash only. Prior126 controls plus12 gives138 prospective cases.

Source/tests/application and all prior trials remain unchanged. Schema inspection does not establish inference compatibility, quality or readiness. The official weights' commercial rights remain unestablished; this is bounded research evidence, not a license grant or production activation. Root owns the workflow, source peer, seal, publication and actual run.
