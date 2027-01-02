# The house form on store song 100, from the tools only (1 January 2027)

No paid model, and no level, move, bar or note chosen by hand. **Measured. Nobody has heard it.** The audio is not in Git.
Built on `claude/producer-train2-20270101` at `826751e5`; the gate is the checks builder's (`b0a41130`).

- `assemble.py`: the only new code. It passes one tool's answer to the next; what it had to decide for lack of a tool is the
  first list below.
- `score.json`: what it wrote, after the mix engineer (`engineer.improve`, two rounds kept). The bass is the flag
  `"bass_line": true`, not notes; writing it out gives the rendered score exactly.
- `checks.json`: the check lines of the render.

## What the tools cannot do

### No tool does it, so `assemble.py` decides
1. **Write a score from a style and a form.** Nothing does; this is the whole of `assemble.py`.
2. Lay a style's own arrangement with the form tool (`forms.plan` reads only `forms.toml`): each section's job and singing
   are named in code.
3. Say at what tempo to take the song in a style (a private function of `styles` is called).
4. Give the chords of the remix's bars from the takes of the plan.
5. Turn a pattern's family of sound (`kick`, `hat`, `perc`) into a sound of the style's kit, or the style's `keys` into a
   sound.
6. Choose among a style's patterns beyond their energy range: the first that fits is taken every time.
7. Put the song's own swing on the new drums: the style's usual swing is written.
8. Write the style's sends and echoes on the voice (the renderer does not lay them on by itself), so `vocal_space` faults.

### Two tools that do not fit each other
9. The build tool writes its own bass, which `"bass_line"` refuses: the build's bass is dropped.
10. The build tool makes its own drum tracks instead of carrying on the remix's kit.
11. The kick chooser answers with a bass level that `"bass_line"` has no place for. It also chose the third of the key's
    chord where the drop's chord does not hold it (`kick_sound` fault): it was given the song's chords, not the drop's.
12. The engineer's strips put **saturation and a clipper on the recorded hook** (the lead role's usual chain, written out
    with its own EQ), which the club rules forbid on a recording. No check of the house style catches it.

### What was wrong in the result and no tool mends
13. **Loudness.** The loudest 8 bars are -11.6 LUFS (-10 to -8 wanted, -9 aimed): the gate's one fault. The engineer only
    asks the master for more (-9, -7.5, -6); the limiter holds for the hits and nothing makes the mix denser.
14. The builds keep their lows to the end (`builds`), and the second drop is the first again (`second_drop`, 1.1 dB apart):
    no tool varies a repeat.
15. The tune stands 1 dB over the drums where released drops have 3 to 7, after two rounds of the engineer.
16. Takes that start inside a word (renderer warnings) and one that starts two beats off the song's bar lines
    (`voice_time`).
17. The shaker or percussion pattern with the style's swing reads as 44 % loose hits (`drums_time`).
18. The song's split has a silent drum part (`stems`): nothing says whether the split failed or the song has no drums.

## What came out
160 bars at 124 BPM (5:10); the drop is the song's recorded instrumental figure; **73 % of the distinct lines**
(`voice_plan.share`); the singer found in all 84 bars that should have him.

| | Song 100 (tools only) | Wanted |
|---|--:|---|
| Peak over average, dB | 12.1 | 9 or more |
| Attack of the hits in the drops, dB (the gate's row) | 8.7, 8.6 | 5 or more |
| Loudest 8 bars, LUFS | -11.6 | about -9 |
| Left against right | 0.73 | releases' middle 0.74 |

Gate: 1 fault (loudness), 1 not measured (`lead_share`, no splitter). Checks: 41 ok, 12 unsure, 6 fault
(`kick_sound`, `limiter`, `loudness`, `builds`, `second_drop`, `vocal_space`), 3 not measured. The master's 3 dB of attack
taken (`limiter`) is a report line by the lead's newer rule, since the finished file keeps 8.6 dB or more.
