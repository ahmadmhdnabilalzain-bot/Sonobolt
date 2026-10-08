# Installed v3 performance admission audit

## Decision

The demonstrated authentic cold v3 stem route has no established fit within the unchanged automatic branch grants. Correct handoff, cleanup and publication contracts are separate from performance admission. This audit changed no implementation or tests and ran no model or project module.

## Actual observations

| Scope | Seconds | Interpretation |
|---|---:|---|
| Complete authentic stem outer guard | 461.902353 | Bootstrap, parent/child processing, publication and terminal audits |
| Saved inner supervisor resource observation | 317.067028 | Elapsed from supervisor entry through processing/cleanup, sampled before remaining final publication and authority checks |
| Remaining allowance supplied to supervisor | 521.886782 | Original diagnostic allowance at handoff, not an automatic branch grant |
| Separate forward outer guard | 205.523025 | Existing stems; input/runtime admission, forward and terminal audits |
| Forward import / load | 3.778116 / 0.092810 | Explicit stages within that diagnostic |
| Frontend / numerical forward | 0.308117 / 0.413280 | Explicit numerical stages, not production structure-worker latency |

The stem outer and inner timings overlap. Their difference, 144.835325 s, is an aggregate boundary difference, not a separately measured pure audit phase. The original 600 s minus handoff allowance is 78.113218 s of aggregate pre-handoff work. No saved timer divides it into discovery, verifier construction, source checks or other setup. The forward's pre-publication marker is 157.657284 s, leaving 47.865740 s to outer completion; this includes terminal work and guard overhead.

Stem TensorFlow import, resampling, separation inference, individual audit-call costs and production `structure_worker` latency are not independently measured by these receipts. Do not add overlapping scope timings or equate a diagnostic with a different production route.

## Actual budget formula

[`SharedJobBudget.optional_deadline`](../../src/djai/automatic_analysis.py) reserves 90 s for rendering and 10 s for each other unfinished baseline:

```text
track window = max(0, deadline-now-90-10*remaining_tracks)/(remaining_tracks+1)
branch grant = max(0, min(track_deadline, deadline-90)-now)/pending_branches
```

Stems has four pending branches; sections has three. Their existing startup floors are each one second. The optional track window starts after baseline; actual earlier branches, discovery, observers and evidence checks consume it. Grants are recomputed after discovery. Branch positions remain fixed even when earlier branches are unavailable.

| Fresh first source | Optional window | Stems maximum | Sections before stem/earlier costs | Sections after maximum stem cost |
|---|---:|---:|---:|---:|
| Two tracks | 250 s | 62.5 s | 83.333333 s | 62.5 s |
| Twenty tracks | 16 s | 4 s | 5.333333 s | 4 s |

These are optimistic bounds assuming zero baseline, earlier-branch, discovery, observer and evidence cost. The final-source theoretical bound, even with the complete 600 s still available, gives stems 127.5 s and sections 170 s. It is not a guaranteed attainable grant.

The recorded cold stem supervision observation already exceeds all those stem grants. The separate forward total also exceeds the theoretical sections bound, but a different route was measured, so this identifies unproved fit rather than a measured production-worker timeout.

## Admission consequence and bounded next gate

Authentic discovery could exhaust a small track window and cause safe deferral. If it leaves at least the one-second floor, current policy can launch the expensive cold worker with a much smaller allowance. An inner timeout is a typed fatal supervisor failure that can abort the whole mix; it is not an ordinary optional-model failure.

An unchanged full-model retry under the 62.5 s or 4 s automatic grants is not justified by these receipts. The next bounded gate should establish safe admission: a causal regression requiring deferral before launch when the actual shared branch grant cannot support the demonstrated cold execution, followed by a genuine supervised customer route retaining the installed selection, grant records, explicit deferred/unknown evidence and final source/closure preservation. Keep the original whole deadline and memory policy. A claim of successful automatic model execution needs a later measured run under its actual branch grant. The larger diagnostic allowance and tiny process facade do not provide it.

## Receipt identities and limits

[PERFORMANCE-ADMISSION.json](PERFORMANCE-ADMISSION.json) retains exact local byte/SHA identities for the current production formulas and the genuine summary, separation, request, status and two guards plus forward output. Raw metadata is under ignored `.runtime/cloud-reports`; no media was read or acquired. Stem receipts bind the full unchanged PJS source, 531,692 mono PCM24 frames at 48 kHz, and 488,493 stereo canonical/stem frames at 44.1 kHz. Outer peak sampled RSS was 2,008.148438 MiB; inner peak was 1,808.691406 MiB; forward peak was 698.093750 MiB. These observations fit the diagnostic's 3,072 MiB ceiling on that host; they are not bounds for other inputs or the connected automatic parent.

This is one reused Japanese solo-singing recording, with unknown model upper band and unverified separation accuracy. There is no functional chorus, second-chorus, Arabic or artistic DJ acceptance. Sampled process ownership is not kernel containment. Sequential hashes are not atomic snapshots or loaded-instruction attestations.

## Separate authentic-size and final-order blockers

The frozen handoff candidate b918a8/c6937c/c8a4d4 was reviewed without imports or execution. Exact authentic request and separation JSON were counted with streaming standard-library `JSONEncoder.iterencode`, using the production two-space indentation:

| Minimal structure | UTF-8 bytes |
|---|---:|
| Original selection, 20,286 local assets | 9,786,552 |
| Candidate discovery proposal, excluding extra helper rows | 15,579,133 |
| Minimal map with attached separation and that branch selection | **28,629,192** |
| Generic capture finite-JSON cap | **16,777,216** |

The minimal map already exceeds `capture_dependency_closure`'s cap before ordinary baseline, other-branch and report fields. The actual map contains the complete supervised separation under `analysis.sources` plus the complete selected object and duplicated local-assets list under `processing.automatic_branches`. Tiny-fixture completion cannot prove real-size compatibility. A causal real-sized metadata regression is warranted; compact source-bound references need to retain every original identity and final proof. Do not silently widen the cap or omit the provenance/geometry record.

A separate final-order regression exists: the core's last `verify_execution()` runs after its source, saved request/planning and published-output checks. The new context calls a genuine selected-verifier observation through `verify_retained()`. A reached wrapper that first completes that selected proof and then changes the core output, planning or request can leave the earlier outer proof stale; those core artifacts are outside automatic-analysis closures. The context's internal selected-before-map ordering is sound. Earn a causal late-observer regression before moving that final context observation ahead of the core's pure source/saved/plan/output checks. This is a contract integrity issue, distinct from the authentic execution-time limitation above.
