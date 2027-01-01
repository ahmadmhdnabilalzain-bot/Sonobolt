# Studio craft for a club remix: what the sources say

Written 1 January 2027 for the producer (DJAI-683). The advice he reads is `src/djai/lean/knowledge/topics/production.toml`, 99
entries of stage `remix`. This page says how far it can be trusted. Nothing here was heard. The only measurements of released
remixes behind it are the lead's, of four example remixes (DJAI-691).

## How it was gathered, and the limits

- **Every web source was read as a search extract only.** The environment refused both direct requests and the page reader, so no page
  was opened. Each source is marked `(search extract)` and no entry is rated `standard`.
- The search tool summarises several pages at once. Which page said which sentence is in places my reading of that summary. Open the
  page before leaning on one figure.
- Most pages are shops', makers' and services' blogs (`vendor`, 65 entries). Named people (Roger Linn, Mike Senior, Ian Shepherd,
  James Hype, Sound On Sound writers) and one research paper's authors carry the 19 `practice` entries. 12 are my own judgement, 3 rest
  on measurements: two on listening research, one on the example remixes.
- 44 of the 99 entries rest on one site or less.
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

**Measured** (by the lead, integrated loudness of four finished example remixes, not listened to; DJAI-691):

| Example set | Tempo, original to remix | Remix LUFS |
| --- | --- | --- |
| 1 | 125 to 128 | -8.0 |
| 2 | 124 to 125 | -7.4 |
| 3, first remix | 118 to 120 | -10.2 |
| 3, second remix | 118 to 118 | -10.8 |

They share: no low end under the first sung part, one steady low level inside the drops, the lows out on the last bar of 8 or 16,
a wider loudness range than the original. Which style each is was not given.

**Claimed** by services' and guides' pages, integrated LUFS, none of them a measurement of releases:

| Style | Claimed | By |
| --- | --- | --- |
| Club, house, techno | -12 to -9 / -11 to -8 / -9 to -6 / -8 to -6 (techno) | Sauce Mastering / TrackScore / Mastering France / Teknup |
| Big-room EDM | -8 to -6 | Producerstack |
| Afro house, amapiano, reggaeton | **no figure found** | |
| Streaming playback, for comparison | about -14 | the platforms |

The level of a remix is the lead's call (DJAI-692): true peak at or under -1 dBTP, as loud as its style asks, inside what the
examples measure; the -14 LUFS of finished edits (DJAI-496) does not apply unless the owner says so.

## Not found, so not claimed

- How many dB the drop should stand over the break or the build. The figures in `production.contrast-in-db` are mine. The shape is
  measured on the examples, the size is not in my entries. **Measuring their section loudness would be the most useful next step.**
- Balance per style in numbers. Only the all-genre slope and that dance and hip hop are treated as bass-heavy.
- A safe time-stretch or pitch figure for a split vocal.
- A named Afro house or amapiano producer explaining their mix.
- A mastering level for amapiano or reggaeton from any source.

## What the studio still cannot say

The entries are written for the score as the lead extended it (`strip`, `hits`, `choke`, duck `curve` and `below`, `buses`,
`groove`), for the devices of `producer/devices.py` and the drum sounds of `sounds_drums.py`. Left over:

- A score cannot name another track as the key of a `dynamic_eq`, so the voice cannot be kept clear of a part that way; the
  entries cut on a bus or move levels.
- The reverb returns cannot be ducked under the voice (the echo can); the entries ride the send with `moves`.
- A take's `pitch` accepts fractions in `check`; whether the renderer honours 7 cents is not checked.
