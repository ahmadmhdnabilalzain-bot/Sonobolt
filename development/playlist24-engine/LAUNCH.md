# Saved acquisition recovery and normalized analysis launch

This helper prepares one already acquired playlist song for the existing render
interface. It does not call a provider, upload, download, submit a separation,
purchase credits, install a model, render music or modify a source workflow.
All target execution belongs on Ubicloud under the existing process-tree guard.

## Artifact layout and authorization

The acquisition workflow preserves its complete `playlist24-acquisition/`
directory plus the intake private local-input manifest. Within the acquisition
tree are `provider/01/` through `provider/30/` with original INTENT, ACCEPTED,
POLL, account, charge and DONE records; and `stems/01/` through `stems/30/`
with seven genuine MP3s and `PRIVATE-LOCAL-STEMS.json`.

Original intake MP3s are not included in that artifact. A selected stem set
contains the provider-returned original, previously verified byte-identical to
its authorized intake original. Recovery therefore records that verified copy
as its original reference. It does not assert the old runner's intake path is
still accessible.

The caller must download/extract the exact authorized private artifact with a
trusted GitHub mechanism and bind its run/asset identity outside this helper.
The helper accepts an extracted directory, not a URL or archive. Supply the
selected order's original SHA-256 and byte count independently from the trusted
frozen playlist/intake receipt; do not infer that authority from the same
unverified private artifact being restored.

```
python development/playlist24-engine/launch.py \
  --artifact-root EXTRACTED_PRIVATE_ARTIFACT \
  --work-root NEW_PRIVATE_RECOVERY_DIRECTORY \
  --order ORDER --source-sha256 APPROVED_ORIGINAL_SHA256 \
  --source-bytes APPROVED_ORIGINAL_BYTE_COUNT
```

`--restore-only` performs file identity recovery without normalization or model
execution. The complete command otherwise requires an already installed,
manifest-verified Beat This! small0 checkpoint. Model setup is a separate,
explicit workflow step; missing weights refuse without downloading anything.

## Safe relocation

`restore_saved_stems(...)` locates exactly one structural
`playlist24-acquisition/stems/ORDER/PRIVATE-LOCAL-STEMS.json` beneath the
extracted root. It never opens an old absolute path from that JSON. It uses
only fixed role filenames beside the discovered manifest, rejects symlinks and
escapes, and verifies all seven complete byte counts and SHA-256 identities.
The selected DONE record must bind the same order, original identity and known
output extents/formats before recovery.

The destination is a new mode0700 directory with exclusively created mode0600
copies. Every copy is rehashed, and each source is checked before/after copying.
The original manifest and complete selected ledger are retained unchanged as
RAW private files. A new rebound manifest changes only local path references
and records the recovered original's provenance. No raw ledger or source
manifest is overwritten, and no stale path is followed.

**This recovery root is for analysis, not provider submission or resume.** The
RAW selected ledger is an evidence copy, not permission to launch a provider
against a fresh empty work root. The complete original acquisition ledger must
remain preserved for any separate provider continuation.

## Analysis boundary

`launch_analysis(...)` refuses if GITHUB_TOKEN, GH_TOKEN or MVSEP_API_KEY is
injected into its environment. It calls the sibling reviewed normalization
adapter to create seven genuine common44100Hz FLOAT files and demand equal
decoded frame geometry. It uses the exact normalized source WAV identity—not
the original MP3 identity—for `djai.jobs.run_worker` with the existing allowlisted
`djai.intro_rhythm_worker`, `result_name=intro-rhythm.json` and Beat This! backend.

The worker receives at most480s from the remaining600s total allowance, with
the original3072MiB memory budget and existing cleanup checks. Its complete
source-bound result and actual decoded source timeline must match the normalized
source's full frame count,44100Hz and stereo geometry. Worker cleanup, checkpoint
manifest stability and all five render-input identities are verified before
publishing the analyzed job. No new worker allowlist or supervisor is added.

`PRIVATE-ANALYZED-RENDER-JOB.json` supplies the existing five normalized input
path/hash rows plus the saved rhythm JSON's current local path and SHA-256.
The caller can pass this job to the generic render adapter. Beat/downbeat
positions remain model estimates; cue, donor, intro/outro and listening have
not been accepted by this launch helper.

## Reports and verification limits

`RECOVERY-RESULT.json` and `ANALYSIS-LAUNCH-RESULT.json` expose only ordinal,
typed status, sizes, hashes, geometry, counts and supervision facts. No old or
new local path, original filename, provider URL, private handle or credential
appears. All MP3s, common WAVs, RAW files, worker publications and PRIVATE job
manifests remain private working data and outside compact report artifacts.

Tests can exercise `restore_saved_stems`, `preserved_copy`, `read` and
`launch_analysis` through synthetic local-file and injected normalization/model/
worker seams, on Ubicloud only. Source preparation performs AST and metadata
checks without importing targets or touching media.
