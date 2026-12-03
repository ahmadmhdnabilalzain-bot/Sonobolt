# Measurement note: beat grid (PR-2)

Status: **implemented, tested on synthetic click tracks. Not measured on songs. Not listened.**

## What was run (3 Dec 2026, session workspace, CPU)

* `tests/test_analysis_beat_grid.py` (19 tests): constant tempo -> `static` and passes the check; tempo ramp, random-walk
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
* **Risk, unmeasured:** Beat This detections are frame-quantised (50 fps, 20 ms steps, from the model's output rate, not
  from this code). Quantisation alone gives an inter-beat-interval CV of about 1.5-1.8 % at 128 BPM
  (20 ms / sqrt(12) per beat, times sqrt(2), over 469 ms: arithmetic). That is above the 1.0 % limit, so on real detections
  `beat_interval_cv_pct` may fail steady tracks and make nearly everything `dynamic`. The synthetic tests use 1.5 ms jitter,
  which does not show this. Tune the CV limit (or measure CV on the drum-snapped / fused beats) on songs 01-40 before
  trusting `mode` on real audio.
* `drum_offset_range_ms` needs the drum stem; a record rebuilt from an old cache without it stores `null` for that
  measure (it then cannot block `static`) and flags `recomputed_from_cache_without_drums`.
* The gate is a heuristic: it says "steady enough to lock one tempo", not that the grid is on the true beats.
