# Deep dive: TeensySpectrumAnalyser and Audio-Signal-Processing

3 December 2026. Helper session for the coordinator. Research only: nothing here is implemented, measured on our songs or listened to.
Ledger and CHECKLIST are untouched on purpose. No code is copied; the source is data, nothing from it was run.

## Method and limits

* Shallow clones of `prickle/TeensySpectrumAnalyser` and `neelabhro/Audio-Signal-Processing`, every source file read in full.
* **Both repositories are small.** Teensy is one 768-line Arduino sketch (`TeensySpectrumAnalyser.ino`, plus a 5x7 font table and a wiring diagram). Audio-Signal-Processing is one 120-line MATLAB script (`audio.m`), two tiny 8-bit WAVs and a one-line README. There is no notebook, no Python and nothing else. Findings below are what that code honestly supports; for Audio-Signal-Processing most are "what not to do, and the test that guards it".
* Numbers marked *derived* were worked out by re-implementing the sketch's formulas in a few lines of Python of our own, not by running their code. The two WAV headers were read with Python's `wave` module (not played).
* Facts that are not in the repo (the Teensy Audio library's FFT window and sample rate; MATLAB's default window for `fdesign`) are marked *library knowledge, not checked*.
* Our side was checked by grep and reading on `main` at 1bff96e (`src/djai/lean/`, `site-v3/`). The one measurement on our code (the 3-band split sum) is in A8.
* Licence: the Teensy header says LGPL 2.1. The owner does not care; we write our own versions regardless.

## Part 1: TeensySpectrumAnalyser (14 findings)

Hardware: a Teensy 3.2 reads analogue audio, the Teensy Audio library gives a 1024-point FFT (512 bins), the sketch groups bins into 64 columns on two 16x32 red/green LED matrices, shows a bar and a held peak per column, and refreshes at about 50 Hz. The DSP is small and all of it is about **showing** a spectrum, so most of the value is for the analysis view, the preview visuals and spectral QA grids.

### T1. Geometric band edges by a constant ratio (`calcBands`, lines 605-630, constant at 131)
**What it does.** Band `i` of `N` spans `top / r^(N-i)` to `top / r^(N-1-i)` with `r = 1 + logScale / panels`; here `logScale = 0.14`, 2 panels, so `r = 1.07` and 64 bands. That is 10.2 bands per octave over 6.25 octaves (*derived*: 107 Hz to 8.19 kHz at the sketch's assumed 16384 Hz rate). Edges are converted to FFT bins by `freqToIndex` (lines 639-649: `int(1024 * f / rate)`, with special cases below half a bin width and above Nyquist minus half a bin).
**Have it?** Partly. `ears/clashes.py:COLLIDE_BAND_HZ` is `geomspace(300, 4800, 9)` (half-octave bands, fixed for one purpose); `waveform.py:EDGES_HZ = (150, 2500)` is three bands; `listener/listen.py:163` uses a 64-band log-mel at 4096. We have no shared "give me N log bands for this rate and FFT size" helper, so each module hard-codes its own.
**Gap / build.** New `src/djai/lean/specbands.py`: `band_edges(rate, n_fft, n_bands, f_lo, f_hi, min_bins=1)` returning contiguous inclusive bin ranges, plus `reduce(P, edges, mode)` (see T4). Test: edges are monotone, contiguous, cover `[f_lo, f_hi]`, every band has at least `min_bins` bins, and the Hz edges are the same (within one bin) at 22.05, 44.1 and 48 kHz. Effort **S**. Priority **P1** (feeds T14, stem band grids and the analysis view).

### T2. The low end is linear, then log: bin offset and one-bin floor (lines 602, 613-618)
**What it does.** After the geometric edges, the first band's bin index is subtracted from all (`bandOffset`, 6 here), and each band is forced to start at least at bin `i + bandShift` (`bandShift = 2`, "first two bands contain 50 Hz and display switching noise, hide them"). The effect (*derived*): bands 0-22 are exactly one bin wide, so the left third of the display is a linear-in-bin axis; log spacing only takes over around band 23 (bin 25). The last band is forced to bin 511. Widths run 1 bin up to 40 bins.
**Why it matters.** A pure log axis wastes columns where there are no bins (below 100 Hz at 1024 points) and draws repeated identical bars. The hybrid is the same idea as mel: roughly linear below 1 kHz, log above. **Caveat (our reading, not run):** the sketch computes edges at 16384 Hz but the Audio library's ADC chain runs at 44.1 kHz (*library knowledge, not checked*), so on the real hardware the labelled frequencies are off by about 2.7x. Lesson: derive Hz from the actual rate.
**Have it?** No. Our 64-band log-mel (`listener/listen.py:163`, `tagger.py:112`) is mel-spaced, which is already hybrid, but only used as model input, never displayed.
**Build.** In `specbands.py` add `min_bins` (above) and `anchor="mel"|"log"` modes. Test: at 44.1 kHz with 4096 points no band is empty and the low bands are monotone in Hz; a test that fails if any rate constant is a literal (pass a rate, assert Hz edges change with it). Effort **S**. Priority **P2**.

### T3. One knob for resolution: `logScale / panels` (lines 78, 131, 609-610)
**What it does.** The ratio per band is `1 + 0.14 / panels`. Two panels (64 bands) give 1.07 (10.2 bands per octave); four panels (128 bands) give 1.035 (about 20 per octave). The author notes 0.05 gives a hard log curve and 0.40 a nearly linear one. So bands-per-octave is chosen from the number of display columns and spans the same range.
**Have it?** No: band counts are fixed per module.
**Build.** `specbands.bands_for_width(px, min_px=6)` choosing the number of bands (16/32/64/128) from the canvas width, used by the customer view so a phone shows 32 fat bars and a desktop 128. Test: monotone in width, always a power of two between 16 and 128, edges for 32 bands are a subset of those for 64 where `n_fft` allows. Effort **S**. Priority **P2**.

### T4. A band is the sum of a bin range (`fft.read(lo, hi)`, line 243)
**What it does.** Each column reads the library's summed magnitude over its bins. With widths from 1 to 40 bins, a flat (white) signal shows a rising tilt of 32 dB across the display (*derived*: `20 log10(40)`); music, which falls about 3-6 dB per octave, looks roughly flat as a result. The sketch relies on this accident. (The library's `read(first, last)` summing is *library knowledge, not checked*.)
**Have it?** `ears/clashes.py:band_collision` sums power in a mask and compares decks to each other, so the tilt cancels there. `hear/shape.py:spectrum_numbers` is one global spectrum. We have no per-band level in dBFS that is comparable across bands.
**Build.** `specbands.reduce(P, edges, mode="sum"|"mean"|"max", tilt_db_per_oct=0.0)`. Test: white noise through `mode="mean"` is flat within 1.5 dB across 64 bands; pink noise through `mode="sum"` is flat within 2 dB; tilt of 3 dB/oct makes pink flat under `mean`. Gives stem QA (band leakage between stems) a defined unit. Effort **S**. Priority **P1** (same PR as T1).

### T5. Gain, then subtract a floor, then clamp (lines 97, 103, 244-245)
**What it does.** `value = band * 240 - 1.0`, clamped at 64. The `- 1.0` ("m_shift") hides the noise floor at the bottom of the display; the comment says to raise it in 0.1 steps until no random pixels show with no input. In the sketch's units the full scale is 64 / 240 = 0.267 of library output and the floor is 1/64 of the range (-36 dB below the top, *derived*). A fixed, tuned noise-floor subtraction instead of an adaptive one.
**Have it?** No. `waveform.py:quantize` is `255 * (amp/scale)^0.6` with no floor, so a quiet room tone or dither in a track's intro draws as a visible fuzz.
**Build.** `viz.level_to_rows(db, floor_db, top_db, rows)` in `src/djai/lean/viz.py` with the floor taken from the track itself (10th percentile of band level, measured per track), and a clamp so a hot band cannot saturate the neighbours. Test: silence and `-90 dBFS` noise give 0 rows; a sine 6 dB under the top gives the expected row; the floor is the same for a file and for the same file with +20 dB gain applied before analysis (floor tracks the signal, not the file level). Effort **S**. Priority **P2**.

### T6. Quadratic height curve, not dB (`calcAmplitudes`, lines 652-665; `logAmpSteps = 64`)
**What it does.** The "log amp" table is `h = 17 * (1 - (1 - x)^2)` for `x = i / 64`, truncated: a parabola, steep at the bottom (slope 2) and flat at the top, not a logarithm. Mapped back to amplitude (*derived*), the first lit pixel (h = 1) is at -30.5 dB re display full scale and the top row (h = 16) at -2.4 dB, so the 16 rows cover about 28 dB, with rows closer together at the top. This is a cheap compander that lifts quiet detail and bunches loud values.
**Have it?** Partly: `quantize` uses a power law (gamma 0.6), which also lifts detail but has an infinite slope at 0 (amplifies noise more, see T5), and no soft top.
**Build.** One more curve in `viz.level_to_rows(..., curve="power"|"parabola"|"db")` and a comparison test: monotone, `f(0)=0`, `f(1)=1`, and the parabola's derivative at 1 is 0 (top does not saturate abruptly). Pick by looking at renders; owner's ear/eye outranks the score. Effort **S**. Priority **P3**.

### T7. Ballistics: instant attack, linear decay per frame (lines 248-249; `m_decay = 1.0`, line 106)
**What it does.** Every frame the band value drops by 1 unit (of 64) and is replaced by the new value if that is higher: instant attack, constant-rate linear fall. At 50 frames per second a full-scale bar falls in 64 x 20 ms = 1.28 s (*derived*). **Defect:** the decay is per loop pass, not per second; the loop is paced by `delay(20)` (line 331) and the FFT frame arrives only about every 23 ms, so the fall speed depends on loop timing.
**Have it?** Yes, in the website concept only: `site-v3/concepts/scenes/desk.js:211-226` uses instant attack and a linear fall of 1.6 per second, time-based with `dt` (so theirs is the better pattern, ours already avoids the defect). The analysis tools have nothing: `limiter.py` release is 80 ms exponential (a different job).
**Build.** `site-v3/src/ui/ballistics.js` (pure functions: `step(state, target, dt, {rise, fall, hold, peakFall})`) and the same logic in `lean/viz.py` so the Python render of the analysis PNGs matches. Test (`node --test` and pytest): result depends on total time and not on the number of steps (1 step of 1 s equals 100 steps of 10 ms, within 1%), attack is instant, fall rate is exact. Effort **S**. Priority **P1** (the view moves in the preview; a frame-rate-dependent meter looks wrong at 120 Hz phones).

### T8. Peak hold with a global timer (lines 111-114, 256-266, 304-310)
**What it does.** The held peak per band is set to the bar value plus 0.1 (so it sits one notch above the bar, never inside it) and only moves up. One shared counter (`peakCounter = 5` frames = 100 ms) restarts whenever any band's peak rises; when it runs out, all peaks are cleared to 0 at once. The author's comment warns the peak "tends to get stuck" if the counter is long: with busy music some band always rises and the timer never expires.
**Have it?** In the desk concept: per-meter peak held 0.4 s, then falls at 0.8 per second (`desk.js:211-226`), which is better (per-band, time-based, falls instead of vanishing).
**Build.** Per-band hold, then fall, inside `ballistics.js` (T7), with `hold_s` and `peak_fall` parameters; test: a band that is hit once holds for exactly `hold_s` then falls linearly; two bands do not interfere (the stuck-timer failure); a peak never draws below its bar. Effort **S**. Priority **P1** (same PR as T7).

### T9. Silence gate from the sum of peak heights (lines 116-122, 249, 266, 301)
**What it does.** All 64 peak heights (pixels) are summed. If the sum is 12 pixels or fewer (under 0.2 pixel per column), or the peak timer has expired, `drawPeak` goes false and, with `m_noiseGate` on, bars are not raised from new input at all. A display-level "nothing is playing, blank it" decision from total energy, with the timer as a short hysteresis. (The reason in the comments is saving power on the LEDs.)
**Have it?** No, and we do not need the power saving, but we do need the decision: a silent intro or a gap between songs should show as flat, not as shimmering noise-floor bars.
**Build.** `viz.is_silent(frame_db, thresh_db, hold_frames)` used by the strip (T14) and tested with: digital silence, `-70 dBFS` noise and a quiet but real passage at `-45 dBFS` (the gate must stay open) plus hysteresis (one loud frame does not flip it back for `hold_frames`). Effort **S**. Priority **P2**.

### T10. Colour by height with additive overlap (lines 124-126, 284-288)
**What it does.** Rows 0-9 draw green only, rows 10-13 draw green and red together (the display mixes to orange), rows 14-15 red only. Thresholds `m_orangeSection = 10` and `m_redSection = 14` of 16 rows. Through the curve of T6 these are at -8.9 dB and -4.7 dB re display full scale (*derived*). The colour is a function of the row, so a bar's colour tells the level without a scale.
**Have it?** The waveform colours (blue/amber/white, `waveform.py:41`) encode **frequency**, not level. There is no level colouring anywhere in the customer view.
**Build.** A level-colour ramp for the preview strip and for peak warning in the analysis view (green below -12 dBFS, amber to -3, red above, thresholds as constants with a documented source). Test: ramp is monotone in lightness for colour-blind safe ordering and the thresholds map to the `levels.py` ceiling (-3 dBTP) so "red" means "within 0 dB of our own ceiling". Effort **S**. Priority **P3**.

### T11. Per-colour intensity weighting (lines 85-91, 352-357)
**What it does.** Red intensity is 1 and green 4 of 8 PWM steps ("green is dimmer"); the refresh is a row rate of 800 Hz over 16 rows (50 Hz frame) with 8-9 PWM steps, i.e. the author equalises perceived brightness across colours with a per-colour duty. Pixel on-time is value/9.
**Have it?** No. `COLOURS_3BAND` uses pure #1f6fff, #ff9a1f and white; blue is far less luminous than white or amber, so the low band reads weaker than its energy.
**Build.** Only a luminance check: a test that the three band colours have relative luminance within a chosen ratio (computed with the WCAG formula) and that the stacked 3-band waveform keeps contrast against the page background in both themes. Effort **S**. Priority **P3**.

### T12. Draw only the change (lines 268-298)
**What it does.** Per column the code erases pixels only when the bar got shorter and draws only the new top part when it grew, and clears the whole screen only on a flag. A dirty-rectangle redraw on a 1 bit-per-LED frame buffer.
**Have it?** Not needed: Canvas/WebGL redraw a 64-bar strip every frame at no cost; on the server PNG render it is irrelevant.
**Build.** Nothing. Listed because it is in the code; the useful part is only "keep the previous frame so you can tell what changed", which T7 already holds as state. Priority **none**.

### T13. Hide the mains and switching bands (lines 602, 616)
**What it does.** The author drops the two lowest bands because "50 Hz and display switching noise" lives there. A hand-tuned exclusion of a known interference region, no detection.
**Have it?** Only a vocabulary word for the tagger: `hear/vocab.py:143` ("mains_hum"). There is no DSP detector; a 50 Hz hum (UAE mains) with harmonics in a customer upload or a separated stem would go unflagged.
**Build.** `src/djai/lean/ears/hum.py`: for mains in {50, 60} Hz, take a long Hann FFT (65536 points, 0.7 Hz bins at 44.1 kHz), compare the peak at `k * f0` (k = 1..6, +/-1 bin) to the median of the surrounding +/-10 bins, report the harmonic count over 12 dB and the level in dBFS; flag only when the comb is present in at least 3 harmonics and sustained over the track (median of per-minute results). Test with synthetic noise plus 50/100/150 Hz at -60 dBFS (found, mains = 50), a pure low sine bass note at 55 Hz (not flagged as hum: harmonics not on a 50 Hz comb), and music-like noise only (no flag). Effort **M**. Priority **P2**.

### T14. Analysis rate and display rate are decoupled; draw only on a new frame (lines 231, 239, 331, 337-342, 85)
**What it does.** The display is refreshed by an interrupt at 800 x 9 steps per second, independently; analysis runs when `available()` says a new FFT result exists (one per 1024 samples, about 23 ms); the main loop polls at 50 Hz. Display never waits for analysis.
**Why it matters for us.** The customer site plays audio stream-only, so it cannot read samples (a `getByteFrequencyData`-style analyser needs CORS and sample access; we found none in `site-v3/src`). The equivalent of this decoupling is **precomputed band frames** shipped with the waveform JSON and indexed by playback time, while the screen draws at 60 fps with the ballistics of T7-T8 smoothing between frames.
**Have it?** The waveform JSON already carries 3-band envelopes (`waveform.py:to_json`) but no spectrum strip.
**Build.** Add `spectrum` to the analysis record: 32 bands (T1) x uint8 (dB window of T5) at 10 frames per second per track; size *derived*: 320 bytes per second, 1.15 MB per hour before gzip, 9.2 MB for the 8-hour maximum. Front end: `site-v3/src/ui/spectrum.js` reading it by `audio.currentTime`, interpolating, running T7-T8. Test: JSON round trip; value at time t within one frame of a direct STFT of a synthetic sweep (band index of the sweep matches the sweep frequency within one band); size budget asserted per hour. Effort **M**. Priority **P1**.

#### Read, nothing to take
`font5x7.h` (5x7 glyph bitmap), the scrolling text routines (lines 532-594), the GPS NMEA `$GPRMC` state machine and clock (lines 671-765, off by default), the shift-register ISR (lines 362-403) and the pin map are display-hardware code with no use here.

## Part 2: Audio-Signal-Processing (10 findings, small repo)

A student MATLAB script (`audio.m`, 120 lines) run on two 8-bit mono 11,025 Hz WAVs (header read: `BUMMER.WAV` 2,713 samples = 0.246 s, `DITTY1.WAV` 11,218 samples = 1.017 s): spectrogram, periodogram, FFT magnitude, occupied bandwidth, one low-pass and one high-pass FIR, and write-and-read back. It contains good DSP *topics* and several mistakes; every item below says which. Nothing in it is better than what we have, except perhaps A5.

### A1. A "spectrogram" with one frame (lines 21, 86, 119)
**What it does.** `specgram(y, length(y), Fs)` sets the window length to the whole signal, so there is a single time column and no time resolution.
**Have it?** Ours is proper: `ears/stemcheck.py` uses 2048 / hop 512 at 22.05 kHz (93 ms window, 23 ms hop); `ears/clashes.py:band_collision` uses 4096 / 3072 overlap; `energy.py:193` 2048.
**Build.** A guard test, not a feature: every spectrogram helper returns at least `ceil(duration / 0.5 s)` frames and uses a window of at most 0.2 s for music (parametrised across the modules above). Effort **S**. Priority **P3**.

### A2. Raw periodogram, FFT size equal to the signal (line 26)
**What it does.** `psd(spectrum.periodogram, y, 'NFFT', length(y))`: a single unaveraged periodogram, whose per-bin standard deviation equals its mean (about 5.6 dB spread, the same exponential-power fact our `stemcheck.musical_noise` docstring uses). Noisy and hard to read; Welch averaging is the cure.
**Have it?** Ours is better: `hear/shape.py:spectrum_numbers` averages 200 Hann frames of 4096 (Welch-like, no overlap choice documented).
**Build.** Name it: `specbands.welch_psd(x, rate, n_fft, overlap)` as the one shared averaged spectrum (used by T4, A3, A5, T13), tested on white noise: the per-bin spread falls from about 5.6 dB (one frame) to under 1 dB (200 frames), and the mean level matches `sigma^2 / (rate/2)` density within 0.5 dB. Effort **S**. Priority **P2**.

### A3. One-sided amplitude spectrum, and its two classic mistakes (lines 32-40)
**What it does.** `fft(y)/N`, keep bins 0..N/2, multiply by 2, frequency axis `linspace(0, 1, N/2+1) * Nyquist`. This is the usual calibrated convention (a sine of amplitude A reads A). Mistakes: the factor 2 is wrong at DC and at Nyquist (they have no mirror image), the axis is right only for even N, and a rectangular window gives scalloping loss up to 3.9 dB for a tone between bins.
**Have it?** No calibrated spectrum in dBFS anywhere: `shape.py` and `stemcheck.py` work in relative power. For stem QA and mastering reports ("energy above 16 kHz is -78 dBFS") we need an absolute unit.
**Build.** `specbands.amplitude_spectrum(x, rate, n_fft, window="hann")` with coherent-gain correction (divide by the window mean), correct DC/Nyquist handling and `rfftfreq`. Tests: sine of 0.5 at an exact bin reads 0.5 (-6.02 dBFS) within 0.05 dB; the same sine half a bin off reads within 1.5 dB with a Hann window (and about 3.9 dB low with a rectangular one, asserted so the window is not silently changed); DC of 0.1 reads 0.1. Effort **S**. Priority **P2**.

### A4. dB spectrum with no floor, on an index axis (lines 47-49)
**What it does.** `20*log10(abs(FFT))` plotted against bin index (not Hz); zeros become minus infinity and the title says "bandwidth".
**Have it?** Yes, floors everywhere: `loudness.py:db(p, floor=1e-12)`, `stemcheck.py:power_db(floor=1e-14)`. Ours is better.
**Build.** Nothing; one test that no analysis JSON contains `-inf` or NaN (walk the output of `analyze` on silence). Effort **S**. Priority **P3**.

### A5. Occupied bandwidth, 99% (lines 53, 71, 107: MATLAB `obw`)
**What it does.** `obw` returns the frequency span that holds 99% of the signal power (0.5% cut from each tail). The script shows it for the original and for the filtered versions. (Definition from MATLAB documentation, *library knowledge, not checked*.)
**Why it matters.** A track whose bandwidth stops at 16 kHz, or 19-20 kHz with a sharp cliff, was a lossy file (MP3/AAC) before upload; one with a 22 kHz cliff was resampled. That decides how much high-frequency repair is possible and whether "masters to -6 dBTP with clean transients" can promise sparkle. We detect neither.
**Have it?** Only `hear/shape.py:spectrum_numbers` roll-off at 95%, a single number, blind to a cliff.
**Build.** `src/djai/lean/ears/bandwidth.py`: long-term average spectrum (A2), `obw99_hz` plus a cliff detector (drop of at least 25 dB within 1 kHz, found on the dB spectrum slope; report the cutoff in Hz and its steepness). Record as `source_quality: {obw99_hz, cutoff_hz|null, lossy_likely}` in the analysis JSON. Tests: white noise low-passed at 16 kHz by a 10th-order filter gives `cutoff_hz` within 300 Hz of 16 kHz; unfiltered noise gives null; a real-style spectrum tilt (pink) does not trigger; a 0.2 s clip returns null instead of guessing. Heuristic score, not a probability; limits: music with a natural 16 kHz roll-off (some old recordings) is flagged "possibly". Effort **M**. Priority **P1** (cheap, new, and changes what we tell the customer and how we master).

### A6. Windowed FIR designed for the wrong sample rate and order 10 (lines 60, 92)
**What it does.** `fdesign.lowpass('N,Fc', 10, 1200, 48000)` then `design(..., 'window')`: an 11-tap windowed FIR with cutoff 1200 Hz. The design rate (48 kHz) differs from the signal's (11.025 kHz), so the real cutoff is 1200 x 11025 / 48000 = **275.6 Hz** (*derived*); and 11 taps give a transition band of roughly 3.3 x 11025 / 11 = 3.3 kHz, wider than the cutoff itself, so there is almost no stopband. The comment calls it "half bandwidth" filtering; it is neither.
**Have it?** Ours takes the rate as a parameter everywhere: `ears/common.py:band_sos(rate, lo, hi, order)` uses `fs=rate`; `waveform.split_bands(x, rate, ...)`.
**Build.** A frequency-response contract test for each band helper: at 22.05, 44.1 and 48 kHz the -3 dB point is within 3% of the nominal edge and the stopband (one octave away) is at least 20 dB per 4th-order section pair down. Catches the day someone hard-codes a rate. Effort **S**. Priority **P2**.

### A7. Causal filtering with no delay compensation (lines 66, 103)
**What it does.** MATLAB `filter` (causal FIR) delays the output by (taps-1)/2 = 5 samples and the script then plots and plays it without correcting. For an audition that is harmless; for anything compared against the original (leak measurement, null tests) it is a bug.
**Have it?** Offline we use zero-phase filters (`sosfiltfilt` in `waveform.split_bands`, `band(..., zero_phase=True)`), and `stemcheck.alignment/lag_of` measures lag. But a streaming or preview path cannot use `sosfiltfilt`, and `band()` defaults to causal (`zero_phase=False`).
**Build.** A test that every filter helper used before a comparison (`band`, `split_bands` in both modules) preserves alignment: lag against its input is 0 samples for zero-phase and equals the documented group delay for causal use, using `stemcheck.lag_of`. Effort **S**. Priority **P2**.

### A8. A complementary low-pass / high-pass pair at one cutoff (lines 60-68, 92-107)
**What it does.** The script splits the song at 1200 Hz into a low-pass and a high-pass version and listens to each ("only the high frequencies above the half bandwidth are audible"). The idea is a crossover pair that should add back to the original.
**Have it?** Two splitters, two answers. `mix/overlap.py:90 split_bands` makes high as `pcm - low`, so low + high is exactly the input. `waveform.py:74 split_bands` filters three bands independently (4th-order Butterworth, `sosfiltfilt`, edges 150 and 2500 Hz). **Measured (my own calculation of the squared magnitudes at 44.1 kHz, 20 Hz to 20 kHz):** the three bands sum to 1 within **-0.20 dB / +0.28 dB**, worst at about 2.05 kHz, because the band-pass section is not power-complementary to its neighbours. This only affects the waveform view's colour balance, but it shows why the check should exist.
**Build.** Test: for each splitter, low + mid + high of white noise reconstructs the input within a stated tolerance (exact for `overlap.split_bands`, 0.35 dB for the waveform one); optionally derive mid as `x - low - high` in the waveform splitter so it is exact (the stems QA could then use the band split as a null test). Effort **S**. Priority **P2**.

### A9. Write, read back, and look again (lines 77-86, 112-119)
**What it does.** After filtering the script writes a WAV, reads it back and analyses the file that was written, not the in-memory array.
**Have it?** Yes, and better: `gainride.plan_encoder_correction` plans rides from the *decoded MP3*, and `ears/stream.py:decoded_wav` measures the delivered file. Same principle.
**Build.** Nothing new; confirm there is one test per output format that analyses the decoded file and not the buffer (grep suggests yes for MP3). Priority **none**.

### A10. Tiny, low-rate, 8-bit inputs as edge-case fixtures (the two WAVs)
**What it does.** The two files are 8-bit mono at 11,025 Hz, 2,713 and 11,218 samples (0.25 s and 1.02 s). 8 bits gives about 50 dB of signal to noise (6.02 x 8 + 1.76 dB, *derived*), a very high noise floor.
**Have it?** Our analysers have some guards (`band_collision` returns None under 4096 samples; `spectrum_numbers` pads), but no single test feeds every analyser a clip shorter than one FFT frame.
**Build.** `tests/test_short_inputs.py`: generate (never commit audio, DJAI-037) a 2,713-sample tone and noise at 11,025 Hz, 8-bit quantised, and run every analyser (`analyze`, `waveform`, `shape`, `stemcheck.measure`, `bandwidth`, `hum`) over it: no exception, no NaN, and fields that cannot be estimated are null rather than invented. Effort **S**. Priority **P2** (a customer uploading a 3-second voice memo must not crash the job).

## What this repository pair does not give us
No pitch, onset, tempo, loudness, noise-reduction or dynamics code exists in either repository. The only DSP in the pair is the FFT framing, band grouping and ballistics in the Teensy sketch and the textbook items in the MATLAB script. We already exceed both on loudness, true peak, onsets and beat tracking.

## Top 5 to build first

1. **`lean/specbands.py`: shared band grid and reducers (T1, T2, T3, T4, with A2 and A3).** Log/mel-hybrid edges derived from the rate, bands-per-octave from canvas width, mean/sum/tilt reducers, Welch PSD, calibrated dBFS amplitude spectrum. Everything else depends on it. Tests: contiguity, rate independence, white/pink flatness, sine calibration. Effort S.
2. **Spectrum strip in the analysis record and the customer view (T14, with T5/T6 level mapping).** 32 bands x 10 fps uint8 in the JSON (1.15 MB per hour before gzip), read by playback time in `site-v3/src/ui/spectrum.js`. This is the stream-only answer to "show the spectrum". Effort M.
3. **Ballistics, per-band peak hold and silence gate (T7, T8, T9).** `site-v3/src/ui/ballistics.js` plus `lean/viz.py` twin; time-based, frame-rate independent, no stuck peaks. Reuses the desk concept's constants. Effort S.
4. **Source-quality detectors: lossy cutoff / occupied bandwidth (A5) and mains hum (T13).** `ears/bandwidth.py` and `ears/hum.py`, fields in the analysis JSON; both are new capabilities that change what we tell customers and what the mastering step may promise. Effort M each.
5. **DSP contract tests (A6, A7, A8, A10, A1, A4).** Frequency-response at several rates, alignment lag, crossover sum (fix the 0.3 dB waveform split), short/8-bit inputs, no NaN/-inf. Cheap, and they guard every analyser above. Effort S.
