# Private cloud intake

`intake.py` reads the temporary, user-authorized GitHub draft-release assets on
Ubicloud. It does not submit an MVSEP job, activate Premium, buy credits, decode
audio, install a model, render an edit, commit media or delete any input.

## Exact input contract

The caller supplies the release identifier and the manifest asset identifier,
complete byte count and SHA-256 from the verified transfer receipt. The manifest
schema must be exactly `playlist24-private-input-assets-v1` for the fixed private
repository and temporary release tag, with thirty ordered, unique file hashes,
thirty distinct media asset identifiers, and 153308278 total media bytes. Each
server asset's numeric identifier, ordinal/hash name, size and SHA-256 digest
must match. The release must have exactly those thirty assets plus the manifest.

This pilot pins release `414007390`, manifest asset `644395190`, manifest size
`13539`, and SHA-256
`d2039d62fa298a6ec9236ea498c2f5f3ccc70efad4db9ca1037415883708934d`.
Those defaults are compiled into the source and differing arguments refuse.
No raw download URL or authentication value is compiled into the source.

```
python development/playlist24-batch/intake.py \
  --work-root PRIVATE_NEW_DIRECTORY \
  --release-id RELEASE_ID \
  --manifest-asset-id MANIFEST_ID \
  --manifest-bytes MANIFEST_BYTE_COUNT \
  --manifest-sha256 MANIFEST_SHA256
```

The workflow supplies `GITHUB_TOKEN` with `contents: read`. The token is neither
a command argument nor a saved file. The destination must not already exist.
The root and media directory are created with mode 0700 and saved files with
mode 0600 on the Linux runner. Disk admission retains 256 MiB beyond the exact
frozen media bytes.

## Authentication and redirect boundary

Authenticated GET requests target only `https://api.github.com` and the exact
repository path. Parsed paths reject alternate origins, control characters,
fragments, percent-encoded path components, backslashes and dot segments.
Environment proxies and automatic redirect following are disabled.

The release-assets binary API can return its bytes directly or one HTTPS
storage redirect. Only `release-assets.githubusercontent.com`,
`objects.githubusercontent.com`, and `github-releases.githubusercontent.com`
are permitted storage hosts. The second request is newly constructed with no
Authorization header. A second redirect, another host, user info, port or
fragment refuses. Storage URL signatures remain in memory and are never logged.
There are no automatic download retries or alternate-host fallbacks.

Metadata JSON has a 2 MiB cap and rejects duplicate fields/non-finite literals.
The signed transfer manifest has a 128 KiB cap and its entire bytes and hash
must match the caller's receipt before parsing. Each media response must have
the expected byte count and whole-file SHA-256, with a 20 MiB per-file maximum.
Files are created exclusively; incomplete files remain inside the private work
directory for the workflow's owned cleanup rather than being treated as valid.

## Bounded header inspection

Only after an original's entire content hash matches, ffprobe reads its header
with a `file,pipe` protocol allowlist and a thirty-second timeout. Exactly one
MP3 audio stream, one or two channels, an 8–192 kHz sample rate and a finite
duration no longer than 600 seconds are admitted. This is a header estimate,
not decoded sample-clock or musical analysis. The outer existing workflow guard
must enforce the process-tree memory and total deadline.

`PRIVATE-MANIFEST.json`, `PRIVATE-LOCAL-INPUTS.json` and `inputs/` are private
working data. **Exclude all three from Git, logs and Actions artifacts.** The
next processing stage may read the private local-input manifest in the same
runner. It contains original filenames and saved numeric/hash local paths, but
no API credential or provider URL.

Only `INTAKE-RESULT.json` is suitable for the compact report artifact allowlist.
It contains order, source/asset hash, size, numeric identifier and header facts;
no original filename, local path, storage URL, response body or secret appears.
An intake pass establishes that the thirty authorized originals reached the
private cloud worker unchanged. It establishes no separation, cue, donor,
intro/outro, listening-quality or merge acceptance. No temporary GitHub asset
should be removed until batch output and original preservation are verified.

Pure seams for independent controls are `validate_manifest`,
`validate_storage_url`, `verify_asset_metadata`, `download_verified` with an
injected client, `probe_media` with a subprocess seam, and
`run_intake(client, root, ...)`. Run target controls and ffprobe only on Ubicloud.
