# Fresh compact staging duplicate audit

Status: **read-only audit complete; no deletion performed**.

The explicit scope is 32 regular, single-link files (425,352 logical bytes):

- 13 files under `.runtime/staged-compact-analysis`, matched to the same relative members of `development/compact-analysis-candidate`.
- 19 files under `.runtime/staged-compact-pilot`, matched to `development/jam-alt-compact-pilot-candidate`. The one intentional mapping is staged `child_candidate.py` to published `frozen-gate10-inactive-child_candidate.py.txt`, preserving the exact inactive GATE10 epoch.

Every candidate was compared byte-for-byte to its working archive and by full SHA-256/size to the immutable blobs named by the current index and published commit `ceef54b25c59baca903d318d4f24726d3e4e852a`. The audit required regular Git mode `100644`, stage zero, physical absolute paths beneath the declared workspace, single-link regular files, and no symbolic links or Windows reparse points in the leaf or ancestry. The exact source inventory was enumerated again at completion; HEAD and the archive index entries were rechecked.

`READ-ONLY-AUDIT.json` records original source and archive physical identities, their full byte identities, index/commit blob identities, and fresh final comparisons. `DELETE-ALLOWLIST.json` contains only the 32 exact absolute source-file paths and the same original expectations. Neither file grants authority to delete an entire directory or a new member added later.

## Current authorities retained

The audit checked all 192 declared identities in the current final-family manifest, including all 121 current production pin rows, against their original expected bytes. None names a staging candidate or a path beneath either staging root. The current family manifest itself and the production pin manifest were also captured and rechecked. Parsing the current family Python source found no string literal referencing either staging root; no project module was imported.

Historical preparation paths and old command lines in preserved metadata remain historical provenance. Their presence does not make them current execution or authority-map dependencies. This audit does not rewrite them or claim that historical recipes will still run after their redundant staging copies are removed.

## Explicit exclusions and next step

All directories, runtime helpers, models, media, raw receipts, current pins, final development families, core files, and ZIPs are excluded. The published analysis archive's additional `ARCHIVE.md` is retained. The active cloud trial and its remote files are outside this local cleanup scope.

Independent review and a fresh root-owned pre-delete check are still required. Root's eventual native PowerShell operation must use only these exact file paths, revalidate the original physical/hash expectations and retained authorities, and stop on any mismatch. This packet supplies no deletion executor and reuses no old executor. Logical file bytes are reported, not a promise of filesystem space reclaimed. These sequential observations do not provide an atomic filesystem snapshot or eliminate every possible time-of-check/time-of-use race.

Validation performed here: audit-source AST/compile-only checks and the stdlib read-only audit. No project imports, tests, model work, media reads, Git mutations, moves, or deletions were performed.
