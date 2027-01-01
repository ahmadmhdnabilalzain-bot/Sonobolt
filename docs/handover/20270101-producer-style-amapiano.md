# Producer part: the amapiano style (DJAI-685), 1 January 2027

Branch `claude/producer-style-amapiano-20270101`.

## What it is
- `src/djai/lean/producer/styles/amapiano.toml`: soulful, club (log-drum led) and pop-crossover kinds in one file; 30 drum
  patterns (25 and 5 fills), 12 log drum phrases, 5 chord rhythms, 4 arrangements, transitions, balance, master.
- `docs/research/STYLE-AMAPIANO.md`: sources, what is sourced and what is our judgement, limits.
- `tests/test_lean_producer_style_amapiano.py`: content and render checks. It skips until `styles.py` is beside it.

## State
Implemented. The file passes `styles.problems` (format of commit 2ae8dc3 on the club-style branch), and with that branch laid
over this one both style test files pass. The club-style branch is merged in here; with the basses branch laid over it, 35
tests pass (about 7 s), without it one skips. Measured: where the patterns sound, and the phrases on `bass.log` (research page).
Not accepted by ear: nobody has heard anything.

## Choices taken
- Shakers sit under the `hats` role (no shaker role in the format).
- `bass.log` exists on the basses branch. The other families (`shaker`, `rim`, `perc`, `clap`, `kick`, `hat`, `hat.open`,
  `keys`) are to be matched to the sound modules when they exist.
- The variants are told apart in `words`, the pattern names and the arrangements; the format has one balance, swing and
  loudness per style, so the soulful and club offsets are written as advice on track levels.
- `most_stretch` 0.10.

## What is missing or wants the lead
- The renderer must swing note starts the way the file assumes (the second sixteenth of each pair late): notes that should not
  slide stop a quarter step short, which covers swing up to 0.2.
- `[duck]` only ducks under the kick. Here the chords should also give way to the log drum (a score can: `duck.by`).
- The score's `stretch` (0.5, 1, 2) leaves 66 to 98 and 131 to 195 BPM out of this style.
- Loudness on real records was not measured by us (preview services refused by the network); the file's -9.5 LUFS is a
  judgement.
- Maqam chord advice is untested on any song. No real song was rendered.
