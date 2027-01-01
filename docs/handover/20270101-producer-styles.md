# Producer, part "styles": the format, the loader and the club style (1 January 2027, DJAI-685)

## What is built (implemented; nothing heard)
- `src/djai/lean/producer/styles.py`: `names()`, `style(name)`, `manual(name)`, `fits(material)`, `problems(toml)`. The file format
  is written out in its docstring; `styles/club.toml` is the pattern to copy.
- `styles/club.toml`: eleven drum patterns and three fills, four bass clips, three chord clips, three arrangements (the first is the
  owner's example), transitions, balance, ducking, sends, width, loudness.
- `tests/test_lean_producer_styles.py`: takes every file in `styles/`, so the other styles are checked by it as they arrive.

## What was measured, and how
- Tests and ruff, on `club.toml` alone (the other four were not there yet).
- The three club arrangements written into a score (first fitting pattern per role, stand-in sounds) pass `score.check`.
- The numbers of the example pair are the lead's and the brief's: the finished mix bar by bar, not listened to, parts not split.

## What the sources can and cannot tell
- The pages in `sources` were opened with a remote page reader (this machine's network refuses them). Many are belly-dance,
  genre-database, sample-shop or producer-blog pages; the rhythm charts disagree in detail. One chart page answered 403 and was dropped.
- Opening the pages corrected three things first taken from search excerpts: the khaliji pattern, 126 to 130 (festival EDM, not
  future rave, which is about 126), and -6 LUFS (short-term in a drop, not integrated).
- Every number marked "our judgement" has no source: balance, ducking, sends, width, most of the stretch and swing limits.
- No remixer's account of building a Gulf club remix bar by bar was found: the shape rests on the one example. Guetta and
  MORTEN's interviews say nothing about how they build a drop. No khobayti notation was found, so there is no khobayti pattern.

## Choices made where the contract said nothing
- `takes`: `straight`, `half` (the song's bar lasts two of the remix's, score `stretch` 2), `double` (`stretch` 0.5).
- Drum patterns name sound **families** (`kick`, `clap`, `snare`, `hat`, `hat.open`, `perc`), not sounds: the instrument parts
  were still being written. `bass`, `pad`, `lead`, `pluck` likewise.
- `[balance]`: dB of a role against the kick while it plays, K-weighted. `[width]`: 1 is the sound as it comes.
- A fill may be an empty bar (the drum leaves). A section with the song in it may have any number of bars; others are 1, 2 or fours.

## For the join
- `pyproject.toml` package data needs `lean/producer/styles/*.toml`.
- `fits` reads `bpm`, `mode` (the booth's mode record) or `key`, `swing`, and `words` with `bars`. `Material` in the contract has
  no `mode`: without it a maqam song is not seen as one. It counts one entry of `words` as one word.
- `fits` is a hand-set heuristic, not a probability: tempo decides most, the rest moves it by at most 30%.

## Missing
- The example's split parts (which sung lines stay, its drum pattern, whether the riff is the original's tune) were not in yet.
- No listening, no render: whether the patterns and the balance sound like the style is not known.
