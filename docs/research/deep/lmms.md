# Deep dive: LMMS DSP (compressor, dynamics, EQ, filters, automation, slicing, export)

Source read: `github.com/LMMS/lmms` (shallow sparse clone, `src/core`, `include`, and the Compressor, LOMM,
DynamicsProcessor, Eq, CrossoverEQ, Delay, Flanger, ReverbSC, Bitcrush, StereoEnhancer, Amplifier, SlicerT plugins).
Nothing was built or run. The repo is data; we copy no code, only the ideas and numbers. File paths are
repo-relative to that clone; line numbers are from the revision read on 3 Dec 2026.

Reading rules: "we have it" cites our file. Numbers are what the C++ does, not a quality claim. "Measured" appears
nowhere here: all of it is code reading; every proposal carries an automated test that would measure it.

## What we already have (so we do not re-propose it)

| Area | Ours | Note |
|---|---|---|
| Soft-knee compressor | `daw/devices.py:Compressor` | Block peak (64 frames), knee identical in form to LMMS, attack/release in dB, no look-ahead. |
| LR4 crossover + allpass | `daw/devices.py:DJEQ3`, `_allpass2` | Same idea as LMMS `LinkwitzRiley` + allpass in LOMM. |
| RBJ biquads | `daw/devices.py:rbj`, `Filter` | Peak/shelf/LP/HP, smoothed cutoff. |
| Look-ahead limiter | `limiter.py:gain_curve` | Peak max-filter (+-5 ms), instant attack, 80 ms exponential release, 32-frame blocks. Per-song only. |
| True-peak ride | `gainride.py` | 4x true peak, raised-cosine dips in dB (10 s in/out). Primary master peak control. |
| True-peak clamp | `mix/buffer.py:stream_master_limit`, `levels.py:_chunk_tp` | Last resort, expected to touch 0 frames. |
| Transient tamer | `fills.py:tame_peaks`, `sum_limit_envelope` | min-filter then moving average: smooth gain that never exceeds the allowed gain. |
| Equal-power pan, M/S width | `fx.py:_pan`, `_width` | |
| Freeverb, tempo delay | `daw/devices.py:Reverb`, `TempoDelay` | |
| soxr varispeed, Rubber Band | `stretch.py` | Better than LMMS libsamplerate-linear playback. |

Not found in `src/djai/lean/`: hold timer, crest-adaptive times, RMS/peak selectable detector, gain-reduction range
clamp, stereo-link modes beyond "max over channels", mid/side dynamics, sidechain tilt/HP filter, auto-makeup,
DC blocker, dither, NaN/inf sanitising, spectral-flux slicing with zero-crossing snap, loop-length BPM fold,
monotone automation curves.

LMMS has **no external sidechain input** on any effect (the Compressor's "sidechain" is its own internal detector with
a tilt filter, or its own previous output in feedback mode) and **no dither** anywhere (a search of the whole clone
for "dither" finds nothing). So for those two targets there is nothing to take; see findings 10, 17 and 18.

---

## Findings

### 1. Attack/release time convention: 10-90 % (-2.2) vs time constant (-1)
- **Where:** `plugins/Compressor/Compressor.h:38` (`COMP_LOG = -2.2`), `Compressor.cpp:99-102`;
  `plugins/DynamicsProcessor/DynamicsProcessor.cpp:61` (`DNF_LOG = -1.0`), `:86-92`.
- **What:** One-pole coefficient is `exp(K / (ms * sr/1000))`. The Compressor uses K = -2.2, so the knob value is the
  10-90 % rise time (about 2.2 time constants); the DynamicsProcessor uses K = -1, so its knob is the 63 % time constant.
  Same word "attack", 2.2x different speed.
- **We have:** `limiter.py:gain_curve` uses `exp(-BLOCK / (release_ms*rate/1000))`, i.e. the 63 % convention, so our
  "80 ms release" settles 2.2x slower than a DAW user expects from "80 ms". `daw/devices.py:Compressor` also uses 63 %.
- **Build:** `lean/dsp_time.py::coeff(ms, rate, convention="rise_10_90")` as the one place that turns a time into a
  coefficient; limiter and Compressor call it; report the convention in their JSON. Test: unit step through the filter
  reaches 10 % and 90 % at exactly the stated ms (+-1 sample).
- **Effort / priority:** S / P3 (hygiene; stops tuning mistakes).

### 2. Crest-factor-adaptive attack and release
- **Where:** `Compressor.cpp:294-296` (crest estimator), `:311-330` (use), constants `:62` (`crestTimeConst`, 200 ms).
- **What:** Per channel, a fast-decaying "peak of x^2" and a 200 ms running mean of x^2 give crest = peak/RMS in power.
  A sine reads 2. Effective time = `2 * knob / (2 + (crest - 2) * amount)`, so peaky material (crest > 2) gets faster
  attack/release and dense material gets the knob value. `amount` is a 0-100 % "auto" control, separately for attack and
  release. LOMM does the same with a reference of 5 instead of 2 (`plugins/LOMM/LOMM.h:39`,
  `LOMM.cpp:211-215, 265-278`).
- **We have:** No. Fixed 80 ms release in `limiter.py`; fixed times in `Compressor`.
- **Build:** `lean/dynamics.py::crest_scale(x, rate, ref=2.0, amount)` returns a per-sample multiplier for time constants;
  used by the new gentle limiter stage (finding 5). Test: sine -> multiplier 1.0 +-0.02; pulse train (kick-like, 4 per
  second, 3 ms) -> multiplier < 0.7; output release time of a gain computer measured from a step decreases accordingly.
- **Effort / priority:** M / P2.

### 3. Hold timer on the release phase
- **Where:** `Compressor.cpp:319` (reset on every attack-phase sample), `:328-337` (release frozen while the timer runs).
- **What:** After the detector last rose, the envelope is held for N ms before releasing. It stops the gain from
  releasing between the repeated peaks of a low note or a four-on-the-floor kick, which is what makes a compressor
  distort bass ("ripple" at the waveform rate).
- **We have:** No (`limiter.py` release starts the moment the target rises).
- **Build:** `hold_ms` parameter in the new gentle-limiter gain computer: release counter in blocks. Test: 55 Hz sine at
  -2 dBFS with a +4 dB burst; measure gain-curve spectrum: energy of the gain curve at 55/110 Hz is >= 12 dB lower with
  hold = 20 ms than without (this is the distortion mechanism, so the test is the mechanism).
- **Effort / priority:** S / P1 (customers hear bass distortion first).

### 4. Look-ahead built from the smoothed detector, not from raw peaks
- **Where:** `Compressor.cpp:341-352`, `:551` (20 ms ring), `plugins/LOMM/LOMM.cpp:284-291`.
- **What:** The detector (after its attack/release smoothing) is written into a ring buffer; the gain computer reads the
  larger of the current detector value and the value `lookahead` ms ago, while the audio is delayed by the same amount.
  So the gain starts moving `lookahead` ms before the peak, and because the detector was already smoothed the gain
  slews rather than steps. Maximum look-ahead 20 ms (`LOMM_MAX_LOOKAHEAD`).
- **We have:** `limiter.py:gain_curve` looks ahead by max-filtering the 32-frame block peaks (+-5 ms) and takes the
  target gain instantly (`cur = t if t < cur`), then linearly interpolates between block values. A target step of X dB
  therefore becomes a ramp of about 0.7 ms (one block). Our guarantee (never over the ceiling) is stronger than
  LMMS's, whose look-ahead does not guarantee the ceiling; our attack is harsher.
- **Build:** after `env = maximum_filter1d(...)`, replace the instant attack with the pattern already proven in
  `fills.py:tame_peaks`: minimum filter over the look-ahead window, then a moving average (Hann or raised cosine) of the
  same length. The average of a minimum-filtered gain never exceeds the allowed gain, so the ceiling holds and the attack
  ramp lasts the whole look-ahead (5 ms). Test: (a) ceiling still holds on 20 synthetic and 5 real-song excerpts
  (true peak <= ceiling + 0.0 dB after the existing clamp touches 0 frames); (b) maximum |d gain / dt| in dB/ms falls by
  >= 4x on an isolated +8 dB kick; (c) 50 Hz sine + one transient: intermodulation sideband level 5 ms around the
  transient falls by >= 10 dB.
- **Effort / priority:** S / **P1**.

### 5. Maximum gain-reduction "range" clamp
- **Where:** `Compressor.cpp:172-176` (range -> linear floor; off at the minimum position), `:394-396` (`max(range, gain)`),
  `LOMM.cpp:356`.
- **What:** The per-sample gain is floored at a configured dB so no event can be pulled down further, whatever the
  threshold and ratio. For gentle limiting this is the "never more than 3 dB" safety.
- **We have:** No cap in `limiter.py`; `gainride.py` has `MIN_RIDE_DB` (floor) but no cap, by design (it must reach the
  ceiling).
- **Build:** `max_reduction_db` argument on the gentle limiter; when the cap binds, report the residual overshoot so the
  existing ride takes the rest. Test: input needing 9 dB reduction with cap 3 dB: limiter output peak = input peak - 3 dB
  within 0.01 dB and the report lists the 6 dB left for `gainride`.
- **Effort / priority:** S / P2.

### 6. Stereo-link modes and the "Blend" law
- **Where:** `Compressor.cpp:383-429` (Unlinked, Maximum, Average, Minimum, Blend), `:431-436` (stereo balance bias).
  Naming trap: "Maximum" there takes the *smallest gain* (most reduction) of the two channels.
- **What:** Blend is a three-segment lerp over one control 0-3: unlinked -> min gain -> average gain -> max gain. 0-1
  moves each channel toward the smaller gain; 1-2 moves from smaller gain to the mean; 2-3 from the mean to the larger
  gain. A "bias" control then scales the reduction on one side.
- **We have:** `limiter.py` always links by max-over-channels of the peak (= minimum gain). `Compressor` is linked.
- **Build:** `link` parameter (0..1) in the gentle limiter: gain per channel = lerp(own, min(gL, gR), link). A little
  unlinking (0.7-0.9) keeps a hard-panned element from dragging the other side down. Test: left-only 0 dBFS kick, right
  channel quiet pad: right-channel gain reduction <= 20 % of the left's at link 0.8; image shift (mid/side balance of the
  pad) <= 0.3 dB.
- **Effort / priority:** S / P3 (our uniform link is the safe default for a mastered mix; this is a refinement).

### 7. Mid/side dynamics with matched matrix, and "no low side upward gain"
- **Where:** `Compressor.cpp:273-278, 453-459` (encode M=(L+R)/2, S=L-R; decode L=M+S/2, R=M-S/2),
  `LOMM.cpp:196-203, 408-415`, `:352-355` (`lowSideUpwardSuppress`).
- **What:** Side is deliberately 6 dB hotter than the textbook definition so both channels sit in comparable ranges for
  the detectors. In the upward-compression multiband the lowest band of the side channel is never allowed gain above 1:
  boosting low side energy widens and destabilises the bass.
- **We have:** M/S only for widening in `fx.py:_width`/`sounds.py`. `seams.py:width_ride` rides width at joins.
- **Build:** `lean/dynamics.py` M/S wrapper; used when the stem pack or mix needs a width-safe limiter (limit side only
  above 150 Hz). Test: perfect round trip (encode -> decode) within 1e-6; mono input unchanged; a 60 Hz side-only tone
  receives gain <= 1 in the upward path.
- **Effort / priority:** M / P3.

### 8. Tilt filter on the sidechain only
- **Where:** `Compressor.cpp:214-231` (coefficient design), `:534-538` (filter), `:266-272` (applied to the detector input).
- **What:** A one-pole split at the tilt frequency; low part gain `exp(g1/amp)-1`, high part `exp(g2/amp)-1`, with
  `amp = 6/ln2` and a factor of 5 on the cut side, so one knob tilts the detector toward lows or highs by up to about
  +-6 dB per octave-ish. It changes what triggers the compressor, not the audio.
- **We have:** No. `gainride.py`'s docstring records that a low-shelf *cut on the audio* for bass-driven peaks was
  measured and not adopted. A detector-side filter is a different thing: audio unchanged, detector sees less bass.
- **Build:** `detector_weighting` option (one-pole tilt or 2nd-order HP at 80-150 Hz) on the gentle limiter's level
  detector. Test: 40 Hz sine at -6 dBFS next to a 3 kHz burst at -12 dBFS: with weighting the gain-reduction depth
  during the 40 Hz tone falls by >= 6 dB; with weighting off, identical to today.
- **Effort / priority:** S / P2.

### 9. Auto-makeup from the static curve, plus a 0.999 output trim
- **Where:** `Compressor.cpp:107-122` (formula), `:158-160` (outGain * 0.999).
- **What:** Makeup is the negative of the gain the static curve applies to a 0 dBFS input (inside the knee: the quadratic
  term; above the knee: `T - T*ratio` for a compressor, `T` for a limiter) so a full-scale input comes out at full
  scale. A fixed 0.999 on the output stops values sitting exactly on the threshold after makeup.
- **We have:** `Compressor.makeup` is manual. Our master chain levels songs by true peak (`levels.py`), not by curve.
- **Build:** `makeup="auto"` that targets the ceiling (-6 dBTP for masters: makeup = ceiling - curve(ceiling)). Test: for
  10 random (T, R, W) combos the static output at the ceiling equals the ceiling +-0.01 dB; with makeup applied a
  white-noise input never exceeds the ceiling by more than what the gain computer already allows.
- **Effort / priority:** S / P3.

### 10. "Audition" (difference) output
- **Where:** `Compressor.cpp:482-486`.
- **What:** Output = delayed dry minus processed, i.e. only what the compressor took away.
- **We have:** Nothing like it; our reports are numbers about gain, not the removed signal.
- **Build (QA, not a feature):** `lean/dynamics.py::removed(x, y)` in the test harness. It lets automated tests check the
  *character* of the processing: removed signal should be a smooth, low-bandwidth amplitude modulation of x, so
  `corr(removed, x)` near 1 and the spectrum of the gain envelope (y/x) has < -50 dB above 30 Hz except at transient
  onsets. This is the automated "clean transients" acceptance test the owner asked for. Test: run on the pipeline output
  for the 3 fixture songs; fail if gain-envelope energy above 100 Hz exceeds a threshold fixed from the first
  measurement. (Method: measured on these songs, not listening-accepted.)
- **Effort / priority:** S / **P1** (cheap and gives the missing gate on "clean transients").

### 11. Feedback detector topology
- **Where:** `Compressor.cpp:291` (detector reads the previous output when feedback is on and look-ahead off),
  `LOMM.cpp:245-248, 387-390`.
- **What:** The detector listens to the output of the previous sample (vintage feedback compressor). Softer onset, cannot
  be combined with look-ahead.
- **We have:** No; our limiter is feed-forward by necessity (a ceiling needs it).
- **Build:** none; recorded so nobody builds it for a limiter. **P3 / not planned.**

### 12. Peak vs RMS detector, with a sliding-window RMS helper
- **Where:** `Compressor.cpp:298-301` (one-pole mean of x^2, then sqrt; peak mode takes |x|),
  `include/RmsHelper.h:36-90` (ring buffer running sum of squares), `DynamicsProcessor.cpp:70-71` (window = 64 samples at
  44.1 kHz scaled by rate, about 1.45 ms).
- **What:** Peak detection controls peaks; RMS detection (5-50 ms) tracks loudness and leaves transients through the
  compressor untouched, which preserves punch. The running-sum implementation drifts in float (subtract-and-add every
  sample) and relies on being reset.
- **We have:** Peak only (`Compressor`, `limiter`). `levels.py` has short-term LUFS but is not a detector.
- **Build:** `detector="rms"` with float64 cumulative sum recomputed per block (no drift). Use: the bus "glue" stage of
  the gentle limiter before the peak stage, so the peak stage has less to do. Test: sine of known RMS: detector = RMS
  +-0.05 dB after 3 windows; a 2 ms 12 dB click on a -20 dBFS bed moves the RMS detector by < 1 dB at 30 ms window but
  the peak detector by 12 dB.
- **Effort / priority:** S / P2.

### 13. Compression curve as a 200-point table
- **Where:** `DynamicsProcessor.cpp:152-170` (index = envelope * 200, linear interpolation between table points, gain =
  table(env)/env, clamped past 1.0), table from the editable wave graph in `DynamicsProcessorControls.cpp`.
- **What:** The static input-output curve is data, not a formula: any knee, a soft-clip shape, even expansion. The
  envelope is a one-pole follower over a 64-sample RMS (finding 12), attack and release use K = -1.
- **We have:** Formula-based `gain_computer`.
- **Build:** `curve=` table input to the gain computer, so product presets can be stored as JSON arrays and tested
  (monotone, slope <= 1 above threshold for a limiter). Test: identity table -> output equals input within 1e-6;
  hard-limit table -> output never exceeds table max; table interpolation is C0 and monotone for monotone input.
- **Effort / priority:** S / P3.

### 14. Three-band compressor with per-band time scaling and the upward/downward "depth" law
- **Where:** `plugins/LOMM/LOMM.cpp:208-221` (LR4 split with allpass on the low band), `:262-282` (per-band envelope),
  `:298-322` (downward), `:324-348` (upward), `:350-357`, `:400-405`; control scale `time` multiplies all attack/release
  (`:158-173`).
- **What:** Two LR4 splits (default ~100/ ~1000 Hz in the UI); each band has its own threshold/ratio/attack/release for
  both directions; "depth" 0-2 blends the effect, 1-2 moves the result toward the threshold (full "squash"). The output
  band sum goes through mix and output volume.
- **We have:** LR4 + allpass in `DJEQ3` (kill/isolator only, no dynamics). No multiband control of any kind.
- **Build:** `lean/multiband.py` with a low-band-only peak ride: split at 120 Hz (LR4 with the allpass-matched high band),
  run `gainride.plan_envelope` on the low band only, recombine. This addresses the exact case in `gainride.py`'s
  docstring (bass-driven peaks where a shelf cut was rejected) without touching mids and highs. Test: split+sum
  reconstruction flat within 0.1 dB and zero-padded impulse null < -60 dB; a mix whose only overs are kick peaks gets
  the same true-peak result with high-band RMS changing < 0.1 dB (current ride changes all bands equally).
- **Effort / priority:** M / **P1** (directly attacks "gentle limiting without dulling").

### 15. EQ coefficient design and per-period crossfade of two biquads
- **Where:** `plugins/Eq/EqFilter.h:264-297` (peak: `alpha = sin(w0)*sinh(ln2/2*BW*w0/sin(w0))`, `A = 10^(gain/40)`),
  `:329-363` (shelves, `beta = 2*sqrt(A)*alpha`-style), `:130-142` (update runs old and new biquad and crossfades by
  frame progress; old := new at the end), `EqEffect.cpp:76-92`. Bandwidth in octaves, not Q.
- **What:** Parameters change once per audio period; instead of switching, two filters run in parallel and are linearly
  blended over the period. No clicks on automated sweeps; costs 2x filter work.
- **We have:** RBJ designs and smoothed parameters in `daw/devices.py:Filter` (same cookbook). `mix/effects.py:hp_sweep`
  uses an STFT mask for the cut sweep, which needed a special dry-start crossfade (`CUT_SWEEP_XFADE_S`).
- **Build:** not the filters (we have them); only a `crossfade_biquad(x, coef_a, coef_b)` for sweeps where parameter
  smoothing is unsafe (high-Q resonant sweep). Test: step in cutoff 200 -> 2000 Hz: discontinuity at the switch < 1e-3 of
  signal peak; on a 1 kHz sine the sweep produces no spectral spike above -70 dB.
- **Effort / priority:** S / P3. Octave-bandwidth parameterisation is worth adopting in our EQ presets UI. P3.

### 16. Hermite automation curves; what to improve before using them
- **Where:** `src/core/AutomationClip.cpp:581-601` (evaluation), `:1114-1170` (tangents), tension default 1.0 (`:52`).
- **What:** Cubic Hermite between nodes. Tangents: first node = forward difference, last = 0, interior = central
  difference across the neighbours, except at a "discrete jump" node (in-value != out-value) where left and right slopes
  are computed separately. A tension scalar scales slopes. Central-difference tangents *overshoot* on a monotone
  sequence with unequal gaps (e.g. 0, 0, 1, 1 style fader moves), so values can leave [0, 1].
- **We have:** `np.interp` (linear) for gain ride between hops (`gainride.apply_envelope`), raised-cosine dips,
  `np.cos` fades. No general curve evaluator for fader or EQ automation in the renderer.
- **Build:** `lean/curves.py::automation(points, kind)` with kinds `linear`, `cosine`, `pchip` (monotone, from
  `scipy.interpolate.PchipInterpolator`) and `step` (jump nodes). Use for crossfader and EQ-kill automation instead of
  hand-coded ramps. Test: monotone points -> monotone, bounded output (no overshoot) over 10 000 random sequences;
  node values exact; jump nodes produce an exact step.
- **Effort / priority:** S / P2.

### 17. DC blocker (and why LMMS's constant is wrong for music)
- **Where:** `plugins/ReverbSC/dcblock.c` (y[n] = x[n] - x[n-1] + g*y[n-1], g = 0.99, or 0.99^(1/oversample)),
  applied after the reverb at `ReverbSC.cpp:110-111`.
- **What:** A one-pole high-pass. With g = 0.99 at 44.1 kHz the corner is about (1-g)*fs/(2*pi) = 70 Hz, which would
  eat bass if used on a master. The reverb tolerates it; we cannot.
- **We have:** No DC blocker (only a mention in `hear/parity.py`). Stems from the separator can carry DC or sub-5 Hz drift,
  which costs peak headroom asymmetrically and shows up in the true-peak ride.
- **Build:** `lean/hygiene.py::dc_block(x, rate, fc=5.0)` with `g = 1 - 2*pi*fc/rate`, applied to each stem and to the
  summed mix before the ride. Test: add 0.03 DC to a mix: residual mean < 1e-4; 40 Hz tone attenuated < 0.05 dB; step
  response settles in < 0.2 s; true peak of an asymmetric-clipped fixture improves by the DC amount.
- **Effort / priority:** S / **P1** (tiny, safe, and protects the -6 dBTP budget).

### 18. Export: clip-not-wrap flag and NaN/inf sanitising; no dither exists
- **Where:** `src/core/audio/AudioFileWave.cpp:86` (`SFC_SET_CLIPPING` on so a clipped float cannot wrap to the opposite
  sign on integer write), `src/core/AudioEngine.cpp:92` and `include/AudioEngine.h:292-296, 401` (mix sanitising: inf/nan
  zeroed, switchable). Search for "dither" over the whole clone: no hit. 16-bit output is plain rounding.
- **We have:** `audio_io.py:40` writes FLOAT WAV; MP3 via ffmpeg/lame (`:49-51`). No integer path, no sanitising.
- **Build:** (a) `sanitize(x)` before every write and before the ride: `nan_to_num`, flag count in the report; (b) if any
  16-bit WAV/FLAC deliverable is ever offered: TPDF dither (two uniform +-0.5 LSB noises summed, no shaping) then round, in
  `audio_io.save_pcm16`, with libsndfile-style clip protection; noise-shaped dither only on request. Test: (a) inject a
  NaN and an inf -> output finite and counted; (b) 16-bit of a 1 kHz -90 dBFS sine keeps the tone at -90 +-1 dB while
  undithered rounding shows harmonic distortion above -100 dB; dithered noise floor within 1 dB of theory (-98 dB
  relative to full scale for TPDF 16-bit).
- **Effort / priority:** S / (a) P2, (b) P3 (only if a 16-bit product exists).

### 19. Spectral-flux slicing with minimum spacing, zero-crossing snap and cosine tail
- **Where:** `plugins/SlicerT/SlicerT.cpp:148-252` (slicing), `:121-130` (tail fade).
- **What:** Mono mix, normalised; 512-sample windows, hop 512; flux = sum over 256 bins of |mag - previous mag| (L1 of the
  magnitude change, despite the "L2" comment); a slice starts when `flux/previous_flux > 1 + threshold` (default 0.6,
  range 0-2) and more than 50 ms since the last slice; each slice point snaps to the nearest zero crossing within one window;
  a 10 ms raised-cosine fade closes every slice so playback never clicks.
- **We have:** onset logic exists in `structure/` and zero-crossing helpers in `scratch.py` and `ears/introcheck.py`, but
  not as one "cut a stem into click-free pieces" function.
- **Build:** `lean/slices.py::cut_points(x, rate, bpm_grid)`: flux onsets (our existing detector) -> snap to the nearest
  zero crossing (+-5 ms) -> beat-grid snap when within 20 ms -> 5-10 ms cosine edges. Used for stem-pack loop exports and
  DJ-intro cuts. Test: no sample step > 0.02 full scale at any cut on 20 stems; all cut positions within 20 ms of a grid
  position or flagged; reassembling unmodified slices reproduces the source with < -60 dB error away from the 10 ms tails.
- **Effort / priority:** M / **P1** (stem packs are a sellable output and clicks are an immediate refund reason).

### 20. Tempo from loop length, folded into 100-200 BPM
- **Where:** `SlicerT.cpp:254-277`.
- **What:** Assume the sample is one 4/4 bar group: BPM = 240 / seconds * ... then double until >= 100 or halve until <= 200.
- **We have:** BPM comes from the beat tracker (`grid.py`); no loop-length cross-check.
- **Build:** `lean/slices.py::bpm_from_length(seconds, bars_candidates=(1,2,4,8))` as a *cross-check* for short loops
  (stem-pack loops, intro stems, <= 20 s): if the tracker's BPM differs from any bar-count candidate by > 1.5 %, mark
  `bpm_low_confidence`. Test: synthetic loops of 1/2/4/8 bars at 90-170 BPM: candidate set contains the truth in 100 % of
  cases; deliberate 2x error gets flagged.
- **Effort / priority:** S / P2.

### 21. Polyphase IIR half-band oversampling (HIIR) with per-stage bandwidth halving
- **Where:** `include/OversamplingHelpers.h:30-130` (up/down samplers), constants `HIIR_DEFAULT_PASSBAND = 19600`,
  `HIIR_DEFAULT_MAX_COEFS = 8`; coefficient counts per stage 8, 4, 2, 2...; stage k transition bandwidth moves halfway to
  Nyquist each stage.
- **What:** Cascaded 2x half-band all-pass-pair IIR filters: very low CPU and latency, nonlinear phase. Used by effects that
  need alias-free nonlinearity.
- **We have:** `levels.py` 4x FIR (`resample_poly`) for true-peak measurement. Better for measurement (linear phase, ITU-like).
- **Build:** only if we ever add a nonlinear limiter stage (soft clip) that needs oversampling: in-loop 2x IIR then
  measure with the FIR. Test: aliased component of a 15 kHz sine through `tanh` at drive 3: < -60 dB with 2x, vs > -35 dB
  without. **P3 / not planned now.**
- **Effort:** M.

### 22. ReverbSC (Costello) tuning data
- **Where:** `plugins/ReverbSC/revsc.c:37-44` (8 delay lines: 2473, 2767, 3217, 3557, 3907, 4127, 2143, 1933 samples at
  44.1 kHz; modulation depths 0.0006-0.0017 s; rates 0.891-3.973 Hz; random-line seeds), `:50-51` (output gain 0.35,
  `jpScale = 0.25`), default feedback 0.97 (`:61`), LP colour filter in the feedback path.
- **What:** An 8-line feedback delay network with a Householder-style 0.25 scale, slowly modulated read points and a
  one-pole low-pass per line; DC-blocked at the output (finding 17).
- **We have:** Freeverb in `daw/devices.py:Reverb` (8 combs + 4 allpasses), used for transition FX tails.
- **Build:** `daw/devices.py:FDNReverb` using the table above; reason: Freeverb's metallic ring on tonal material; FDN with
  modulated lines is smoother. Test: impulse response decays monotonically in 1/3-octave bands; RT60 within 10 % of
  setting; no peak > 1.0 for a full-scale impulse at feedback 0.97; echo density grows past 2000 echoes/s by 100 ms.
- **Effort / priority:** M / P3.

---

## Looked at and rejected (so nobody rebuilds them)

- **Stereo Enhancer** (`plugins/StereoEnhancer/StereoEnhancer.cpp:102-113`): widens by delaying the right channel by
  a number of samples (Haas/comb). Collapses to a comb filter in mono. Our M/S width (`fx.py:_width`) is correct.
- **Bitcrush** (`plugins/Bitcrush/Bitcrush.cpp:99-102, 147`): the "noise" adds amplitude-proportional noise before
  quantising; it is a creative effect, not dither.
- **Delay / Flanger** (`plugins/Delay/StereoDelay.cpp:59-70`, `plugins/Flanger/MonoDelay.cpp:57-65`): integer-sample
  delays with no interpolation and read index from the integer length; fine for echo, would zipper if the length were
  modulated. Our `TempoDelay` is better.
- **Sample playback interpolation:** libsamplerate modes with *Linear* as the default for sample playback
  (`include/Sample.h:49`, `src/core/AudioResampler.cpp:34-51`). Our `stretch.varispeed` uses soxr VHQ: keep ours.
- **Effect auto-quit** (`src/core/Effect.cpp:162-181`): sleeps an effect after N silent buffers (a CPU optimisation that
  clips reverb tails if the threshold is wrong); not needed offline.

## Top 5 to build first

| # | What | Where it goes | Why first |
|---|---|---|---|
| 1 | Smoothed look-ahead attack (finding 4) | `limiter.py:gain_curve` | Our attack steps the gain in ~0.7 ms; smoothing over the look-ahead with the min-then-average pattern keeps the ceiling and removes the zipper. S, P1. |
| 2 | Removed-signal test (finding 10) | `tests/` + `lean/dynamics.py::removed` | Gives an automated gate for "clean transients": gain-envelope spectrum and correlation of the removed signal. S, P1. |
| 3 | Hold + crest-adaptive release + range cap (findings 2, 3, 5) | new gentle stage `lean/dynamics.py`, before `gainride` | Stops bass ripple distortion and keeps limiting gentle; reports residual to the ride. M, P1. |
| 4 | Low-band-only peak ride (finding 14, with 8 as the detector option) | `lean/multiband.py` + `gainride.py` hook | Addresses bass-driven peaks the owner's rule and `gainride` doc leave open, without dulling the highs. M, P1. |
| 5 | DC block + NaN sanitise on stems and mix (findings 17, 18a) | `lean/hygiene.py`, called from `mix/render.py` and stem load | Protects the -6 dBTP headroom and the whole chain from bad stems; tiny. S, P1/P2. |

Then: click-free slicing for stem packs (finding 19, P1, M), PCHIP automation (16), loop-length BPM cross-check (20),
RMS detector (12), then the P3 list.

## Method and limits

Code reading only; nothing compiled or run, no audio listened to. Numbers are the constants in the C++ as read.
Claims that "we do not have X" come from reading `limiter.py`, `gainride.py`, `levels.py`, `fills.py`, `daw/devices.py`,
`mix/overlap.py`, `mix/effects.py`, `stretch.py`, `audio_io.py` and keyword searches of `src/djai/lean/`; a feature living
elsewhere under another name could have been missed. The PeakController (envelope-follower-to-automation sidechain) and
Waveshaper plugins were outside the sparse checkout and not read.
