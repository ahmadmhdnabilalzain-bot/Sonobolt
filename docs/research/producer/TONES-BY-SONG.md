# Which sounds each of six test songs gets, by style: before and after (2 January 2027, DJAI-683)

Store numbers only. **Nothing was heard.** "Before": the draft of the train (17179948 plus the hits branch): its own two
picking functions called on each song (hook doubling, chords); the pad is the band double's fixed one. "After": `tone_sets.choose`
with the fixes of the rendered drops below, seed 0. Songs were built on a machine without the lyrics reader, so "how much the singer sings" is read from the
voice part's level, and no song is read as Arabic by its words (`instrument_fit` therefore answers 66 as a western song here).

## Lead: the instrument beside the song's tune

| style | 66 | 99 | 100 | 41 | 95 | 123 | different |
|---|---|---|---|---|---|---|--:|
| club, before | zither.qanun | zither.qanun | zither.qanun | zither.qanun | zither.qanun | zither.qanun | 1 |
| club, **after** | zither.tranh | zither.qanun | zither.qanun | zither.qanun | organ.accordion | zither.qanun | 3 |
| house, before | keys.house_piano | keys.house_piano | keys.house_piano | keys.house_piano | keys.house_piano | keys.house_piano | 1 |
| house, **after** | zither.tranh | pluck.pop | pluck.pop | reed.sax | pluck.pop | zither.tranh | 3 |
| afro_house, before | synth.pluck_wood | synth.pluck_wood | synth.pluck_wood | synth.pluck_wood | synth.pluck_wood | synth.pluck_wood | 1 |
| afro_house, **after** | mallet.made_kalimba | zither.qanun | mallet.made_marimba | lead.flute | mallet.made_kalimba | mallet.made_kalimba | 4 |
| amapiano, before | wind.flute | wind.flute | wind.flute | wind.flute | wind.flute | wind.flute | 1 |
| amapiano, **after** | pluck.pop | zither.tranh | zither.tranh | lead.flute | pluck.pop | pluck.pop | 3 |
| reggaeton, before | - | - | - | - | - | - | 0 |
| reggaeton, **after** | synth.pluck_bright | synth.pluck_bright | pluck.sharp_string | synth.pluck_bright | pluck.sharp_string | pluck.pop | 3 |
| future_rave, before | lead.rave | lead.rave | lead.rave | lead.rave | lead.rave | lead.rave | 1 |
| future_rave, **after** | pluck.sharp_string | synth.pluck_bright | pluck.sharp_string | lead.rave | pluck.pop | pluck.pop | 4 |

## Chords

| style | 66 | 99 | 100 | 41 | 95 | 123 | different |
|---|---|---|---|---|---|---|--:|
| club, before | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | 1 |
| club, **after** | keys.piano | stab.brass | stab.brass | chords.wide | stab.brass | keys.piano | 3 |
| house, before | keys.house_piano | keys.house_piano | keys.house_piano | keys.house_piano | keys.house_piano | keys.house_piano | 1 |
| house, **after** | keys.organ_stab | keys.organ_stab | keys.organ_stab | keys.house_piano | keys.organ | keys.organ | 3 |
| afro_house, before | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | 1 |
| afro_house, **after** | keys.piano | stab.deep | keys.piano | keys.piano | stab.deep | keys.organ | 3 |
| amapiano, before | keys.piano | keys.piano | keys.piano | keys.piano | keys.piano | keys.piano | 1 |
| amapiano, **after** | keys.piano | epiano.wurli | keys.organ_stab | keys.organ | keys.piano | keys.piano | 4 |
| reggaeton, before | keys.piano | keys.piano | keys.piano | keys.piano | keys.piano | keys.piano | 1 |
| reggaeton, **after** | stab.brass | keys.piano | latin.tres | keys.organ | latin.tres | keys.organ | 4 |
| future_rave, before | stab.saw | stab.saw | stab.saw | stab.saw | stab.saw | stab.saw | 1 |
| future_rave, **after** | stab.saw | chords.wide | stab.brass | stab.saw | chords.wide | stab.brass | 3 |

## Pad

| style | 66 | 99 | 100 | 41 | 95 | 123 | different |
|---|---|---|---|---|---|---|--:|
| club, before | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | 1 |
| club, **after** | pad.warm | pad.dark | pad.warm | keys.organ_deep | pad.atmos | pad.warm | 4 |
| house, before | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | 1 |
| house, **after** | pad.warm | pad.dark | pad.warm | strings.section | pad.warm | pad.moving | 4 |
| afro_house, before | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | 1 |
| afro_house, **after** | pad.warm | pad.warm | pad.warm | keys.organ_deep | pad.warm | pad.warm | 2 |
| amapiano, before | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | 1 |
| amapiano, **after** | pad.dark | keys.organ_deep | strings.section | pad.atmos | pad.atmos | pad.dark | 4 |
| reggaeton, before | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | 1 |
| reggaeton, **after** | keys.organ_deep | pad.dark | pad.warm | strings.section | pad.moving | pad.dark | 5 |
| future_rave, before | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | 1 |
| future_rave, **after** | pad.atmos | keys.organ_deep | pad.dark | pad.dark | pad.atmos | keys.organ_deep | 3 |

## The second instrument `lead_level` may add (before only; instruments' order is unchanged)

| style | 66 | 99 | 100 | 41 | 95 | 123 |
|---|---|---|---|---|---|---|
| recorded, best first (every style) | guitar.nylon | zither.qanun | - | strings.violin | zither.qanun | zither.qanun |
| made, club | synth.pluck_bright | synth.pluck_bright | synth.pluck_bright | synth.reed_loud | synth.pluck_bright | synth.pluck_bright |
| made, house | synth.pluck_bright | synth.pluck_bright | synth.pluck_bright | synth.reed_loud | synth.pluck_bright | synth.pluck_bright |
| made, afro_house | synth.pluck_bright | synth.pluck_bright | synth.pluck_bright | synth.reed_loud | synth.pluck_bright | synth.pluck_bright |
| made, amapiano | synth.pluck_bright | synth.pluck_bright | synth.pluck_bright | synth.reed_loud | synth.pluck_bright | synth.pluck_bright |
| made, reggaeton | synth.pluck_bright | synth.pluck_bright | synth.pluck_bright | synth.reed_loud | synth.pluck_bright | synth.pluck_bright |
| made, future_rave | lead.rave | lead.rave | lead.rave | lead.rave | lead.rave | lead.rave |

## Why a style gave fewer than three

- The draft takes the **first** sound of the style's `[hook]` list and the one `[chords]` sound: the song is not asked.
- `reggaeton`'s hook list holds only family names (`pluck`, `lead`, `keys`), which are no sounds: it got no doubling at all.
  `amapiano`'s `keys` is skipped the same way, so it always got `wind.flute`.
- The made second instrument has two sounds to choose from (`doubling.made`), by note length alone.

## Drop 1 rendered with the chosen sounds, club and house

A made drop of 16 bars: the style's drums, the song's bass line, the chosen chords, filling pad and lead playing the song's own
tune, nothing of the recording. Figures of 2 January 2027; **nothing was heard**.

- **Lead**: dB over the drums from 500 Hz up, as rendered, in the bars the lead leads (rule: 3 or more).
- **Tone**: third octaves outside the releases' range, all added (limit 35). **Mono**: dB lost by the lead's track in its
  worst third octave (at most 1).
- **Singer**: a second render with 16 bars of the song's own sung hook over the drop (chords not lifted, no filling pad,
  the lead at its usual level and ducked at 1 to 4 kHz under the voice). The checks builder's clarity index, voice stem
  over instrumental stem (aim 0.50, floor 0.43).

| song | style | lead | chords | pad | lead dB | tone | mono | singer |
|---|---|---|---|---|--:|--:|--:|--:|
| 66 | club | zither.tranh | keys.piano | pad.atmos | 4.3 | 15 | 0.60 | 0.59 |
| 66 | house | zither.tranh | keys.organ_stab | pad.atmos | 4.6 | 25 | 0.57 | 0.60 |
| 99 | club | zither.qanun | stab.brass | pad.moving | 6.3 | 14 | 0.59 | 0.57 |
| 99 | house | pluck.pop | keys.organ_stab | pad.moving | 5.0 | 18 | 0.63 | 0.57 |
| 100 | club | zither.qanun | stab.brass | pad.atmos | 6.5 | 14 | 0.71 | 0.54 |
| 100 | house | pluck.pop | keys.organ_stab | pad.atmos | 6.8 | 13 | 0.63 | 0.53 |
| 100 | deep house | | | | 4.1 | 23 | 0.64 | 0.52 |
| 41 | club | zither.qanun | chords.wide | pad.moving | 5.3 | 20 | 0.60 | 0.61 |
| 41 | house | reed.sax | keys.house_piano | strings.section | 6.1 | 14 | 0.80 | 0.58 |
| 95 | club | organ.accordion | stab.brass | pad.atmos | 4.9 | 20 | 0.59 | 0.66 |
| 95 | house | pluck.pop | keys.organ | pad.moving | 4.4 | 14 | 0.65 | 0.61 |
| 123 | club | zither.qanun | keys.piano | pad.atmos | 6.3 | 8 | 0.58 | 0.60 |
| 123 | house | zither.tranh | keys.organ | strings.section | 5.1 | 15 | 0.59 | 0.62 |

### Future rave

The one released future rave we have lets the lead stand about 20 dB over the drums, so its lead is not held near them;
its chords stand 10 dB up where nothing of the recording plays (at 4 dB, song 95 read 48 for tone), and where the singer
sings the lead also steps 10 dB back (without that the singer read 0.33 to 0.47).

| song | lead dB | tone | mono | singer |
|---|--:|--:|--:|--:|
| 66 | 11.0 | 26 | 0.50 | 0.72 |
| 99 | 13.2 | 6 | 0.06 | 0.54 |
| 100 | 14.8 | 16 | 0.45 | 0.48 |
| 41 | 14.2 | 30 | 0.31 | 0.68 |
| 95 | 12.4 | 30 | 0.27 | 0.67 |
| 123 | 11.8 | 26 | 0.30 | 0.65 |

Limits: one made drop per song and style, not the draft's whole form; the singer is the sung hook only, not every line;
the clarity index reads band levels, not whether a consonant is understood.

What failed on the way and where its reason now stands in the chooser:

- Tone, both styles (a hole from 250 Hz to 2 kHz with nothing of the recording): chord sounds must fill the middle; such a drop
  gets a held filling pad at 0 dB and chords 4 dB up (house, whose chords are short stabs: 8).
- Tone, house: `stab.deep` is no house chord sound.
- Mono, club: the lead's usual strip and sends lose 1 to 1.5 dB: its width is 0.6 in club, 0.8 elsewhere, and a sound whole in
  mono counts for more when the lead is picked.
- A lead that stood still (`keys.organ_stab`, 0.03 octave): it is no lead.
