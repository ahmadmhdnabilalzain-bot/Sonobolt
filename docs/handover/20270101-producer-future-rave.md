# Producer, sixth style: future rave (1 January 2027)

Branch `claude/producer-style-reggaeton-20270101`. Status: **implemented**, unit-tested, **measured** on store songs 66 and 99;
nothing is **accepted by ear** (nobody has listened to any of it).

## What is there
- `producer/styles/future_rave.toml`, research in `docs/research/STYLE-FUTURE-RAVE.md`.
- `producer/examples/future_rave.json`: a worked example on the made song. `tests/test_lean_producer_examples.py` changed in
  two lines to know it (the set of examples, the range of `bass.reese`).
- `docs/research/future-rave-proof/s66-score.json`, `s99-score.json`: bars, chords, tune names and the sub's notes, made by a
  script outside the repository from each song's folder; the lead tracks' written notes are left out, their count in
  their place (`notes_left_out`), so these files do not play as they stand.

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
- `devices_presets.STYLES` has no `future_rave` (the voice chain has): its master is the house one.
- `widen_then_alone` as the tool writes it fails the checker's build rule (two effects, its lows do not leave, the level
  falls in the last bar): told to its builder; our score mends it after the call.
- The second drop differs from the first by little (the higher lead layer only).
