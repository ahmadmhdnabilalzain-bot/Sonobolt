# Producer, sixth style: future rave (1 January 2027)

Branch `claude/producer-style-reggaeton-20270101`. Status: **implemented**, unit-tested, **measured** on store songs 66 and 99;
nothing is **accepted by ear** (nobody has listened to any of it).

## What is there
- `producer/styles/future_rave.toml`, research in `docs/research/STYLE-FUTURE-RAVE.md`.
- `producer/examples/future_rave.json`: a worked example on the made song. `tests/test_lean_producer_examples.py` changed in
  two lines to know it (the set of examples, the range of `bass.reese`).
- `docs/research/future-rave-proof/s66-score.json`, `s99-score.json`: numbers only (bars, chords, tune names), made by a
  script outside the repository from each song's folder.

## Measured
| | song 66 | song 99 |
|---|---|---|
| checker | 38 ok, 5 unsure, 0 fault, 1 not measured | 39 ok, 3 unsure, 0 fault, 2 not measured |
| master, -8.5 LUFS asked | -9.2, limiter full at 8 dB | -9.3, limiter full at 8 dB |

Song 66's sections against the lead's figures for the owner's example (RMS dBFS): drops -9.2 to -9.6 (example -8.4), sung
parts -10.4 (-10 to -12), builds -12 and -13.3 (-13 to -14.5). Drops are narrower above 500 Hz (-6.6 dB side to mid, example
-3 to -4). The second drop differs from the first by 2.8 dB at most: brighter and wider only a little.

## Left over
- Kick, bass rhythm and lead are to be revised when the lead has split the example's first drop.
- `devices_presets.STYLES` and `voice_chain.STYLES` have no `future_rave`: its master and group chains are the house ones.
- The limiter is at its limit: the drops are not as dense as the example's (peak over average 8.1 dB against 8.9 is already
  below it, so the loudness short of -8.5 comes from the spectrum, not from the peaks).
- No new synth sound was needed.
