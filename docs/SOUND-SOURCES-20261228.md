# The DJ's box of drum hits: source and licence (DJAI-632, read 28 Dec 2026)

One named list, `BOX` in `booth/soundbox.py`: 26 single hits from one source, each pinned to a commit and a SHA-256 and
fetched when needed (5.5 MB). No audio is in Git. Nobody has listened to any of them.

Rule: CC0 or public domain only, stated by the maker on its own page, usable inside a paid product, sampled and altered,
also by an automated program. This is a reading of licence texts, not legal advice.

| Source (pinned commit) | Licence words, as read | Proof | What it gives |
|---|---|---|---|
| VCSL, Versilian Studios (`c1ea7bc`) | "This collection is under a Creative Commons 0 license. Essentially it's Public Domain- you can do whatever you want with these sounds (even make commercial software), no royalties, no credit, no special terms." | https://github.com/sgossner/VCSL/blob/master/README.md and LICENSE (CC0 1.0) | bass drum 3, snare 3, closed hat 3, open and half-open hat 1 each, rim (cross-stick) 1, darbuka dum 2 and tek 2, clap 2, shaker 2, tambourine 2, conga 2, bongo 2 |

The bass drum is an orchestral one, not a drum-kit kick: a phone barely plays it.

**Not used:** the Karoryfer sets (the maker's own page could not be read), Sonic Pi's samples (CC0 stated by Sonic Pi, not
by the recordings' makers) and the private scratch clips (their pages could not be read).

**Darbuka:** the maker numbers the strokes; "dum" and "tek" were told apart by measure, not by ear.

**Not in the box:** impacts, until the booth session says `macro.merge` does not cover them. Also none of: vocals, vinyl,
risers, sweeps, rolls, brush (no brushed drum in the folders taken).

**What is measured beside each sound:** attack and loudest point (ms), body (to -12 dB) and tail (to -40 dB), loudness of
the loudest 400 ms, where the weight lies, whether a phone plays it, a note only where every strength of an instrument
reads the same one (the conga only). Room and noise are **not** measured.

    PYTHONPATH=src python -m djai.lean.booth.soundbox fetch BOX
    PYTHONPATH=src python -m djai.lean.booth.soundbox put BOX SONGS_DIR NAME kick_soft snare_soft ...
