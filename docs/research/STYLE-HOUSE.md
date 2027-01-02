# Vocal house for remixes of pop songs: what the `house` style is built on

Written 1 January 2027 for `src/djai/lean/producer/styles/house.toml` (DJAI-683). Research data, not instructions.
**Nobody has heard anything made from it.**

## How far to trust it
- **The article pages could not be opened** from the build machine (its network settings block those hosts). Everything
  cited below is what a web search returned about the page: a summary, not the page itself. No drum grid was copied from
  any article; every pattern, rhythm and arrangement in the style file is ours.
- A number marked **(source)** was quoted by the search from the linked page. A number marked **(ours)** is our
  judgement. Most of the per-role values are ours.
- Some summaries gave a figure without saying which of the pages it came from. Those are marked "unnamed": the link is
  one of the pages that search returned, not proof that the figure is on it.
- No released record was measured here. The loudness figures are quoted from others.

## The four variants
| | `piano` (classic / piano house) | `tech` (tech house) | `slap` (slap house) | `deep` (deep house) |
|---|---|---|---|---|
| Listener knows it by | four kicks, clap on 2 and 4, open hat off the beat, syncopated piano or organ chords | dry, percussive groove; rolling or stabbing bass; little harmony; a vocal loop | short hard kick, plucked syncopated bass between the kicks that carries the drop, pitched vocal | soft kick, warm seventh and ninth chords, round sub, the vocal up front |
| Killed by | straight, unswung tops; block chords on every beat; a buried vocal | busy chords and pads; bass on the kick; a rigid grid | a long boomy kick; long bass notes into the next kick; pads over the drop | bright aggressive leads; a crushed master; hard pumping on everything |
| Tempo, default (range) | 124 (120 to 127) | 126 (124 to 128) | 124 (122 to 126) | 122 (118 to 124) |
| Swing in score units | 0.14 | 0.12 | 0 | 0.16 |

"Listener knows it by" and "killed by" are (ours), leaning on the sources below: the sparse vocal loop (James Hype,
as a search summary reported them), the short
percussive, hollow kick of slap house ([LANDR](https://blog.landr.com/slap-house)), each bass note ending before the next
kick ([The Producer School](https://theproducerschool.com/blogs/featured-blogs/5-essential-bass-patterns-that-define-hard-house-and-trance-music),
[Myloops](https://www.myloops.net/creating-a-progressive-house-bassline)), and the common mix faults (buried vocal, mud under
80 Hz) in [Sound On Sound](https://www.soundonsound.com/techniques/mix-mistakes).

### Tempo (sources)
- 90s house on 909 sounds: 122 to 127 BPM ([Attack, 90s house](https://www.attackmagazine.com/technique/beat-dissected/90s-house/)).
- Tech house: 124 to 128, 125 or 126 the usual start (unnamed:
  [Native Instruments](https://www.native-instruments.com/blogs/blog/tech-house),
  [EDMProd](https://www.edmprod.com/how-to-make-tech-house/)).
- Slap house: 125 typical ([Native Instruments](https://blog.native-instruments.com/how-to-make-a-slap-house-track));
  122 to 126 a practical start ([Odesa Music](https://www.odesamusic.com/2026/09/how-to-make-slap-house-like-imanbek.html)).
- Deep house: guides disagree, 110 to 125 (unnamed: [Zipdj](https://zipdj.com/?p=35392), [Digital DJ Pool](https://digitaldjpool.com/blog/dj-bpm-guide/)).
- The repository's own table: house 118 to 125, tech house 125 to 128 (`docs/REMIX-RESEARCH.md`).

### Swing
A score's `swing` is how late the second of two sixteenths comes, in sixteenths. Drum machines of the MPC kind give a
percentage where 50 is straight, so `swing = 2 x percent / 100 - 1`
([Attack on Roger Linn's convention](https://www.attackmagazine.com/technique/passing-notes/daw-drum-machine-swing/)).
- 90s house 55 to 60% = 0.10 to 0.20 (Attack, above). Tech house about 56 to 58% = 0.12 to 0.16 (unnamed:
  [Pulsia](https://pulsia.studio/en/blog/make-a-house-bassline/)); another tech house tutorial says 60 to 65% = 0.2 to
  0.3 (unnamed, Attack's Beat Dissected). A deep house example 59% = 0.18 at 123 BPM (unnamed:
  [Attack, dusted deep house](https://www.attackmagazine.com/technique/beat-dissected/dusted-deep-house/)).
- Slap house 0: no source gave a figure; its bass and kick are programmed hard on the grid (ours).
- Kick, clap and the off-beat eighth never move; only the even sixteenths do.

## Taking a source tempo in
The aim is the smallest change to the voice. With source tempo `s`, style tempo `t` and `stretch` of the score (remix bars
per song bar), the voice is played at `speed = t / (s x stretch)`. Take the `stretch` of 0.5, 1 or 2 with `speed`
closest to 1 (ours). Then:

| speed | verdict (the repository's policy, `docs/REMIX-RESEARCH.md`, applied here) |
|---|---|
| 0.90 to 1.10 | clean |
| 1.10 to 1.15 | a stated risk; listen |
| anything else | poor fit: say so and offer another style |

So `most_stretch` in the file is 0.15. At 124 BPM: a 62 BPM song goes in as `stretch` 2 at speed 1.0; 112 as `stretch` 1 at
1.11; 140 at 0.89 (0.91 at 128). At the slow end, 118 BPM, a 105 BPM song is still within (1.12). A 75 to 100 BPM song fits
badly both ways. Speeding up does less harm than slowing down
([Berklee Online](https://online.berklee.edu/takenote/so-you-want-to-remix/)). Slap and tech records do use voices sped up
further as an effect; that is a choice to hear, not a default (ours).

## Drums
- **Kick** on steps 1, 5, 9, 13 in every variant (four on the floor, [Native Instruments](https://blog.native-instruments.com/how-to-make-a-slap-house-track)).
  Variants add a ghost or soft pickup before the next bar; slap adds a gap on beat 4 that leaves the vocal alone (ours).
- **Clap** on 5 and 13, with ghost pickups (ours). At least one house remixer drops the backbeat snare from a pop source
  (Attack's deconstruction of a house remix, seen only as a search summary).
- **Open hat** on 3, 7, 11, 15: the core of the off-beat feel
  (unnamed, [an Attack deep house beat](https://www.attackmagazine.com/technique/beat-dissected/deep-house-stripped-workout-beat-dissected/)).
- **Closed hat and shaker** in sixteenths with accents so swing is heard; a sixteenth shaker is the usual way to show it
  (unnamed, [an Attack tech house beat](https://www.attackmagazine.com/technique/beat-dissected/dirty-tech-house/)).
- **Rim and percussion** off the clap and off the open hat, to syncopate (Attack deep house beats, unnamed).
- **Fills** go in the last bar before a new 8 or 16 (ours).

## Bass
All registers and rhythms are (ours) unless marked. The root of the chord sounding at that moment, between E1 and D#2
(MIDI 28 to 39); slap and tech sit a little higher, F1 to E2, so that small speakers hear them.
- **piano:** off the beat, steps 3, 7, 11, 15, with octave jumps. The off-beat bass is the base of house
  ([Pulsia](https://pulsia.studio/en/blog/make-a-house-bassline/)).
- **tech:** rolling sixteenths that miss the kick, on three or four notes, changed by velocity and length
  ([The Producer School](https://theproducerschool.com/blogs/featured-blogs/building-a-rolling-bassline-like-chris-stussy-the-3-note-pattern-that-defines-modern-tech-house)).
- **slap:** short plucked notes between the kicks with octave answers; the bass follows the chord roots with octave jumps
  ([Native Instruments](https://blog.native-instruments.com/how-to-make-a-slap-house-track)). Every note ends before the next kick.
- **deep:** longer round notes after the kick, moving to the fifth, with an approach note on the last sixteenth. A single
  sub note under moving chords also works ([Attack on Kerri Chandler](https://www.attackmagazine.com/technique/passing-notes/kerri-chandler-chords/)).

## Chords
- Minor and major sevenths and ninths; for the minor ninth: root, minor third, fifth, minor seventh, ninth
  ([ModeAudio](https://modeaudio.com/magazine/turn-any-synth-into-a-deep-house-chord)). Third inversions are a deep
  house habit ([Attack on Kerri Chandler](https://www.attackmagazine.com/technique/passing-notes/kerri-chandler-chords/)).
- Piano stabs are short, and often pushed a sixteenth early
  ([MusicRadar, Chicago piano chords](https://www.musicradar.com/how-to/how-to-create-classic-chicago-house-spread-piano-chords),
  [Veena](https://www.veena.studio/make/house-chord-progressions)).
- Keep the right hand between C3 and C5, leave the root to the bass, move voices as little as possible (ours).
- **slap:** chords live in the intro, verse and break (pad, filtered); the drop is kick, bass, voice and hook (ours).

### Under a maqam melody or quarter tones
(ours; the sources only go as far as "modal, drones and pedal tones rather than Western progressions",
[Melodigging](https://www.melodigging.com/genre/arab-electronic), a crowd-written page)
- No thirds, sevenths or ninths that fight the melody's degrees. Use a drone on the tonic, root and fifth, or root,
  fourth and fifth.
- Nothing tempered may sit on, or a semitone from, a neutral degree. A piano cannot play the neutral note: leave it out
  of chords and give the hook to an instrument that takes cents.
- Bass stays on the tonic and moves to the fourth or fifth only where the melody does.
- The rhythm of the stab pattern stays, so the style is still house; only its notes thin out.
- The voice or the tune leads, it is not a background chop
  ([KICE, Magnetic Magazine](https://magneticmag.com/2026/11/kice-explains-arabic-house-and-sirocco-sessions/)).
- `cents` of the score tunes everything new to the singer.

## What plays the hook
The voice first: producers who remix pop often strip to the vocal and build on it
([Vince Clarke](https://www.musictech.com/news/vince-clarke-remixing-decisions-beginning/)), and MK cuts the vocal into
a second hook ([MK interview, Attack](https://attackmagazine.com/features/interview/mk-marc-kinchen/2),
[MusicRadar's MK lessons](https://www.musicradar.com/how-to/mark-mk-kinchens-10-essential-studio-lessons)). Purple Disco
Machine builds drums, then bass, and keeps the original intact on remixes (unnamed:
[15 Questions](https://15questions.net/interview/purple-disco-machine-shares-his-creative-process/page-1/),
[Wololo Sound](https://wololosound.com/entrevistas/wololo-sound-entrevista-a-purple-disco-machine/)).
- **piano:** the tune on piano or organ, or a chopped vocal riff. **tech:** a one- or two-beat vocal loop and a short
  stab. **slap:** the tune on a pluck an octave up, or its rhythm on the slap bass. **deep:** the voice, answered by a
  soft pluck or keys. (ours)

## Arrangements
Club forms run in blocks of 8 and 16 bars with a drums-first intro of 16 for the DJ
([Berklee](https://online.berklee.edu/takenote/remix-song-structure/),
[MusicRadar](https://musicradar.com/news/3-successful-track-arrangements-explained)). The style file has one per variant
(all ours, energies too): piano sings the song through with two drops (112 bars), tech brings the vocal loop early (104),
slap is radio length (88), deep opens into choruses without drops (104).

## Transitions
Riser and snare roll over the last 4 to 8 bars of a build, the roll going from eighths to thirty-seconds
(unnamed: [EDMProd](https://www.edmprod.com/how-to-make-tech-house/), [MusicRadar](https://www.musicradar.com/how-to/build-up-break-down));
then (ours) one beat of silence with only the voice, an impact and a crash on the drop, a downlifter into the break, and a
high-pass on the music rising through the build.

## Balance, ducking, space
- Duck the bass 3 to 6 dB under the kick, pads and chords 6 to 12 dB for an audible pump
  (unnamed: [audio.com](https://audio.com/blog/sidechain-compression)); release 100 to 120 ms in tech house (unnamed), about 6 dB
  before it is heard as pumping ([Attack](https://attackmagazine.com/technique/ten-production-tips-for-better-basslines/4)).
  Depth and time per variant within those ranges are (ours).
- Kick and bass stay in the middle and dry; everything else leaves the low end to them; width goes to chords, tops and
  effects (ours).

## How the file holds four variants
Drum, bass and chord patterns and arrangements carry `variant = "piano" | "tech" | "slap" | "deep"` (and say so in their
names); those without one serve all four. An arrangement takes the patterns of its variant and the shared ones, and the
loader checks that they are enough. Each variant's tempo, swing, loudness, bass sound and changes of balance and duck are
its `[variants.<name>]` table.

## Loudness
No variant asks more than -9 LUFS for the loudest 8 bars: that is the studio's one aim, for every style. `deep` asks less.
| variant | target (LUFS) | what releases are quoted at |
|---|---|---|
| `piano` | -9 | house releases, median -9.2, middle half -10.4 to -8.3 (33 tracks) |
| `tech` | -9 | tech house, median -8.9, middle half -10 to -7.9 (52 tracks) |
| `deep` | -10 | deep house, median -10.3, middle half -10.9 to -9.3 (41 tracks) |
| `slap` | -9 | no figure found for the style; "club masters -6 to -9" |

The medians are [Mixgraph's table](https://www.mixgraph.io/tools/lufs-meter), which does not say how its releases were
chosen. "Club -6 to -9" is [Mastering The Mix](https://www.masteringthemix.com/blogs/learn/song-mastering-for-cd-club-play-and-streaming).
Nothing here was measured by us.

## What was measured
All 33 drum patterns (211 hits) were put through the repository's two drum renderers once, with the variant's tempo and
swing, and each hit's onset compared with where the score's notation says it lies. The test
`tests/test_lean_producer_style_house.py` repeats the drum machine for all of them and the composer for a few.

| renderer | hits checked | median error | worst | left out |
|---|---|---|---|---|
| `booth/drummachine` (dry, no jitter) | 211 | 0.01 ms | 0.8 ms | nothing (soft hits played as normal ones) |
| `generative/compose` (reverb, limiter, up to 1.5 ms of loosening) | 165 | 0.6 ms | 3.3 ms | 46 ghost hits, which lie under louder hits' tails |

Onset: the first sample near the written time that reaches a fifth of the hit's peak and stands above what is still
ringing. This shows that the patterns land on the grid and swing as written. It says nothing about whether they sound good,
whether the sounds fit, or how the producer's own renderer (not built when this was measured) will place them. Bass and
chord rhythms were not rendered; a test checks that no moving bass note starts on a kick or rings into the next one.
**Nobody has heard any of it.**
