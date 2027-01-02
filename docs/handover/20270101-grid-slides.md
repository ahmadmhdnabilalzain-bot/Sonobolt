# Grid session: the sliding songs, 1 January 2027

Songs by store number only. **Measured** and **supposed** are kept apart. Nothing here has been listened to.

## Branch

`claude/grid-slides-20270101`, cut from `840c8e4` (the joined engine). No pull request.

| Commit | What |
|---|---|
| `bbdb983` | `6feb53f` cherry-picked: the build reads bars off on the finished file with the sheet's own function |
| `4345361` | its tests: `6feb53f` alone fails 30 of the 100 tests in `test_lean_groove_build.py` when that file runs by itself (the stubbed build cannot import the sheet). Join both together |
| `c5caaec` | the new retry map `fitted` (`lean/line_fit.py`, wired in `lean/bar_mend.py`) |
| `4019126` | `tools/grid/clock.py`: a song's own clock by number |
| `f543826` | `map_retry`: a reading that could not be taken never beats one that was |

To join: all of the above. `bbdb983` without `4345361` fails its tests.

## Byte gate and 81 (measured, full builds, `gate.py`)

| Song | Commit | sha256 | Result |
|---|---|---|---|
| 123 | `bbdb983` and `c5caaec` | `867a439f6eac` | approved bytes, both times |
| 69 | `c5caaec` and base `840c8e4` | `0480518a74e5` | the same on both: my changes do not move it. Still not the approved `3f30cf75` (known) |
| 81 | `bbdb983` | `3f13602edbfe` | **0 bars off** on the finished file; bar 62 fine, bar 66 "disputed"; song_drift 1.3, grid_drift 1.9; no retry ran (42 min) |

So the bars 62 and 66 of 81 are no longer off on this engine. The retry's cure of a `bars_off` fault has **not** been
shown on a real song. Left on 81: `intro_vocal`, intro bar 3 at 10 dB under the groove (needs 20).

## Cause of the slides (measured on the untouched recordings)

These songs do not slide. Their attacks, read by four bars against one straight grid, lie flat at one exact tempo:

| Song | Recording | What made our grid slide |
|---|---|---|
| 105 | 73.0 BPM, flat | straight line laid at 72.9927 (0.01 % off: 37 ms over the song) |
| 146 | 70.389 BPM, flat | line at 70.3859. Passes on the present head anyway, through `trimmed` |
| 120 | 95.333 BPM, flat | line at 95.3286 (35 ms over the song) |
| 124 | 86.0 BPM, flat | line already right; passes on this head through `trimmed` |
| 80 | 104.498 BPM with **one splice** near 2:32, about 25 ms | line at 104.479, and no map can step |
| 66 | kick flat at 125.0 BPM through the whole song | not the tempo: from about bar 74 the hats and the melody come about 19 ms early over the steady kick |
| 76 | not readable | not known |

The tempo error comes from `pulse.grid`, which fits the tempo to a fold of the onset curve in steps of 0.01 % at 200 Hz.
**Supposed:** the same error is behind some of the other songs listed a few ms over `song_drift` (not checked; `clock.py`
reads it without a build).

## The repair

`lean/line_fit.py` reads the tempo off the single attacks (median slope of four-bar medians) and finds splices (a step of
the level that stays). The kick is read first and, where it can be read, alone, so a layer that moves over a steady kick
never moves the kick. Where nothing can be read, nothing is offered. `bar_mend` offers it as `fitted`, first in the retry
list, built only when a finished file breaks a grid limit: **a song with no grid fault is built as before.** No limit is
changed. `pulse.grid` is not changed (it would move every line-map song). Tests: `tests/test_lean_line_fit.py` (14, made-up
songs).

## What `fitted` gives (measured)

Full builds with `gate.py` (the sheet's intro-only reading). "Before" for 146, 124 is the 29 December handover; for the
others the first map of the same retry.

| Song | Commit | sha256 | Kept map | Before → now | Left |
|---|---|---|---|---|---|
| 146 | `c5caaec` | `8484fec1e9ce` | `trimmed` (first build, no retry) | song_drift 8, grid_switch 9 → 1.7, -8.0 | **0 faults**. grid_switch is on the limit (8); switch_timing not judged |
| 124 | `f543826` | `1a91d178ad9a` | `trimmed` (first build, no retry) | song_drift 7.6 → 2.5 | **0 faults** |
| 120 | `c5caaec` | `8ccaa5f5a43d` | `trimmed` (old ranking) | song_drift 14.2 → `fitted` 5.16 | see below: the kept file is the wrong one, fixed in `f543826`, not rebuilt |
| 105 | `c5caaec` | `6796ea70e857` | `fitted` | song_drift 18.3 (line: 26) → 13.0 | one fault, one window (bars 9-24) |
| 80 | `f543826` | `5f6813751c04` | `fitted`, splice 152.3 s, 25 ms | bars 7-8 off, drift 27 → 0 of 121 bars off, grid_drift 1.0, grid_offset -7 | song_drift **not judged** (3 of 15 stretches); faults `kicks` and `low_sixteenths` |

`fitted` on one remake each (not whole songs): 146 song_drift 0.81, 120 5.16, 105 13.0. The 120 and 105 figures came out
the same on the full builds.

**So:** 146 and 124 needed nothing. `fitted` cured no song to 0 faults: it brought 105, 120 and 80 onto their recording's
own clock, and what still holds them is listed below.

**120 and the ranking.** The retry kept `trimmed`, whose drums cannot be timed at all (0 of 19 stretches), and its sheet
reads "0 fault" with `song_drift` not measured. A value that is not there added no excess. `f543826` counts unread
readings first; with it `fitted` would be kept (reasoned from the recorded faults and the new test, not rebuilt).
**Treat any retried song whose sheet says "not measured" for a drift check as held, not as clean.**

**80's two faults.** `kicks`: second hits in bars 43, 55, 70, weaker low end in bar 12; `low_sixteenths`: 32, first ones
in bars 9-28. The splice lies near sheet bar 61. The map's own hit check reads 0 of 105 damaged. Which stage or map causes
them is **not known**: there is no sheet of 80 without `fitted` from this head. Listen there, or build 80 on `840c8e4`.

**76** was not built. **66** was not built as a whole song: its first map (`followed`) reads 8.5 on its own drums (short
run), and `fitted` offers nothing, because the kick already sits right at 125.0.

## Open, and decisions for the lead

- **66.** The sheet can only read its high band, so it reads the hats. A map that satisfies it puts the kick 19 ms off
  after bar 74. I did not do that. Which reading counts here is a decision.
- **105.** On the rebuilt audio the single attacks of drums and other notes sit at one place within 2 ms in the eight-bar
  blocks that read the usual hits (a few blocks, mostly near the end, read a second family of hits about 25 ms later, as
  the untouched recording does). The one fault is the sheet's bars 9-24 window, 9 ms early: a mid-band-only reading where
  mid and high differ, also there on the untouched recording. **Supposed:** a reading artefact, not movement.
- **120.** Flat within about 2 ms by its single attacks (rebuilt audio); the sheet's 16-bar windows read 7 to 13 ms (5.16, limit 4.5). The existing
  `trimmed` step laid on the fitted line would likely bring it under by bending audio to the window reading. Not done.
- **80.** The splice is repaired (the other notes are flat across it, no bar off), but its drums stay unreadable for
  `song_drift`, which holds the song; and the two faults above.
- **76** and the songs of the timing fallback stay not known.

## Cost and limits

- A song with no grid fault takes a little longer (the four attack readings) and comes out as before: 123 = approved bytes
  with the repair in, 69 the same as on the base.
- A faulted song now builds one map more where `fitted` is offered and is not clean: 15 to 25 minutes. Retries here took
  57 (80), 70 (120) and 114 (105) minutes a song.
- `fitted` was shown on three real songs, its splice on one. It rests on made-up-song tests otherwise.
