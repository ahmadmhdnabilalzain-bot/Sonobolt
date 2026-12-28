# Intro materials: pass mark (written 27 Dec 2026, before the run)

The entry stays at the engine's bar. Listed per song (`build_song(..., intro_list=8)`): the engine's intro and up to
seven others, each 8 bars, each built and run through the checks of any build.

- **Usable:** no judged check failed, and on a song not known to be instrumental the lyric check ran. Checks not judged
  are listed beside it.
- **Clearly different:** the two intros' sets of song bars share under half of the smaller set.
- **Pass:** at least 2 usable, clearly different materials on at least 4 of the songs 05, 16, 19, 23, 30.

Known before the run: 05 has no matched lyric line, so it can have no usable material; the mark needs all other four.

## Result

**Met on 4 of 5** (28 Dec; run at `637dbe79`, 8 intros listed per song, song bars counted from 1).

| Song | Usable | Refused, and why |
|---|---|---|
| 05 | 0 of 8 | all: the lyric check cannot run (no matched lyric line) |
| 16 | 8 of 8 | |
| 19 | 7 of 8 | bars 65-68: `intro_gaps` |
| 23 | 7 of 8 | bars 55-58: `intro_phrase` |
| 30 | 5 of 8 | bars 18-21, 54-57, 74-77: `intro_phrase` |

Limits. "Clearly different" is by song bars only. Nearly every listed loop is one 4-bar phrase played twice with the same
parts in all eight bars, so they differ in material, not in how they build. "Usable" is no failed check: many have a
check not judged (16: `switch_timing` on all eight), which is not a clean pass. Nobody has listened to any of them.
