# The kick line and a fit that runs to the edge (1 January 2027)

Branch `claude/kick-check-fit-20270101` from `main`. A check only: no build changes a sample. Store numbers only. Nothing was listened to.

## What was wrong
Store 61 read `kicks` fault: "a second hit the song lacks (bar 21)". `plain._attack` moves a kick's place to where the file rises as the recording does,
within 30 ms either way. There the fit ended at the edge, -30 ms, so the 150 ms after the kick were compared with the recording 30 ms later. At the bar's
own place the file stands 0.00 over the recording (limit 0.20), and from there on the two agree within 1 dB in the low band. 61 is not stretched (one ratio
of 1.0), so this is not the doubling that stretching can make.

## The mend
A fit that ends at the edge of its search is not believed: the kick is compared at the bar's own place, with the same limits. Nothing is skipped.
Test: `test_a_fit_that_ran_to_the_edge_of_its_search_is_not_believed` (a soft swell before a kick draws the fit to the edge; with a real second hit there
too, it stays a fault). It does not cover a fit that stops short of the edge: in made sound a shorter swell moved the place 22 to 24 ms and still read a
second hit.

## Every kicks line held here, old and new
| Store | Built at | Fits at the edge | Old | New |
|---|---|---|---|---|
| 61 | 43b84518 | 1 | fault: 1 second hit, 1 weaker low end, bar 21 | ok |
| 66, 91 | 840c8e4f | 0 | ok | unchanged |
| 67, 106, 107, 132 | 43b84518 | 0 | ok | unchanged |
| 69 | 86f7d03f | 0 | ok | unchanged |
| 129, 141 | 817be6f1 | 0 | ok | unchanged |
| 123 | 36b3fcfa | 0 | ok | unchanged |

**Not yet checked:** 103 and 71, whose doubled kicks are real and must stay faults with the same bars. No build of them was here.

## What lies before that kick in 61
Ours. The made beat adds a pickup kick on step 14 (the "and" of beat 4) of every fourth bar unless the song has a kick there (`beat_layer._variation`).
In finished bars 12 and 20 it is a new hit 5 dB under the kick's peak, where the recording itself is 10 dB under. Its tail (74 Hz) is still 17 to 19 dB
under the kick at the downbeat of bars 13 and 21, which is what drew the fit. It is the pattern's design, not an accident; whether it is wanted is the lead's
to decide. By the lead's rule (louder than 12 dB under the kick) it counts as its own fault; no build code was changed.
