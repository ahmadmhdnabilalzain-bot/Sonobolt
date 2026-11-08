"""The Services of Terms 2.2 (CODE-CHANGES A4): what each does with the customer's files, the acts it needs, its
purpose, the clause and the Terms version that added it.

Terms 2.6: a new Service can be chosen only after the account has accepted its description. Every Service here
is in the table of the Terms version named in ``added_in``, so an account that accepted that version or a later
one (``accepted``) has accepted it; the sign-up and re-acceptance records list the Services by id. A new Service
goes here with the ``TERMS_VERSION`` that adds its row, which sends every account through re-acceptance (A9).
The keys are the presets of ``pricing.PRESETS``; the rights tick names the chosen one (``statements.shown``).
"""
from __future__ import annotations

ACTS_DJ = ("Copy (including temporary electronic storage), analyse, separate into stems, transcribe, alter tempo "
           "and pitch, cut, rearrange, combine, render and deliver your audio and the mix, and look up and use the "
           "lyrics of your songs")

SERVICES = {
    "dj": {"name": "DJ mix", "clause": "2.2", "added_in": "2026-11-08", "acts": ACTS_DJ,
           "purpose": "Trims each song and joins the parts into one mix, with transitions and any Added Material"},
    "full": {"name": "Full songs", "clause": "2.2", "added_in": "2026-11-08", "acts": ACTS_DJ,
             "purpose": "Plays each song whole and joins the songs into one mix, with transitions and any Added "
                        "Material"},
}


def accepted(terms_version: str | None) -> list[str]:
    """The Services whose description an account accepted with this Terms version (ISO dates compare as text)."""
    return [sid for sid, s in SERVICES.items() if terms_version and s["added_in"] <= terms_version]
