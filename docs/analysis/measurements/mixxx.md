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

## Full grid path and the grid rules (27-28 December 2026)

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
128), which adds up over a song. Written from the idea that productions use round tempos; no Mixxx code was read or
copied. Songs 26 and 47 crashed the analysis before this work (`fit_line`).

Final code, 32 `synth_hard`, engine / Mixxx: beat F 20 ms 97.7 / 94.1 %, grid offset 0.4 / 1.8 ms, drift 0.0 / 0.0 ms;
both drumless intros fixed; "not sure" only on `tempo_drift_01`.

Trap test of the end-drift condition alone (`grid_full.py`, without the kick test; 30 songs stretched to a tempo that is
not round): no wrong snap at +0.03 BPM or more, none at 4.5 or 6 minutes; at own length +0.01 BPM 26 and +0.02 BPM 7 of
30, all within 13 ms at the end of the file. The kick test only refuses more.

Limits: every synthetic song has a whole-number tempo, which favours the rule. The held-out half is not untouched:
several conditions were written after seeing failures on held-out or even-numbered songs.

## The 52 test songs: drum hits against each grid (28 December 2026)

`tools/analysis/grid_drums.py`. Product analysis grid (`analyze` + `upgrade_analysis`) with the stored stems; speech
recognition skipped except songs 16 and 46. **This is not the booth's grid** (`one_tempo.remake`), which this work does
not change. There is no hand-checked beat truth for these songs: the reference is the drum stem's own hits, counted
within 12 % of a beat. rekordbox, Serato and VirtualDJ were not run; Mixxx 2.4 is a helper reference only. Songs by
number; "songs 01-30" is taken to be the owner's list of 30.

**The rules that may replace the analysis grid** (`analysis/beat_grid.py`): a curve becomes a straight grid only when
the line does as well on held-out blocks of 8 bars and the playing is tight (`earn_curve`); a round tempo only when the
kicks agree with it over the whole song (`round_tempo`); a drumless start or end takes the line of the part with drums
(`carry_back`). All three are refused when a set of hits (kicks, other hits, drum onsets) would sit worse on the new
grid. On these songs: 11 straightened, 8 rounded, 0 carried.

| kicks, now / main's grid / Mixxx | odd (24) | even (25) | songs 01-30 (28) | all (49) |
|---|---|---|---|---|
| median abs offset, ms | 1.8 / 1.8 / 2.5 | 1.6 / 1.9 / 3.1 | 1.6 / 1.9 / 2.6 | 1.7 / 1.8 / 2.9 |
| median p90, ms | 8.9 / 8.9 / 12.9 | 8.8 / 9.0 / 12.5 | 8.2 / 8.2 / 13.7 | 8.8 / 9.0 / 12.5 |
| within 10 ms, % | 83.8 / 83.6 / 75.0 | 85.2 / 82.0 / 70.1 | 86.8 / 84.0 / 71.3 | 84.5 / 82.8 / 72.5 |
| within 20 ms, % | 93.9 / 93.9 / 89.9 | 95.6 / 92.3 / 84.7 | 97.8 / 94.8 / 88.9 | 94.8 / 93.1 / 87.2 |

(Songs 26 and 47 are not in this table: main's code crashes on them.) Other hits, all 47: median offset 2.3 / 2.4 ms,
p90 53.7 / 51.9, within 10 ms 57.6 / 56.6 %.

- No song's median offset or p90, kicks or other hits, goes from under 10 ms to over 10 ms.
- Kicks better on 02, 03, 11, 15, 22, 32, 38, 42, 49; worse on 20 (median 1.0 -> 1.8 ms) and 29 (0.6 -> 1.5).
- Other hits worse on 11 (median +1.2 ms), 20 (p90 41.6 -> 53.7), 31 (p90 +1.7), 32 (within 10 ms -1 point), 38
  (median +1.4).
- Over a limit (kick p90 > 20 ms, offset or drift > 10 ms): 09, 24, 45, 48, 50, 51, 52. All but 48 carry a
  `grid_not_sure` or `tempo_not_sure` mark (`grid_marks` in the analysis record). Why: 09 and 48 loose or off-beat
  kicks; 24, 45, 50, 52 the kicks leave the grid in stretches (live or shifting playing); 51 hardly any drums. These
  causes are read from the figures, not heard.
- The record notes a doubt on 24 songs. The DJ's mark (`grid_marks.not_sure`) is narrower (8 bars over 20 ms, or 16 bars over 10 ms the
  same way, or tempo not sure): 05, 12, 22, 24, 37, 45, 50, 51, 52.
- Song 20's other hits (p90 41.6 -> 53.7): 2 of about 175 left the 10 ms window; the p90 sits on the edge of a tail of
  off-beat hits that both grids have. Read as playing, not grid.
- Song 05 would gain from a straight grid (p90 16.8 -> 9.9 in an earlier run); the loose-playing limit refuses it.

Bar 1 on 16 and 46: both "certain" by the vote; the lyrics' first words point one beat away on 16 and half a bar away
on 46. Nothing here settles it without ears, so no bar 1 was moved.

Drumless intros (`beatless_intro_01/02`): the tracker reads the first beats of an intro without drums about 25-45 ms
early; there are no drum hits there to overrule it. The booth builds its own grid and reads both songs at the right
tempo, marked `ok`.

| song | BPM | kicks counted | within 10 ms | within 20 ms | offset ms | p90 ms | drift ms | bar 1 | to fix by hand |
|---|---|---|---|---|---|---|---|---|---|
| 01 | 128 | 59 % | 81 % | 94 % | +0.7 | 16.9 | -2.3 | certain |  |
| 02 | 107 | 56 % | 95 % | 99 % | -1.3 | 5.8 | +0.1 | certain |  |
| 03 | 100.005 | 76 % | 97 % | 99 % | -1.2 | 6.1 | +0.0 | certain |  |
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
| 15 | 126.001 | 66 % | 98 % | 99 % | +1.0 | 3.4 | -2.1 | certain |  |
| 16 | 86.503 | 60 % | 94 % | 98 % | +1.6 | 9.0 | +1.7 | certain |  |
| 17 | 100 | 74 % | 79 % | 94 % | -2.5 | 15.0 | -1.1 | certain |  |
| 18 | 92.316 | 74 % | 96 % | 99 % | -2.0 | 6.6 | -1.2 | certain |  |
| 19 | 92 | 55 % | 97 % | 99 % | -1.2 | 5.3 | +1.9 | certain |  |
| 20 | 118.869 | 48 % | 93 % | 99 % | +1.8 | 7.0 | -1.3 | certain |  |
| 21 | 129.997 | 25 % | 79 % | 98 % | +8.9 | 11.0 | +2.5 | certain |  |
| 22 | 136.002 | 47 % | 82 % | 98 % | -1.6 | 12.9 | -2.1 | certain |  |
| 23 | 103.445 | 100 % | 99 % | 100 % | +1.5 | 6.4 | +3.2 | certain |  |
| 24 | 106.74 | 22 % | 32 % | 91 % | -11.3 | 19.5 | +3.5 | uncertain | shifted, check bar 1 |
| 25 | 99.264 | 44 % | 98 % | 100 % | -3.0 | 7.5 | +1.2 | certain |  |
| 26 | 92 | 33 % | 99 % | 99 % | +2.6 | 4.7 | +4.6 | certain |  |
| 27 | 122.065 | 34 % | 92 % | 100 % | +1.8 | 9.5 | -1.8 | certain |  |
| 28 | 129.28 | 62 % | 100 % | 100 % | +0.1 | 2.8 | -2.8 | certain |  |
| 29 | 126 | 72 % | 99 % | 99 % | +1.5 | 2.7 | -0.1 | certain |  |
| 30 | 127.998 | 92 % | 90 % | 95 % | -3.7 | 10.0 | +0.7 | certain |  |
| 31 | 104 | 75 % | 96 % | 99 % | -1.8 | 4.4 | -0.4 | certain |  |
| 32 | 122.003 | 71 % | 99 % | 99 % | +0.2 | 3.4 | +2.9 | certain |  |
| 33 | 109.998 | 80 % | 92 % | 98 % | -1.8 | 8.3 | -0.6 | certain |  |
| 34 | 109.997 | 66 % | 94 % | 96 % | -0.9 | 6.9 | -6.2 | certain |  |
| 35 | 90.85 | 50 % | 86 % | 96 % | -3.0 | 13.2 | -5.4 | certain |  |
| 36 | 134.004 | 64 % | 100 % | 100 % | -0.5 | 3.9 | -4.0 | uncertain | check bar 1 |
| 37 | 104.01 | 41 % | 77 % | 91 % | -1.7 | 16.8 | -2.6 | certain |  |
| 38 | 117 | 60 % | 99 % | 100 % | -2.9 | 4.4 | -1.5 | certain |  |
| 39 | 129.974 | 92 % | 100 % | 100 % | +0.1 | 2.4 | -2.8 | certain |  |
| 40 | 105 | 65 % | 80 % | 98 % | -6.0 | 12.0 | +3.4 | certain |  |
| 41 | 129.983 | 98 % | 83 % | 97 % | -0.5 | 14.3 | -3.0 | certain |  |
| 42 | 125.002 | 100 % | 94 % | 100 % | +2.7 | 8.1 | +0.0 | certain |  |
| 43 | 93.561 | 25 % | 82 % | 93 % | -2.5 | 14.4 | +2.8 | certain |  |
| 44 | 96.093 | 63 % | 93 % | 98 % | -0.8 | 6.6 | +1.0 | certain |  |
| 45 | 105.999 | 62 % | 47 % | 80 % | -1.3 | 28.3 | +1.9 | certain | loose |
| 46 | 124.203 | 96 % | 82 % | 97 % | -0.8 | 13.7 | -0.3 | certain |  |
| 47 | 122.998 | 60 % | 93 % | 94 % | -0.0 | 8.3 | -2.6 | certain |  |
| 48 | 86.996 | 28 % | 59 % | 85 % | -6.8 | 22.2 | -7.4 | certain | loose |
| 49 | 95.688 | 14 % | 100 % | 100 % | +5.1 | 5.9 | +0.9 | certain |  |
| 50 | 100.002 | 67 % | 87 % | 91 % | +0.8 | 13.6 | +11.0 | certain | drifts |
| 51 | 78.85 | 29 % | 14 % | 31 % | -3.9 | 76.5 | +33.5 | certain | loose, drifts |
| 52 | 93.088 | 44 % | 45 % | 58 % | -16.9 | 28.4 | -0.9 | certain | loose, shifted |
