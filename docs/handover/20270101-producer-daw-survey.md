# Producer part: the DAW survey and the writing tools (1 January 2027)

Branch `claude/producer-daw-survey-20270101`. Files: `docs/research/DAW-SURVEY.md`, `src/djai/lean/producer/pattern_tools.py`,
`tests/test_lean_producer_pattern_tools.py`, this page. State: **built** and **measured** as below; not merged; nothing heard.

## What it does
- The survey: what FL Studio, Ableton Live and Logic Pro give a remixer, area by area, and a ranked table of what we lack.
- `pattern_tools`: 19 functions over the score's clip, pattern and chord forms. The agent gets them from `TOOLS` (name to function) and
  their descriptions from `manual()` (about 7,000 characters). Wrong input raises `ValueError` with words the producer can act on.

| Need | Functions |
| ---- | --------- |
| Chords | `voice_chord` (close, open, drop2, spread; least movement), `chords_clip` |
| Bass | `bass_follow` (your rhythm, degrees 1 3 5 7 8, leading note) |
| Piano roll | `arpeggio`, `strum`, `humanise`, `half_time`, `double_time`, `transpose`, `snap` |
| Drums | `fill`, `drop_hits`, `ghost_notes`, `ratchet`, `euclid` |
| Voice | `sung` (song words to remix bars), `gaps`, `answer` |
| Check | `clashes` (notes against chords, in cents) |

The agent is not wired to them yet: `agent.py`/`brief.py` belong to another part.

## How it was measured
- `pytest tests/test_lean_producer_pattern_tools.py`: 45 tests, about 1 s. Notes and patterns are put into a score and passed through
  `score.check` with stand-in sounds.
- A random run (not in the repository): 3,000 seeds through the writing functions after the last change of range rules, and 800 after
  the last change of all; every result passed `score.check` (the stand-in sound's range was left wide).
- Three songs by store number (123, 69, 40), parts from the private release, folder made with `booth.deck` (`sections=False, mend=False`),
  chords read per beat with `music.chords`. The audio was deleted afterwards.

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
- Drum patterns have sixteenths only, so `ratchet` and rolls cannot be faster; `humanise` cannot move a drum hit in time.
- `answer` is for hooks, stabs and percussion, not for bass or kick (see the last row above).
- The survey was made from search text, not opened manual pages (the makers' sites are blocked here). Memory-only facts are marked.

## For the lead
1. The top of the survey's table, for the builders.
2. `score.check` does not check a track's `fx` and accepts unknown keys.
3. `master.lufs` up to -6 against `mastering.py`'s -6 dBTP ceiling.
4. Missing in the score: sub-sixteenth drum hits, channel strip settings, note glide, choke, groove.

## Choices made on the way
- Names say the direction: strum is `low_first`/`high_first`, not "down"/"up". Quarter tones are written from the note above (`E4-50`).
- Scales come from `booth/mode.py` (maqamat) with the Western modes added; chord shapes extend `generative/leadsheet`.
