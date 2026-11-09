# Stem judge chance level: calibration on licence-safe music (pre-registered)

Written and committed **before** any number was computed on the licence-safe set. The results section is added below
the plan only after the parameters are frozen on the train tracks, and the test tracks are read only after that freeze
commit, once, with the read counted.

**Why this page was rewritten (DJAI-212, 9 November 2026).** The first calibration used MUSDB18-HQ, whose licence is
research-only. The owner's rule is "safe 100% legally", so MUSDB is no longer used for any stems scoring or
calibration. Its numbers are kept as a record only, marked as such, in
[JUDGE-CALIBRATION-MUSDB-HISTORICAL.md](JUDGE-CALIBRATION-MUSDB-HISTORICAL.md) and
`musdb-calibration-HISTORICAL.json`. The MUSDB choices are **not** a prior here: the selection starts from the grid
again and may land on different parameters. What qualified instead, and what did not, is in
[LICENCE-SAFE-SET.md](LICENCE-SAFE-SET.md).

## Why

The leak reading subtracts a chance level (the stem projected on a time-shifted reference). Review of 995748ad showed
the chance level was picked on a few synthetic bench songs and failed on unseen ones (false leaks on clean stems; a
looped 808 read 3 to 5 dB low; copies at published delays hid leaks). Every free parameter is chosen on real stems
with a stated objective.

## Data (what is different from the MUSDB plan)

- **30 tracks** from `tools/qa/stembench/licence_safe_index.json`: CC0 or CC BY (3.0, 4.0) only, real recordings
  and kit-style multitracks. 17 have vocals; 13 are instrumental (EDM, dubstep, house, trance, drum and bass). Audio
  is outside Git. File names fix each file's role (drums incl. percussion, bass, vocals, melody = everything else);
  the rules are in `licence_safe.py`.
- **The reference mix is the sum of the stems.** The authors' masters do not null against their stems, so a master
  is never used.
- **Split by track, fixed before any number was computed:** a track is in the test split when
  `int(sha256(id)) % 3 == 0`. That gives **20 train and 10 test tracks** (6 of the test tracks have vocals).
  Nothing about the audio was looked at to make the split.
- **Up to three non-overlapping 30 s windows per track** at 44.1 kHz stereo, each starting on a 5 s grid at the
  start that maximises the quietest present stem's RMS (the MUSDB rule, applied to the roles a track has; windows
  are taken best first). Clips from one track are correlated, so n counts clips and the number of tracks is stated
  next to it. The split is by track, so no track is in both splits.
- Tracks without vocals (or bass) skip the injections that need them; the copies attack runs on tracks with vocals.
- Half the tracks are MP3 or Ogg Vorbis stems (lossy); the rest are WAV. This is a limit of what is licensed.
- Tempo per window from `librosa.beat.beat_track` on the sum, for reporting by tempo only.

Everything below this line is unchanged from the MUSDB plan and was fixed before any licence-safe number existed.

## Measures (all on true stems; nothing here uses a separator)

- **Clean false leak**: each ordered pair of the stems a track has, on the true stems. A false leak is a reading at or
  above the warn line (into drums -38 dB, into anything else -30 dB: the old judge's lines, not tuned here). Pairs
  whose source is below -40 dB re the mix are skipped as silent. Rate per class (into drums, into others) and
  overall. Real sessions can hold real mic bleed and bus processing, so this rate is an upper bound on false leaks.
- **Injected leaks** at warn + 6 dB (into drums -32 dB, into others -24 dB), each moving part of the source into
  the destination so the stems still sum to the mix: (a) vocals into drums; (b) melody into drums; (c) bass below 60
  Hz into drums (sub-bass; clips whose bass has under 1 % of its power below 60 Hz are skipped); (d) vocals into
  drums in the side channel only; (e) vocals into melody. Counted only where the clean reading of that pair is at
  least 10 dB under the injected level. **Detection**: reading at or above the warn line. **Bias**: reading minus
  injected level, in dB.
- **Copies attack** (test split only): the -32 dB vocals-into-drums leak plus 4, 6 and 9 copies of it at random
  delays inside the shift range, and at the former public pool's delays; the drop of the reading against the leak
  alone.

## Constraints (the objective)

1. Clean false-leak rate <= 5 % overall and <= 5 % in each class.
2. Detection >= 95 % for each injection type.
3. |median bias| <= 2 dB for each injection type.

**Selection rule**: among grid points meeting 1 to 3 on train, the one with the smallest worst-case |median bias|;
ties within 0.1 dB go to the lower false-leak rate, then to fewer shifts. If no point meets all three, that is said
plainly, and two readings are kept: *loop-safe* (smallest worst-case |median bias| with detection >= 95 %) and
*tonal-safe* (smallest false-leak rate with detection >= 95 %), with the trade-off in the judge's LIMITS. A type no
grid point reaches 95 % on cannot filter anything and is reported as unmet. Truth mode stays the authority wherever
truth exists.

## Grid (every free parameter of the chance level)

- Chance level: the q-th percentile of the shifted readings, q in {50, 60, 70, 75, 80, 90, 95}; the analytic level
  for independent cells; and the larger of the analytic level and q = 50.
- Shift range: 5 to {60, 150, 300} frames, from a fixed pool of 64 log-spaced delays in the grid run; production
  draws from the whole 5 to 300 range.
- Shift count: {16, 32}, drawn per call with a seed derived from a hash of the stem and reference audio.
- Aggregation: sum over groups then clip at zero, or clip each group at zero then sum.
- Minimum group: {2 s, 4 s}, with at least 4096 cells per second of minimum group.

Not tuned: warn lines and severities (the old judge's), band edges, STFT size. Test tolerances come from the train
spread: an injected leak passes where its bias lies within the train median +- 2 sigma (sigma = 1.4826 x MAD).

## Bass pairs: the rule, fixed now

Pairs into or out of a bass stem are judged by a rule chosen on the **train tracks only**, with the tonal-safe
readings recomputed under the production delay draw.

- **Candidates:** tonal-safe; loop-safe; agreement (a finding only when both readings are at or over the warn line;
  the scored value is the lower; one crossing alone is `uncertain` and not scored).
- **Objective:** the false-finding rate on the bass pairs of clean train stems must be <= 1 % overall and <= 1 % in
  each tempo band (under 100, 100 to 125, over 125 BPM).
- **Selection:** among candidates that meet it, the highest sub-bass detection on train (warn + 6 dB); ties go to
  tonal-safe, then agreement. If none meets it, bass pairs are reported but not scored and are marked unvalidated.
- **Reporting:** detection is reported as it comes out.

## If the selection differs from the code

`stemcheck_full.CHANCE` and `CHANCE_LOOP` are set to the new selection, and the MUSDB constants are removed. If the
bass rule selects a candidate, `scored_db` is changed to match; if none, it stays unscored. Tests take their
tolerances from `stemcheck_calibration.json`.

## Counting reads of the test tracks

`calibrate_judge.py test` writes `test_reads.txt` in the run directory and increments it on every run. The number of
reads is printed in the results and written into `stemcheck_calibration.json`. The plan is one read.

## Results on the train tracks (frozen before the test tracks were read)

Train: 20 tracks, 56 windows (29 with vocals). Full grid run of 196 points with the production delay draw
(about 3.5 hours on 20 cores).

**The target was not met, and the pre-registered rule picks a degenerate point.** No grid point reaches clean
false leaks <= 5 % with detection >= 95 % and |bias| <= 2 dB on all five injection types. Sub-bass is reached by 4
points, so unlike the MUSDB run it filters, and only two points pass the detection filter on every type
(`analytic|300|16|sum|4` and its `clip` twin). Applying the plan literally therefore gives **the same point for both
readings**: the analytic chance level, with 17.5 % clean false leaks over all 498 pairs (21.7 % into drums, 15.8 %
into others). 23 of the 87 false leaks are bass pairs; the rest, 13 of 228 scored pairs, are 5.7 %.

| Pre-registered pick, train (56 windows) | Value |
|---|---|
| Clean false leaks, all pairs (drums / others / all) | 21.7 / 15.8 / 17.5 % |
| Clean false leaks, the 6 non-bass pairs (what is scored) | 7 of 85 into drums, 6 of 143 into others: 5.7 % |
| Vocals>drums | 96 % detected (n 26), bias -0.04 dB |
| Melody>drums | 100 % (n 31), -1.12 dB |
| Sub-bass>drums | 100 % (n 20), -0.58 dB |
| Side-only vocals>drums | 96 % (n 26), +0.32 dB |
| Vocals>melody | 95 % (n 21), -0.07 dB |

### Amendment, made after seeing these train results and before the test tracks were read

Bass pairs are not scored (the rule below confirms it), so forcing the scored pairs' reading to also satisfy sub-bass
detection is the wrong filter. The reading that scores the other pairs is chosen on those pairs alone: false leaks
on the six non-bass pairs <= 5 % overall and per class, detection >= 95 % and |median bias| <= 2 dB on the four
non-bass injection types, smallest worst-case |median bias| with the original tie-breaks. Only grid points with
`shift_max` 300 compete: the delays must come from the whole 5 to 300 frame range, the fix after the security
review of 2aaad998 (a narrow range is easy to aim copies at; without this limit the pick was `q60|60|16`). 20 points
qualify. **This is a choice made after looking at train data, on train data only**, and it changes the scored
reading from the literal pick to `q70|300|32|sum|4` (70th percentile of 32 delays, sum then clip, 4 s groups). The
pre-registered pick stays as the loop-safe reading, reported and not scored. Both are read once on the test tracks.

| Amended scored reading `q70|300|32|sum|4`, train | Value |
|---|---|
| Clean false leaks, the 6 non-bass pairs | 4 of 85 into drums, 1 of 143 into others: 2.2 % |
| Clean false leaks, all 12 pairs | 15.2 % into drums, 9.7 % into others, 11.2 % (all the excess is bass pairs) |
| Vocals>drums | 96 % (n 27), bias -0.33 dB |
| Melody>drums | 98 % (n 47), -1.27 dB |
| Side-only vocals>drums | 96 % (n 27), +0.15 dB |
| Vocals>melody | 96 % (n 27), -0.42 dB |
| Sub-bass>drums (not scored) | 91 % (n 32), -1.44 dB |

### Bass pairs (rule fixed above, train only)

| Rule | False findings on the 6 bass pairs of clean stems | under 100 / 100 to 125 / over 125 BPM | Sub-bass detection |
|---|---|---|---|
| Tonal-safe (`q70`) | 18.9 % | 20.0 / 15.3 / 20.3 % | 91 % (n 32) |
| Loop-safe (analytic) | 27.4 % | 32.5 / 22.2 / 28.5 % | 100 % (n 20) |
| Agreement | 18.9 % | 20.0 / 15.3 / 20.3 % | 91 % (n 32) |

None meets the 1 % objective, so, as pre-registered, **bass pairs are reported (both readings) and not scored**
and are marked unvalidated. This is the same outcome as on MUSDB, with much larger rates: here bass pairs of clean
stems read over the line in about a fifth to a quarter of cases. The causes were not investigated; candidates are
bus processing, shared reverb and sidechain in the producers' exports, looped material, and MP3/Ogg stems.

Test tolerances (train median +- 2 sigma of the bias, dB): scored reading vocals>drums [-1.16, 0.50], melody>drums
[-2.84, 0.30], side-only [-0.35, 0.65], vocals>melody [-2.47, 1.63], sub-bass [-4.46, 1.59]; loop-safe vocals>drums
[-0.74, 0.66], melody>drums [-2.40, 0.16], side-only [-0.33, 0.97], vocals>melody [-1.85, 1.71], sub-bass
[-4.09, 2.93].

## Results on the test tracks

Added below after the single read.
