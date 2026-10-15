# Serial render scratch cleanup repair

The original batch wrapper removed seven normalized common WAVs, the unmastered
joined WAV and two mastered files after each case. The generic renderer also
writes five complete FLOAT WAVs directly in its work directory. Those files were
omitted, so serial processing accumulated five decoded copies of every attempted
song. This proposal corrects scratch cleanup, disk accounting and duplicate
physical storage during candidate publication.

## Audited file-producing boundaries

- `normalize.normalize`: `analysis/common/{source,vocals,bass,drums,guitar,piano,other}.wav`.
- Generic `render_saved` and `decode`: `render/{source,drums,bass,other,vocals}-decoded.wav`.
- Generic `render_saved`: `render/unmastered.wav`.
- `quality.master_peak_copy`: final `render/master/mastered.wav` and
  `render/master/mastered.mp3`. Its `.peak-copy-*` scratch is managed by an
  existing `TemporaryDirectory` context and not searched or deleted here.
- `intro_rhythm_worker` and native timeline analysis call `load_audio` or
  `decoded_stream`, which use decoder pipes/in-memory arrays. They do not create
  additional saved FLOAT WAVs in the case. Rhythm JSON reports remain preserved.

The source inspection used the frozen normalizer and renderer plus canonical
`audio.py`, `quality.py`, `jobs.py` and `intro_rhythm_worker.py` at the existing
Git checkpoint. No decoding, model or target test was run locally.

## Bounded deletion contract

`REPLAYABLE_RELATIVE_PATHS` is an exact fifteen-file allowlist. Cleanup never
walks directories, expands a glob, recursively removes anything or follows a
stale manifest path. It validates every existing target as a regular file within
the resolved owned case before deleting any target. Symlink cases, symlink
leaves and escaping parent links refuse. Each file's boundary and content
identity are checked again immediately before unlinking.

Before the first unlink, a create-only `CLEANUP-PLAN.json` records every selected
relative path, byte count and SHA-256. Existing plan files are never overwritten;
an interrupted cleanup with residual files requires separate deliberate recovery.
When no target files remain, cleanup is idempotent and returns an empty list.
The per-case receipt retains identities of the files actually removed. The plan
records intent; it does not itself assert that all planned files were removed.

Native recovered MP3s, original acquisition artifacts, private ledgers, manifests,
all JSON reports, generated exports, verified candidates, failed unpublished
candidate staging and unrelated files remain outside the deletion allowlist.
In particular, `render/export` and `verified-candidates` are not cleanup targets.

## Candidate publication without duplicate audio blocks

The three verified candidate files are published through same-filesystem hard
links from `render/export` into the private pending directory. Every source must
be a regular nonsymlink file whose resolved path is exactly its expected owned
case export path. Its identity is captured before linking; both source and link
must still match that identity. There is no copying fallback. The existing
three-file verification and atomic pending-directory rename remain.

The case report records `publication_method` as
`same_filesystem_immutable_hardlinks` and all three `published_file_identities`.
Both existing export paths and candidate paths retain their complete bytes, while
the underlying audio blocks are shared. Code must treat both paths as immutable:
writing through either hard link would change the same file. This batch performs
no such writes and cleanup excludes both locations. Link failure leaves an
unpublished pending directory and does not count the candidate as verified.

## Disk observations

The existing admission floor remains exactly **3 GiB**. No disk threshold,
analysis, audio, render policy, gain or acceptance condition is relaxed.
Every completed case receipt gains `disk_space` fields:

- `minimum_free_bytes_required`: 3221225472.
- `free_bytes_before_case`: measured before disk admission or subprocess launch.
- `free_bytes_before_cleanup`: measured immediately before allowlisted cleanup.
- `free_bytes_after_cleanup`: measured immediately afterward.
- `removed_replayable_file_bytes`: sum of the removed file identity byte counts.

Free filesystem bytes are observations on a shared volume. Their difference need
not equal the summed file sizes because of concurrent activity, filesystem block
allocation and hard links. This code does not label such a difference as exact
physical space reclaimed. Disk refusal still skips analysis/render and records
the unchanged failure phase. A cleanup boundary violation raises rather than
silently continuing after unsafe deletion.

## Verification boundary

Only copied source preparation, AST checks, scoped documentation/whitespace checks,
JSON metadata and hashing are performed locally. The existing three-test count
is preserved: two controls stay exact, while the success control checks hardlink
publication and injected link failure. Three independent additional controls
exercise the expanded allowlist, symlink safety and per-case disk measurements
on Ubicloud.
These are orchestration controls, not stem purity or musical acceptance tests.
