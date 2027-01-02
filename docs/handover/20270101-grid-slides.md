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

To join: all of the above and the later commits below. `bbdb983` without `4345361` fails its tests.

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
| 66 | kick flat at 125.0 BPM through the whole song | not the tempo: from about bar 80 the drum part's high band comes about 19 ms earlier over the steady kick (the melody does not move) |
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

## Open, and decisions for the lead (as of the first page; see the later section for what changed)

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

## After the first page (2 January, measured on remade grid stages, not whole builds)

Merged `7a4983dd` (gate A) into the branch, then:

| Commit | What |
|---|---|
| `e8c97178`, `a3ed8824` | `lean/drift_witness.py`: where the drum stretches fail `song_drift` or cannot be read, the single attacks answer |
| `d9be5284` | a splice is cut and crossfaded on the resampled song, not sent through the stretcher |
| `8b4c4d9` | the kick is read also where the drum stretches pass |
| `60baa944` | a kick stretch counts only if its own hits lie within 7 ms of their middle (a loose kick judges nothing) |
| `f391b41c` | `tools/grid/remake.py` (one line remade by number) and `tools/grid/splice.py` (the sheet's kick lines with it) |

**In no full build yet**, and the byte gate of 123 and 69 has not run on any of these: the lead builds both once on the
joined follow-up. On their remade grid stage neither kick is readable, so their `song_drift` lines are unchanged.

**The reading rule as it was before the next section** (limits unchanged, map choice unchanged): the kick is read always; a kick that moves over 4.5 ms is
a fault with its bars. Where the stretches fail and the kick holds in every failing one: no fault, "hats early over a
steady kick". Where the kick cannot say: a stretch counts only if the drum part's single attacks moved there. Where too few
stretches can be read: kick, bass, melody, then drum hits, and the line says which. Nothing readable: not judged.
Planted 13 ms kick drift and 25 ms splice fail on 66, 105 and 146.

| Song, remade map | Before | With the rule |
|---|---|---|
| 105 `fitted` | 13.0 fault | 2.7 ok, bars 1-24 "not read" (single attacks flat) |
| 105 `trimmed` (first choice) | 18.3 fault | 18.3 fault: it really bent bars 1-24 by 10-13 ms |
| 80 `fitted` | not read | 2.9 ok by the melody, 15 of 15 stretches |
| 120 `fitted` | 5.16 fault | 4.2 ok (`60baa944`): its kick is too scattered to judge (6-14 ms inside a stretch); drum and melody hits are flat |
| 66 `followed` (first choice) | 8.5 fault | 20.6 fault: **it bends the kick** to follow the hats |
| 66 straight line | 29 fault | 5.0 fault (`60baa944`; 5.6 before): kick flat about 1 ms between, 4-5 ms early in the first and last 16 |
| 123, 69 | ok | unchanged |

Retries the rule would save, reasoned from remakes: 80 three builds, 105 four, and on 120 `fitted` now passes.
The 7 ms is where 66's bent kick is still read in half its stretches; at 5 ms it would pass unread.

**80's `kicks` and `low_sixteenths`: caused by my splice.** With the song part replaced by the remade song, the sheet's
lines read: splice stretched, both fault (the low end is off in 32 places over 27 bars); straight line, none; splice cut
(`d9be5284`), both ok (1 place). Any map that is not one straight line goes through the same stretcher: **supposed**, worth
reading `low_sixteenths` against that on other songs.

**66's last 1.1 ms is not a section.** On the recording, four-bar blocks of the kick swing between -9 and +8 ms all through;
no step at a section line would flatten it. Left as it reads.

## Cost and limits

- A song with no grid fault takes a little longer (the four attack readings) and comes out as before: 123 = approved bytes
  with the repair in, 69 the same as on the base.
- A faulted song now builds one map more where `fitted` is offered and is not clean: 15 to 25 minutes. Retries here took
  57 (80), 70 (120) and 114 (105) minutes a song.
- `fitted` was shown on three real songs, its splice on one. It rests on made-up-song tests otherwise.

## The kick's own limit and the recording as the measure (lead's rule, 2 January)

**The rule, as the check says it:** what the render adds is the fault, what the recording has is a remark.

- The kick is held to **9.1 ms**: 11.5 ms (one displaced beat in an even row, 2.5 % of the interval at 130 BPM, Friberg and
  Sundberg 1995, doi 10.1121/1.413218; the smallest from 100 to 130 BPM) less 2.45 ms (this reading's noise on click
  tracks). The other threshold asked for, two kicks still heard as one, I found no study of; the nearest is a kick inside a
  groove, 13 ms for trained ears (Camara and others, preprint, psyarxiv jsg94). It is the larger, so it does not set the number.
- Where the kick is over 9.1 ms, it is compared with the recording's own kick in the same stretches (its own tempo, read
  from its own hits). Only what the render adds counts.
- Where the kick is silent in a stretch, it still decides if the time map adds nothing anywhere.
- The stretches and the other parts keep 4.5 ms. Bars laid again by hand, two-tempo songs and songs without a readable kick
  are read as before.

**The ceiling (lead's decision, same night).** A recording's own movement is a remark only up to 15 ms, the sheet's limit
for a whole song (`file_check.DRIFT_LIMIT_MS`, read from there). Over it the line is a fault: "the recording itself moves
N ms here; it needs the fitted map". A DJ lays another record over this file, so a wandering record is our fault too.

**For the owner to know.** The kick's check is looser than before: a move of 4.5 to 9.1 ms that was a fault now passes,
and up to 15 ms passes where it is the recording's own. Where no kick can be read in a stretch, the ceiling cannot be
asked there.

**A bug found before any build:** a build keeps only `source_map` (a point a bar), not `source_s`, so the comparison with
the recording would never have run. It reads `source_map` now, and the tests carry what a build carries.

**Old and new verdict** (`tools/grid/stretches.py`, parts laid on each file's own map, not builds): 69, 123, 124, 146 ok
both. 105 `fitted` 13.0 fault to 4.2 ok: the one window (bars 9-24) is not confirmed by the drums' single attacks. 80 not
read to 2.8 ok, by the melody in 15 of 15 stretches. 120 `trimmed` not read to 6.5 fault. None of these comes from the
kick's new limit: their kick cannot be read.

**66, line map** (the recording itself, sample for sample): kick read in 10 of 15 stretches, 5.0 ms, passes with the remark
that the hats lead it by 19 ms more from about bar 89. Kick to drum high band (sixteenths) 22 to 36 ms, kick to melody 35
to 41 ms the whole song.

## The floor at the cap (found by the two-tempo session on 71)

`grid_view`'s floor is the 97th percentile of a band's attack curve, and the curve stops at 18 dB. With over 3 % of it at
the cap the floor is 18 too, nothing was over it, and the band dropped out silently, leaving the others to time the
stretch. Attacks at the cap now count. No limit moved. It is read in every `grid_view` measurement, so it can change which
map a build picks; 123 and 69 must be built again before anything is said of their bytes. On 105's finished file the
stretches all read 0.8 ms later with it, the drift value unchanged.

## 120 before (main `f66dff51`, sheet read with tree `87d22e41`)

sha256 `8ccaa5f5a43d`, byte for byte what `c5caaec` built. 30 ok, **0 fault**, 6 unsure, 8 not measured: `song_drift`
(0 of 19 stretches), `grid_drift` (6 of 18), `grid_offset` and so `grid_known`. Held, not clean. Map `trimmed`,
`varispeed`, six maps built. Its parts read with `8b09f7d0`: `song_drift` fault 6.5 ms by the melody.

## Later that night (2 January, measured unless said)

**Byte gate on `8b09f7d0`:** 123 `867a439f6eac`, 69 `3f30cf755cda`, both the approved bytes.

**103 on the joined tree** (`a4b47076`, tree `4f6f19bf`): `9acdc092f4b7`, 26 ok, 4 fault (`plain_grid` 30.5 at bar 103,
`lines_on_beat` 0.25, `kicks`, `low_sixteenths`). The lead judges `lines_on_beat` a contradiction inside the check
(`count_place` finds the count right). `beat_one` flips on a small change of the intro (a knife edge of the check). With
the retry mend the build is byte for byte the same: every other map's `plain_grid` was not measured. Built without the
listener (its host refuses the placeholder key here).

**Retry mend** (`4b827c65`, needs `d89defb0`): an unsure `plain_grid` counts as read, so a sure fault ranks behind it.

**For the next head only, after #528** (on this branch, head `b730c96b`; take pinned hashes for #528, not the head):

- a drum band dates stretches only if timed in 3 of them in 2 quarters of the file (a band timed once read "no move");
  no verdict changes on the nine files held.
- a second switch reading against one grid where the hits cannot be compared by shape; agrees within 1.3 ms where today's
  reads; opens 123; the loosely played songs stay not known and now say about how far and how loose.
- "no join" from the build's report where the intro runs into the entry: fault only where the recording is left out or
  played twice (cuts the report records; one it does not record would not be seen); the laid beat has its own line.
- dropped: a bootstrap "loose" reading failed its proof on made files (88.5 % at 8 ms spread, nothing read above).
- not built: matching intro bars to the same bars later (no file has them after the entry).

## The scan of the songs without building them (2 January)

`tools/grid/scan_songs.py WORK NUMBERS` reads each song's count, map choice and the readings that need no render, on the
final head (`src/` writes `16815e2a98d8`), two tempos off, and walks the other maps where a grid reading fails, as
`map_retry` does. **Every scan line from before `140c0145` is void**: `tools/ops/final_run` puts the checkout's `src` first
on the path, so those read the wrong engine. It now loads the tree's engine first, names it in its first line and stops on
any other. Proof before use: 80 and 105 end on the map their finished sheets shipped on, 69 on the approved one.
Not read: `grid_drift`, `tempo_tag`, `switch_timing`, and the sound faults. One song: 6 to 28 minutes, up to about 9 GB.

## Not built: a third map where the map moves and the drummer does not (lead, 2 January)

Measured on the first ten songs read: 8 end on a clean map. The two that do not (103, 114) are the two where gate B's
`map_moves` (`3f418698`) speaks, and no `fitted` map was offered for either.

| Song | Bar lines of the song the map moves (map ms / drummer ms) |
|---|---|
| 103 (`followed`) | 16 -68/-2, 26 +76/-21, 45 -130/+5, 81 +69/-20, 87 -63/+11, 145 -63/+18, 159 -76/+25, 206 -107/-11, 232 +97/-3 |
| 114 (`followed_step`) | 68 +70/-4, 141 +66/-11, 184 +119/+11, 194 -83/-0 |

**Proposed, for the next head:** one more candidate, the kept map with exactly those moves taken back (a line laid through
the drummer's own hits over the moved bars), offered beside the others and judged by the same readings, never forced.
103 and 114 are its first tests. Supposed, not shown: that taking the moves back cures their failing lines. Two songs are
too few to say how common this is; the count over 30 songs comes first.
