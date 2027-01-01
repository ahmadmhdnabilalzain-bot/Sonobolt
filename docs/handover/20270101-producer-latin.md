# Producer, part "latin": played Latin percussion and figures (1 January 2027)

Branch `claude/producer-style-reggaeton-20270101` (the join merged in at ca5d832d). Status: **implemented**, unit-tested,
**measured** in one beat; nothing is **accepted by ear** (nobody has listened to any of it).

## What is there
- `producer/sounds_latin.py`: one "drum" sound a stroke, `latin.timbale_high|low|shell|rim`, `latin.bell` (mambo bell),
  `latin.bell_low|bell_low_muted` (bongo bell), `latin.guiro_long|short`, `latin.conga_open|muted`, `latin.bongo_high|low`
  and their `_muted`, `latin.clave`. Velocity layers and round robin; `tune`, `decay`. The timbale shell and rim are made
  (modal synthesis): we found no free recording of them.
- Same module, "notes" sounds: `latin.brass_fall` (recorded trombone fall with a glided trumpet), `latin.brass_swell`
  (trumpet and trombone sustains growing louder and brighter), `latin.tres` (a stand-in: the recorded steel guitar as double
  strings). All three pass the shared yardstick's note checks. `pack_latin_brass.json`: 62 files, 71 MB, VSCO 2 CE, CC0.
- `pack_latin_virtuosity.json`, `pack_latin_vcsl.json`: 219 files, about 36 MB, pinned by SHA-256. Both CC0, read at their
  source: Virtuosity Drums' LICENSE file (CC0 1.0), VCSL's readme.
  `python -m djai.lean.producer.packs fetch latin-virtuosity latin-vcsl latin-brass inst_shiny`.
- `producer/latin_patterns.py`: tumbao, martillo, cascara, bongo bell, mambo bell, guiro, maracas, son and rumba clave,
  dembow snare stack, two timbale fills, and `montuno(chords)` which anticipates the next chord. Which grids are sourced
  and which are our reading is in the module's head.
- `producer/latin_judge.py SONG_FOLDER_66`: 8 bars at 96 BPM under store song 66's own hook as the studio reads it (four
  sung bars, B-flat 3 to G4, over Eb Gm Cm Gm), beside the drums and master of the measured human remix.
- The mix of the drum group is data in `latin_patterns` (`GROUP`, `GROUP_DB`, `ROOM_DB`, stroke strips and levels): each
  stroke darkened at its source, then EQ, compressor, soft saturation, a clip 5 dB under the group's peaks, a short room.
- `latin_patterns.clear_of(figure, lead)` moves a montuno by octaves out of a melody's register and leaves out strokes on
  the melody's note starts.
- Already there from others and reused, not made again: maracas, conga slap, kit kick/clap/hat, rim, dembow snare (hits),
  nylon guitar, piano, brass stabs (instruments), sub (bass), timing and humanise tools (groove).

## Measured (the hook beat)
| | now | before the group work | remix |
|---|---|---|---|
| drums, peak over average | 11.8 dB | 20.1 dB | 12.5 dB |
| third octaves from 63 Hz more than 5 dB off in shape | 0 (one at +5, 4032 Hz) | 16 | |
| drums against the whole | -4.0 dB | -3.0 dB | -4.0 dB |
| drum side 500-2000 Hz | -9.8 dB | -11.2 dB | -11.4 dB |
| master loudness (-8.5 asked) | reached, limiter 6.0 dB | -10.0, limiter full at 8 | |

The master now says attacks are not clean past 3 dB of limiting: at -8.5 LUFS this beat takes 6. The kick is clipped at
-4 dB under its own peak before the group, which took about 0.8 dB off that.

The montuno and the hook are no longer flagged as masked; the brass swell is still flagged in bar 5. Numbers of the "before"
column counted the tres and brass into the drum part, a fault of the judge since corrected. The drums' width under 120 to
500 Hz and above 2 kHz still differs from the remix's (its highs are far wider). The reference is a house remix at 128 BPM
split from a finished record; its drum part is mostly kick, and matching its tone made our hats, clap and hand percussion
much quieter than they were. Whether that reads as fuller or as dull only an ear can say.

## For the lead (files that are not mine)
1. At ca5d832d `credits.py` calls `sounds_kits.files`, which a merge dropped from `sounds_kits.py`: **every score with a
   `kit.*` sound fails to render**, and three tests of `test_lean_producer_credits.py` fail. The function is in 29a65c78.
   My re-measurement stood the function in from a scratch script; nothing of it is committed.
2. `python -m djai.lean.producer.yardstick write`: `latin.*` and `keys.*` are not in the table, so its test fails.

## Not done
A recorded tres (ours is a stand-in), timbale roll recordings (rolls are single strokes), a recorded
conga slap beyond VCSL's finger stroke, more than one take of the low bell.
