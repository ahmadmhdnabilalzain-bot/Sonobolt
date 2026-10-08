# Ordered metadata implementation release

Status: **implemented after actual RED; unchanged 21-case GREEN pending**.
The original 5d8 descriptor source, original 33 tests/probe, and the new 21 tests
remain byte-identical in their respective frozen locations.

## Earned result

Parent inspected actual cloud RED: **21 tests, 2 failures / 19 passes**, zero
errors or skips, 1.602 seconds. Guard
`d28dfaf5c3aa49c28df27e6a0aa56dbc` exited 1 after 2.410411 seconds with
49.16015625 MiB sampled tree RSS. Both intended overhead assertions failed:
46 repeated parent-chain constructions and four pathlib recursive-glob calls.
Evidence: `.runtime/cloud-reports/spleeter-metadata-verifier-red.xml` and guard.

## Exact repair scope

The constructor and full descriptor-reader function bodies are unchanged from
5d8. Original baseline metadata/tree helpers also remain intact. Only the repeat
uses two new helpers:

- `_snapshot_original_paths`: iterate original immutable ancestor keys and
  original row paths, making fresh `os.lstat` calls for every directory/file.
  Return the same original mode checks and device/inode/size/mtime/ctime shape.
  No metadata values, file contents or new caller expectations are cached.
- `_check_trees_scandir`: iterative complete root traversal with fresh no-follow
  `os.lstat` for the root, each traversed directory and every member. Compare the
  same exact file-name set; reject links and unsupported member types. Do not
  treat `DirEntry` cached metadata as a fresh observation. Empty unselected
  physical directories keep the existing allowed semantics.

The ordered boundaries remain: pre-snapshot, pre-tree, all original descriptor
bytes plus FD cleanup, post-tree, final fresh snapshot plus immutable-buffer
checks. No pass is merged. In particular, the final snapshot remains after every
post-tree enumeration callback and observes earlier file/ancestor changes.

No source/default/runtime integration, new budget, model run, global patch or
file-content cache is introduced. This is still a Linux evaluation candidate.
File-source identity is not loaded-instruction attestation; existing external
scope and restored-event limits remain explicit in the original packet.

## Verification required

Local preparation checked AST/compile without execution, unchanged constructor
and descriptor-reader AST, unchanged archived 5d8 and unchanged 21 test bytes.
No pytest, target import, numerical/runtime call or cloud action ran locally.

Parent next runs the unchanged tests inside the existing serial guard:

```text
.venv/bin/python -B -m pytest development/spleeter-metadata-optimization-candidate/test_metadata_verifier.py -q --junitxml=.runtime/cloud-reports/spleeter-metadata-verifier-green.xml
```

Independent review and actual GREEN precede a separately pinned authentic
unprofiled measurement on the original full v2 selection. Tiny tests do not
establish a speed-up or that the connected PJS route fits 600 seconds / 3072 MiB.
The original completed descriptor measurement and probe remain preserved.
