# Free sounds for the DJ: sources, licences, what is on the shelf (DJAI-632, read 28 Dec 2026)

Rule: CC0 or public domain only, stated by the maker of the recording on its own page, usable inside a paid product,
sampled and altered, also by an automated program. Read from a cloud workspace whose network blocks several sites; what
could not be read is said so. This is a reading of licence texts, not legal advice.

## On the shelf: 980 sounds

| Source (pinned commit) | Licence words, as read | Proof read today | What it gives |
|---|---|---|---|
| VCSL, Versilian Studios (`c1ea7bc`) | "This collection is under a Creative Commons 0 license. Essentially it's Public Domain- you can do whatever you want with these sounds (even make commercial software), no royalties, no credit, no special terms." | https://github.com/sgossner/VCSL/blob/master/README.md and its LICENSE (CC0 1.0) | 441: hand and orchestral percussion 201, toms 55, conga 33, shakers 33, crashes 27, bongo 24, rolls 20, snares 17, claps 10, risers 7, ride 5, reverses 5, impacts 4 |
| Swirly Drums, Karoryfer (`c40dafe`) | `license` file: "CC0 1.0 Universal" | https://github.com/sfzinstruments/karoryfer.swirly-drums/blob/main/license | 131: open hats 20, crashes 20, toms 20, percussion 16, closed hats 12, rolls 12, snares 9, bongo 8, kicks 6, ride 4, reverses 4 |
| Big Rusty Drums, Karoryfer (`f07ce00`) | `LICENSE`: "CC0 1.0 Universal" | https://github.com/sfzinstruments/karoryfer.big-rusty-drums/blob/master/LICENSE | 111: crashes 46, closed hats 24, ride 17, open hats 14, reverses 7, percussion 3 |
| Gogodze Phu Vol II, Karoryfer (`69a0274`) | `LICENSE`: "CC0 1.0 Universal". `readme.txt`: "you can do whatever you want with it ... Royalty-free for all commercial and non-commercial use. Copyright 2018 Karoryfer Lecolds." | https://github.com/sfzinstruments/karoryfer.gogodze-phu-vol-ii/blob/master/LICENSE | 48: toms 12, closed hats 11, open hats 11, snares 6, kicks 3, percussion 3, rolls 2 |
| Our own synthesis (`djai.lean.sounds`) | made from seeded noise and oscillators; no recording used | `src/djai/lean/sounds.py` | 249: risers 68, sweeps 54, kicks 20, downlifters 16, vocal chops 15, rolls 12, claps 11, percussion 11, reverses 10, vinyl-scratch imitations 7, hats 10, impacts 6, snares 6, shakers 3 |

**Flag on the three Karoryfer sets:** the CC0 file is in the library's own repository under the `sfzinstruments`
account. Karoryfer's own site (karoryfer.com) and the sfzinstruments.github.io listing could not be reached, so the
maker's own web page was not read. Gogodze's readme also carries a copyright line and says "Royalty-free", which alone
would not be enough; it rests on the CC0 file. Dropping all three leaves 690.

## Left out

| Source | Why |
|---|---|
| Sonic Pi samples (on the old library) | CC0 is stated by Sonic Pi, not by the makers: its README says most come from freesound.org uploaders, whose pages cannot be read from here. Comes back if freesound.org is allowed and each page is read. |
| 7 private scratch clips (Bronxio, Freesound) | CC0 was recorded on 10 Nov (`docs/research/scratching/SAMPLE-SOURCES.md`); freesound.org cannot be read today. They are pre-scratched loops taken as references, not raw material. The release's eighth file is their manifest. |
| Everything SAMPLE-SOURCES and SOUND-LIBRARY already refuse | unchanged |

## Weeded out (limits set by hand, nobody has listened)

18 flat-topped (clipped), 16 hits that never die away, 67 near-copies (round robins and velocity layers). A silent file
would be dropped; none was. Noise inside a sound is **not** measured: nothing here says a file is clean of hiss.

## Using it

    export PYTHONPATH=src
    python -m djai.lean.sounds fetch RAW && mv RAW/sonic-pi ELSEWHERE && python -m djai.lean.sounds synth RAW
    python -m djai.lean.sounds build RAW LIB                 # 738 MB; RAW can go afterwards
    python -m djai.lean.booth.freesounds index LIB           # about 6 minutes
    python -m djai.lean.booth.freesounds list LIB [--kind K] [--words W] [--max-s S] [--bright|--dark]
    python -m djai.lean.booth.freesounds put LIB SONGS_DIR NAME ID ...      # a bank folder, through booth/bank.py

A note is named only for drums, percussion and vocal chops, and only where one is held (141 of 980). Sound ids are
numbered by kind at indexing time: index the same library to get the same ids.

## Gaps

No recorded talking drum, shekere or udu; djembe is very thin. No recorded vocals at all (chops are synthetic; MC shouts
are excluded by DJAI-155). No real turntable scratch or vinyl noise. No sampled 808/909 kit. Few impacts (10). No
recorded air horn or siren (`booth/bank.py --made` has plain synthetic ones). Kicks are few for a DJ (29).
