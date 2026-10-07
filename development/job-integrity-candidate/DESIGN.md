# Job integrity repair candidate

This separate candidate began as byte-identical copies of the four files in
`development/staged-job-integrity`. The preserved source, snapshot manifest,
production modules and workflows are unchanged by this work.

## Observed cloud RED and candidate repair

The parent executed GitHub Actions run `37629210017` against repository
checkpoint `95bf6b9`. In its job-integrity group, 49 cases passed and two failed:

- `test_one_shot_failure_journal_error_cannot_skip_output_cleanup`: the first
  failed-manifest write raised `OSError` before owned invalid audio was removed.
- `test_failure_callback_cannot_publish_a_success_manifest`: a failure progress
  callback replaced `result.json` with `{"status":"complete"}` after the last
  failure write, while the returned object remained failed.

The local copied evidence is
`.runtime/cloud-verification/staged-red/staged-tests.xml`; the complete staged
run also contains failures in other components. This candidate claims no fix
for those components.

The failure handler now attempts and verifies failed-journal writes through a
small helper that records `persistence_error` for observed storage/validation
errors. Cleanup executes even if the first failed write is rejected. Successful
later writes preserve that observed error and the primary job failure. After a
failure callback, a `finally` clause restores and verifies the expected failed
manifest using the existing single-buffer semantic/byte-identity contract.
Locked media continues to retain explicit output-cleanup error/path metadata.

If storage keeps rejecting writes, the returned outcome remains failed with a
persistence error; a durable final manifest cannot be guaranteed. A callback
that deliberately tampers with a manifest plus rejected storage can leave stale
bytes on disk, which must not be trusted as a successful returned job.

The original 51 job cases passed in the parent's subsequent combined remote
gate at `1e00572`. The parent then added one regression before its next observed
RED. No local test, decoder or inference has run for this candidate. The current
52-case job gate and production integration remain required. This is a technical
integrity repair, not a music-quality or product-completion claim.

Initial SHA256 identities:

| File | Original/copy SHA256 before repair |
|---|---|
| mix_job.py | `5b512edaf6760d0cf8e770844287987470bb25c620de9b41a4008509385cfbfa` |
| test_integrity_light.py | `f7637dfd9e7977920800ed58267ce9997e559772665e27a74fa7966ebd87b6ef` |
| test_mix_job.py | `c2edf4f370b98cf76cd28b3f9a26bba705e79abb7b6306c2facd92c6d0a590a3` |
| DESIGN.md | `cacd90e89c1b1dff3a0e050fa3da5d6229d7f410324dbf2a3a955d53d0a54275` |

## Preserved predecessor notes

### Next candidate RED: nonserializable shared-plan mutation

After the parent reported the 22-worker/51-core candidate gate successful at
commit `1e00572`, independent static review found another failure-cleanup
boundary. The renderer receives the chosen plan from the same planning object
retained in the result. A renderer can publish a valid fixture result, then
mutate that shared plan to contain a nonserializable value. Canonical plan
verification raises TypeError; the failure journal tries to serialize the same
damaged planning object and raises TypeError again. The helper catches only
OSError/ValueError, so that error can escape before owned WAV cleanup.

One new stdlib isolation regression reproduces this through the real candidate
orchestrator and existing planning/render boundaries. It requires removal of
the already-written owned fixture output, a finite durable failed result equal
to the returned record, and unchanged source bytes. It catches an escaping
exception only to verify the cleanup boundary before reporting it. The parent
executed it in cloud run `37632977280`, checkpoint `ddeac54`: the combined
84-case gate produced 73 passes and 11 failures in 6.431 seconds. This job
regression failed as intended with an escaping `TypeError` and retained owned
WAV. Other failures belong to separately owned worker/branch changes.

After that observed RED, this candidate makes owned-output cleanup a `finally`
action independent of the initial failed-journal attempt. Failed publication
handles ordinary secondary exceptions without replacing the primary job error.
Every failed-record publication checks each top-level value for finite JSON;
invalid values, including damaged planning, are removed and named explicitly
under `invalid_result_fields` with status `invalid`. They are not converted into
apparently valid plan controls or silently stringified. Unchanged finite source,
request, render and artifact-path metadata remains available for diagnosis.
The expected failed object is still reasserted after progress callbacks and
verified by the existing single-buffer semantic/byte identity contract.

Both test files remain unchanged by this repair. The 52-case candidate gate and
integration checks await the root's remote GREEN. Local work is source/static
review only; no local test, worker import, decoder or inference was launched.
Preserved original test/source files and their hash manifest remain unchanged.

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
