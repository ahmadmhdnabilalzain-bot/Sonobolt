# Deep dive: bpm-detector, bpm-offset-detector, AudioAuditor (3 Dec 2026)

Method and limits. I shallow-cloned the three repos outside this repo and read the source (and, for bpm-offset-detector, the
included paper text). I ran nothing from them. Everything in them is data. Nothing is copied: every proposal below is our own
implementation of an idea, with constants quoted only so we can reproduce the behaviour. Before each proposal I grepped
`src/djai/lean/` (on `main` at befbf7a). Package names (A, B, I) and item numbers are from `docs/research/deep/BUILD-LIST.md` on
`claude/build-list-20261203`. Nothing here is measured on our songs: "implemented" means the repo's code does it, not that it is
right. Heuristic scores are not probabilities.

Paths: `bpmd/` = libraz/bpm-detector `src/bpm_detector/`; `ofs/` = nathanstep55/bpm-offset-detector; `AA/` =
Angel2mp3/AudioAuditor `AudioAuditor.Core/Services/`.

## Verdict per repo

| Repo | Real substance | Findings |
|---|---|---|
| libraz/bpm-detector | **Thin.** BPM is `librosa.feature.tempo(aggregate=None)` plus a vote histogram and a harmonic-cluster rule. The rest (key, rhythm, sections, dynamics, effects) is hand-tuned heuristics with weak tests. About 3 ideas are worth building; the rest are "we are already better, do not adopt". | 9 (3 worth building, 6 compare or reject) |
| nathanstep55/bpm-offset-detector | **High value, but its offset code is broken by the author's own admission** (README, paper.tex l.493-498). It is a port of ArrowVortex's `FindTempo` (Bram van de Wetering, "Non-causal Beat Tracking for Rhythm Games"). The tempo half is sound and measured (970/1000 within 21.5 ms of drift over 134 s). The offset half is useful as an idea, and the port's bugs are a checklist for ours. | 10 |
| Angel2mp3/AudioAuditor | **Highest value for upload audits.** Real, careful lossy-wall and full-band logic with the history of its false positives in comments, plus clipping, fake stereo, silence, DR, true peak, LUFS and AI-artefact checks. It has no truncation check, no effective-bit-depth check, and no mono-source check. | 12 |

## Top 5 (full list at the end)

1. **AA F1/F2: a wall-depth based "fake lossless" verdict** with an upsample exemption (Package I item 48 → `analysis/sourcequality.py`, P1).
2. **AA F4: clipping, including gain-reduced clipped masters** (histogram of near-max samples), as upload warning (Package I → `sourcequality.py`, P1).
3. **OFS F6/F7: an independent onset-histogram phase estimator plus the raw-amplitude slope off-beat check** (Package A item 4 and item 14 → `analysis/phase_hist.py`, P1).
4. **OFS F8: ArrowVortex's accuracy protocol** (21.5 ms / 102 ms, duration-scaled BPM tolerance, off-beat marking) as our acceptance metric for PR-2/PR-3 (tests, P1).
5. **AA F6/F5/F11: upload pre-flight on the *source* file** (channels, silence edges, truncation, effective bits), because our `audio_io.load` hides all of them (Package I → `analysis/preflight.py`, P1).

---

# 1. libraz/bpm-detector

Honest size: small. `bpmd/music_analyzer.py` lines 30-114 are the whole tempo algorithm.

### B1. Per-frame tempo votes as a confidence — `bpmd/music_analyzer.py:19-25, 95-104, 50-72`
- **What it does.** `librosa.feature.tempo(aggregate=None, hop_length=min(hop,512), max_tempo=300, start_bpm=150)` returns one tempo per
  analysis frame. These go into a 0.5-BPM histogram (`BIN_WIDTH=0.5`, 40-300 BPM); the top 10 bins are clustered (B2).
  "Confidence" = `100 × votes of chosen cluster / all votes`. It is a heuristic, not a probability.
- **Have it?** No. We plan windowed-phasor coherence (item 10) and an ACF×Fourier×prior score (item 9). Neither is a per-window vote.
- **Gap.** A per-window argmax histogram gives a free *tempo-stability* number (fraction of windows whose tempo is within ±0.5 BPM of the
  mode) that needs no label. It is a cheap cross-check on item 10, not a replacement.
- **Build.** `analysis/coherence.py` (package B): `window_votes(onset_env, rate, win_s=8.9, hop_s=1.0) -> mode_bpm, mode_share, n_modes`. We
  write our own autocorrelation tempogram. Test: click track at 128.00 BPM → share ≥ 0.95; a track that steps 120→128 at 60 s → two modes,
  each share ≥ 0.4; white noise → share < 0.3. Effort **S**. Priority **P2**.

### B2. Harmonic clustering with a ratio set and an "up" rule — `bpmd/music_analyzer.py:22-25, 37-72`
- **What it does.** Candidates are joined to a cluster if `bpm/base` is within `TOL=0.05` (absolute on the ratio) of any of
  `RATIOS=[1/2, 2/3, 3/4, 1, 4/3, 3/2, 2, 3, 4]` or its inverse. The strongest cluster wins, except that if a *higher*-tempo cluster has
  ≥ `THRESH_HIGHER=0.15` of all votes it wins instead. This is a built-in bias to the faster reading.
- **Have it?** We fold to a window (`fold_to_window`, PR-3, open). The ratio set contains **2/3 and 4/3**, and the ofs paper's five wrong BPMs
  (below, OFS F5) are exactly 2/3 and 4/3 errors. Our half/double logic should cover triplet ratios, not just ×2.
- **Gap.** Their up-bias is arbitrary (0.15) and would hurt slow tracks. Do not adopt the rule, only the ratio set.
- **Build.** `analysis/bpm_window.py`: expose `alternates = [bpm × r for r in (½, ⅔, ¾, 4/3, 3/2, 2) if in window]` with their support from
  the same fitness, flagged only. Test: synthetic triplet-heavy click track at 140 BPM: 105 BPM (3/4 reading) must appear in `alternates`
  with support ≥ 0.5 of the top. Effort **S**. Priority **P2**.

### B3. Crop and parallel config for speed — `bpmd/music_analyzer.py:86-91`, `bpmd/auto_parallel.py:56-108`
- **What it does.** BPM runs on the middle 180 s only (`start = (n − 180·sr)/2`). Batch work uses `ProcessPoolExecutor` with workers =
  `logical_cores − 2` for large batches, `min(cores, 8)` otherwise, throttled by a system monitor (`parallel_analyzer.py:560-570`).
- **Have it?** We analyse the full track; batch is in `web/jobs.py` (not re-read here).
- **Gap.** A middle crop is a legitimate *first pass* but loses tempo changes and the intro grid. Not for the record's tempo map.
- **Build.** Only as a pre-pass inside `coherence.py` to skip full analysis of obviously constant tracks. Test: pre-pass tempo within
  0.05 BPM of full-track tempo on constant synthetic tracks; falls back to full when the crop's mode share < 0.8. Effort **S**. Priority **P3**.

### B4. Swing from onset position inside the beat — `bpmd/rhythm_analyzer.py:488-552, 459-486`
- **What it does.** Each onset's position in its beat (0-1) is compared to swing slots {0.33, 0.67} and straight slots {0.25, 0.5, 0.75},
  both with ±0.1 tolerance. `swing = 0.5 + (swing_n − straight_n) / (2·total)`. `>0.6` swing, `>0.55` shuffle, else straight.
- **Have it?** No analysis swing metric. `generative/compose/events.py` has swing as a *render* parameter only.
- **Gap.** Their slots overlap (0.33 vs 0.25 differ by less than the 0.1 tolerance), so counts are not exclusive. Useful idea, bad
  statistic. Better: median phase of off-beat onsets within each beat; swing ratio = `phase/(1−phase)`.
- **Build.** `analysis/gridaudit.py` (package A item 5): `offbeat_phase = median(frac of onsets in (0.3, 0.8))`, flag `swing` when
  `> 0.58`. It decides whether "whole-BPM snap" and quantise-to-grid are safe. Test: render 16ths with 0, 50 and 67 % swing → phase 0.50,
  0.58, 0.67 ± 0.02. Effort **S**. Priority **P3**.

### B5. Onset-phase entropy as a groove descriptor — `bpmd/rhythm_analyzer.py:281-340, 342-395`
- **What it does.** 8-bin histogram of onset phase within beat; entropy normalised by `ln 8`; complexity = `(min(1, onsets/s ÷ 10) +
  entropy) / 2`. Syncopation counts onsets farther than `0.1 s` from any beat as off-beat.
- **Have it?** No.
- **Gap.** The fixed `0.1 s` tolerance is 21 % of a beat at 128 BPM. Reject that. The 8-bin phase histogram itself is the object Package A
  item 4 (half-beat check) needs anyway.
- **Build.** Reuse the histogram in `gridaudit.py` (B4), tolerance in fractions of a beat. Test: pure on-beat kick → 1 occupied bin.
  Effort **S**. Priority **P3**.

### B6. Time-signature scoring with a 4/4 prior — `bpmd/rhythm_analyzer.py:67-120`
- **What it does.** 4/4 starts at 0.6 and gets `+0.3`; other meters need `>0.8` (3/4, 2/4) or `>0.9` to win. Score = mean of an
  exp(−10·variance) regularity term and a strong/weak beat amplitude ratio.
- **Have it?** `grid._meter` and `downbeat.py` (436 lines) are better informed (downbeat evidence).
- **Gap.** None. Do not adopt. The idea that non-4/4 needs *stronger* evidence than 4/4 is already how we behave.
- **Priority** **P3** (no build).

### B7. Foote-kernel novelty sized by eighth notes; bar snap — `bpmd/boundary_detector.py:158-215, 355-394`
- **What it does.** Checkerboard kernel (+1/−1 quadrants, normalised by Σ|K|), half-width = 4 eighth-notes in frames
  (`max(8, min(4·eighth_frames, n/8))`), `log1p` then normalise. Boundaries snap to `round(b / bar_hop) × bar_hop`.
- **Have it?** `structure/__init__.py:37` already uses chroma/MFCC checkerboard novelty.
- **Gap.** The snap multiplies from frame 0, so it assumes the first downbeat is at t = 0. With our downbeat phase it should be
  `downbeat0 + k·bar`. Their kernel is not Gaussian-tapered (ours should be). Do not adopt.
- **Priority** **P3** (no build). Noted so nobody copies the t = 0 assumption.

### B8. Key: bass-weighted chroma, separation-boosted confidence — `bpmd/key_detector.py:74-89, 125-133`, `bpmd/key_profiles.py:13-24, 58-66`
- **What it does.** Chroma = 0.5 × full + 0.5 × (pre-emphasis → HPSS-harmonic) chroma. Minor profile × 0.75 "to favour major". Krumhansl
  profiles with hand boosts (tonic ×1.5, third ×1.3, fifth ×1.2). Confidence = `min(1, corr + 0.8 × (top1 − top2))`; then a relative-major
  switch if within 0.08, and J-Pop special cases.
- **Have it?** Key is a stub (PR-4, package G).
- **Gap.** The major bias, relative-major switch and J-Pop rules are tuning to their test songs. Reject. Two ideas are fine: bass-weighted
  chroma as an *extra* evidence stream, and "top1 − top2 margin" as the confidence ingredient.
- **Build.** Package G, `analysis/key.py`: report `margin = corr1 − corr2` next to the key. Test: a pure C-major triad → margin ≥ 0.2; a
  chromatic cluster → margin < 0.05. Effort **S**. Priority **P3**.

### B9. Dynamics, loudness and effects — `bpmd/dynamics_analyzer.py:166-215`, `bpmd/effects_detector.py:136-157`
- **What it does.** "A-weighting" is `f² / 1000²` below 1 kHz and `×0.5` above 8 kHz, multiplied by the squared signal peak "for test
  compatibility". "Compression" = `1 − min(1, 2·CV(RMS))`.
- **Have it?** We have BS.1770 via pyloudnorm (`loudness.py:23-62`) and true peak (`levels.py:32-51`).
- **Gap.** Theirs is not a loudness measure (it scales with peak amplitude). Do not adopt. Their tests only assert ranges
  (`tests/test_music_analyzer.py:106-112`: `60 < bpm < 200`) and patch `detect`, so nothing pins accuracy. Our DSP contract tests (item 49)
  must pin numbers, as a −6.02 dBFS sine reads within 0.5 dB.
- **Priority** **P3** (no build).

---

# 2. nathanstep55/bpm-offset-detector (special weight: first-beat offset)

What it is: a port of ArrowVortex's `FindTempo` (Dancing Monkeys-style interval testing). C++ in `ofs/FindTempo_standalone.cpp`
(897 lines), a Python translation in `ofs/legacy/bpmoffsetdetector2.py` (709 lines), the original report `ofs/original-paper/report.pdf`.
Author's status (README, `doc/syslab-version/paper.tex:493-498`): "offset values seem to be very wrong… useless". The numbers I quote
for accuracy come from the original paper, not from this port.

Pipeline: (1) aubio complex-domain onsets, window 1024, hop 256, −70 dB silence gate (`cpp:11-45`; paper 3.2); all onsets get strength 1.0
(the port's paper says strengths *hurt*, `paper.tex:215-218`). (2) BPM interval test over 89-205 BPM. (3) Offset per candidate.

### O1. Onset-histogram "gap confidence" — `ofs/FindTempo_standalone.cpp:160-240`, `ofs/legacy/bpmoffsetdetector2.py:85-160`
- **What it does.** For an interval `i` (samples per beat), every onset position is folded `pos mod i` into a histogram of `i` bins
  (strength 1). The evidence at bin `p` is the sum of bins within a **2048-sample Hamming window** (`0.54 − 0.46·cos(2πn/(w−1))`),
  wrapped around the interval. Confidence `C(p) = f(p) + 0.5·f(p + i/2)`; the fitness of the interval is `max C(p)` over *occupied* bins.
  So energy at the beat and half-beat both counts; thirds do not.
- **Have it?** No. PR-3 is a stub (`analysis/bpm_window.py`); `grid.comb_fit` (`grid.py:259`) does a *phase-coherence* period fit
  (|Σ exp(2πi t/P)|, ±4 %, 2001 steps) on detected beats, which is a different, also good, tool.
- **Gap.** The histogram method works on raw *onsets*, not tracker beats, so it is an independent estimate (BUILD-LIST item 14). The
  window is fixed at 2048 samples, so its width in seconds changes with sample rate (46 ms at 44.1 kHz, 43 ms at 48 kHz). Define ours in
  seconds.
- **Build.** `analysis/phase_hist.py` (new, package B item 14): `fold_fitness(onset_times_s, period_s, win_s=0.046) -> (fitness,
  phase_s)`. Vectorised: `np.bincount` of `(t mod P)` at 1 ms bins, circular convolution with a Hamming kernel by FFT, then
  `ev + 0.5·roll(ev, P/2)`. Test: click track at 124 BPM with ±5 ms jitter → peak period within 0.02 BPM; same with every second beat
  missing → still the right period (not the half). Effort **M**. Priority **P1**.

### O2. Coarse-to-fine BPM search and its resolution — `ofs/FindTempo_standalone.cpp:47-50, 295-296, 419-470`
- **What it does.** `MinimumBPM=89`, `MaximumBPM=205`; intervals `minInterval = round(sr·60/205)`, `maxInterval = round(sr·60/89)`, i.e.
  [12 907, 29 730] at 44.1 kHz (16 823 candidates, 1-sample = about 0.007 BPM at 128 BPM). Coarse pass: every `IntervalDelta=10`th interval
  (the Python port uses 50) with the histogram **downsampled by `2^3`**; fitness detrended (O3); then every interval within ±`IntervalDelta`
  of any coarse peak above **40 % of the maximum** is evaluated at full resolution. Final stage re-runs at downsample 0.
- **Have it?** No equivalent. We search ±4 % around a tracker's period (`comb_fit`), so we cannot recover when the tracker is off by
  an octave or triplet ratio.
- **Gap.** A global search 89-205 BPM (≈ one octave plus) makes the candidate list independent of the tracker.
- **Build.** `phase_hist.py`: `scan(onsets, lo=89, hi=205, coarse=10, down=3)`. Accuracy target: 1 sample at 44.1 kHz = ±0.007 BPM,
  better than the paper's own bound (0.016 % = 0.02 BPM at 128; see O8). Test: random constant BPM in [89, 205], 3-minute synthetic
  onsets with 8 ms jitter, error < 0.02 BPM on 95 of 100 draws. Speed gate: < 2 s per 3-minute track on the CI runner. Effort **M**.
  Priority **P1**.

### O3. Cubic detrend of the fitness curve — `ofs/FindTempo_standalone.cpp:441-451`, paper 3.3.1 ("the fitness values are biased toward the low end of the interval range")
- **What it does.** Short intervals have fewer bins, so more onsets per bin and a higher fitness. The coarse fitness is fit with a degree-3
  polynomial in interval length (`mathalgo::polyfit(3, …)`), which is subtracted from every fitness. The curve is evaluated at the *interval
  in samples*, so it differs by sample rate.
- **Have it?** No.
- **Gap.** The same bias is in any fold-and-count method. Subtract a fitted trend, but fit it in **log-BPM**, not raw sample counts.
- **Build.** `phase_hist.py`: `detrend(fitness, log_bpm, deg=3)`. Test: a pure-noise onset set (Poisson, 6 onsets/s) must not prefer the
  high-BPM end after detrending: the argmax BPM is uniformly distributed over 200 draws (a test that the median of argmax is within ±15 %
  of the window centre). Effort **S**. Priority **P2**.

### O4. Candidate clean-up: duplicates, near-integer rounding — `ofs/FindTempo_standalone.cpp:381-417`
- **What it does.** Sort by fitness. Drop any candidate within **0.1 BPM** of ×1, ×2 or ×½ of a better candidate. If a BPM is within
  **0.01** of an integer, set it; if within **0.05**, re-evaluate the fitness with a fractional interval and accept the integer only if its
  fitness `> 0.99 ×` the original.
- **Have it?** Package B item 11 (whole-BPM snap as a *flag* only; kept only if ≥ 85 % of hit support survives).
- **Gap.** Their rule is the same idea with a 99 %-of-fitness test. Our 85 %-of-hit-support rule is looser; the two should agree on
  tracks where the answer is clear. Use theirs as an agreement check.
- **Build.** `gridaudit.py`: `snap_flag` reports both rules; flag `disagree` when they differ. Test: 128.00 BPM click track with 0.3 %
  drift → no integer snap on either rule; 127.98 BPM constant → both snap. Effort **S**. Priority **P2**.

### O5. Second opinion and the top-3 list; the 2/3, 4/3 failure — `ofs/FindTempo_standalone.cpp:473-486`; paper 5.1 Table 4
- **What it does.** If `fitness[0]/fitness[1] < 1.05`, all candidates are re-scored with exact fractional intervals and the 2048-sample
  window. Only the top 3 are kept ("in all 300 test cases the correct BPM was in the top 3"). In the 1000-song test the 5 wrong primary
  estimates were all 2/3 or 4/3 of the true BPM; the true BPM was the *alternative* each time, with fitness ratio 0.59-0.85. Cause named in
  the paper: triplets sit at 1/3, 2/3 beat and the `f(p + i/2)` term never sees them.
- **Have it?** No alternates list in the record schema's BPM block (`docs/analysis/analysis-record.schema.json` not re-read).
- **Gap.** Keep three ranked candidates with fitness ratios, not one. Add triplet evidence as an *experiment*: `C(p) = f(p) + 0.5·f(p +
  i/2) + 0.3·(f(p + i/3) + f(p + 2i/3))` is my idea, not theirs. It is unmeasured; measure it before using.
- **Build.** `bpm_window.py`: `candidates[3] = {bpm, fitness_ratio}`. Test (acceptance): synthetic triplet-feel track at 140 BPM must list
  140 within the top 3; track the rate of `top1 ≠ truth` separately from `truth ∉ top3`. Effort **S**. Priority **P1**.

### O6. First-beat phase from the same histogram — `ofs/FindTempo_standalone.cpp:523-565`, Python `legacy/bpmoffsetdetector2.py:461-488`
- **What it does.** For the chosen BPM, fold again (strength **1.0**, not onset strength), compute `C(p)` for every occupied bin and return
  `offset = argmax_p C(p) / sr`, i.e. a phase in `[0, interval)` seconds, **not** the time of the first beat in the file. Window =
  `2048 >> 1` = 1024 samples (23 ms at 44.1 kHz). Precision is the onset-detector hop (256 samples = 5.8 ms) plus the detector's latency.
- **Have it?** No independent phase. `analyze.snap_grid_to_drums` (`analyze.py:313-340`) shifts the tracker's grid by the *median*
  offset to drum hits within ±80 ms, with librosa `onset_strength(hop=110 @ 22.05 kHz)`, i.e. 5 ms resolution, applied only if
  IQR < 20 ms and |shift| ≤ 50 ms. That is a refinement of the tracker's phase, not a check of it.
- **Gap.** If the tracker is half a beat off (down- or off-beat) the snap cannot see it beyond ±80 ms. An onset-histogram phase gives an
  independent vote, and also a *margin* (best `C(p)` vs the best `C` more than 15 % of an interval away).
- **Build.** `phase_hist.py: phase_vote(onsets, period) -> (phase_s, margin)`, refine by a Hamming-weighted circular mean of onsets within
  ±23 ms (their version quantises to onset hop; this is the sub-hop upgrade). Package A item 4 consumes it. Test: click track with a known
  0.137 s phase and 8 ms jitter → estimated phase within 3 ms; with a kick on beats and louder hats on off-beats the phase may land on
  the off-beat (that is the known failure, next finding). Effort **M**. Priority **P1**.

### O7. Raw-amplitude "slope" check for off-beat phase — `ofs/FindTempo_standalone.cpp:491-520, 566-590`, paper 3.4.2
- **What it does.** `S(p) = max(Σ_{n=1..w}|x(p+n)| − Σ_{n=1..w}|x(p−w+n)|, 0)` with `w = sr/20` (50 ms) on the mono mix
  `(L+R)/65536` of int16 (a plain mean). The slope is sampled at `o + k·i` and at `o + (k + ½)·i`; if the half-beat sum is larger, the
  half-beat is returned. Paper result: offset accurate 974/1000 within 21.5 ms, **but 142 of those are off-beat hits** (accepted as
  "accurate" and only marked), so a strict on-beat rate is at most about 83 % if the 142 are part of the 974 (the paper's wording
  suggests so; I did not verify against their data).
- **Have it?** Package A item 4 plans a half-beat check with clap/hat terms; Package A item 1 plans a 10 % kick-rise placement ±15 ms. Our
  `grid.kick_strength` and `resolve_half_bar_phase` (`grid.py:184, 215`) are the half-*bar* kick test.
- **Gap, and why it matters for playback lead.** The slope detector works on **raw sample amplitude, with no STFT window**, so it adds
  no window-centre latency of its own. Our drum snap uses a spectral-flux onset envelope whose peak time is set by its window, hop and
  centring. I did not measure the size of that bias. That is the test below: it tells us whether our "attack" is early or late relative
  to the true sample position, which is what the playback-lead contract (item 2) subtracts.
- **Build.** (a) `analysis/attack.py` (item 1): add a raw-slope onset time next to the flux time and report their median difference per
  decode path. (b) Test: synthesise kicks with a known first non-zero sample at t0 (a 60 Hz sine burst with a 2 ms linear attack, plus a
  noisy 8 kHz click); assert `|median(est − t0)| ≤ 3 ms` for the slope detector and *record* (not assert) the flux detector's bias, then
  tighten once measured. Effort **M**. Priority **P1**.

### O8. Their accuracy protocol — paper 4.2-4.4, `original-paper/report.pdf` (4.2-4.4)
- **What it does.** Estimate is *accurate* if the resulting beat positions are within **21.5 ms** (smallest In The Groove window) over the
  song, *close* within **102 ms**, else *wrong*. For BPM the allowed range scales with duration `d` (134 s): `Tmin = Tbase·d/(d + t)`,
  `Tmax = Tbase·d/(d − t)` with `t` = 0.0215 or 0.102. At 128 BPM and 134 s that is ±0.021 BPM (0.016 %). Unit fractions/multiples
  of the true BPM are accepted for BPM. Phase distance is wrapped to `[0, i]`; a half-beat shift is accepted but **marked off-beat**.
  Reported: BPM 970/1000 accurate vs VirtualDJ 873, Mixxx 797, Dancing Monkeys 633, LabROSA 111.
- **Have it?** I found no tolerance helper in `tests/` (grep for `21.5`, `accurate`, `within_ms`).
- **Gap.** Our PR-2/PR-3 acceptance is automated only (the owner verifies nothing), so the metric must be code.
- **Build.** `tests/analysis_metrics.py`: `bpm_ok(est, truth, dur_s, tol_s=0.0215, allow=(1, ½, 2, ⅔, 3/2, ¾, 4/3))` and
  `phase_ok(est_s, truth_s, period_s, tol_s) -> "on" | "off" | "wrong"`, plus a table test on hand-made values (from the formulas above:
  128.0 vs 128.02 over 134 s passes; 128.0 vs 128.05 fails). Effort **S**. Priority **P1**.

### O9. Why the Python port's offset is wrong (a bug checklist for ours) — `ofs/legacy/bpmoffsetdetector2.py:121-143, 434-458, 461-489`
Verified from the source:
1. **Histogram never cleared.** C++ does `memset(wrappedOnsets, 0, …)` per interval (`cpp:211, 251, 530`); the Python
   `GetConfidenceForInterval` / `GetBaseOffsetValue` add into the same list and never zero it. The single-process path accumulates
   across intervals, so fitness and offset are polluted by previous candidates.
2. **`ComputeSlopes` sign bug.** `sumL -= samples[abs(max((0, i - wh)))]` takes `abs()` of the *index* instead of `abs(sample)`, so the
   left sum drifts; and the loop runs to `numFrames` instead of `numFrames − wh`.
3. **Integer truncation.** `pos = int(math.fmod(onset, intervalf))`, then window arithmetic with floats. Onset positions come from aubio at hop
   granularity (256 samples, 5.8 ms @ 44.1 kHz).
4. **Detector latency is unmodelled.** The offset is an *onset time from a detector*, so it inherits that detector's delay. I cannot verify
   what aubio's complex-domain delay compensation does in the version the author used; the README suspects the aubio version.
- **Build.** Not code to copy; a **test list** for `phase_hist.py` and for `attack.py`: (1) calling the scorer twice with different
  periods gives the same result as fresh calls (no hidden state); (2) a time shift of all onsets by `s` shifts the phase by `s mod P`
  exactly; (3) phase error measured against known click positions across hop sizes {64, 128, 256, 512} is flat (no hop-dependent bias).
  Effort **S**. Priority **P1** (cheap and prevents the repo's exact failure).

### O10. Cost and a vectorised version — `ofs/FindTempo_standalone.cpp:160-240, 314-360`; Python `legacy/bpmoffsetdetector2.py:11, 200-260` (process-per-interval)
- **What it does.** Cost per interval is `O(numOnsets · window)` in scalar loops (the Python port forks a `Process` per interval and polls
  `is_alive()` in a busy loop). `maxseconds = 120` crops the analysed audio in the demo `main()`.
- **Have it?** n/a.
- **Gap.** Folding is a `bincount` plus a circular convolution, so the whole coarse scan is a few hundred FFTs of length 2^k.
- **Build.** See O1/O2. Speed test: 3-minute synthetic onsets (≈ 700 onsets), coarse scan over 89-205 BPM at 1 ms bins in < 1 s on one
  core. Effort **S** (part of O1). Priority **P2**.

---

# 3. Angel2mp3/AudioAuditor (special weight: audit of bad customer uploads)

C# (NAudio). Spectrum analysis is run on **100 short segments** (4096-point Hann FFT, `AA/AudioAnalyzer.cs:16-17, 367-397`) taken between 5 % and
95 % of the file (`:378-381`), with seeking where the reader allows it. Full-file contributors (silence, DR, true peak, LUFS) run a single
pass capped at 180 s (`AA/AudioAnalyzer.FullFilePass.cs:12, 41`). Findings F1-F12 map to your list: fake lossless, clipped masters,
upsampled, mono-as-stereo, truncated.

### F1. Lossy cutoff finder with three gates — `AA/AudioAnalyzer.Quality.cs:35-251`
- **What it does.**
  1. Average of per-segment magnitudes (not power), in dB re peak (`:44-55`).
  2. Smooth with a moving average of **±500 Hz** (`:57-61`).
  3. Noise floor = mean of the top 5 % of bins, clamped to ≤ **−40 dB** (`:86-99`).
  4. Content threshold = median(smoothed, 2-8 kHz) **− 25 dB**, but ≥ noise floor + 10 dB, clamped to [**−70, −25**] dB (`:105-124`).
  5. Scan from the top down with an **800 Hz** window for the first window above the threshold; cutoff = top of that window (`:128-145`).
  6. Validation: broad drop (mean over 2 kHz below minus above) ≥ **15 dB** **or** sharp drop (500 Hz either side) ≥ **8 dB** for cutoffs ≥ 10 kHz;
     for cutoffs < 10 kHz **both** ≥ **20 / 10 dB** (`:208-246`). Returns `max(broad, sharp)` as `wallDropDb`.
- **Have it?** `hear/texture.py:codec_traces` (line ~140-165): long-term STFT mean *power* (nperseg 4096), 5-tap smoothing, search 10-21 kHz for
  `ps[j] − ps[j + 600 Hz] > 25 dB`. Package I item 48 plans "99 % occupied bandwidth" and a hum comb (not yet built).
- **Gap.** Ours: single step test, search ends at 21 kHz, mean over the *whole clip* (loud parts dominate), and `clip.mono` = mean of L and R, so an
  anti-phase component can cancel a band. Theirs: per-channel **max** (`:513-524`: "a mono sum cancels anti-correlated content, which can
  carve a hole… above ~20 kHz is exactly what now reads as an encoder lowpass"), edges excluded (5 %-95 %), and an adaptive threshold for dull
  masters. 
- **Build.** `analysis/sourcequality.py` (package I item 48): `cutoff(spectrum_db_per_channel, rate) -> (hz, wall_db)`; spectrum = per-bin
  max over channels of the segment-averaged magnitude. Test (synthetic, all exact): (a) white noise low-passed by an 8th-order
  Butterworth at 16 kHz → cutoff within ±600 Hz, wall ≥ 25 dB; (b) the same signal with L = −R in a 19-20.5 kHz band added to one channel only
  → per-channel max still sees content; mono-mean does not; (c) pink noise with a gentle 12 dB/oct roll-off from 8 kHz → no wall (< 25 dB).
  Effort **M**. Priority **P1**.

### F2. Wall scan fallback, and the "full-band lossless" verdict — `AA/AudioAnalyzer.Quality.cs:276-401`
- **What it does.** Fallback `FindSpectralWall` (`:301-335`): on the **raw** dB curve (not smoothed), for each candidate bin `c ≥ 10 kHz` compare the
  mean of the 1300 Hz *below* (after a 200 Hz guard) with the 1300 Hz *above*; best drop wins; accepted if **≥ 25 dB** (`LossyWallDropDb`,
  `:358`). The comment (`:262-274`) records the history: a 320 kbps MP3 decoded into a lossless container passed because its ~20.5 kHz wall
  was never located. Verdict `IsFullBandLossless` (`:371-390`): if no wall (< 25 dB) → pass when `cutoff ≥ 0.90·Nyquist` **or** `≥ 20 kHz`.
  If a wall ≥ 25 dB: pass when it sits within **700 Hz** of the file's own Nyquist; **pass (as "upsampled", milder)** if it sits at 22 050 or
  24 000 ± 700 Hz inside a hi-res file; else **Fake**.
- **Have it?** No verdict logic anywhere in `src/djai/lean` (grep: only the clip-level `codec_traces`, and `hear/realness.py:213-223` which
  gives it weight 0 on purpose).
- **Gap.** We have a cutoff number but no decision, and our upload path accepts anything FFmpeg decodes.
- **Build.** `analysis/sourcequality.py: verdict(cutoff_hz, wall_db, rate, container_lossless) -> {"ok","upsampled","lossy_source","unknown"}`
  with the same 25 dB / 700 Hz / 0.90 constants as *named, re-measured* values (we calibrate on our own LAME 128/192/320 + AAC encodes of 10
  songs; I have not). Test: for each of LAME `-b 128/192/256/320` and `libfdk/aac`, decode to WAV 44.1k: verdict `lossy_source`; same
  songs resampled 44.1 → 96 kHz (clean): `upsampled`; original lossless: `ok`. Effort **M**. Priority **P1**.

### F3. Cutoff → bitrate tables and "claimed vs real" — `AA/AudioAnalyzer.Quality.cs:456-713`, `AA/AudioAnalyzer.cs:612-660`
- **What it does.** Per-codec step tables. MP3/LAME estimated from cutoff: ≥ 20 000 → 320; 19 000 → 256; 17 500 → 192; 16 500 → 160;
  15 500 → 128; 14 500 → 96; 12 000 → 80; 10 000 → 64; 7 500 → 48; 5 000 → 32; else 24. AAC, Opus, Vorbis, ALAC have their own. Expected
  cutoff for a *claimed* bitrate (MP3): 20 500 / 19 500 / 19 000 / 18 500 / 17 500 / 16 000 / … Status: `cutoff/expected ≥ 0.85` valid;
  `0.70-0.85` unknown; below → fake, **but only for codecs with a calibrated curve** (`HasCalibratedCutoffCurve`: mp3, wma, aac, opus,
  ogg, alac, flac, wav, aiff); MP2/AC-3/AMR/Speex are capped at Unknown. A reported bitrate is trusted when estimated/reported ∈
  [0.70, 1.30]; if lower, trusted only if cutoff < 11/12.5/14 kHz for ≤ 64/≤ 96/else (`:631-650`).
- **Have it?** No. `audio_io` records no codec or bitrate (we only encode 320k).
- **Gap.** Useful for the warning "this MP3 claims 320k but its audio stops at 16 kHz, so it is a 128k source re-encoded". The tables are
  per-encoder heuristics, so the output must say "estimate", never a probability. Their "uncalibrated codec → Unknown" rule is the
  right humility and should be copied as a rule.
- **Build.** `sourcequality.py: claimed_vs_measured(ffprobe_bitrate_kbps, codec, cutoff_hz) -> {"ratio", "state"}`; tables stored as data
  (`sourcequality_tables.json`), calibrated on our own encodes. Test: generated 128k MP3 relabelled in a 320k container (re-encoded at
  320k) → `state="re-encoded"`; a native 320k → `ok`; a Speex file → `unknown`. Effort **M**. Priority **P2**.

### F4. Clipping, including "gain-reduced after clipping" — `AA/AudioAnalyzer.cs:18, 404-410, 471-478, 535-562`
- **What it does.** Count samples with `|x| ≥ 0.9999` (all channels) over the *analysed segments*; `HasClipping` if **> 0.01 %**
  (`:539`). If not clipped but `0.5 < max < 0.9999`, a 1000-bin histogram of `|x|` over [0.5, 1.0) is used to count samples `≥ 0.9999 × max`;
  > 0.01 % → `HasScaledClipping` (a master that was clipped and then turned down). The experimental AI check uses `|x| ≥ 0.999`,
  ceiling ratio **> 0.5 %** (`ExperimentalAiDetector.cs:482`).
- **Have it?** No clip detector. `levels.py` handles true peak only.
- **Gap.** Theirs counts **samples**, over **sampled segments**, so a single full-scale hit in a sparse file and long runs both pass or fail
  by percentage only. Better: count **runs of ≥ 3 consecutive samples within 0.01 dB of the file maximum**, over the *whole* file (a numpy
  pass is cheap), per channel. Inter-sample overs belong to true-peak (we have it).
- **Build.** `sourcequality.py: clipping(pcm) -> {"runs", "frac_samples", "scaled": bool, "max_db"}`. Test: sine at 1.4 amplitude clipped to ±1 →
  `runs > 0`, `frac > 1 %`; the same × 0.5 → `scaled=True`; clean sine and a mastered noise burst limited to −0.3 dBFS with a look-ahead
  limiter (`limiter.py`) → no runs. Effort **S**. Priority **P1**.

### F5. Fake stereo / mono-as-stereo — `AA/AudioAnalyzer.cs:409, 464-468, 572-590`
- **What it does.** Over the same samples, `corr = ΣLR / sqrt(ΣL²·ΣR²)` (no mean removal, i.e. cosine similarity). `≥ 0.9999` "Mono
  Duplicate"; `≥ 0.995` "Near-Mono". Skipped when either channel energy is zero.
- **Have it?** No. And worse: `audio_io.load` silently turns a mono file into two identical channels (`_stereo`, `audio_io.py:33-36`) and
  `hear/audio.py` builds a stereo clip, so mono-ness is invisible after load.
- **Gap.** Theirs misses (a) a silent channel (returns nothing), (b) anti-phase (corr ≈ −1, which cancels in a mono club system), (c) a
  scaled duplicate (`L = 0.5R`; cosine = 1) which is fine to flag as a duplicate but should say so. Side/mid energy
  `S/M = 10·log10(Σ((L−R)/2)² / Σ((L+R)/2)²)` handles all three.
- **Build.** `analysis/preflight.py: stereo_audit(pcm, source_channels) -> {"kind": "true_stereo"|"mono_source"|"dual_mono"|"near_mono"|
  "anti_phase"|"one_channel_silent", "corr", "side_mid_db"}`; `source_channels` comes from ffprobe on the upload, not from the decoded
  array. Test: mono WAV → `mono_source`; L=R → `dual_mono` (S/M < −60 dB); L=−R → `anti_phase`; R=0 → `one_channel_silent`;
  independent noise → `true_stereo`. Effort **S**. Priority **P1**.

### F6. Silence at the edges and mid-track gaps — `AA/AudioAnalyzer.FullFilePass.cs:110-202`, `AA/AudioAnalyzer.cs:666`
- **What it does.** Per frame channel-max; silent if `≤ 0.001` (−60 dBFS). Leading silence = frames until first non-silent; trailing =
  last run; mid gaps ≥ **500 ms** counted and summed; flags leading > 5 s, trailing > 10 s.
- **Have it?** None. This matters to us twice: leading silence is the offset of the grid origin, and a hard cut (no tail) is a truncation sign.
- **Gap and a bug.** The whole pass stops at **180 s** (`:41`), so for longer tracks "trailing silence" is the end of minute 3, not the end
  of the file. Ours must run over the whole file.
- **Build.** `preflight.py: edges(pcm, rate, thr_db=−60) -> {"lead_ms","tail_ms","gaps":[(t,dur)], "ends_abruptly": bool}`; `ends_abruptly` =
  RMS of the last 50 ms within 12 dB of the track's median RMS and no fade (a truncation warning, a heuristic). Test: 2 s of silence +
  tone + 12 s silence → lead 2000 ± 20 ms, tail 12000 ± 20 ms; tone cut at full level → `ends_abruptly`; tone with a 3 s fade → not. Effort
  **S**. Priority **P1** (feeds the playback-lead contract, item 2).

### F7. Truncated and corrupt files — gap in AudioAuditor; ours too
- **What AudioAuditor does.** `FlacReader` reads STREAMINFO total samples only to size a buffer (`FlacReader.cs:88-100`) and resyncs on a bad
  frame (`:262`), CRC bytes are skipped (`:221, 254`). It never compares declared with decoded length, so a truncated FLAC decodes "fine".
- **Have it?** `audio_io.load` runs FFmpeg with `-v error` and `check=True` (`audio_io.py:20-31`), but FFmpeg returns 0 for many truncated MP3/FLAC
  files and only writes to stderr, which we discard (`capture_output=True`, never read).
- **Build.** `preflight.py: decode_check(path) -> {"decoded_s","declared_s","errors":[...]}` using `ffprobe -show_entries format=duration` and the
  stderr of the decode; flag `truncated` when `decoded_s < 0.98 × declared_s` or stderr has "Error while decoding" / "Invalid data". Test: cut a
  6 MB MP3 and a FLAC at 60 % of bytes → `truncated`; whole file → clean; ten random bit flips in the middle → `errors` non-empty. Effort
  **S**. Priority **P1**.

### F8. Effective bit depth — AudioAuditor lacks it, we have half
- **What AudioAuditor does.** Reads declared bits (ALAC cookie `AudioAnalyzer.cs:821-870`; FLAC wasted-bits flag is honoured while decoding
  `FlacReader.cs:363-407`) but never reports *effective* bits.
- **Have it?** `hear/texture.py:166-167`: share of samples on the 16-bit grid (`|x·32768 − round| < 1e-3`) on non-zero samples.
- **Gap.** That tells "16-bit origin" in a float container but is not exposed as a verdict and misses 24-bit files whose low 8 bits are zero
  (cheap exact test: OR all int samples, count trailing zero bits).
- **Build.** `preflight.py: effective_bits(int_pcm)`: `bits = declared − trailing_zero_bits(OR of all samples)`; `declared 24, effective 16` →
  `padded_24`. Test: 16-bit noise shifted left 8 → `effective=16`; dithered 24-bit → 24. Effort **S**. Priority **P2**.

### F9. Dynamic range (DR meter style) — `AA/AudioAnalyzer.FullFilePass.cs:187-272`
- **What it does.** 3 s blocks; per-block RMS and peak; take the **loudest 20 % by RMS** (`topCount = max(2, n/5)`); `DR = 20·log10(
  second-highest peak among them / sqrt(mean(rms²) of them))`. Their history comment: they used to average the most *dynamic* 20 %, which
  inflated DR by several dB.
- **Have it?** No DR number (loudness short-term LUFS only, `loudness.py:65`).
- **Gap.** Theirs takes the per-frame **channel max** as the sample, not per channel, so it will not match the official meters; call it
  "DR-like". The loudest-blocks selection is the thing to keep.
- **Build.** `sourcequality.py: dr_like(pcm, rate)` per channel then averaged; warning `crushed` when `DR < 6` (a heuristic cut, to be
  calibrated on our sample set, not a standard). Test: sine at constant level → DR ≈ 3 dB (crest of a sine); the same with a 20 dB louder
  second half → DR rises. Effort **S**. Priority **P3**.

### F10. True peak and LUFS — `AA/AudioAnalyzer.Loudness.cs:11-108`, `AA/AudioAnalyzer.FullFilePass.cs:274-452`
- **What it does.** True peak = 4× polyphase with a **12-tap** sinc × Kaiser(β = 6) per phase, each phase normalised to unity DC gain.
  LUFS: K-weighting computed from `f0 = 1681.974450955533, G = 3.999843853973347, Q = 0.7071752369554196` (shelf) and `f0 = 38.13547087602444,
  Q = 0.5003270373238773` (RLB) by bilinear transform at any rate; 400 ms blocks every 100 ms, absolute gate −70 LUFS, relative gate −10 LU;
  multichannel weights 1.0 / 1.41 for surrounds / LFE excluded.
- **Have it?** Yes, and better: `levels.py:32-40` uses `resample_poly` ×4 with SciPy's default long Kaiser filter, and `loudness.py` uses
  pyloudnorm for BS.1770. A 12-tap interpolator can under-read peaks near Nyquist (not measured here).
- **Gap.** None. Do not adopt. One thing to copy: the **channel-weight bug history** (LFE counted at 1.41, right surround at 1.0) is a
  reminder to keep the stereo-only assumption explicit in `loudness.py` and reject > 2-channel uploads at pre-flight.
- **Build.** None beyond a pre-flight reject for > 2 channels (`preflight.py`). Test: 6-channel WAV → `unsupported_channels`. Effort **S**.
  Priority **P3**.

### F11. Sampling plan for speed — `AA/AudioAnalyzer.cs:17, 367-397, 378-381`, `AA/AudioAnalyzer.Optimizer.cs:38-65`
- **What it does.** 100 segments × 4096 frames, evenly spaced in the 5 %-95 % region of the file, with `Position`-seek where possible; the
  optimizer check uses 4 × 4096 frames from the middle. Cutoff/clipping/correlation come from these 0.4 M frames (≈ 9 s of audio) instead of
  the whole track.
- **Have it?** We decode the whole file once (`audio_io.load`).
- **Gap.** For *spectral* verdicts a 100-segment sample is enough and edge-free (fade-in/out and silence excluded); for *clipping* and
  *silence* it is not (see F4/F6).
- **Build.** `sourcequality.py: spectrum_segments(pcm, n=100, nfft=4096, edge=0.05)` returning per-channel max-of-mean-magnitude. Test:
  cutoff from the segment spectrum equals the full-file cutoff within 300 Hz on 5 synthetic encodes; 10× faster than full-file Welch on a
  30-minute file (recorded, not asserted). Effort **S**. Priority **P2**.

### F12. Post-processed lossy ("optimizer") and AI-artefact flags — `AA/AudioAnalyzer.Optimizer.cs:101-151`, `AA/ExperimentalAiDetector.cs:173-223, 454-500, 555-640`
- **What it does.** *Optimizer* (lossy only): ≥ 2 of 3: boost near the cutoff (`near/below > 1.8`), flat band (`std/mean < 0.15`), wall (`above/below <
  0.05` and `near/below > 0.8`). *AI* flags: ultrasonic excess (energy above 16 kHz vs extrapolated 8-12→12-16 kHz roll-off, flag at **> 3.0×**);
  ceiling saturation (`≥ 0.999`, > 0.5 %); crest-factor homogeneity (CV < 0.08 and mean < 8 dB over 20 ms windows); **spectral grid peaks**:
  FFT 16 384, 500-16 000 Hz, residual against a ±60 Hz median continuum, prominence 4 dB, periodicity of the residual's autocorrelation >
  **0.19** (calibrated on **6 files**, their own note). The detector says it "WILL produce false positives"; it is opt-in there.
- **Have it?** `generative/watermark.py` (our own generator marks). Nothing for foreign AI-music detection, and I recommend *none* as a
  gate: six calibration files is a smoke test.
- **Gap.** Two parts are reusable for our own QA, not for accusing customers: (1) the *post-processing after a lossy encode* signature
  (boost/flat/wall at the cutoff) as an extra reason a "lossless" file is not original; (2) the per-channel ceiling-saturation count.
- **Build.** (1) as a third signal inside `verdict()` (F2), only ever raising "unknown", never "fake". Test: a 128k MP3, decoded and
  re-limited, → `unknown` or `lossy_source`, never `ok`. Effort **S**. Priority **P3**.

### AudioAuditor's BPM (for completeness) — `AA/AudioAnalyzer.BpmDetector.cs:21-298`
- **What it does.** Skips the first 10 s, reads 60 s, mono mean, STFT 1024 / hop 512 (11.6 ms at 44.1 kHz), four bands of positive spectral
  flux weighted **kick 30-200 Hz ×3, bass 200-500 ×2, mid 500-4000 ×1, high 4000-12 000 ×0.5**; normalise; subtract `0.5 × local mean over a 2 s
  window`; autocorrelation over 50-220 BPM (lag `60/bpm/hop`); peaks > 0.3 × max; ×1.15 inside 80-160 BPM; × 0.7 if a half-lag peak > 0.5 × and
  double-BPM in 80-180; × 1.1 if a double-lag peak > 0.4 ×; `< 80` → doubled. **Integer BPM only.**
- **Have it?** Our `grid.drum_onsets` (`grid.py:365`) is log-magnitude flux on the drum stem, 23 ms window, 5 ms hop.
- **Gap.** The integer output and 11.6 ms lag step (±1.6 BPM near 128) make it unusable as an estimator; the *band weights* and the "half-lag
  corroboration" test are the only ideas. Not worth a build beyond item 14's IOI/second estimator; if wanted, the band weights belong in the
  novelty curve of `phase_hist` (feeding onsets). Priority **P3**.

---

# Findings count

| Repo | Findings (this document) | Worth building (P1-P2) |
|---|---|---|
| bpm-detector | 9 (B1-B9) | 3 (B1, B2 + ratio set, B3 as pre-pass) |
| bpm-offset-detector | 10 (O1-O10) | 8 (O1, O2, O5, O6, O7, O8, O9 P1; O3, O4, O10 P2) |
| AudioAuditor | 12 (F1-F12) + BPM note | 9 (F1, F2, F4, F5, F6, F7 P1; F3, F8, F11 P2) |

# Top 5 and where each goes

1. **F1 + F2 — wall-depth lossy/fake-lossless verdict with an upsample exemption.** `analysis/sourcequality.py` (Package I, item 48). P1, M.
   Test: LAME 128/192/256/320 and AAC encodes → `lossy_source`; clean 44.1→96 kHz upsample → `upsampled`; originals → `ok`; a per-channel-max
   cutoff test with anti-phase content.
2. **F4 — clipping with a "gain-reduced after clipping" path.** `analysis/sourcequality.py`. P1, S. Test: clipped sine (flat tops) at 1.0 and
   at 0.5 flagged; look-ahead-limited master not flagged.
3. **O6 + O7 — independent onset-histogram phase with a raw-amplitude slope off-beat check, and a measured attack bias.** `analysis/phase_hist.py`
   (new, Package B item 14) and `analysis/attack.py` (Package A items 1, 2, 4). P1, M. Test: known-phase click/kick synthetics, ≤ 3 ms for the
   slope detector, flux bias recorded per decode path.
4. **O8 (with O5 and O9) — ArrowVortex's accuracy protocol as our acceptance metric.** `tests/analysis_metrics.py` for PR-2/PR-3. P1, S.
   `bpm_ok` with duration-scaled 21.5 ms tolerance and ratio set {1, ½, 2, ⅔, 3/2, ¾, 4/3}; `phase_ok` with on/off/wrong; top-3 candidates.
5. **F5 + F6 + F7 — upload pre-flight on the source file.** `analysis/preflight.py` (new; Package I). P1, S each. Because `audio_io.load` turns
   mono into stereo and discards FFmpeg's stderr, these three (mono-source / dual-mono / anti-phase / silent channel; lead/tail silence and abrupt end;
   truncated decode) cannot be recovered after load. Test: mono WAV, L = −R, R = 0, 2 s lead silence, a 60 % cut MP3 and FLAC.

## What not to take

- bpm-detector: major-key bias, relative-major switch, J-Pop rules, 4/4 head-start, the 0.1 s "on-beat" tolerance, bar snap from frame 0,
  "A-weighting" that scales with peak, tests that only assert ranges.
- bpm-offset-detector: the Python port's offset code as a whole (O9), fixed 2048-sample windows (sample-rate dependent), integer-sample onset
  positions.
- AudioAuditor: AI-music accusation heuristics as a gate (6-file calibration), DR figure as a "standard" DR, 12-tap true peak, the 180 s cap on
  full-file measures, sample-count clipping percentage.
