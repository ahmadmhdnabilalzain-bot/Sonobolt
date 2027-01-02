# The house form on store song 100, from the `draft` tool (2 January 2027)

No paid model. The score is the `draft` tool's own, then the mix engineer. **Measured. Nobody has heard it.** The audio is not
in Git. Built on train 3 (`838538d0`) with the newer heads of `production`, `checks`, `daw-survey`, `style-club` and `craft`
laid on top, and the house style of this branch.

- `run_draft.py`: the run. `score.json`: what `draft(…, "house", variant="piano")` wrote, before the engineer; it holds no
  bass notes. `tools.txt`: the draft's choices, what it did not know, and the engineer's changes (rerunning them gives the
  rendered mix). `checks.json`: the check lines.

## What came out
144 bars at 124 BPM; form "built drops" (the style's first). **Gate: 1 fault (`build`)**, 1 not measured. Checks: 47 ok,
8 unsure, **5 fault**, 2 not measured. Loudest 8 bars -9.1 LUFS, attack 6.1 and 6.0 dB, peak over average 10.0 dB.
**60 % of the distinct lines** by `voice_plan.share`, under the 70 % rule, while the form tool believed it kept 70 %.

## The faults, each with its owner
| Fault | What | Owner |
|---|---|---|
| `builds`, `gaps`, the gate's `build` | The second build is empty: 3.6 s of dead air in bar 111, nothing grows, the level falls 15 dB | daw-survey (the proposer offered 1 build of 2; others refused by `old_drums_trace`) and craft (`draft` leaves the section empty) |
| `lead_share` | Drops 3 and 4: the lead stands 0 dB over the drums, 3 needed | production (engineer / `lead_level`) |
| `tone` | Drop 2: 63 Hz boomy by a little | production (engineer) |
| `vocal_space` | The first verse has no echo or hall on the voice | craft (`draft` writes no sends) |
| not a check fault: 60 % of lines | `forms` counts kept lines differently from `share` | style-club and voice |

## Where I had to step in by hand
1. **The build proposer** was given a song bar that leaves room for 8 bars: as drafted it read past the song's end and gave no
   build at all (`track 'b5 bed': take [129, 137]: the song has 133 bars`). Sent to daw-survey.
2. The draft was written out (`agent.written_out`) before the engineer: its command line takes a written score.
3. I asked for the `piano` variant; no tool chooses the variant.
4. The gate was told the two drops that follow builds; given all four drop sections it judged two continuing drops as new ones.

## Earlier runs, for the record
With my own glue script (`assemble.py`, in this folder's history): train 2 at `826751e5`, -11.6 LUFS and 6 check faults; train 2
at `27082ea9` with one hand-set constant, gate 0 faults and 2 check faults (`energy_curve`, `vocal_space`).
