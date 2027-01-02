# Which songs of the library can each remix style take? (tempo only), 1 January 2027 (DJAI-685)

## Short answer
- Of the **52 songs with a recorded tempo, one fits no style** (song 51, 78.85 BPM; it needs 11.6 % and reggaeton allows 10 %).
- The real gap is **choice**: 11 more songs (85 to 96 BPM) fit **reggaeton only**. Afro house and club leave out 23 of the 52.
- **This is 52 of 243 songs**, the first 52 store numbers, not a random sample. I found no recorded tempo for the other 191.

## Per style
"Band" is the source tempo that goes straight in: `low / (1 + most_stretch)` to `high / (1 - most_stretch)`.

| Style | Remix BPM | Stretch limit | Straight band | Straight | Half | Double | Fits | Does not fit |
|---|---|---|---|---|---|---|---|---|
| afro_house | 118-124 | 12 % | 105.4-140.9 | 29 | 0 | 0 | 29 | 23 |
| club | 122-130 | 8 % | 113.0-141.3 | 24 | 0 | not taken | 24 | 28 |
| house | 118-128 | 15 % | 102.6-150.6 | 33 | 0 | 0 | 33 | 19 |
| amapiano | 108-117 | 10 % | 98.2-130.0 | 34 | 0 | 0 | 34 | 18 |
| reggaeton | 88-112 | 10 % | 80.0-124.4 | 36 | 0 | 0 | 36 | 16 |
| **any of the five** | | | | | | | **51** | **1** |

Half and double take nothing here because no reading lies below 78 or above 141: slow songs that could be counted either way
already stand at one of the two counts.

Styles open to a song: none 1, one 11, two 7, three 10, four 14, all five 9.

The 12 songs with reggaeton only or nothing (store number: BPM): 51: 78.85 (nothing); 14: 85; 16: 86.5; 48: 87; 35: 90.85;
19: 92; 26: 92; 18: 92.3; 52: 93.1; 43: 93.6; 49: 95.7; 44: 96.1.

## What single change covers most of the rest
For "fits none" the rest is one song: raising reggaeton's limit from 10 to 12 % takes it (or it is remixed from chops).

For the 12 that have no second style:

| Change | How many of the 12 gain a style besides reggaeton | Cost |
|---|---|---|
| Stretch limit of the other four raised to 12 % | 0 | none worth it |
| ... to 15 % | 2 | |
| ... to 20 % | 9 | the singer sounds processed (one source says so of 24 %) |
| **One slow band at 94-102 BPM, limit 12 %** (reach 84 to 116) | **11** | a new thing to build; no source read for the Afro house file supports a four-on-the-floor remix this slow |
| ... at 96-104 BPM, 12 % / 8 % | 10 / 8 | |
| Phrases re-placed on the new grid instead of stretched | all 12, by tempo | inside a line the singer keeps their own pulse: at 93 under 118 BPM drums the two differ by 27 % |

**By count, among changes that keep the singer on the beat, one slow band covers most (11 of 12).** Re-placing phrases removes
the tempo limit altogether but only lets the singer sit right where they sing freely (a mawwal, long held lines); for rhythmic
singing the syllables will not fall on the beat. Our judgement: change no stretch limit for now, let reggaeton (and chops)
serve these songs, and before building a slow band make one by hand on one song and have it heard.

The format has one `[tempo]` per style: a `variant` cannot have its own range. A slow variant needs either that in `styles.py`
or a style file of its own.

## Method
- Tempos: the table "The 52 test songs" in `docs/analysis/measurements/mixxx.md`, column BPM, by store number. No audio was
  fetched or analysed for this page. The store's index lists 243 songs (1.59 GB); no tempo list for them was found in the
  repository, and the split-song archives looked into hold audio only.
- Styles: each `[tempo]` table as it stood on its builder's branch (club 5287e87a, house f971ce06, amapiano f03a06db,
  reggaeton 3e23777f; afro house as in this commit).
- Rule, as `styles.fits` applies it: a way of taking fits when the nearest tempo of the style's range is within
  `most_stretch` of the source taken that way (as it is, doubled for half time, halved for double).

## Limits
- 21 % of the library, and an unrandom part: the other songs may spread differently.
- The tempos come from the analysis grid; no hand-checked truth exists for these songs, and the choice between a tempo and its
  double is the engine's.
- One number a song hides a change of speed: song 35 runs near 148 BPM until about 1:20 and later 92
  (`docs/handover/2026-12-22.md`), so the 90.85 listed here is wrong for its first part. Song 51 drifts.
- Tempo says nothing about whether the remix sounds good. Nothing was listened to.
- To cover all 243: read a tempo from an excerpt of each recording. Not done: the builders' brief allows a few songs, never all.
