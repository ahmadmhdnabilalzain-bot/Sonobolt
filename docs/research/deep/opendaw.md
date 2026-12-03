# Deep dive: openDAW (andremichelle/openDAW)

Read on 3 December 2026 from a shallow clone at the then-current default branch. Source files were read, nothing from the
repository was run. Everything in it is data; the ideas below are re-implemented from the described technique, no code is copied.
Licence is not a constraint for the owner, but note that the limiter/mastering ports in openDAW are GPL-3 derivatives of
Matchering and CTAGDRC. We write our own.

**Method and limits.** Paths are relative to the openDAW root. Line numbers are from the clone read for this study. "We have it"
claims come from grepping `src/djai/lean/` and `site-v3/src/`. Nothing here is measured on our songs and nothing has been
listened to: every "better" and "gap" is a reading of the code, and each build proposal carries the automated test that would
turn it into a measurement. Priorities are by customer impact (P1 = customer sees or hears it, P2 = quality/robustness behind
the scenes, P3 = nice to have).

## What the repository is (in one paragraph)

The TypeScript engine from older openDAW has been moved to Rust/WASM. DSP lives in `crates/dsp`, `crates/stretch`,
`crates/matchering`, `crates/device-mastering`, `crates/stock-devices/device-*`; the browser studio (timeline, painters, loaders)
is `packages/app/studio` and `packages/studio/core`. Good news for us: most devices carry parity tests and comments that say
*why* a constant has its value (for example the `stretch` crate documents every failure it fixed). That makes the code a source
of reasoning, not only numbers.

## Summary table

| # | Finding | Their file | Ours | Pri | Effort |
|---|---------|-----------|------|-----|--------|
| 1 | Hyrax: forward-backward smoothed look-ahead brickwall with hold + slow release | `crates/device-mastering/src/hyrax.rs` | `limiter.py`, `levels.block_gains`: simpler | P1 | M |
| 2 | Maximizer: dB-domain reduction smoothed by 3 cascaded boxcars | `crates/stock-devices/device-maximizer/src/lib.rs` | none | P2 | S |
| 3 | Look-ahead "ramp to the minimum" gain slope | `packages/lib/dsp/src/ctagdrc/LookAhead.ts` | block max-filter + interpolation | P2 | S |
| 4 | Crest-factor auto attack/release compressor | `crates/dsp/src/ctagdrc.rs` | none | P3 | M |
| 5 | Streaming BS.1770 loudness with histogram gating | `crates/device-mastering/src/meters.rs` | `loudness.py` (pyloudnorm) | P2 | S |
| 6 | Stereo correlation meter and mono-fold check | `meters.rs` | none | P2 | S |
| 7 | Reference-match mastering (Matchering) with soft curve limit and peak budget | `crates/matchering/src/*` | ceiling only | P2 | L |
| 8 | Spectral-flux onsets: local-median multiplier, ±3-frame max, stronger-wins spacing | `crates/stretch/src/onset.rs` | `grid.drum_onsets` (same lineage) | P2 | S |
| 9 | Valley refinement: marker moved to the attack start | `onset.rs:67`, `transient-detection.ts:108` | none | P1 | S |
| 10 | Tempo by comb-weighted autocorrelation with a log-normal prior and an honest "unknown" | `crates/stretch/src/tempo.rs` | NN beat tracker only | P2 | M |
| 11 | Whole-bar snap of BPM | `tempo.rs:190` | `played_bpm` only | P2 | S |
| 12 | Peak pyramid: 3-octave stages, packed float16 min/max, `nearest()` | `packages/lib/fusion/src/peaks/` | two fixed levels | P1 | M |
| 13 | Painter continuity: min/max swap, 1 px floor, fractional carry | `PeaksPainter.ts` | none on site | P1 | S |
| 14 | Warp-marker mapping semantics + waveform drawn through warp | `warp.rs`, `AudioClipPainter.ts` | `stretch.warp` (audio only) | P3 | S |
| 15 | Tempo map with ramps, additive integration | `packages/studio/adapters/src/VaryingTempoMap.ts` | beat lists only | P2 | M |
| 16 | Crossfade law chosen by measured correlation (constant-power for any ρ) | `crates/stretch/src/voice.rs:18-31,306` | fixed raised-cosine | P2 | S |
| 17 | Transient-preserving granular time-stretch | `crates/stretch/src/{sequencer,tuning,voice}.rs` | Rubber Band only | P2 | L |
| 18 | Material classifier (drum loop vs pad) | `packages/lib/dsp/src/audio-material.ts` | none | P3 | S |
| 19 | Gain-reduction lane + meter ballistics | `device-maximizer`, `crates/dsp/src/meter.rs` | none | P2 | S |
| 20 | Sample loader: lease counts, generation counter, peaks resident / PCM lazy | `packages/studio/core/src/samples/DefaultSampleLoader.ts` | `<audio preload="none">` | P1 | S |
| 21 | Underrun detector: 1 s poll, 10 consecutive rises | `packages/studio/core/src/BufferUnderrunDetector.ts` | none | P2 | S |
| 22 | "Smart" grid: finest unit that is ≥16 px apart, bar-aware snapping | `Snapping.ts`, `TimeAxis.tsx`, `TimelineRange.ts` | none | P1 | S |
| 23 | Low-band analyser: 64 bins below ~375 Hz via decimation | `crates/dsp/src/low_band_analyser.rs` | none | P3 | S |
| 24 | Groove curves: Möbius shuffle, power/S warps | `crates/dsp/src/groove.rs` | none | P3 | S |

Items we already do better, or equal, are collected at the end ("Where we are ahead").

---

## Limiters and dynamics (engine devices)

### 1. Hyrax look-ahead brickwall — `crates/device-mastering/src/hyrax.rs:9-155`
**What it does.** Port of Matchering's limiter made streaming. Per sample, the "hard clip" need is `1 − threshold/peak` where
`peak = max(|L|,|R|, threshold)` (line 111-113). A sliding **maximum** over the attack window (1 ms, odd length, `radius = attack−1`) is
taken with a monotonic queue (lines 19-38). That is smoothed by a one-pole filter with coefficient `exp(−2/attack)` **forwards
(streaming) and backwards** (the backward pass is evaluated over 16 attack lengths of look-ahead, where its remainder is below
1e-13; lines 11, 84-85, 137-155). A second branch holds the maximum for 1 ms then runs it through a 1-pole Butterworth at 7 Hz
(hold filter) and a second at `800/3000` Hz-equivalent (release time about 3 s, line 14-17, 41-45). Final gain is
`1 − max(hard_clip, backward-smoothed, release_gain)`. Latency = radius + 16·attack (about 17 ms at 1 ms attack). Ceiling range
−6…0 dBFS (`device-mastering/src/lib.rs:60`).
**Why it matters.** The attack is a smooth, symmetric bell (designed not to overshoot; not verified here) (smooth in and out, which keeps transients uncrushed), and the long release is
program dependent: dense passages recover slowly, isolated peaks recover through the hold filter quickly. It is exactly the
"clean transients, no clipping" behaviour the product claims.
**Ours.** `limiter.py:17` (`gain_curve`): block-max over 32-frame blocks, ±5 ms max-filter, instant attack, exponential release
80 ms, linear interpolation between blocks then a hard correction. `levels.py:73` (`block_gains`): same with 3 ms / 120 ms.
Gain moves with a corner at each peak (instant attack = a gain step per event); the product offers release only.
`gainride.py` is a long dip (10 s) and stays separate and, for the −6 dBTP rule, better placed. Theirs is better for **local** peak control.
**Build.** `src/djai/lean/hyrax.py`: offline NumPy version using `maximum_filter1d` for the sliding max, `scipy.signal.lfilter` on a
reversed copy for the backward pass (we have the whole file, so no truncation approximation is needed), `sosfilt` for the two
Butterworth stages, 4×-oversampled true-peak need as the input (reuse `levels._chunk_tp`). Expose `limit(pcm, ceiling_dbtp, rate)`
returning gain curve and stats like the existing `levels.master_limit`. Keep gainride as primary; use hyrax as the final clamp
instead of `block_gains`.
**Test.** (a) Synthetic: noise + 8 kick impulses +9 dB over ceiling → output 4×-oversampled TP ≤ ceiling, gain curve has no step
larger than 0.5 dB per sample (continuity), gain returns to 1.0 within 4 s after last peak. (b) Transient fixture: ratio of 10–90 %
rise time of a kick after/before ≤ 1.15. (c) Property: silence in = silence out; sub-ceiling signal untouched bit-for-bit.
**Effort** M. **Priority** P1.

### 2. Maximizer reduction smoothing — `crates/stock-devices/device-maximizer/src/lib.rs:36-46, 200-240`
**What it does.** Input peak (max of |L|,|R|) goes through a **peak-hold window** of look-ahead length (5 ms, monotonic queue,
lines 48-86) then a one-pole release envelope (200 ms: `peak + k(env−peak)`, `k = exp(−1/(sr·0.2))`). Reduction in dB is
`min(0, threshold − 20log10(env))`; it passes **three cascaded moving averages** each `look_ahead/3` long, so the combined ramp spans
exactly the look-ahead and arrives before the peak. The signal is delayed by 5 ms, gain applied, output hard-clamped to ±1 as a
safety only. A fixed `−0.001 dB` headroom is added. Threshold is ramped over 10 ms, and a look-ahead on/off toggle is crossfaded
over 15 ms (lines 39-41) instead of switching.
**Ours.** Nothing smooths the attack shape. `limiter.gain_curve` interpolates between 32-sample blocks, which also gives a bounded
slope but without a defined time constant.
**Build.** `limiter.py: smooth_reduction_db(red_db, lookahead_samples)` = three `uniform_filter1d` passes in the dB domain,
used as an alternative attack shape inside #1's offline branch (or alone for the quick "song to set level" limiter, which today
interpolates blocks). **Test.** Step input of −6 dB: reduction reaches −6 dB exactly at the peak sample and not earlier than
`lookahead`; gain slope never exceeds `6/lookahead` dB per sample. **Effort** S. **Priority** P2.

### 3. Look-ahead "ramp to the minimum" — `packages/lib/dsp/src/ctagdrc/LookAhead.ts:41-74` (Rust: `crates/dsp/src/ctagdrc.rs:353`)
**What it does.** Rudrich's trick: walk **backwards** from the newest sample of the gain-reduction signal; whenever a sample is
deeper than the running ramp value, replace it by the ramp (slope = reduction/delay per sample, so each reduction is reached
exactly at the event after exactly `delay` samples), and stop when the ramp has fully fitted. Result: the shortest linear
attack that satisfies every event, O(n), with state carried across blocks.
**Ours.** Not present. `block_gains` uses max-filter of the *peaks* (which makes a window-wide flat bottom, then a hard release).
**Build.** Offline equivalent in `limiter.py`: `ramp_envelope(gr_db, delay)` = erosion by a linear structuring function,
`out[i] = min_j (gr[j] + slope·|i−j|)` for `j ≥ i` within the window, done with a backward pass and a forward pass (distance transform
style). **Test.** Compare with brute-force O(n·delay) on random data (identical to 1e-9); the output is ≤ input everywhere and
equals it at local minima. **Effort** S. **Priority** P2 (alternative or companion to #2).

### 4. Crest-factor auto attack/release — `packages/lib/dsp/src/ctagdrc/CrestFactor.ts:5-62`, `GainComputer.ts:32-41`, `crates/dsp/src/ctagdrc.rs:132-170`
**What it does.** Squared peak and squared RMS followers share α = `exp(−1/(sr·0.2))` (200 ms); `c = peak²/rms²`. Auto attack =
`2·(0.08/c)`, auto release = `2·(1.0/c) − attack`, averaged per block and smoothed. Peaky material gets fast attack and short
release; dense material slow. Level detector is a branched one-pole (attack coefficient when rising in the dB domain). Static
curve: threshold, ratio (≥23.9 treated as ∞), soft knee as a quadratic `0.5·slope·(over + knee/2)²/knee` inside the knee.
**Ours.** No compressor in `src/djai/lean/` outside generative presets. There is no program-dependent dynamics step.
**Build.** `lean/dynamics.py: Compressor` (offline, per stem): used for vocal-over-instrument levelling in stem packs and as a
"tame" step before the limiter on dense songs. **Test.** Fixture of kick-only loop and pad: auto release for the pad ≥ 3× that for
the kick; gain reduction exactly 0 below the knee; ratio ∞ clamps output to threshold. **Effort** M. **Priority** P3.

### 5. Streaming loudness with histogram gating — `crates/device-mastering/src/meters.rs:5-138`
**What it does.** BS.1770 with any-rate K-weighting (high shelf 1681.97 Hz, +3.99984 dB, Q 0.70718; high-pass 38.1355 Hz, Q 0.50033; lines 20-39),
100 ms blocks, 400 ms gating blocks via the last 4 blocks (75 % overlap), a **1000-bin histogram of 0.1 LU from −70 LUFS** holding
count and energy sum, absolute gate −70, relative gate −10 LU, short-term over 30 blocks (3 s). Memory never grows.
**Ours.** `loudness.py:23` uses `pyloudnorm` for integrated (heavy dep), `k_weight` for short-term, ungated, time series
(`short_term_lufs`, line 65). No gating for the series, no bounded-memory streaming meter.
**Build.** `loudness.py: class StreamingLoudness` with `process(block)`, `momentary()`, `short_term()`, `integrated()`; also used to
emit a momentary-LUFS lane into the waveform JSON. **Test.** Within 0.05 LU of `pyloudnorm` on five fixtures (sine, noise, music-like
bursts, 10-min silence+tone, stereo with silence in one channel), at 44.1/48 kHz; memory constant over a 1 h synthetic stream.
**Effort** S. **Priority** P2.

### 6. Stereo correlation / mono-fold check — `meters.rs:140-174`
**What it does.** `Σ LR`, `Σ LL`, `Σ RR` with a 0.3 s one-pole; `value = LR/√(LL·RR)`, 0 for silence. The device also folds to mono
after the meters (`device-mastering/src/lib.rs:369`) so the user can listen for phase problems.
**Ours.** None. Our renders overlap two songs (and stem-pack stems) where anti-phase can occur; nothing reports it.
**Build.** `levels.py: correlation_series(pcm, rate)` and `mono_fold_peak_db(pcm)` (does the sum exceed the ceiling when folded?),
exported in `mix/report.py`. **Test.** L=R → +1; L=−R → −1; independent noise → |ρ| < 0.1; pure side content flagged by mono-fold
peak dropping ≥ 20 dB. **Effort** S. **Priority** P2.

### 7. Reference-match mastering — `crates/matchering/src/{analysis,levels,frequencies,profiles,config}.rs`
**What it does.**
- Split the audio into ≤15 s pieces (`levels.rs:43`), keep pieces whose RMS ≥ the RMS of all piece RMSes, use their RMS as
  `match_rms` (`levels.rs:58`). Static gain = reference_rms/target_rms. Four RMS correction passes recompute loudness **after
  clipping at ±1** (`analysis.rs:86-89`).
- Average magnitude spectrum of mid and side separately on non-overlapping 4096-FFT frames of those pieces (`frequencies.rs:14`).
- Curve = reference/target per bin → cubic-spline to a log-frequency grid (oversampling 4) → **LOWESS** (frac 0.0375, 0 iterations)
  → back (`frequencies.rs:47`, `config.rs:12,18-20`). Then a 4096-tap linear-phase FIR (irfft, centred, Hann; `frequencies.rs:65`).
- openDAW additions (`config.rs:15-17`): curves soft-limited by `tanh` to **±9 dB** (a narrow mix would otherwise get +40 dB of side),
  and a **peak budget**: the gain is capped so matched peaks pass the limiter threshold by at most **2 dB**.
- **Built-in profiles** (`profiles.rs:24-70`) are designed, not recorded: spectral tilt −4.5/−5.5/−4/−4.5 dB per octave about 1 kHz, a
  30 Hz 4th-order low cut and 16 kHz 8th-order high cut, Gaussian bumps in log-frequency (e.g. +3 dB at 70 Hz, +1.5 dB at 3 kHz),
  side level offset −14→−7 dB (log ramp 200 Hz→2 kHz), target RMS −14 or −12 dBFS. Imprinted onto deterministic noise and passed
  through the same analysis, so a profile is exactly what analysing audio with that spectrum would yield.
- Runtime device applies curves as mid/side FIRs (`device-mastering/src/lib.rs:75-106`, taps 4096 scaled by octave of sample rate,
  max 16384), with `amount` blend of dry delayed to FIR centre (`lib.rs:312-350`).
**Ours.** `levels.py` sets a ceiling and a per-song peak trim (-3 dBTP); `energy.py` / `loudness.py` measure. There is no tonal
or loudness targeting; a quiet recording is lifted only to the set loudness (`levels.MAX_LIFT_DB`).
**Gap and use.** The customer-visible product "mastered to −6 dBTP, no clipping" can add "match to my reference" or "club / streaming
target" as an option, and the **peak budget** idea is directly useful to us: *refuse to push gain reduction beyond a stated amount and report it* rather than crush.
**Build.** `lean/matchmaster.py` (SciPy: `welch`-like frames, `scipy.interpolate.CubicSpline`, `statsmodels`-free lowess via
`scipy.signal.savgol_filter` on log grid, FIR via `irfft`). Start with the four designed profiles as data (own constants), then the
reference-audio path. **Test.** Pink-noise target matched to a profile → octave-band levels within ±1.5 dB of the profile after
match; output TP ≤ ceiling; ±9 dB curve limit respected; deterministic (same input, same bytes). **Effort** L. **Priority** P2.

---

## Analysis (beat grid, onsets, tempo)

### 8. Spectral-flux onsets — `crates/stretch/src/onset.rs:24-137`
**What it does.** STFT 1024/hop 128 (Hann), magnitude `ln(1+100·m)`, half-wave rectified difference summed over bins. Threshold =
`1.3 × local median(±0.35 s) + 0.01 × global max`. A pick must also be the **maximum within ±3 frames**. Minimum separation 50 ms
with **stronger-wins** replacement (compares flux/threshold). Result also carries *exceedance* = flux/threshold, later mapped to
a 0–1 strength with a knee at 4 (`analyzer.rs`).
**Ours.** `grid.py:365` (`drum_onsets`): same log1p(100·) flux, 23 ms window, 5 ms hop, 1 s median + `0.3·std`, local-max over 50 ms.
We already have the lineage. Differences: theirs scales the median (multiplicative; follows loud and quiet passages equally), has
global-max floor, and a stronger-wins spacing step; ours adds `0.3·std` (global, so a loud chorus raises the quiet verse threshold).
**Build.** Option in `drum_onsets(threshold="median_mult")` plus exceedance as returned strength; do not replace until a measurement
(F1 vs hand marks in the existing grid test corpus) says so. **Test.** Fixture with a quiet 4-bar section 30 dB under a loud one:
detected-onset recall in the quiet part ≥ 0.9 with multiplicative threshold vs measured baseline. **Effort** S. **Priority** P2.

### 9. Attack-start (valley) refinement — `onset.rs:67-88`, `packages/lib/dsp/src/transient-detection.ts:108-150`
**What it does.** A flux pick lands where the *frame* peaks, which is after the attack begins. Search back (`fft_size/2` samples)
for the local minimum of a **1 ms RMS** (`rms_window = max(8, 0.001·sr)`, step half a window) and put the marker there. The older
TS version does the same with a 6 ms RMS and a stop rule: scan back from the candidate up to 20 ms, never earlier than 20 % of the
gap to the previous marker, and stop when the RMS drops below **0.66 × the candidate's RMS**. Markers closer than 10 ms collapse.
**Ours.** `drum_onsets` returns `(peaks*hop + n_fft/2)/rate`: a frame-centre time, 10–25 ms late of the true attack. Grid phase
and kick alignment (`mix/align.py`, `grid.kick_strength`) work around it with windows.
**Build.** `grid.py: refine_to_attack(x, rate, times, back_s=0.012, rms_s=0.001)`; use for kick onsets in `refine_grid` and for
cue/section marker placement on the waveform (customer sees the marker on the transient, not 20 ms late). **Test.** Synthetic
kicks with known start (fade-in 1 ms) at jittered positions: median absolute error ≤ 1.5 ms vs ≥ 10 ms unrefined. **Effort** S.
**Priority** P1.

### 10. Tempo by comb-weighted autocorrelation with honest "unknown" — `crates/stretch/src/tempo.rs:20-310`
**What it does.** From the onset function: detrend by moving mean (±0.5 s), half-wave rectify, Gaussian-smooth σ = 1.5 frames,
standardise (so it is a correlation). Autocorrelation normalised by overlap. Score per candidate lag = weighted average of the ACF at
multiples 1…8, weights `1/k²` (not `1/k`), normalised by the weight sum, at least 4 terms, times a **log-normal prior** centred
120 BPM with width 0.9 octaves (`tempo_prior`, line 167). Parabolic refinement of the best lag. Search 70–200 BPM. Returns
`None` when: shorter than 1.5 s, onset-function peak (log-flux) < 40, or ACF at the winner < 0.20. Only 60 s analysed.
The comments explain the reasons (3 comb terms cannot tell a beat from a dotted beat when kick on 1 and 3; octave errors are benign, 3/2 errors are not).
**Ours.** `grid.py` runs a neural beat tracker (`estimate_beats`) followed by `dominant_period`, `comb_fit`, `clean_beats`. We have no
independent second opinion and no explicit "no pulse" answer for stems or a-cappella inputs.
**Build.** `lean/tempo_check.py: estimate(mono, rate) -> {bpm, correlation} | None`, compared against the NN grid in
`analyze.py`: if they disagree by more than 2 % and not by an octave, mark the grid as low confidence (the site then shows no
BPM claim). **Test.** Synthetic drum loops at 90/120/128/174 BPM within 0.05 BPM or an exact power-of-two multiple; pad, hiss,
silence, 0.5 s clip → `None`; 40 dB quieter loop still detected (their test, `tempo.rs:~395`). **Effort** M. **Priority** P2.

### 11. Whole-bar BPM snap — `tempo.rs:190-198`
**What it does.** `bars = duration·bpm/240`; if `|bars − round| ≤ 0.05` (an **absolute** error in bars, so a long file with drift is
refused) and the implied tempo is within 5 %, replace bpm by `round·240/duration`. Turns 127.94 into the 128 the loop was cut at.
**Ours.** `grid.played_bpm` (line 842) computes the played tempo from bar frames. There is no rule for loop-like exports.
**Build.** `lean/loops.py: snap_loop_bpm`, used when exporting stem-pack loops and DJ intros: output exact sample length = whole
bars. **Test.** 4-bar loop at 127 BPM cut to 4 bars (rounded to samples) → returns 127.000 ± 0.001; 4.37-bar clip unchanged.
**Effort** S. **Priority** P2.

### 15. Tempo map with ramps — `packages/studio/adapters/src/VaryingTempoMap.ts:1-140`, `packages/lib/dsp/src/tempo.ts`
**What it does.** One interface: `getTempoAt`, `ppqnToSeconds`, `secondsToPPQN`, `intervalToSeconds`, `intervalToPPQN`. The varying
implementation treats tempo as a **step function sampled at a fixed grid** (cell origin), so integration is **additive**
(`∫a→c = ∫a→b + ∫b→c` for any b) and cursors can advance in recurrences `v = m·v + q` for linear and curve segments (closed form
from `Curve.coefficients`). Interpolation per segment: none / linear / curve slope. One timeline for editor, engine and follow
mode (`app/studio/src/follow/FollowMath.ts:19`: playback wraps at loop end only if it started before it).
**Ours.** Grids are beat-time lists (`Grid`); beat↔seconds is lookup/interp. Tempo ramps in transitions live in `mix/tempo.py`
as per-bar scales.
**Build.** `lean/tempomap.py: TempoMap` built from (beat, bpm) breakpoints with linear/curve segments and from a `Grid`; exported
into the waveform JSON as breakpoints so the site converts time↔bar with the same code (JS twin tested against the Python on shared fixtures).
**Test.** Additivity at random splits (≤1e-9 s); round-trip `secondsToPPQN(ppqnToSeconds(x)) = x`; matches numeric integration of the
BPM curve within 1 µs; JS and Python agree on 1000 random points. **Effort** M. **Priority** P2.

### 23. Low-band analyser — `crates/dsp/src/low_band_analyser.rs:1-61`
**What it does.** For fine resolution below ~375 Hz without a huge FFT: sum L+R (and L−R) → 4-section low-pass at `0.25/decim`
(normalised), decimate by `2^round(log2(sr/6000))` to ~6 kHz, 1024-point Blackman FFT every 1024 *input* samples, keep 64 bins (5.86 Hz
per bin at 6 kHz). Main analyser: Blackman 0.42323/0.49755/0.07922, 512 bins, max-or-decay with decay 0.90 armed by the consumer.
**Ours.** None. `mix/keyclash.py` handles key; there is no bass-overlap measure in transitions.
**Build.** `lean/lowband.py` returning a bass spectrum per bar; use in transition planning ("both songs have energy at 40–80 Hz in the
overlap: swap bass") and as a thin extra lane on the site. **Test.** 60 Hz sine peaks in bin round(60/5.86) at 44.1/48/96 kHz;
tones above the band (5.75–6.25 kHz, 11.9 kHz, 18 kHz) read < −80 dB in the shown range (their own test, `low_band_analyser.rs:~115`).
**Effort** S. **Priority** P3.

---

## Waveform and peaks on the customer site

### 12. Peak pyramid — `packages/lib/fusion/src/peaks/Peaks.ts:22-90`, `SamplePeakWorker.ts:18-86`
**What it does.** Each file gets several stages. `findBestFit(numFrames, width=1200)` takes `ratio = frames/1200`, `maxShift = floor(log2 ratio)`
and creates `floor(maxShift/3)` stages at shifts 3, 6, 9, … (so 8, 64, 512, … samples per peak: **each stage 8× coarser**). A single
pass over the samples builds the finest level by bit-mask boundaries and merges upward by min/max, no second read. Each peak is
**two float16 packed in one int32** (min in the low half, max in the high; `SamplePeakWorker.ts:88-92`), so a stage of N peaks per channel is 4N bytes.
`nearest(unitsPerPixel)` picks the stage with the largest shift ≤ `floor(log2(unitsPerPixel))`. Binary header "PEAKS", stage table
(offset, count, shift), per-channel Int32 arrays, frames, channels: ready to be fetched as one file.
**Ours.** `waveform.py:100`: two levels (overview 1200 columns and detail 150 columns/s ≈ 6.7 ms) with 3 bands × (RMS, peak), uint8
quantised with a perceptual exponent (6 B/column, ~220 kB per 4 min). The detail level limits zoom (finest 6.7 ms ≈ 290 samples); the
site's current picture (`site-v3/src/app/world/peaks.js`) is 25 ms / 40 Hz in the browser.
**Gap.** No ladder between 1200 columns and 150/s, no coarser-than-overview, and the detail file is fetched whole.
**Build.** `waveform.py`: replace named levels by a ladder `cols_per_s = 150, 150/8, …` derived by **merging** (max of peaks, mean of
square for RMS) from the finest; emit one binary file per track (header + stage table + uint8 data, like theirs) and let the site
fetch only stages it draws, via HTTP range or per-stage files. Keep the 3-band uint8 format. **Test.** Merge consistency: every
coarse peak equals the max of its 8 children (exact), RMS within 1/255 quantisation; file size ≤ 1.15× today's detail only; a
Node test: for 50 zoom values the chosen stage always has ≥ 1 column per pixel. **Effort** M. **Priority** P1.

### 13. Painter continuity — `packages/lib/fusion/src/peaks/PeaksPainter.ts:16-55`
**What it does.** For each pixel column, consume the peaks that fall in `[from, from+peaksEachPixel)` into a running (min,max). After a
column that consumed peaks it **swaps min and max** so the next column starts from the previous extreme: adjacent columns always
overlap and no gap or "dotted" look appears when zoomed out. Bar height is at least **1 px** (`ry1 === ry0 ? 1 : ry1−ry0`); the
fractional pixel offset `x0 − floor(x0)` is carried into the start index so zoom/pan is stable, with `Math.floor` on both bounds.
**Ours.** Customer site draws in WebGL lanes (`site-v3/src/app/world/lanes.js`: one data-texture row, 1024 columns). A 2D-canvas
waveform for the player view (clear, zoomable, with section markers) does not exist.
**Build.** `site-v3/src/app/player/waveform.js` implementing the same loop for three bands (stacked), `devicePixelRatio` aware.
**Test.** Node test with a canvas stub: for random peak arrays and widths, consecutive recorded rectangles overlap or touch
(no vertical gap > 0), min height 1 px, total columns = width, deterministic output for a given (stage, offset, zoom). **Effort** S.
**Priority** P1.

### 14. Warp mapping and warped waveform — `crates/stretch/src/warp.rs:5-38`, `packages/app/studio/src/ui/timeline/tracks/audio-unit/clips/painter/AudioClipPainter.ts:33-63`
**What it does.** A warp table is a sorted list of (content ppqn, source seconds). `ppqn_to_seconds` interpolates inside the bracketing
segment with **exclusive end** (returns none at the last marker); `seconds_to_ppqn` clamps to the last position past the end and
0 before the start. The painter walks segments between markers, mapping every pixel/ray to a source time, then to a peak index of the
best stage. The comment: "the engine and the TS editor agree on this exact math — do not improve without a parity test".
**Ours.** `stretch.warp` (line 61) warps audio; there is no exported table for the site.
**Build.** Emit `warp: [[beat, source_s], …]` in the waveform JSON for songs whose played audio is warped (Intros, tempo-matched
mix decks); the site converts playhead ↔ source time and draws the **source** waveform through it. **Test.** Same cases as theirs
(midpoint, end exclusive, clamp, before-start) in Python and JS; playhead mapping round-trips. **Effort** S. **Priority** P3.

### 22. "Smart" grid and bar-aware snapping — `packages/app/studio/src/ui/timeline/Snapping.ts:23, 129-160`, `TimeAxis.tsx:42-62`, `TimelineRange.ts:74-86`
**What it does.** The Smart unit starts at 1/128 note and doubles until the spacing ≥ **16 px** (`SMART_MIN_PIXEL`), with the
doubling logic below beat level and the bar length (signature-aware) above it. Ruler draws bar numbers and `bar•beat` labels; counts
bars from 1 by default (preference). Snapping uses the signature track so floor/round/ceil go to real bar starts when the unit equals
the bar length. `zoomRange(min, max, padding=32)` fits an interval with 32 px padding and clamps at 0.
**Ours.** Not on site. Sections and downbeats exist in the analysis (`sections.py`, `grid.bar_frames`).
**Build.** `site-v3/src/app/player/timeaxis.js`: given `pxPerSecond` and the bar list (variable bar lengths from the grid, so tempo-
varying songs stay correct) choose subdivision = coarsest of {bar×16 … bar … beat … 1/8} with ≥16 px; labels `bar•beat`; section markers
snap to the nearest downbeat. **Test.** Table-driven: pxPerBar → chosen unit; label format; marker at 61.3 s snaps to the downbeat
within half a bar; zoom-to-section yields a 32 px margin. **Effort** S. **Priority** P1.

### 19. Gain-reduction lane and meter ballistics — `device-maximizer/src/lib.rs:136-141, 250-258`, `crates/dsp/src/meter.rs:9-11, 89-110`
**What it does.** The Maximizer publishes the **min-held reduction** per block and a peak/RMS meter: 250 ms peak decay applied as
`base^blockLength`, 300 ms RMS window held as per-128-frame bucket means (rate-correct, 2 KB per channel).
**Ours.** Limiter stats only as a total (`max_gain_reduction_db`, `fraction_limited`).
**Build.** The limiter (#1) writes a 25 ms min-gain lane (uint8 in dB 0…−24); the site draws it as a thin strip under the waveform
("where the master worked"). Also gives the owner an automated check of "clean transients": lane maximum ≤ the claimed limit.
**Test.** Lane equals `min(g)` per 25 ms of the applied gain exactly; quantisation error ≤ 0.1 dB; monotone for a ramp.
**Effort** S. **Priority** P2.

---

## Streaming playback (site)

### 20. Loader lifecycle — `packages/studio/core/src/samples/DefaultSampleLoader.ts:1-120`
**What it does.** A loader has states progress / loaded / error; **peaks and info stay resident** while the audio frames are leased:
`acquire()` returns a lease and increments a counter; when the last lease ends, the frames are dropped (weak references let a
just-released buffer be found again until collected); a **generation counter** stops a read that started before an `invalidate()`
from writing its result. Subscribers added after completion are called immediately.
**Ours.** `site-v3`: the player is `<audio controls preload="none" src=…>` (`create.js:393`) and the waveform is decoded locally from the
customer's own file (`peaks.js`). No ordering protection when switching tracks quickly; no shared peaks cache.
**Build.** `site-v3/src/app/player/track-loader.js`: `waveform(id)` (small JSON/binary, fetched first, cached), `audio(id)` (lazy, leased),
generation guard on every async hand-off. **Test.** Node test with a fake fetch resolving out of order: user selects A then B, A's
response arrives last → UI shows B; two quick play/stop cycles do not leak leases; error then retry works. **Effort** S. **Priority** P1.

### 21. Underrun detector — `packages/studio/core/src/BufferUnderrunDetector.ts:6-50`
**What it does.** While playing, poll an underrun counter once per second; **10 consecutive polls with an increase** → stop playback
and say so (setting-controlled). Resets on any poll without increase.
**Ours.** Nothing; a stalled stream shows only the browser's spinner.
**Build.** `site-v3/src/app/player/health.js` counting `waiting`/`stalled` events per second; after 10 consecutive rising seconds,
step down to a lower-rate rendition if the engine publishes one (an Opus/AAC at 128 kbps), else pause with a message. Pair with a
second rendition from the engine: the encoder correction against the decoded file already exists (`gainride.plan_encoder_correction`).
**Test.** Fake clock + fake media element: 9 rising seconds then one flat → no action; 10 rising → action once; resets after. **Effort** S.
**Priority** P2.

---

## Transitions, stretch, and generated rhythm (engine)

### 16. Crossfade law by measured correlation — `crates/stretch/src/voice.rs:18-31, 50-52, 306-312`, `tuning.rs:12-13`
**What it does.** The comment states the rule: crossfading two **different** segments (uncorrelated) wants **equal-power**
(`sin(a·π/2)`); a correlation-aligned splice is phase-coherent and must be **linear** or it bumps +3 dB. The refined form takes a
measured splice correlation ρ and normalises gains `(a,b)` by `√(a² + b² + 2ρab)`, which gives exactly constant power for that ρ
(ρ = 1 linear, ρ = 0 equal-power).
**Ours.** `stretch.py:86` uses a 256-frame raised cosine (that is linear in amplitude, right only for correlated splices);
`mix/overlap.py` and `mix/seams.py` use cosine curves with level checks after the fact (`overlap.py:126-130`).
**Build.** `mix/fades.py: constant_power_crossfade(a, b, ρ)` with ρ = normalised correlation over the overlap; use in stretch chunk
joins (ρ high) and song-to-song overlaps (ρ low). **Test.** Two independent noises: RMS across the fade within ±0.3 dB of the
unfaded RMS; identical signals: amplitude flat within ±0.05 dB; ρ = 0.5 intermediate. **Effort** S. **Priority** P2.

### 17. Transient-preserving granular stretch — `crates/stretch/src/sequencer.rs`, `tuning.rs:5-87`, `voice.rs`, `analyzer.rs:1-60`
**What it does.** For percussive material, cut at onsets and play each segment **at original speed** (no smearing of the attack),
filling extra time by repeating/ping-ponging a loop inside the segment, or skipping when the output is shorter. Details worth keeping:
voice fade 20 ms base, strong onset → 5 ms, weak → up to 60 ms, **capped at 40 % of the segment**; loop margins 10 ms start / 20 ms end;
loop fades 10–80 ms by harmonicity; loop points chosen **pitch-synchronously** from a YIN period (threshold 0.15, 40–2000 Hz, attack
skipped 10 ms) when harmonicity ≥ 0.5; **weak boundaries** (onset strength < 0.15) *continue* the playing voice instead of
crossfading into a new one ("every avoided crossfade is an avoided audible grain start"); *read-through* when the fill factor < 1.12
(mild stretch: one wrap right next to a boundary is a double disturbance, so read ahead instead); chatter thinning (a weak marker
within 150 ms that continues the previous pitch within 5 % is the same note). Constants are marked DRAFT and tuned with a lab
harness.
**Ours.** `stretch.py:34, 61`: Rubber Band over every chunk with 256-frame crossfade between chunks.
**Gap.** Unknown without measurement; hypothesis: for the **drums stem** at ratios beyond ±3 %, granular beats a phase vocoder on
transient smear. We have stems, so we can route: drums → granular, everything else → Rubber Band.
**Build.** `lean/granular.py` (NumPy): onsets from #8 + #9, segment table, `Once` / `Repeat` fills, constant-power joins from #16.
Behind a flag in `mix/deck.py` until measured. **Test.** On a synthetic kick/snare loop slowed 8 %: kick attack 10–90 % rise time
within ±1 ms of the original (Rubber Band baseline measured on the same file), output length exact in samples, no discontinuity
> 0.2 of the local RMS at joins. **Effort** L. **Priority** P2.

### 18. Material classifier — `packages/lib/dsp/src/audio-material.ts:5-60`, `crates/stretch/src/analyzer.rs`
**What it does.** Per file: onset density, mean/median strength, harmonicity (spectral flatness), pitched fraction, percussive fraction,
beat regularity, RMS, and a logistic **drumLoopProbability** with weights bias −4, density 1.5, strength 1.0, **inharmonicity 8.0**,
regularity 1.0; references: density 4 onsets/s, strong attack 0.6, noisy harmonicity 0.4; silence floor RMS 0.001 (−60 dBFS). Labelled
heuristic; `pitchedFraction` is deliberately unweighted, because it did not separate the classes (17 % vs 19 %).
**Ours.** None. `genre.py` is a tagger, not a stretch router.
**Build.** `lean/material.py: classify(stem)` on the drums/other stems, used to choose #17 vs Rubber Band per stem, reported as
"heuristic, not a probability". **Test.** Synthetic drum loop → > 0.8, sustained two-sine pad → < 0.2, silence → none. **Effort** S.
**Priority** P3.

### 24. Groove curves — `crates/dsp/src/groove.rs:1-90`
**What it does.** A groove warps one cell [0,1] onto itself: power curve `1−(1−x)^4`, S-curve (same exponent, mirrored), or a table;
weight `|2·amount−1|` capped 0.98; `amount < 0.5` uses the **inverse** by 52-step bisection (so 0 % and 100 % are mirrors and 50 %
straight). Shuffle is a **Möbius ease** `x·h/((2h−1)(x−1)+h)` with h = 0.5 as identity.
**Ours.** `fills.py` and `generative/` produce hits on a straight grid.
**Build.** `lean/groove.py` for swing on generated drum fills and Intros; also a measured "swing %" of a song from onset offsets inside
its beat grid (informational on the site). **Test.** h = 0.5 identity; monotone for all amounts; inverse(forward(x)) = x within 1e-9.
**Effort** S. **Priority** P3.

---

## Where we are ahead (checked)

- **True peak.** `levels.py:32-57` measures 4×-oversampled true peak on the decoded signal and verifies after limiting; openDAW's
  limiters (`simple_limiter.rs`, hyrax) act on **sample peak** and its manual says the Maximizer "may exceed" without look-ahead. Our
  encoder-aware correction (`gainride.plan_encoder_correction`, line 177) has no counterpart in openDAW's Opus export
  (`packages/studio/core/src/OpusEncoder.ts:20-60`: 48 kHz, 48000-frame blocks, at most 4 queued blocks for back-pressure, VBR/CBR, music
  signal) — worth copying only the back-pressure idea if we encode in the browser.
- **Onset flux** (#8): already the same family.
- **Gain ride over seconds** (`gainride.py`): the owner's rule "gradual dip, no limiter" has no equivalent in openDAW.
- **Stem alignment / sum check** (`analyze.py:41-108`): they render stems in one pass (`OfflineEngineRenderer.ts:59-64`) so alignment is
  not an issue for them; for us it is handled.
- **Oversampling.** Their halfband resampler (`crates/dsp/src/resampler.rs:10-34`, 31 taps, 2/4/8×, the polyphase table is silently truncated
  to 12/11 taps in the TS original and replicated) is lighter than our `resample_poly`, not better; no change.
- **Waveform bands.** Our 3-band RMS+peak at 150 columns/s (`waveform.py`) carries more than their mono min/max float16; the pyramid
  idea (#12) is what we lack, not the content.

## Top 5 to build first

1. **#1 Hyrax-style limiter** (`src/djai/lean/hyrax.py`, replaces `block_gains` as the final clamp, with #2/#3 as shape options).
   Directly serves "clean transients, no clipping" and is testable by TP, slope and rise-time checks.
2. **#12 + #13 Peak pyramid and continuous painter** (`waveform.py` ladder + `site-v3/src/app/player/waveform.js`). The customer sees a
   zoomable waveform on a stream-only page; only the needed stage is fetched.
3. **#22 + #9 Smart grid, bar-aware section markers, attack-start refinement** (`site-v3/src/app/player/timeaxis.js`, `grid.refine_to_attack`).
   Markers snap to downbeats and sit on the transient instead of ~20 ms late.
4. **#20 + #21 Loader generation guard and underrun detector** (`site-v3/src/app/player/track-loader.js`, `health.js`). Small, cheap
   to test, removes race and silent-stall classes on the stream-only player.
5. **#5 + #6 + #19 Meter set** (`loudness.StreamingLoudness`, `levels.correlation_series`, gain-reduction lane): gated loudness without
   `pyloudnorm`, mono-compatibility in every render report, and a "where the master worked" strip for the site.

Close seconds: #16 (correlation-aware crossfade, S), #11 (bar snap for loops, S), #7 (reference-match mastering, L, product option),
#17 (granular drums, L, after a measurement).
