# The kick line and a fit that runs to the edge (1 January 2027)

Branch `claude/kick-check-fit-20270101` from `main`. A check only: no build changes a sample. Store numbers only. Nothing was listened to.

## What was wrong
Store 61 read `kicks` fault: "a second hit the song lacks (bar 21)". `plain._attack` moves a kick's place to where the file rises as the recording does,
within 30 ms either way. There the fit ended at the edge, -30 ms, so the 150 ms after the kick were compared with the recording 30 ms later. At the bar's
own place the file stands 0.00 over the recording (limit 0.20), and from there on the two agree within 1 dB in the low band. 61 is not stretched (one ratio
of 1.0), so this is not the doubling that stretching can make.

## The rule: when a fit is believed
The sheet reads every kick twice: at the fitted place, and at the place the build's own map gives (`source_map`, counted from the bar's line; the bar's own
place where there is no map). The map's place needs no fit. **A kick counts as missing, weaker or doubled only when it reads so at both.** A fit is therefore
never believed alone, whether it ran to the edge of its search or stopped short of it. Nothing is skipped and no limit changed (second hit: 0.20).

The build's own callers of the same function (`loses_low_hits`, which can switch the limiter, and `lay_bars`) give no map and read exactly as before, so no
build changes a sample. The first form of this mend changed the fit itself and could have; it is not used.

Tests (`tests/test_lean_song_check.py`): a swell before a kick that draws the fit to the edge, and one that draws it 22 to 24 ms, read a second hit at the
fit alone and none at both places; a real second hit (a louder note 150 ms on, or the kick again after 70 ms) stays one with every swell, with a map,
without one and at the fit alone; with a map, a kick left out or softened is still told, stretched or not. 103 passed.

## How far the fit lies from the map's place, measured
| Songs | Kicks | p99 | Largest | Over 12 ms |
|---|---|---|---|---|
| Not stretched: 61, 91, 106, 107, 132 | 1833 | 0 ms (61: 10) | 30 ms (61's one) | 1 |
| Stretched: 66, 67, 69, 129, 141 | 1578 | 1 ms or less | 1 ms | 0 |
| Stretched: 123 | 55 | 7 ms | 14 ms | 1 |

So in these builds the map is good to about 1 ms, and no threshold on the distance is needed: a loss must show at both places. Measured with the fit's own
search of 30 ms either way, on the kicks the sheet compares. 103 and 71, where two-tempo saw fits 14 to 30 ms off, are not in this table.

## Every kicks line held here, old and new
| Store | Built at | Old | New |
|---|---|---|---|
| 61 | 43b84518 | fault: 1 second hit, 1 weaker low end, bar 21 | ok |
| 66, 91 | 840c8e4f | ok | unchanged |
| 67, 106, 107, 132 | 43b84518 | ok | unchanged |
| 69 | 86f7d03f | ok | unchanged |
| 129, 141 | 817be6f1 | ok | unchanged |
| 123 | 36b3fcfa | ok | unchanged |

**Not yet checked:** 103 and 71 (being built at `852d4684`). Two-tempo showed by a plain speed change that 103 has no real doubled kick; its flagged bars
are 58, 84, 103, 128, 147, 163, 203, of which 128 is a new hit and another rule. 71's bars 143, 157, 158, 169 are settled neither way.

## What lies before that kick in 61
Ours. The made beat adds a pickup kick on step 14 (the "and" of beat 4) of every fourth bar unless the song has a kick there (`beat_layer._variation`).
In finished bars 12 and 20 it is a new hit 5 dB under the kick's peak, where the recording itself is 10 dB under. Its tail (74 Hz) is still 17 to 19 dB
under the kick at the downbeat of bars 13 and 21, which is what drew the fit. It is the pattern's design, not an accident; whether it is wanted is the lead's
to decide. By the lead's rule (louder than 12 dB under the kick) it counts as its own fault; no build code was changed.
