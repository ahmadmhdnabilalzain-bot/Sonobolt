# Producer, part "styles": the format, the loader and the club style (1 January 2027, DJAI-685)

## What is built (implemented; nothing heard)
- `src/djai/lean/producer/styles.py`: `names()`, `style(name)`, `manual(name)`, `fits(material)`, `problems(toml)`. The file format
  is written out in its docstring; `styles/club.toml` is the pattern to copy.
- `styles/club.toml`: drum patterns and fills, bass and chord clips, five arrangements (the first example; the second as an
  extended 7:04 edit; a 2:00 radio form after the third; two more), transitions, balance, ducking, sends, width, loudness.
- `tests/test_lean_producer_styles.py`: takes every file in `styles/`, so the other styles are checked by it as they arrive.

## What was measured, and how
- Tests and ruff, on `club.toml` alone (the other four were not there yet).
- Every club arrangement of the first version, written into a score, passed `score.check`.
- The numbers of the three examples (four remixes) are the lead's and the brief's: the finished mix bar by bar, not listened to, parts not split.

## What the sources can and cannot tell
- The pages in `sources` were opened with a remote page reader (TinyFish; this machine's network refuses them). The lead later
  said it may be billed by the page and not to use it again: 5 searches and 26 page addresses had gone through it. Many are belly-dance,
  genre-database, sample-shop or producer-blog pages; the rhythm charts disagree in detail. One chart page answered 403 and was dropped.
- Opening the pages corrected three things first taken from search excerpts: the khaliji pattern, 126 to 130 (festival EDM, not
  future rave, which is about 126), and -6 LUFS (short-term in a drop, not integrated).
- Every number marked "our judgement" has no source: balance, ducking, sends, width, most of the stretch and swing limits.
- No remixer's account of building a Gulf club remix bar by bar was found: the shape rests on the one example. Guetta and
  MORTEN's interviews say nothing about how they build a drop. No khobayti notation was found, so there is no khobayti pattern.

## Choices made where the contract said nothing
- `takes`: `straight`, `half` (the song's bar lasts two of the remix's, score `stretch` 2), `double` (`stretch` 0.5).
- A pattern's `sound` is a family or a sound (`kick.punch`, `perc.doum`, `bass`, `pad`).
- `[balance]`: dB of a role against the kick while it plays, K-weighted. `[width]`: 1 is the sound as it comes.
- A fill may be an empty bar (the drum leaves). Sung sections and breaks may have any number of bars; others are 1, 2 or fours.
- `extended = true` marks a DJ edit of up to 8:00; `form = "radio"` one with no mix-in or mix-out (from 2:00);
  `tempo.lift` is how much faster than its original the style plays a song.
- `variant` (optional, on patterns and arrangements) says what belongs together: `patterns(role, energy, variant=None)` gives the
  variant's and the untagged ones, or all of them. Older files need no change.
- Variant tables `[variants.<name>]` change tempo, swing, balance, duck, master and bass sound; `style(name, variant)` reads the
  style as that variant plays it, and `fits` names the best variant where their tempos tell them apart.
- Club's tempo range is 122 to 130. 118 to 122, which two of the example remixes use, is `house.toml`'s (118 to 128).

## The example scores (`examples.py`, `examples/<style>.json`)
- `example(style)` and `text(style)`: one finished score a style (club, house, afro_house, amapiano, reggaeton) for a made-up song
  (80 bars; voice, music, melody; tunes "hook" and "riff"). Each keeps one arrangement of its style (house and afro house name
  their variant), takes the style file's own patterns and clips, and has fills, choke groups, a roll hit by hit, moves and
  transitions. The voice is two long passes in the song's order and pitch, as the human remixers of the examples did.
- `tests/test_lean_producer_examples.py` checks each against `score.check` with stand-in sounds, against the roles its style's
  arrangements use (skipped where the style file is not joined), the bass against the chords, and the voice rule.
- Measured on 1 January: all five passed with the four other style files copied in from their branches, and against the
  registered drum, bass and synth sounds of those branches (score check only: the files are valid). **Not rendered, not heard.**
- `text(style)` is 15 to 29 thousand characters: the brief should show only the chosen style's.
- `club.json` follows what the lead measured on the split parts of the first example: one held root with the whole step below
  as a pickup (two new bass patterns in `club.toml`), no bass part in intro or outro, the song's riff at its own pitch, and a new
  tune in the drops. The second and third examples' bass has not been measured; their arrangements are unchanged.

## The club rules (added later on 1 January; DJAI-701, 702, 706)
- `[rules]` in a style's table is what a score of it must keep; only `club.toml` has one. `producer/style_rules.py`:
  `faults(score, material)` says in words what breaks it, `bass_line(material)` reads the song's bass a sixteenth at a time,
  `bass_clip(line, a, b)` writes song bars of it as a clip. Club arrangements, the club example and the master (-8.5 LUFS, the
  loudest 8 bars) follow the rules; `styles.problems` checks the arrangements against them.
- The agent builder's branch already reports `faults` as lines named "style_rules" (`agent.py`).
- Limits: levels are read from the score and the style's balance, not measured; the bass reading is one pitch a sixteenth from
  the separated bass, so half agreement passes a clip (a threshold by judgement, tried on one song); "a real instrument" is a
  recorded sound of a named family, not a judgement of whether it fits the song.
- Applied by hand to store 99: `20270101-producer-trial-99/`. Measured, not heard.

## Forms (DJAI-683, 712; row 5 of the producer's board)
- `producer/forms.toml`: five whole-song forms, read from measured or released remixes (the released remix of store song 66 first).
  Each section: job, bars, energy, what plays and leaves, which singing, how a build works, and what a repeated job brings.
- `producer/forms.py`: `names`, `form`, `problems`, `adapt` (radio, full, extended), `plan(name, material, length, bpm)` (the
  singer's takes in the song's order, instrumentals and lines sung again left out, verses made longer until 70 % stay, the hook
  from its recording when played and from the singer when sung), `tool` for the agent, `faults(score)`.
- `faults`: a section doing an earlier one's job with nothing new; said by `style_rules.faults` for any style.
- A style names the forms it likes (`forms = [...]`); only `club.toml` does so far.
- Club builds changed after the owner's verdict on the full-length remix (DJAI-711, board row 4): 4, 8 or 16 bars, each ending
  in a hole of a beat to a bar, the singer cut to halves only where the build loops them (was: one build of 4 bars).
- Tried on store 99 only (all five forms, three lengths): 68 % to 100 % of lines depending on form and cut; "verses held back" in
  full is 124 bars. A plan is not a score: nothing of it was rendered or heard.

## Which styles suit a song (DJAI-683)
- `styles.suits(material, mood, hand_drums, plucked)`: three styles in order with variant, remix tempo, stretch and reason,
  and one that does not suit; `styles.tool` says it to the producer; `styles.propose_variant(name, material)` reads what a
  variant says it wants (`[variants.<name>.when]`). **Our judgement** (`producer/suits.toml`), not measured, not heard.
- A score in a style outside the three needs a top-level `"why"` (said by `style_rules.faults`).
- Read from the song: tempo, sung share, maqam, how busy the drums are, words a second. Hand drums are read only with the
  rhythm chooser in the join, and then only as "yes"; mood and a plucked lead are told, not read.
- On the built songs, no mood given (none of the four read as a maqam):

| Song | Read | 1 | 2 | 3 | Named as not suiting |
| --- | --- | --- | --- | --- | --- |
| 33 | 110 BPM, sung 63 %, drums 0.41 | amapiano (soulful) 111 | reggaeton (moombahton) 108 | house (deep) 118 | club: +10.9 % |
| 66 | 125 BPM, sung 76 %, drums 0.87 | club 126.5 | house (piano) 124 | afro house (club) 123 | reggaeton: -10.4 % |
| 99 | 124 BPM, sung 81 %, drums 0.38 | house (piano) 124 | club 125.5 | afro house (club) 123 | reggaeton |
| 100 | 118 BPM, sung 78 %, drums 0.23 | amapiano (pop) 115 | house (deep) 122 | afro house (arabic) 118 | reggaeton |

  Songs 99 and 66 tie near the top (the mood "party" puts club first on 99): the order between close styles is weak.

## For the join
- `pyproject.toml` package data needs `lean/producer/styles/*.toml` and `lean/producer/examples/*.json`.
- `fits` reads `bpm`, `mode` (the booth's mode record) or `key`, `swing`, and `words` with `bars`. `Material` in the contract has
  no `mode`: without it a maqam song is not seen as one. It counts one entry of `words` as one word.
- `fits` is a hand-set heuristic, not a probability: tempo decides most, the rest moves it by at most 30%.

## Missing
- The examples' split parts (which sung lines stay, their drum patterns, whether the riff is the original's tune) were not in yet.
- No listening, no render: whether the patterns and the balance sound like the style is not known.
