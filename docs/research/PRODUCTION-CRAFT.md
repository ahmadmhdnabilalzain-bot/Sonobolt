# Studio craft for a club remix: what the sources say

Written 1 January 2027 for the producer (DJAI-683). The advice he reads is `src/djai/lean/knowledge/topics/production.toml`, 98
entries of stage `remix`. This page says how far it can be trusted. Nothing here was heard, and no commercial record was measured.

## How it was gathered, and the limits

- **Every web source was read as a search extract only.** The environment refused both direct requests and the page reader, so no page
  was opened. Each source is marked `(search extract)` and no entry is rated `standard`.
- The search tool summarises several pages at once. Which page said which sentence is in places my reading of that summary. Open the
  page before leaning on one figure.
- Most pages are shops', makers' and services' blogs (`vendor`, 66 entries). Named people (Roger Linn, Mike Senior, Ian Shepherd,
  James Hype, Sound On Sound writers) and one research paper's authors carry the 19 `practice` entries. 11 are my own judgement, 2 rest
  on listening research.
- 45 of the 98 entries rest on one site or less.
- `own` in an entry says which words no source said. Most figures in `listen_for` are mine: they tell the producer where to look in
  the measurements. Treat them as first settings to correct against real renders, not as pass marks.

## Numbers, who says them, and where they differ

| Subject | Figure | Who | Disagreement or gap |
| --- | --- | --- | --- |
| Kick layers | sub, body, click; click around 5 to 8 kHz | Unison, iZotope | none seen |
| Kick tuning | to the key's root | MusicRadar, Attack | a forum says root or fifth; Attack also says match the bass note; some tune only when a clash is heard |
| Kick length | shorter at faster tempos and busier bass | Apple's Logic help, Computer Music, Mike Senior | no millisecond threshold found; mine is from beat arithmetic |
| Kick and bass EQ | boost near 80 Hz, dip 160 to 180 Hz on the kick | Sound On Sound | one recipe |
| Mono low end | below 100 to 150 Hz | Mastering The Mix | Waves says 250 Hz |
| Duck depth | 1 to 3 dB unheard, 3 to 6 kick against bass, 6 to 12 pumping, about 30 as an effect | eMastered, audio.com, Sound On Sound | they mean different things by side-chain |
| Duck release | 50 to 150 ms on bass | audio.com | pumping releases are timed to the beat |
| Clap layers | highpass near 200 Hz or 300 Hz on tails, snap above 4 kHz, second layer 6 dB down | Attack, Unison | 120 to 300 Hz seen |
| Clap timing | a few ms early | MusicRadar | 3 ms to 10 ms seen |
| Swing | 50 straight, 54 looser but not swung, 58, 66 triplet | Roger Linn | none; the score's unit is `(S - 50) / 50` |
| Timing jitter | quantised rated as high or higher than shifted | research on rock, funk and swing patterns | producers' tutorials advise a few ms of random offset; the entries follow the research |
| Voice sibilance | men 3 to 6 kHz; women 5 to 8 | Apple | Wikipedia says 6 to 8 for women; 4 to 10 as a search window |
| Voice highpass | 80 to 100 Hz, 100 to 120 for high voices | Avid and others | small |
| Presence over a beat | 2 to 3 dB at 3 to 5 kHz | Avid and others | small |
| Doubling | 2 to 10 cents, 10 to 35 ms | Splice, Sound On Sound | ranges differ |
| Reverb filtering | 600 Hz to 10 kHz, lower top on percussion | the old Abbey Road practice, via Soundfly, MusicTech | none |
| Predelay | a 64th or 128th note | iZotope, Reverb.com | none |
| Gap before the drop | a beat to a bar | Icon Collective, MusicRadar | no single length |
| Snare roll | quarters doubling to 32nds over about 8 bars | MusicRadar, Attack | packs sell 1 to 16 bars |
| Bus compression | 2:1, 1 to 2 dB, attack about 30 ms | iZotope, Computer Music | none |
| Clipping before the limiter | 1 to 3 dB on the kick, 0.5 to 2 on the bus | GearNews | others quote 3 to 6 dB on single tracks |
| Dynamics floor | short-term no higher than -10 LUFS, peak-to-short-term at least 8 | Ian Shepherd | much club material is said to be louder |
| Spectral slope | about 5 dB per octave, 100 Hz to 4 kHz | Pestana and others, 2013 (several hundred commercial records) | all genres averaged; club music differs low down |

## How loud these styles really are

Nobody's measurement of released records was found. These are services' and guides' claims, integrated LUFS:

| Style | Claimed | By |
| --- | --- | --- |
| Club, house, techno | -12 to -9 / -11 to -8 / -9 to -6 / -8 to -6 (techno) | Sauce Mastering / TrackScore / Mastering France / Teknup |
| Big-room EDM | -8 to -6 | Producerstack |
| Afro house, amapiano, reggaeton | **no figure found** | |
| Streaming playback, for comparison | about -14 | the platforms |

The entries start a club remix at -9 and the slower styles at -10 to -9; both starts are mine. The club style being written by another
builder records -8.0 LUFS for the example remix (read in his branch, not checked here), which is inside the claims and louder than my
start: once measured references exist they should replace these figures.

The project's published level for finished edits is -14 LUFS (DJAI-496). Whether it holds for a remix is not decided.

## Not found, so not claimed

- How many dB the drop should stand over the break or the build. The figures in `production.contrast-in-db` are mine. **Measuring
  the section loudness of a handful of released remixes would be the most useful next step.**
- Balance per style in numbers. Only the all-genre slope and that dance and hip hop are treated as bass-heavy.
- A safe time-stretch or pitch figure for a split vocal.
- A named Afro house or amapiano producer explaining their mix.
- A mastering level for amapiano or reggaeton.

## Things the entries want that the score cannot say today

As `producer/score.py` stands; the renderer or devices may add them.

- No cut EQ or shelf on a track: `filter.peak` only boosts, so the entries use `filter.notch` to cut.
- No de-esser, compressor or gate field. No clipper field; `dist.hard` is the nearest.
- No millisecond offset for a drum hit; `swing` moves only the second of two sixteenths. A clap cannot be nudged early unless the
  sound has such a value.
- No polarity or sample-start control for kick layers, so a cancelling pair can only be swapped.
- No choke between open and closed hats.
- Reverb and echo sends cannot be side-chained from the voice; the entries ride the send with `moves`.
- A voice take's `pitch` accepts fractions in `check`; whether the renderer honours 7 cents is not checked.
