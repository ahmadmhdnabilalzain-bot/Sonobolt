# The house form on store song 100, from the tools only (2 January 2027)

No paid model, and no level, move, bar or note chosen by hand except the one constant named below. **Measured. Nobody has
heard it.** The audio is not in Git. Built on train 2 (`27082ea9`) with daw-survey's build tool (`f1af25e7`) and the checks
builder's gate (`382374ec`) laid on top.

- `assemble.py`: the only new code. It passes one tool's answer to the next; what it had to decide for lack of a tool is the
  list below.
- `score.json`: what it wrote, after the mix engineer (`engineer.improve`, three rounds kept). The bass is the flag
  `"bass_line": true`, not notes; writing it out gives the rendered score exactly.
- `checks.json`: the check lines of the render.

## What came out
160 bars at 124 BPM (5:10); the drop is the song's recorded instrumental figure; **73 % of the distinct lines**
(`voice_plan.share`). **Gate: 0 faults**, 1 not measured (`lead_share`, no splitter). Checks: 46 ok, 12 unsure, 2 fault,
2 not measured.

| | Song 100 | Wanted |
|---|--:|---|
| Loudest 8 bars, LUFS | -9.0 | about -9 |
| Attack of the hits in the drops, dB | 6.8, 6.9 | 5 or more |
| Peak over average, dB | 9.7 | 9 or more |
| Four bars before each drop, dB under it | -5, -5 | 3 or more, mostly 4 to 7 |
| Bars right before the drop without low end | 8, 0 | |
| The two builds apart in the sound picture, dB | 5.1 | 2.5 or more |

The builds are two kinds the build tool's proposer offered as passing on this song: a tom roll with the bass out for all
8 bars, then the music opening wide with no beat. The gate reads no bar without low end before drop 2: the bass tool keeps
writing the line through it whatever shape the build tool chose.

## What the tools cannot do
### No tool does it, so `assemble.py` decides
1. **Write a score from a style and a form.** Nothing does; this is the whole of `assemble.py`.
2. Lay a style's own arrangement with the form tool (`forms.plan` reads only `forms.toml`).
3. Say at what tempo to take the song in a style (a private function of `styles` is called).
4. Give the chords of the remix's bars from the takes of the plan.
5. Choose among a style's patterns beyond their energy range: the first that fits is taken every time.
6. Put the song's own swing on the new drums: the style's usual swing is written.
7. Say which song bar lies under a build.
8. **Write how far a build lies under its drop.** The desk's 2.5 dB leaves it short of the gate's 3 (the first run failed the
   gate on this), so the constant -5 dB is written.
9. Write the style's sends and echoes on the voice, so `vocal_space` faults.

### Two tools that do not fit each other
10. The build lowered as the released ones are now reads as out of order to `energy_curve`, which compares the written
    energy (0.75) with measured strength. That fault stays.
11. `"bass_line"` has no place for the kick chooser's bass level, and does not follow the build tool's shape of the low end.
12. The engineer's strips put **saturation and a clipper on the recorded hook** (the lead role's usual chain, written out
    with its own EQ), which the club rules forbid on a recording. No check of the house style catches it.

### What is still doubtful in the result
13. Takes that start inside a word (renderer warnings) and one that starts two beats off the song's bar lines (`voice_time`).
14. The new instruments rub against 32 % of the singer's held notes, mostly the written bass line (`pitch_clash`, fault at 35).
15. The song's split has a silent drum part (`stems`): nothing says whether the split failed or the song has no drums.

## The first run, for the record
On train 2 at `826751e5`, before the newer build tool and desk: loudest 8 bars -11.6 LUFS (the gate's one fault), 6 check
faults, both builds keeping their lows and the second drop the same as the first.
