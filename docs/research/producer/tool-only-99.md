# Song 99, tool-only version in house (piano)

Score: `tool-only-99.json`. Train 2 at `27082ea9`, as it is. 160 bars at 124 BPM (the song's own), 73 % of the distinct lines.
Every choice is a tool's or a check's answer. Measured only: nobody has heard it.

## Choices

| What | Chosen | Whose answer |
| --- | --- | --- |
| Style | house, variant piano | `style house`: 124, "a real melody and chords" |
| Form | "built drops", full | `form`: two build-ups |
| Singer, takes under him | as the form names them, echo -18, hall -20 | `form`, check `vocal_space` |
| Kick | `kit.house_kick` tuned A 55 Hz | `kick_choice` (it names Am the home chord; mended on the hits branch, not in this head) |
| Clap, hats, shaker, conga | house patterns, swing 0.14; `saidi` layer in the drops | `style house`, `rhythm` |
| Drop lead | the song's recorded hook, song bars 46 to 49 | `form` |
| Chords | `piano.house`, the song's own, "piano: push" | `chords`, `style house` |
| Bass | `"bass_line": true`, bus level 2.7 | `bass_line`, `kick_choice` |
| Builds | `build_up` snare, then `chord_pulse`; no pad bed; half a bar of silence | `build_up`, check `style_rules` |
| Master | -9 LUFS, drum bus clipped | `style house` |

## Seven faults

| Fault | Tool that made it | Reads | Who owns it |
| --- | --- | --- | --- |
| `old_drums` | takes under the singer | 12 % of the take at bar 76 | material, style-club |
| `lead_share` | level of the recorded hook | 6 dB under the drums in all drops | synth, instruments |
| `tone` | top of the drops | 1.6 kHz at -24 to -27 dB, releases -21 to -9; 4 kHz low too | synth, instruments |
| `builds` | `build_up`, `chord_pulse` | falls 3.8 dB from bar 125 | daw-survey |
| `limiter` | check (its 1 dB rule is withdrawn) | drop 1 loses 1.3 dB | checks |
| `style_rules` | `form` | `hook 2` does `hook 1` again with nothing new | style-club |
| `gaps` | `form` or `section_turns` | 720 ms of nothing at bar 17 | style-club, daw-survey |

Master -10.0 LUFS against -9 asked.

## The owner's five points

| Point | Line | Reads |
| --- | --- | --- |
| the kick sounds off | `kick_sound` (checks); `kick` (gate) | both pass: body 55 Hz, click -27 dB |
| build short, dry, no effects | `builds` (checks) | not dry; 4 bars pass with the reason; one build falls before its hole |
| the two builds alike | `builds`; `builds_differ` (gate) | differ; 8.3 dB |
| no low end | `low_runs` (checks); `running_bass` (gate) | pass; -5 dB, 4 of 36 blocks thin |
| not mixed or mastered | `third_octaves`, `peaks`, `loudness` (gate); `tone`, `lead_share` (checks) | `third_octaves` 43 dB outside, 35 allowed; peaks 9.5 and -10.0 LUFS pass |

| Mark | Reads | |
| --- | --- | --- |
| bass out 5 dB or more before every drop | low end of the drops +7 and +9 dB over the bars before | passes |
| drop 3 dB or more over its build | builds lie 3 and 4 dB under their drops | passes |
| the two builds unlike | 8.3 dB a cell | passes |

Gate from `70144b9d` with `--ours`.

## New gaps

- House style names sounds `kick`, `clap`, `hat`, `perc` and `keys`; none exists, so the producer has to guess one.
- The form's `hook 2` repeats `hook 1`, which the style's own rule refuses.
