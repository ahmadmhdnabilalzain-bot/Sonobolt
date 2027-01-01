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

## What the producer reads (second set)

`tests/test_lean_producer_words.py`: knowledge entries and examples, style files, worked scores, manuals and the brief, held
to the code. At 1c8dfb34: 22 green, 5 red. Each red one is a finding sent to its writer; none is softened.

| Finding | Where | Writer |
| --- | --- | --- |
| A variant's words give its own tempo, swing and loudness; no `[variants]` table, so the code plays all four alike | `styles/house.toml` | house style |
| "about -10 to -9" LUFS against style masters of -8 to -10.5 | `production.loudness-slower-styles` | production |
| "the usual chain cuts at 150 Hz": 120 in afro_house | `production.percussion-round-the-voice` | production |
| Adds `cents` to the kick's Hz by hand: twice once the renderer tunes drums | `production.kick-tune-to-the-key` | production |
| Swing 0.2 to 0.4; no style goes past 0.25 | `remix.swing-the-plucks` | craft |

Also sent, without a test: the "usual chains" in `production.strip-replaces-the-usual-chain` are house's; snippets such as a
lone high-pass replace a track's whole chain when pasted as its strip (`production.one-main-low-source`);
`production.club-loudness-range` says about -8 for house, whose style masters at -9.

Limits: prose advice that names no sound, setting or figure is not judged by any test. The checks of names and snippets show
that a thing exists and is accepted, not that it does what the sentence says. The worked `afro_house` score needs the sample
packs fetched (`mallet.marimba`); the test leaves that refusal out.
