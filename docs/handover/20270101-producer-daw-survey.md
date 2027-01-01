# Producer part: the DAW survey and the writing tools (1 January 2027)

Branch `claude/producer-daw-survey-20270101`. Files: `docs/research/DAW-SURVEY.md`, `src/djai/lean/producer/pattern_tools.py`,
`tests/test_lean_producer_pattern_tools.py`, this page; and `producer/value_moves.py` with its test and page
`20270101-producer-value-moves.md` (a proposal to the lead). State: **built** and **measured** as below; not merged; nothing heard.

## What it does
- The survey: what FL Studio, Ableton Live and Logic Pro give a remixer, area by area, and a ranked table of what we lack.
- `pattern_tools`: 23 functions over the score's forms: note clips, clips of hits, patterns (bars of 16, 12, 24, 32) and chords. The lead's
  score of commit 1282929 is merged into this branch. The agent gets them from `TOOLS` (name to function) and
  their descriptions from `manual()` (about 7,000 characters). Wrong input raises `ValueError` with words the producer can act on.

| Need | Functions |
| ---- | --------- |
| Chords | `voice_chord` (close, open, drop2, spread; least movement), `chords_clip` |
| Bass | `bass_follow` (your rhythm, degrees 1 3 5 7 8, leading note) |
| Piano roll | `arpeggio`, `strum`, `humanise`, `half_time`, `double_time`, `transpose`, `snap` |
| Drums | `fill` (also `fast`: thirty-seconds), `drop_hits`, `ghost_notes`, `ratchet` (gives a clip of hits), `roll` (speeds up, climbs), `flam`, `open_hats`, `hat_tracks` (choke group), `euclid` |
| Voice | `sung` (song words to remix bars), `gaps`, `answer` |
| Check | `clashes` (notes against chords, in cents) |

The agent is not wired to them yet: `agent.py`/`brief.py` belong to another part.

## How it was measured
- `pytest tests/test_lean_producer_pattern_tools.py`: 54 tests, about 1 s. Notes, hits and patterns are put into a score and passed through
  `score.check` with stand-in sounds.
- A random run (not in the repository): 2,000 to 3,000 seeds through the writing functions, hits, rolls, flams and mixed bar lengths included; every result
  passed `score.check` (the stand-in sound's range was left wide).
- Three songs by store number (123, 69, 40), parts from the private release, folder made with `booth.deck` (`sections=False, mend=False`),
  chords read per beat with `music.chords`. The audio was deleted afterwards. The songs were run before the new score forms came in;
  the measured functions then gave identical results to the present ones on 12,000 random comparisons.

| Song | 123 | 69 | 40 |
| ---- | --- | -- | -- |
| Chord changes read | 145 | 139 | 101 |
| Semitones a voice moves per change, close voicing, led | 1.31 | 1.39 | 1.33 |
| Same, each chord voiced alone | 1.59 | 1.85 | 1.35 |
| Same, plain root position | 3.91 | 3.86 | 3.61 |
| Bass from `bass_follow`: notes, of them reported by `clashes` | 596, 0 | 612, 0 | 771, 0 |
| Singer's own held notes reported by `clashes` | 30 of 128 | 51 of 132 | 39 of 160 |
| Share of bars with the voice sounding (from its level) | 0.74 | 0.85 | 0.62 |
| Bass notes left after `answer` | 144 of 596 | 61 of 612 | 287 of 771 |

## Limits
- The numbers say the lines are playable and that voices move little. They cannot say any of it sounds good: nobody has heard it.
- The chords are a machine reading, so "clashes" on the singer mixes wrong chords, wrong pitch reading and real tensions. No split was made.
- Voice phrases in the measurement came from the level of the voice part, not from word times (those folders had none). Bleed in the
  part would make the share too high.
- `bass_follow` without `approach` uses chord notes only, so zero clashes is by construction. The approach notes were too short to be read.
- `spread` leads voices badly (3.5 to 4 semitones): root and fifth jump with the chord, which is what a wide pad does.
- `humanise` moves drum hits in time only in a clip of hits, not in a pattern. `double_time` refuses a sixteenth bar beside a triplet bar.
- `answer` is for hooks, stabs and percussion, not for bass or kick (see the last row above).
- The survey was made from search text, not opened manual pages (the makers' sites are blocked here). Memory-only facts are marked.

## For the lead
1. The top of the survey's table, for the builders: rolls and hits, strips, glide, choke, duck shape, groove and buses are now in the
   score and wait for the renderer and the sounds. Not in anyone's list yet: formants kept when the voice is pitched (rank 6) and a list
   of onsets to cut chops on (rank 7).
2. The ceiling question is settled (DJAI-692: -1 dBTP for a remix).
3. Moving an instrument's value over bars: read `20270101-producer-value-moves.md` and apply its patch if you want it.

## Choices made on the way
- Names say the direction: strum is `low_first`/`high_first`, not "down"/"up". Quarter tones are written from the note above (`E4-50`).
- Scales come from `booth/mode.py` (maqamat) with the Western modes added; chord shapes extend `generative/leadsheet`.
