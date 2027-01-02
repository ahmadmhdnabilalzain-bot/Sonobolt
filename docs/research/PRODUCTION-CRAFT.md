# Studio craft for a club remix: what the sources say

Written 1 January 2027 for the producer (DJAI-683). The advice he reads is `src/djai/lean/knowledge/topics/production.toml`, 100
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
- The 100th entry carries the reference figures below.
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

## The four remixes as a reference, and where our renders land

**The reference** (the lead's measurement: medians of nine full passages of four human remixes; small sample, not listened to).
Third octaves in dB of the passage's whole power, spread about 4: 50 Hz -10, 63 -6, 79 -11, 100 -11, 126 -13, 159 -14, 200 -13,
252 -16, 317 -14, 400 -16, 504 -16, 635 -15, 800 -16, 1008 -18, 2016 -20, 4032 -22, 8063 -20, 12800 -25. Nothing under 45 Hz.
Side against mid: below 120 Hz -32 to -11 dB, 2 to 8 kHz -9 to -0.5, above 8 kHz up to 0. Peak over RMS 9.2 to 11.6 dB. A drop
is -9.5 to -6.4 LUFS. `tools/analysis/producer_reference.py` measures a file against these.

**Where the example scores land** (1 January 2027, `claude/producer-join-20270101` at `a0dfd75e`; song 66 as material, songs 66
and 99 for amapiano and reggaeton; their drops, or choruses where a score has no drop). "rms" is over the 18 bands. Except for
reggaeton the "proposed" figures are from song 66 alone.

| Style | rms, as it is | rms, proposed | Whole remix LUFS, as it is / proposed / asked | Drop LUFS, as it is / proposed |
| --- | --- | --- | --- | --- |
| club | 2.8 | 1.9 | -10.3 / -8.4 / -8.0 | -9.5 / -8.2 |
| house | 3.1 | 1.6 | -10.9 / -9.2 / -9.0 | -9.8 / -8.2 |
| afro_house | 3.3 | 2.2 | -10.6 / -9.4 / -8.5 | -9.4 / -8.7 |
| amapiano | 3.0 | 1.9 | -11.8 / -10.5 / -9.5 | -10.1 / -8.9 |
| reggaeton | 2.8 | 2.3 | -10.7 / -10.6 / -8.5 | -9.8 / -9.7 |

What is the same in all or most styles:

- **No style reached its asked loudness**: the master's limiter stood at its 8 dB cap in every one.
- In club, house and afro house 50 Hz is 6 dB over, and 63 Hz is 4 to 6 under there and in amapiano: the kick sounds sit at their
  defaults, 45 to 52 Hz, in every key. Tuned to 56 Hz the gap closed more than with an EQ cut in club, house, afro house and
  amapiano. 62 Hz, tried on club at an earlier commit, left 50 Hz empty.
- 317 Hz is 5 to 7 dB under (club, house, afro house): the usual chains cut around 300 Hz on kick, bass, chords and voice, and
  the chords sit low.
- 12.8 kHz is 4 to 5 dB over (club, house, amapiano): the hats.
- Up to a sixth of the power lies under 45 Hz (amapiano, reggaeton and afro house, -10 to -8 dB of the whole). A 40 Hz highpass
  on kick and bass takes club and afro house to about -30 dB, house and reggaeton to about -19, and does nothing for amapiano
  (-8, the log drum).
- Below 120 Hz our renders are nearer mono (-75 to -48 dB) than any of the four (-32 to -11). Not proposed for change.
- Reggaeton is narrow at 2 to 8 kHz (-12.9 dB, under all four), and 100 to 159 Hz is 4 to 7 dB under.

**Proposed starting values**, as measured together:

- All but reggaeton: kick tune 56 Hz; highpass 40 Hz, 24 dB an octave, on kick and bass; remove the cuts between 200 and 400 Hz
  from the kick, bass, chords and voice chains; master `clip_db` up by 3.5 (club 6.5, house 5.5, afro house 5, amapiano 5). The
  clip buys loudness with crest: peak over RMS in the drop falls to 8.4 to 9.0, at or under the remixes' 9.2. A lift of 2.5 to 3
  instead, or `max_limit_db` 12, is the gentler choice.
- Reggaeton: levels and tilt only, and `clip_db` 4; the 40 Hz highpass made it peakier (peak over RMS 13) and quieter.

| Style | Balance against the kick, now to proposed | Master tilt |
| --- | --- | --- |
| club | snare -5 to -5.7, hats -13 to -16.3, percussion -10 to -10.8, bass -3 to -6.9, chords -10 to -4, lead -5 to -6.9 | 0.5 to -0.5 |
| house | hats -13 to -16.3, percussion -14 to -11.5, bass -3 to -5.7, chords -9 to -5.9, lead -7 to -7.5 | 0 to -2.3 |
| afro_house | snare -9 to -7, hats -11 to -13.5, percussion -6 to -8, bass -2 to -2.9, chords -12 to -8, lead -7 to -5.4 | 0 to 0.8 |
| amapiano | snare -1 to 2.1, hats -3 to -4.9, percussion -2 to -5.9, bass 5 to 7.8, lead 1 to -2.7 | 0 to -0.5 |
| reggaeton | snare -2 to -6.2, hats -14 to -11.5, percussion -10 to -6.3, bass -1 to -7, chords -10 to -11.3; kick -1.4 at 50 Hz | 0 to -1.7 |

**Limits of this calibration.** The values were fitted to one target and then checked by a second render on the same songs, so
they are a fit to these scores, not a test on new ones. The examples' drops carry very little of the song (two songs gave the same
spectrum within 0.2 dB), and `tunes.py` was not joined, so the hook is a stand-in line. One afro house sound was stood in for (its
pack was not fetched). Nothing here was heard: clipping this hard may be audible. No remix is known to be reggaeton or amapiano,
so do not push those two far toward the figures. The chord lift sits at the fit's limit of 6 dB in club: watch the singer.

## The standards a remix is judged by

The owner, 1 January 2027 (DJAI-712): sound quality is judged by standards and by the spread over many released recordings,
never by one remix. So:

- `src/djai/lean/producer/standards.toml`: every target with its range, source and how sure it is.
- `producer/standards.py` holds a render against it; `producer/engineer.py` is the loop (measure, name the trouble, move,
  render again, at most four rounds, each move written in the mix notes).
- `docs/research/producer/releases-measured.json`: 243 released recordings from the store, the loud quarter of each, made by
  `tools/analysis/producer_releases.py`. Numbers only. They are mostly pop, compressed files and not club masters.

| Measured on the releases (10th, middle, 90th) | Value |
|---|---|
| loudness of the loud passages, LUFS | -14.9, -9.4, -7.1 |
| peak over average, dB | 10.4, 12.2, 14.8 |
| tone slope of the third octaves, 100 Hz to 4 kHz, dB per octave | -1.7, -0.8, 0.0 |
| side against middle under 120 Hz, dB | -31.5, -18.1, -7.8 |
| correlation of left and right | 0.53, 0.74, 0.95 |
| level lost in mono, dB | -1.2, -0.6, -0.1 |

Published figures found on 1 January 2027 (search extracts only, no page opened):

- Limiting: one writer puts the most at 3 to 4 dB on a limiter, another at 2.5, a mastering guide at 2 to 4; a soft clipper
  goes before it when more than 1 to 2 dB would be needed ([splice.com](https://splice.com/blog/mastering-101-limiting),
  [geargods.net](https://geargods.net/news/how-much-gain-reduction-should-you-use-on-the-master-limiter)).
- Mono: keep what is under about 60 to 120 Hz narrow
  ([masteringthemix.com](https://www.masteringthemix.com/blogs/learn/how-to-add-width-to-bass-without-losing-mono-compatibility),
  [sonible.com](https://www.sonible.com/blog/stereo-to-mono/)). No accepted figure for the loss in mono was found.
- The singer: in 300 pop hits the lead voice sits about 1 dB over the whole backing since 1975
  ([Gerdes and Siedenburg 2023](https://publishing.aip.org/publications/latest-content/lead-vocal-tracks-in-popular-music-go-quiet/)).
- Reverb: high-pass about 200 Hz ([waves.com](https://www.waves.com/vocal-reverb-tips-to-make-your-mix-sing)); a pre-delay of
  7500 / BPM ms is one recipe ([eventideaudio.com](https://www.eventideaudio.com/?p=173500)). No source gave a range.
- Tone: about 5 dB per octave of spectrum from 100 Hz to 4 kHz over several hundred commercial records
  ([Pestana, Ma and Reiss 2013](https://joshreiss.github.io/documents/2013/Pestana%20Ma%20Reiss%20-%20AES135.pdf)), which is
  about 2 in third octaves.
- Not found: a published minimum of peak over average for club masters, and loudness per club style from a measurement.

## The mix and master engineer

Where it is: `src/djai/lean/producer/mix_steps.toml` (18 stages in order, each naming its steps of the owner's fifty; 8 trouble
words with causes, how to measure and the move; for every mixing entry of the pool the tool that carries it out and the check
that proves it), `producer/mix.py` reads it. A test fails for a mixing entry that leads nowhere, and for a device, check or
standard no entry names.

`producer/reference.py` shows two remixes beside a render as examples, never as a pass mark. It sets a render beside the two remixes of `producer/remix-parts.json`, per drop and per sung passage with drums,
for the mix, vocals, drums, bass and the rest:

- level against the passage (the mix's against the first drop), third octaves against the passage's power (judged in seven
  regions), side against middle in five bands, peak over RMS, and drums against bass in 40 to 126 Hz;
- a difference counts when it lies outside both remixes by more than 2 dB (level), 3 dB (region, side) or 1.5 dB (peak);
- nothing under 200 Hz is asked of "the rest", because the splitter puts the kick's low end there; side figures are not asked of
  vocals and bass; a remix with next to nothing of a part in a passage is left out for that part.

Limits. These definitions are mine; they agree with the file's mix figures (the third octaves add up to about the passage's
power) but I do not have the script that made it, so treat a difference under 3 dB as noise. The file's 10 ms rise figure is not
used: its definition is not written down. Our parts are taken before buses and master, theirs are split from a finished master.
Two remixes only. Depth (front, middle, back) has no figure. It was run on an example score with a synthetic stand-in song,
which shows that it runs and says nothing about how a remix sounds. The agent does not call it yet.

### What a professional desk has and the studio lacks

- A breath editor for the split voice (the devices part has since added a gate, a resonance tamer and a mid/side device).
- A resonance or mid/side setting on the master that a score can reach, and the limiter's own depth.
- A dynamic EQ keyed by another track.
- A punch or depth measure (a phone-speaker line came with the checks part).
- Export of versions (extended, radio, instrumental, acapella).
- Listening on real systems: the owner's.

## Not found, so not claimed

- How many dB the drop should stand over the break or the build. The figures in `production.contrast-in-db` are mine.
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
