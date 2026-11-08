"""The statements a customer accepts when ordering, and the notices shown with them.

Each job records these words verbatim (``retention.write_attestation``), so a change to any of them changes
``TERMS_VERSION`` too. ``docs/legal`` carries the same version.
"""
from __future__ import annotations

TERMS_VERSION = "2026-11-05"          # recorded with each job; change it when the wording below changes
RIGHTS_STATEMENT = ("For every file in this job, I own or hold licences for all rights needed for it to be "
                    "copied, separated, altered and combined on my instructions by this service, and for my "
                    "planned use of the mix, in both the recording and the composition. Buying or downloading "
                    "a song does not by itself give me these rights.")
AGE_STATEMENT = "I confirm that I am 18 or older, or the age of majority where I live if that is higher."
# Terms 1.2. Separate from the two ticks above, which Terms 6.1 requires to stay separate.
TERMS_STATEMENT = f"I accept the Terms of Service (version {TERMS_VERSION}) and have read the Privacy Policy."


def delivery_statement(hours: float) -> str:
    """Shown before the order, and recorded with it (Terms 9)."""
    return (f"Your mix comes as one private download link by email, open for {hours:g} hours. It is the only copy: we "
            "keep no backup, and a mix not downloaded in time cannot be restored, so another mix would be a new "
            "order. If the fault is ours, we send it again at no charge.")
