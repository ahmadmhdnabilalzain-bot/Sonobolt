> **HISTORICAL RECORD, NOT IN USE (9 November 2026, DJAI-212).** Everything below was measured on MUSDB18-HQ, whose
> licence is research-only. MUSDB is no longer used for any stems scoring or calibration; the judge is calibrated on
> licence-safe music in [JUDGE-CALIBRATION.md](JUDGE-CALIBRATION.md). The numbers stay here as a record of what was
> measured then and how the method developed. The raw numbers are in `musdb-calibration-HISTORICAL.json`. Do not
> copy a constant from this page into code.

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

## Results (added after the freeze, commit a54e7cce)

**The target was not met.** No grid point detects 95 % of sub-bass leaks (best: 92 %, analytic chance level),
and every point whose clean false-leak rate is 5 % or less reads sub-bass leaks at least 3 dB low and detects at
most 71 % of them. On the other four injection types, 188 of 196 points meet both detection and bias.

**Deviation, disclosed.** The plan did not say what to do when no point reaches 95 % detection for a type. Sub-bass
was dropped from the detection filter, because no point reaches it. The filter was applied to the other four
types, and sub-bass is reported as unmet. This changed neither chosen point.

So the rule keeps two readings (`stemcheck_full.CHANCE`, `CHANCE_LOOP`; numbers in `stemcheck_calibration.json`):

| Reading | Chance level | Role |
|---|---|---|
| Tonal-safe | 95th percentile of 32 delays (0.1 to 7 s) drawn per call from an audio hash; sum then clip; 4 s groups | findings and `score_full` |
| Loop-safe | analytic (sum \|A\|^2 \|R\|^2 / sum \|R\|^2); 4 s groups | reported as `loop_safe_db`, never scored |

| Split | Reading | Clean false leaks (drums / others / all) | Vocal>drums | Melody>drums | Sub-bass>drums | Side vocal>drums | Vocal>melody |
|---|---|---|---|---|---|---|---|
| Train (100) | tonal-safe | 1.7 / 0.2 / 0.6 % | 97 %, -1.1 ± 1.0 | 97 %, -1.9 ± 1.4 | 38 %, -8.5 ± 8.4 | 100 %, -0.2 ± 0.2 | 95 %, -1.4 ± 1.1 |
| Train (100) | loop-safe | 15.3 / 4.9 / 7.5 % | 99 %, 0.0 ± 0.6 | 100 %, -0.6 ± 1.2 | 89 %, -2.1 ± 2.0 | 100 %, +0.2 ± 0.3 | 99 %, -0.5 ± 0.6 |
| **Test (50)** | tonal-safe | **0.0 / 0.4 / 0.3 %** | 100 %, -0.8 ± 0.7 | 92 %, -2.3 ± 1.3 | 53 %, -5.5 ± 5.1 | 100 %, -0.2 ± 0.2 | 98 %, -1.2 ± 0.9 |
| **Test (50)** | loop-safe | 11.3 / 6.0 / 7.3 % | 100 %, -0.2 ± 0.6 | 100 %, -1.0 ± 1.2 | 100 % (n 15), -1.8 ± 0.6 | 100 %, +0.1 ± 0.2 | 97 %, -0.6 ± 0.6 |

Each injected cell gives the detection rate at warn + 6 dB, then the median bias ± sigma in dB (sigma = 1.4826 x
MAD). The n per cell varies, because a clip counts only where the clean reading of that pair is 10 dB under the
injected level. The loop-safe reading's own clean readings exclude many sub-bass clips that way (n 15 on test).

**By tempo (test, tonal-safe).** False leaks were 0 % under 100 BPM (10 clips), 0.6 % at 100 to 125 BPM (26
clips) and 0 % above 125 BPM (14 clips). Melody>drums detection was 70 % under 100 BPM. Sub-bass median bias was
-3.6, -5.5 and -13.9 dB in the same three bands.

**Delayed copies (test).** The attack adds the -32 dB vocal leak plus copies at k random delays inside 7 s. The
table gives the drop of the reading in dB:

| Copies | 7 | 9 | 12 | 16 |
|---|---|---|---|---|
| Tonal-safe: median, worst | 0.4, 8.1 | 0.5, 53.8 | 1.6, 58.0 | 2.3, 57.6 |
| Loop-safe: median, worst | 0.0, 0.9 | 0.0, 2.3 | 0.0, 1.7 | 0.1, 1.5 |

The per-audio delays stop copies from being aimed at the delays the judge uses. But on some clips, many copies
still raise the 95th percentile enough to read the leak at the floor. The analytic level uses no delays, so it
resists copies.

**What this means.**
- Use the tonal-safe reading to rank and flag. It does not see sub-bass leaks reliably.
- Read sub-bass from `loop_safe_db`, and never trust a clean `score_full` on an 808-heavy genre without truth mode.
- MUSDB stems carry real mic bleed, so every false-leak rate here is an upper bound.

## Post-freeze changes after review of 2aaad998 (nothing retuned)

> **Superseded for bass pairs.** This section is the record of an intermediate step. The addendum below replaced
> change 2: bass pairs are now reported with both readings but **not scored** (`bass_scored: false`), and truth
> mode decides bass leaks. The current meaning of an 8 is in the addendum's results.

1. **Security fix: chance delays.** The judge drew its 32 delays from a public pool of 57, so copies of a source
   placed at pool delays usually hit them (bench: 4 copies read 12 dB clean, 6 copies 60 dB clean). The delays are
   now drawn from the whole 5 to 300 frame range (296 delays), still seeded by the audio. The grid point is
   unchanged.
2. **Scoring: bass pairs use loop-safe** (superseded: bass pairs are not scored, see the addendum). Every pair into or out of a bass stem is now scored on the loop-safe
   reading. Vocal, melody and drums pairs stay on tonal-safe. The tonal-safe reading detected sub-bass leaks
   about half the time, and only a third of the time above 125 BPM.

The test split was read once more with both changes:

| Test (50) | Clean false leaks (drums / others / all) | Vocal>drums | Melody>drums | Sub-bass>drums | Side vocal | Vocal>melody |
|---|---|---|---|---|---|---|
| Tonal-safe, new delays | 1.3 / 1.3 / 1.3 % | 100 %, -0.9 | 92 %, -2.0 | 63 %, -4.8 | 100 %, -0.2 | 98 %, -1.3 |
| Loop-safe (no delays; unchanged) | 11.3 / 6.0 / 7.3 % | 100 %, -0.2 | 100 %, -1.0 | 100 % (n 15), -1.8 | 100 %, +0.1 | 97 %, -0.6 |
| **Hybrid, as scored** | **8.7 / 4.9 / 5.8 %** | 100 %, -0.9 | 92 %, -2.0 | 100 % (n 15), -1.8 | 100 %, -0.2 | 98 %, -1.3 |

The scored hybrid is over the 5 % false-leak line: 5.8 % overall and 8.7 % into drums. All of the excess comes
from bass pairs read loop-safe. These are upper bounds, because MUSDB stems carry real bleed. Tonal-safe sub-bass
detection by tempo band (under 100, 100 to 125, over 125 BPM) was 88 %, 70 % and 33 %.

**Copies attack, drop of the reading in dB (median / worst over 50 clips):**

| Copies | random 4 | random 6 | random 9 | former pool 4 | former pool 6 | former pool 9 |
|---|---|---|---|---|---|---|
| Tonal-safe | 0.3 / 7.6 | 0.5 / 6.4 | 0.7 / 6.1 | 0.3 / 9.6 | 0.3 / 7.2 | 1.1 / 58.0 |
| Loop-safe | 0.0 / 0.6 | 0.0 / 0.5 | 0.0 / 1.0 | 0.0 / 1.6 | 0.0 / 1.9 | 0.0 / 0.6 |

Drawing from the whole range removed most of the aimed advantage: the median and worst drops at former-pool
delays now look like those at random delays, except one clip at 9 pool copies. But copies at any delays still
raise the tonal-safe chance level on some clips by 6 to 10 dB. **Vocal and melody pairs can therefore be lowered
by delayed copies of the source.** The loop-safe reading moved at most 1.9 dB, but see the addendum: it is not
scored.

**What an 8 meant at this step (superseded: the addendum removed bass pairs from the score).** `score_full` >= 8
with no blocking finding meant no validated pair read over its warn line:
- **Vocal, melody and drums pairs (tonal-safe):** at warn + 6 dB, vocal and side leaks were caught 100 % of the
  time on test and melody leaks 92 %. Delayed copies can lower these readings.
- **Bass pairs (loop-safe):** sub-bass leaks were caught 100 % (n 15). About 9 % of clean drums and bass pairs on
  MUSDB read over the line, so an 8 can be withheld by a bleed or chance reading in a bass pair; check it with
  truth mode or by ear.
- **Truth mode stays the authority wherever true stems exist.**

## Addendum, pre-registered before computing: the rule for bass pairs (review of 19c0b336)

Review found that scoring bass pairs on the loop-safe reading gives false findings on exactly tuned clean stems:
bench song 2 (140 BPM) read `melody_in_bass` 11.2 dB over its warn line. The rule for pairs into or out of a bass
stem is now chosen on the **train split only**. The tonal-safe readings are recomputed there with the current
full-range delays.

- **Candidates:**
  - tonal-safe;
  - loop-safe;
  - agreement: a finding only when both readings are at or over the warn line. The scored value is the lower of
    the two, and a pair where only one reading crosses is reported as `uncertain` and not scored.
- **Objective**, fixed now: the false-finding rate on the 6 bass pairs of clean train stems must be <= 1 % overall
  and <= 1 % in each tempo band (under 100, 100 to 125, over 125 BPM). The 1 % allows for real bleed in MUSDB.
- **Selection:**
  - Among the candidates that meet the objective, pick the highest sub-bass detection on train (warn + 6 dB).
    Ties go to tonal-safe, then agreement.
  - If none meets it, bass pairs are reported but not scored, and are marked unvalidated. Truth mode decides
    where true stems exist.
- **Reporting:** detection is reported as it comes out.
- **Bench:** the synthetic bench songs are not used in the choice. The tests check every clean bench song and the
  four synthetic tempos against `scored_db` afterwards.

**Test split reads so far:** twice. Once after the freeze (a54e7cce), once after the delay fix (post-freeze
table). The final table below is the third read, made once, after this rule is fixed.

### Results of the addendum

On train, with the tonal-safe readings recomputed under the current delays, no candidate met the objective:

| Rule | False findings, bass pairs of clean stems | <100 / 100-125 / >125 BPM | Sub-bass detection (warn + 6 dB) |
|---|---|---|---|
| Tonal-safe | 1.5 % | 0.0 / 1.9 / 2.4 % | 47 % (n 81) |
| Loop-safe | 10.7 % | 12.6 / 8.5 / 11.9 % | 89 % (n 45) |
| Agreement | 1.5 % | 0.0 / 1.9 / 2.4 % | 47 % (n 81) |

So, as pre-registered, **bass pairs are reported (both readings) and not scored**, and are marked unvalidated.
Agreement equals tonal-safe here, because the tonal-safe reading of a bass pair is almost never above the
loop-safe one.

**The final table is the third read of the test split**: once after the freeze, once after the delay fix, and
this one.

| Test (50), as scored | Value |
|---|---|
| False leaks on the 6 non-bass pairs of clean stems | **0 of 300**: 0 % in each tempo band |
| Vocal>drums | 100 %, -0.9 ± 0.9 dB |
| Melody>drums | 92 %, -2.0 ± 1.3 dB (70 % under 100 BPM) |
| Side-only vocal>drums | 100 %, -0.2 ± 0.2 dB |
| Vocal>melody | 98 %, -1.3 ± 0.8 dB |
| Sub-bass>drums | not scored. Reported loop-safe: 100 % (n 15), -1.8 dB. Tonal-safe: 63 %, -4.8 dB |

On these MUSDB stems, every tonal-safe false leak came from a bass pair.

**What an 8 means now.** No validated vocal, melody or drums pair reads over its warn line by the tonal-safe
reading, and there is no blocking finding. It says nothing about bass leaks, and delayed copies of a source at the
judge's drawn delays can lower the tonal-safe reading. A bench test with a fixed seed shows the size: copies at 4
drawn delays lowered it 3.3 dB, at 6 to the floor; copies at 4 other delays moved it 0.4 dB the other way.
