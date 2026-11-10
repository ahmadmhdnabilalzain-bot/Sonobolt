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
  the rules are in `licence_safe_build.py`.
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
into others). 74 of the 87 false leaks are bass pairs; the other 13, of 228 scored pairs, are 5.7 %.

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

## Stage A: results on the test tracks, first read (superseded by stage B below)

10 tracks (6 with vocals), 28 windows, **first read** (`test_reads.txt` = 1), after the freeze commit f3a72023. This reading counted every band from 30 Hz up.
Each injected cell: detection at warn + 6 dB, then median bias +- sigma in dB (sigma = 1.4826 x MAD); n is the number
of windows where the clean reading of that pair was 10 dB under the injected level.

| Test (28 windows) | Clean false leaks (drums / others / all) | Vocal>drums | Melody>drums | Sub-bass>drums | Side vocal>drums | Vocal>melody |
|---|---|---|---|---|---|---|
| **As scored** (q70, 6 non-bass pairs) | **9.1 / 2.6 / 5.0 %** (6 of 120) | 100 %, -0.27 +- 0.54 (n 16) | 100 %, -1.00 +- 0.97 (n 22) | not scored | 100 %, +0.28 +- 0.26 (n 16) | 93 %, -0.32 +- 0.40 (n 15) |
| `q70`, all 12 pairs | 11.1 / 9.9 / 10.2 % (264 pairs) | same | same | 95 %, -2.15 +- 1.13 (n 19) | same | same |
| Loop-safe (analytic), all 12 pairs | 18.1 / 14.1 / 15.2 % | 100 %, +0.08 (n 15) | 100 %, -0.76 (n 16) | 100 %, -1.44 (n 16) | 100 %, +0.36 (n 15) | 100 %, -0.24 (n 14) |

Every injected bias lies inside the train tolerance. **The scored reading misses its own 5 % false-leak line on test:
6 of 120 clean non-bass readings (5.0 %, 9.1 % into drums) cross the warn line.** All 6 are melody in drums or drums
in melody, in four tracks (J.C.MAC, two Wainwright tracks, one Arteshtorm track); none occurred in the 90
non-bass readings of the AlbumDB, Van Klimen or Mirage windows with vocals. By tempo (scored, false leaks): 11 % under
100 BPM (3 windows), 1.9 % at 100 to 125 (11 windows), 6.3 % over 125 (14 windows). With 6 events the rate is
uncertain by several points either way.

**Delayed copies (16 windows with vocals).** The attack adds the -32 dB vocal leak plus 4, 6 or 9 copies at random
delays or at the former public pool's delays. Drop of the reading in dB, median / worst: scored reading
-0.01 / 0.39, -0.11 / 0.37, 0.18 / 1.37 (random 4, 6, 9) and 0.06 / 0.43, 0.02 / 1.20, 0.25 / 0.48 (pool 4, 6, 9);
loop-safe at most 0.85. No copy attack lowered a reading by more than 1.4 dB here. On MUSDB the worst drop was 6 to
10 dB; this set has fewer windows and a different mix of music, so it does not show that the weakness is gone.

### Against the MUSDB numbers (historical, different music; do not read as an improvement or a regression)

| | MUSDB18-HQ test (50 tracks, final read) | Licence-safe test (10 tracks, 28 windows) |
|---|---|---|
| False leaks on the scored non-bass pairs | 0 of 300 | 6 of 120 (5.0 %) |
| Vocal>drums / melody>drums detected | 100 % / 92 % | 100 % / 100 % |
| Vocal>melody detected | 98 % | 93 % |
| Sub-bass>drums, tonal-safe | 63 % (53 % in the first read) | 95 % |
| Bass pairs of clean stems read over the line (train) | tonal-safe 1.5 % | tonal-safe 18.9 % |
| Scored reading | `q95|300|32|sum|4` | `q70|300|32|sum|4` |

The licence-safe stems are harder for false leaks: these are DAW exports, many lossy, many from electronic
producers whose drums and melody share bus processing, reverb or sampled loops. They are also fewer and from fewer
artists, so every rate here has a wide interval. The pre-registered target (5 % or less) was not met on test either.

## Stage B: non-bass pairs read from 150 Hz up (second amendment, made after CI failed a clean 808 bench song)

**What failed.** On the first push, the clean 96 BPM bench song with an 808 read `melody_in_drums` at -37.4 dB on the
CI runner, over the -38 dB line (it read just under it on the laptop). The same bench songs read, in the `q70`
calibrated reading: melody in drums -44.4 dB (96 BPM), -39.3 dB (140 BPM), drums in melody -36.7 dB (140 BPM). The
bands say why: **all of it is below 150 Hz** (-43.9, -39.1 and -36.8 dB there) while everything above 150 Hz is under
-55 dB. Below 150 Hz the judge's bands are 3 to 5 FFT bins wide, so the chance level rests on very few cells, and tuned
kicks, 808s and low notes are coherent with one another by construction. The lower percentile (`q70` instead of
`q95`) subtracts less of that chance, so it let the low band through. It is the same weakness that keeps bass pairs
unscored; it was never fixed for the low band of the other pairs. The same cause is the likely source of the false
leaks on the licence-safe test tracks (all melody in drums or drums in melody, in electronic or hip-hop tracks).

**The change.** Pairs that do not involve a bass stem are now read from 150 Hz up (`stemcheck_full.LOW_HZ`); their
level below 150 Hz is still reported in `by_band_db`. Bass pairs keep the whole range. The chosen parameters were
**not** re-selected (a second full grid is 3.5 hours): `q70|300|32|sum|4` and the analytic loop-safe point were
re-measured on the same train windows with the new reading, then the test tracks were read again.
**This is the second read of the test tracks, counted** (`test_reads.txt` = 2). Both stages are in this page.

| Train, 56 windows, 150 Hz up | Clean false leaks, 6 non-bass pairs (drums / others / all) | Vocal>drums | Melody>drums | Side vocal>drums | Vocal>melody |
|---|---|---|---|---|---|
| Stage A (all bands) | 4 of 85, 1 of 143: 2.2 % | 96 %, -0.33 | 98 %, -1.27 | 96 %, +0.15 | 96 %, -0.42 |
| **Stage B (scored)** | **0 of 85, 1 of 143: 0.4 %** | 96 %, -0.19 (n 28) | 100 %, -1.87 (n 53) | 96 %, +0.17 (n 28) | 96 %, -0.46 (n 27) |

Bass pairs and sub-bass are unchanged by stage B (still the whole range): bass-pair false findings 18.9 % tonal-safe,
27.4 % loop-safe, so they stay unscored; sub-bass detected 91 % (n 32) and 100 % (n 20), reported only. New test
tolerances (train median +- 2 sigma, dB): vocals>drums [-0.98, 0.60], melody>drums [-4.15, 0.41], side [-0.44, 0.78],
vocals>melody [-2.54, 1.62], sub-bass [-4.46, 1.59].

| Test (28 windows), second read | Clean false leaks (drums / others / all) | Vocal>drums | Melody>drums | Sub-bass>drums | Side vocal>drums | Vocal>melody |
|---|---|---|---|---|---|---|
| **As scored** (q70 from 150 Hz, 6 non-bass pairs) | **6.8 / 1.3 / 3.3 %** (4 of 120) | 100 %, -0.27 +- 0.54 (n 16) | 100 %, -1.89 +- 1.39 (n 25) | not scored | 100 %, +0.25 +- 0.30 (n 16) | 93 %, -0.31 +- 0.43 (n 15) |
| `q70`, all 12 pairs | 9.7 / 9.4 / 9.5 % (264 pairs) | same | same | 95 %, -2.15 (n 19) | same | same |
| Loop-safe (analytic), all 12 pairs | 12.5 / 13.5 / 13.3 % | 100 %, +0.05 (n 15) | 100 %, -1.56 (n 20) | 100 %, -1.44 (n 16) | 100 %, +0.33 (n 15) | 100 %, -0.25 (n 14) |

**Against the objective.** Scored false leaks overall 3.3 % (limit 5 %) but 6.8 % into drums (limit 5 % per class):
4 of 120 readings, all melody in drums (3) or drums in melody (1), in three tracks (J.C.MAC, Wainwright "Under The
Over", Arteshtorm "Mirage or quantum"). Those are instrumental electronic or hip-hop exports whose "melody" role is
everything not labelled drums, bass or vocals, so some of those readings may be real percussion inside a melody-named
stem; nobody listened. Every injected bias lies inside its train tolerance. Melody>drums is now read 1.9 dB under
the injected level (median), close to the 2 dB limit. By tempo (scored): 5.6 % under 100 BPM (3 windows), 1.9 % at
100 to 125 (11), 4.2 % over 125 (14).

**Delayed copies (16 windows with vocals).** Drop of the scored reading in dB, median / worst: random 4, 6, 9 copies
-0.01 / 0.38, -0.11 / 0.35, 0.18 / 1.36; former-pool 4, 6, 9 copies 0.06 / 0.37, 0.03 / 1.19, 0.25 / 0.48; loop-safe at
most 0.86. On the bench, with a fixed seed, hiding a leak takes copies at about 12 of the 32 drawn delays (3 dB) and 16
(12 dB).

**A cost of the change.** A projection de-bleed run from 150 Hz (METHOD-REVERSE 5.3) now covers exactly the band the
judge reads, so on the bench it hides more of a leak: the reading sits 3.5 dB under truth (it was inside the 3.1 dB
MUSDB spread when the judge read from 30 Hz). The test for that case now states its bound, 4 dB under truth, instead
of the train tolerance. Truth mode remains the check.

**Validation table rebuilt on the 150 Hz reading (10 November 2026).** `tools/qa/stembench/validate_judge.py` was
re-run on the head of this PR (4 synthetic bench songs of 30 s, 9 separations each, 14 minutes on 4 cores; it needs no
outside audio) and `stemcheck_validation.json` replaced. Spearman rho against truth, old (all bands) to new (150 Hz
up), 3-stem layout: vocals>drums 0.968 to 0.965, melody>drums 0.997 to 0.853, drums>vocals 0.995 to 0.876,
melody>vocals 0.984 to 0.958, drums>melody 0.936 to 0.875, vocals>melody 0.983 to 0.967; 4-stem layout (bass added)
lowest values: melody>drums 0.836, bass>melody 0.889, bass>drums 0.885. **All 18 pairs stay at or above the 0.6 line,
so the set of counted pairs is unchanged**, but rho fell on every drums and melody pair. The data is synthetic only
(code-made kit, formant voice, 808-style bass); it does not show that these pairs track truth on real recordings.
The second full grid was **not** run (3.5 hours): the chosen parameters come from the all-bands grid, re-measured
only on the train windows.

**Status of the objective, stated plainly.** The per-class false-leak limit is **not passed**: into drums 6.8 % on
test (4 of 120 non-bass readings) against the 5 % limit; overall 3.3 % is under its limit. The scored reading is
therefore not accepted as meeting the pre-registered target. Bass pairs are unscored and unvalidated.

### Against the MUSDB numbers (historical, different music; do not read as an improvement or a regression)

| | MUSDB18-HQ test (50 tracks, final read) | Licence-safe test, stage B (10 tracks, 28 windows) |
|---|---|---|
| False leaks on the scored non-bass pairs | 0 of 300 | 4 of 120 (3.3 %) |
| Vocal>drums / melody>drums detected | 100 % / 92 % | 100 % / 100 % |
| Vocal>melody detected | 98 % | 93 % |
| Sub-bass>drums, tonal-safe (not scored) | 63 % (53 % in the first read) | 95 % |
| Bass pairs of clean stems read over the line (train) | tonal-safe 1.5 % | tonal-safe 18.9 % |
| Scored reading | `q95|300|32|sum|4`, 30 Hz up | `q70|300|32|sum|4`, 150 Hz up |

The licence-safe stems are harder for false leaks: DAW exports, many lossy, many from electronic producers whose drums
and melody share bus processing, reverb or sampled loops. They are also fewer and from fewer artists, so every rate
here has a wide interval (4 events). The pre-registered per-class target was not met on test; the overall one was.

## Stage C: a second grid on the 150 Hz reading (planned 10 November 2026, not run)

**Why.** Stage B re-measured the stage A pick (`q70|300|32|sum|4`) under the 150 Hz reading instead of selecting
again, and its drums class misses the 5 % line on test (6.8 %, 4 of 120). A grid run on the current code can pick a
different chance level for the new reading; a higher percentile subtracts more chance and should lower the drums false
leaks, at some cost in detection and bias. That is a hypothesis; nothing has been measured.

**Plan, fixed before any stage C number exists.**

- Points: the 68 grid points with `shift_max` 300 (`calibrate_judge.grid300`), which are exactly the points the
  amended rule lets compete, plus the analytic loop-safe points. The rest of the grid cannot be chosen, so it is not run.
- Selection, bass rule and tolerances: unchanged (the amended rule above, on the six non-bass pairs; the bass rule;
  train median +- 2 sigma).
- Test tracks: read once more, counted. Reads 1 and 2 were stages A and B, so this is **read 3**; the run directory
  starts at 2 (`grid2.sh` writes it). With three reads of the same 10 tracks the test split is no longer clean
  held-out data for this judge, and the results page will say so; a fresh check needs tracks never read (none qualify
  today, LICENCE-SAFE-SET.md).
- If the pick differs from `stemcheck_full.CHANCE`, the constant changes in a reviewed commit, as for stage A.
- Command: `bash tools/qa/stembench/grid2.sh ROOT OUT_DIR` (train300, select, bass_rule, test, finalize). Cost is
  estimated, not measured: about a third of the full grid's 70 core-hours (at most 48 distinct delays per pair instead of up to 144), so
  about 1.2 h on 20 cores or about 6 h on 4.

**Status: not run.** The licence-safe audio is on the owner's PC only. The cloud session's network refuses
archive.org, zenodo.org and freesound.org (and Freesound's CDN answers 403), so the set cannot be fetched there.
`tools/qa/stembench/licence_safe_fetch.py` now fetches every track from its public host and checks each file
against the index's sha256 (tested on fake hosts only; it has not yet run against the real hosts), and
`licence_safe_fetch.py clips` writes just the windows the tools read (about 1 GB as 24-bit FLAC) for a small disk.
Ways to run stage C, in order of cost: on the owner's PC (`grid2.sh` on the existing folder, about 1.2 h); in a cloud
session after the windows are put in a private draft release (by the local session, or by a networked job); on a
RunPod pod (CPU-bound, so a poor use of GPU money; a 4-vCPU pod would need more than one pod life).

## What an 8 means now

`score_full` >= 8 with no blocking finding means no validated vocal, melody or drums pair reads over its warn line by
the `q70` reading above 150 Hz. About 1 clean pair in 30 on this set reads over the line anyway (more in instrumental
electronic tracks, and into drums), so a withheld 8 can be a false alarm; truth mode or listening decides. Leaks that
sit only below 150 Hz are reported (`by_band_db`) and not scored in non-bass pairs, and bass pairs are not scored at all
(about a fifth of clean bass pairs read over the line), so an 808 leak is not in `score_full`. Nobody has listened.
