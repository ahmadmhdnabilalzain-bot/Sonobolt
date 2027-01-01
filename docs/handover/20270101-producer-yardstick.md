# One yardstick for every sound (1 January 2027)

**State: implemented and measured on all 221 sounds, packs fetched. Nothing was heard: a sound that passes may still sound bad.**

Files: `src/djai/lean/producer/yardstick.py` (the measuring), `sound_yardstick.json` beside it (per sound `level_db`, `onset_ms`, `slow`; per role
its level), `docs/research/producer/SOUNDS.md` (the table), `tests/test_lean_producer_sound_yardstick.py` (26 s here, 18 s without packs).

After a sound is changed or added: `PYTHONPATH=src /opt/djai/bin/python -m djai.lean.producer.yardstick write` (about two minutes). The test fails
for a sound that is not in the table or whose level moved by over 2 dB since it was written.

## Findings
- **Level.** As built, sounds of one role differ by 3 dB (bass) to 16 dB (percussion, snare, hats), mostly by builder: synth leads and chords sit
  about 8 dB under the recorded ones. **This does not reach the mix balance**: the renderer measures every track and sets it to its role's level.
  It does reach whatever depends on the raw level, such as a saturating device in a strip. `level_db` evens it out, if the renderer wants it.
- **Onset.** 36 sounds strike more than 15 ms late: claps whose loud burst follows the first (27 to 39 ms), recorded shakers and congas, bowed and
  blown instruments. The renderer can start them early by `onset_ms` (not those marked `slow`). Nothing reads the file yet.
- **Pitch and octave.** Every pitched sound is within 20 cents of what was asked, quarter tones included, and none is an octave off.
- **Velocity.** Every sound gains at least 10 dB from velocity 0.3 to 1.0.
- **Dirt.** Offset or rumble under 10 Hz in 7 recorded hits, side signal below 120 Hz in 5, `hat.open` cut off at -36 dB, `stab.noise` 48 dB under
  its peak before its start, four instruments past 0 dBFS.
- **Speed.** Four minutes of a usual part: all under 20 s one at a time (`bell.fm` 18 s, and 21 s with all cores busy).
- My own basses ended on what their DC filter still held (-29 dB, `sub`, `slap`, `wobble`, `fm`): fixed, a free note now settles over 40 ms.

## How it measures, and what it cannot tell
The definitions head the table. Loudness is BS.1770, which undercounts deep bass and short clicks against ears in a club. A drum is timed as
`checks` times a drum track (steepest rise), on the analytic envelope, and at its start when it is within 3 dB of its loudest in 10 ms. The first
version took the plain 3 ms envelope and read kicks and congas that were loud at once as 26 to 48 ms late (found by the hits builder). `checks`
still reads them that way. Where a recording has two strikes of nearly equal weight the rule picks the first. A pitched sound is timed at
half its peak, which is not a model of where a listener hears the beat. Pitch is the middle of the first six partials of four notes; a wrong octave
is read from which harmonics are there, so a sound with a strong sub-octave by design would be flagged. Each sound is measured at its usual settings
only. Clicks are looked for where a key goes up and where the audio ends, not inside a note.

The allowed differences and who was told are in the test (`REPORTED`).
