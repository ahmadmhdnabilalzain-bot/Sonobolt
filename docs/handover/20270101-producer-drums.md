# Producer, part "drums": synthesised drums and transitions (1 January 2027)

Branch `claude/producer-drums-20270101`. **Implemented and measured; nothing has been heard by anyone.**

## What there is
- `src/djai/lean/producer/sounds_drums.py`: 50 `drum` sounds, our own synthesis, registered with the instrument registry.
  - `kick.` punch, house, tech, hard, slap, afro, amapiano, reggaeton. Values: `tune` (Hz), `length` (s), `click`, `drive`.
  - `clap.` club (layered), house, tight, afro, big, snap. `snare.` house, tight, big, soft, dembow, rimshot, rim.
  - `hat.` closed, tight, soft, bright, open, groove. `ride.` bright, bell. `shaker.` soft, bright, tambourine.
  - `perc.` congas (low, high, slap), bongo, toms (low, mid, high), darbuka `doum` `tek` `ka`, riq (doum, tek, jingle), frame drum
    (doum, tek), woodblock, clave, cowbell. All but the kicks take `tune` (semitones) and `length` (factor).
- `src/djai/lean/producer/risers.py`: `make(kind, seconds, bpm, rate, key=None, seed=0, cents=0)` and `peak_at(kind, seconds)` for
  riser, snare_roll, downlifter, impact, crash, reverse (`silence` gives zeros).
- `tests/test_lean_producer_drums.py`.

## Changed after the first renders (1 January, from the builders' measurements)
- Claps: the loud burst is now on the written time and the other hands follow softer (before, it came 20 to 39 ms late).
  `yardstick.strikes` reads all claps at 1.5 to 1.7 ms.
- `hat.open` is 1.05 s long and ends 59 dB under its peak (before, cut at -36 dB).
- Shakers speak at once and fill a little later (`shaker.soft` struck at 12 ms, now under 3). `shaker.soft` and `bright`
  are role `hats`, `snare.rim` is role `snare`, as the styles balance them.
- Kicks were reported late through the role chain; on the yardstick they read 1.4 to 3.5 ms, dry and through the chain.

## For the lead and the renderer
- `hat.groove` is the way to get an open hat shut by a closed one: one track, `X` open, `x o g` closed. Every `hat.*` and `kick.*`
  sound cuts its own last hit; two tracks never cut each other.
- `cents` is an extra optional argument of `risers.make`: pass the score's `cents`, or the transitions stay at A440.
- `peak_at` is `seconds` for riser, snare_roll and reverse, 0 for downlifter, impact and crash. The score gives impact, crash and
  reverse only `at`, so the renderer chooses their length (2 bars would do).
- Velocity becomes gain as velocity^1.5 (`o` is about 8 dB under `X`, `g` about 16).
- One hit peaks at -3 dBFS. Ringing hits of one part add up: 2048 sixteenths of `ride.bright` reached +0.5 dBFS. The floats do not
  clip; the balance has to set the level.

## How it was measured (own tests, plus one-off sweeps in the session)
- Kick pitch: rising zero crossings in the second half. Over tune 30, 45, 60, 90 Hz, length 0.12, 0.2, 0.4, 1.5 s, click and drive
  0 and 1, all 8 kicks (512 cases): worst error 0.4 Hz. Length here means the second half of the hit, so for very short kicks that is
  only one to four periods.
- Peak -3.0 dBFS and last sample zero: every sound, also at both ends of `tune` and `length`.
- Aliasing: energy outside the harmonics of a driven sine (97, 997, 4987 Hz, drive 1) and of the band-limited square is below -60 dB.
  At a driven 8 kHz sine it is -55 dB; no sound here distorts a tone that high. Noise is not covered by this test: it cannot be told
  from its own folding. SciPy's default resampling filter gave only -40 dB at 5 kHz, so a longer one is used.
- Riser, roll, reverse: loudness rises on every beat (1 bar at 128 BPM, 8 bars at 124). Brightness (spectral centroid) rises from
  quarter to quarter of the length; beat by beat it may fall by up to 5 % where noise wobbles.
- Lengths: exact to the sample for 1 to 16 bars, 60 to 180 BPM.
- Time on this machine: a 2048-hit part under 1 s; a 16-bar riser or reverse at 60 BPM (64 s of audio) 3 to 5 s.

## Limits
- All synthetic. Whether any of it sounds like a club drum is unknown until it is heard; the level and pitch numbers say nothing
  about that. The darbuka, riq and frame drum are the weakest guess: no measured recording was used, and they are stand-ins for the
  recorded ones (`sounds_hits.py`).
- The research was read from **search summaries only**: this session's network refused the pages themselves. The decay times, bands
  and pitches in the tables are our own choice, not quoted values. The six cymbal frequencies were already in `lean/sounds.py`;
  a search confirmed only four of them.
- A crash and an impact die away within a long `seconds` and leave silence.

## Pages the summaries came from (none opened in full)
- Kicks: musicradar.com/how-to/make-analogue-style-kick, soundonsound.com/techniques/practical-bass-drum-synthesis,
  ableton.com/en/blog/drop-it-kick-electronic-music
- Claps and snares: noiseengineering.us (percussion synthesis part 3), beatkitchen.io/guides/electronic-music/02-drum-design,
  soundonsound.com/techniques/practical-snare-drum-synthesis, musicradar.com/news/reggaeton-tips-bad-bunny
- Metal, shakers, builds: soundonsound.com/techniques/practical-cymbal-synthesis,
  musicradar.com/tuition/tech/how-to-program-authentic-shaker-patterns-638625, musicradar.com/how-to/synth-sweep-fx

## Missing
- A hearing by the listening model or a person, and changes from it.
- Balance between the families is left to the renderer.
