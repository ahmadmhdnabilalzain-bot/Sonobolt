# An instrument's own value moves over bars (rank 9 of the survey; 1 January 2027)

State: **built**, applied on the lead's decision, **measured**; not merged to main. Nobody has heard a move.

## What the producer writes
```
{"name": "stabs", "sound": "chords.supersaw", "moves": {"values.bright": [[1, 0.05], [9, 0.9, "slow"]], "level": [[1, -7], [8.75, 0]]}, "play": [...]}
```
A move like the others (`[bar, value, shape]`), named `values.<name>`, in that value's own range. One such move on a track. The score's
manual says which values may move, and that an opening filter on a made bass gets brighter and not louder, so a build also wants a
`level` move.

## How
`make(events, rate, values)` gives the same samples every time, so `producer/value_moves.py` plays the same notes at a few settings along
the move and crossfades them by the curve: 2 to 6 settings (`MOST = 6`), a fifth of the value's range apart at most. No instrument and no
registry change. Only tone values of our own made pitched sounds may move. Time and pitch values (glide, detune, speed, drop, attack,
release) would blend two different waves. In the renderer: `render.py` (the job and its cache key) and `render_track.py` (`_make`, which
reads the curve from where the audio begins, `LEAD_S` before the first note; a test jumps a value and finds the jump on its bar).

## Measured
- **A score without `values.` moves is unchanged:** the five example scores on a stand-in song, 80 tracks and 5 mixes, identical sample
  hashes with and without the change (against the join's head `8abfb05`). Chops were a fixed stand-in in both runs, and afro_house's marimba (a recording not on this
  machine) was the made marimba in both.
- Half-and-half of two settings a fifth of the range apart against the sound set halfway, 12 basses and 26 synths, worst of five places:
  87 of 90 pairs of sound and value are under -20 dB, 77 under -30. Three are not, and are **kept**, as a sweep only passes that place:
  brightness of `bass.reese` (-16) and `bass.festival` (-19), vowel of `lead.vocal` (-19). Shut out: brightness of `bass.acid` (-4),
  `bass.slap`, `bass.wobble`.
- A whole sweep (brightness 0.1 to 0.9, 8 bars of eighths) against the bass's own voice given a filter that really moves, measured at 9 as
  the top setting: 5 settings -39 dB (`bass.house`), -23 (`bass.reese`), -27 (`bass.pluck`). With `MOST = 6` that sweep plays 5.
- Through the renderer (a scratch run before applying): unchanged score, both tracks kept from the cache; another curve, only that track
  remade; a rendered window equals the same bars of the whole.
- Cost: one render of the track a setting.

## Limits
- The errors compare waves, not what an ear notices.
- Drums, chops and the recorded instruments were not measured and cannot move.
- A made sound added later may move by the NAME of its value; `tests/test_lean_producer_value_moves.py` re-measures every made bass and
  synth, so it fails when such a value does not crossfade cleanly.
- If the three kept pairs should go, add them to `value_moves.NOT`.

## Two worked build-ups
`producer/buildups.py`: 8 bars that build and the 8 of the drop, club and Afro house, each track saying in `why` which writing tool made
it. The producer asks with the tool `worked_buildup(style)`; each fits one tool answer (under 6,000 characters).

Rendered on a stand-in song (a made voice that sings another note of A minor on every beat) and read bar by bar:

| | club | Afro house |
| --- | --- | --- |
| Moved synth, spectral centre bar 1 to bar 8 | 1258 to 3648 Hz | 408 to 1178 Hz (not steadily) |
| Low end (under 120 Hz), bars 1-6 / bar 8 | -14.2 / -44 dB | -13.8 / -20 dB |
| Highs (over 4 kHz), bar 1 / bar 7 | -26 / -22 dB | -31 / -28 dB |
| Last beat of bar 8 | the voice alone | the voice alone |
| Loudness asked / reached | -9.5 / -9.7 LUFS | -10 / -10.2 LUFS |
| Studio checks: ok / unsure / fault / not measured | 28 / 4 / 1 / 7 | 30 / 2 / 1 / 7 |

The one fault in both is `mix_ends`: sixteen bars have no intro or outro for a DJ. The unsure lines are the singer's short stretch without
low end, the spectrum beside four remixes, and in club the beat's steadiness and the stabs rubbing the made voice. At -8 LUFS, which the full examples ask, the limiter would have had to take over 8 dB.
They show the form of a build; whether they sound good nobody knows.
