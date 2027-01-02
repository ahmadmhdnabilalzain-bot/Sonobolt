# One drop on store song 66 at the human remix's loudness (1 January 2027, DJAI-702)

**Measured. Nobody has heard it.** 16 bars at 128 BPM, G minor, built to answer one fault: the drum bus stood 22 dB peak over
average and the mix stopped at -11 LUFS. Score: `PRODUCER-AFRO-DROP66-20270101.score.json`. Audio stays on the build machine.

## Recipe
| Part | What |
|---|---|
| Drums | `kit.afro_kick` (tuned to 58 Hz, 0.34 s), `_clap` -5, `_hat` -3, `_openhat` -3, `_shaker` -7, `_perc` -4 |
| Drum bus | glue, saturation 5 dB at 60 %, soft clip 7 dB under the bus's loud level (knee 3) |
| Bass and stabs | `bass.house` on the roots an octave up (-3 dB, duck 9 dB), `stab.deep` (-6 dB); bus: glue, clip -9 |
| Tune | the singer's own 2-bar hook (song bars 91-92) looped 8 times; from bar 9 the song's instrumental riff (bars 43-44) |
| Voice | its usual chain, then a bus with clip -5 |
| Master | asks -8 LUFS |

## Measured
| | This drop | Human remix of the same song (drop) |
|---|---|---|
| Loudness, LUFS integrated | -8.1 | -8.0 |
| Mix, peak over average | 9.4 dB | 9.1 dB |
| Drums alone through their bus and the master | 10.5 dB | 12.5 dB |
| True peak | -1.0 dBTP | |
| Limiter at most | 7.7 dB (of 8) | |

- Third octaves of the mix against the remix's drop: within 5 dB from 50 Hz up except 50 Hz -6, 159 Hz +5, 504 Hz +6,
  635 Hz +7. The sub under 50 Hz is about 10 dB leaner than four human remixes (check `tone`).
- The voice stands 6 dB under the sum of the tracks; its bus clip adds distortion 20 dB under the voice (9 dB of clip gave
  12 dB, which is why it was backed off).
- The loudness hardly moves inside the 16 bars (0.3 LU): it is one drop, with no build or break.

## Checks
`singer` says fault: it only finds singing that runs straight for 4 bars or more, so a looped 2-bar hook is not seen
(`voice_present` passes). `mix_ends` says fault: 16 bars have no intro or outro. Others unsure: one section only.

Limits: the reference is a splitter's reading of one record; loudness and crest say nothing about taste.
