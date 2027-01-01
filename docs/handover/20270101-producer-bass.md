# The producer's made basses (1 January 2027)

**State: implemented and measured. Nobody has heard any of it, and no real song was used.**

Files: `src/djai/lean/producer/sounds_bass.py` (the twelve sounds), `bass_dsp.py` (oscillator, drive, voices),
`tests/test_lean_producer_bass.py`.

## The sounds
All `notes`, role `bass`, our own synthesis: `bass.sub`, `house`, `pluck`, `rolling`, `slap`, `fm`, `reese`, `festival`, `acid`, `808`, `log`,
`wobble`. Ranges and parameters are in the manual (`sound_registry.manual()`). The numbers in each line of words are held to the audio by a test.

## What the producer and the renderer should know
- One voice. Where the sound has `glide` (sub, reese, festival, acid, 808, log, wobble), a note that **overlaps** the one before slides into it;
  notes that only touch are struck again. Elsewhere a new note cuts the one before. Notes that start together all play.
- Under a slide: 808, sub, reese, festival, wobble and acid are not struck again; the log drum is. Acid: velocity 0.9 or more on the first note of a
  slide is an accent.
- `wobble` takes `speed` in wobbles a second (bpm / 30 = eighth notes); it restarts with each struck note, so it sits on the grid when the notes do.
- Level: a held note at velocity 0.8 is -18 dB K-weighted RMS before the automatic balance; the loudest peak seen at velocity 1.0 was -0.5 dBFS.
- Mono below 200 Hz. Only reese and festival have stereo, and only above that.
- A note cut by the next one fades in 4 ms; a note that ends by itself settles over 40 ms (changed after the yardstick found its tail).

## How it is built
- Saws and squares: single cycles from an inverse FFT, harmonics only up to 18 kHz. The filter is the gain and phase of an analogue low-pass
  prototype applied harmonic by harmonic, 12 cutoff positions an octave, blended as the cutoff moves.
- Drive: tanh at four times the rate.
- Where a sine and a filtered wave are layered, the wave has no fundamental. The sine alone is the note, so the filter cannot cancel it (the
  first version did: 3 % of the slap bass's energy was left in the note at one pitch).
- A fundamental starts at phase 0 on every struck note. A slid note carries the phase on (a restart would click). Slap, 808 and log fall into
  the note, so their later phase depends on the pitch; it is the same every time for the same note.

## Measured (on test notes, on the build machine, 4 cores)
| What | How | Result | Cannot tell |
| --- | --- | --- | --- |
| Aliasing | the same note made at 176.4 kHz, brought down steeply, subtracted; residual below 16 kHz against the strongest line; 6 pitches over each range, usual and hardest settings | worst -76 dB (festival), others -87 dB or lower; need -60 | folding above 16 kHz; other settings in between |
| Tuning | strongest line within a semitone, every 3.5 semitones | worst 1.0 cent (reese), others under 0.7 | how a detuned sound's pitch is heard |
| Evenness | K-weighted (BS.1770) RMS of 0.3 s notes every 1.5 semitones | spread at most 0.7 dB; need 2 | real loudness of bass on a club system; **C-weighted the spread is up to 4.2 dB** (sub: low notes get more level) |
| Low end mono | side against mid below 120 Hz | under -35 dB on all | |
| Clicks | everything dull, energy above 9 kHz at starts, ends, cuts and glides | under -50 dB of the peak | clicks a bright setting would hide |
| Four minutes at 128 bpm, sixteenths | wall time, one sound | repeating figure under 1 s; no two notes alike 5 to 10 s; all one slid line up to 9 s; need 20 | a slower PC |

## Limits
- The filter has no memory: it follows its envelope but cannot ring on or self-oscillate. It is not a model of the 303's or any other filter.
- Inside one slid line the highest note sets the harmonic count, so far lower notes in it are a little duller.
- A short note tapped over a held one takes the pitch and keeps it; the voice does not fall back to the held note.
- The bass is mostly fundamental at usual settings (words give the share). On small speakers `drive` and `brightness` decide what is heard.
- The envelopes of 808 and log act before the drive, so a driven note falls more slowly than `decay` says (log: 1.1 s measured for 0.8).
- Every envelope time, filter range and drive amount is a starting point from public descriptions and judgement, not matched to any record.

## Missing
Listening; comparison with reference records; any tuning against the kick in a full mix; a formant "talking" wobble.

## Public pages read for the methods
Read as pages or as search excerpts; none of their code, presets or samples was used.
- Log drum (FM or triangle, fast pitch and amp envelopes, glide, saturation): https://musicproductionwiki.com/articles/how-to-recreate-the-amapiano-log-drum
- Acid (accent, slide, envelope times): https://www.firstpr.com.au/rwi/dfish/303-unique.html and the Devil Fish manual,
  https://notebook.zoeblade.com/Downloads/Documentation/RWI/Devil_Fish_owners_manual.pdf
- Reese: https://www.attackmagazine.com/technique/walkthroughs/reese-bass-redux/ , https://www.native-instruments.com/blogs/blog/reese-bass
- Rolling and tech house: https://theproducerschool.com/blogs/featured-blogs/building-a-rolling-bassline-like-chris-stussy-the-3-note-pattern-that-defines-modern-tech-house ,
  https://soundbridge.io/tech-house-bass-sound-design/
- 808: https://www.attackmagazine.com/technique/synth-secrets/808-style-booms/ , https://musicradar.com/how-to/make-analogue-style-kick
- FM: https://www.attackmagazine.com/technique/synth-secrets/garage-bass/ , https://www.edmprod.com/ableton-operator/
- Wobble: https://www.musicradar.com/how-to/lfo-wobble-bass , https://www.soundonsound.com/techniques/dubstep-secrets
- Slap house: https://theproducerschool.com/blogs/news/how-to-make-a-slap-house-bass-in-serum (no settings given there)
