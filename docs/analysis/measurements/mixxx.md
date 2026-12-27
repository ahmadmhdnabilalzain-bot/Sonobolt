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

**Cause of the drift.** Tracker output comes in 20 ms frames, so a fitted tempo is off by about 0.01 BPM (128.011 for
128), which adds up over a song. `beat_grid.round_tempo` takes a whole or half BPM when the fit cannot tell the two
apart and drums and detections stay on that grid (conditions in its docstring). Written from the idea that productions
use round tempos; no Mixxx code was read or copied.

Before/after per song: one worse (`voice_03` offset 0.1 -> 0.8 ms); no other song worse on offset (>0.5 ms), drift
(>0.5 ms) or beat F 20 ms (>0.5 points). Still behind Mixxx:
`beatless_intro_01` (F20 75.8 / 98.8, drift 27 / 0 ms) and `beatless_intro_02` (drift 16 / 0 ms): the tracker errs in
an intro without drums, so nothing can overrule it. `talk_intro_01/02` trail by under 1 ms of drift.

Trap test (detections and drum hits stretched to a tempo that is not round; 30 songs): no snap at +0.05, +0.10 or
+0.30 BPM; +0.50 snaps correctly to the half. **+0.02 BPM: 15 of 30 are wrongly rounded; +0.03: 2.** A tempo that
close to a round one cannot be told apart with 20 ms frames.

Limits: every synthetic song has a whole-number tempo, which favours the rule. The held-out half is not untouched: the
drum-evidence condition was written after looking at one held-out failure (`maqsum_02`) beside the same failure on a
tune song (`beatless_intro_01`).

## The 52 test songs: drum hits against each grid (27 December 2026)

`tools/analysis/grid_drums.py`. Product grid path with the stored stems, speech recognition skipped. A hit counts when
it is within 12 % of a beat of a grid line; "kick" is `grid_view`'s low-band detector, "other" the remaining strongest
2 % of hits. Songs by number. Both programs read the same decoded WAV. 51 songs have enough kicks.

| engine / Mixxx | all | odd numbers (25-26) | even numbers |
|---|---|---|---|
| kick, median of each song's abs median offset, ms | 1.8 / 2.9 | 1.8 / 2.4 | 1.9 / 3.5 |
| kick, median of each song's p90, ms | 8.8 / 12.5 | 8.9 / 12.2 | 8.4 / 12.6 |
| songs with kick offset within 3 ms | 38 / 27 (of 51) | 20 / 15 | 18 / 12 |
| other hits, median abs offset, ms | 2.7 / 3.4 (49) | 2.2 / 3.3 | 2.9 / 3.4 |
| other hits, median p90, ms | 51.9 / 48.7 | 50.2 / 40.8 | 57.2 / 55.5 |

- Kick offset worse than Mixxx by over 3 ms: songs 05, 22, 24, 48 (better on 12). Kick p90 worse by over 5 ms: 05, 22,
  43, 45, 48, 51 (better on 18). Other hits: offset worse on 10 songs, better on 8.
- **Song 22 is the worst:** kicks +30.6 ms late (p90 51) against Mixxx -10.4 (p90 20). Our grid is a tempo curve there.
- Song 30: ours -3.7 ms kick, +0.7 other; Mixxx -24.4 and -18.7.
- Song 51: ours 78.9 BPM, Mixxx 161; under a third of the hits are near either grid. Not usable as a test.
- Songs 04 and 48: only 28-38 % of kicks are near a beat on either grid (syncopated or extra hits).
- The round-tempo rule acted on 14 songs and is about neutral there: better p90 on 11, 26, 38, 42; worse on 36
  (3.9 -> 6.2), 03 (7.5 -> 8.9), 48, 21 (about 1 ms).
- Before this work songs 26 and 47 crashed the analysis (`fit_line`).

Limits: drum hits are not beat labels (a late snare or a shuffled part reads as error); stems and detector are ours;
12 % gating hides hits far off, so read it with the share of hits counted; nobody listened.
