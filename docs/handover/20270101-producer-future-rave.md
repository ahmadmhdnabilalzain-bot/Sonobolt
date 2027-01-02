# Producer, sixth style: future rave (1 January 2027)

Branch `claude/producer-style-reggaeton-20270101`. Status: **implemented**, unit-tested, **measured** on store songs 66 and 99;
nothing is **accepted by ear** (nobody has listened to any of it).

## What is there
- `producer/styles/future_rave.toml`, research in `docs/research/STYLE-FUTURE-RAVE.md`.
- `producer/examples/future_rave.json`: a worked example on the made song. `tests/test_lean_producer_examples.py` changed in
  two lines to know it (the set of examples, the range of `bass.reese`).
- The scores made for store songs are not in the repository (the repository is public; the lead's word of 1 January): the
  tables below are what is kept. The lead lines of the drops take their pitches from the song's own tune (66 the played
  figure, 99 the sung tune), set on sixteenths.

## Measured (drop turned back after the lead's correction; train 2 merged at f0b3066b)
| | song 66 | song 99 |
|---|---|---|
| checker | 44 ok, 11 unsure, 0 fault, 3 not measured | 43 ok, 12 unsure, 0 fault, 3 not measured |
| master (loudest 8 bars, -11 LUFS asked) | -11.0, no limiting | -11.0, no limiting |
| drop peak over average | 9.1 to 9.5 dB | 8.7 to 9.2 dB |
| drop width above 500 Hz, side to mid | -3.4 to -4.5 dB | -3.5 to -4.3 dB |

The drops stay on the home chord (our choice): the kick tail is then the third of it, Bb at 58 Hz, and held by every drop
bar. The kick's click reads 1 to 2 dB weak at 2 to 6 kHz ("unsure"). The tone line reads too little at 25 to 50 Hz against
four released remixes (song 66 by up to 13 dB): the bass keeps to 58 to 73 Hz as the example's does.

## Left over
- The desk has a `future_rave` master entry; chains of its own for the roles were asked for and not answered.
- `widen_then_alone` as the tool writes it fails the checker's build rule (two effects, its lows do not leave, the level
  falls in the last bar): told to its builder; our score mends it after the call.
- The second drop differs from the first by little (the higher lead layer only).

## Second round (2 January 2027): the shared bass and kick

The drops and sung parts now take the bass line tool ("rolling" shape in the drops, none in the builds), the kick is
`kit.club_kick` set by `kick_choice`, the wide chords are 4 dB up and the drum group dips 2.5 dB at 60 Hz.

| | song 66 | song 99 |
|---|---|---|
| checker | 53 ok, 6 unsure, 0 fault, 3 not measured | 54 ok, 5 unsure, 0 fault, 3 not measured |
| master (loudest 8 bars) | -11.0 LUFS, no limiting | -11.0 LUFS, no limiting |
| drop peak over average | 10.8 to 11.2 dB | 10.7 to 11.1 dB |

The drops' third octaves, dB against the whole drop (bars 41 to 56 and 81 to 104 together; "before" is the round-one
score rendered on the same code):

| Hz | 31.5 | 40 | 50 | 63 | 80 | 100 | 125 |
|---|---|---|---|---|---|---|---|
| 66 before | -43.8 | -36.5 | -16.4 | -5.1 | -7.1 | -14.6 | -17.3 |
| 66 after | -36.8 | -18.6 | -9.5 | -5.9 | -12.3 | -15.5 | -12.8 |
| 99 before | -40.1 | -28.7 | -5.5 | -5.7 | -15.2 | -16.8 | -17.6 |
| 99 after | -36.5 | -25.7 | -8.1 | -7.6 | -12.0 | -14.0 | -13.8 |

Read with care: under 45 Hz there is still almost nothing; the line's notes lie at 41 to 78 Hz and the kick is cut there.
The checker's tone line no longer flags it. `bass_line` and the chords differ from the round-one score too, so the table is
the sum of the changes. The generator stays outside the repository.

## Third round (2 January): the build proposer, the gate's rules, -9 LUFS, songs 66, 99 and 100

Both builds of each song come from the build proposer. Master asks -9 LUFS, the drum group is clipped by 2 dB at most, the
kick click is harder, the lead ducks 9 dB, the chords and lead are lifted at 500 to 800 Hz, a hat marks the second drop.
The generator outside the repository wrote all three with the same settings (only each song's sung bars differ).

| | song 66 | song 99 | song 100 |
|---|---|---|---|
| checks: ok / unsure / fault / not measured | 55 / 4 / 0 / 3 | 55 / 4 / 0 / 3 | 54 / 4 / 1 / 3 |
| gate: pass / fault / remark | 18 / 0 / 1 | 18 / 0 / 1 | 18 / 0 / 1 |
| loudest 8 bars | -9.0 LUFS | -9.0 LUFS | -9.0 LUFS |
| true peak | -1.0 dBTP | -1.0 dBTP | -1.0 dBTP |
| attack | 7.2 dB, 7.5 dB | 7.8 dB, 8.0 dB | 7.4 dB, 7.3 dB |
| peak over average | 9.93 | 10.16 | 9.91 |
| kick | body 57 Hz, click -20 dB | body 55 Hz, click -18 dB | body 57 Hz, click -20 dB |
| the builds | drop 1: -4 dB under the drop, lows gone 11 bars, last bar falls 9 dB; drop 2: -6 dB under the drop, lows gone 8 bars, last bar falls 4 dB | drop 1: -3 dB under the drop, lows gone 8 bars, last bar falls 8 dB; drop 2: -3 dB under the drop, lows gone 1 bars, last bar falls 1 dB | drop 1: -4 dB under the drop, lows gone 8 bars, last bar falls 7 dB; drop 2: -4 dB under the drop, lows gone 8 bars, last bar falls 1 dB |

Left: song 100, `tone`: 800 Hz about 1 dB under the releases' band in the second drop.
The gate's one remark on each is the build row (within its limit, worth a look). Nobody has heard any of it.
