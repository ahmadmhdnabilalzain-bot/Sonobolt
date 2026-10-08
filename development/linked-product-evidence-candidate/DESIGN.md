# Linked product evidence: initial causal RED packet

## Scope and immutable baseline

This packet is RED-only. `linked_evidence.py` contains six unimplemented narrow
publication/resolution contracts. Four exact production modules are preserved
under `original-*`, with byte/SHA identities in ORIGINALS.json. No production or
existing product candidate file changed, no cap raised, no model/runtime/audio
recording was acquired, and no local test or project import was run.

This gate separates lossless metadata representation from expensive physical
runtime verification. It does not establish stem/section quality, whole-job time
fit, native containment or customer artistic acceptance.

## Proposed narrow contract

- publish_dependency_index(rows,destination,maximum_chunk_bytes): exact original
  ordered finite rows in exclusive bounded chunks; index contains chunk refs,
  exact row_count and canonical ordered rows_sha256. Reject contradictory same
  path identities. read_dependency_rows verifies every index/chunk/count/order/
  byte/semantic identity and yields every original row, including the last.
- project_source_view(full artifact path,selection ref,owned root): bind unchanged
  original artifact and selection; retain exact source/geometry/canonical/stems/
  configuration/model/upper-band fields in a small view. Runtime inventories and
  full isolated dependencies remain in the original referenced record. A pure
  validator checks full original correspondence and source; view corruption,
  foreign selection and changed original are errors, never absence or certainty.
- publish_job_evidence/verify_job_evidence: explicit 2-20 uploaded track IDs, one
  shared bound original selection, original per-track view/index refs and exact
  all-track membership. Repeated source uploads are valid; deduplication cannot
  lose their distinct track occurrences. Target root envelope <=2 MiB, preserving
  existing kind-specific limits. No independently normalized/verified-band claim.

Bound JSON references use reference_schema='bound-json-reference-v1', physical
path, exact bytes, raw SHA and canonical finite JSON semantic SHA. Source view
uses source_view_schema='linked-sources-v1'. Dependency indexes use
index_schema='dependency-index-v1', ordered chunk refs, row_count and rows_sha256.
These are explicit candidate names, not an implicit existing production mode.

## Connected failure predicates

The real private automatic capture, ExecutionContext, core create_mix and
MixController modules are loaded with package-qualified names from immutable
copies. Original source/cache/contracts/jobs/planner/performance modules remain
real. NO unimplemented subject helper is called before these consumer actions:

1. Capture must retain/resolvably bind processing.linked_dependency_indexes rather
   than silently omit them. Expected returned dependency_indexes has exact refs.
2. Actual context retains a real parsed source map/receipt/artifact, then its last
   indexed leaf changes. A final dependency proof cannot return success.
3. Actual parent canonical-copy publication checks first pass; then the indexed
   leaf changes. Parent must reject, not accept an opaque reference as leaf proof.
4. Actual customer create_mix reaches genuine request/source headers, real source
   report validator/planner, and controlled numerical render. A previously indexed
   leaf changes at that reached boundary. The owned WAV must be retracted and the
   result failed. This is a core-route boundary test, not native UI/process proof.
5. The actual parent bounded JSON reader accepts an independently small twenty-
   track reference envelope. This control alone is not graph admission.

Small leaf files contain explicit opaque metadata bytes, NOT decoded stems or
installed runtime assets. Customer core cases generate two-second PCM silence
only for genuine source-header validation; analyzer and render signal boundaries
are controlled. Sources, records and paths remain genuinely hash-bound files.
There is no original music reading or fake numerical separation acceptance.

## Scale and original data

One opt-in case uses exact already-owned ignored authentic request/separation
metadata. Root sets DJAI_LINKED_GENUINE_METADATA=1 and supplies those original
buffers at .runtime/cloud-reports; missing/changed files then fail, not skip. The
10,158,242-byte request SHA is1812632e...; the 10,011,681-byte separation SHA isc7e5ea9e...
(full pins are in the test). It preserves a byte-identical owned metadata copy,
original 20,286-row selection order and every source/stem geometry field. It
streams the row oracle and does not deepcopy twenty large records. It performs
no checkpoint/audio/model/process execution or genuine leaf-byte rehash. All raw
receipts stay ignored and outside Git. Default unit cases use small synthetic
metadata, including twenty distinct uploaded IDs referring to one repeated
source, which is a valid upload case and does not allocate twenty huge objects.

## What actual RED/GREEN can establish

Static expected expansion: 23 cases,20 feature failures and3 controls when the
metadata opt-in is enabled. Direct stub failures are expected; connected negatives
must reach actual source/copy/context/core/render predicates and fail specifically
because linked leaves are ignored. Parent cloud RED is required before changes.
Ordinary CI skips exactly the one owned-data opt-in case.

Later implementation must adapt these exact private producers AND consumers,
retain existing original native request/status/raw/decorated result identities,
validate physical/index membership and every original byte at terminal boundaries,
and preserve primary errors and owned cleanup. A helper-only GREEN is not product
completion. Current one-second cold admission policy and authentic timing remain
unresolved. Metadata refs do not remove selected verifier or leaf-byte work;
union deduplication is valid only inside one callback-free authority phase and
still leaves repeated earlier-source verification costs as a separate gate.

```sh
DJAI_LINKED_GENUINE_METADATA=1 PYTHONPATH=src .venv/bin/python -B -m pytest --import-mode=importlib -q development/linked-product-evidence-candidate/test_graph_contract.py development/linked-product-evidence-candidate/test_connected_consumers.py
```

No implementation exists yet. ORIGINALS.json and RED-FREEZE.json bind every
source/test/harness byte; no installed checkpoint or annotated music is included.

## Prelaunch fixture clarification, before first actual RED

Parent identified a performance-contract false-positive risk in the original
controlled renderer. The original22 packet remains byte-exact under frozen-initial-*
and has never run. Only the customer-core test renderer was clarified: it now
calls genuine scheduled_render._validate_plan, returns the current normalized
transitions/effect policy/effect automation contract, and preserves the explicit
controlled numerical-return hash. The same complete real customer path runs once
unchanged as an independent positive control. The mutation case additionally
requires a linked/index/dependency error after reaching render, so an unrelated
performance validation error or early cap/schema failure cannot satisfy it.

All four other consumer function ASTs, helper/stub/projection tests, harness and
four production originals are unchanged. The expected count is23 with opt-in:
20 feature failures and3 controls, still static only. This fixture amendment is
not a source/performance-policy/model change and ran no test or project import.

## Observed first RED and package-only fixture recovery

The first 23-case run did not establish the connected feature RED: 16 direct graph cases failed at the unimplemented APIs, one graph control passed, and all six connected cases had setup ImportError because the private package lacked the genuine djai.__version__ imported by mix_controller. No connected hook reached. The outer guard 58f66e90327e4ba2860c054b6d8aaeac failed in 3.013682032 seconds with 172.5039 MiB peak RSS; pytest took 1.99 seconds.

The authorized correction is one fixture assignment: package.__version__ is read from the real djai package constant before loading private consumer copies. Controller relative imports for audio, cache, performance_contract and mix_execution already resolve to the declared genuine aliases or private context. No validator, subject, test assertion, or private production copy changes. The pre-correction harness/design/freeze are retained as frozen-before-package-version-*. A new actual 23-case run is required; anticipated 20 failures and three controls remain static expectations.
