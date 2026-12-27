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
