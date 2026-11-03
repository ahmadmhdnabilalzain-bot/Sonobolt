# Authorized private playlist transport

This utility transfers exactly the frozen 30 original MP3s from the user's
Downloads playlist to one private draft GitHub release. It performs no audio
decoding, analysis, model installation or rendering on the laptop. Originals
remain unchanged. A transfer is not a successful cloud intake or musical test.

## Trust boundaries

Local filenames and media bytes are untrusted data. The frozen inventory hash,
exact parent directory, ordinal, file size, timestamp and content hash must match
before any upload. Asset names contain only an ordinal and content hash. No
local paths enter the cloud manifest. Only the intended private repository can
receive the existing GitHub credential. URL paths reject traversal, encoded path
characters, fragments and alternate origins; redirects are disabled.

Repository visibility and the release's private draft state are checked before
each asset upload. There is no publish, overwrite or delete operation. Each
mutation has a flushed intent record. A timeout has an unknown outcome and
stops the utility without automatically repeating the mutation. Partial transfers
require a read-only inventory audit before a separate explicit resume.

The GitHub credential is captured from the existing gh session in memory and is
never printed, saved or sent to a storage redirect. Server asset name, integer
size, integer identifier and SHA-256 digest must match. All originals are checked
again after transfer. Response bodies and payload sizes have fixed bounds.

Private cloud artifacts and provider URLs are separate sensitive data. This
utility does not upload media to MVSEP, make a separation request, purchase
credits, activate Premium, or establish the remaining daily free allowance.
The 30 originals and manifest can be removed from the temporary draft release
only after batch outputs and original preservation are independently verified.
