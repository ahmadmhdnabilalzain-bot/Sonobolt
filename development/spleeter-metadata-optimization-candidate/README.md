# Ordered fresh metadata optimization: causal RED

Status: **unfixed new packet; actual RED pending**. The candidate and retained
original are exact 13,021-byte copies of descriptor source 5d8db42a. The original
33 descriptor cases/source/probe and all earlier 41/26 packets remain unchanged.
There is no implementation, runtime integration or model retry in this packet.

## Actual reason for this next bounded change

The authentic descriptor measurement completed under guard
`abae459593f7440e95426acfa3f99f44`, exit zero / source unchanged: outer 90.609349
seconds, 137.164 MiB sampled tree RSS. Separate phases were discovery
37.083155769 seconds, genuine baseline 41.134872504 seconds and descriptor repeat
11.400974066 seconds. The original selection remained c1b204… / 8,358,375 bytes /
20,285 rows. That repeat improved on the prior 20.573592-second measurement.

The static 42-repeat route plus discovery and two baselines still approximates
598 seconds before DSP. That arithmetic is not a measured connected inference
path and gives no basis for raising the existing 600-second / 3072-MiB limits or
retrying a full model route unchanged. Model-only cost is a separate experiment.

## Smallest proposed implementation after actual RED

Preserve exactly the existing order:

```text
original physical snapshot
→ original exact tree membership
→ every original file fully streamed and hashed, then owned FD cleanup
→ original exact tree membership
→ final fresh physical snapshot and immutable-buffer checks
```

Do not merge tree enumeration with the final snapshot. A late tree observer can
change an earlier file after its tree entry was visited; the separate final
snapshot must still observe that change.

Only two repeat implementations will change in this new copy:

1. Read original immutable ancestor path keys and original file-row path strings
   from the genuine baseline authority. Call fresh `os.lstat` on every required
   ancestor/file at each boundary, preserving mode checks, ancestor device/inode
   and file device/inode/size/mtime/ctime. Avoid rebuilding every `Path.parents`
   chain, deduplicating it and sorting it on every repeat. The already validated
   immutable paths are an index, never cached filesystem metadata or bytes.
2. Enumerate each complete model/runtime tree with iterative `os.scandir` and
   fresh no-follow `os.lstat` for every member. Preserve the exact original file
   set and rejection of symlinks/unsupported members. Do not use cached
   `DirEntry.stat` results as a final observation. Preserve original semantics
   permitting unselected empty physical directories. Avoid pathlib `rglob` and
   repeated path-object construction.

The genuine constructor, original schema verification, existing descriptor
reader, all checkpoints and three-slot public context stay unchanged. The
existing baseline helpers can remain intact; separate repeat-only helpers are
sufficient. No file hash, original authority, fresh physical boundary, callback
protection or primary-error behavior may be removed for speed.

## Genuine fixture and tests

`test_metadata_verifier.py` pins and imports the preserved 33-case fixture module,
then copies this new candidate into that fixture's private code directory. It
uses the actual original d50/edbe schema and genuine tiny model/runtime/external
files. It imports or runs no numerical/model code.

Fresh metadata observation wraps real `os.lstat` and real no-follow `os.stat`
(the latter also covers pathlib's current `lstat` implementation). Real stream
and descriptor I/O observers retain the actual returned bytes. Tests require
every original file and ancestor to be observed before the first byte and again
after the last byte. Explicit callback mutations must be reached before failure.

Static count: **21 cases**, pending actual collection. Expected RED: **2 failures /
19 controls**, subject to actual cloud observation:

- Repeated rebuilding of every ancestor chain is still observable.
- Repeated pathlib recursive-glob membership work is still observable.

Controls require both full metadata boundaries, exact once-per-repeat streamed
bytes (including a multi-chunk member), the genuine single original schema
baseline, initial forgery rejection, and unchanged file-membership semantics.
After full hashing, a late runtime-tree enumeration callback changes an earlier
model file, external file, helper, parent alias, caller or private authority;
each must be rejected by the retained final boundary. Last-byte callbacks add
model/runtime members or change earlier file/parent/helper/caller authority.
New linked files/directories and FIFO members must be rejected without traversal.

These tests do not claim detection of every externally restored event between
observations, loaded-instruction attestation, exhaustive OS closure or actual
performance. The 33 existing cases remain independently frozen evidence of
their released reader. No assertion from those cases is rewritten here.

## Parent-only next action

Copy the four content files listed in `RED-FREEZE.json` plus that freeze record.
The original descriptor and runtime fixture/provenance files are already in the
parent cloud source tree. Under the existing serialized 600-second / 3072-MiB
guard, from the project root:

```text
.venv/bin/python -B -m pytest development/spleeter-metadata-optimization-candidate/test_metadata_verifier.py -q --junitxml=.runtime/cloud-reports/spleeter-metadata-verifier-red.xml
```

Actual RED is required before implementation. After a bounded source repair,
unchanged tests and independent review must pass before an authentic unprofiled
full-asset measurement. No inferred speed-up or new integration pin is accepted
from static test preparation. Local work is AST/compile without execution and
hashes only; no pytest, target import, model, cloud, installation or Git action.
