# V2 job/controller integration requirements

Read 2026-10-07 from production `mix_job.py`, `mix_controller.py`, `deck.py` and the staged executor. Parent owns production job/controller edits. This document does not change or verify those paths.

## Explicit schema support

`mix_job.create_mix` currently accepts only v1 at line84. `MixController._verify_child_request` likewise requires v1 at line403. Replace each exact equality with a deliberately shared allowlist `{scheduled-performance-plan-v1, scheduled-performance-plan-v2}` **only after** the installed executor supports both contracts. Unknown versions fail. V1 does not execute/accept effect controls; v2 validates cut/echo/scratch controls and full tails. A schema allowlist alone does not establish control execution.

The normal regular-pulse planner remains v1/bass exchange until a deliberate selection policy emits a v2 plan. The staged proposal API offers technical alternatives, retains unknowns and supplies no artistic ranking. Do not promote a candidate merely because it validates, or call the resulting decision expert-quality.

## Canonical identity chain

Use the existing canonical encoding everywhere: UTF-8 JSON with `sort_keys=True`, `separators=(',', ':')`, `ensure_ascii=False`, `allow_nan=False`.

1. **Request:** hash the complete saved prepared request excluding only `request_sha256`. Preserve uploaded order/unique track IDs, original absolute paths/hashes/bytes, total target frames and exact optional instruction text.
2. **Planning:** `planning.request_sha256 == request.request_sha256`; `planning.plan.request_sha256` must match the same value. Instruction parse result remains identical across request/job/planning. Unresolved syntax/chorus evidence remains unsupported in both schemas.
3. **Chosen plan:** `planning.plan_sha256` equals SHA-256 of the **entire chosen plan**. V2 cut parameters, effect controls, wet/dry envelopes, source-window controls, schema, selection evidence and limitations all participate. Do not strip new controls or preserve a pre-augmentation plan hash.
4. **Render:** `render.plan_sha256` equals that chosen-plan digest. Output hash, exact frames/rate/stereo, every uploaded track identity and complete status must still match.
5. **Saved records:** require owned `request.json` and `planning.json`; the persisted planning record must agree with the embedded planning object. Retain/check these identities through completion callbacks, in addition to media/runtime/source checks.

Production controller already checks request→plan→render digests, but core `mix_job.create_mix` currently does **not** explicitly compare planning/request/render plan digests. The core CLI path needs those checks too; a controller wrapper must not be the only protection. Update existing mocked job fixtures to emit valid canonical identities rather than weakening validation for tests.

If selection augments a baseline v1 plan, preserve its digest as `baseline_plan_sha256` in explicit selection provenance, then recompute the chosen v2 plan digest and replace `planning.plan_sha256`. Record the proposal/policy identity, candidate control identity and technical/uncalibrated selection status. Store bulky candidate alternatives separately with an artifact digest; avoid copying all raw reports/candidates into the 2 MiB chosen-plan/result contracts. No source identity or requested duration changes during augmentation.

## Control execution agreement

- Core job still requires every upload exactly once in the dry track schedule. A return must identify the outgoing participant and its original SHA, not an additional source or an omitted required track.
- Shared pure control validation must determine the normalized original-source windows, source-position knots, exact effect end, dry duck and transition controls. Renderer records this execution manifest; job/controller can compare declared controls with their normalized manifest rather than trusting a version string or gain count alone.
- Echo tails finish in the declared global target before the next transition. Scratch remains inside its own overlap. At most one return overlaps the two dry decks, and that return reuses a participating recording identity. Keep stream count distinct from musical track count.
- Existing sample/true-peak checks, exact FLOAT WAV frame count, one whole-set gain, source preservation, implementation inventory/archive, output ownership, cancellation and failed-artifact handling apply unchanged to v2.
- The new technique/effects modules must be installed under normal production imports and included in the controller's `src/djai/*.py` source inventory. Staged importlib names are test topology, not production dependencies.

## Publication identity review

The independent review found an inherited standalone-renderer gap: raw scanner identity was discarded before publication reading, and final/source checks preceded fingerprint work/temp cleanup. A callback during fingerprint work could mutate output/source and leave a stale successful identity. The staged renderer now retains/rechecks raw scanned hash after publication read, captures/rechecks renderer/control/effects identities, and rechecks final/source identities around final completion recording. These changes are **unexecuted** under the resource hold. Root should fix/retest the production path independently of v2 adoption. Core job/controller already add later media/runtime checks, but those wrappers do not excuse standalone renderer publication gaps.

## Required integration regressions

- Valid v1 success remains accepted; valid v2 source-bound cut/echo/scratch output is accepted after execution-manifest/hash checks. Unknown schema and v1 with new controls fail.
- A v2 cut knot, effect window, dry gain, tail end, source SHA or schema change without recomputing the plan digest fails. Recomputing the chosen digest after legitimate augmentation succeeds, while mismatching renderer digest fails.
- V2 cannot introduce a third source identity, omit an upload, alter target duration or bypass an unresolved mandatory instruction.
- Saved planning record mutation, source mutation, output mutation during provenance/completion, malformed/omitted execution controls and stale implementation identity fail and remove only owned final media.
- Actual FFmpeg preparation and shared EBU scanner exercise known delayed impulses, complementary cut ramp and dry-ducked finite scratch signal. The opt-in staged real cases are prepared but **not launched**; their signals establish controls, not expert turntablism.

All current staged source/evidence changes after the original16-case unmanaged run require a fresh guarded gate. Resource hold does not become successful verification.
