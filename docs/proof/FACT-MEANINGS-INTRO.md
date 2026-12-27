# What the facts about a candidate intro mean

Taken from the code's own definitions (`file_check.py`, `groove_build.py`, `groove_loop.py`, `grid_view.py`,
`stem_clean.py`), not from any song's verdict.

- **Checks of a built file** measure the intro as it would be delivered. **Loop-stage readings** are taken from the song's
  source bars while candidates are ranked, before anything is built; a candidate not built has only these.
- **Voice, built file (`intro_vocal`)**: what the vocal stem explains of each intro bar, in dB under the intro, the pickup into
  verse 1 left out. It passes at -20 dB or lower; -60 means none found. It cannot see a voice the separator missed.
- **Voice, loop-stage reading**: the same kind of figure for the source bars BEFORE voice is removed or replaced. A high
  value says voice has to be removed if these bars are used, not that the built intro carries it.
- **Phrase, built file (`intro_phrase`)**: whether the intro's chord cycle sits where the song's does at the switch. Calibrated on
  40 reference intros: 72 of 75 judged files moved by one to three bars were caught, 0 and 1 were flagged falsely. Not judged
  when the bass notes cannot tell.
- **Phrase, loop-stage reading (`phrase_ok`)**: a rougher chord comparison used to rank candidates. No calibration is recorded.
  Where it disagrees with `intro_phrase`, the file's check is the better evidence.
- **The song's own opening running into verse 1 without a cut**: the bars are in the song's own order up to the entry, so their
  phrase position is the song's own, unless bars are repeated to fill eight.
- **Switch timing (`switch_timing`, `grid_switch`)**: whether the drum hits after the switch sit where the intro's did.
- **Not judged**: the measurement could not be taken (for the switch: no comparable drum attacks, or another kind of hit after
  it). It is not a pass and not a fault, and by itself no evidence against an intro. A listener or another check has to cover it.
- **A bar played twice in a row**: how the eight bars were filled from fewer bars. A fact about the arrangement, not a check.
- **The engine's cost**: its ranking number, lower preferred. It is not a measure of quality on any scale of its own.
