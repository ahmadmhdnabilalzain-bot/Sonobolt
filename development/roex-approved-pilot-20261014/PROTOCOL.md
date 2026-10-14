# RoEx Right Now pilot protocol v3 â€” pre-outcome source proposal

This successor replaces unexecuted v1/v2 proposals after the bounded privacy/state review. The
original v1 and v2 packets remain unchanged in their separate staging folders. Parent is
8994e3b9d9f7501951bf69232c6539e4cd85d370; canonical source/tests/admissions are
unchanged. No API, upload, audio, model, cryptography or offline-test execution
has occurred during this source preparation.

## Fixed source and passage

Use the existing native automatic preview, never the old clipped derivative:

- Original Right Now SHA-256: f43885a16204e153bcd95b6f83f98bbb61eb4f52a3f6b20d52964a5705fb7227.
- Prepared preview SHA-256: fb9280723e033dd89dfcb4c63ae5bae07880401470823f3faf4a1951c2184d99.
- Preview file size: 21,168,088 bytes; stereo FLOAT32 at 44,100 Hz.
- Intro/body join: source frame 613,872, or 13.92 seconds.
- Fixed excerpt: frames 172,872 through 1,054,871 inclusive (end-exclusive
  1,054,872), exactly 882,000 frames/20 seconds, ten seconds on each side.

Root freshly verified preview file bytes and evidence.json's original-source
binding. Native geometry/sample derivation is not inherited from a prior local
control proof; the current worker must read back and prove it on Ubicloud.
The old 30-second RoEx controls used x8 clipping and had a loudness confound.
The existing Audiobox controls belong to Snova, a different recording, and cannot
replace this approved source. Neither set is selected for this pilot.

Baseline is the exact native excerpt. Control clips every channel at 10% of the
baseline absolute peak, restores baseline RMS in float64, then rounds once to
float32. Verify saved samples, finite values, equal geometry, changed waveform,
and relative RMS error at most 1e-6 before any analysis. This is a deliberately
severe technical control, not a proposed musical edit.

## Fixed API envelope and budget

Exactly three POST /upload helper calls and exactly two POST /mixanalysis calls
are permitted, each submitted once. Reserve the full authorized 100 credits
conservatively before any RoEx networking. Optional separation is disabled;
there is no purchase, top-up, mastering, recombine, enhancement or limiting.
Analysis is explicitly priced at ten credits per call. Upload has no separately
stated zero-credit row; do not claim it proved free from an absent tariff.

Root's fresh dashboard observation is 1,000 credits, no transaction history,
auto-top-up unchecked. After the first helper call, root must reload and witness
the same balance and disabled auto-top-up before the controlled PC uploader can
PUT preview bytes. Missing account data or unexpected debit means no PUT: the
worker times out before two more helper calls or either analysis. This trusted
operator gate is recorded in the PC DPAPI receipt; no provider balance API or
independent machine balance proof is invented. Root checks the final account
activity separately. Conservative reservation is not actual provider billing.

Header-only X-API-Key authentication is used. Older Swagger's query-key requirement
and older FAQ's enterprise-only analysis claim conflict with current tutorials
and self-service pricing. Live compatibility is unverified; a refusal stops,
with no query-key fallback or guessed polling route. Analysis returns inline
mixDiagnosisResults.payload. The frozen RNB/isMaster=true settings are identical
for both cases.

Predeclared outcome: both diagnoses must include a documented clipping category.
For baseline NONE/MINOR, control must be strictly worse in NONE < MINOR < MAJOR.
A missing field or baseline MAJOR is inconclusive. Unchanged/decreased severity
fails sensitivity. No paraphrased provider commentary can replace a missing field.
This two-case technical screen does not estimate false positives/generalization
or qualify first vocals, chorus, beat grid, groove, donor choice or musical seam.
Peak_loudness_dbfs is not silently renamed dBTP. Recommendations never authorize
new processing or dynamics changes.

## Exact primary routes

Base https://tonn.roexaudio.com. POST /upload takes filename/contentType and
returns signed_url/readable_url; raw PUT sends MIME only, never the API key.
POST /mixanalysis takes mixDiagnosisData with audioFileLocation, musicalStyle,
isMaster. Analysis has no documented result-poll route. Optional separation
routes POST /separate, GET /separatestatus/{stemflow_task_id}, POST /retrievestems
are documented but deliberately disconnected. Separation would cost 75 credits
and is outside this conservative-100-reservation run.

Primary sources, freshly read 2026-10-14:

- https://tonn-portal.roexaudio.com/openapi.json
- https://tonn-portal.roexaudio.com/pricing
- https://tonn-portal.roexaudio.com/docs/tutorials/mix-analysis
- https://tonn-portal.roexaudio.com/docs/tutorials/stem-separation-recombine
- https://tonn-portal.roexaudio.com/docs/faq
- https://tonn-portal.roexaudio.com/security-and-data-handling

Official storage capabilities expire after one hour; output links after 24 hours.
RoEx states customer audio is not used for model training and temporary audio is
deleted after processing. URL expiry is not a witnessed deletion receipt.

## Source and verification limits

roex_client.py is unchanged local reuse, SHA-256
ca67d17d05f9f8a8c6cdd4d9d2aa337cee0af0f87df656fe9a16458563d928be;
it was absent from published8994 and no old local qualification is inherited.
The old two-call adapter remains an offline boundary reference; the live worker
uses the new conservative100 reservation before networking.

Only AST/static whitespace checks have run. Twenty-four offline controls are
proposed for Ubicloud; one real Windows/Python crypto interoperability fixture
uses the authorized GitHub-hosted Windows-check exception; Python/.NET cryptographic interoperability, actual native
preview parsing, provider format support, account access and all real API results
remain unverified. The new auxiliary workflow does not inherit original supervisor
receipts; its direct offline checks and bounded25-minute live job must be labelled
as their actual scopes. No new resources or services are provisioned.

## V3 correction scope

The reused transport remains byte-for-byte and AST unchanged. A narrow adapter
now validates both signed/readable provider storage URLs and helper error=false
BEFORE any clip PUT, with offline negatives proving no PUT on refusal. Every
remote uploaded clip is downloaded and its bytes/SHA/native PCM are rebound
before its analysis. The PC acknowledgement/attempt marker is saved exclusively
with DPAPI BEFORE PUT; a separate completion file follows success. Unknown PUTs
retain that attempt marker and cannot be retried. All newly added text files use
LF; v2's actual CRLF offender was the schema snapshot, not the reused transport.

Source-only push registration is limited to codex/roex-approved-pilot-20261014.
Pushes have no live API job/secret; all manual dispatches require approved_source_sha
to match github.sha. LIVE stays false by default and waits for both offline Ubi
controls and the Windows interoperability fixture. That fixture creates its own
ephemeral DPAPI test key and fake payload; it calls no provider and opens no audio.
