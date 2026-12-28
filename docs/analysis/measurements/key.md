# Key detection: measurement (ledger DJAI-491)

Measured 22 Dec 2026. Numbers are agreement with the labels of openly licensed test sets, not accuracy on
customer music. No rekordbox (or other DJ software) output exists to compare with, so no claim of matching or
beating one is made. There is no permissively licensed EDM, hip-hop, pop or Arabic set with key labels
(`../OPEN-TEST-DATA.md`), so those genres are **not measured**.

## What changed

`setplan.estimate_key` now runs `analysis/key_model.py`: long-window peak chroma, a median-filter harmonic mask
against drums, whitening, one tuning offset removed, triad votes and first/last chord, weighted towards tonal
blocks, scored by a linear model whose 2 x 73 weights are shared by all twelve tonics (`key_weights.py`). The old
method is still there as `profile="krumhansl"` / `"temperley"`. No new dependency (numpy, scipy).

## Data and split

| Set | Licence | Used | Tuning half | Held-out half | Split rule |
|---|---|---|---|---|---|
| GuitarSet (solo acoustic guitar, 20-30 s) | CC BY 4.0 | 360 excerpts | 180 | 180 | players 0-2 / 3-5 |
| Freesound Loop Dataset, expert key labels, CC0 and CC BY sounds only | CC0 / CC BY 3.0 | 170 loops, one agreed major/minor label | 89 | 81 | by uploader |
| AAM (synthetic songs with key changes), songs 2001-2120 as far as downloaded (85) | CC BY 4.0 | up to 3 key runs of 15-45 s per song | 117 | 117 | even / odd song |

Weights were fitted, and every constant chosen, on the tuning half only. GuitarSet players in both halves play
the same lead sheets, and AAM songs in both halves come from the same generator, so both held-out halves are
easier than new material. The fitted weights contain no audio; the training data ask for attribution (CC BY).

## Held-out results

Full mixes (no stem separation). `exact` = tonic and mode; `weighted` = the usual key score (exact 1, fifth above
0.5, relative 0.3, parallel 0.2). `edm` is the second method `estimate_edm`.

| Set (n) | Method | exact % | weighted % | fifth % | relative % | parallel % | other % |
|---|---|---|---|---|---|---|---|
| GuitarSet (180) | before: Krumhansl | 38.9 | 51.4 | 13.3 | 16.1 | 5.0 | 26.7 |
| | Temperley | 50.6 | 60.4 | 10.6 | 13.3 | 2.8 | 22.8 |
| | edm | 48.9 | 58.9 | 12.2 | 10.6 | 3.9 | 24.4 |
| | **after** | **60.0** | **68.1** | 6.7 | 12.2 | 5.6 | 15.6 |
| Freesound loops (81) | before: Krumhansl | 38.3 | 47.3 | 9.9 | 8.6 | 7.4 | 35.8 |
| | Temperley | 33.3 | 41.4 | 7.4 | 11.1 | 4.9 | 43.2 |
| | edm | 46.9 | 53.3 | 6.2 | 6.2 | 7.4 | 33.3 |
| | **after** | **45.7** | **53.8** | 6.2 | 8.6 | 12.3 | 27.2 |
| AAM key runs (117) | before: Krumhansl | 49.6 | 60.9 | 9.4 | 21.4 | 0.9 | 18.8 |
| | Temperley | 50.4 | 61.5 | 2.6 | 32.5 | 0.0 | 14.5 |
| | edm | 57.3 | 68.8 | 5.1 | 29.9 | 0.0 | 7.7 |
| | **after** | **71.8** | **79.7** | 3.4 | 20.5 | 0.0 | 4.3 |
| Mean of the three sets | before: Krumhansl | 42.3 | 53.2 | | | | |
| | edm | 51.0 | 60.3 | | | | |
| | **after** | **59.2** | **67.2** | | | | |

On the loops the new method is level with `edm` (within one loop on exact). Loop labels are noisy and many loops
hold one or two notes.

AAM whole songs where one key covers more than half the song (28 held-out songs): exact 71.4 %, weighted 77.5 %.

## Certainty (held-out, all sets together)

| Word | Margin | Items | exact % |
|---|---|---|---|
| low | below 0.20 | 135 | 35.6 |
| medium | 0.20 to 0.60 | 168 | 67.9 |
| high | 0.60 and up | 75 | 89.3 |

The margin is a heuristic, not a probability. `setplan.transition_score` gives the key full weight from a margin
of 0.05, a threshold set for the old correlation margin; it should be revisited (0.2 matches "low" above).

## Key changes (AAM, whole songs; 12 s window, switch cost 12, chosen on the tuning half)

| Half | Songs | Time in the right key: one key per song | tracked | Change precision | Change recall (within 8 s) |
|---|---|---|---|---|---|
| tuning | 42 | 44.4 % | 60.3 % | 83.3 % | 42.3 % |
| held-out | 43 | 45.2 % | 56.0 % | 94.9 % (137 reported) | 44.2 % (of 294) |

A change was reported in 6 of 180 held-out GuitarSet excerpts and 3 of 81 loops (no changes are labelled there).
AAM often changes key for a few seconds only; segments under 12 s are not reported.

## Major/minor fit ("uncertain" mode)

`mode_status` is `uncertain` when too little of the chroma is on the scale, the third is weak or absent, a flat
second replaces the second, or one of the 2nd/3rd/6th/7th sits between semitones. Synthetic tests: quarter-tone
Rast and Bayati, Hijaz and bare fifths are flagged; plain major and minor are not. **No real maqam recording with
a licence we may use was available.** A false flag rate is visible on labelled Western audio:

| Held-out set | flagged | exact when clear | exact when flagged |
|---|---|---|---|
| GuitarSet (jazz, funk included) | 18.9 % | 65.1 % | 38.2 % |
| Loops | 44.4 % | 55.6 % | 33.3 % |
| AAM | 2.6 % | 71.9 % | 66.7 % |

## Robustness (60 held-out items, 20 per set; same answer as on the unchanged audio)

| Change | after | before (Krumhansl) |
|---|---|---|
| MP3 128 kbit/s | 55 | 58 |
| tempo -3 % / +3 %, pitch kept | 51 / 52 | 52 / 53 |
| speed -2 % / +2 % (pitch moves 35 cents) | 53 / 53 | 38 / 39 |
| speed -3 % / +3 % (51-53 cents): same key | 18 / 13 | 14 / 9 |
| speed -3 % / +3 %: moved one semitone with the speed | 37 / 40 | 24 / 28 |

At 3 % speed the pitch is half-way to the next semitone, so either neighbour is a fair reading. All five MP3
disagreements had a margin below 0.2 ("low") on the unchanged audio. The MP3 test is worse than before by three
items; it also ran on 22.05 kHz mono, which is harsher than a normal file.

## Choices tried on the tuning half (5-fold, mean weighted score of the three sets)

Combined chroma+bass as the second vector 74.5; bass as its own vector 73.0; both 73.0. With the earlier design,
dropping the triad votes cost about 4 points and dropping first/last chord about 4 (mostly on AAM, where the
generator tends to start a part on its tonic). Turning tuning correction off changed little (these sets are close
to A440); it is kept for detuned audio.

## Other models: licences read, none used

| Model | What was read | Used |
|---|---|---|
| S-KEY (deezer/s-key) | code MIT; README: "The MIT license **does not** apply to the model weights in skey.pt ... only for non-commercial research purposes" | no, not even evaluated |
| madmom key CNN | LICENSE: data/model files CC BY-NC-SA 4.0 | no |
| Essentia key models | models page: CC BY-NC-SA 4.0; library AGPL-3.0 | no |
| key-cnn (hendriks73) | AGPL-3.0 | no |
| libKeyFinder | GPL-3.0 | no |

The ANALYSIS-SPEC row that calls S-KEY "MIT" covers the code only.

## Limits

- Vocals are not used by the primary method (other+bass stems); not measured either way.
- Measured on full mixes; the engine passes separated stems, which was not measured.
- Major and minor only; modes (Dorian, Phrygian, maqam) get a tonic and the nearer of the two codes.
- Relative major/minor is still the most common error on AAM (20 %).

## Re-measured after the merge (22 Dec 2026): no change made
Same method (`estimate_key` on the current code), GuitarSet and Freesound loops fetched again; Essentia
`KeyExtractor` (default settings, test tool only) on the same files.

| Exact % | tune | held-out | Essentia tune | Essentia held-out |
|---|---|---|---|---|
| GuitarSet (180 / 180) | 73.9 | 60.0 | 59.4 | 42.8 |
| Freesound loops (89 / 81) | 62.9 | 45.7 | 62.9 | **70.4** |
| AAM key runs (222 / 216, 160 songs) | 78.8 | 72.7 | not run | not run |

- The baseline's failure (a minor song read as the major on the same tonic) is gone where it was seen: the
  engine got all 32 `synth_hard` songs and the 12 AAM scoreboard songs right. Held-out minor read as parallel
  major: GuitarSet 0 of 60, loops 4 of 42.
- The scoreboard's 24 GuitarSet excerpts: 62.5 % (baseline run 37.5 %), Essentia 54.2 %.
- Through separated stems (OTHER+BASS, what the engine passes), held-out, mix -> stems: GuitarSet every third
  excerpt (60) 51.7 -> 51.7; loops (75 of 81) 46.7 -> 49.3. Stems do not cost accuracy.
- Tried and not kept: adding a key-profile correlation to the fitted scores, and refitting the weights with two
  more chroma summaries (five-fold on the tuning half: no gain; held-out within 1.5 points).
- Still weak: the loops, where Essentia is far ahead on the held-out half but level on the tuning half. Nothing
  measured on the tuning half points to a fix. No full commercial songs with key labels were measured.

## The 52 test songs: our key against other finders (28 December 2026)

**Agreement, not accuracy**: nobody has labelled these songs. Ours = `setplan.estimate_key` on the stored bass and melody
stems; Essentia 2.1b6 `KeyExtractor` (default and `edma` profiles) and Mixxx 2.4 (`qm-keydetector`) on the full mix.
Measuring sticks only; nothing of theirs is in the engine. "Arabic" = 23 songs whose vocals Whisper hears as Arabic.

| | all (52) | Arabic (23) | other (29) |
|---|---|---|---|
| ours = Essentia / Essentia `edma` / Mixxx | 34 / 34 / 28 | 14 / 15 / 11 | 20 / 19 / 17 |
| `edma` and Mixxx agree; ours agrees with them | 30; 23 | 12; 9 | 18; 14 |
| our margin high (0.6 up): differ where the two agree | 1 of 7 | 1 of 4 | 0 of 3 |
| medium (0.2 to 0.6) | 1 of 13 | 0 of 3 | 1 of 10 |
| low (under 0.2) | 5 of 10 | 2 of 5 | 3 of 5 |
| we say the mode is not major or minor for sure | 16, 23, 33 | 33 | 16, 23 |

- Sure and contradicted by both: song 34.
- A low margin is where we disagree: the DJ should treat a low-margin key as "not sure".
- The weights were learned from GuitarSet (CC BY 4.0), the Freesound Loop Dataset (CC0 and CC BY sounds) and AAM
  (CC BY 4.0). None is pop, dance, hip-hop or Arabic. **No labelled real set of those kinds with a licence we may use is
  known, so that the 90.5 % holds there is not shown.** OpenKeyScan was not run (its repository is outside this
  session's access).
