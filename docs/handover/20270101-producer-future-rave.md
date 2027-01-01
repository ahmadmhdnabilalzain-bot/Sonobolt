# Producer, sixth style: future rave (1 January 2027)

Branch `claude/producer-style-reggaeton-20270101`. Status: **implemented**, unit-tested, **measured** on store songs 66 and 99;
nothing is **accepted by ear** (nobody has listened to any of it).

## What is there
- `producer/styles/future_rave.toml`, research in `docs/research/STYLE-FUTURE-RAVE.md`.
- `producer/examples/future_rave.json`: a worked example on the made song. `tests/test_lean_producer_examples.py` changed in
  two lines to know it (the set of examples, the range of `bass.reese`).
- `docs/research/future-rave-proof/s66-score.json`, `s99-score.json`: numbers only (bars, chords, tune names), made by a
  script outside the repository from each song's folder.

## Measured (after the lead's second round)
| | song 66 | song 99 |
|---|---|---|
| checker | 35 ok, 8 unsure, 0 fault, 1 not measured | 37 ok, 5 unsure, 0 fault, 2 not measured |
| master, -11 LUFS asked | -11.1, limiter 3.1 dB at most | -11.1, limiter 3.1 dB at most |
| drop peak over average | 9.1 and 9.4 dB | 9.0 and 9.3 dB |
| drop width above 500 Hz, side to mid (example -3 to -4) | -4.3, -4.4 dB | -3.8, -4.0 dB |

Song 66: drum attack in the drops 0.8 dB under the same mix unlimited (median of each beat's first 20 ms against the bar's
average), before the DJ kick was raised. Drops -10.2 to -10.5 dBFS RMS (example -8.4: the price of the attack), builds -14.9
and -15.9, the drop 5 dB over them (example 5 to 8). Width comes from the leads' own width and a short room, not from the
master. The checker's "unsure" lines: the second build reads under the sung part (meant: builds stand quieter), and the
build tool's climbing roll reads loose by 10 ms.

## Left over
- Kick, bass rhythm and lead are to be revised when the lead has split the example's first drop.
- Asked of their builders: a `future_rave` entry in `devices_presets.STYLES` and `voice_chain.STYLES` (house chains until then).
- The second drop differs from the first by 2.9 dB at most: brighter and wider only a little.
- No new synth sound was needed.
