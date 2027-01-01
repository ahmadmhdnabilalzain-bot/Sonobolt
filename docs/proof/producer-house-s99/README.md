# Vocal house on store song 99, by the owner's rules of 1 January 2027 (DJAI-701 to 705)

A score written by hand in house's piano variant (no paid model planned it), rendered and checked on the joined producer
tree (`claude/producer-join-20270101` at `c7f551a7`). **Measured. Heard only by a listening model. No person has heard it.**
The audio is not in Git; `score.json` renders it again. The first version of 1 January (168 bars, sung line only, piano
stabs) is in this folder's history and is replaced.

- `score.json`: numbers, chord names, sound names and times of takes. No note of the song's melody.
- `checks.json`: the check lines of this render, as `checks.check` wrote them.

## The plan of the whole song (made before the score)
Song 99: 124 BPM, D minor; sung almost throughout, with one instrumental break of 14 bars (song bars 76.5 to 90.3) whose
figure comes back after 6 bars. Remix: 125 BPM (the human remix's tempo), 160 bars (5:07), the singer at his own pitch.

| Remix bars | Section | What plays |
|---|---|---|
| 1-16 | intro | kit; from bar 9 the song's own opening instruments, filtered, and held piano chords |
| 17-48 | verse | the singer (song 12.5-44.5) over the song's own instruments, held piano; bass from bar 33 |
| 49-56 | build | the most repeated sung line whole, then a bar, half a bar, a beat; clap roll; one silent beat |
| 57-72 | drop 1 | **the song's recorded instrumental hook** (song 77-89, 77-81), new kit, bass, piano chords |
| 73-80 | break | the singer comes back (song 90.25 on) with the song's instruments, no kick |
| 81-104 | verse | the singer (to song 121.75) over a soft kick; bass from bar 89 |
| 105-120 | chorus | the singer (song 121.75-136.5), piano answering at the end of each bar |
| 121-128 | build | as the first |
| 129-144 | drop 2 | the recorded hook again; in bars 137-144 short chops of the singer answer it |
| 145-160 | outro | drums only at the end, for the DJ |

Rules and how they are met:
- **The drop's tune** is the song's own recording (its instrumental stem over the break). No synth or piano plays a tune.
- **Piano** (`keys.house_piano`): chords and answers only.
- **Swing:** the song's drum part has its off sixteenths 6 to 11 ms late (median; 0.8 and 0.3 ms on the beats and halves);
  hat, shaker, percussion, ride and piano take swing 0.08.
- **Drums:** `kit.house_*` of the hits builder.
- **Lyrics:** all 11 distinct sung lines (below).

## The distinct lines, by bar (no text)
Lines were grouped by hand from the word transcriber's phrases; a credit line it invented at song bar 90 is left out.

| Line | First sung (song bar) | First heard (remix bar) |
|---|---|---|
| 1 | 12.6 | 16.6 |
| 2 | 14.6 | 18.6 |
| 3 | 17.6 | 21.6 |
| 4 | 20.6 | 24.6 |
| 5 | 22.6 | 26.6 |
| 6 (most repeated) | 25.6 | 29.6 |
| 7 | 90.4 | 72.4 |
| 8 | 95.5 | 77.5 |
| 9 | 98.5 | 80.5 |
| 10 | 106.6 | 88.6 |
| 11 | 116.6 | 98.6 |

Counted by single words instead, the takes hold 68 of 102 distinct transcribed words (67 %) with exact spelling and 86 %
when near spellings of the same word count (the transcriber writes a repeated line differently each time). Both are
counts of a speech model's output, not of the lyric sheet.

## Checks
36 ok, 6 unsure, **0 faults**, 2 not measured (`tune`: no instrument plays a tune, on purpose; `old_drums_trace`: blind on
this song, `old_drums` on the takes found none). Master -10.1 LUFS (the score asks -9), true peak -1.1 dBTP. The singer is
found in 96 % of the 77 bars that should have him, within 4 ms of place; drums within 8 ms of the grid; the new instruments
+4 cents (as the singer); no lead or chord covers the voice in 80 sung bars; drop 1 is +2.7 in strength over the chorus
with the singer left out.

The six unsure: `energy_sections` (drops -1.0 against the original's strongest 8 bars), `energy_curve` (build 1 measures
under verse 2), `kick_key` (kick at 50 Hz, 1.6 semitones off), `tone` (200 Hz in the drops 3 dB leaner than the leanest of
four human remixes), `loudness`, `second_drop` (differs by 2.4 dB).

## Beside the human remix of song 99
Whole mix of 8 bars, measured by `drum_judge.measure` as `docs/research/producer/remix-parts.json` measured the human one
(drop: its bars 103-110; under the singer: its bars 140-147). Parts are not set side by side: theirs went through our
splitter, which moves the kick's low end into another part, and ours are the rendered tracks.

| | Drop, ours | Drop, human | Under singer, ours | Under singer, human |
|---|---|---|---|---|
| Peak over RMS, dB | 9.0 | 8.3 | 10.1 | 8.5 |
| Side against middle, under 120 Hz | -44 | -12 | -38 | -20 |
| 120-500 Hz | -11 | -5 | -10 | -6 |
| 500 Hz-2 kHz | -5 | -3 | -12 | -4 |
| 2-8 kHz | -4 | -2 | -13 | -5 |
| over 8 kHz | -1 | -1 | -2 | -1 |
| Third octaves 40 Hz-12.8 kHz, mean difference | 2.7 | | 2.4 | |

Where it differs most: ours is 4 to 5 dB leaner at 200-400 Hz and 3 to 6 dB at 2-8 kHz in the drop, 4 dB heavier at 50 Hz,
and clearly narrower, above all under the singer. These are differences from one remix, not faults by themselves.

## What the listening model said (leads, not verdicts)
`qwen` listener, 16 kHz mono clips, every comparison in both orders, about US$0.32 by token counts (not a bill).
- Heard first, the original: named an oud carrying it, a "microtonal ornamentation" to keep, and in the break "driving
  rhythm and melodic hook". It got the tempo wrong once and could not tell chorus from verse.
- **Candidates for the drop**, bars 57-65 against the original's break: the recorded hook was "the same song" in both
  orders, the chopped-singer drop was not. As a drop it preferred the recorded hook to the chops: the hook was chosen.
- The finished remix: "same song as the original" in both orders at drop 1, verse, chorus and drop 2; the singer clearly in
  front; the drop hits (+9.2 dB from build to drop). "Is the song recognised in the hook" turned with the order of the
  question this time (it had been yes on the version before), so it is not claimed. It heard the style as "house music"
  and once as "eurodance". It reported sudden cuts at bars 23, 56 and 80, each said once and not to be relied on (56 is
  the build's chop).
- Between the last two versions, and between drop 2's end and drop 1: no answer.

## What is left
- A person's ears.
- Width and the 200-400 Hz and 2-8 kHz leanness against the human remix.
- The chords are an estimate from the material; `pitch_clash` found little (5 %), which is not the same as their being right.
