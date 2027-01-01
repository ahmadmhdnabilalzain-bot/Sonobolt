# The sub, 808 and bass generator (1 January 2027)

**State: implemented and measured. Nobody has heard it. The old basses are still there.**

Files: `src/djai/lean/producer/bass_gen.py` (the voice and its nine families), registered by `sounds_bass.py`; `bass_judge.py` (a family inside a
full drop beside a human remix; `docs/research/producer/BASSGEN.md`); `tests/test_lean_producer_bassgen.py` (64 tests).

## Sounds
`bass.808_long`, `808_punch`, `808_drill`, `sub_club`, `reese_wide`, `donk`, `log_drum`, `latin_pluck`, `khaleeji`. Each has `weight`, `grit`,
`punch`, `length` (seconds to fall 20 dB), `slide` (seconds into an overlapping note; one step at 128 bpm is 0.117), `width`.
- Sub: a sine on the note, mono, falling into it at the start, phase 0 at every strike. Duck it with the score's `duck` (the judge uses 11 dB
  over 0.3 of a beat under the kick, near the lead's own trial).
- Upper part: harmonics locked to the sub, computed on one cycle (drive plus a saw's series), so the sub stays clean and nothing aliases.
- Surge XT is not used: it is to come through the synth builder's door; this is our own maths.

## Measured
- Judged in the drop of `first-remix-66.json` (its drums and bass pattern at G1, 128 BPM) against the bass of the human remix in
  `remix-parts.json`: the third-octave shape from 50 Hz to 2 kHz is 2.4 to 3.9 dB off on average (`bass.rolling`, used before: 12 dB).
  Level -6 to -9 dB against the whole (remix -9.9), peak over average 10 to 21 dB (remix 16). One song, one pattern, split references.
- Tuned within 0.6 cent, quarter tones included; aliasing under -79 dB; mono under 120 Hz; yardstick clean.
- Four minutes: 0.2 s for a repeating line, up to 8 s with no two notes alike.

## Limits
Family settings are judgement and one measured reference (a club remix), not matched to trap, amapiano or Khaleeji records: none were
measured. The drive is blended between two amounts instead of following the level. No phase knob against a particular kick; ducking is the
score's. `donk` sits 4 dB under the common level so that its short hits do not pass full scale.
