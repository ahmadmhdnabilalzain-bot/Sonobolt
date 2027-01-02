# Afro house, for remixes of pop and Arabic songs

Research behind `src/djai/lean/producer/styles/afro_house.toml` (DJAI-685), 1 January 2027.

**Method and limits.** Web search and page reading: interviews, label notes, two tutorial transcripts, production guides, one
reference-loudness table. Much of it is tutorial or shop writing of uneven quality, some of it recent and unsigned. No record
was downloaded, measured or listened to. The patterns are written from these sources and our own judgement; their positions
were measured (below), their sound and feel were not: **nobody has heard any of it.** Song titles are left out on purpose.

## How the style is known, and what kills it

Known by: a straight, round kick at 118 to 124 BPM that the percussion sits on top of; shakers in uneven, slightly swung
sixteenths; hand drums and wood calling and answering; a three-sixteenth or 3-3-2 figure against the four; little or no big
clap; a short, repetitive deep bass; one or two chords; chants or one repeated line; long builds and breaks that keep the
percussion going [S2, S3, S4, S6].

Killed by: festival snare rolls [S3]; a long heavy kick [S2]; squashed or unvaried percussion, reverb on every part, harsh
shakers, a pumping sidechain [S10]; bass on top of the kick or low conga [S2]; triads forced under a quarter tone [S14]; an
over-stretched singer [S16].

## The three kinds

| | vocal (pop remix) | melodic | tribal / percussive |
|---|---|---|---|
| Tempo | 122 to 124 for the commercial end [S11] | 120 to 123 | 120 to 122; 3-step 115 to 120; afro tech, harder, 124 to 126 [S7, S11] |
| Carries it | the singer, then the chorus as drop | a tune on a wooden or flute lead, pads | the drums |
| Percussion | supports the voice, leaves gaps [S9, S12] | fewer layers, more room | call and answer, one layer every 8 bars [S4, S11] |
| Harmony | new chords under the old tune and voice [S13] | longer chords, long breaks | one chord or a drone |
| Voice | phrasing left alone [S12], plus chops | sparse | chants, dry phrases with delay [S11] |

Afro tech is a neighbour, not one of the three; its tempo lies outside this file [S11].

## How remixes of pop and Arabic songs are made

What producers say they did:

- **Shiha** (Cairo), official remix of an Egyptian 1980s pop song [S12]: no stems existed, so the voice was separated with AI and
  cleaned first; then deep tribal percussion under it. The singer's feel and phrasing were not altered; every layer was there to
  complement the voice, not compete with it; the tunes were re-imagined.
- **Mili** with HABIBEATS, remix of an Egyptian song [S19]: a demo was tried in a club, the crowd's answer led to finishing it;
  clearing the sample took about two years. No technique is described.
- **Dany Neville with Massala**, a Lebanese singer [S20]: traditional vocal over 3-step and Afro house grooves with log drum.
- **Pat FM and Massala**, a Moroccan classic [S21]: the song was first re-sung and re-interpreted, then given the pulse.
- **Hugo Samba** [S13]: keeps what makes the track unique, usually the voice and the lead tune, then adds their own chords and
  percussion.
- **Themba** [S22]: listens to the voice alone before hearing the old music, and rebuilds it.
- **Tutorials** [S9, S23]: separate the voice; set the new tempo (a 174 BPM song taken as 87 and sung over 120, moved two
  semitones down [S9]); choose a voice line with room between the words [S23]; kick, then percussion loops in layers, clap,
  shakers; a few-note bass and piano on the song's key; one pluck; one vocal hit used as percussion; cut the voice so that it
  leaves space [S9].

The recipe this gives the producer:

1. Separate and clean the voice; judge it alone.
2. Pick the tempo by the table below. Keep the singer's phrasing; move pitch two semitones at most unless there is a reason
   (our judgement; S16 says a few).
3. Percussion first, then bass, then chords, then the lead [S3, S4].
4. Verse light, chorus as the drop, one long break where the singer is nearly alone, second drop with everything.
5. Keep the song recognisable: its tune on a new instrument in the gaps, chops of its own words as percussion.

## Taking the source tempo

The remix runs at 118 to 124, 122 by default. Stretch = remix BPM / (source BPM as taken). The file bears 12 % (our judgement:
S16 shows 5 % as comfortable and calls 24 % audibly processed; S9 went 38 % with the voice cut into pieces).

| Source BPM | How it is taken | Score |
|---|---|---|
| 106 to 140 | as it is | `stretch` 1 |
| 53 to 70 | in half time (ballads, slow songs) | `stretch` 2 |
| 212 and up | counted double | `stretch` 0.5 |
| 72 to 105 | does not fit | short chops only, or another style |
| 141 to 211 | does not fit | another style, or chops |

Arabic pop often lies at 100 to 128 BPM [S24, a DJ shop's page, not a study]; the songs near 95 are the hard case.

## Percussion

- **Swing.** 54 to 58 % on sixteenths for shakers, closed hats and congas, kick and clap straight [S2]; in the score's unit
  (how late the second sixteenth is, in sixteenths) 0.08 to 0.16. The file uses 0.12 and allows 0.25 (S1 and an organic house
  breakdown swing harder).
- **Lanes.** Kick: four, soft four, bounce (extra push on step 7 [S1]), 3-step [S7], pickup, fill. Clap and rim: backbeat, with
  ghost [S2], clap, two off-grid claps (the repository's own preset; S8 notes claps with their own rhythm), a single rim,
  a rim run. Hats: open offbeat, last sixteenth, soft pairs [S1], driving, quiet. Shaker: rolling [S2], offbeat accent [S3],
  3-3-2, hush, breathing, bar-end rush. Hand drums: conga low call and high answer [S2], bongo reply, two-bar conversation,
  open and slap [S3], djembe [S6], talking drum, low tom every second bar [S3]. Hand percussion: 3-3-2 wood [S2, S5],
  three against four over three bars [S3, S4], son clave [S3], tambourine on the kick [S1], sparse wood, block answer.
- **Fills.** Kick muted on the last beat, tom on the last sixteenth, three rising toms [S2], conga run, rim run. No snare roll
  [S3].
- **Answering.** Low conga on steps 4 and 7, high answer on 10 and 12, bongo on 14; low drums off steps 1, 5, 9, 13 [S2].
- **Not expressible here:** true triplets (12/8 djembe figures [S6]) and moving single hits a few milliseconds late (congas 5 to
  15 ms [S3]). The 16-step pattern has neither.

## Bass

Short notes in the gaps between the kicks, one figure repeated: one guide's tutorial holds one note on steps 3, 7, 8, 11, 15
and moves only the last two to the fourth and fifth [S3]; offbeats [S2]; one or two notes a phrase [S6]. Roots F1 to A2 (F1
44 Hz, G1 49 Hz [S3]). Takes the chord's root on a change. Decay 200 to 300 ms [S3]. Mono below 100 to 120 Hz [S10]. A log drum
is a colour, not the song [S11].

## Chords and voicings

One minor chord may carry eight bars [S3]; Dorian i to IV; Am7 to Dm9 as stabs [S5]. Voicings (our judgement): root in the bass
only, upper notes 3-5-7-(9) between C3 and C5, common tones held. Am7: C3 E3 G3. Am9: C3 E3 G3 B3. Dm9: F3 A3 C4 E4. Held pads
in breaks, short stabs or a syncopated figure in drops.

## Under a maqam melody

A half flat has no key on a piano; rounding it turns the maqam into a Western scale, and stacked triads force it into a chord it
does not belong to [S14]. Take accompanying notes only from the maqam's own notes; drones and open shells; no leading-tone
cadences [S15]. Our choices from that:

| Maqam (usual tonic) | Bent degrees | Safe under it | Avoid |
|---|---|---|---|
| Bayati (D) | E half flat | D-A drone, D5, Gm, B flat | C major (has E), any chord with E or E flat |
| Rast (C) | E and B half flat | C5, Dm, F, G5 | Am, Em, C major or minor |
| Sikah, Huzam (E half flat) | the tonic itself | no chords; bass on the tonic with its cents, or C | triads on the tonic |
| Saba (D) | E half flat (and G flat) | D drone | functional progressions |
| Hijaz (D) | none | D, E flat, Gm, Cm, D-A drone | |
| Kurd, Nahawand, Ajam | none | ordinary phrygian, minor, major | |

Write a bent note in the score as `"E4-50"` and set the remix's `cents` to the singer's tuning. Real intonation varies by region;
50 cents is a starting point [S14].

## What plays the hook

Wooden or plucked attack: marimba, kalimba, muted synth; two or three notes, repeated, the last one changed [S3, S5]; flute;
dotted-eighth echo (375 ms at 120) [S3]. A breath, hum or syllable of the voice on step 8 with that echo works as percussion [S3];
vocoded or chopped voice in the commercial kind (a Hugel-style tutorial [S25]). A guide warns against chopping words one cannot
translate [S3].

## Arrangements and transitions

Club versions run 6 to 8 minutes in 16 and 32 bar blocks: intro 32, bass and chords 32, vocal 32, break 16, main 48, outro 32
[S3]. The style checker holds an arrangement to 2:30 to 4:00, so the four in the file are shortened to 88 to 120 bars. Layers
join or leave every 8 or 16 bars [S4]. The break drops the kick and keeps percussion [S2, S6]. Into a drop: conga run or toms,
a beat of silence, impact; no snare roll [S3]. Filter openings, echo throws and risers [S3, S9]. Intro and outro stay clean for
the DJ [S10].

## Mix and master

- **Balance** (dB against the kick, our judgement; no stems of a real Afro house record were measured): percussion -6,
  bass -2, voice -1, shaker and hats -11, rim -9, lead -7, chords -12. The order follows S2 (percussion leads), S10 (shaker is
  turned down first; kick, bass, clap and voice central).
- **Duck:** bass 4 to 8 dB, back before the next kick [S18]; gentle [S10]. File: 6 dB over half a beat (246 ms at 122).
- **Sends:** one short, low-cut room for the percussion; short reverbs and tempo echoes for chants [S10].
- **Width:** kick, bass, clap, voice centre; congas one side, bongos the other; shakers wider; pads widest; mono below 100 to
  120 Hz [S10].
- **Loudness, quoted not measured by us:** Afro House reference tracks p10 -10.6, median -9.2, p90 -7.7 LUFS integrated
  [S17; the number of tracks is not stated]; -9 to -6 for club play [S10]; -8 to -6 short-term in drops, true peak -0.3 [S18].
  File: -8.5 (above the median because the owner asks for more energy than the original).

## What was measured here

`tests/test_lean_producer_style_afro.py`, 122 BPM, swing 0.12:

| Renderer | What | Result |
|---|---|---|
| `booth/drummachine` | all 42 patterns, 236 hits; position found by matching the drum's own sound | every hit found, worst 0.013 ms off |
| `generative/compose` | kick, rim, shaker, two congas, 4 bars each; steepest level rise near each written place | median 0.2 to 1.5 ms, worst 4.0 ms (the renderer moves hits up to 1.5 ms on purpose) |
| same, expected places computed with the wrong swing | shows the check can fail | median 7 to 15 ms on the shaker and congas |

It says that the notation puts hits where written, with swing, in these two renderers. It does not check the producer's own
renderer (not yet written), velocities (the drum machine has no `o` or `g`), sounds, groove or taste.

## Sources

- S1 https://attackmagazine.com/technique/beat-dissected/deep-afro-house
- S2 https://freqahaus.com/blog/afro-house-drums
- S3 https://www.lucidsamples.com/blog/how-to-make-afro-house
- S4 https://elxr.net/guides/afro-house-ableton/
- S5 https://amable.chat/guides/afro-house-beat-ableton
- S6 https://sonaa.ca/en/styles/house/afro-house
- S7 https://www.beatportal.com/articles/807844-where-did-that-kick-go-an-introduction-to-3step
- S8 https://youtube.com/watch?v=pT5c96ho2eY (Bound to Divide)
- S9 https://youtube.com/watch?v=ODVj4GheAzs (Arcade)
- S10 https://dmon-music.com/blog/how-to-mix-afro-house
- S11 https://plugg-supply.net/articles/afro-house-2026-3step-vs-afro-tech-vs-keinemusik
- S12 https://beatfreakworld.com/shiha-reimagining-egyptian-classics-for-the-global-dancefloor
- S13 https://www.beatportal.com/articles/1731457-hugo-samba-bringing-new-light-to-luz
- S14 https://miiido-music.com/guides/maqam-bayati
- S15 https://ghammaz.loustic-records.com/articles/harmony/
- S16 https://hablamusic.com/learn/how-to-remix-a-song
- S17 https://tekkin.it/en/guides/how-loud-should-my-master-be
- S18 https://angelopillon.com/low-end-melodic-techno-mixing , https://angelopillon.com/afro-house-mastering
- S19 https://ca.billboard.com/music/features/mili-dj-interrview
- S20 https://www.beatportal.com/articles/1175640-dany-neville-presents-ya-wayli-with-assi-el-hallani-and-massala-fusing-lebanese-heritage-with-afro-house-and-amapiano-elements
- S21 https://www.beatportal.com/articles/1343049-revisiting-a-moroccan-classic-massala-pat-fm-reimagine-hobbi
- S22 https://www.beatportal.com/playlists/184525-playlist-of-the-week-themba
- S23 https://youtube.com/watch?v=fEvu0r1WgeA (Seven Beats)
- S24 https://topdjcrates.com/blog/arabic-afro-dj-crates-for-sale-the-2026-habibi-house-bpm-bridge-downlo
- S25 https://youtube.com/watch?v=C1eSAJKGOoA (EDM Tips)

Not found: a detailed, signed breakdown by a top-selling Afro house producer of a particular pop remix (their interviews describe
intent, not settings); measured stem balances of real records; a study of Arabic songs' tempos.
