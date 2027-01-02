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

## Measured (after the split reading of the example's first drop)
| | song 66 | song 99 | example |
|---|---|---|---|
| checker | 35 ok, 8 unsure, 0 fault, 1 not measured | 36 ok, 6 unsure, 0 fault, 2 not measured | |
| master, -11 LUFS asked | -11.1, limiter 5.1 dB at most | -11.1, limiter 6.3 dB at most | |
| drop peak over average | 10.1 dB | 10.0 dB | 8.9 dB |
| drop width above 500 Hz, side to mid | -3.1 dB | -3.0 dB | -3 to -4 dB |
| drop level, RMS | -11.2 dBFS | -11.1 dBFS | -8.4 dBFS |

Song 66, drop stems against the split's figures (an earlier render of the same balance, before the low lead layer): lead
-10.2, bass -15.0, drums -18.5 (example -10.4, -14.4, -19.9). Drum attack: the limiter takes 0.4 dB *less* at the beats'
onsets than over the drop as a whole (against the same mix unlimited), though it peaks at 5 to 6 dB between them; the master's
own advisory still calls that unclean. The drop is a lead on every sixteenth made of the song's tune notes (rave lead, a
lower saw layer for body, a higher one in the second drop), pumped by the kick, over wide pumped chords and a sub that
swells off the beat; kick with a hat as its top, a backbeat, nothing else.

## Left over
- The checker's tone line: 4 dB over the four released remixes at 2 to 5 kHz, 5 to 7 dB under at 31 to 126 Hz.
- The drop is 2.7 dB quieter than the example: the price of keeping the hits.
- Asked of their builders: a `future_rave` entry in `devices_presets.STYLES` and `voice_chain.STYLES` (house chains until then).
- The second drop differs from the first by little (the higher layer only).
