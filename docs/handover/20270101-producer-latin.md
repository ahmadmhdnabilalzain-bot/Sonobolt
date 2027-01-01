# Producer, part "latin": played Latin percussion and figures (1 January 2027)

Branch `claude/producer-style-reggaeton-20270101` (the join merged in at a0dfd75e). Status: **implemented**, unit-tested,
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
- `producer/latin_judge.py`: 8 bars at 96 BPM under the drop melody of store song 66 (our transcription), beside the drums
  and master of the measured human remix.
- Already there from others and reused, not made again: maracas, conga slap, kit kick/clap/hat, rim, dembow snare (hits),
  nylon guitar, piano, brass stabs (instruments), sub (bass), timing and humanise tools (groove).

## Measured (the hook beat)
Montuno on the tres, a brass swell into bar 5 and a fall in bar 8. Master: peak over average 9.2 dB (remix 9.1); side
500-2000 Hz -11.3 dB. **-10.0 LUFS** for -8.5 asked: the limiter is at its 8 dB. Drums: peak over average 20.1 dB (remix
12.5), side 500-2000 Hz -11.2 dB (remix -11.4), 1-5 kHz 10 to 14 dB higher against their own level than the remix's, 63 Hz
6 dB lower; 16 of 26 third octaves more than 5 dB off in shape (14 without the Latin layer). The Latin tracks are 12 dB
under the whole. The checker says montuno, swell and fall may be masked. The reference is a house remix at 128 BPM split
from a finished record: a yardstick for fullness and width, not for a reggaeton rhythm.

## For the lead (files that are not mine)
1. `credits.py` knows only instruments and `hits.json`: `kit.*` and `latin.*` make `render` refuse the score, and
   `test_every_registered_sound_has_a_known_licence...` fails. Fix: a sound whose licence starts "own synth" or "CC0" owes
   nothing. The judge answers this itself for its own render until then.
2. After the join: `python -m djai.lean.producer.yardstick write`, so that `latin.*` (and others) are in the table.
3. `drum_judge.py --out` reads `got.mix.stereo`; `got.mix` is already the array.

## Not done
A recorded tres (ours is a stand-in), timbale roll recordings (rolls are single strokes), a recorded
conga slap beyond VCSL's finger stroke, more than one take of the low bell.
