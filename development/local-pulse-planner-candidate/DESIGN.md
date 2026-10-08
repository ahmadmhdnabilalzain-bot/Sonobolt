# Local transition pulse validation — RED-only packet

Status: original planner copied without changes; no implementation or test execution in this packet yet.

## Concrete problem and bounded intended change

The current `plan_mix` computes the common rendering tempo and then rejects every recording containing any interval more than 80 ms from its median period at that tempo. This rejects stable transition regions because of unrelated timing elsewhere in the recording. The retained authentic metadata audit motivates this test, but its source IDs, pulse values and chosen windows are not built into the candidate or tests.

The proposed minimum repair is limited to the current planner. Keep full reports and original pulse arrays unchanged. Keep the first original pulse as every source cue; no search for a later ingress is added. For each actual transition candidate, check all four original outgoing intervals in `beats[k-4:k+1]` and all four incoming intervals in `beats[0:5]` against that source's unchanged full-array median period after its existing tempo transform. Each deviation must still be at most 0.08 seconds. Also retain the existing five paired pulse residual checks after integer frame placement, each at most 0.08 seconds. Matching irregular patterns must not cancel the separate local interval requirements.

Only used transition windows are subject to this regularity condition: the first deck's opening solo is not an incoming overlap, and the final deck's ending solo is not an outgoing overlap. Every middle deck retains both its incoming and outgoing checks and the existing minimum dry-content constraint. The candidate must skip unsafe exits within the existing bounded search; it must not repair, remove, reindex or synthesize any beats.

Preserve the common-tempo intersection, 0.8–1.25 transforms, 30–400 BPM technical range, existing source capacity/minimum content, beam width and candidate count, all-source inclusion, upload-order constraints, exact target frames, at-most-two decks, unresolved instruction rejection, and chorus/section unsupported status. The full original report semantic SHA and original exit pulse index remain planning evidence. A later implementation should describe the narrower transition-local policy honestly; these tests do not require invented coverage for unused regions.

## Connected test boundary

The cloud test constructs two distinct 24-second, 8 kHz mono FLOAT WAVs (three only for the all-source geometry control), then calls genuine `prepare_mix_request`. It uses those real file hashes and actual headers in minimal schema-valid reports. Only the estimated rhythm arrays are invented; optional voice, lyric, note and stem evidence remains absent/unknown.

The connected path is genuine report validation → separately loaded package-qualified candidate `plan_mix` → production `select_techniques` → production `render_scheduled_plan` → `verify_performance_execution`. No planner, selector, decoder, renderer, source hash or publication validator is replaced. The actual renderer prepares/resamples decks, executes controls, measures headroom, writes exact 529,200 stereo frames and rechecks sources. Saved prepared request and report bytes, full in-memory reports, original pulse indices, transformed pulse residuals and final output identity are checked independently. This is a library pipeline test; it does not claim supervised CLI/process, model inference, actual music, beat accuracy or expert DJ quality.

All media/numerical work exists only inside tests for root's guarded cloud execution. Preparing this packet performs no project imports, tests, audio reads or audio generation locally.

## Eleven causal cases

Expected feature failures against the exact current planner: **3**.

1. An out-of-overlap anomaly on the outgoing recording still permits a real rendered transition.
2. The same independent anomaly on the incoming recording still permits the real rendered transition.
3. An unstable near-fair exit is skipped for a nearby stable original exit, with unchanged full report and original index provenance.

Expected compatibility/rejection controls: **8**.

- Regular real-media pipeline completes with unknown optional evidence retained.
- Existing single-source alternating interval jitter remains unsupported.
- Both sources share an irregular pattern with zero matching pulse residual, yet remain unsupported because local intervals are unstable.
- Individually stable incoming intervals accumulate more than 80 ms pair displacement and remain unsupported; no later ingress is selected.
- Changed rhythm after planning is rejected by the real selector's full-report identity check.
- Changed source bytes after selection are rejected by the real renderer, leaving no published mix.
- Three genuine prepared sources retain all-source inclusion, exact target duration and no three-deck overlap.
- Chorus instructions remain unsupported.

These counts are static expectations, not collected or executed results. Positive tests require real output and preserved unknowns; rejection tests begin from valid original inputs or assert their independent mismatch conditions. A fixture error is not an earned feature failure.

## Frozen source and execution

`set_planner.py` is byte-identical to current production. `SOURCE-PINS.json` binds all 113 current `src/djai/*.py` files, checked by the fixture before and after the module session. `RED-FREEZE.json` additionally binds packet files, the current production source tree, existing planner/render/selector regression sources, the actual metadata-only diagnostic and the unchanged guard script. The guard's own unchanged-source result does not replace separate packet pre/post hashing.

Root alone runs this under the existing sampled 600-second / 3072 MiB guard and 256 MiB available-memory floor:

```text
.venv/bin/python -B scripts/run_guarded_check.py --minimum-launch-mib 256 -- .venv/bin/python -B -m pytest -q .runtime/staged-local-pulse-planner/test_local_pulse_planner.py --junitxml=.runtime/cloud-reports/local-pulse-planner-red-tests.xml
```

The outer guard samples process-tree resource use and checks source bytes; it is not kernel containment. No caps, model options, production source, acquired annotations or original recordings are changed. Actual RED and independent review are required before the smallest candidate-only implementation.
