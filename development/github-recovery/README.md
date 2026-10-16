# Inert source recovery utilities

These utilities preserve historical source outside the active application.
They do not install, activate, qualify, or merge any recovered proposal.
No media, model weights, credentials, or environments belong in the archive.
The independent source review and exact cloud tests remain separate evidence.

## Verify and restore an archive

Obtain the ZIP and its independent SHA-256 from the private GitHub handover
release. Use Python3.11 or later. Restore into a new sibling directory:

```sh
python development/github-recovery/recovery_archive.py --zip djai-source-recovery.zip --sha256 EXPECTED_SHA256 --extract-to historical-source-recovery
```

The tool checks exact archive membership, safe paths, sizes, CRC and every
content hash before creating the output. Existing outputs and links are refused.
The archive uses content-addressed blobs and a portable logical-path manifest.
Original Windows source paths are provenance, never extraction destinations.

The inert Git-history bundle preserves five historical unpublished commits.
Clone and fetch the pinned GitHub refs first, then run git bundle verify.
Inspect any historical branch separately; do not overlay the current app or
apply recovered patches without a fresh intentional review. The utility does
not fetch refs, apply patches or execute preserved source.

## Producer

package_recovery.py requires exact pinned source, risk, published-graph and
commit-metadata allowlists. It supports a separately pinned extra-source list
and independent synthetic-fixture review. It accepts no arbitrary JSON command
execution. Fresh identities, conservative private-content gates and exact
five-commit incremental bundle closure are required. An excluded blob blocks
the complete-history claim. Run --help for its explicit arguments.

Actual production packaging is a handover filesystem operation, not an app
build. App tests, DSP and inference remain on Ubicloud. The accompanying15
stdlib controls run in cloud CI, including the allowed GitHub Windows check.
Do not mistake successful source recovery for professional music acceptance.
