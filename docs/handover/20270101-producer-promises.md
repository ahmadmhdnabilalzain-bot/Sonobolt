# Producer, "promises": does the render do what the score says? (1 January 2027)

Branch `claude/producer-promises-20270101`, on the join `ffe4d01d`. `tests/test_lean_producer_promises.py`: 68 tests, about
50 s, made-up material and the studio's made sounds, each promise measured in the sound beside a case that measures
differently. Nothing was heard. Real songs, sampled sounds and `voice.take` are **not** covered: takes are stand-ins.

## Red on purpose: 7 tests, each a finding
| Test | What happens | Where |
| --- | --- | --- |
| `..gain_of_a_tracks_only_take..` | `take.gain` -9 on a track's only take changes nothing: the automatic balance undoes it | `render.py` |
| `..variant_of_a_style_is_played` | `variant` is ignored: amapiano soulful is mastered to -9.5, not -10.5, with the plain balance | `render.py` |
| `..variant_the_style_does_not_have..` | an unknown `variant` passes `check` | `score.py` |
| `..level_of_a_bus_takes_the_echo..` | a bus at -40 dB leaves its tracks' room, hall and echo at full level | `render.py` |
| `..silence_stays_whole..` | once any silence has `but`, the others are no longer digital silence (peak about -51 dBFS) | `render.py` |
| `..a_ghost_too` | a hit softer than 0.4 ducks nothing, though the score says "every hit" | `render_mix.py` |
| `..a_drum_too` | `cents` does not move a drum with a note (a wood block stays put), though "everything new" is tuned | renderer or the score's words |

The last two may be meant: then the score's words should say so, and the test with them.

## Seen, not a finding
- A score has at least 16 bars; the tests lower that limit.
- A choke group changes a track's automatic level (about 1 dB on an open hat), since the level is read over what plays.
- `sections[].energy` is accepted and changes no sound; the score's words promise none.
