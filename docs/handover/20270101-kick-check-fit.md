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
| -3 dB | missed | caught | caught | caught |
| -6 dB | missed | caught | **missed** | caught |
| -8 dB | missed | missed | missed | caught |
| -10 dB | missed | missed | missed | caught |

**The limit:** a second hit within 10 ms is never seen; at -6 dB one at 40 ms is not seen; at -8 dB and quieter only one from about 80 ms.

**The lower limit of the map's reading (`SECOND_MAPPED` 0.14).** Where a kick is read with the map, what stays under 0.20 in the low end still counts
down to 0.14, if it begins where the recording has no hit; the click band and everything over 0.20 are judged as before, and the build's own question
keeps 0.20. Before: -3 dB at 40 ms and -6 dB at 20 ms were missed. On the 12 builds held no line changes (68 still has bar 135 only). The edge is
touchy: at 0.15 one more kick reads on 68 (bar 103) and at 0.13 another (bar 42), because a lower limit also moves where the excess "begins".
Two-tempo's false tails on 103 read 0.06 to 0.11 at the map's place, under it.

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

## After #531: new hits, louder kicks, beating notes (sheet only)

Only the sheet's reading changes (`song_check/sheet.py` is the one caller that passes the map); no first build changes. The
DJ's rounds read the sheet, so a changed fault line can change whether he is asked and what he orders.

- **A new hit has a kick of its own:** over the recording, a peak of 0.14 of a usual kick of that song that is down to half
  within the time its kicks take. A rise that stays under the recording, a small swell of a quiet low end and a low note that
  holds are no longer called new.
- **A second hit after a kick** has one limit, 0.14 of the kick, read over 50 ms windows (two low notes that beat are no hit),
  against the recording levelled by how much louder that kick begins. The beginning is read one way only, up to 18 ms after
  the hit and at both places, so that a second hit cannot be taken for loudness.

Proof set (numbers only; 14 built songs of this machine, two more read by the two-tempo session):

| place | must be | reads |
|---|---|---|
| 68 bar 135, our real second hit | named | named, 0.38 of the kick over |
| made second hits of the tests, 0 to -10 dB | as before | the same table as before |
| made quiet second kick, -5 dB, where the recording has nothing | named | named |
| made low hum that starts where the recording has nothing | not named | not named |
| 68 bars 42, 103; 88 bar 101 | not named | not named |
| 103 bar 209; 71 bar 145 | not named | not named (two-tempo) |
| 103 bar 141, a flat quiet low end | not named | not named, 0.10 of a kick over (two-tempo) |
| 88 bar 9, ours | named | named |

Highest reading of a clean kick with a stroke on the 14 songs: 0.10; the real second hit: 0.38. What is lost: of second
hits laid onto real kicks, up to 7 points fewer are caught than by a plain 0.14 reading (0 dB: 61 to 73 %, -3 dB: 43 to
58 %, -6 dB: 10 to 27 %, by delay 20 to 80 ms). The limits come from 16 songs and are not a law.
