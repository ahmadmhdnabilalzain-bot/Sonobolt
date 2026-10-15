# Bounded private artifact transport repair

The source pins the same repository, successful source run, head, artifact ID,
name, byte count and whole ZIP SHA-256 as parent b747. ZIP CRC, member count,
expanded/member byte limits and path/symlink checks remain unchanged.

Transport uses four disjoint exact HTTP byte ranges into a newly created private
`.zip.part` file. Independent file handles write only their assigned offsets.
This avoids four part files plus another full-size merge copy. A short connection
resumes at the bytes actually written, at most three requests per range. HTTP 200,
redirects, incorrect Content-Range/Length or encoded bodies refuse. There is no
full-download fallback and no cross-run partial reuse. Only exact whole size,
complete unique byte counts and the pinned whole-file SHA permit ZIP admission.

One 900-second allowance covers metadata, redirect resolution, all ranges and
whole-file identity checks. Network opens use finite 15/30-second timeouts;
the main supervisor enforces the shared deadline without private urllib internals.
Four daemon threads check cancellation again before writing; failure/deadline
does not enter an unbounded executor shutdown or interpreter join. No extraction
starts from a partial or unverified archive. Existing CRC/extraction checks follow
the transport deadline, as they followed the former download timeout.

GH_TOKEN is attached only to fixed api.github.com requests through a no-redirect
opener. The one expected 302 is validated as HTTPS productionresults storage on
Azure. Storage requests carry only range/identity/user-agent headers, never GitHub
authorization, and refuse every subsequent redirect. Tokens and signed URLs stay
in memory and never enter progress or receipts.

While ranges are active, JSON progress records approximately every 15 seconds
show unique retained bytes, per-range counts, attempt counts and elapsed time.
A failure retains the partial file as unadmitted and writes only bounded phase,
closed reason code, byte counts and elapsed time to
`ARTIFACT-TRANSFER-FAILED.json`. There is no exception text, URL or token field.

Preparation is AST/metadata only. The independent three controls use tiny fixed
byte fixtures and explicit HTTP/clock/read seams on Ubicloud. No transport,
archive acquisition, media decoding, model, API or target test runs locally.
