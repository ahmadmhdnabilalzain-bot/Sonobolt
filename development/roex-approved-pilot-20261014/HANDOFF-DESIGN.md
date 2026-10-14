# Minimal encrypted handoff and failure semantics

## Existing channel and cryptographic binding

The existing authenticated GitHub artifact download is sufficient when the
artifact contains only ciphertext. No existing PC-to-Ubicloud authenticated file
channel was established. Do not add a public relay, database or new audio host.

The PC helper creates an ephemeral RSA-4096 recipient. PKCS8 private bytes are
protected with Windows DPAPI CurrentUser, with fixed application entropy, and
saved once. Only SPKI public PEM and its SHA-256 reach Ubicloud. Root owns the
public-key secret and verifies the exact fingerprint; the provider API key remains
only in the Actions secret. No private key is sent to CI.

Ubicloud seals JSON with AES-256-GCM (random32-byte key, random12-byte nonce,
16-byte tag); RSA-OAEP/SHA256 wraps only that AES key. Canonical ASCII JSON AAD
sorts keys, uses separators comma/colon and no whitespace, binding pilot/purpose,
run ID, exact source commit and recipient SPKI digest. The PC consumes the exact
AAD bytes, not a reserialized approximation. RSA encryption alone does not prove
sender identity: root must verify the official run/head/artifact ZIP digest and
extracted encrypted-envelope SHA externally before passing that expected hash
to the receiver. A replacement ciphertext encrypted with the public key is not
trusted merely because it decrypts.

PC script requires PowerShell7.4+/.NET8+; root's current metadata shows7.6.5/.NET10
with AESGCM available. Actual interoperability is still unexecuted. JSON duplicate
keys, unexpected fields, invalid capabilities, recipient/head/run mismatch,
expiry, source byte/hash/MIME mismatch and redirects refuse. Storage PUT is once,
streamed while the original file is held read-only; no key or URL is printed.
The private returned read-URL/credit-observation receipt is DPAPI-protected.

## One live job transaction

1. Root first runs the workflow with execute_pilot=false for offline source checks.
2. For one reviewed LIVE dispatch, refuse attempt !=1, earlier LIVE runs or
   incomplete bounded workflow history. Fixed concurrency prevents overlap;
   historical LIVE admission prevents a later sequential new run too. Root must
   retain its checkpoint and must not delete/reset the history to regain permission.
3. Before any provider request, encrypt a100-credit conservative reservation,
   publish only that encrypted file through upload-artifact, then read its exact
   official artifact ID/digest/run/head back. Failed persistence prevents ticket/API
   calls. Root downloads/decrypts and preserves this reservation externally.
4. Make one upload-helper POST for the approved preview. Encrypt its signed/read
   capabilities, and upload ciphertext only. Private URLs remain in memory/private
   runner files excluded from artifact paths.
5. Root verifies the official ticket artifact and observes zero debit/disabled
   top-up. The PC helper requires those observed balances before its single raw PUT.
   The DPAPI account/upload-attempt marker is saved exclusively BEFORE PUT;
   failure to save prevents PUT. A separate completion receipt follows success.
   Any unknown result retains the attempt marker and cannot allow another PUT. The Ubicloud worker waits at most540s for
   the exact preview, using only validated storage GETs with no key/redirects.
6. Ubicloud verifies full bytes/hash/RIFF geometry, constructs the fixed pair,
   verifies saved native samples and RMS, then performs two further helper uploads
   with both provider capabilities validated BEFORE PUT. It downloads/rebinds
   each remote clip byte/SHA/native PCM before its one-shot diagnosis. No new source/output bodies are altered.
7. Encrypt private JSON records to the PC recipient; publish only ciphertext and
   typed numeric/enumerated findings. Never upload WAV/MP3/PCM, plaintext tickets,
   API keys, readable URLs or provider prose. Root inspects actual account activity
   after completion and keeps source/control/provenance scope distinct from taste.

The live job is25minutes total, with a bounded nine-minute operator-upload wait
and120-second maximum individual provider requests. Original production supervision
code/scopes are untouched; this job is auxiliary and has no inherited supervisor
qualification. Repository-only source publication is separate from activation.

## Crash/uncertainty table

| Point of failure | Required interpretation |
| --- | --- |
| Before reservation artifact persistence | No provider calls allowed; no pilot authorization is reset automatically |
| Reservation stored, helper absent/refused | Full100 remains conservatively reserved; no new LIVE dispatch |
| Ticket created but encryption/artifact delivery fails | No PUT/analysis, no helper retry |
| First helper debit/account data unexpected | PC does not PUT; worker waits then fails before more requests |
| PC PUT status or receipt uncertain | Never resubmit; preserve unknown state and root reservation |
| Source/native proof fails | No analysis; preserve refusal |
| Any charged POST times out, returns invalid JSON or incomplete diagnosis | Unknown charge; remaining operations stop; no charged retry |
| Process dies after first/second charged POST | Persisted full reservation remains authority; never infer zero charge |
| Outcome encryption/artifact fails | Analysis may have occurred; cannot claim a missing report as success |
| Artifact retention eventually expires | External root checkpoint must already exist; missing history never grants another pilot |

Cancellation/cleanup is not a refund. Fresh run attempts cannot promote missing
outcomes to success. Account observations are trusted operator observations,
not an invented provider balance endpoint or a claim of independent musical review.

## V3 peer corrections and fresh acceptance obligations

V2 is retained and not approved for publication. V3 fixes the strict storage
pre-PUT admission, exclusive PC attempt marker, remote clip readback and LF
source bytes identified in the bounded review. The LF transport itself was
already byte-identical; the schema snapshot needed newline correction. No source
threshold, canonical application/test body or historical admission is changed.

Before LIVE, root publishes the exact source-only branch and verifies actual
24 Ubicloud offline controls plus the real PS NewRecipient -> Python seal -> PS
VerifyReservation positive/authenticated-tamper-negative check on Windows.
No human API key or recording enters that fixture. Python cryptography and NumPy
package versions are pinned; those dependency installs are setup, not provider
network requests. No completed interoperability proof is claimed by AST parsing.
