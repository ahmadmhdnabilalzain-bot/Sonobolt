# Which sounds each of six test songs gets, by style: before and after (2 January 2027, DJAI-683)

Store numbers only. **Nothing was rendered or heard.** "Before": the draft of the train (17179948 plus the hits branch): its own two
picking functions called on each song (hook doubling, chords); the pad is the band double's fixed one. "After": `tone_sets.choose`
at b1ced447, seed 0. Songs were built on a machine without the lyrics reader, so "how much the singer sings" is read from the
voice part's level, and no song is read as Arabic by its words (`instrument_fit` therefore answers 66 as a western song here).

## Lead: the instrument beside the song's tune

| style | 66 | 99 | 100 | 41 | 95 | 123 | different |
|---|---|---|---|---|---|---|--:|
| club, before | zither.qanun | zither.qanun | zither.qanun | zither.qanun | zither.qanun | zither.qanun | 1 |
| club, **after** | zither.qanun | zither.tranh | zither.qanun | reed.sax | strings.violin | zither.qanun | 4 |
| house, before | keys.house_piano | keys.house_piano | keys.house_piano | keys.house_piano | keys.house_piano | keys.house_piano | 1 |
| house, **after** | zither.tranh | pluck.pop | zither.tranh | reed.sax | pluck.pop | pluck.pop | 3 |
| afro_house, before | synth.pluck_wood | synth.pluck_wood | synth.pluck_wood | synth.pluck_wood | synth.pluck_wood | synth.pluck_wood | 1 |
| afro_house, **after** | mallet.made_kalimba | zither.qanun | mallet.made_marimba | lead.flute | mallet.made_kalimba | mallet.made_kalimba | 4 |
| amapiano, before | wind.flute | wind.flute | wind.flute | wind.flute | wind.flute | wind.flute | 1 |
| amapiano, **after** | pluck.pop | zither.tranh | zither.tranh | wind.flute | pluck.pop | pluck.pop | 3 |
| reggaeton, before | - | - | - | - | - | - | 0 |
| reggaeton, **after** | keys.piano | synth.pluck_bright | synth.pluck_bright | reed.sax | pluck.pop | pluck.sharp_string | 5 |
| future_rave, before | lead.rave | lead.rave | lead.rave | lead.rave | lead.rave | lead.rave | 1 |
| future_rave, **after** | pluck.sharp_string | synth.pluck_bright | pluck.sharp_string | lead.rave | pluck.pop | pluck.pop | 4 |

## Chords

| style | 66 | 99 | 100 | 41 | 95 | 123 | different |
|---|---|---|---|---|---|---|--:|
| club, before | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | 1 |
| club, **after** | chords.wide | pad.warm | keys.piano | pad.warm | pad.warm | chords.wide | 3 |
| house, before | keys.house_piano | keys.house_piano | keys.house_piano | keys.house_piano | keys.house_piano | keys.house_piano | 1 |
| house, **after** | keys.organ | stab.deep | keys.epiano | keys.organ | keys.epiano | keys.house_piano | 4 |
| afro_house, before | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | 1 |
| afro_house, **after** | stab.deep | stab.deep | stab.deep | stab.deep | keys.epiano | keys.epiano | 2 |
| amapiano, before | keys.piano | keys.piano | keys.piano | keys.piano | keys.piano | keys.piano | 1 |
| amapiano, **after** | epiano.wurli | keys.organ_deep | pad.warm | keys.organ_deep | keys.organ_deep | epiano.wurli | 3 |
| reggaeton, before | keys.piano | keys.piano | keys.piano | keys.piano | keys.piano | keys.piano | 1 |
| reggaeton, **after** | keys.piano | stab.brass | stab.brass | keys.piano | keys.piano | keys.epiano | 3 |
| future_rave, before | stab.saw | stab.saw | stab.saw | stab.saw | stab.saw | stab.saw | 1 |
| future_rave, **after** | stab.saw | stab.saw | stab.noise | chords.wide | stab.saw | stab.brass | 4 |

## Pad

| style | 66 | 99 | 100 | 41 | 95 | 123 | different |
|---|---|---|---|---|---|---|--:|
| club, before | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | 1 |
| club, **after** | pad.warm | pad.dark | pad.warm | keys.organ_deep | pad.atmos | pad.warm | 4 |
| house, before | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | 1 |
| house, **after** | pad.warm | pad.dark | pad.warm | strings.section | pad.atmos | pad.moving | 5 |
| afro_house, before | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | 1 |
| afro_house, **after** | pad.warm | pad.warm | pad.warm | keys.organ_deep | strings.section | pad.warm | 3 |
| amapiano, before | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | 1 |
| amapiano, **after** | pad.dark | keys.organ_deep | strings.section | pad.atmos | strings.section | pad.dark | 4 |
| reggaeton, before | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | 1 |
| reggaeton, **after** | keys.organ_deep | pad.dark | pad.warm | strings.section | keys.organ_deep | pad.dark | 4 |
| future_rave, before | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | pad.warm | 1 |
| future_rave, **after** | pad.atmos | keys.organ_deep | pad.dark | pad.dark | pad.warm | keys.organ_deep | 4 |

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
- `afro_house` chords still give only two over these songs: by chance of the numbers, its list has four.
