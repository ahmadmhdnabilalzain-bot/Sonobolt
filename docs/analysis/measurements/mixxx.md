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
