# Paired full-mix and clean-drums rhythm diagnostic

This development script compares the same installed small0 checkpoint on two
genuine, complete inputs. It does not change the launcher, renderer, rhythm
worker, grid predicate, source default or admission thresholds. It neither
renders audio nor activates automatic fallback.

Actual run38787814013 attempted all30 tracks.13 first refusals came from the
unchanged global observed-meter predicate. Every retained input/timeline join
matched, every reported downbeat lay exactly on a reported beat, and no native
event collisions occurred. That isolates a spacing-consistency issue; it does
not establish which reported events are musically correct. Cases01/08/12/27
cover irregular4, a long regular4region with other inconsistent regions,
competing2/4, and competing3/6. These are diagnostic observations, not time
signature labels or predetermined successful examples.

## Execution boundary

Run one authorized order per invocation **on Ubicloud** inside the existing
`scripts/run_guarded_check.py` process-tree guard:3072MiB,600seconds, minimum
launch1536MiB and available floor256MiB. The script also starts one shared
600second case clock before recovery, normalization and either inference;
each worker receives only the remaining allowance, capped at480seconds.
There is no renewed600second timer for the second input. Blocking setup and
cleanup are ultimately bounded by the outer supervisor. A supervisor kill
can prevent the final summary; original guard evidence then remains decisive.

Example from the repository root, after the existing fixed acquisition artifact
has independently passed its unchanged SHA/CRC admission:

```text
python -B scripts/run_guarded_check.py --minimum-launch-mib 1536 -- python -B development/playlist24-engine/compare_drums_rhythm.py --artifact-root <admitted-extracted-artifact> --expected-sources development/playlist24-engine/EXPECTED-SOURCES.json --work-root <private-case01-directory> --order 1
```

Repeat under a fresh per-case outer guard for08,12and27. The script refuses
provider/GitHub credentials, unsupported orders and output inside the original
artifact. No provider/API request, package installation, checkpoint download,
or additional service is called. A verified existing local checkpoint is
required. The workflow must preserve exact source pins and enforce its ordinary
source-inventory, stream-hash and process-cleanup checks.

## Identities and comparison

The existing `restore_saved_stems` verifies independent full-song original
size/SHA and all seven real native files, preserving the original private ledger.
The existing normalizer creates seven whole FLOAT stereo44100 files with no
crop, padding, gain, limiter or time warp. This happens once per case.

`source` and `drums` then use the same fixed supervised
`djai.intro_rhythm_worker`, backend`beat_this`. Each raw report retains its true
input hash. Its published source identity, complete native timeline, model
checkpoint and cleanup are checked. A separated-drums report is **never**
relabeled as having analyzed the original mix. Each projected observation keeps:

- original MP3 identity;
- normalized full-mix identity;
- actual rhythm input role and file identity;
- common frame/rate/channel geometry and raw report byte identity;
- same verified checkpoint identity;
- unchanged `grid_from_rhythm` outcome and one of its seven closed refusal codes;
- spacing counts, tied modes, residuals and observed EOF gaps.

An accepted diagnostic grid remains bound to its actual input. It is saved as
`GRID-source.json` or `GRID-drums.json` for inspection and is never applied to a
renderer job. Equal complete file geometry is checked; waveform alignment and
musical accuracy remain unestablished. Both native and common input identities
are rehashed after the comparison.

## Retention, failures and interpretation

Raw role-specific rhythm JSON and normalization/recovery/observation JSON remain
in the private case directory. Summaries contain numerical facts and hashes;
they omit media URLs, titles, source paths and exception text. Private raw ledger
and worker metadata retain their existing private-artifact restrictions.

Finally, the existing explicit `cleanup_owned_intermediates` removes only its
allowlisted replayable buffers. In this diagnostic that normally means seven
common WAVs. Native MP3 copies, original artifact, ledger and JSON remain. A
create-only cleanup plan records exact removed identities. Cleanup errors or an
exhausted shared timer refuse the case; the scratch admission remains3GiB.

Exit zero means **both bounded diagnostic observations were completed**, even
when one or both grids refused. It is not an application pass. Full-mix/drum
agreement is not independent human hearing, and better meter consistency alone
cannot prove accurate downbeats, cues, stem purity or musical quality. A source
proposal, passing controls and a completed comparison each remain separate from
customer-ready rendering and professional acceptance.
