# Fixed Vocadito V2 member recovery (source proposal)

This auxiliary fetcher recovers only the unchanged `Audio/vocadito_2.wav` used by
the existing V08 fixture. It does not build a mixture, run a model, or reinterpret
the earlier failed archive acquisitions. Those attempts remain failures or
unmeasured cases. No job, workflow, media request, or test was run while authoring
this proposal.

## Why this acquisition differs

A bounded metadata search did not establish a public GitHub copy of this exact
member. GitHub exact-filename search returned no matches. The pinned
`DiegoZC4/harmonizer` tree has a downloader and attribution documentation, not the
recordings. The pinned mirdata tree contains `vocadito_1.wav` but no `_2` file.
This is a scoped nonfinding, not proof that no mirror exists anywhere.

The fallback requests selected bytes of the original Zenodo ZIP instead of
repeating its 58 MB full download. Runtime is intended only for an approved
Ubicloud Linux job:

```text
python -B development/vocadito-member-recovery/fetcher.py --output NEW_DIRECTORY
```

The output directory must not already exist. The URL, member names, archive
extent, member size, native geometry and checksums are fixed in source. There is
no alternate member, URL override, full-archive fallback, automatic retry, account,
credential, or annotation acquisition.

## Request and admission contract

All requests share a 300-second monotonic budget and Linux process alarm. A future
caller must still use the repository's normal external process supervisor for
ownership, memory and terminal stream receipts; the alarm is not thread or child
process containment. This source invokes no child process. A pre-existing alarm
or unavailable POSIX timer is refused. No claim of runtime success is made here.

At most five HTTP requests and four MiB of response body data are allowed across
metadata and ZIP ranges combined. The normal path uses three requests when the
central directory fits in the 65,557-byte tail, or four otherwise:

1. Fetch a bounded publisher record and require record 5578807, CC-BY-4.0,
   `vocadito.zip`, extent 58,492,257 and publisher archive MD5.
2. Fetch the bounded ZIP tail and locate one EOCD whose comment ends exactly at
   the known archive extent. Refuse multidisk, ZIP64, an excessive directory or a
   broken directory-to-EOCD link.
3. Fetch the directory only if it is not already in the tail. Parse the exact
   declared number of entries and require one permitted member name, unique full
   names, valid offsets/sizes, ordinary file type and supported compression.
4. Fetch one bounded block containing that member's local header, filename,
   bounded extra field and compressed data. Require local/central agreement,
   bounded stored or raw-deflate expansion and the original member CRC.

Each range must return 206, the exact requested `Content-Range` with the fixed
total, the exact `Content-Length` and identity encoding. A 200 response is refused
before its body is read. One or more publisher redirects are possible only to the
three explicitly allowed Zenodo spellings, and every redirect consumes the same
five-request budget; nothing is retried on a failed or partial response. A moved
URL or unsupported Range response is a visible nonadmission.

Before publishing the recovered WAV, require all of:

- 3,105,390 bytes;
- SHA-256 `8dcc99c3b08a9a5800b793e3d65cccfb4464961f15cf8ccde25bd4c8b853d519`;
- MD5 `81c978f8c22d8155633417dda7490dc5`;
- RIFF PCM16, 44,100 Hz, mono, exactly 1,552,673 frames (the full original file).

The member SHA is a prior complete-original-acquisition witness, not a newly
published author SHA. The publisher's complete-ZIP MD5 is checked in its record
but is **not recomputed** from a range acquisition. CRC and member SHA do not turn
the unrequested remainder of the ZIP into a verified full archive.

Success retains the unchanged WAV, original publisher JSON, attribution and
`ACQUISITION.json` with range spans/statuses/body hashes/bytes and elapsed time.
Failure retains `FAILED-ACQUISITION.json`, the failed stage and partial progress.
Before writing the completion, its newly created device/inode identity is
registered with the alarm blocked only across exclusive creation/registration.
Writing resumes with the alarm active. A later publication failure retracts the
completion and recovered member only while their current identities still match
the newly owned files. A foreign replacement is preserved and recorded, never
deleted. A consumer must require the external guard to complete successfully and
refuse any directory containing `FAILED-ACQUISITION.json`; a foreign file at the
completion name cannot override that failure. No failure silently retries.
Files from a failed owned directory must be preserved rather than reused as a
fresh success. Publication is bound to source parent
`0e00f66bbe4535a97b37802ef5295d48ffaf69f3`.

## Rights and interpretation

Rachel M. Bittner, Katherine Pasalo, Juan Jose Bosch, Gabriel Meseguer Brocal and
David Rubinstein (2021), *vocadito*, DOI 10.5281/zenodo.5578807.
[Publisher record](https://zenodo.org/records/5578807),
[CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/).
The extracted file is unchanged. Future mixtures or edits must disclose their
actual changes separately. The dataset contains genuine solo singing recorded
with varied devices; this file is not asserted studio-clean. Human note and lyric
annotations are not fetched, and are not first-phonation, bar-grid or vocal-cue
ground truth. This proposal does not change any stem model, test threshold or
provider choice.

## Prospective software controls

Seventeen plain test functions use synthetic byte containers and fake HTTP only:
exact response headers; EOCD extent; ZIP64/multidisk/directory refusal; ambiguous
member aliases; encrypted/unsupported/symlink entries; valid deflate/CRC;
local/central mismatch; truncation/extra-field/expansion bounds; valid native
header; wrong native geometry; publisher rights/identity; request/byte budgets;
200 refusal without body fallback; partial response without retry; wrong member
SHA withholding publication; refusal to overwrite an existing directory; and a
failure injected after a successful completion write, proving owned-file
retraction/failure-journal retention and preservation of a replaced foreign inode.
They must run in Ubicloud after independent source review and root publication.
No local target import, test, media request, decode, DSP or model execution has
been used as evidence.
