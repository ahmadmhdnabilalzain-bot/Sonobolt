"""The decided intro rules in one place: which ledger entry says it, which code implements it, which tests prove it.

A registry only (plain data, no behaviour). ``tests/test_lean_intro_rules.py`` resolves every ``implemented_by`` path,
checks that every listed test file exists, and scans ``src/djai/lean`` so that no rule or comment is written for one
song: facts about a single song live in data files (``WORK/<song>/confirmed.json``), never in code. Bulk reports
(``intros_report.md``, "Scenarios in this batch") name the rule ids of ``intro_flags`` so the owner can tune a rule
from what happened to which song.

``implemented_by`` is a dotted path: ``package.module.object`` (function or constant).
"""

from __future__ import annotations

RULES: list[dict] = [
    {
        "id": "min_song_length",
        "ledger": "DJAI-321",
        "statement": "A file shorter than MIN_SONG_SECONDS is refused before any separation or transcription.",
        "implemented_by": "djai.lean.analyze.analyze",
        "tests": ["test_lean_min_song.py"],
    },
    {
        "id": "min_song_constant",
        "ledger": "DJAI-321",
        "statement": "The minimum song length is one constant shared by the engine and the web app.",
        "implemented_by": "djai.lean.MIN_SONG_SECONDS",
        "tests": ["test_lean_min_song.py"],
    },
    {
        "id": "intro_eight_bars",
        "ledger": "DJAI-011",
        "statement": "Every intro is exactly 8 bars long.",
        "implemented_by": "djai.lean.native_intro.INTRO_BARS",
        "tests": ["test_lean_native_intro.py"],
    },
    {
        "id": "song_untouched_from_first_vocal",
        "ledger": "DJAI-314",
        "statement": "The song continues untouched from its first vocal entry, with no pasted chorus and no outro.",
        "implemented_by": "djai.lean.intros.run_intros",
        "tests": ["test_lean_intros.py"],
    },
    {
        "id": "reuse_own_opening",
        "ledger": "DJAI-315",
        "statement": "When the song's own opening is clean and leads straight into the first vocal, it is the intro.",
        "implemented_by": "djai.lean.native_intro.find_native_intro",
        "tests": ["test_lean_native_intro.py"],
    },
    {
        "id": "native_ends_at_cue",
        "ledger": "DJAI-315",
        "statement": "The native intro must end exactly on the engine's cue bar (required_end_bar).",
        "implemented_by": "djai.lean.native_intro.effective_cue",
        "tests": ["test_lean_native_intro.py"],
    },
    {
        "id": "fill_to_eight",
        "ledger": "DJAI-317",
        "statement": "A clean run of 4 to 7 bars is completed to 8 bars by a smooth loop-phase fill of the song's own bars.",
        "implemented_by": "djai.lean.native_intro.build_native_intro",
        "tests": ["test_lean_native_intro.py"],
    },
    {
        "id": "keep_pickup",
        "ledger": "DJAI-318",
        "statement": "A vocal pickup in the last half bar before the entry is kept exactly as it is.",
        "implemented_by": "djai.lean.native_intro.bar_pickups",
        "tests": ["test_lean_native_intro.py"],
    },
    {
        "id": "kicks_from_own_loop",
        "ledger": "DJAI-316",
        "statement": "Kicks are mandatory in the intro and are copied from the song's own kick loop, never imposed.",
        "implemented_by": "djai.lean.native_intro.find_kick_loop",
        "tests": ["test_lean_native_intro.py"],
    },
    {
        "id": "riser_off_by_default",
        "ledger": "DJAI-319",
        "statement": "The riser in the last half bar is off unless asked for (build_deck intro_riser).",
        "implemented_by": "djai.lean.cli.build_deck",
        "tests": ["test_lean_native_intro.py", "test_lean_intros.py"],
    },
    {
        "id": "fade_in_start",
        "ledger": "DJAI-322",
        "statement": "Exported intros start with a 6 ms raised-cosine fade-in so the first frame does not click.",
        "implemented_by": "djai.lean.intros.fade_in",
        "tests": ["test_lean_intros.py"],
    },
    {
        "id": "confirmed_overrides_cue",
        "ledger": "DJAI-323",
        "statement": "A first vocal confirmed from outside the audio (confirmed.json) overrides the engine's cue.",
        "implemented_by": "djai.lean.confirmed.load_confirmed",
        "tests": ["test_lean_confirmed.py", "test_lean_confirmed_agent.py"],
    },
    {
        "id": "confirmed_bar_snap",
        "ledger": "DJAI-323",
        "statement": "A confirmed time moves the cue to the nearest bar start, and only when it fits the grid.",
        "implemented_by": "djai.lean.confirmed.bar_for_time",
        "tests": ["test_lean_confirmed.py"],
    },
]
