# Trial: the club style on a real song, by hand (store 99, 1 January 2027)

No model was asked and nothing was paid for. The score was written by hand (a throwaway script laid the song's chords under the
sung bars), rendered by `producer.render` and measured by `producer.checks`. **Measured, not heard.** Audio stays outside Git.
`score.json` beside this page is the final score (numbers and chord names only), `checks.json` its check lines.

## The song and the form
Store 99, built with `booth.deck.make(..., mend=False)`: 124 BPM, 155 bars, D minor, +2 cents. Remix: 125 BPM, 128 bars (4:06),
after the map of the second human remix of it (the singer whole, drops without the singer, the short opening line in the breaks).

| Remix bars | What | Voice (song bars) | LUFS |
| --- | --- | --- | --- |
| 1-17 | intro: beat and one-note bass, the song's hook on an oud from bar 9 | enters at 16.4 | -8.6, -8.3 |
| 17-33 | verse, no low end | 11.4-44.5, one pass | -11.9 |
| 33-49 | the beat back under the running singer | (the same pass) | -8.3 |
| 49-65 | break on the short line, then build | 3.5-11.25 | -13.1, -11.3 |
| 65-81 | drop 1, a new two-bar tune | none | -8.1 |
| 81-105 | second pass | 90-111.5, one pass | -8.3, -8.4 |
| 105-113 | break on the short line again | 3.5-11.25 | -11.4 |
| 113-121 | drop 2, the song's hook on the lead | none | -8.1 |
| 121-129 | outro: beat, no bass, the hook | none | -8.3 |

## Rounds
| Round | What changed | Faults |
| --- | --- | --- |
| 1 | first score | 6: loudness, drops weaker than a sung section, fewer onsets, weak outro, no tension into half of drop 1 |
| 2 | clips on drum and voice buses; one 16-bar drop with more layers; shaker; no bass in the outro | 2: loudness, onsets |
| 3-4 | clips on bass and music buses too; shaker in the quiet parts; build starts with the snare | 0 |
| 5 | the song's tunes are read now: hook in intro, outro and drop 2 | 0 |
| 6-9 | oud for the riff (5 dB down), wider pad, clean start of the first take, quieter pads in the breaks | 0 at the end (37 ok, 3 unsure) |

## The final render
- 37 lines ok, 3 unsure, 0 faults. Render about 70 s, checks about 90 s (2 threads).
- Unsure: **loudness** -9.1 LUFS where -7.4 was asked (the limiter is at its 8 dB); **tone** 120 to 500 Hz narrower than the human
  remixes; **balance** the pad 6 dB under the style's place (it is dipped in the breaks on purpose).
- Hook heard 6 times from 42 s; 96 % of the tune's notes in contour; voice within 4 ms of its place; no old drums found; voice
  covered in 0 of 71 sung bars; new instruments +1 cent from the singer; loudness contrast 4.9 LU (the original 4.7, every human
  remix measured was wider than its original).

## Later the same day (the newest join)
The reader now reads the song's instrumental riff as its "hook" and the sung one as "sung"; the riff is what the intro, the outro
and drop 2 play. The production builder's balance for club was tried (chords at -8) with deeper pad dips in the breaks: **36 ok,
3 unsure (tune, loudness, balance), 1 not measured (the drum-trace way is blind on this song), 0 faults**; tone now within the
human remixes, loudness contrast 4.5 LU, loudness still -9.1 of -7.4. `score.json` and `checks.json` here are this version; the
table above and the attached audio of the session are the one before. `checks.py` calls `render_mix.Room(setting)` while the
renderer's `Room` takes `(key, setting)`: patched in the measuring script only.

## Hard, wrong or missing (and who was told)
- Master cannot reach a real remix's loudness: drops sit at -8 LUFS with every bus clipped (renderer).
- `mix_ends` faults any radio-form remix, as the score carries no form; the balance check ignores `variant`; plucked attacks of
  `string.oud` and `string.qanun` read as clicks (checks; synth).
- `voice.take` says "ends inside a word" where the voice part is silent: word timings reach over gaps and 0.3 to 0.45 s are cut
  (voice).
- `clap.club` and `clap.house` land late; `clap.tight` is 15 ms late, still "ok" or "unsure" (drums, already told).
- The song's hook reads with several notes between semitones while its mode reads "major or minor"; no "riff" tune was read
  (material).
- The build: the DJ's map repair took over 20 minutes (`mend=False`: 373 s with the transcription); the speech model downloads
  only with `HF_HUB_DISABLE_XET=1` on this network; "lyrics reader failed (ModuleNotFoundError)".
- For a producer working from `Material.text()` alone: laying chords and pads under a take needs the take's offset applied to
  every chord bar by hand. A helper that gives the chords in remix bars for a score's takes would save the most work.

## What the render showed wrong in the club style (put into `club.toml`)
`clap.tight` until the others are on time; bus clips; which layers belong only to drops; a percussion shaker; no bass in the
outro; riffs on plucked strings 5 dB down. `club.json` carries the bus clips.
