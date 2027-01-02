# The sheet's kick line: when is a second hit a second hit (1 January 2027)

Branch `claude/kick-check-fit-20270101`, base `bd0672c5` merged in. Store numbers only. Nothing was listened to.

## What was wrong
`kicks` read second hits that are not there. The fit that places a kick (`plain._attack`, ±30 ms) is drawn early by anything before the kick that the
recording lacks, or lands off a stretched kick, and the 150 ms after the kick are then compared out of place (61 bar 21; 103 bars 58 84 103 147 163 203).
A hit the stretcher moved 29 ms read as new (103 bar 128). A record's own hit that ours has louder read as doubled (71 bar 158).

## The rule now (the sheet's reading only)
1. Every kick is read at the fitted place and at the place the build's map gives (`source_map`, from the bar's line; the bar's own place where there is no
   map, and the bar's own speed where the next row lies across a cut). **Missing, weaker or doubled only when it reads so at both.**
2. **Doubled only when what stands over the recording begins after the kick's own body has begun, where the recording has no later hit within 25 ms.**
   A kick, or a later hit of the recording, that ours has louder by 2.5 dB or more is a remark with its dB, no fault.
3. A rise of ours is not a new hit when a hit of the recording within 30 ms is nowhere else in ours (it moved).
4. A hit where the made beat wrote a kick (`beat_under` run, `kicks_at_s`, new in the report) is ours, no fault. A run without that list (older builds):
   the hit is said as **not known**, not as a fault.

**What the check no longer tells:** a second hit that shows only at the fit or only at the map's place; a hit moved by 30 ms or less; a second hit on top
of a hit the recording has there (said as louder).
## What it catches of a real second hit, measured
Made sound, read as the sheet reads it; dB is the second hit under the kick, ms its delay (test `test_what_the_check_catches_of_a_second_hit...`).

| under the kick | 10 ms | 20 ms | 40 ms | 80 ms |
|---|---|---|---|---|
| 0 dB | missed | caught | caught | caught |
| -3 dB | missed | caught | **missed** | caught |
| -6 dB | missed | **missed** | **missed** | caught |
| -8 dB | missed | missed | missed | caught |
| -10 dB | missed | missed | missed | caught |

The misses at -3 and -6 dB are the limit of the tail rule (0.20 in the low band: -3 dB at 40 ms stands 0.18 over, though 0.71 in the click band),
the same at the reading before this change; no new detector was built. A second hit within 10 ms reads as one hit at every level. The first form of
rule 2 also dropped a hit at 20 ms (it counted the kick's own rise as a hit of the record there); mended, and the table holds it.

## The build's own question is unchanged
`groove_finish.loses_low_hits` (whether the limiter is held off) and `lay_bars` call the same function without `clock` or `made`, and then it reads as
before: `test_the_limiters_question_is_read_at_the_fit_alone...`, and on all 12 builds held here every field of the comparison without those two
arguments equals `bd0672c5`'s. `loses_low_hits` itself is not in the diff. The made beat's new `kicks_at_s` is written beside the audio, which it does
not touch. So no build changes a sample.

## Lines that change
12 builds held here (`tools/ops/gate.py`), against `bd0672c5`:
| Store | Built at | Before | Now |
|---|---|---|---|
| 61 | 43b84518 | fault: 1 second hit, 1 weaker low end (bar 21) | ok (1 kick louder, up to 4 dB) |
| 68 | 43b84518 | fault: 7 second hits (bars 26, 73-74, 88, 135, 141, 156), 7 weaker low ends | fault: 1 second hit (bar 135: begins 24-31 ms after the kick, the record has nothing there; not proven either way); the same 7 weaker low ends; 12 hits louder, up to 6 dB |
| 66, 67, 69, 91, 106, 107, 123, 129, 132, 141 | various | ok | unchanged |

Two-tempo's files of 103 and 71 (`852d4684`), read by two-tempo: at `eca2b7d2` (rules 1 and 3) 103 went from 7 second hits to 0 and 71 from 4 to 1
(bar 158). **Rules 2 and 4 are newer and wait for its reading.** 71's other bars need gate A's reading of several tempo changes; this branch alone reads
only the first change and would compare wrong bars there.

## How far the fit lies from the map's place
On 11 builds: not stretched (1833 kicks) under 1 ms except 61's one kick at 30 ms; stretched (1633 kicks) p99 1 ms, except 123: p99 7, largest 14 ms.

## What lay before 61's bar 21
Ours: the made beat's pickup kick on step 14 of every fourth bar (`beat_layer._variation`), finished bars 12 and 20, 5 dB under the kick's peak. The
lead: it stays, a written variation.
