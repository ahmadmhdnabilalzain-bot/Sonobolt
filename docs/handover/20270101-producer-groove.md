# Producer: the groove maker (1 January 2027, DJAI-683)

**State: implemented and measured on one song. Nobody has heard any of it.**

## What it is

`src/djai/lean/producer/groove_maker.py`, with its data in `groove_gmd.json`: bars cut from the Groove MIDI Dataset
(Google Magenta, CC BY 4.0) and kept as numbers (900 beat bars, 259 fill bars). The sources looked at, and why each was
taken or refused, are in `docs/research/producer/MIDI-SOURCES.md`.

The agent calls it through `pattern_tools`:

| tool | gives |
|---|---|
| `drum_groove(style, from_bar, to_bar, bars, busy, different, melody, voice, seed)` | hats, open hat, percussion and ghost strokes as score tracks; never kick or clap |
| `drum_feel(clip, role, style, bpm, amount, seed)` | a drummer's timing and accents laid over a pattern (kick and clap move little) |
| `drum_fill(style, bar, beats, energy, seed)` | the end of a played fill, growing into the next downbeat |
| `cross_rhythm(pulses, beats, bars)` | 3 over 4, 5 over 4, walking figures |

The credit line is added to a remix's credits when a track or play carries the `why` mark these tools write. A score that
drops that mark loses the line: keep it.

## Measured

Eight bars at 128 BPM under the two-bar hook of store song 66, through `drum_judge`'s bus and measures, beside the
passage of the human remix in `remix-parts.json`. Tracks carry the kit's suggested levels.

| beat | third-octave bands (50 Hz up) more than 5 dB off in shape, of 25 | mean distance, dB | peak over average, dB |
|---|---|---|---|
| hats written by hand in the judge | 9 | 3.87 | 11.9 |
| groove maker, seeds 1, 2, 3 | 5, 7, 6 | 3.30, 3.55, 3.41 | 11.9, 11.6, 11.6 |
| the remix's drums | | | 12.5 |

This is tonal balance and punch only: it cannot tell whether a groove feels played or sounds good. One song, one style
(club). The drums' side figures under 500 Hz are far from the remix's in both beats (the kit is nearly mono there).

Counted from the written scores, 20 seeds each, all six styles:

- `busy` 0, 0.5, 1 gives about 4.5, 9 and 10 to 15 hat hits a bar; 20 of 20 seeds give different hat lines.
- Hats sit off the grid by a middle 8 to 11 ms, nine in ten under 21 to 32 ms; velocities span 0.24 to 0.75.
- With the hook given, `fit` rises (club 0.59 to 0.74). `fit` is also what the choice is made by, so this shows the choice
  works, not that the result is better.

The voice's busy steps are used in the choice but were tested only in unit tests: song 66's deck holds no words.

## Limits

- The dataset has no club, house, amapiano or Gulf drumming. Which of its styles stand for ours is my judgement
  (`FAMILIES`): dance, pop and funk for club; Latin and Afro-Cuban for khaleeji. Regional figures stay in `rhythms.py` and
  `latin_patterns.py`.
- `played` is not for figures already timed by hand.
- The takes are at many tempos; timing is kept in sixteenths, so it scales with tempo.

## Open

- On join `dffb923d` all producer tests: 11 failed and 3 errors, the same names with and without this work (delivery 8 and
  the 3 errors, agent 1, ears 1, yardstick 1); 1,494 passed, 39 skipped.
- `credits.py` gained the feel's credit line (`_played_feel`).
- Next: the other styles measured under a song as club was; the bass line in the choice of groove; the owner's ear.
