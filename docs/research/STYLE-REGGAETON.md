# Reggaeton as a remix style for the producer

Researched 1 January 2027 for `src/djai/lean/producer/styles/reggaeton.toml` (DJAI-685). The file is **implemented**; where its drum
hits land is **measured** (last section); **nobody has heard any of it**. "ours" below means our judgement, not a source.

## How far to trust the sources

- Stronger: two MusicRadar tutorials (S1, S2), a named producer showing a beat on video (S3), a musicologist's paper (S4), and a
  tempo count over 328 records (S5). Read in full, except S4: its passages on the drum loop and the producers.
- Weaker: tool and vendor pages, some likely machine-written (S6 to S16). S6 to S11 were read in full; **S12 to S16 only as
  search excerpts**. Where two of them disagree the file takes a middle and says so.
- No paid course or private session breakdown was read. A mix walkthrough of a hit record exists as a paid video; not bought.

## What it is, how it is known, what kills it

The dembow: a kick on every beat against a snare in 3+3+2, which is sixteenths 4, 7, 12 and 15 of the bar (S1, S2, S4, S6, S9).
The loop goes back to a Jamaican riddim of 1989/90 by way of Panama and Puerto Rico; a scholar writing about 2008 put it in over 80%
of productions (S4). Listeners know it by that figure, dry short drums, a sub that leaves room, a short minor loop, a short hook,
and the beat dropping out and coming back (S1, S3). It dies when the snare goes to 2 and 4, when the dembow moves, when kick and
snare swing, when a long kick smears the sub, or when the bass holds all through under full drums (S3: it takes the movement away).

## Variants

| Variant | BPM | Drums | Harmony and sounds | Sources |
| --- | --- | --- | --- | --- |
| classic (2000s) | 92 to 100 | raw snares whose sample swaps every 4 or 8 bars, roll at the bar's end, timbales, tom on 1 and 3, conga | strings, brass and orchestra stabs, marimba, harpsichord, guitar; chords stepping a half tone up or a tone down | S1, S4, S6 |
| pop (modern) | 88 to 100, usually 95 | cleaner, rim in verses, clap on 4 | four-chord minor loop (major too), plucks, nylon guitar, pads, simple sine sub | S3, S5, S6 |
| moombahton | 106 to 114 (file: to 112), usually 108 | four-on-the-floor house kick, clap on the dembow, open hat off the beat, tambourine, tom rolls | pitched lead with glide, detuned saws, filtered saw bass | S7, S8 |
| perreo (club) | 94 to 103 | hard kit, snare and clap on every dembow hit, fewer hats, fixed velocity | driven long 808, one dark synth figure, half-step (i to bII) colour, stops | S6, S13 |

In the file a pattern or arrangement with `variant` belongs to it, one without serves all four, and `[variants.<name>]` holds each
variant's own tempo range (classic 92 to 100, pop 88 to 100, perreo 94 to 103, moombahton 106 to 112), balance, ducking, swing
and loudness. The differences in level and loudness between variants are ours, apart from the sources named beside them.

## Tempo, and taking a faster or slower song in

- Released reggaeton: median 95, half of it 90 to 98, nine in ten 86 to 102; 2020 to 2026 median 92 to 94 (S5). Tutorials say 85
  to 100, some 110 and over (S2). Moombahton began as a 128 BPM house record slowed to 108 (S7, S8).
- A voice bears about 8 to 12% of tempo change before it sounds processed (S14). The file allows **10%** (ours).

| Source BPM | How it is taken | Remix BPM |
| --- | --- | --- |
| 81 to 101 | as it is | 88 to 102: pop, classic, perreo |
| 102 to 124 | as it is | 102 to 112: moombahton above 106 |
| 41 to 62 | half time (`"stretch": 2`) | 88 to 112 |
| 161 to 248 | counted double (`"stretch": 0.5`) | 88 to 112 |
| 63 to 80, 125 to 160 | does not fit | keep chops of it only, or take another style |

A slow ballad read by the splitter at 70 to 76 BPM is the painful case: 95 is +25 to +35%. `styles.fits` answers low there.

## Swing

Reggaeton is nearly straight. Sources give 52 to 56% on the sixteenths (S9), "moderate" (S2), 54% for moombahton (S8), straight
for moombahton (S7). In the score's unit (how late the second sixteenth comes, in sixteenths) 52 to 56% is 0.04 to 0.12. The file:
usual 0.06, most 0.12, **on hats, shaker and hand percussion only**. Swing on the snare would move the hits on 4 and 12, which are
second sixteenths, and leave 7 and 15.

## Drums

```
step   1 . . . 5 . . . 9 . . . 13. . .
kick   X . . . x . . . X . . . x . . .
snare  . . . X . . x . . . . X . . x .
```

- **Kick**: every beat, short, tail gone before the next; 1 and 3 may lean (S1, S2, S9). Variants: leaning, even, 1 and 3 only for a
  sung verse (ours), moombahton with a pickup in bar 2 (S7), perreo hard and equal (S13), muted on beat 4 before a chorus (S9).
- **Dembow snare**: which of each pair is louder differs (first: S7; second: S9), so both are there. Layers: extra hit on 10 (S2),
  ghost before the last hit every second bar (S6), a short roll closing each bar (S4), clap on 4 and 12 (S2), rim for verses (S6,
  S9), sixteenths closing four bars (S2), rising roll (S1). Sound is half the style: boxy, detuned, crushed or short and crisp, made
  wide (S1); swapping the sample is how a section changes (S1, S2, S4).
- **Hats**: few (S1: "you won't find many"): quarters (S2), eighths (S6, S9), holes in the second half (S9), one open hat on the
  "and" of 3 (S6), open off the beat for moombahton (S7), a sixteenth roll every second bar for the trap-leaning kind (S2, S6).
- **Shaker**: two soft two loud (S2), straight sixteenths (S2; added after the run on a real song), three others (ours),
  tambourine for moombahton (S7).
- **Hand percussion**: conga on the "and" of 1 and 3 (S6), resonant tom on 1 and 3 (S1), running conga (ours), five Arabic lines.
- **Timbales and fills**: beat-four run (S6), 3+3+2, half bar and pickup (ours, after S1's quick sixteenth figures), conga roll (S1).
  Fills belong to the last bar of a 4, 8 or 16 bar phrase (S1, S2).

## The dembow against Arabic rhythms

Each written as one 4/4 bar of sixteenths (D dum, T tek). Notation from S10 and S11; the skeletons only, real players fill and vary.

```
step      1 . . . 5 . . . 9 . . . 13. . .
dembow    K . . S K . S . K . . S K . S .     (K kick, S snare)
malfuf    D . . T . . T . D . . T . . T .     the dembow itself, hit for hit
khaleeji  D . . D . . T . D . . D . . T .     all on kick or snare
maqsum    D . T . . . T . D . . . T . . .     all but the tek on 3
saidi     D . T . . . D . D . . . T . . .     all but the tek on 3
baladi    D . D . . . T . D . . . T . . .     all but the second dum on 3
```

What follows (ours):

- **Khaleeji and malfuf songs** sit on the dembow with no change of feel; play the dum low and the tek with claps. Another chart
  ends the figure with two teks (steps 7 and 8); the second is off the dembow, so keep it soft (ours).
- **Maqsum, saidi, baladi**: the stroke on 3 falls one sixteenth before the snare on 4 and can sound like a stumble. Keep it as a
  ghost, or drop it; never move the snare to meet it.
- One Arabic line at a time, quieter than the dembow snare, panned a little off centre. The song's own percussion is a part of it:
  either keep it or replace it, not both at full level.
- Gulf percussion is layered and played with a swing no chart holds (S10); the lines here are a reduction.

## Bass and 808

- Simplest: sub on beats 1 and 3 (S1, S2). Fuller: on the 3+3+2 with the snare, fifth on the last "and" (S6). Every note starts on a
  kick or a dembow hit.
- The named producer (S3): a plain sine sub felt more than heard; a distorted synth bass for pre-chorus or bridge without drums;
  under the drums leave it open, bass then no bass, so the snare is felt.
- Perreo: long driven 808, E1 to A2 (S13). Moombahton: sine with the kick and off beats, filtered saw for bite (S8).
- Mono, no reverb, drive so small speakers hear it (S6). Tune to the song; under quarter tones stay on the maqam's tonic and fifth
  (ours). The score's bass has no glide of its own: that is the sound's job.

## Chords

- One chord a bar, two to four in a loop (S6, S16): i VI III VII, i VII VI VII, VI iv i VII, i iv; i bII for the dark kind; in
  major I V vi IV, V IV vi I. 73% of counted records are minor (S5). Classic loops step a half tone up or a tone down (S4).
- Voicing: close three-note chords round middle C, E3 to E5, high-passed near 200 Hz, the root left to the bass (S6, S16).
- Rhythm: on the dembow hits (S6, S16), piano off the beat (S6), guitar arpeggios in eighths (S6), one orchestra hit a bar for the
  old kind (S6). Pads only where the drums are out (S1, S3).
- **Under a maqam with quarter tones** (ours): no third over a bent degree; root and fifth, or one drone on the tonic; no chord with
  a note a semitone from a bent note; the rhythm may stay busy while the harmony stands still; tune the new music with `cents`.

## The hook

Short phrases of one or two bars with holes (S1, S6, S16). Pluck, marimba, nylon guitar for pop; strings, brass, harpsichord or a
bright lead for classic (S1, S4); a pitched lead with glide for moombahton (S7); one dark figure for perreo. A quarter-tone tune
goes on a pluck or lead that takes cents. It answers the singer. Dotted-eighth echo (S6).

## Arrangements (in the file, bars at 95 BPM)

| Name | Bars | Shape |
| --- | --- | --- |
| pop: song form | 92 | intro 8, verse 16, pre 4, chorus 16, verse 8, pre 4, chorus 16, bridge 4, chorus 8, outro 8 |
| classic: switching loops | 92 | intro 8, chorus 16, verse 16, chorus 16, verse 8, break 4, chorus 16, outro 8 |
| perreo: club edit | 88 | intro 8, chorus 8, build 4, drop 16, verse 16, build 4, drop 16, outro 16 |
| moombahton: two drops | 88 | intro 8, verse 8, build 8, drop 16, break 8, verse 8, build 8, drop 16, outro 8 |

Eight-bar blocks that alternate are the genre's form (S1, S4); the exact orders are ours.

## More energy than the original

Bring in the full dembow where the original has none; add layers section by section (clap, shaker, Arabic line, open hat); keep the
last chorus for all of them and the hook on an instrument an octave up; swap the snare sample between sections (S1, S4); take the
tempo up within the range; and take things away before they return: kick out on beat 4 (S9), everything out but the bass for a
bar and back on the first snare (S1), a bridge of voice and hook in reverb and low-pass, then dry at once (S3). Risers are small
and rare here (S1).

## A real remix move, and transitions

- A hit of the 2000s was reissued as a remix in which the producers swapped the synth bed for bachata-like guitars to meet a new
  audience, and inside the song the snare samples change every few bars to mark form (S4): the voice stays, the bed and the drum
  colour carry the change.
- The same producer example (S3) treats one loop by sections: drier hook, airier verse with reverb on the tune, a break with drums
  and bass gone and the tune filtered, then back.
- Transitions: a fill and a crash; a beat of silence under the voice; a two-bar timbale or snare roll into a drop; a reversed
  cymbal; a short downlifter into the bridge; clean drums to the last bar for the DJ (S2, S9, S13).

## Balance, space and loudness (quoted; none measured by us)

- Against the kick: snare -2 (must cut through, S1; a little under, S3), bass -1, voice +2 (S12 puts the voice 3 LU over the kick
  and the bass 1 over), hats -14, percussion -10, chords -10, lead -6. Apart from those two sources these numbers are ours.
- Bass ducks 4 dB under the kick over 0.3 beat: sources say 1 to 3 dB (S12), 4 to 6 dB with 80 to 120 ms release (S13). Chords,
  texture and song part 3 dB (ours).
- Sends: drums nearly dry (S6), voice a short room and an eighth echo (S12), lead a dotted-eighth echo and some hall (S6).
- Width: kick and bass mono, percussion to the sides (S12), snare a little wide (S1).
- Master: -8.5 LUFS. Guides give -8 to -10 for released reggaeton (S15) and -8 to -6 (S12); old records read quieter. One vendor
  reports the top 20 of a global chart in October 2026 at -8.1 LUFS on average, -11.1 to -5.1 (a facebook.com/izotopeinc post,
  excerpt only; chart pop, not reggaeton).

## What was measured

`tests/test_lean_producer_style_reggaeton.py` renders every bar of all 41 drum patterns that have a hit (44 bars, 253 hits) with the booth's drum
machine and finds the hits in the audio by matching the drum's own sound: largest distance from the written place 0.0 ms at 95 and
108 BPM straight, and at 95 BPM with swing 0.12 (also 0.06 in a one-off run). The same finder does see a hit moved by a step.

It cannot tell: how anything sounds; the soft and ghost levels (that machine has two strengths); whether the producer's own
instruments start their sound at the note (a slow attack or a clap's pre-hits would move what is felt); bass, chords and
arrangements, which were only checked for form.

## Not done

- No reggaeton record was measured for tempo, loudness or balance: the song store names no genre and none was bought.
- Nothing by ear. Levels, sends, width and every energy range are first guesses for the checks and the listening model to correct.

## Sources

S1 to S16 are listed with what was taken from each in the style file's `sources`.
