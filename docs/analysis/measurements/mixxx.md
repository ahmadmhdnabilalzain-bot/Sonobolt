# Engine against Mixxx on the same files (27 December 2026, DJAI-538)

Mixxx 2.4.0 (Ubuntu package, default analyzers `qm-tempotracker:0`, `qm-keydetector:2`), run under Xvfb, all files
"Analyze"d once. Script: `tools/analysis/mixxx_compare.py`. Files: the 32 `synth_hard` songs, 16 Groove drum takes
(JamendoLyrics files were analysed too but carry no tempo, beat or key labels).

**The engine here is not the full engine.** The HTDemucs weights could not be downloaded in that container, so only the
stem-free stages ran: Beat This! `final0`, pulse level, `build_grid`, and the key model on the mix. No drum snap, no v2
refinement, no sections.

| Metric (%, unless ms) | synth_hard engine / Mixxx | Groove engine / Mixxx |
|---|---|---|
| tempo within 0.05 BPM | 100 / 100 (30) | 93.8 / 50.0 (16) |
| tempo within 4 % | 100 / 100 (30) | 93.8 / 75.0 (16) |
| beat F 70 ms | 98.3 / 95.5 (32) | 99.6 / 55.9 (10) |
| beat F 20 ms | 84.8 / 94.1 (32) | 93.2 / 27.7 (10) |
| grid offset, median abs | 5.9 / 1.8 ms (32) | 5.6 / 20.9 ms (10) |
| grid drift, median abs | 7.0 / 0.0 ms (32) | 6.7 / 38.1 ms (10) |
| beat 1 | 100 / none (32) | 100 / none (7) |
| key exact | 100 / 96.9 (32) | none |

Limits:

- `synth_hard` is our own synthetic set and the engine was developed against it; its key weights and rules were chosen
  on tune halves of open data. Held-out synthetic (16): beat F 20 ms 89.3 / 94.2, key 100 / 100.
- **Beat This! was trained on Groove MIDI, GuitarSet and Candombe** (its paper's training list; GTZAN is its held-out
  set). The Groove column is therefore not a fair test of the engine, and neither are the GuitarSet and Candombe beat
  numbers in `SCOREBOARD.md`.
- Mixxx gives no downbeats or phrases. Its grid is one constant tempo, which suits synthetic files.
- Mixxx is not rekordbox, Serato or VirtualDJ. Nothing here measures those programs.

## Full grid path, and the round-tempo rule (27 December 2026)

`tools/analysis/grid_full.py`: `analyze` with HTDemucs stems, then `upgrade_analysis` (second tracker, drum snap, mode
decision, drum alignment), as the product runs it; speech recognition skipped. Same 32 `synth_hard` songs.
Engine / Mixxx:

| | beat F 20 ms, % | grid offset, median abs ms | grid drift, median abs ms |
|---|---|---|---|
| before, all 32 | 95.5 / 94.1 | 0.4 / 1.8 | 3.8 / 0.0 |
| before, held-out 16 | 95.3 / 94.2 | 0.5 / 1.8 | 2.5 / 0.0 |
| after, tune 16 | 95.6 / 94.0 | 0.4 / 1.9 | 0.0 / 0.0 |
| after, held-out 16 | 98.4 / 94.2 | 0.5 / 1.8 | 0.0 / 0.0 |
| after, all 32 | 97.0 / 94.1 | 0.5 / 1.8 | 0.0 / 0.0 |

Songs 26 and 47 crashed the analysis before this work (`fit_line`).

**Cause of the drift.** Tracker output comes in 20 ms frames, so a fitted tempo is off by about 0.01 BPM (128.011 for
128), which adds up over a song. `beat_grid.round_tempo` takes a whole or half BPM when the fit cannot tell the two
apart and drums and detections stay on that grid (conditions in its docstring). Written from the idea that productions
use round tempos; no Mixxx code was read or copied.

Before/after per song: one worse (`voice_03` offset 0.1 -> 0.8 ms); no other song worse on offset (>0.5 ms), drift
(>0.5 ms) or beat F 20 ms (>0.5 points). Still behind Mixxx:
`beatless_intro_01` (F20 75.8 / 98.8, drift 27 / 0 ms) and `beatless_intro_02` (drift 16 / 0 ms): the tracker errs in
an intro without drums, so nothing can overrule it. `talk_intro_01/02` trail by under 1 ms of drift.

Trap test (`grid_full.py`; detections and drum hits stretched to a tempo that is not round; 30 songs, at their own
length and repeated to 3, 4.5 and 6 minutes). The rule also refuses a round tempo when the hits of the last quarter sit
over 10 ms from those of the first. Wrong snaps: at own length +0.01 BPM 26 and +0.02 BPM 7 of 30, all within 13 ms at
the end of the file; at 3 minutes +0.01 BPM 1; none at +0.03 BPM or more, none at 4.5 or 6 minutes.

Limits: every synthetic song has a whole-number tempo, which favours the rule. The held-out half is not untouched: the
drum-evidence condition was written after looking at one held-out failure (`maqsum_02`) beside the same failure on a
tune song (`beatless_intro_01`).

## The 52 test songs: drum hits against each grid (28 December 2026)

`tools/analysis/grid_drums.py`. Product analysis grid (`analyze` + `upgrade_analysis`) with the stored stems; speech
recognition skipped except songs 16 and 46. **This is not the booth's grid** (`one_tempo.remake`), which this work does
not change. There is no hand-checked beat truth for these songs: the reference is the drum stem's own hits, counted
within 12 % of a beat. rekordbox, Serato and VirtualDJ were not run; Mixxx 2.4 is a helper reference only. Songs by
number; "songs 01-30" is taken to be the owner's list of 30.

**A curve has to earn its place** (`beat_grid.earn_curve`): blocks of 8 bars are held out, and the curve stays only if
its error on them is under 0.85 of one straight line's (the margin the grid code already used; checked on odd-numbered
songs). It straightened 26 songs.

| kicks: now / before this rule / Mixxx | odd (25) | even (26) | songs 01-30 (29) | all (51) |
|---|---|---|---|---|
| median abs offset, ms | 1.5 / 1.8 / 2.4 | 1.9 / 1.9 / 3.5 | 1.6 / 1.9 / 2.8 | 1.8 / 1.8 / 2.9 |
| median p90, ms | 8.9 / 8.9 / 12.2 | 8.4 / 8.4 / 12.6 | 8.8 / 8.8 / 14.9 | 8.8 / 8.8 / 12.5 |
| within 10 ms, % | 86.9 / 83.8 / 75.6 | 85.7 / 82.8 / 68.1 | 88.5 / 84.3 / 69.5 | 86.3 / 83.3 / 71.8 |
| within 20 ms, % | 94.8 / 93.9 / 90.1 | 95.1 / 92.4 / 85.2 | 97.7 / 95.0 / 89.2 | 95.0 / 93.1 / 87.6 |

| other hits (snare, clap, loud hats): now / before / Mixxx | songs 01-30 (29) | all (49) |
|---|---|---|
| median abs offset, ms | 2.3 / 2.9 / 3.1 | 2.6 / 2.7 / 3.4 |
| median p90, ms | 49.5 / 42.1 / 48.7 | 53.7 / 51.9 / 48.7 |
| within 10 ms, % | 63.4 / 60.2 / 54.2 | 58.3 / 57.3 / 52.7 |

- Kicks better on 05 (p90 16.8 -> 9.9), 08, 12, 22 (50.7 -> 12.9, offset +30.6 -> -1.6), 34, 37, 45 (28.3 -> 9.9), 49, 51.
- **Kicks worse** (within 10 ms or p90): 06 (97 -> 93 %), 24 (p90 19.5 -> 26.1), 46 (13.7 -> 20.2; 82 -> 66 %),
  50 (13.6 -> 16.3). The judge scores all strong drum hits, not kicks only, which may be why.
- **Other hits worse** on 06, 08, 12, 20, 30, 34, 41, 45, 46, 50, 51 (mostly share within 10 ms).
- Over a limit (p90 > 20, offset or drift > 10 ms): 8 songs (03, 09, 24, 46, 48, 50, 51, 52), before 9, Mixxx 19. The
  target is none. The limits are this author's choice. Bar 1 is uncertain on 02, 24 and 36.
- Song 51 now carries `tempo_not_sure` (neither grid predicts held-out beats within 25 ms).
- Songs 04 and 48: most kicks are off the beat (38 % and 28 % are near one): line up by the snare or clap. Nothing
  shows this line to the DJ yet.

Bar 1 on 16 and 46: both "certain" by the vote; the lyrics' first words point one beat away on 16 and half a bar away
on 46. Nothing here settles it without ears, so no bar 1 was moved.

Drumless intros (`beatless_intro_01/02`): the tracker reads the first beats of an intro without drums about 25-45 ms
early; there are no drum hits there to overrule it. The booth builds its own grid and reads both songs at the right
tempo, marked `ok`.

| song | BPM | kicks counted | within 10 ms | within 20 ms | offset ms | p90 ms | drift ms | bar 1 | to fix by hand |
|---|---|---|---|---|---|---|---|---|---|
| 01 | 128 | 59 % | 81 % | 94 % | +0.7 | 16.9 | -2.3 | certain |  |
| 02 | 107 | 56 % | 95 % | 99 % | -1.3 | 5.8 | +0.1 | certain |  |
| 03 | 100 | 76 % | 93 % | 99 % | -2.5 | 8.9 | -10.4 | certain | drifts |
| 04 | 139.983 | 38 % | 92 % | 99 % | -1.3 | 8.8 | -3.0 | certain |  |
| 05 | 119.999 | 98 % | 90 % | 100 % | -0.7 | 9.9 | -6.0 | certain |  |
| 06 | 102.001 | 69 % | 93 % | 99 % | -0.3 | 5.9 | +2.8 | certain |  |
| 07 | 130.106 | 92 % | 99 % | 99 % | +0.4 | 2.1 | -1.2 | certain |  |
| 08 | 120 | 94 % | 92 % | 100 % | -4.5 | 9.8 | +1.3 | certain |  |
| 09 | 130.023 | 83 % | 56 % | 90 % | +4.3 | 20.5 | -10.1 | certain | loose, drifts |
| 10 | 100.526 | 88 % | 83 % | 98 % | -2.0 | 12.1 | +3.8 | certain |  |
| 11 | 101 | 77 % | 100 % | 100 % | +1.2 | 1.9 | -0.3 | certain |  |
| 12 | 119.998 | 76 % | 70 % | 98 % | -3.5 | 12.0 | -3.4 | certain |  |
| 13 | 140.018 | 67 % | 100 % | 100 % | -0.7 | 4.0 | -1.2 | certain |  |
| 14 | 85 | 61 % | 96 % | 99 % | +0.2 | 2.6 | -1.2 | certain |  |
| 15 | 126.001 | 66 % | 98 % | 99 % | +1.0 | 3.4 | -2.1 | certain |  |
| 16 | 86.503 | 60 % | 94 % | 98 % | +1.6 | 9.0 | +1.7 | certain |  |
| 17 | 100 | 74 % | 79 % | 94 % | -2.5 | 15.0 | -1.1 | certain |  |
| 18 | 92.316 | 74 % | 96 % | 99 % | -2.0 | 6.6 | -1.2 | certain |  |
| 19 | 92 | 55 % | 97 % | 99 % | -1.2 | 5.3 | +1.9 | certain |  |
| 20 | 118.869 | 48 % | 93 % | 99 % | +1.8 | 7.0 | -1.3 | certain |  |
| 21 | 130 | 25 % | 74 % | 98 % | +8.6 | 11.9 | +5.7 | certain |  |
| 22 | 136.002 | 47 % | 82 % | 98 % | -1.6 | 12.9 | -2.1 | certain |  |
| 23 | 103.445 | 100 % | 99 % | 100 % | +1.5 | 6.4 | +3.2 | certain |  |
| 24 | 106.74 | 23 % | 36 % | 80 % | -10.5 | 26.1 | +7.2 | uncertain | loose, shifted, check bar 1 |
| 25 | 99.264 | 44 % | 98 % | 100 % | -3.0 | 7.5 | +1.2 | certain |  |
| 26 | 92 | 33 % | 99 % | 99 % | +2.6 | 4.7 | +4.6 | certain |  |
| 27 | 122.065 | 34 % | 92 % | 100 % | +1.8 | 9.5 | -1.8 | certain |  |
| 28 | 129.28 | 62 % | 100 % | 100 % | +0.1 | 2.8 | -2.8 | certain |  |
| 29 | 126 | 72 % | 99 % | 99 % | +1.5 | 2.7 | -0.1 | certain |  |
| 30 | 128.006 | 88 % | 88 % | 94 % | -4.0 | 10.4 | +6.2 | certain |  |
| 31 | 104 | 75 % | 96 % | 99 % | -1.8 | 4.4 | -0.4 | certain |  |
| 32 | 122.003 | 71 % | 99 % | 99 % | +0.2 | 3.4 | +2.9 | certain |  |
| 33 | 109.998 | 80 % | 92 % | 98 % | -1.8 | 8.3 | -0.6 | certain |  |
| 34 | 110 | 58 % | 97 % | 97 % | -0.7 | 4.5 | -2.0 | certain |  |
| 35 | 90.85 | 50 % | 86 % | 96 % | -3.0 | 13.2 | -5.4 | certain |  |
| 36 | 134 | 64 % | 100 % | 100 % | -1.1 | 6.2 | -8.8 | uncertain | check bar 1 |
| 37 | 104.013 | 40 % | 79 % | 91 % | -1.4 | 17.0 | -1.0 | certain |  |
| 38 | 117 | 60 % | 99 % | 100 % | -2.9 | 4.4 | -1.5 | certain |  |
| 39 | 129.976 | 92 % | 100 % | 100 % | +0.1 | 2.2 | -0.6 | certain |  |
| 40 | 105 | 65 % | 80 % | 98 % | -6.0 | 12.0 | +3.4 | certain |  |
| 41 | 129.995 | 98 % | 82 % | 97 % | -0.1 | 14.2 | -3.9 | certain |  |
| 42 | 125 | 100 % | 96 % | 100 % | +3.1 | 8.0 | -1.9 | certain |  |
| 43 | 93.561 | 25 % | 82 % | 93 % | -2.5 | 14.4 | +2.8 | certain |  |
| 44 | 96.093 | 63 % | 93 % | 98 % | -0.8 | 6.6 | +1.0 | certain |  |
| 45 | 105.996 | 57 % | 90 % | 97 % | -0.8 | 9.9 | -1.5 | certain |  |
| 46 | 124.174 | 96 % | 66 % | 90 % | -2.0 | 20.2 | +2.8 | certain | loose |
| 47 | 123 | 60 % | 93 % | 94 % | +0.2 | 8.4 | -0.6 | certain |  |
| 48 | 87 | 28 % | 56 % | 81 % | -7.2 | 23.3 | +1.4 | certain | loose |
| 49 | 95.688 | 14 % | 100 % | 100 % | +5.1 | 5.9 | +0.9 | certain |  |
| 50 | 100.004 | 67 % | 87 % | 93 % | +0.9 | 16.3 | +12.9 | certain | drifts |
| 51 | 78.801 | 29 % | 15 % | 34 % | +5.5 | 72.0 | +13.5 | certain | loose, drifts |
| 52 | 93.088 | 44 % | 45 % | 58 % | -16.9 | 28.4 | -0.9 | certain | loose, shifted |
