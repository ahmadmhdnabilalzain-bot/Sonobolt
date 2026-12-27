# Measurement note: beat grid (PR-2)

Status: **implemented; measured on public labelled and synthetic data (below). Not measured on commercial DJ music.
Not compared with DJ software output. Not listened.**

## Public-data benchmark (22 Dec 2026, DJAI-491)

Session workspace, CPU. Trackers Beat This! `final0` + `small0`. 425 items, split by even/odd id (GuitarSet by
player) into a tuning half and a held-out half. All tuning used the tuning half. The table is the held-out half,
181 items; "before" is commit 5d7b55c.

| Set (items) | Source and truth |
|---|---|
| AAM (44) | synthetic multitracks with exact beats; many mid-song tempo changes. Real drum and bass stems |
| synth (30) | `tools/analysis/synth_testset.py`, HPSS pseudo-stems |
| GuitarSet (60) | solo acoustic guitar recorded to a click; no drums or bass |
| Groove (30) | drummers playing to a click (truth = the click, not the hits) |
| Candombe (17) | hand-labelled percussion |

| Held-out measure | before | after |
|---|---|---|
| Steady songs with tempo within 0.05 BPM | 59 / 122 | 64 / 122 |
| Half or double tempo | 26 | 25 |
| Beat F-measure, 70 ms | 0.862 | 0.864 |
| Beat F-measure, 20 ms | 0.637 | 0.730 |
| Grid offset, median of per-item median abs (ms) | 16.0 | 9.6 |
| Worst-beat offset, median over items (ms) | 263 | 268 |
| Drift start to end, median (ms) | 8.6 | 8.6 |
| Beat 1 right (at least half the labelled downbeats) | 143 / 181 | 142 / 181 |

| Held-out F20 by set | AAM | synth | GuitarSet | Groove | Candombe |
|---|---|---|---|---|---|
| before | 0.712 | 0.777 | 0.542 | 0.749 | 0.330 |
| after | 0.842 | 0.818 | 0.550 | 0.722 | 0.928 |

**Beat 1 did not improve on held-out data.** It gained 2 items on the tuning half (143 to 145 of 174; some phase
could be right for 154) and lost 1 on the held-out half. What is new is that the answer says how sure it is:

| Held-out verdict | items | beat 1 wrong |
|---|---|---|
| certain | 142 | 11 (8 %) |
| uncertain | 39 | 28 (72 %) |

`certainty` = min(1, vote margin / 0.4), times 0.4 if either tracker's downbeat favours another beat; "uncertain"
below 0.5. It ranks answers; it is not a probability. The old `low_margin` flag is unchanged.

Beat 1 weights: harmony 0.15 to 0.05, second tracker 0.10 to 0.15. Section novelty and start-of-music stay at
weight 0. With novelty 0.15 and start-of-music 0.05 the tuning half reached 147 of 174; not applied, because tests
pin weight 0 and it was not run on the held-out half.

Independent tracker, test tool only: librosa `beat_track` (ISC) on the same held-out items gives F70 0.634, F20
0.116, 25 half/double errors. Its tempo is coarse, so its exact-BPM count (0) is not a fair comparison.

### Method and limits of the new steps

* **Tempo breaks**: piecewise-linear fit of beat time against beat number; a new piece must be at least 8 beats
  (16 after merging). Breaks closer than that or near an end fall back to the tempo curve.
* **Attack alignment**: constant shift to the median drum onset, only with 32 or more hits and an inter-quartile
  range of at most 15 ms; onset bias +4 ms. A tight but late drum part pulls the grid with it.
* **Static/dynamic**: the residual limit is on the running median of 9 beats, end drift on the last 9.

### Regressions and weak points seen on held-out data (not tuned away)

* Two AAM items lost beat 1 although their beats improved (tempo breaks). Likely cause, not verified: the bar
  phase is not reset after a break.
* Some Groove items lost 20 ms accuracy: the grid now follows a tight drummer where truth is the click.
* Two short GuitarSet items lost exact BPM after being locked static; eight gained it. One synth item lost
  exact BPM and 20 ms accuracy.
* GuitarSet (no drums or bass) stays weak: 35 / 60 beat 1, 20 / 60 exact tempo, 12 half/double errors.
* Half/double: bars shorter than 1.5 s are still halved (above 160 BPM in 4/4); existing tests pin this.
* The worst-beat offset did not improve.
* Ideal or pseudo stems are easier than a real separator's. None of the data has vocals or commercial production.

## Earlier run (3 Dec 2026, before this benchmark)

* `tests/test_analysis_beat_grid.py` (21 tests): constant tempo -> `static` and passes the check; tempo ramp, random-walk
  rubato and a tempo step -> `dynamic` with the reason recorded (step breakpoint within one beat); a slow 0.3 % ramp that
  today's rule (`build_grid`, residual std < 25 ms) keeps regular is rejected by the re-check and becomes `dynamic`;
  an upgrade run end to end on the synthetic song of `test_lean_downbeat.py`; `precision="high"` runs the second
  tracker (stubbed) and caches `beats_small0.json`, `precision="fast"` does not.
* Decision cost on synthetic 2-min click tracks (about 235 beats): 0.05 s (constant) and 0.06 s (ramp) for
  `refine_grid` + lock + table. Arithmetic on array sizes, not a song timing.

## What was not run, and why

* Songs 01-40 (the spec's free CPU measurement): `work/inputs/` is not in this session (songs 01-30 are in the private
  release, 31-40 are not recoverable from the repo, `docs/SETUP.md`), and the `beat_this` package is not installed here,
  so neither `fast` vs `high` wall time, nor grid-to-drum-hit IQR, nor downbeat agreement with hand-marked bar 1 exist.
  **No timing, agreement or accuracy figure for real songs is claimed.** The "about 13 % more analysis time" for High
  Precision in the spec is still the spec's own estimate (31 s / 243 s on the PC), not re-measured.
* The five "live-drummer fail / steady pass" songs of spec 3.3 need the owner's picks.

## Limits to read before tuning

* The limits in `beat_grid.LIMITS` are the spec's provisional values, untouched.
* **CV is a diagnostic, not a gate** (changed after review): Beat This beats are frame-quantised (20 ms), zero-mean
  jitter, not drift. On a synthetic constant-tempo track snapped to a 20 ms grid, raw interval CV came out 2.1 % at
  128 BPM and 1.4 % at 96 BPM (synthetic, not songs), above the spec's 1.0 %, while the max residual was 10 ms. The
  decision now rests on max residual (20 ms), drift (3 ms/min), end-to-end drift (10 ms) and drum-offset range (15 ms);
  `beat_interval_cv_pct` and `beat_interval_cv_corrected_pct` (quantisation variance removed) are reported only.
  Tests: constant tempo on a 20 ms grid is static; a 0.3 % ramp on a 20 ms grid is dynamic. Still untested on real songs.
* `drum_offset_range_ms` needs the drum stem; a record rebuilt from an old cache without it stores `null` for that
  measure (it then cannot block `static`) and flags `recomputed_from_cache_without_drums`.
* The gate is a heuristic: it says "steady enough to lock one tempo", not that the grid is on the true beats.
