# Retained demixed diagnostic to engineering render candidate

This is an opt-in development adapter. It consumes a separately reviewed actual
Demixed Beat Transformer diagnostic. It does not run either model, download a
checkpoint, request separation, replace a renderer default, or establish musical
acceptance. The current private retry has not been assumed successful by this
source proposal. There is deliberately no supplied evidence authority authorizing
any current case.

## Public entry point

```python
render_retained(artifact_root, expected_sources, diagnostic_root,
                diagnostic_admission, evidence_authority, work_root,
                *, order, grid_policy='local_observed',
                tail_policy='terminal_endpoint')
```

The CLI has the same six required path arguments, `--order`, optional
`--grid-policy local_observed`, and an explicit existing `--tail-policy`.
`order` is generic integer 1 through 30. The authority determines the initially
reviewed subset. There is no per-song/order algorithm, alternate cue, retry,
late-entry search, decoder fallback, or model fallback. A refusal ends the attempt.

Only `local_observed` is admitted in this adapter. The unchanged global route has
no earlier-sustained-voice guard; a returned global cue cannot authorize this
connection. The selected retained local cue must have returned successfully,
and must reproduce with the exact current unchanged local grid and cue methods.
Neither a returned cue nor the local guard certifies word onset or musical phase.

## Two independent inputs, two authorities

`artifact_root` is the existing admitted private native-source/seven-role saved
stem artifact, restored by unchanged `launch.restore_saved_stems`.
`expected_sources` is the existing complete ordered 30-original pin manifest.

`diagnostic_root` is the extracted evidence-only artifact from the successful
diagnostic run, admitted by a separate fixed-artifact workflow step. It is not a
directory of new user-supplied predictions. The independently reviewed evidence
authority must be a tracked JSON file in the current checkout; its bytes must
exactly equal `git show HEAD:<relative_path>`. Merely writing a locally consistent
JSON authority is insufficient. This committed source check is an authority
boundary, not independent verification that its human-authored facts are true.
The root integrator and independent actual reviewer must establish those facts
before publication and activation.

The authority has this schema (placeholders describe types, not usable values):

```json
{
  "schema": "playlist24-retained-demixed-render-evidence-v1",
  "status": "independently_reviewed_actual_diagnostic",
  "musical_acceptance": false,
  "professional_audio_review_passed": false,
  "actual": {
    "run_id": 1, "run_attempt": 1,
    "head_sha": "<exact 40 lowercase hex>",
    "run_status": "completed", "run_conclusion": "success",
    "artifact_id": 1, "artifact_name": "<exact name>",
    "artifact_bytes": 1, "artifact_sha256": "<exact 64 lowercase hex>"
  },
  "cases": {
    "<generic decimal order>": {
      "directory": "<safe relative case directory>",
      "authorized_grid_policy": "local_observed",
      "files": {
        "<every consumed artifact-relative filename>": {
          "bytes": 1, "sha256": "<exact SHA256>"
        }
      },
      "guard": {
        "result": "<artifact-relative original guard result.json>",
        "stdout": "<artifact-relative stdout.txt>",
        "stderr": "<artifact-relative stderr.txt>"
      }
    }
  }
}
```

Required case files are `DEMIXED-RESULT.json`, `INPUTS.json`, `FEATURES.json`,
`POSTERIOR.json`, `PEAK-HYPOTHESIS.json`, `CUE-COMPARISON.json`,
`RAW-LOGITS.npy`, `PROBABILITIES.npy`, `DEMIXED-local_observed-CUE.json`,
and `analysis/common/NORMALIZATION-RESULT.json`, plus the three original guard
files. File paths in this authority are safe relative names, and are resolved
inside the admitted extracted root. Old absolute paths in diagnostics are never
used to find inputs. Source guard paths are only projected by their exact
`/src/djai/` suffix to compare the full current canonical source inventory.

`diagnostic_admission` must be produced by the separately reviewed fixed-artifact
admitter, after size/SHA, all ZIP member CRC, symlink/path and metadata-only
extraction checks. The adapter requires:

```json
{
  "schema": "playlist24-fixed-demixed-artifact-v1",
  "run": 1, "head": "<same head_sha>", "attempt": 1,
  "artifact_id": 1, "artifact_name": "<same artifact_name>",
  "archive_bytes": 1, "archive_sha256": "<same artifact_sha256>",
  "authority_identity": {"bytes": 1, "sha256": "<same committed authority>"},
  "all_members_CRC_verified": true,
  "all_paths_verified": true,
  "extracted_evidence_only_no_audio_or_model": true
}
```

This adapter does not contact GitHub to confirm run status or download an artifact.
That step belongs to the fixed-artifact admission workflow and independent actual
review. Matching this receipt alone is not a substitute for performing its checks.

## What the connection checks

1. The original actual guard must be complete/exit0, with unchanged canonical
   source inventory, exact 600-second/3072-MiB/256-MiB-floor/1536-MiB-launch
   limits, matching command/order and stdout/stderr bytes. Measured elapsed/RSS
   and sampled headroom must satisfy those limits. Original source inventory must
   equal the current complete canonical tree; no historical-count substitution.
2. The completed diagnostic binds its checkpoint, posterior, cue comparison and
   source/native clock. The checkpoint is the previously actually received
   37,235,863-byte fold0, Git blob `51a63b49cddfd4b295982cb6d6c80454754725a0`,
   observed SHA256 `1940a5034bb2bb7860c1a3219d359906913be88c915f6135a5ce8382c239d738`.
   That SHA256 is an observed readback digest, not a publisher-issued digest.
3. The original diagnostic's five dependency versions and reused L/N/D/R/B source
   identities must equal this runtime. Its vendor code must equal unchanged D's
   verified official code. This intentionally refuses unreviewed environment or
   implementation drift rather than relabeling a different result.
4. Restore and whole-file normalize all seven saved inputs using unchanged L/N.
   Require each native/common geometry record, saved file identity and full-stream
   finite stereo FLOAT32 PCM hash to equal the original diagnostic, including the
   full EOF. There is no new crop, pad, gain, time warp or offset correction.
5. Retained NPY files are bounded, finite native-shape float32 arrays, opened with
   `allow_pickle=False`. Verify raw logit bytes, reproduce the recorded CPU
   float32 sigmoid exactly, then reproduce D's unchanged 0.5-threshold independent
   local peaks and explicit two-feature-frame association ledger. No meter or
   event regularity is imposed. Publisher activation time remains `k*1024` native
   samples; physical STFT center `k*1024-2048` remains a different documented clock.
6. Reproduce the selected local GRID and cue exactly. A diagnostic refusal,
   earlier-voice finding, ambiguous local meter, failed donor/ending geometry or
   any renderer failure cannot become another policy or default-model attempt.
7. Write an honestly labeled external `RHYTHM.json`, with model family
   `demixed_beat_transformer` and `BeatThis_supervision_claimed=false`. Extend the
   normalizer's exact five-role render job with this mandatory rhythm path/SHA.
   R's conditional internal BeatThis branch is consequently never selected.
8. Call unchanged R once with reference engineering review, explicit existing
   tail policy and local grid. No new renderer rule is introduced. Preserve its
   eight-bar donor construction, full vocal/source EOF, reference check before
   mastering, exact uniform-gain body copy, one mastering call and WAV/MP3 -3 dB
   true-peak checks. This connection does not make those gates perceptual review.
9. Recheck all evidence, authorities, seven input bytes, module bytes, private job
   and rhythm identities after R. Bind actual saved GRID/CUE/RESULT/WAV/MP3.

All seven roles inform the original diagnostic, but the unchanged intro renderer
still uses drums and `other` for its bed. It does not silently add the diagnostic's
`other+guitar` model stream to the audio mix.

## Outputs and failure boundary

`DEMIXED-RENDER-BINDING.json` is written before R, with original actual identities,
all seven file/PCM joins, source/runtime provenance, external rhythm/job bindings
and explicit policies. The private job contains local file paths and must not be
included in public or compact artifact uploads.

`RETAINED-DEMIXED-RESULT.json` returns either
`rendered_retained_demixed_engineering_candidate` or
`retained_demixed_render_refused`. Its successful identity sidecar binds the
unchanged R result and verified audio. Musical/professional flags remain false.
Failures expose only a fixed phase and exception class, never exception text,
arguments, keys or arbitrary private paths. A pre-admission failure can occur
before a fresh work directory exists; the CLI still emits a sanitized refusal.

Existing B cleanup removes only the existing allowlisted replayable normalized/
decoded/master buffers. Original artifacts, reports, retained raw arrays and
verified exports are preserved. If R wrote audio before a later refusal, those
files are forensic candidates only. The workflow must export audio only after
the adapter returns exit0 **and** its successful result joins the exact export
identities. It must never infer acceptance from a file's mere presence.

## Remaining integration and verification

This source-only proposal does not ship a trusted case authority, fixed diagnostic
artifact admitter, workflow or default activation. Before any private render:

- Obtain and independently audit the actual retry's source/guard/model/input/
  posterior/local-cue results. If local cue evidence refuses, this adapter cannot
  activate that case. Do not select global solely because it returned.
- Root must add the genuinely reviewed committed authority, actual fixed-artifact
  admission and a bounded selected-case workflow. No model installation/inference
  is necessary for this adapter. Keep credentials out of each case environment.
- Independent controls should cover committed-authority mismatch, wrong actual
  artifact/guard or native identity, all seven role joins, raw/probability/clock
  tampering, refusal before any R call, one explicit R call on success, post-R
  evidence mutations, verified export identity/peak refusal, safe failure and
  cleanup. Run those controls only in cloud; this preparation performs AST and
  byte/metadata validation only.
- A single guarded case has the original total 600-second/3072-MiB budget,
  including restore/normalize/readback/R/cleanup; the outer original guard remains
  mandatory and authoritative for process RSS and hard deadline. The in-process
  clock checks do not preempt a blocking native renderer operation.
- Root must combine sibling source-qualification repairs onto the eventual exact
  product head, then run fresh required CI and legitimate integration qualification.
  A source review or this experimental engineering candidate is not merge
  clearance or evidence that all 30 songs sound professionally correct.
