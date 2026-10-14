# DJAI local source recovery packet

This packet preserves reviewed, unique local source versions without activating
them as the current engine. It is a candidate for the user's private GitHub
source-recovery branch. It has not been published or downloaded back from GitHub.
No local cleanup is cleared.

`RECOVERY-MANIFEST.json` maps each original path/version to either a SHA-256 named
file in `source-blobs`, a byte-identical published Git blob reference, or an
explicit exclusion reason. Multiple paths can refer to one identical source
blob. Restore bytes using the mapping; do not infer source paths from blob names.

Three raw binary patches preserve the main index-staged changes, the main
working-tree changes relative to its index, and the protected review worktree's
working-tree changes. They were captured independently and never applied. The
15 exact staged file versions are also mapped separately from working-tree
versions. Historical snapshots and current versions remain labelled separately.

Canonical references identify exact commit, path, Git blob object identity and
source SHA-256. Local Git objects were checked against those hashes. GitHub
download/recovery verification is still required; local bare Git is not the
durability authority.

The private scan excludes suspected credential values and preserves other
selected source bytes exactly, including historical text encodings. No finding
values appear in reports. Pattern scanning is not proof that no secret exists;
root must independently review the exact publication allowlist before copying
it into a recovery branch.

Excluded originals remain on the laptop. Exclusions include recordings,
environments, installed dependencies, datasets, reports, detailed personal
media data, non-allowlisted generated JSON, oversized files and a downloaded
publisher page with an API-key pattern. The packet does not claim all project
preservation is complete merely because every omitted row has a classification.

Publish only the exact paths listed in the sibling audit directory's
`RECOVERY-PUBLISH-ALLOWLIST.json`, never the entire audit directory. That outer
directory also contains private scan findings and large metadata inventories
which are not part of this source packet. After publication, download the full
recovery tree and required canonical Git references, compare every member's
SHA-256/size/path and prove restoration. Only then create a fresh exact-file
cleanup allowlist for redundant local source. Keep it empty until those checks
and active-job/worktree preservation checks are complete.
