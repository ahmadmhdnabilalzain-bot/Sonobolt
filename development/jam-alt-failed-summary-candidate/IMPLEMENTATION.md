# Earned failed-summary repair

Actual five-case RED matched the causal expectation: two feature failures, three controls, zero errors/skips; JUnit12.391 s. Guard032ee71074b04146b24fc6c2962004f3 failed exit1 in13.468527908000397 s, peak192.703125 MiB; final source inventory verification is not claimed on this failed guard. Original RED packet is preserved byte-exact under frozen-red-epoch.

Only one writer argument changed in staged driver run_pair's exception handler:

`deepcopy(result)` → `json.loads(_json(result))`

The same existing finite/bounded canonical JSON roundtrip already used by successful publication now determines failed-summary key order before atomic_json. Status, primary error, zero scores/transitions, source/list ordering and separate persistence_error handling are unchanged. The returned result need not expose canonical insertion order: the launcher reconstructs its already required canonical intended bytes.

The launcher is unchanged94dec; no acceptance predicate or complete/output mutation proof changed. All five tests, harness, scorer, fixed protocol, source pins and published sources remain unchanged. Current repaired driver is21,687 bytes SHAe0627f9c828a752adf8b74bae3d9147b403b2bf721bd5259ea819b62065a2cbc. Full-byte delta and AST parsing were checked without imports/execution. Actual unchanged-five GREEN remains pending parent execution.

The authentic pilot's primary voice canonical-timeline error is neither fixed nor reclassified here. A later explicit reviewed source-family update must bind this new driver alongside any separately earned voice-worker fix before another authentic attempt. This packet adds no wrapper, allowance, registry entry, model or runtime.
