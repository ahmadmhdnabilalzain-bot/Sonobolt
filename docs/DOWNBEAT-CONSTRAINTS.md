# Downbeat movement constraint: offline B03 experiment

Date: 2026-09-16. Status: **implemented as a separate diagnostic, evaluated, and not promoted**. Existing model adapters, rhythm outputs and defaults are unchanged.

## Question and result

Can limiting a raw downbeat peak's movement to an estimated beat improve the unusually dense downbeat assignments observed in the Beat This! small0 pilot?

The retained logits make this test possible **without new inference**. The fixed 70 ms ceiling slightly lowered average GuitarSet downbeat F1 and left all final GTZAN downbeat arrays unchanged. The experiment does not justify integrating this candidate as a better default. It remains useful for exposing how much timing displacement supports an assignment.

## Separately frozen candidate

`beat-this-minimal-snap-at-most-70ms-v1` performs these operations:

1. Reproduce the installed Beat This! 1.1.0 minimal peak extractor: centered seven-frame maximum, exact equality to the maximum, and logit strictly greater than zero. At 50 frames/second the neighborhood reaches 60 ms each side.
2. Preserve its unusual running-centroid adjacent-peak deduplication. A flat positive three-frame plateau at frames `[0, 1, 2]` becomes `[0.5, 2]`, not `[1]`.
3. Find each raw downbeat's nearest estimated beat using the upstream floating-point seconds comparison. On equal computed distances the earlier target wins; mathematically tied frame positions are separately marked.
4. Emit the target only if the displacement is **at most 70 ms**. Keep all rejected raw peaks, proposed targets, signed offsets and reasons. If several accepted raw peaks choose the same target, emit that target once and retain every supporting index.
5. When there are no estimated beats, report the candidate alignment as unavailable. The named baseline branch retains raw downbeats, matching upstream behavior.

There is no second-nearest fallback, forced count of pulses, time-signature assumption or tempo correction. Unknown meter remains unknown. An unmatched raw peak is evidence of unresolved alignment, not proof that a musical downbeat is absent. Logits are uncalibrated model scores.

The 70 ms ceiling was frozen as one engineering hypothesis, using the existing event-matching tolerance as a transparent convention. It was not fitted, swept over alternatives or selected from GTZAN results. A movement cap and an accuracy tolerance answer different questions: a peak can move less than 70 ms and still land on the wrong musical event.

## Evidence and provenance

- **Development:** original eight GuitarSet recordings, both previously saved frontends, producing 16 replays. GuitarSet overlaps small0 training at dataset level; exact recording inclusion is unverified. These related clips share one lead sheet, and the supplied references are template metrical grids.
- **Exploratory reuse:** ten previously inspected GTZAN clips, using retained publisher-feature predictions only. This is not an untouched held-out test or a new audio/frontend benchmark. Underlying song/artist overlap remains unverified.
- All 26 replays used outputs from small0 checkpoint SHA-256 `6074be2c4d490c5f6101fcc374a1ec72ae93456e23bb6019783b849f5dc7d47b`.
- GuitarSet worker-captured logit hashes are checked. GTZAN workers had saved their raw archives without at-capture hashes; this experiment freezes their current hashes. Exact replay of each original event array establishes consistency, not historical capture authenticity.
- The frozen protocol binds the input manifests, previous result indices, reference files, original audio or feature identity, prediction JSON and raw archives. It also records the new helper/evaluator, existing metric script, reference parser and `mir_eval.util` source hashes, plus NumPy and `mir_eval` versions.
- Every original beat and downbeat event array must replay exactly before scoring. Reference annotations are used only for scoring. Event matching uses the existing 70 ms one-to-one reference matcher, with no initial-event trimming.

## Saved results

[Final frozen protocol](../benchmarks/downbeat-constraints/evaluation-d66cf04139db484988db79989b10fc7b/frozen-protocol.json) · [Final results and individual artifact links](../benchmarks/downbeat-constraints/evaluation-d66cf04139db484988db79989b10fc7b/results.json).

**26/26 replays completed with exact baseline event parity.** No model inference, source decoding, downloads or API calls were performed. Earlier saved verification runs used the same candidate; the final run adds archive-header validation and fuller metric/reference provenance.

| Dataset / frontend | Baseline downbeat macro F1 | Candidate macro F1 | Clips improve / worsen / same | Baseline → candidate emitted downbeats |
|---|---:|---:|---:|---:|
| GuitarSet native/soxr, 8 | 0.487569 | 0.484548 | 2 / 1 / 5 | 135 → 131 |
| GuitarSet FFmpeg, 8 | 0.504547 | 0.501910 | 2 / 1 / 5 | 132 → 128 |
| GTZAN publisher features, 10 | 0.724620 | 0.724620 | 0 / 0 / 10 | 163 → 163 |

The candidate rejected 17 native GuitarSet, 16 FFmpeg GuitarSet and 5 GTZAN raw peaks. Rejection counts exceed changes in emitted events because multiple raw peaks can support one target. All GTZAN removals were redundant support; another eligible peak preserved each target. GuitarSet's small precision gains were accompanied by lower recall, producing the small F1 losses. Beat event arrays remained unchanged throughout.

On the questioned `00_BN1-129-Eb_solo`, both frontends went from 22 to 20 emitted downbeats, with the same four reference matches: downbeat F1 rose from 0.235294 to 0.250000. The 25-beat half-tempo interpretation remained. This local improvement is insufficient to outweigh the broader pilot result.

## Contract, bounds and validation

[Pure helper](../src/djai/downbeat_constraints.py): `postprocess_downbeats(beat_logits, downbeat_logits, *, max_snap_seconds=0.07) -> dict`. It returns preserved beats, candidate and baseline downbeats, raw peak frame positions, every projection observation, accepted target support, accounting, configuration and a digest of input values/configuration. Source provenance belongs to the caller's artifact. The helper accepts unmasked, finite, one-dimensional heads with equal lengths and at most 60,001 frames at a fixed 50 fps, covering frame positions through 1,200 seconds. Absolute logits above one million are rejected as an implementation range bound. General explicit experimental caps may be 0–1 second; the saved evaluation tests only 0.07.

[Offline evaluator](../scripts/evaluate_downbeat_constraints.py) is further limited to 26 fixed predictions with at most 1,600 frames/head. It verifies ZIP member sizes and NPY header shapes/types/payload lengths **before allocating arrays**. It reads no model tensors and handles failures explicitly rather than silently dropping an item from coverage.

[Focused tests](../tests/test_downbeat_constraints.py): **35 passed in 1.36 seconds** using a fresh project-local temporary directory. Cases cover variable pulse counts, inclusive half-frame boundaries, distant/empty/missing evidence, duplicates, positive/zero thresholds, edge peaks, the centroid plateau behavior, half-tempo ambiguity, nearby false candidates, immutable inputs/digests, invalid values and caps, an independent scalar/full-distance oracle across 100 random short heads, dense plateau accounting, and malformed archives rejected before NumPy allocation. Independent read-only review identified the archive preallocation and parser-provenance gaps; both were fixed and verified. No full project suite was run for this isolated experiment.

## Interpretation and next evidence needed

This candidate measures a consistency condition between two estimates from the same model. It supplies no independent corroboration of meter or musical intent. Improving rhythm understanding still requires better evidence for pulse level, phase, variable timing and true downbeat activity. Any future candidate should first have a separately declared mechanism and development protocol, then be evaluated on an untouched recording-level split with explicit overlap checks. No claim about universal genres, Arabic rhythms or broad downbeat accuracy follows from this pilot.
