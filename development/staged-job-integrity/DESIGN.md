# Core customer job identity closure

7 October 2026. The waiting source freeze has released. This folder now holds reviewed staged identity fixes and updated/new tests. The production job is unchanged. Two cheap actual RED gates reproduced defects; later fixes still require a fresh successful gate. The latest11-case attempt failed prelaunch under memory pressure.

## Observable contract

A completed core CLI job must bind its exact saved customer request, each saved musical map, the complete chosen plan, the renderer's plan digest and the final audio. Completion callbacks cannot change these authorities while retaining success. The GUI wrapper is a second check, not the core CLI's only authority.

Use UTF-8 canonical JSON (sorted keys, compact separators, original Unicode, finite values). The prepared request excludes only its request_sha256 when computing that digest. Planning must retain the same request digest and exact parsed instruction record for both planned and non-rendered outcomes. A chosen plan embeds that request digest; its complete canonical digest must match planning.plan_sha256 and render.plan_sha256. V1 remains the only accepted schema until v2 execution is installed and its normalized control manifest is validated.

Capture saved owned request/map/planning byte hashes immediately after their atomic writes; check them after every arbitrary callback and expensive boundary and again before returning. Bind completion result.json to the returned object too. Validate the request digest independently of planner implementation. Rendered mutation of the passed plan is rejected rather than quietly accepting a different chosen plan. Cleanup deletes only the job-owned final WAV.

## Prepared regressions

The existing mocked expensive boundaries now emit valid canonical identities. New cases damage planning request identity, embedded plan request identity, plan digest, omitted digest, interpreted instructions, renderer digest, saved request/planning/map at rendering or completion, and the in-memory plan after rendering. Existing source/output mutation, all-upload retention, exact duration, callback snapshots, invalid input and unsupported-instruction tests remain.

The stdlib-only isolation harness `test_integrity_light.py` substitutes expensive modules and audio info while executing the real staged orchestrator against actual source/JSON bytes. Its first frozen gate reproduced5failures/1validpass; after those fixes, the next reproduced3new failures/6passes. The latter8 fixes are staged: canonical request/planning/plan/render binding, saved artifacts through callbacks, single-buffer expected-object/hash snapshots and locked invalid-output failure persistence. There are now11 cheap cases. The last2 failure-journal/callback regressions remain unrun and unfixed; the latestattempt never launched. The40-case real-preflight suite remains unrun. See `docs/LOCAL-EXECUTION-BLOCKER.md` for exact receipts and limits.

Next obtain meaningful RED evidence for the remaining two cases, make the smallest failure-handler repair, run the whole isolation and real-preflight job suites, then integrate after independent review and run fresh affected/production checks. No current-stage successful combined gate or promotion exists.

This work closes technical result identity; it does not attach richer music evidence, recognize choruses, select effects artistically or finish the product.
