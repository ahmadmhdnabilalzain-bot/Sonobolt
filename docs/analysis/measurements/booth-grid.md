# The booth's grid on real songs (28 December 2026)

`tools/analysis/booth_grid.py`: each song remade as `booth/deck.py` does (`one_tempo.remake`), its own kicks
(`grid_view.hit_times`) against the remade grid; beside it the source's kicks against the analysis grid. ms; "8 bars" =
the worst 8-bar median against the song's own median, with the bar it starts at. Nothing was listened to.

| song | remade p90 | remade worst 8 bars | source p90 | source worst 8 bars |
|---|---|---|---|---|
| 01 | 17.3 | -10.5 (48) | 16.9 | -10.6 (48) |
| 02 | 7.1 | -0.4 | 5.8 | +0.5 |
| 11 | 1.4 | +1.2 | 1.9 | +0.5 |
| 16 | 11.8 | -4.4 | 9.0 | +4.6 |
| 18 | 6.6 | +1.6 | 6.6 | -1.5 |
| 26 | 3.1 | -3.9 | 4.7 | -3.7 |
| 29 | 2.9 | -2.2 | 2.7 | -2.4 |
| 30 | 8.0 | **+31.4 (88)** | 10.0 | +15.8 (96) |
| 46 | 14.6 | -3.3 | 13.7 | -5.2 |
| 47 | 11.4 | +4.5 | 8.3 | +4.6 |
| 48 | 19.9 | -3.9 | 22.2 | +11.7 |
| 50 | 17.3 | -19.2 (136) | 13.6 | -33.9 (136) |

The remake holds where the source holds; 30 around bar 90 is the one place it is clearly wider than the source.

**The join reads kicks differently.** `booth/kicks.times` on the same remade drums, median / spread (IQR) against the
grid: song 18 +25.5 / 27 ms (`grid_view` -2.0 / 4; a plain 30 %-of-peak onset +4.0 / 8), 47 +20 / 14 (-3 / 9; +11 / 3),
16 +21 / 19 (+3 / 11; +11 / 6), 29 +2.5 / 35 (+1 / 2; +4 / 2), 30 +3 / 14 (-2 / 5; +3 / 6), 11 +3 / 1 (all agree). On
synthetic kicks with known times it is within 6 ms, so the fault shows on real separated drums. A gap between two decks
read this way carries each song's own error. On 16 and 47 the other two readers are 8-14 ms apart, so no reader here is
truth. The third reader and the synthetic kicks were a one-off check and are not in the tool.
