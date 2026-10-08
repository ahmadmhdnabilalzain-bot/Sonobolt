# Linked transport scope repair after actual supplemental RED

## Observed defects

The supplemental actual gate ran five cases: three intended failures and two controls, no errors or skips. Guard 37c5089e115b4352bb76b4159a5653f2 failed with exit 1 after 24.706315896 seconds, peak 286.96875 MiB. JUnit suite time was 23.546 seconds. The unlinked serializer rejected a valid 3 MiB result; the real unlinked core reached both planner and render before the new combined cap rejected it; the parent accepted a coherently graph-removed all-linked completion after unchanged parent admission and intact physical evidence checks.

## Minimal repair

Only mix_job.py, mix_job_worker.py and mix_controller.py changed. The core applies its added 2 MiB transport check only when supervised results carry the explicit linked execution marker. The serializer applies the compact budget only to a linked marker or an explicit compact job graph reference; original unlinked serialization retains the existing parent 16 MiB admission path. This restores scope without increasing any existing limit. Unknown or contradictory linked markers still encounter genuine parent policy validation.

The parent requires a graph only for complete, marked results whose original automatic closures are all linked. Mixed, unlinked and partial results preserve original graph-optional behavior. Graph verification, all physical original closure proofs, source ordering, code/request/result identities, final observer ordering and failure cleanup remain unchanged. Missing-graph rejection is transport-policy conformance: intact physical closures alone still prove the previously retained evidence.

The aacdfc epoch's affected sources, implementation, freeze and ACTUAL13 records are preserved under frozen-before-transport-scope-* names. All 18 tests, the harness, original-* sources, producer helper and every other original first-GREEN identity remain unchanged. Local verification parsed ASTs and independently checked bytes only. No tests, imports, inference, cloud job, assets, budget/default readiness, production or Git changes occurred locally.

## Remaining scope

The initial 13-case software gate already passed. This repair awaits independent review and the combined actual 18-case gate. Historical 20,286-row metadata replay is distinct from current native execution; synthetic admitted readiness remains a boundary fixture. Current genuine v3 cold startup remains unqualified and deferred. No cold fit, section accuracy, stem quality, Arabic coverage or twenty-track musical mix is claimed.

## Combined verification command

```sh
DJAI_LINKED_GENUINE_METADATA=1 PYTHONPATH=src .venv/bin/python -B -m pytest --import-mode=importlib -q development/linked-product-producer-candidate/test_connected_producer.py development/linked-product-producer-candidate/test_cold_admission.py development/linked-product-producer-candidate/test_metadata_transport.py development/linked-product-producer-candidate/test_transport_scope.py
```
