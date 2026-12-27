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

## The 52 test songs: drum hits against each grid (27 December 2026)

`tools/analysis/grid_drums.py`. Product analysis grid (`analyze` + `upgrade_analysis`) with the stored stems; speech
recognition skipped except songs 16 and 46. **This is not the booth's grid** (`one_tempo.remake`), which this work does
not change. There is no hand-checked beat truth for these songs: the reference is the drum stem's own kicks, counted
within 12 % of a beat. rekordbox, Serato and VirtualDJ were not run; Mixxx 2.4 is a helper reference only. Songs by
number; "songs 01-30" is taken to be the owner's list of 30.

| kicks: engine / without the round rule / Mixxx | songs 01-30 (29 measurable) | all 52 (51) |
|---|---|---|
| median of each song's abs median offset, ms | 1.9 / 1.8 / 2.8 | 1.8 / 1.8 / 2.9 |
| median of each song's p90, ms | 8.8 / 7.5 / 14.9 | 8.8 / 8.8 / 12.5 |
| mean share of kicks within 10 ms | 84.3 / 84.5 / 69.5 % | 83.3 / 83.3 / 71.8 % |
| mean share within 20 ms | 95.0 / 95.0 / 89.2 % | 93.1 / 93.2 / 87.6 % |
| songs over a limit (p90 > 20, offset or drift > 10 ms) | 4 / 3 / 13 | 9 / 8 / 19 |

The target is no song to fix by hand. It is not met: by these limits 03, 09, 22 and 24 (of 01-30), then 45, 48, 50, 51
and 52; bar 1 is uncertain on 02, 24 and 36. The limits are this author's choice.

The round-tempo rule against no rule: better on 26 (of all 52 also 38 and 42), worse on 03 (p90 7.5 -> 8.9), 21
(11.0 -> 11.9), 36 (3.9 -> 6.2), 48 (22.2 -> 23.3). **On real songs it is about neutral.** The end-drift guard changed
no real song.

Bar 1 on 16 and 46: both "certain" by the vote (margins 0.77 and 0.35). The two beat trackers agree with the grid on
16 (99-100 %) and mostly on 46 (71-79 %). The lyrics' first words point elsewhere: one beat away on 16, half a bar away
on 46. Nothing here can settle it without ears, so no bar 1 was moved.

Drumless intros (`beatless_intro_01/02`): the tracker reads the first beats of an intro without drums about 25-45 ms
early; there are no drum hits there to overrule it, so the fitted tempo stays. The booth builds its own grid and reads
both songs at the right tempo, marked `ok`; it has nothing to flag there.

| song | BPM | kicks counted | within 10 ms | within 20 ms | offset ms | p90 ms | drift ms | bar 1 | to fix by hand |
|---|---|---|---|---|---|---|---|---|---|
| 01 | 128 | 59 % | 81 % | 94 % | +0.7 | 16.9 | -2.3 | certain |  |
| 02 | 107.022 | 56 % | 95 % | 99 % | -1.9 | 7.1 | +0.5 | uncertain | check bar 1 |
| 03 | 100 | 76 % | 93 % | 99 % | -2.5 | 8.9 | -10.4 | certain | drifts |
| 04 | 139.983 | 38 % | 92 % | 99 % | -1.3 | 8.8 | -3.0 | certain |  |
| 05 | 120.011 | 98 % | 57 % | 98 % | -8.3 | 16.8 | -3.2 | certain |  |
| 06 | 102 | 69 % | 97 % | 100 % | -0.8 | 5.7 | -0.6 | certain |  |
| 07 | 130.118 | 92 % | 99 % | 99 % | +0.1 | 3.6 | -0.3 | certain |  |
| 08 | 120.004 | 94 % | 88 % | 100 % | -2.8 | 10.6 | +2.8 | certain |  |
| 09 | 130.023 | 83 % | 56 % | 90 % | +4.3 | 20.5 | -10.1 | certain | loose, drifts |
| 10 | 100.526 | 88 % | 83 % | 98 % | -2.0 | 12.1 | +3.8 | certain |  |
| 11 | 101 | 77 % | 100 % | 100 % | +1.2 | 1.9 | -0.3 | certain |  |
| 12 | 120.002 | 76 % | 60 % | 93 % | -8.7 | 17.2 | +1.5 | certain |  |
| 13 | 140.018 | 67 % | 100 % | 100 % | -0.7 | 4.0 | -1.2 | certain |  |
| 14 | 85 | 61 % | 96 % | 99 % | +0.2 | 2.6 | -1.2 | certain |  |
| 15 | 125.998 | 66 % | 98 % | 99 % | +0.5 | 4.9 | -3.6 | certain |  |
| 16 | 86.503 | 60 % | 94 % | 98 % | +1.6 | 9.0 | +1.7 | certain |  |
| 17 | 100 | 74 % | 79 % | 94 % | -2.5 | 15.0 | -1.1 | certain |  |
| 18 | 92.316 | 74 % | 96 % | 99 % | -2.0 | 6.6 | -1.2 | certain |  |
| 19 | 92 | 55 % | 97 % | 99 % | -1.2 | 5.3 | +1.9 | certain |  |
| 20 | 118.868 | 50 % | 94 % | 98 % | +1.0 | 7.5 | +5.1 | certain |  |
| 21 | 130 | 25 % | 74 % | 98 % | +8.6 | 11.9 | +5.7 | certain |  |
| 22 | 136.048 | 45 % | 4 % | 15 % | +30.6 | 50.7 | +12.6 | certain | loose, shifted, drifts |
| 23 | 103.445 | 100 % | 99 % | 100 % | +1.5 | 6.4 | +3.2 | certain |  |
| 24 | 106.74 | 22 % | 32 % | 91 % | -11.3 | 19.5 | +3.5 | uncertain | shifted, check bar 1 |
| 25 | 99.264 | 44 % | 98 % | 100 % | -3.0 | 7.5 | +1.2 | certain |  |
| 26 | 92 | 33 % | 99 % | 99 % | +2.5 | 4.6 | +4.6 | certain |  |
| 27 | 122.065 | 34 % | 92 % | 100 % | +1.8 | 9.5 | -1.8 | certain |  |
| 28 | 129.28 | 62 % | 100 % | 100 % | +0.1 | 2.8 | -2.8 | certain |  |
| 29 | 125.984 | 72 % | 98 % | 99 % | +0.6 | 4.6 | +0.3 | certain |  |
| 30 | 127.998 | 92 % | 90 % | 95 % | -3.7 | 10.0 | +0.7 | certain |  |
| 31 | 104 | 75 % | 96 % | 99 % | -1.8 | 4.4 | -0.4 | certain |  |
| 32 | 122.002 | 71 % | 99 % | 99 % | -0.0 | 4.2 | +2.5 | certain |  |
| 33 | 109.998 | 80 % | 92 % | 98 % | -1.8 | 8.3 | -0.6 | certain |  |
| 34 | 109.997 | 66 % | 94 % | 96 % | -0.9 | 6.9 | -6.2 | certain |  |
| 35 | 90.85 | 50 % | 86 % | 96 % | -3.0 | 13.2 | -5.4 | certain |  |
| 36 | 134 | 64 % | 100 % | 100 % | -1.1 | 6.2 | -8.8 | uncertain | check bar 1 |
| 37 | 104.01 | 41 % | 77 % | 91 % | -1.7 | 16.8 | -2.6 | certain |  |
| 38 | 117 | 60 % | 99 % | 100 % | -2.9 | 4.4 | -1.5 | certain |  |
| 39 | 129.974 | 92 % | 100 % | 100 % | +0.1 | 2.4 | -2.8 | certain |  |
| 40 | 105 | 65 % | 80 % | 98 % | -6.0 | 12.0 | +3.4 | certain |  |
| 41 | 129.983 | 98 % | 83 % | 97 % | -0.5 | 14.3 | -3.0 | certain |  |
| 42 | 125 | 100 % | 96 % | 100 % | +3.1 | 8.0 | -1.9 | certain |  |
| 43 | 93.561 | 25 % | 82 % | 93 % | -2.5 | 14.4 | +2.8 | certain |  |
| 44 | 96.093 | 63 % | 93 % | 98 % | -0.8 | 6.6 | +1.0 | certain |  |
| 45 | 105.999 | 62 % | 47 % | 80 % | -1.3 | 28.3 | +1.9 | certain | loose |
| 46 | 124.203 | 96 % | 82 % | 97 % | -0.8 | 13.7 | -0.3 | certain |  |
| 47 | 123 | 60 % | 93 % | 94 % | +0.2 | 8.4 | -0.6 | certain |  |
| 48 | 87 | 28 % | 56 % | 81 % | -7.2 | 23.3 | +1.4 | certain | loose |
| 49 | 95.683 | 14 % | 100 % | 100 % | +4.7 | 8.1 | +1.4 | certain |  |
| 50 | 100.002 | 67 % | 87 % | 91 % | +0.8 | 13.6 | +11.0 | certain | drifts |
| 51 | 78.85 | 29 % | 14 % | 31 % | -3.9 | 76.5 | +33.5 | certain | loose, drifts |
| 52 | 93.088 | 44 % | 45 % | 58 % | -16.9 | 28.4 | -0.9 | certain | loose, shifted |
