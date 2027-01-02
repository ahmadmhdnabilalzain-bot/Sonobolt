# Store song 41 in house, from the tools only (2 January 2027)

A song nobody had tuned anything on, on train 4 (`dfec0211`) with this branch's house style. No paid model. **Measured.
Nobody has heard it.** The audio is not in Git. The booth folder came from an earlier card script of mine, so
`producer.reading` was not tried.

## Where a hand was still needed
1. **`draft` wrote a score that cannot be played**: a take starts at song bar 0.125, before bar 1 (tracks `voice` and
   `song under him`). I moved it to bar 1. That costs the lyric rule: 71.2 % of the distinct lines with the unplayable
   take, **69.9 % without** that piece (70 % is the rule). The form tool counts a pickup the score cannot hold. (craft,
   style-club)
2. **The engineer's command refuses the draft's score** ("the score has no 'bass_line'"): it had to be written out with
   `agent.written_out` first. (production, craft)
3. ~~No command runs the checks.~~ **My mistake, corrected**: `play` runs them and prints every line not passed. I read
   its output before it had finished. So three hand steps, not four. (`checks_run.py` here only adds a JSON file and the
   kept lines.)
4. **The gate needs the tempo and the drops typed in**: alone it read 125 BPM for 124 and found no drop, so seven rows
   were not measured. I gave `--bpm 124` and the two drops that follow builds. (checks)

No hand was needed for the form, the variant, the sounds, the two builds or the mix.

## What came out, with those four steps
`draft` → `engineer` → `play` → `gate --ours --style house`.
Form "one hook bar in the drop", 122 bars at 124 BPM. Loudest 8 bars -9.4 LUFS (aim -9), limiter 4.2 dB at most.
- Gate: **2 faults**: `tone_slope` -2.76 dB an octave (-2.5 allowed), `third_octaves` 55 dB outside the releases (35
  allowed). Builds differ by 3.5 dB. The build line is a remark (the drop stands 3 dB over the bars before it).
- Checks: 46 ok, 12 unsure, **2 fault**, 2 not measured. `lead_share`: the lead and the singer stand 1.6 to 1.8 dB
  **under** the drums in all four drops (3 over is needed). `tone`: holes at 400 to 1000 Hz in the drops.
- The engineer says why it stops: nothing more is cut or raised "because the singer sings here".
