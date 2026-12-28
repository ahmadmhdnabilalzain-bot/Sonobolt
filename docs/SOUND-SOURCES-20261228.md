# The DJ's box of drum hits: sources and licences (DJAI-632, read 28 Dec 2026)

The DJ asked for "some moments only": a small box of single soft drum hits. `booth/soundbox.py` names 20 files, each
pinned to a commit and a SHA-256, fetched when needed (5.4 MB). No audio is in Git. Nobody has listened to any of them.

Rule: CC0 or public domain only, stated by the maker on its own page, usable inside a paid product, sampled and altered,
also by an automated program. This is a reading of licence texts, not legal advice.

| Source (pinned commit) | Licence words, as read | Proof | What it gives |
|---|---|---|---|
| VCSL, Versilian Studios (`c1ea7bc`) | "This collection is under a Creative Commons 0 license. Essentially it's Public Domain- you can do whatever you want with these sounds (even make commercial software), no royalties, no credit, no special terms." | https://github.com/sgossner/VCSL/blob/master/README.md and LICENSE (CC0 1.0) | 10: claps, shakers, tambourine, darbuka dum and tek |
| Swirly Drums, Karoryfer (`c40dafe`) | `license`: "CC0 1.0 Universal" | https://github.com/sfzinstruments/karoryfer.swirly-drums/blob/main/license | 8: kick, snare, closed and open hat |
| Gogodze Phu Vol II, Karoryfer (`69a0274`) | `LICENSE`: "CC0 1.0 Universal". `readme.txt`: "you can do whatever you want with it ... Royalty-free for all commercial and non-commercial use. Copyright 2018 Karoryfer Lecolds." | https://github.com/sfzinstruments/karoryfer.gogodze-phu-vol-ii/blob/master/LICENSE | 2: side-stick |

**Flag, 10 of the 20 (both Karoryfer sets):** the CC0 file is in the library's own repository under the
`sfzinstruments` account. Karoryfer's own site and the sfzinstruments.github.io listing are blocked here, so the maker's
own web page was not read. Gogodze's readme also has a copyright line and says "Royalty-free"; it rests on the CC0 file.

**Left out:** Sonic Pi's samples (CC0 is stated by Sonic Pi, not by the recordings' makers, and freesound.org is blocked
here); 7 private scratch clips (same block; not wanted by the DJ either).

**Not in the box:** impacts, until the booth session says whether `macro.merge` already covers them; brush (no clean
recorded one); hand-drum slap and roll and the plucked note and stab (wanted by one of the DJ's two runs only); the held
tone (the booth can make it).

**What is measured beside each sound:** attack and loudest point (ms), body (to -12 dB) and tail (to -40 dB), loudness of
the loudest 400 ms, where the weight lies, whether a phone plays it, a note only where both strengths of an instrument
read the same one (the low darbuka only). Room and noise are **not** measured.

    PYTHONPATH=src python -m djai.lean.booth.soundbox fetch BOX
    PYTHONPATH=src python -m djai.lean.booth.soundbox put BOX SONGS_DIR NAME kick_soft rim_soft ...
