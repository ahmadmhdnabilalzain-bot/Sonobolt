# What an audio tagger hears in the producer's sounds (1 January 2027, DJAI-683)

**Nobody has heard any of this.** The engine's own audio tagger (PANNs Cnn14, AudioSet classes, local, no cost) is a free
second opinion. **Its scores are heuristic, not probabilities.** It says which class it puts a clip with, not whether a
listener would agree, and it learned from sound tracks, not single instruments. Do not tune a sound to it alone.

Tool: `src/djai/lean/producer/likeness.py`.

    DJAI_PANNS_DIR=<weights> python -m djai.lean.producer.likeness sounds [NAME ...] [--floor -50] [--json FILE]
    DJAI_PANNS_DIR=<weights> python -m djai.lean.producer.likeness remix MIX.wav [--score score.json] [--against ORIGINAL]

The weights are the asset of the private draft release `djai-private-models` (`tagger.py` checks them against their
manifest). The recordings come from `python -m djai.lean.producer.packs fetch`.

## Method
- Each made sound has a family with the AudioSet classes that count for it (`likeness.FAMILIES`).
- One short phrase a family is played by the made sound, by **recordings** of the family and by **controls** (recordings of
  other families): same notes, same level, same noise floor. Score = the highest of the family's classes.
- **heard**: half the recordings' score or more, and three times the best control. **partly**: at least 0.05 and three times
  the control. **no**: neither. **cannot tell**: the recordings themselves do not clear 0.05 and three times the controls.
- **The noise floor matters more than the sounds.** With digital silence between notes a plain made snare scored 0.003; with
  a floor 50 dB under the clip it scores 0.67. Every clip therefore gets the same faint hiss (`NOISE_DB`). Every table here
  was also run at -40 and -60 dB; * marks a verdict that changed.
- **Scores are touchy.** In trials, half a cent of detune inside a string course or a slightly different pick point moved a
  score two- or threefold. Read one decimal place, and differences of less than about threefold as nothing.

## Melody and chord sounds
| Sound | Family | Verdict | Made | Recorded | Best control |
| --- | --- | --- | --- | --- | --- |
| `string.guitar` | plucked | heard * | 0.30 | 0.52 | 0.02 |
| `synth.pluck_wood` | plucked | partly | 0.20 | 0.52 | 0.02 |
| `synth.pluck_metal` | plucked | no | 0.02 | 0.52 | 0.02 |
| `synth.pluck_bright` | zither | partly * | 0.06 | 0.16 | 0.02 |
| `synth.reed_loud` | reed | partly * | 0.23 | 0.52 | 0.00 |
| `mallet.made_marimba` | marimba | partly | 0.22 | 0.63 | 0.00 |
| `mallet.made_kalimba` | kalimba | cannot tell | 0.13 | 0.02 | 0.00 |
| `lead.flute` | flute | no | 0.00 | 0.45 | 0.02 |
| `synth.pipe_airy` | flute | no | 0.00 | 0.45 | 0.02 |
| `lead.vocal` | voice | no | 0.00 | 0.18 | 0.02 |
| `keys.epiano` | electric piano | heard * | 0.57 | 0.66 | 0.18 |
| `keys.piano` | piano | no | 0.30 | 0.72 | 0.18 |
| `keys.organ` | organ | cannot tell * | 0.54 | 0.71 | 0.26 |
| `bell.fm` | bell | no | 0.01 | 0.59 | 0.00 |
| `stab.brass` | brass | no | 0.02 | 0.40 | 0.00 |

Synth sounds have no recording to stand beside, only controls (synthesizer / electronic music): **heard**
`lead.supersaw` 0.73, `pad.moving` 0.67, `pad.warm` 0.57, `lead.rave` 0.38, `pad.dark` 0.38, `lead.pluck` 0.31,
`chords.supersaw` 0.28, `pluck.festival` 0.21; **no** `stab.saw` 0.07, `stab.noise` 0.04, `pluck.deep` 0.02. "No" here
means only that short dry plucks are not tagged as synthesizer.

## What was changed because of it, before and after
The tagger pointed at the gap; each change also has its own physical reason, and all the other tests still pass.

| Sound | Fault found in spectrograms and measurements | Change | Made score (same method) |
| --- | --- | --- | --- |
| `synth.pluck_wood` | its two strings were equally loud and 3 cents apart, so every overtone cancelled at once twice a second | course 2 cents apart, second string quieter; pick point and brightness | 0.03 → 0.20 |
| `string.guitar` | the same | the same | 0.04 → 0.30 |
| `synth.pluck_bright` | the same, three strings 6 cents wide | 1 cent wide, outer strings quieter | 0.005 → 0.06 |
| `synth.pluck_metal` | the same | the same | 0.01 → 0.02 (not closed) |
| `synth.reed_loud` | two equal reeds beating, and steady hiss far above a recorded reed's | one reed leads, hiss almost gone, a little brighter | 0.003 → 0.23 |
| `mallet.made_marimba` | its strongest overtone about 10 dB weaker than a recorded bar's | stronger and longer, softer knock | 0.09 → 0.22 |
| `lead.flute`, `synth.pipe_airy` | noise about 16 dB over a recorded flute's, a burst at each note, theremin-like pitch vibrato | far less noise, vibrato mostly of breath | 0.001 → 0.004 (not closed) |

**Not closed:** flute, nay, buzuq, vocal, bell, brass stab, and the piano only partly. Where a real one is wanted the producer
should take the recording (`wind.flute`, `zither.tranh`, `piano.house`, `brass.stabs`, `mallet.vibes`, `choir.ah`). There is
no recording of an oud, qanun, buzuq, mizmar or nay: their yardsticks are only relatives (guitar, zithers, oboe and bagpipe
chanter, concert flute), so a high score says "sounds like a plucked string", never "sounds like an oud".

## Drums, basses (other builders' sounds, unchanged by this work)
| Family | Result | Recorded | Control |
| --- | --- | --- | --- |
| kick (8) | all heard, 0.54 to 0.74 | 0.55 | 0.01 |
| snare (7) | 6 heard, `snare.rim` no (0.02) | 0.51 | 0.01 |
| clap (6) | 3 heard, 2 partly, `clap.big` no; the tagger hears gun shots in several | 0.34 | 0.01 |
| hats (6) | all partly, 0.06 to 0.09 against 0.38 | 0.38 | 0.02 |
| shakers (3) | all heard * (the recordings barely clear the floor) | 0.08 | 0.01 |
| rides (2) | **no**: tagged siren, alarm, buzzer | 0.47 | 0.02 |
| percussion (18) | 7 heard, 9 partly, `perc.clave` and `perc.woodblock` no | 0.67 | 0.00 |
| `bass.slap` | no: heard as synthesizer, not bass guitar | 0.29 | 0.00 |
| synth basses (12) | 10 heard as synthesizer; `bass.808` and `bass.sub` not (near-pure sines) | - | 0.13 |

Worth the drum builder's attention: the two rides, and the hats.

## Whole remixes
`remix MIX.wav --score score.json --against ORIGINAL` prints the tags `Dance music`, `Electronic music`, `Electronic dance
music`, `House music`, `Techno`, `Trance music`, `Hip hop music`, `Pop music`, `Middle Eastern music` and `Singing` and the
top six classes, for the whole remix, each section of its score (windows of 10 s) and the original. Same floor and level.

**One song (store number 123), two renders, as a check that the numbers move the expected way, nothing more.** The renders
are the `club` and `house` example scores, which were not written for this song; no tune was read for it, so the tracks that
play one were left out; the song folder was made without sections or grid mending. Nobody listened.

| Whole track | Dance music | Electronic music | Electronic dance music | House music | Singing | Middle Eastern |
| --- | --- | --- | --- | --- | --- | --- |
| original | 0.01 | 0.02 | 0.00 | 0.00 | 0.13 | 0.10 |
| `club` render | 0.04 | 0.13 | 0.05 | 0.07 | 0.07 | 0.02 |
| `house` render | 0.05 | 0.09 | 0.03 | 0.06 | 0.06 | 0.02 |

By section, the drops read as more electronic and house than the breaks and builds (`club` drops: Electronic 0.12 to 0.17;
its break 0.00). The fall in `Singing` and `Middle Eastern music` is worth watching on other songs: it may mean the singer
sits further back, or only that the tagger now attends to the drums. All these values are small; compare renders of one song
with each other and with its original, not across songs.
