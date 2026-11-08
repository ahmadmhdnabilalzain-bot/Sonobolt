# Stem judge chance level: calibration plan (pre-registered)

Written and committed **before** any MUSDB18-HQ number was computed with the full-range judge
(`src/djai/lean/ears/stemcheck_full.py`, PR #220). The results section is added below this plan only after the
parameters are frozen on the train split, and the test split is read only after that freeze commit.

## Why

The leak reading subtracts a chance level (the stem projected on a time-shifted reference). Review of 995748ad
showed the chance level was picked on a few synthetic bench songs and failed on unseen ones (false leaks on clean
stems; a looped 808 read 3 to 5 dB low; copies at published delays hid leaks). Every free parameter is now chosen
on real stems with a stated objective.

## Data

- MUSDB18-HQ (`datasets/musdb18hq/musdb18hq.zip`, research use only, no audio leaves the PC or enters Git).
- **Train** split (100 tracks): every choice below. **Test** split (50 tracks): report only, after the freeze.
- One 30 s window per track at 44.1 kHz stereo: the start on a 5 s grid that maximises the quietest of the four
  stems' RMS, so all four sources play. Layout: drums, bass, vocals, melody (= other).
- Tempo per clip from `librosa.beat.beat_track` on the mixture, for reporting by tempo only.

## Measures (all on true stems; nothing here uses a separator)

- **Clean false leak**: each of the 12 ordered pairs on the true stems. A false leak is a reading at or above the
  warn line (into drums -38 dB, into anything else -30 dB: the old judge's lines, not tuned here). Pairs whose
  source is below -40 dB re the mix are skipped as silent. Rate per class (into drums, into others) and overall.
  MUSDB stems come from real sessions and can hold real mic bleed, so this rate is an upper bound on false leaks.
- **Injected leaks** at warn + 6 dB (into drums -32 dB, into others -24 dB), each moving part of the source into the
  destination so the stems still sum to the mix: (a) vocals into drums; (b) melody into drums; (c) bass below 60 Hz
  into drums (sub-bass; clips whose bass has under 1 % of its power below 60 Hz are skipped); (d) vocals into
  drums in the side channel only (anti-phase in L and R); (e) vocals into melody. Counted only where the clean
  reading of that pair is at least 10 dB under the injected level. **Detection**: reading at or above the warn
  line. **Bias**: reading minus injected level, in dB.
- **Copies attack** (test split only): the -32 dB vocals-into-drums leak plus 7, 9, 12 and 16 copies of it at
  random delays inside the shift range; the drop of the reading against the leak alone.

## Constraints (the objective)

1. Clean false-leak rate <= 5 % overall and <= 5 % in each class.
2. Detection >= 95 % for each injection type.
3. |median bias| <= 2 dB for each injection type.

**Selection rule**: among grid points meeting 1 to 3 on train, the one with the smallest worst-case |median bias|;
ties within 0.1 dB go to the lower false-leak rate, then to fewer shifts. If no point meets all three, that is
said plainly, and two readings are kept: *loop-safe* (smallest worst-case |median bias| with detection >= 95 %) and
*tonal-safe* (smallest false-leak rate with detection >= 95 %), with the trade-off in the judge's LIMITS. Truth
mode stays the authority wherever truth exists.

## Grid (every free parameter of the chance level)

- Chance level: the q-th percentile of the shifted readings, q in {50, 60, 70, 75, 80, 90, 95}; the analytic
  level for independent cells (sum |A|^2 |R|^2 / sum |R|^2); and the larger of the analytic level and q = 50.
- Shift range: 5 to {60, 150, 300} frames (0.1 to 1.4, 3.5, 7 s), from a fixed pool of 64 log-spaced delays.
- Shift count: {16, 32}, drawn per call with a seed derived from a hash of the stem and reference audio, so the
  delays are reproducible per song but not predictable from the code.
- Aggregation: sum over groups then clip at zero, or clip each group at zero then sum.
- Minimum group: {2 s, 4 s}, with at least 4096 cells per second of minimum group (8192 or 16384).

Not tuned: warn lines and severities (the old judge's), band edges, STFT size. Test tolerances come from the train
spread: an injected leak passes where its bias lies within the train median +- 2 sigma (sigma = 1.4826 x MAD).

Script: `tools/qa/stembench/calibrate_judge.py`.
