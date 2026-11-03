# Explicit final0 saved-stem render profile

This development-only option propagates the previously reviewed installed
final0 profile through the existing analysis worker and serial render batch.
The default remains small0. No canonical source, renderer, source/clock model,
grid predicate,90%meter admission, transition kernel, mastering rule, guard
allowance, cleanup policy or provider operation changes.

## Public entry points

```python
launch_analysis(manifest_path, root, *, timeout_seconds=600,
                checkpoint_profile='small0')
run(artifact_root, expected_path, root, maximum, *, tail_policy='legacy',
    orders=None, checkpoint_profile='small0')
```

Both CLIs accept `--checkpoint-profile small0|final0`. The option is generic;
no track order, new timing or special successful case is built into source.
Explicit final0 reaches the existing `djai.intro_rhythm_worker` through
`{'backend':'beat_this','checkpoint_profile':'final0'}`. Default small0 retains
the no-argument installed-model calls, backend-only worker parameter dictionary,
default CLI call seams and existing report/job fields. No download occurs here.

## Analysis evidence

Before normalization/inference, final0 selects the existing verified model with
`installed_model(profile='final0')` and captures checkpoint and manifest file
identities. The installed model's declared profile, bytes/SHA and actual manifest
contents must agree. This reuses the canonical final0 acquisition/profile
checks; an API label alone is insufficient.

The returned worker report and actual saved report must agree on model,
checkpoint profile, checkpoint and manifest identities, rhythm analysis and
complete native timeline. The rhythm method must explicitly identify final0;
its actual checkpoint bytes/SHA, source input SHA and estimated status must
agree with the selected model and normalized complete source. Existing worker
cleanup, full input rehashes, native clock and total-time checks remain required.
The same final0 profile is selected again after the worker, with checkpoint,
manifest bytes and manifest contents rechecked.

The hashed analyzed job gains `rhythm_profile_provenance` containing:

- `checkpoint_profile`, `checkpoint_identity` and `checkpoint_manifest_identity`;
- actual `rhythm_publication_identity` and normalized `source_identity`.

The analysis receipt records that same provenance and
`checkpoint_profile_verified=True`. These additions occur only on final0.

## Batch publication evidence

`verified_final0_analysis(case)` independently joins the actual analyzed job,
analysis receipt and saved raw rhythm report to a freshly verified installed
final0 model. It requires their recorded identities, actual input source SHA,
complete native frame clock, model manifest, explicit rhythm method/profile,
checkpoint bytes/SHA and cleanup evidence to agree. The raw report must be an
owned regular file under the case's rhythm directory and at most2MiB.

The batch captures this provenance before rendering and checks it again after
rendering. The renderer's existing `RESULT.inputs.source` must match that same
source identity before any candidate publication. The unchanged renderer reads
the already hashed analyzed job; the launcher does not substitute an analysis
label into an unrelated result. Existing reference, native/body preservation,
uniform gain, truepeak, export identities and hardlink publication gates remain.

Final0 CASE receipts retain actual verified provenance. The batch receipt
records the requested final0 profile and whether every saved candidate has
verified profile evidence; with zero saved candidates that field is false.
Failed cases remain failed and retain their original phase/type reporting.

New fixed refusals are `unsupported_explicit_checkpoint_profile`,
`requested_checkpoint_profile_not_proven`, and
`rendered_source_does_not_bind_requested_checkpoint_profile`. Existing source,
timeline, cleanup, allowance and changed-checkpoint refusals remain active.

## Scope and qualification

This option enables a bounded comparison using the actual larger checkpoint;
it does not guarantee improved downbeats or a render for any given song. A
failed grid or ending gate remains a refusal. There is no silent small0 retry,
threshold reduction, new resource allowance, inferred anchor or cropped tail.
Source preparation used AST/metadata checks only. Independent controls and
fresh guarded Ubicloud renders are required; musical and professional
acceptance remain false.
