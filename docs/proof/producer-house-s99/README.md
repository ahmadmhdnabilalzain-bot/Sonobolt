# Vocal house on store song 99 (1 January 2027; DJAI-701 to 705, 711)

A score written by hand in house's piano variant, no paid model. **Measured. No person has heard it.** The audio is not in
Git; `score.json` renders it again. `checks.json` holds the check lines of this render.

Rendered on the join at `c7f551a7` with the devices (`9908fbee`, the widener), standards (`46e9260b`) and voice (`07508f5e`)
commits laid on top. **The score needs the widener**: it will not render on a tree without the devices commit.
`score.json`: numbers, chord names, sound names and times of takes; no note of the song's melody.

## Latest version (2 January 2027): two different builds, width held to the mono limit
`score.json` and `checks.json` are now this version: the one below with the two builds made by the build tool
(daw-survey `f1af25e7`), the width set by the lead's mono rule, and rendered on train 2 (`27082ea9`) with the checks
builder's gate (`382374ec`). **48 checks ok, 11 unsure, 0 faults, 3 not measured; gate 0 faults, 1 not measured
(`lead_share`).** No person has heard it.

| Gate row | Build 1 → drop 1 | Build 2 → drop 2 |
|---|--:|--:|
| The four bars before, dB under the drop | -6 | -4 |
| Bars right before the drop without low end | 8 | 2 |
| Kind | looped singer, thrown words, reverse | tom roll, sub drop, a growing room |

The builds differ by 4.2 dB in the sound picture (2.5 asked). Attack 8.2 and 8.1 dB; peak over average 12.3 dB; loudest
8 bars **-11.1 LUFS** (the gate passes it; -9 is the aim, and the version below reached -9.8 on the older master).
Mono: the most a third octave loses is 1.2 dB or less in every section but build 1 (1.8 dB at 8 kHz). Left-right in the
sung chorus is 0.94: as wide as the mono rule allows (0.80 was a wish). The shaker and hats are narrowed in this score to
keep the rule; the cure belongs in the kit (`kit.house_shaker`, `kit.house_openhat`, `kit.house_hat` are as wide as they
are loud at 12.8 kHz). The one build remark left unsure: build 2's lows go in one bar (143).

The tables and figures below are of the version before it (`d5ccc77d`).

## The plan of the whole song
Song 99: 124 BPM, D minor; sung almost throughout, with one instrumental break of 14 bars (song bars 76.5 to 90.3) whose
figure comes back after 6 bars. Remix: 125 BPM, 176 bars (5:38), the singer at his own pitch, the song's order kept.

| Remix bars | Section | What plays |
|---|---|---|
| 1-16 | intro | kit; from bar 9 the song's own opening instruments, filtered, and held piano chords |
| 17-48 | verse | the singer (song 12.5-44.5) over the song's own instruments, held piano, a light bass |
| 49-56 | build | the most repeated sung line whole, then cut shorter and shorter; clap roll; the lows leave step by step |
| 57-72 | drop 1 | **the song's recorded instrumental hook** (song 77-89, 77-81), kit, bass, piano chords |
| 73-88 | chorus | the second half of the first chorus (song 60.5-76.4), piano answering |
| 89-96 | break | the singer comes back (song 90.35 on), no kick, the bass stays |
| 97-120 | verse | the singer (to song 121.75) over a soft kick and bass |
| 121-136 | chorus | the singer (song 121.75-136.5), piano answering |
| 137-144 | build | as the first |
| 145-160 | drop 2 | the recorded hook again; in bars 153-160 short chops of the singer answer it |
| 161-176 | outro | drums for the DJ |

- **The drop's tune** is the song's own recording; no synth or piano plays a tune. **Piano** plays chords and answers only.
- **On the recording**: EQ and the widener only.
- **Swing**: the song's off sixteenths lie 6 to 11 ms late (median); hat, shaker, percussion, ride and piano take 0.08.

## The lines kept: 75 % (`voice_plan.share`, the voice builder's one count)
**The earlier version of this page said "all 11 distinct lines". That was my own grouping by eye and it was wrong: by the
agreed measure that version kept 60 %, under the owner's 70 %.** The chorus in bars 73-88 was added for this.
`share` finds 25 distinct lines and weighs each by its length. No text here.

| Line | First sung (song bar) | Bars | Times sung | Kept | Heard from (remix bar) |
|--:|--:|--:|--:|--:|--|
| 1 | 3.0 | 1.1 | 1 | 0 % | - |
| 2 | 4.6 | 2.3 | 2 | 0 % | - |
| 3 | 7.6 | 1.6 | 1 | 0 % | - |
| 4 | 11.4 | 2.7 | 2 | 100 % | 32.6 |
| 5 | 14.2 | 3.0 | 3 | 100 % | 18.2 |
| 6 | 17.5 | 2.8 | 4 | 100 % | 21.5 |
| 7 | 20.6 | 1.7 | 1 | 100 % | 24.6 |
| 8 | 36.6 | 4.9 | 1 | 100 % | 40.6 |
| 9 | 44.6 | 1.8 | 1 | 0 % | - |
| 10 | 46.6 | 3.9 | 3 | 100 % | 124.5 |
| 11 | 50.5 | 2.0 | 2 | 96 % | 49 (the build's line) |
| 12 | 60.5 | 4.9 | 1 | 100 % | 73.0 |
| 13 | 65.6 | 7.9 | 1 | 100 % | 78.1 |
| 14 | 73.6 | 3.1 | 1 | 95 % | 86.1 |
| 15 | 90.3 | 5.2 | 1 | 100 % | 88.3 |
| 16 | 95.5 | 11.0 | 2 | 100 % | 93.5 |
| 17 | 106.5 | 2.0 | 1 | 100 % | 104.5 |
| 18 | 108.5 | 3.0 | 1 | 100 % | 106.5 |
| 19 | 111.7 | 2.8 | 1 | 100 % | 109.7 |
| 20 | 114.5 | 2.0 | 1 | 100 % | 112.5 |
| 21 | 116.5 | 3.0 | 1 | 100 % | 114.5 |
| 22 | 121.8 | 2.4 | 1 | 100 % | 121.8 |
| 23 | 128.6 | 7.9 | 1 | 100 % | 128.6 |
| 24 | 136.5 | 6.9 | 1 | 0 % | - |
| 25 | 143.6 | 11.3 | 1 | 0 % | - |

## Width and the 2 to 8 kHz band, before and after
"Before" is the score pushed earlier the same day (`01d9b549`), "after" this one, both rendered on the same tree and
measured by the same code the 243 released recordings were measured with (`passage.figures`; their loud passages, mostly
pop, not sorted by style). What changed: the devices' finishes on piano, hats, shaker, ride and clap; the widener and a
high shelf on the two takes of the song's instruments; the hook lifted 6.5 dB (the lead's rule); a little more room and
echo on the voice; and the structure above.

**Left against right** (1 is mono). Releases, 10th / 50th / 90th percentile: 0.53 / 0.74 / 0.95.

| | Drop 1 | Drop 2 | Under the singer (chorus) | Verse 1 |
|---|--:|--:|--:|--:|
| Before | 0.88 | 0.89 | 0.92 | 0.94 |
| After | 0.72 | 0.72 | 0.89 | 0.92 |

The drops now sit at the releases' middle. **Under the singer it hardly moved**: inside their range, still narrow. The
releases are measured on loud passages, not on sung passages, and none was measured for width band by band.

**Third octaves, 2 to 8 kHz**, dB against the passage's whole power:

| kHz | 2.0 | 2.5 | 3.2 | 4.0 | 5.1 | 6.4 | 8.1 |
|---|--:|--:|--:|--:|--:|--:|--:|
| releases p10 | -20.1 | -20.9 | -21.8 | -23.0 | -25.4 | -25.4 | -26.6 |
| releases p50 | -17.2 | -17.5 | -17.8 | -19.5 | -21.9 | -21.9 | -22.6 |
| releases p90 | -14.7 | -14.7 | -14.4 | -16.2 | -18.4 | -18.4 | -19.0 |
| drop 1 before | **-21.6** | -20.3 | **-22.3** | **-24.3** | -24.3 | -24.1 | -25.2 |
| drop 1 after | -19.3 | -17.1 | -18.2 | -20.5 | -22.1 | -22.7 | -24.0 |
| chorus before | -17.6 | -19.4 | -17.8 | -21.2 | -23.2 | -24.6 | -24.9 |
| chorus after | -16.3 | -18.3 | -16.5 | -20.1 | -22.6 | -24.4 | -24.5 |

Bold: under the releases' 10th percentile. After, every band is inside p10-p90; most are still under the middle.

## Checks and the standards
**44 ok, 10 unsure, 1 fault, 3 not measured** (before, on the same tree: 42, 9, 4, 3). Master -9.8 LUFS.
- **The one fault, `motif`**, says the drops have no lead or riff. The check counts only a lead played by a sound; the drop's
  lead here is a take of the song's recording, which it does not look at. To the checks' owner.
- Fixed since before: `low_runs` (bass under the singer and in the break), `kick_sound` (kick tuned to 55 Hz), `builds`
  (the lows leave step by step).
- Unsure: `energy_sections`, `voice_time` (the added chorus starts two beats off the song's bar lines), `tone` (504 Hz in
  the drops 4 dB over the fullest of four human remixes), `balance` (piano lower than the style in the drops, singer
  higher), `second_drop`, `source` (nothing above 15.8 kHz in the recording), and `pads`, `mangled`, `glue`, `throws`
  (steps this score does not take).
- The standards (`standards.judge`) still report: **a hit loses 4.7 dB of attack between the tracks and the mix (1 allowed;
  it was 7.6)**, the quiet chop answers in drop 2 count as a hidden voice (6 bars), and drop 2 is 0.06 LU under the range's
  floor. The first is the largest thing left: the master is still squashing the hits.

## What was asked of a listening model
On the earlier version only, and not on this one. The `qwen` listener failed the lead's exam on 1 January on whole remixes
and on drums, so its answers prove nothing and none is quoted here. About US$0.32 by token counts was spent, not a bill.

## What is left
- A person's ears. None of the above says it sounds good.
- The attack the master takes from the hits; width under the singer.
- The chords are an estimate from the material; `pitch_clash` found little, which is not the same as their being right.
