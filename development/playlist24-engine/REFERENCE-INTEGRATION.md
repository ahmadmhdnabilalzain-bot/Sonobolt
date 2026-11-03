# Explicit reference engineering pilot

This source preparation adds one opt-in review route to the existing saved-stem
renderer. It has not been run on audio or qualified for musical acceptance.
The original frozen renderer, normalizer, launcher and reference module remain
unchanged in their separate preparation folders.

## Invocation and admission

The API is `render_saved(job, root, *, review_policy='legacy')`. The CLI adds
`--review-policy legacy|reference_engineering`, with `legacy` as its default.
The input job cannot implicitly select a policy. An unknown explicit policy
refuses before creating the work directory or processing media.

`SOURCE.json` retains the ten existing source pins and additionally binds the
frozen `development/playlist24-engine/reference_handoff.py`. Both entry and
completion source checks include this file. The assembled repository must supply
that exact reference source; this proposal does not replace or modify it.

## Reference route before mastering

After the existing outro producer returns its source-clock FLOAT32 output, the
experimental route calls `load_reference(repo).review_outro` with the unchanged
decoded source and saved vocal component, the actual selected eight-bar bed,
actual produced output and declared transition effect. It supplies the same
entry, preceding observed bar, last thirteen observed downbeats, bed bar offsets
and ending fade length as the producer. No source samples, gains, cue selection,
intro construction, effect levels or outro construction change in this proposal.

The reviewer therefore inspects the actual source-clock outro before any master,
and before the complete joined file is written. A dictionary verdict is saved
as `REFERENCE-HANDOFF.json` with the incoming grid's estimate status, source SHA,
observed beats per bar, meter authority and qualification status. A malformed,
failed or unsupported verdict cannot start mastering or publish an export.

Admission requires all of the following together: `accepted` exactly true;
status `passed_reference_engineering_contract`; policy
`source_bound_observed_grid_handoff_v1_candidate`; integer policy version 1;
and both musical acceptance and professional qualification exactly false.
There is no alternative acceptance branch. In particular, a successful legacy
meter status cannot rescue a rejected reference result.

## Retained measurements and export checks

The default legacy route still requires both saved intro/outro M/S statuses to
be `passed_engineering_policy`, with its existing failure reason and timing.
On the explicit experimental route these same meter calls still run and their
raw statuses and measurements remain in `RESULT.json` under `handoffs`. The
result's `handoff_measurement_role` marks them advisory; they are not rewritten
to passes. A failed old absolute M/S delta does not substitute for reference
construction acceptance, and the reference verdict does not claim that such a
delta is perceptually good.

Both routes retain the single whole-file uniform gain, no compression, exact
unmodified source-body comparison under that gain, unchanged input/source
identities, and finite WAV/MP3 true peaks at or below -3 dB. `RESULT.json` records
the explicit policy, reference verdict and unchanged false musical/professional
acceptance fields. The separate reference JSON describes its pre-master domain;
its own `legacy_M_S` placeholder truthfully reports that it did not call a meter.
The subsequent saved-file measurements are authoritative in `handoffs`.

The reference review is a physical construction contract with a project RMS
floor. It does not establish correctness of beat/downbeat estimates, vocal cues,
stem purity, melody compatibility or professional listening quality. The intro
still uses the existing construction, and its M/S observations are advisory on
the experimental route. No new perceptual acceptance claim is introduced.

## Verification boundary

Only source copying, AST parsing, scoped whitespace checks, JSON metadata and
hashing are permitted during local preparation. Independent controls and the
one-song pilot must run on Ubicloud before any thirty-song attempt. Existing
eighteen controls must remain unchanged; three additional policy controls are
prepared independently. No local target import, test, model, DSP, network,
provider call or recording upload is part of this source preparation.
