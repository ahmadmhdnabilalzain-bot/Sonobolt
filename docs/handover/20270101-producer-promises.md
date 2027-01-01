# Producer, "promises": does the render do what the score says? (1 January 2027)

Branch `claude/producer-promises-20270101`, on the join `2829887b`. `tests/test_lean_producer_promises.py`: 71 tests, about
55 s, made-up material and the studio's made sounds, each promise measured in the sound beside a case that measures
differently. Nothing was heard. Real songs, sampled sounds and `voice.take` are **not** covered: takes are stand-ins.

## The lead's decisions, applied here
- `score.check` refuses an unknown `style`, and an unknown `variant` naming the style's own (`score._style`).
- A ghost hit ducks nothing on purpose: the score's words and the test now say so.
- `cents` is for everything new that has a note, a drum with a note too: words changed; the render has to do it.

## Red on purpose: 5 tests, for the renderer's builder
| Test | What happens |
| --- | --- |
| `..gain_of_a_tracks_only_take..` | `take.gain` -9 on a track's only take changes nothing: the automatic balance undoes it |
| `..variant_of_a_style_is_played` | `variant` is ignored: amapiano soulful is mastered to -9.5, not -10.5, with the plain balance |
| `..level_of_a_bus_takes_the_echo..` | a bus at -40 dB leaves its tracks' room, hall and echo at full level |
| `..silence_stays_whole..` | once any silence has `but`, the others are no longer digital silence (peak about -51 dBFS) |
| `..follows_the_score_cents_a_drum_too` | `cents` does not move a drum with a note; it must move the drum's own value, not resample the hit |

## Other builders' tests the new refusals break (their files, not changed here)
- `tests/test_lean_producer_render.py`: `"style": "none"` is refused; deleting the key makes all 18 pass (tried).
- `tests/test_lean_producer_agent.py`: uses `variant` as a free label (also in rehearsal "ways"); it needs another place.
- Already failing on join `2829887b` before this: `checks::test_no_style_no_balance` and
  `value_moves::test_every_value_allowed_on_a_made_sound_crossfades_cleanly`.

## Seen, not a finding
- A score has at least 16 bars; the tests lower that limit.
- A choke group changes a track's automatic level (about 1 dB on an open hat), since the level is read over what plays.
- `sections[].energy` is accepted and changes no sound; the score's words promise none.
