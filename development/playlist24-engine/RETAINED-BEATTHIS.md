# Retained Beat This! two-clock candidate

This development wrapper connects two independently retained whole-track Beat
This! estimates to the existing renderer. It does not run a model, download a
checkpoint, choose a decoder, or certify a musical phase. Historical analyses
can come from failed rendering workflows: their original *analysis* guard must
have completed successfully, and the failed workflow conclusion remains visible.

## Entry point

`render_retained_beatthis(artifact_root, expected_sources, evidence_root,
evidence_authority, work_root, *, order)`

The CLI has the corresponding five path arguments and `--order`. There is no
song-specific routing. An explicitly committed authority case supplies both
stages; absence or refusal does not select a different clock or invoke inference.
The current renderer receives `reference_engineering`, `terminal_endpoint` and
`local_observed` explicitly. Its earliest sustained vocal guard, donor choice,
3% geometry, whole-original/vocal EOF, physical reference, one uniform gain and
saved WAV/MP3 -3 dB true-peak checks remain unchanged.

## Authority and transport

The authority must equal its `git show HEAD:<repository-relative-path>` bytes.
Its schema is `retained_beatthis_render_authority_v1`, status
`independently_reviewed_retained_analysis`, with false `musical_acceptance` and
`professional_audio_review_passed`. `cases[str(order)]` contains `original`
(bytes and SHA-256) and exactly `stages.intro` and `stages.outro`.

Each stage contains `profile` (`small0` or `final0`), `source_role: source`, an
`origin`, and six file pins. Origin fields are run_id, head_sha, run_attempt,
run_status (completed), run_conclusion (success or failure), artifact_id,
artifact_name, artifact_bytes, artifact_sha256 and evidence_prefix. The six pins
are rhythm, normalization, launch, guard, stdout and stderr; each has member,
bytes and sha256. Member names are archive-relative, not prior machine paths.

The fixed-artifact admission owned by the workflow writes
`evidence_root/<prefix>/ADMISSION.json` and extracts metadata under
`evidence_root/<prefix>/extracted/<member>`. Admission schema is
`playlist24-retained-beatthis-metadata-admission-v1`; its run/head/attempt,
artifact identity and authority_identity must match the committed stage. Its
all_members_CRC_verified, all_paths_verified and metadata_only flags must be
true. The wrapper validates containment, rejects symlink paths and rechecks all
admitted file bytes after rendering. Original absolute machine paths in JSON
are never followed.

Each original analysis guard must contain the original launch command/order,
original input identity, exact profile routing and original 600 s / 3072 MiB
resource policy, complete zero exit, unchanged inventory and matching stdout/
stderr hashes. Its canonical inventory and worker implementation hashes are
compared with the *historical origin head's* src/djai Python blobs using Git
archive. This is historical source binding, not qualification of the current
renderer. The workflow must fetch the original heads. Current editing modules
are separately recorded and checked unchanged before/after.

## Native audio and profile identity

Only unchanged launch.restore_saved_stems and normalize.normalize restore the
full original and six provider stems. Both prior normalization reports must
match every fresh role's input identity, native frame geometry, common geometry
and full output identity. All seven files are then streamed as finite FLOAT32
stereo at 44100 Hz, through EOF, and their complete little-endian PCM hashes
must equal the original common geometries. No crop, pad, shift or gain occurs
in this adapter. The original source must also match the 30-file expected-input
manifest and committed case.

Raw worker source identity, native timeline, Beat This! 1.1.0 method, observed
checkpoint bytes/SHA, worker cleanup and launch publication pins are checked.
Historical small0 legitimately omits the later explicit profile fields; its
original method, checkpoint and launch guard establish the profile. Final0's
actual explicit profile and manifest identities are required. Neither path
loads or claims a currently installed model. Checkpoint digests identify
observed historical bytes, not an independent publisher checksum.

All retained raw beat and downbeat events are used without composition,
projection, snapping or new thresholding. The existing local grid builder
recomputes each clock with its unchanged unique-meter/regular-run policy.
Consequently no equivalence to an earlier global GRID or old returned cue is
claimed. The current renderer determines the cue and can refuse an earlier
unsupported sustained vocal. Intro cue/donor use the intro clock; tail evidence,
selection, physical assembly and reference use the explicit whole outro clock.
Both remain estimates, not verified metrical or listening judgments.

## Results and failure behavior

RHYTHM.json and OUTRO-RHYTHM.json carry separate original provenance and derived
local grids. PRIVATE-RETAINED-BEATTHIS-JOB.json is private scratch and must not be
uploaded. RETAINED-BEATTHIS-BINDING.json records the seven complete files/PCM,
original authorities, report/job identities and current editing code.

RETAINED-BEATTHIS-RESULT.json reports either
`rendered_retained_beatthis_engineering_candidate` or
`retained_beatthis_render_refused`. A success requires exact renderer result,
GRID/OUTRO-GRID, input/export identity joins, accepted engineering reference and
finite saved true peaks <= -3 dB. It still explicitly denies musical/professional
acceptance. No old failure is reclassified as a pass.

One shared 600-second case clock and 3 GiB free-scratch admission apply; the
original process-tree guard remains the hard external resource boundary.
Finally cleanup uses only the existing batch allowlist. Cleanup or deadline
failure overrides success. Failure reports copy only phase and exception type,
plus the renderer's closed source-location/reason projection when available;
projection failure falls back to fixed null fields. Exception messages, locals,
credentials and private input paths are not copied. Metadata outputs must be
allowlisted, rather than uploading the private job or the whole case directory.

## Verification boundary

This source proposal has only stdlib AST/JSON, byte-identity and whitespace
checks locally. Independent controls, exact assembled source review and a fresh
guarded Ubicloud render are required before any connected runtime claim. No
canonical source, existing renderer/normalizer/worker, default policy, provider
request or model installation is changed by this wrapper.
