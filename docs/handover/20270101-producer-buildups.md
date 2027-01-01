# Producer: build-ups (1 January 2027, DJAI-683; board row 4)

**State: implemented and measured on one song. Nobody has heard any of it.**

## What there is

`src/djai/lean/producer/buildups.py`, and one tool for the agent, `build_up(from_bar, bars, style, key, kind, voice_bar,
tune, chords, not_like, seed)`. It returns the tracks, effects and chops of one build of 4, 8 or 16 bars. The two old
worked examples (`worked_buildup`) are gone: they stopped the beat and cut to silence.

- **Nine kinds:** `snare`, `hand_drums`, `toms`, `chord_pulse`, `swell`, `riff`, `loop`, `held_word`, `tease`.
- **In every one:** kick, clap and hat run on, quieter than in a drop, and the kick's high-pass climbs 30, 60, 110, 180,
  300 Hz; a chord bed opens under it and stays, 6 dB lower, through the hole; the body stops at the hole (half a bar in a 4 bar
  build, else one bar).
- **Off the shelf, three or four a build:** noise riser, pitched riser, reverse hit, reversed voice, falling sweep, echo
  throw, growing room, climbing roll, sub drop, crash, impact.
- **Afro house and amapiano:** no snare roll and no impact unless asked; three effects.

The producer has to end his own kick, clap, hats and bass where a build begins. The build brings a bass only when `chords`
are given.

## For the checks builder

`buildups.builds_in(score)` reads a score's builds back from their `why` marks; `buildups.need_different(a, b)` gives None,
or the fault in words: the same kind twice, or more than half of the ingredients shared. Nothing calls them yet, so a score
with two equal builds is not refused yet.

## Measured

Each kind, 8 bars, on store song 66 at 128 BPM, into a plain four-bar drop of my own, master asked for -14 LUFS so the
limiter stays out of the way. Half bar by half bar on the finished mix.

| | released remixes (the lead's figures) | these builds |
|---|---|---|
| under 120 Hz against the whole, start to end, dB | -12 to -29 | -5 to -6 at the start, -27 to -31 at the end |
| 500 Hz to 2 kHz, rise, dB | 3 to 5 | 3 to 8 |
| tone centre, start to end, Hz | about 300 to 1600 | 490 to 740 at the start, 650 to 2500 at the end |
| level, highest to lowest before the hole, dB | within 2 (the board asks 3) | 1.4 to 2.6 |
| the hole against the bar before it, dB | -5 to -7 | -5.2 to -7.4 |
| the drop against the build, dB | +3 to +7 | +4.6 to +5.0 |

At 4 and 16 bars, asked the same way: level within 2.6 dB before the hole, the hole -4.2 to -7.3 dB, the drop up 5.2 to
5.7 dB (4 bars) and 3.5 to 4.0 dB (16 bars), under 120 Hz -24 to -30 dB at the end.

Asked for -9 LUFS instead, the limiter works its full 8 dB on this sparse test mix and flattens the step into the drop.

Tone centre is my spectral centroid (power-weighted); how the released figure was taken I do not know.

## Where it misses

- The builds start with more low end than the released ones: drums and one pad are little besides the kick.
- `swell`, `chord_pulse` and `tease` end darker than 1600 Hz; `snare` ends brighter.
- The drop in the measurement is mine, not a remix's: the step into a real drop depends on that drop.
- The balance was set by measuring on this one song. The Afro house and amapiano versions were rendered for two kinds and
  one kind.

## Tests

All producer tests on the newest join at the time: 1,660 passed, 39 skipped, none failed.
