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

## Builds and harmony (the lead's mend of false alarms, train 2)
- A club build: 8 bars or more, three growing things or more, not dry (a track without "sends" counts as wet as the style's
  own sends make it), a hole of a bar at most. No silence is asked and nothing is said of the bass in a build.
- New harmony only in drops. A build, or a sung place where no take of the song is clean, may hold the song's own chords there
  (pads: three quarters of the note time on chord tones; a low track in a build: on the roots).
- A chop played as colour (role "texture" or "fx") is not counted as the singer.
- Checked with daw-survey's `buildups.py` (their head c5277abc) on store songs 66 and 99, four builds each in a plain club
  score with `style_rules.faults` only: no fault names the build or its tracks. Their 4-bar builds would be faults now.

## Forms (DJAI-683, 712; row 5 of the producer's board)
- `producer/forms.toml`: five whole-song forms, read from measured or released remixes (the released remix of store song 66 first).
  Each section: job, bars, energy, what plays and leaves, which singing, how a build works, and what a repeated job brings.
- `producer/forms.py`: `names`, `form`, `problems`, `adapt` (radio, full, extended), `plan(name, material, length, bpm)` (the
  singer's takes in the song's order, instrumentals and lines sung again left out, verses made longer until 70 % stay, the hook
  from its recording when played and from the singer when sung), `tool` for the agent, `faults(score)`.
- `faults`: a section doing an earlier one's job with nothing new; said by `style_rules.faults` for any style.
- A style names the forms it likes (`forms = [...]`); only `club.toml` does so far.
- Every build in the forms, the club arrangements and the club example is of 8 bars or more (the owner's least).
- Two more forms from the lead's reading of seven released remixes (`producer/BUILDS-AND-DROPS.md` on the production branch):
  a sung first drop then a played one (4 of 7), and one hook bar at bar 7 of a drop with a sung bar on every second bar after
  (11 of 18 drops; one release). Forms to choose from, not rules.
- Takes: a sung take begins and ends where nobody sings, else the plan says so; the song runs on between the singer's lines.
  With the material builder's `take_drums` / `clean_take`, every instrument take is read for old drums, 4 bars at a time.
- A dirty stretch: a clean repeat first, then the same take on its own track under the lowest of 120, 180 or 250 Hz that
  reads clean, then the hook on a recorded instrument, last our pad and bass alone. From 180 Hz up the section plays our bass
  and a pad on the song's chords on those bars.
- **Every drop names who leads it** (`leads`): the recorded hook, the singer's own hook, the singer's lines, or a lead
  instrument. A drop that only chops is given the recording, or a two-bar loop of the sung hook.
- A drop is led from its first beat and goes a bar at most without a lead before its last bar; a drop of chops has the
  song's own music under it.
- **"opens on the hook"**: the hook sung once, a build, the first drop 16 bars after the DJ intro, then the first verse
  (2 January, 66, 99, 100: 72, 77, 70 % kept; 4:34, 5:12, 4:19; no sung take ends in singing).
- A drop chops the singer from, in this order: `material.hook_places("chop")`; where that gives no clean piece, the
  recorded hook, the sung hook and the chorus; else nothing, and an instrument or the recording leads. The section's "why"
  says which. A piece sings from its first half beat; it may start where a transcribed word starts (never inside one) and
  end where nothing is sung or a vowel falls. One bar, else two short pieces, else two bars; a later drop takes another
  bar or cut of the same, never other words. Every plan marks one drop `"main": true` for an instrument to play the hook
  in, chops answering. Measured 2 January (not heard), club's form: chops from the hook's line on 41; from the wider hook
  on 66, 99, 95, 123; none on 100 (its form has no chop drop). One-bar places apart inside the line: 66 4, 99 5, 100 3,
  41 4, 95 0, 123 2 (1, 2, 2, 1, 0, 2 before a piece could start at a word).
- A chop or loop of the singer is whole words first (quiet where it begins and ends). Where that is not to be had, it
  may end where a vowel falls (`voice.piece_end`; the consonant after it is lost), and such a loop sings from its first
  half beat. Clean one-bar places on 66/99/100/41/95/123: 6/3/0/2/0/3 with whole words, 21/25/7/7/14/24 with falls
  (2 January; measured, not heard).
- Takes stay inside the song's bars; looped and chopped pieces start on a beat; a later chorus section takes lines not yet
  sung before a form is stretched; a form under 70 % on a song is marked and never chosen (2 January, songs 66, 99, 100:
  "short and contrasted" keeps 46, 33, 46 %, the other six 70 to 76 %, at 3:32 to 5:21 with the first drop at 86 to 92 s).
- Every drop has its own build, of another kind than the one before. No section repeats an earlier one with nothing new.
- The first drop comes 8 to 44 bars after the DJ intro and by 93 s (n = 7 releases; `forms.FIRST_DROP_READ`); the sung
  sections before it are shortened to fit, and those after it grow to keep the lines. The club check refuses past 60 bars.
- Kept lyrics are counted one way, `forms.kept_share` (`voice_plan.share`); where the voice is read, the verses take the
  voice plan's lines. No instrument take is laid from a recording's silent start.
- Tried on store 99 only (all five forms, three lengths): 68 % to 100 % of lines depending on form and cut; "verses held back" in
  full is 124 bars. A plan is not a score: nothing of it was rendered or heard.

## Which styles suit a song (DJAI-683)
- `styles.suits(material, mood, hand_drums, plucked)`: three styles in order with variant, remix tempo, stretch and reason,
  and one that does not suit; `styles.tool` says it to the producer; `styles.propose_variant(name, material)` reads what a
  variant says it wants (`[variants.<name>.when]`). **Our judgement** (`producer/suits.toml`), not measured, not heard.
- A score in a style outside the three needs a top-level `"why"` (said by `style_rules.faults`).
- **Naming the styles reads the song's card only** (2 January): tempo, sung share, maqam, words a second, mood. It plans no
  form and reads no drum audio, so how busy the drums are and whether they are hand drums no longer sway it (a row says so
  where it matters). Before, one call took over 7 minutes on song 99.
- `styles.form_for` lays the style's forms on the song one at a time, in the order the card asks for (`form_order`), and
  stops at one that fits; `forms.plan` lays a form once a loaded song and the draft takes the same one. Song 99, one machine,
  cold: suits 0.1 s, form_for 16 s, the draft's measured plan 27 s more (reading takes for old drums).
- The table below was made **before** this, with the drum readings in (none of the four read as a maqam):

| Song | Read | 1 | 2 | 3 | Named as not suiting |
| --- | --- | --- | --- | --- | --- |
| 33 | 110 BPM, sung 63 %, drums 0.41 | amapiano (soulful) 111 | reggaeton (moombahton) 108 | house (deep) 118 | club: +10.9 % |
| 66 | 125 BPM, sung 76 %, drums 0.87 | club 126.5 | house (piano) 124 | future rave | reggaeton: -10.4 % |
| 99 | 124 BPM, sung 81 %, drums 0.38 | house (piano) 124 | club 125.5 | afro house (club) 123 | reggaeton |
| 100 | 118 BPM, sung 78 %, drums 0.23 | amapiano (pop) 115 | house (deep) 122 | club | future rave |

  Songs 99 and 66 tie near the top (the mood "party" puts club first on 99): the order between close styles is weak.

## The form each song gets, by style (2 January 2027; laid out from the songs' cards, nothing rendered or heard)
`styles.form_for` on the six test songs: kept = share of the sung seconds, a repeated line once (`voice_plan.share`);
first drop = bars after the DJ intro (the releases' middle is 23). Per style: afro_house: 1 drop ideas, 1 forms; amapiano: 2 drop ideas, 2 forms; club: 3 drop ideas, 3 forms; future_rave: 3 drop ideas, 3 forms; house: 3 drop ideas, 3 forms; reggaeton: 3 drop ideas, 3 forms.
Afro house lists two forms and amapiano three, of which "built drops" never holds a song: that is why their ideas are few.

| Style | Song | Form | Kept | Length | First drop | Why |
| --- | --- | --- | --- | --- | --- | --- |
| afro_house | 66 | verses held back | 75% | 4:28 | 38 | every form grows over 16 bars: grows least |
| afro_house | 99 | verses held back | 71% | 4:43 | 38 | every form grows over 16 bars: grows least |
| afro_house | 100 | verses held back | 72% | 4:35 | 38 | every form grows over 16 bars: grows least |
| afro_house | 41 | verses held back | 75% | 3:56 | 38 | drop on a chopped phrase: its words come 1.9 a second, quick enough to chop |
| afro_house | 95 | verses held back | 76% | 5:30 | 38 | every form grows over 16 bars: grows least |
| afro_house | 123 | verses held back | 73% | 3:56 | 38 | drop on a chopped phrase: no idea stands out: by its number |
| amapiano | 66 | verses held back | 72% | 4:40 | 34 | drop on a chopped phrase: no idea stands out: by its number |
| amapiano | 99 | sung drop, then played drop | 70% | 5:06 | 24 | every form grows over 16 bars: grows least |
| amapiano | 100 | sung drop, then played drop | 72% | 4:40 | 24 | drop on a long tune: no idea stands out: by its number |
| amapiano | 41 | verses held back | 75% | 4:06 | 34 | drop on a chopped phrase: its words come 1.9 a second, quick enough to chop |
| amapiano | 95 | sung drop, then played drop | 76% | 4:15 | 24 | drop on a long tune: 89% of the singing is in phrases of 4 bars or more |
| amapiano | 123 | verses held back | 70% | 4:06 | 34 | drop on a chopped phrase: no idea stands out: by its number |
| club | 66 | opens on the hook | 71% | 4:30 | 16 | drop on a recorded hook: no idea stands out: by its number |
| club | 99 | opens on the hook | 77% | 5:08 | 16 | every form grows over 16 bars: grows least |
| club | 100 | sung drop, then played drop | 71% | 4:00 | 32 | drop on a long tune: no idea stands out: by its number |
| club | 41 | verses held back | 75% | 3:45 | 38 | drop on a chopped phrase: its words come 1.9 a second, quick enough to chop |
| club | 95 | opens on the hook | 72% | 5:45 | 16 | every form grows over 16 bars: grows least |
| club | 123 | opens on the hook | 72% | 5:30 | 16 | every form grows over 16 bars: grows least |
| future_rave | 66 | opens on the hook | 71% | 4:34 | 16 | drop on a recorded hook: no idea stands out: by its number |
| future_rave | 99 | opens on the hook | 77% | 5:12 | 16 | every form grows over 16 bars: grows least |
| future_rave | 100 | sung drop, then played drop | 71% | 4:04 | 32 | drop on a long tune: no idea stands out: by its number |
| future_rave | 41 | verses held back | 75% | 3:49 | 38 | drop on a chopped phrase: its words come 1.9 a second, quick enough to chop |
| future_rave | 95 | opens on the hook | 72% | 5:50 | 16 | every form grows over 16 bars: grows least |
| future_rave | 123 | opens on the hook | 72% | 5:35 | 16 | every form grows over 16 bars: grows least |
| house | 66 | opens on the hook | 71% | 4:39 | 16 | drop on a recorded hook: no idea stands out: by its number |
| house | 99 | opens on the hook | 77% | 5:17 | 16 | every form grows over 16 bars: grows least |
| house | 100 | sung drop, then played drop | 71% | 4:08 | 32 | drop on a long tune: no idea stands out: by its number |
| house | 41 | verses held back | 75% | 3:52 | 38 | drop on a chopped phrase: its words come 1.9 a second, quick enough to chop |
| house | 95 | opens on the hook | 72% | 5:56 | 16 | every form grows over 16 bars: grows least |
| house | 123 | opens on the hook | 72% | 5:41 | 16 | every form grows over 16 bars: grows least |
| reggaeton | 66 | verses held back | 72% | 5:13 | 26 | drop on a chopped phrase: no idea stands out: by its number |
| reggaeton | 99 | verses held back | 73% | 5:54 | 26 | every form grows over 16 bars: grows least |
| reggaeton | 100 | sung drop, then played drop | 72% | 5:33 | 20 | drop on a long tune: no idea stands out: by its number |
| reggaeton | 41 | verses held back | 77% | 4:33 | 26 | drop on a chopped phrase: its words come 1.9 a second, quick enough to chop |
| reggaeton | 95 | sung drop, then played drop | 75% | 4:53 | 20 | drop on a long tune: 89% of the singing is in phrases of 4 bars or more |
| reggaeton | 123 | opens on the hook | 83% | 5:44 | 16 | drop on a recorded hook: its recorded instrument hook returns 4 times |

## Finishes a sound brings along (DJAI-694 to 696)
- The desk builder's `devices.finish(element, bpm)` is laid by `render._channel` on a sound (and on the voice) that has no
  `strip`, for the elements the style names in `producer/finishes.toml` (`styles.element_of`, `styles.finish_for`). The song's
  own recordings are never finished. A score's strip wins.
- Measured on each style's example score rendered on store song 66, drops only, finishes off -> on. "Tone" is the sum of dB
  outside the third-octave range of four human remixes (lower is better); sides are side against middle. Nothing was heard.

| Style | Tone | Side 2-8 kHz (range -9 to -0.5) | Side 8-16 kHz (range -7 to 0) | Peak over average |
| --- | --- | --- | --- | --- |
| club | 21.3 -> 20.1 | -4.1 -> -3.6 | 0.5 -> 0.5 (over, unchanged) | 7.3 -> 7.6 dB |
| house | 12.7 -> 12.4 | -6.6 -> -6.1 | -1.9 -> -1.8 | 9.3 -> 9.3 |
| afro house, widening 6 dB narrower | 13.3 -> 12.8 | -3.8 -> -3.4 | -0.4 -> -0.2 | 9.0 -> 9.1 |
| amapiano | 22.6 -> 22.0 | -7.2 -> -6.6 | -1.9 -> -1.8 | 12.0 -> 12.0 |
| reggaeton | 7.3 -> 6.9 | -11.7 -> -9.5 | -7.2 -> -6.6 (now inside) | 10.1 -> 10.1 |

- Afro house at the desk's own widths went over at 8-16 kHz (0.1), so its widening is 6 dB narrower.
- Under 120 Hz the side stayed at -43 dB or lower everywhere.
- Limits: one song, one score a style, whole drops only; an element a style's example did not use is not named and gets none.
  The tone numbers are far from zero before and after: the finishes are not what moves them.

## For the join
- `pyproject.toml` package data needs `lean/producer/styles/*.toml` and `lean/producer/examples/*.json`.
- `fits` reads `bpm`, `mode` (the booth's mode record) or `key`, `swing`, and `words` with `bars`. `Material` in the contract has
  no `mode`: without it a maqam song is not seen as one. It counts one entry of `words` as one word.
- `fits` is a hand-set heuristic, not a probability: tempo decides most, the rest moves it by at most 30%.

## Missing
- The examples' split parts (which sung lines stay, their drum patterns, whether the riff is the original's tune) were not in yet.
- No listening, no render: whether the patterns and the balance sound like the style is not known.
