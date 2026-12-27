"""New renders go to the owner before a listening model (DJAI-476), until he lifts it.

Every step that sends a real song's audio asks here. Two switches, both off by default: ``--owner-heard``, he has heard
this build, so its audio may be sent; ``--hear-rebuilds``, audio made after that may be sent too.

Limit: both are the caller's word. Nothing here can tell which file he played.
"""
from __future__ import annotations

WAITING = "not heard: waiting for the owner"
REPORT_ONLY = "report only: new versions wait for the owner"


def refusal(owner_heard: bool, *, new_audio: bool = False, hear_rebuilds: bool = False) -> str | None:
    """Why this audio may not be sent, or None. ``new_audio``: made after the build he heard (a rebuild, another version of
    an intro or join)."""
    if not owner_heard:
        return WAITING
    if new_audio and not hear_rebuilds:
        return REPORT_ONLY
    return None


def add_flags(parser) -> None:
    """The two switches on an ``argparse`` parser: once per parser, whichever step asks first."""
    parser.add_argument("--owner-heard", action="store_true",
                        help="the owner has heard this build, so it may be sent to a listening model (DJAI-476)")
    parser.add_argument("--hear-rebuilds", action="store_true",
                        help="with --owner-heard: newly made versions may be sent too (off: report only)")
