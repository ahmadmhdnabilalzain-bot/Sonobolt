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
tune; nothing of the recording and no singer. "Lead": dB over the drums as rendered, then as `lead_level` figures it after its
level step (not rendered again). "Tone": third octaves outside the releases' range, all added (limit 35). "Mono": dB lost by the
lead's track in its worst third octave (at most 1). Motion is a remark, never a fail: `lead_motion` repeat dB in the mix (a
part that repeats exactly reads 0.5 to 0.85), and brightness movement within a note alone (releases 0.21 and up).

| song | style | lead | chords | pad | lead: raw, after | tone | mono | repeat, brightness | pass |
|---|---|---|---|---|---|--:|--:|---|---|
| 66 | club | zither.tranh | keys.piano | pad.atmos | -0.7, 3.5 | 22 | 0.61 | 0.59, 0.46 (stands still) | PASS |
| 66 | house | zither.tranh | keys.organ_stab | pad.atmos | -2.0, 4.4 | 34 | 0.57 | 1.03, 0.49 | PASS |
| 99 | club | zither.qanun | stab.brass | pad.moving | +1.3, 3.6 | 26 | 0.59 | 1.38, 0.37 | PASS |
| 99 | house | pluck.pop | keys.organ_stab | pad.moving | -1.5, 10.3 | 34 | 0.62 | 1.39, 0.88 | PASS (lead 0.3 over the aim of 10: a remark by the rule of lead_level) |
| 100 | club | zither.qanun | stab.brass | pad.atmos | +1.4, 3.5 | 27 | 0.71 | 1.16, 0.30 | PASS |
| 100 | house | pluck.pop | keys.organ_stab | pad.atmos | +0.3, 3.5 | 29 | 0.62 | 1.08, 0.86 | PASS |
| 41 | club | zither.qanun | chords.wide | pad.moving | +0.3, 3.5 | 23 | 0.61 | 1.52, 0.56 | PASS |
| 41 | house | reed.sax | keys.house_piano | strings.section | -0.2, 3.5 | 27 | 0.86 | 1.02, 0.21 | PASS |
| 95 | club | organ.accordion | stab.brass | pad.atmos | -0.1, 3.6 | 23 | 0.85 | 1.02, 0.89 | PASS |
| 95 | house | pluck.pop | keys.organ | pad.moving | -2.4, 10.0 | 24 | 0.63 | 1.48, 0.85 | PASS |
| 123 | club | zither.qanun | keys.piano | pad.atmos | +1.4, 3.6 | 14 | 0.58 | 0.92, 0.33 | PASS |
| 123 | house | zither.tranh | keys.organ | strings.section | -1.3, 3.2 | 27 | 0.58 | 0.70, 0.48 (stands still) | PASS |

What failed on the way and where its reason now stands in the chooser:

- Tone, both styles (a hole from 250 Hz to 2 kHz with nothing of the recording): chord sounds must fill the middle; such a drop
  gets a held filling pad at 0 dB and chords 4 dB up (house, whose chords are short stabs: 8).
- Tone, house: `stab.deep` is no house chord sound.
- Mono, club: the lead's usual strip and sends lose 1 to 1.5 dB: its width is 0.6 in club, 0.8 elsewhere, and a sound whole in
  mono counts for more when the lead is picked.
- A lead that stood still (`keys.organ_stab`, 0.03 octave): it is no lead.
