# One yardstick for every sound (1 January 2027)

**State: implemented and measured on all 221 sounds, packs fetched. Nothing was heard: a sound that passes may still sound bad.**

Files: `src/djai/lean/producer/yardstick.py` (the measuring), `sound_yardstick.json` beside it (per sound `level_db`, `onset_ms`, `slow`; per role
its level), `docs/research/producer/SOUNDS.md` (the table), `tests/test_lean_producer_sound_yardstick.py` (26 s here, 18 s without packs).

After a sound is changed or added: `PYTHONPATH=src /opt/djai/bin/python -m djai.lean.producer.yardstick write` (about two minutes). The test fails
for a sound that is not in the table or whose level moved by over 2 dB since it was written.

## Findings
Read on the join with the hits fixes (226 sounds).
- **Level.** As built, sounds of one role differ widely (the table's headings give each role's range), mostly by builder. **This does not reach
  the mix balance**: the renderer measures every track and sets it to its role's level. It does reach whatever depends on the raw level, such as a
  saturating device in a strip. `level_db` evens it out, if the renderer wants it.
- **Onset.** 27 sounds strike more than 15 ms late: claps and shakers whose main burst follows an audible first one, bowed and blown instruments.
  The renderer can start them early by `onset_ms` (not those marked `slow`). Nothing reads the file yet.
- **A lead-in at time zero is lost.** Recorded instruments begin a swell ahead of the beat; the renderer makes each track with its first note at
  time 0, where there is no room for it, so the first note of every stretch starts part-way into its swell.
- **Pitch and octave.** One sound is off by more than 20 cents: `strings.violin`'s top note, 23 to 30 cents flat as it sustains. No octave errors.
- **Velocity.** Every sound gains at least 10 dB from velocity 0.3 to 1.0.
- **Dirt.** `hat.open` and `hit.frame_hand` still ring where their audio ends; three instruments pass 0 dBFS by 3 to 13 dB.
- **Fixed since the first reading:** rumble under 10 Hz and wide low end in the recorded hits (by their builder); my own basses' tails.

## How it measures, and what it cannot tell
The definitions head the table. Loudness is BS.1770, which undercounts deep bass and short clicks against ears in a club. A drum is timed as
`checks` times a drum track (steepest rise), on the analytic envelope, and at its start when it is within 3 dB of its loudest in 10 ms. The first
version took the plain 3 ms envelope and read kicks and congas that were loud at once as 26 to 48 ms late (found by the hits builder). `checks`
still reads them that way. Where a recording has two strikes of nearly equal weight the rule picks the first. A pitched sound is timed at
half its peak, which is not a model of where a listener hears the beat. "Early" is a strike over 15 ms ahead; a soft swell before a beat that
lands on time is not one. Pitch is the middle of the first six partials of four notes (a choir's or section's spread counts as one note); a wrong octave
is read from which harmonics are there, so a sound with a strong sub-octave by design would be flagged. Each sound is measured at its usual settings
only. Clicks are looked for where a key goes up and where the audio ends, not inside a note.

The allowed differences and who was told are in the test (`REPORTED`).
