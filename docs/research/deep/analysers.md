# Deep dive: Sound-Analyser, MusicAnalyser, audio-analysis (3 Dec 2026)

Research note for the analysis plan (`docs/analysis/ANALYSIS-SPEC.md`). Nothing here is built. Sources were shallow-cloned into a scratch directory outside the repo and read as data; nothing from them was run. All three are GPL-3 or Apache-2 code; the owner said licences do not matter, so we write our own versions and copy no code. Formulas and constants are described in words.

**Method and limits.** Line numbers are from the default branch as cloned on 3 Dec 2026. "We have it" means I grepped `src/djai/lean/` and `site-v3/` and read the function named. None of the proposals has been measured on audio; every effort figure is my estimate (S ≤ 1 day, M 2–4 days, L > 4 days). Where I say a technique is "better" or "worse" than ours, that is reasoning from the code, not a listening or accuracy result.

**Repo sizes, honestly.**
* **Sound-Analyser** (adamstark): a JUCE plugin. About 3,000 lines of its own code on top of vendored JUCE, KISS FFT and Speex. The DSP is Gist (onset functions, YIN, MFCC, spectral features) plus the Stark–Plumbley chroma/chord code. **There is no BTrack and no beat or tempo code in this repo** (`grep -ri btrack` finds nothing; the owner's brief expected one). The onset functions are there; the beat tracking is not.
* **MusicAnalyser** (Seank23): a C# desktop app, about 6,000 lines of real code. The richest repo for peak picking, CQT, key, chord naming and spectrogram drawing. Much of its DSP is crude and some of it is buggy; those bugs are listed because they are lessons.
* **audio-analysis** (germanattanasio): a Node demo of IBM Watson speech-to-text with concept extraction on video. **It contains no audio DSP.** It is small; its findings are about pacing, timestamps and presentation, and half of them end in "do not adopt".

Findings: Sound-Analyser 14 (SA-1 to SA-14), MusicAnalyser 18 (MA-1 to MA-18), audio-analysis 8 (AA-1 to AA-8).

Paths below are relative to each repo: Sound-Analyser `Source/`, MusicAnalyser `MusicAnalyser/App/` (UI files as `UI/`), audio-analysis root.

---

## 1. Sound-Analyser

### SA-1. Complex-domain onset function
* **Where:** `Libraries/Gist/src/onset-detection-functions/OnsetDetectionFunction.cpp:143-190`, wrap helper `:209-225`.
* **What:** For each FFT bin it predicts the phase of the next frame by linear extrapolation (twice the previous phase minus the one before), wraps the error into ±π, and builds a distance from two parts: the magnitude change, and the magnitude times the sine of the phase error. The per-bin distances are summed into one number per frame. It needs two frames of phase history and one of magnitude. It is a simplified form of the Duxbury/Bello complex-domain method.
* **Have it?** No. `grid.drum_onsets` (`grid.py:365`) uses log-compressed magnitude flux only (log1p of 100×magnitude, ~23 ms frame, 5 ms hop, threshold = 1 s moving median + 0.3×std, 50 ms minimum gap). `energy.py:205` uses librosa's mel flux. Neither sees a note that changes pitch while its level stays equal (pad, string, bass glide): magnitude flux reads zero, phase deviation does not.
* **Build:** `src/djai/lean/onset.py` with `odf(x, rate, kind)` for `flux`, `complex`, `hfc`, `energy` (SA-2, SA-3). Use is QA first (see SA-3), not a new grid source. **Test:** synthetic clicks (all kinds fire on every click within 10 ms); a sine that steps 440→466 Hz at constant level (flux ≈ 0 at the step, complex-domain peaks there). **Effort:** S. **Priority:** P2.

### SA-2. High-frequency content onset function
* **Where:** `OnsetDetectionFunction.cpp:193-206`.
* **What:** Sum of magnitude weighted by bin number plus one. Very cheap; emphasises broadband transients (hats, clicks, snare) and ignores bass. Poor on soft or tonal onsets.
* **Have it?** Not as such. `downbeat.band_onset` (`downbeat.py:85`) takes band-limited rise, which covers kick and bass but not a hat-weighted view.
* **Build:** `kind="hfc"` in `onset.py`. Use as a second opinion on hat/clap lanes for the QA in SA-3. **Test:** hat-only burst train beats a kick-only train in HFC magnitude by > 6×. **Effort:** S (with SA-1). **Priority:** P3.

### SA-3. Three onset-function variants and what they teach about rectification
* **Where:** `OnsetDetectionFunction.cpp:63-88` (energy difference, positive part only), `:91-115` (absolute spectral difference), `:118-140` (positive-only spectral difference = flux).
* **What:** The absolute version counts decays as onsets (a release looks the same as an attack). The rectified versions count only rises. Gist offers both; its plugin exposes the absolute one (`Modules/SpectralDifference.h:46`), which is the worse choice for beats.
* **Have it?** Ours is rectified (`grid.py:386` clips differences at zero). Good.
* **Build (the part worth taking):** a **grid-agreement check**. For a finished grid, compute each ODF from SA-1/SA-2 on the mix, take its value at every beat ±30 ms, and report per ODF the share of beats that sit on an ODF peak. Put the three shares into the analysis record as `grid.qa.onset_agreement` with `kind: heuristic`. A track where flux says 90 % and complex-domain says 40 % has a grid on a transient the harmonic content does not follow. **Test:** a synthetic 120 BPM click track gives ≥ 0.95 on all; the same track shifted by half a beat in the grid gives < 0.2; a pad-only track with a correct grid gives complex > flux. **Effort:** M. **Priority:** P1 (grid accuracy is the headline item and today the only grid check is held-out drum spread).

### SA-4. YIN pitch with continuity bias
* **Where:** `Libraries/Gist/src/pitch/Yin.cpp:54-76` (cumulative-mean-normalised difference), `:78-110` (first local minimum under 0.1, else global minimum), `:112-123` (parabolic interpolation of the minimum), `:125-141` (if a local minimum exists within ±1 sample of the previous period, take that one instead), `:143-146` (period to Hz).
* **What:** The continuity rule makes a monophonic contour stick to its previous note unless the new one is clearly deeper. Quirks to avoid: the search starts at a fixed 30 samples (`:80`), so the max-frequency setter (default 1500 Hz, `:6`, floor logic `:20-23`) has no effect; the difference function is the direct O(N²) form.
* **Have it?** Partly. `hear/shape.py:80` calls `librosa.yin` (40–2000 Hz, 2048 frame) with no threshold logic of ours and no continuity. Nothing uses an f0 contour in analysis.
* **Build:** `lean/f0.py`: f0 contour of the **bass stem** (60–400 Hz, 2048 frame, 10 ms hop) with the continuity rule, voiced flag from the 0.1 threshold, output as per-bar dominant pitch class. Feeds key evidence (SA-5 family) and bass/kick overlap QA. **Test:** a synthetic bass line (known notes, sine + 2 harmonics) recovers pitch class on ≥ 95 % of bars; adding kick thumps at 55 Hz does not flip the result. **Effort:** M. **Priority:** P3 (key already uses bass chroma; gain unmeasured).

### SA-5. Chroma front-end: low-pass, decimate by 4, long window
* **Where:** `Libraries/Stark-Plumbley/Chromagram.cpp:295-327` (2nd-order Butterworth, cutoff a quarter of the sample rate: feed-forward 0.2929, 0.5858, 0.2929, feedback 0 and 0.1716; then keep every 4th sample), `:25` (buffer 8192 decimated samples), `:65` (a new chroma every 4096 input samples), `:329-339` (Hamming window).
* **What:** At 44.1 kHz this analyses 0–5.5 kHz at 11.025 kHz, bins 1.35 Hz apart, over a 0.74 s window refreshed every 93 ms. The long window gives clean low-note resolution (semitone spacing at C3 is 7.8 Hz); the decimation discards cymbals before the FFT.
* **Have it?** Different. `chords.beat_chroma` (`music/chords.py:104-117`) uses a constant-Q chroma from C3 over four octaves (treble) and from C1 over three (bass), 36 bins/octave, with `librosa.estimate_tuning`, medianed per beat. Ours runs up to C7 so hats and vocal harmonics can leak into the treble chroma.
* **Build:** an **ablation, not a replacement**: add a `band` argument to `beat_chroma` that limits the treble chroma to roughly 130–1,000 Hz (SA-6 shows the range their harmonics cover) and run `music/validate.py` with both. Same ablation harness carries MA-5 and SA-7. **Test:** on the validate sets the variant must not lose root accuracy by more than 1 point to be kept; unit test: a C-major triad plus white noise at 0 dB SNR keeps C as top pitch class in the band variant. **Effort:** S. **Priority:** P2.

### SA-6. Chroma by harmonic-weighted peak search
* **Where:** `Chromagram.cpp:200-240`.
* **What:** For each of 12 notes it looks at 2 octaves × 2 harmonics. For each of the four target frequencies (1×, 2×, 2×, 4× the note, so the 2× bin is counted twice) it finds the largest magnitude within ±2 bins (±2×harmonic bins for the higher harmonic) and adds that peak divided by the harmonic number. Peak search rather than bin sum makes it tolerant to detuning of about ±35 cents at C3.
* **Have it?** Ours folds a CQT instead, which has its own octave-folding; our templates for chords use 4 partials with decay 0.6 (`chords.py:40`). Equivalent in spirit; theirs is simpler and robust to a tuning error because the max is searched.
* **Build:** none as a replacement. Keep as a reference for an ablation row in SA-5's harness ("peak-search chroma"). Needs about 40 lines. **Test:** same as SA-5. **Effort:** S (inside SA-5). **Priority:** P3.

### SA-7. Half-power magnitude compression before chroma
* **Where:** `Chromagram.cpp:262-266` and `:286-290`: after the magnitude it takes the square root again.
* **What:** Compresses the dynamic range so a loud bass note does not swamp the harmonic content of the chord above it.
* **Have it?** Yes, differently: `chords.beat_chroma` applies log(1 + 10×normalised chroma) (`LOG_GAMMA`, `chords.py:42`). Theirs is a power law, ours a log. Not obviously better either way.
* **Build:** ablation row in the SA-5 harness: power 0.5 against log gamma 10. **Test:** same harness. **Effort:** S. **Priority:** P3.

### SA-8. Chord detector: suppress the fifth before matching
* **Where:** `Libraries/Stark-Plumbley/ChordDetector.cpp:61-72`.
* **What:** For every pitch class, subtracts 0.1 times its energy from the pitch class a perfect fifth above (because a note's third harmonic lands there), clamps at zero, and does it in place in index order, so later steps see already-modified values (an order dependence).
* **Have it?** We model overtones in the templates (`PARTIALS = 4`, `PARTIAL_DECAY = 0.6`, `chords.py:40-41`) instead of subtracting. Different route to the same goal.
* **Build:** an ablation row: fifth-suppression on the treble chroma before `state_scores`. Subtract from a copy so the result is order-independent. **Test:** a lone C note plus its natural overtones must not produce a G-rooted chord; harness as SA-5. **Effort:** S. **Priority:** P3.

### SA-9. Chord scoring: energy outside the chord, with per-type bias
* **Where:** `ChordDetector.cpp:204-217` (score = square root of the summed squared chroma on notes not in the chord, divided by (12 − number of chord notes) times a bias; the lowest score wins), `:75-126` (108 types: major, minor, diminished, augmented, sus2, sus4, three seventh types; bias 1.06 for most, 1.0 for the suspended ones; 3 or 4 notes), `:239-396` (profiles built as 0/1 note sets).
* **What:** A distance, not a similarity. Dividing by (12 − N) stops a four-note chord winning by having a smaller outside area. The biases are hand-tuned.
* **Have it?** Ours is cosine template matching with a bass bonus, a seventh penalty and a Viterbi smoother over 61 states (`chords.py:42-47`, `viterbi`). Ours has temporal smoothing and a no-chord state; theirs has neither. Theirs has diminished, augmented and sus types we do not have.
* **Build:** none for scoring. The **chord-type list** is worth taking only if the customer view wants more than major/minor (it does not: the owner's list has no chords). **Priority:** P3. Recorded for completeness.

### SA-10. Spectral flatness, crest and centroid as written
* **Where:** `Libraries/Gist/src/core/CoreFrequencyDomainFeatures.cpp:36-65` (centroid in bin numbers, not Hz), `:69-99` (flatness on magnitude plus one, so quiet spectra read near 1), `:103-135` (crest = largest squared magnitude over mean squared magnitude), `CoreTimeDomainFeatures.cpp:218-241` (zero crossings counted with a "greater than zero" test, so exact zeros count as negative).
* **What:** The "+1" in flatness is a regularizer that makes the measure level-dependent; do not copy. Spectral **crest** is the useful one: high on a clean tone, low on noise.
* **Have it?** `energy.py:196-203` has centroid and flatness through librosa, and a time-domain crest (`crest_db`). No spectral crest.
* **Build:** `spectral_crest` per bar on the **melody and bass stems** as a "tonal or noisy" score for the stem-quality check (`ears/stemcheck.py`): a melody stem with a low crest is leaking drums. **Test:** pure tone crest > 20×, white noise < 8× (synthetic). **Effort:** S. **Priority:** P3.

### SA-11. Mel filter bank (13 triangular filters) and its bugs
* **Where:** `Libraries/Gist/src/mfcc/MFCC.cpp:40-53` (power spectrum through the bank), `:63-80` (unnormalised DCT-II times 2), `:82-122` (filter centres), `:124-127` (mel = 1127×ln(1+f/700)); `Modules/MelFrequencySpectrum.h:61` forces 44,100 Hz whatever the host rate.
* **What:** Bugs: the mel step uses integer division (`MFCC.cpp:98`), the conversion back hard-codes 22,050 Hz (`:100`), and the module ignores the sample rate. So the bank is wrong at any rate but 44.1 kHz.
* **Have it?** Yes and better: `sections.boundary_features` (`sections.py:358`) takes 13 MFCCs per bar via librosa.
* **Build:** none. Lesson for QA: every rate-dependent constant must be tested at 44.1 and 48 kHz; add one unit test in our own feature code that a feature computed at 44.1 and 48 kHz on the same signal agrees within 5 %. **Priority:** P3.

### SA-12. One FFT shared by all spectral features
* **Where:** `Audio Analysis/AudioAnalysisManager.cpp:75-170` (one `gist.processAudioFrame` per frame, then every enabled analysis reads the same magnitude spectrum or the raw buffer), `:50-72` (registry of modules).
* **What:** Each module declares its input type (raw buffer or magnitude spectrum); the manager computes the spectrum once.
* **Have it?** No. Counting what I found: `energy.py:193` (STFT 2048/512), `downbeat.py:107` (own rFFT frames, 46 ms), `grid.py:380` (23 ms frames), `sections.py:35,358` (CQT chroma, MFCC), `music/chords.py:109-113` (two CQT chromas), `setplan.estimate_key` (CQT chroma). Different sizes mean limited sharing, so the saving is unknown.
* **Build:** first **measure**: `tools/qa/` script that counts STFT/CQT calls and wall time per stage on one song at the High Precision tier. Only then decide on a cache keyed by (signal id, n_fft, hop, window). **Test:** the cache returns arrays equal to a fresh computation (`np.allclose`). **Effort:** M. **Priority:** P3 until the measurement exists (the owner's +90 % / +250 % High Precision time is the motive).

### SA-13. Live plot: scroll history, normalise to the displayed maximum
* **Where:** `PluginEditor.cpp:184-262` (the plot is rescaled each repaint to the largest value in the visible history), `:129` (timer every 50 ms, 20 fps), `Audio Analysis/AudioAnalysisManager.cpp:174-184` (512-slot history shifted by one per value), `:261-325` (vectors longer than 512 are resampled to 512 by a polyphase resampler; shorter ones drawn as they are).
* **What:** Auto-gain per plot hides absolute level but always fills the box. Colours: pale steel blue line for scalars, yellow-green for vectors on a near-black (34,34,34) ground.
* **Have it?** No time-feature ribbon on the site; the lanes (`site-v3/src/app/world/lanes.js`) show band waveforms only.
* **Build:** none directly. Takeaway for any preview feature ribbon (a flux or energy line under the waveform): normalise to the *visible window* maximum, not the track maximum, and say so in the label, or the zoomed view looks empty. **Test (site):** `site-v3/test` unit test that a normaliser with a window of 10 s returns 1.0 at the window maximum and ≤ 1.0 elsewhere. **Effort:** S. **Priority:** P3.

### SA-14. Pitfalls to turn into tests
* **Where:** `Libraries/Gist/src/Gist.h:305-343` (frame is passed to the FFT with no window at all; rectangular leakage), `:85-87` (spectrum stored as frame/2, dropping the Nyquist bin), `Modules/FFTMagnitudeSpectrum.h:60` (author comment "this shouldn't happen" on a path that zero-fills).
* **What:** Unwindowed FFT frames smear tonal energy into the neighbours and make peak picking and flatness worse.
* **Have it?** All of ours use a Hann window (`grid.py:376`, `downbeat.py:101`, `leadsheet.py:376`). `stems_local` uses scipy's default window.
* **Build:** an AST-light unit test `tests/test_dsp_hygiene.py`: for each function in `lean/` that calls `np.fft.rfft`, assert it is multiplied by a window within the same function (grep-style test, with an allowlist for convolution uses). **Effort:** S. **Priority:** P3 (prevention, not a customer feature).

---

## 2. MusicAnalyser

### MA-1. FFT stage: window choice, mirror folding, dB normalisation
* **Where:** `App/DSP/Scripts/BasicFFTProcessor.cs:44-103` (window: rectangle, Hamming, Hann or Blackman–Harris, `:74-81`; defaults `:35-38`: Hamming, dB mode); frame `Prefs.cs:17` = 4096 samples; dB output `:90` is 20·log10 of (bin + its mirror bin) minus 20·log10 of the frame length; frequency scale `:102` = FFT size / sample rate / pitch factor.
* **What:** It adds the mirrored upper half onto the lower half (to recover the energy a real-signal FFT splits in two) and subtracts a fixed frame-length term so a full-scale sinusoid reads near its true level. **Bugs worth knowing:** the magnitude is taken as |real + imaginary| (`:87-88`), not the root of the sum of squares, so it is phase-dependent by up to √2; the linear-mode weighting `(0.5 + i/(2N))` uses integer division and is always 0.5 (`:94`).
* **Have it?** No dB spectrum anywhere in `lean/` for display. Analysis features are stored as numbers.
* **Build:** `lean/spectrum.py: frame_spectrum_db(x, rate, n=4096, window="hann")` returning dB relative to full scale with coherent-gain correction (divide by the window sum, not by N). Basis for MA-12 and MA-13. **Test:** a full-scale sine at an exact bin reads −6.02 dBFS (one-sided) ±0.2; the same with Hann reads the same after correction; a phase sweep of the sine changes the reading by < 0.1 dB (the MA-1 bug fails this test). **Effort:** S. **Priority:** P2.

### MA-2. Spectrum smoothing: mean of the last 3 frames
* **Where:** `App/DSP/DSPMain.cs:275-295` (per-bin mean over the last `SMOOTH_FACTOR` frames, `Prefs.cs:19` = 3); applied only in live mode (`DSPMain.cs:127-128`).
* **What:** A 3-tap box average over time. Cheap, symmetrical, makes a bar flicker less but lags a hit by a frame and treats attack and release the same.
* **Have it?** No.
* **Build (our own improvement):** for the preview spectrum use asymmetric smoothing in the browser: attack coefficient fast (≈ 1 frame), release time constant ≈ 120–200 ms, plus a peak-hold dot that falls at a fixed dB per second. These are my starting values, not theirs; tune by eye. **Test:** `site-v3/test`: a step from −60 to −10 dB reaches 90 % within 2 frames; the way back takes ≥ 6 frames; no overshoot above the input. **Effort:** S. **Priority:** P2.

### MA-3. Sparse-kernel constant-Q transform
* **Where:** `App/DSP/Scripts/CQTProcessor.cs:109-157` (kernel build), `:57-107` (apply). Defaults `:42-47`: 5 octaves, 48 bins/octave from 32.7 Hz.
* **What:** Quality factor Q = 1 / (2^(1/bins) − 1) (`:123`, 68.3 at 48 bins). One kernel row per bin: a Hamming-windowed complex exponential of length ⌈Q·fs/f_k⌉ (`:134`), FFT'd and thresholded so it is sparse; the CQT is then one FFT of the signal times the sparse matrix. Frame length is the next power of two above Q·fs/f_min: about 92,000 samples at 44.1 kHz (2.1 s) for the lowest bin. dB mode is relative to the frame maximum (`:94-96`). **Bugs:** the sparsity threshold tests the raw real and imaginary parts, not their magnitude, so every negative value is zeroed (`:147`); a fixed factor 1000 is applied (`:155`).
* **Have it?** Yes, and better: librosa CQT in `chords.py` and `setplan.py` with tuning handled.
* **Build:** none. One idea: 48 bins/octave (quarter tones) gives tuning resolution of 25 cents; our 36 bins/octave gives 33 cents. For the tuning estimate in MA-14, 36 bins plus librosa's parabolic tuning estimate is already finer. **Priority:** P3 (record only).

### MA-4. Harmonic-product-style fundamental finder
* **Where:** `App/DSP/Scripts/HPSDownsamplerProcessor.cs:47-81`. Defaults `:37-41`: 2 extra harmonics, 2× interpolation, magnitude exponent 2, floor 1.
* **What:** Adds a floor to the spectrum, builds copies shrunk by 2 and 3 (each output bin is the **mean** of 2 or 3 input bins, not a decimation, `:83-99`), multiplies the copies bin by bin, takes the 1/2 power, subtracts the floor, then linearly interpolates ×2 (`:101-116`) to regain resolution. The product peaks at a fundamental whose harmonics line up even when the fundamental itself is weak. **Bug:** it adds the floor to the input array in place (`:55-56`), so the caller's spectrum is altered.
* **Have it?** No (grep of `lean/` for harmonic-product / subharmonic finds nothing).
* **Build:** `lean/f0.py: hps_fundamental(spectrum_db, rate)` on the **bass stem** to find a "missing fundamental" bass (small speakers; 808 whose fundamental is under 40 Hz but whose harmonics show). Output the bass fundamental per bar and use it to refine `mix/keyclash.py` and the kick/bass overlap check. **Test:** synthetic tone with harmonics 2–5 only and no fundamental returns the fundamental within 3 %; a noise frame returns `None`. **Effort:** M. **Priority:** P2 (bass root decides Camelot clashes and is where chroma is weakest).

### MA-5. Soft band-limit as a power law
* **Where:** `App/DSP/Scripts/SpectrumFilterProcessor.cs:80-88`. Defaults `:35-38`: 200 Hz low cut, 2,000 Hz high cut, attenuation factor 1.
* **What:** Gain below the low cut is (f / cut) raised to 20×factor; above the high cut it is (cut / f) raised to 20×factor. A steep, smooth skirt, not a brick wall; applied to the spectrum before peak picking so the melody band wins over kick and hats.
* **Have it?** No band weighting in key estimation: `setplan.estimate_key` (`setplan.py:137-181`) sums the OTHER and BASS stems and uses the whole CQT chroma.
* **Build:** key-evidence ablation (same harness as SA-5): weight the chroma bins by a smooth 150–2,000 Hz band before folding. **Test:** a C-major triad at 100–600 Hz with a 40 Hz sine added at −3 dB: unweighted chroma is biased toward the sine's note; weighted chroma ranks C first. **Effort:** S. **Priority:** P2.

### MA-6. Spectral peak picking: mean-plus-threshold, cluster merge, sidelobe prune
* **Where:** `App/DSP/Scripts/ByMagnitudeDetector.cs:64-145`. Defaults `:39-42`: threshold 25 dB above the mean (`:64`), keep the 90 loudest (`:75-80`), merge peaks within 2.8 % frequency (`:100`), drop a peak that sits 8 dB or more below its neighbour (`:133`).
* **What:** A three-step clean-up: threshold, collapse each frequency cluster to its loudest member, then remove "residual" peaks beside a big one (window sidelobes and leakage). The 2.8 % merge radius is about half a semitone (5.9 %/2).
* **Have it?** Peak picking in time exists (`grid.py:396`, scipy `find_peaks` in `genre.py:102`, `stemcheck.py:134`). No spectral-peak list; `music/clash.py:124` picks strongest peaks for roughness, so a shared helper would serve it.
* **Build:** `lean/spectral_peaks.py: pick_peaks(spec_db, freqs, above_mean_db, merge_pct, side_db)` with the same three steps, reusing for the roughness part of `clash.py`. **Test:** three sines plus Hann sidelobes produce exactly 3 peaks; two sines 1 % apart merge into one, 8 % apart stay two. **Effort:** S. **Priority:** P3.

### MA-7. Semitone-grid peak search with a low-register neighbour guard
* **Where:** `App/DSP/Scripts/PitchByMagnitudeDetector.cs:47-122`. Defaults `:40-43`: up to 10 notes, magnitude threshold 0.1 of the way from the mean to the maximum, tolerance 2.8 %, tuning offset 0 cents.
* **What:** Walks 12×octaves note frequencies (shifted by the live tuning, `:71`), takes the maximum within ±2.8 % (`:82-100`), and accepts it if the window's mean magnitude is above mean + 0.1×(max − mean) (`:114`). **Below 200 Hz** a note is dropped if its magnitude differs from the previous note's by more than a quarter of the larger one, keeping the larger (`:102-110`): an adjacent-bass-note leakage guard.
* **Have it?** The CQT chroma folds the same information; the leakage guard has no counterpart.
* **Build:** inside MA-4's `f0.py`: a bass-note picker that, for notes under 200 Hz, applies the neighbour-ratio rule to the bass stem's CQT before taking pitch classes. **Test:** two bass notes a semitone apart, the first at −12 dB, return only the louder; the same pair at equal level returns both. **Effort:** S. **Priority:** P3.

### MA-8. Peak by slope sign change with a rise requirement
* **Where:** `App/DSP/Scripts/BySlopeDetector.cs:54-69`, slope helper `:74-84`.
* **What:** A peak is a place where the central-difference slope goes from positive to negative, the bin is 25 dB above the mean, and the mean of the three previous slopes exceeds 3 (so flat humps are refused).
* **Have it?** scipy `find_peaks` with `prominence` does the same job more robustly.
* **Build:** none. **Priority:** P3 (record only).

### MA-9. Kick-thump removal by peak density
* **Where:** `App/DSP/Scripts/RemoveKickNoiseProcessor.cs:49-76`. Defaults `:33-35`: below 200 Hz; peaks within 2.5×2.5 % frequency of each other and within 5 dB of each other are deleted as a pair.
* **What:** A kick is broadband at low frequency, so many closely spaced, similar-level peaks appear in 30–200 Hz at once. Deleting them keeps bass notes (isolated peaks) and removes the thump.
* **Have it?** A kick detector exists (`grid.kick_strength`, `grid.py:184`) using the drum stem; nothing measures kick bleed into the bass stem.
* **Build:** `kick_in_bass(spec_db)` = share of 30–200 Hz peaks inside clusters of the MA-9 kind; as a QA number on the **bass stem** (`ears/stemcheck.py`): a bass stem with kick bleed misleads bass-note and key work. **Test:** synthetic bass stem with added 50 Hz decaying kicks scores > 0.5; the same without kicks < 0.1. **Effort:** S. **Priority:** P3.

### MA-10. Key from a pitch-class histogram and diatonic-set membership; relative-minor and mode rules
* **Where:** `App/Analysis/Analyser.cs:143-162` (find key), `App/Analysis/Music.cs:192-206` (score of each major scale = sum of the pitch-class shares of its seven notes), `:209-220` (it is the relative minor if the pitch class six degrees up, the relative minor's tonic, occurs more often than the major root), `:223-266` (mode: add `MODAL_ROOT_DIFF` = 4.0 percent points, `Prefs.cs:26`, to both candidate tonics, take the most common pitch class, and read its degree in the major scale as Dorian (2), Phrygian (3), Lydian (4), Mixolydian (5), Locrian (7)). Notes counted over the last 10,000 detected notes (`Prefs.cs:20`, `Analyser.cs:129-137`).
* **What:** A simple, explainable alternative to profile correlation. The mode step names modal tracks, which a major/minor label hides.
* **Have it?** Our key is better-founded: Krumhansl correlation (`setplan.py:161-172`) and an Albrecht–Shanahan profile Viterbi over bars (`chords.py:53-54`, `decode_key` `:241-258`) with relative-key margin (`relative_margin`). We output major/minor only and Camelot has no mode.
* **Build:** `mode` label for the analysis record: from the key's bar-share chroma, compute the 7 diatonic degrees' energy for each of the 7 modes of the detected tonic region and report the best mode only when it beats major/minor by a stated margin; `kind: heuristic`. **Test:** synthetic Dorian scale melody (D–E–F–G–A–B–C) with a D drone returns "D Dorian" not "C major" or "D minor"; an ordinary major melody does not return a mode. **Effort:** M. **Priority:** P3 (mixing is by Camelot; customers rarely need a mode).

### MA-11. Chord naming from semitone intervals
* **Where:** `Music.cs:268-447` (rule cascade), `:450-494` (extension names).
* **What:** Given intervals above the root: 4 and 7 = major family (+2 → add9/9/11/6/9, +9 → 6, +10 → 7, with +1/+3 → 7♭9/7♯9, +11 → maj7); 3 and 7 = minor family (m6, m7, m9, mM7); 2 and 7 or 5 and 7 = sus2/sus4 with sevenths; 3 and 6 = dim, dim7 (+9), m7♭5 (+10); 4 and 8 = aug; a lone 7 = power chord. If no triad fits it tries once more with a fifth added (`:444-445`).
* **Have it?** Our states are 61 (`chords.py`: triads and sevenths, trust only root and major/minor per its docstring). No extension naming.
* **Build:** none for customers (chords are not on the owner's list). If chord names are ever shown, a deterministic cascade like this is the testable way to name them. **Test would be:** table of 40 interval sets to names. **Priority:** P3.

### MA-12. Spectrogram storage: 8-bit levels with a per-frame scale
* **Where:** `Scripts/SpectrumQuantiserProcessor.cs:33-42` (divide by the frame maximum / levels, floor; default 256), `DSPMain.cs:297-...` (stores the scale), `Spectrogram/SpectrogramHandler.cs:111` (restores magnitudes by the per-frame scale).
* **What:** Compact one-byte-per-bin frames with the frame's own scale kept next to it, so a note's absolute magnitude can be recovered and the picture still uses its full 0–255 range in quiet passages.
* **Have it?** Our waveform JSON already does the same idea for bands: uint8 against one track-wide scale with gamma 0.6 (`waveform.py:133-143`, 6 bytes per column, ≈ 220 kB per 4 minutes).
* **Build (customer analysis view):** `waveform_v2.json` sibling `spectrogram.json`: ~96 log-frequency bins (30 Hz–16 kHz), 20 frames per second, uint8 of dB over a fixed −80..0 range (track-wide scale, not per frame, so quiet intros stay dark as they are). 4-minute song: 4,800 × 96 = 460 kB raw, much less gzipped (my estimate: ≈ 150–250 kB). The browser draws it on a canvas under the waveform. **Test:** round trip dB → uint8 → dB within 0.5 dB; JSON size ≤ 600 kB for a 4-minute stereo song; the page test asserts the strip is hidden when the field is absent. **Effort:** M. **Priority:** P2.

### MA-13. Spectrogram drawing: frame rate limiter, monotonic timestamps, grey image, interpolation switch
* **Where:** `DSPMain.cs:132-162` (write a frame only if frames-so-far per second ≤ `SPEC_UPDATE_RATE` / playback rate, `Prefs.cs:31` = 30; only if the current time is at or past the largest stored time; clear everything when the scripts change or on a time jump), `AppController.cs:736` (timer interval 1/30 s), `UI/SpectrogramViewer.cs:187-199` (one pixel per frame × bin, grey), `:358-360` (nearest-neighbour when zoomed in, bilinear otherwise), `:293-306` (zoom by dividing the view by 1.1 per wheel step, clamped to the image).
* **What:** The rate limiter keeps frame spacing even when the user changes playback speed; refusing out-of-order timestamps means a seek never writes garbage into the picture; the grey image is mapped through colour at draw time.
* **Have it?** No spectral view. Our waveform data is precomputed (150 columns/s), so none of the live-write logic is needed. The draw choices apply.
* **Build:** in the site's strip (MA-12): draw with `imageSmoothingEnabled = false` when pixels per frame ≥ 2 and true below; zoom factor 1.1 per wheel step; colour via a 256-entry lookup built once. **Test (site):** a unit test of the zoom clamp (never outside [0, length], width ≥ 1 frame). **Effort:** S (with MA-12). **Priority:** P2.

### MA-14. Note error in cents, and tuning as a reported number
* **Where:** `Music.cs:11` (1 cent = 0.05778 %, correct: 2^(1/1200) − 1 = 0.0578 %), `:64-93` (note lookup: fold the frequency down by octaves into 31.78–63.56 Hz, match a table at octave 1 within ±2 %, error in cents = % error / 0.05778), `:47-50` (index = 12·(log2 f − log2 32.7)), `Analyser.cs:71-72` (mean of the cents errors per frame), `DSPMain.cs:208-210` (the app feeds a tuning offset back).
* **What:** The tool reports how far the music sits from A440 in cents and re-tunes its note table to match.
* **Have it?** Half. `chords.beat_chroma` calls `librosa.estimate_tuning` (`chords.py:106`) and uses it internally ("one tuning per song", docstring `:17`), but the value is **not in the output** and `ANALYSIS-SPEC.md` has no tuning field (grepped). `mix/keyclash.py` and `music/clash.py` therefore treat two songs in "the same Camelot key" as compatible even if one is 40 cents flat of the other, which sounds out of tune when mixed.
* **Build:** expose `key.tuning_cents` (A4 offset, signed, −50..+50) in the analysis record, from the existing librosa estimate (no new DSP); and make `keyclash.key_rule` add a penalty from the cents difference between decks after any pitch shift planned (`mix.tempo_frames`). **Test:** synthetic chord progressions with A4 = 430, 440, 450 Hz report −40 ± 8, 0 ± 8, +39 ± 8 cents; `key_rule` of an A-minor song at 0 cents against one at −40 cents reads worse than against one at −5 cents. **Effort:** S. **Priority:** P1 (cheap; improves harmonic mixing and the customer's key display honesty).

### MA-15. Chord probability by weighted heuristics (do not copy the idea of a "probability")
* **Where:** `Analyser.cs:324-394`. The weights in the sum are visible at `:388`: 1.1 for root loudness, 1.0 for how often the root occurred, 2.3 for fewer extensions, 1.8 for a lower root, 2.5 for not suspended, 1.0 for fifth present, 0.7 for the same root as the previous chord; each feature is centred and scaled by its maximum absolute value, and "probability" is (score + 1) / sum(score + 1) × 100.
* **What:** A hand-weighted ranking. Calling the output a percentage is the kind of claim `AGENTS.md` forbids.
* **Have it?** Our chord decoder uses margins and says they are heuristic.
* **Build:** take the **priors** only, as small additive terms in `chords.state_scores`: a penalty for extensions (we already have `SEVENTH_PENALTY`), a persistence bonus (we have `CHANGE_COST`). Nothing new to build. **Priority:** P3.

### MA-16. Notes, chords and key as time-aligned blocks on the spectrogram
* **Where:** `Spectrogram/SpectrogramHandler.cs:88-160` (note segments: consecutive frames with the same note extend one segment; a gap shorter than `SPEC_NOTE_DIFF` = 10 frames is bridged, `Prefs.cs:33`), `:221` (chord blocks of `SPEC_CHORD_BLOCK` = 50 frames, `Prefs.cs:35`), `:321` (key blocks of `SPEC_KEY_BLOCK` = 200 frames, `Prefs.cs:36`); drawing in `UI/SpectrogramViewer.cs:379-416`: note line width = zoom ratio ×2 clamped 1–12 px (`:379`), alpha = magnitude share of the loudest note, clamped 127–220 (`:384`), chord bar colour from confidence, alpha 200 (`:400`); labels drawn centred on the block.
* **What:** The picture carries the analysis: coloured bars with the name inside, brighter when the evidence is stronger.
* **Have it?** The data: `decode_key` returns `segments` with start bar, end bar, key and Camelot (`chords.py:249-253`) and per-bar chords. No customer view draws them.
* **Build (customer analysis view):** a thin **key strip** under the waveform: one block per `segments` entry, aligned by bar to seconds (the waveform JSON already carries bars), Camelot code as text, block alpha from the segment's evidence margin, colour from a fixed 12-hue Camelot wheel. For songs with `key_changes = 0` it is one long block, so the strip must stay small and unobtrusive. **Test:** site unit test: with 3 segments the strip has 3 blocks whose widths sum to the track width ± 1 px; with 0 changes 1 block; a build test that the JSON field is optional. **Effort:** M (data pass-through plus strip). **Priority:** P1 (the owner asked for key as a customer item, and a key that changes mid-song is invisible today).

### MA-17. Rainbow ramp and how not to use it
* **Where:** `Analyser.cs:78-99`: value is mapped to a red-to-green ramp for the lower half and green-to-blue for the upper half; used for note shares (`:108`, saturating at 14.3 %: 10000/7 hundredths of a percent) and for chord confidence (30–60, `SpectrogramViewer.cs:400`).
* **What:** Three-stop RGB ramp, hard to read for colour-blind viewers and not perceptually uniform.
* **Have it?** Our waveform uses fixed band colours (`waveform.py:56-60`: blue, amber, white). No value ramp.
* **Build:** for the spectrogram (MA-12) use a perceptually uniform ramp (a viridis-like 256-entry table) and test its lightness is strictly increasing; for pitch classes use 12 fixed hues. **Test:** computed lightness of the table is monotone. **Effort:** S. **Priority:** P2 (inside MA-12).

### MA-18. Adaptive analysis timer and periodic memory release
* **Where:** `AppController.cs:396-413` (interval = last execution time but not below `MIN_UPDATE_TIME` = 10 ms, `Prefs.cs:23`; or fixed in manual mode), `DSPMain.cs:156-160` (forces a garbage collection each second of audio).
* **What:** The analysis loop runs as fast as the machine allows without queueing frames; the forced collection is a workaround.
* **Have it?** The site scales device pixel ratio by a pixel budget (`site-v3/src/app/world/live.js:135`) and pauses on hidden tabs (`ui/parts.js:12-15`). That already covers the same problem.
* **Build:** for the MA-12 strip, draw only when the visible region or cursor changed (dirty flag), and cap canvas work at 30 fps; no new module. **Test:** a counter in the draw function shows 0 draws over 10 idle frames. **Effort:** S. **Priority:** P3.

---

## 3. audio-analysis (small; no audio DSP)

### AA-1. Real-time pacing of a file feed
* **Where:** `src/utils.js:30-70`. Chunk size 16,000 bytes by default (`:34`); after each chunk it waits chunk-bytes × 1000 / (sample rate × 2) milliseconds (`:64`), so a 16 kHz mono 16-bit feed advances at real time (500 ms per chunk).
* **What:** Makes a file behave like a live stream so results do not arrive before the audio would have played.
* **Have it?** No; our engine is offline. But the site is stream-only and has no test that drives it as a live player.
* **Build:** a QA helper `tools/qa/paced_feed.py` that serves a test song to the site's player in real-time-paced chunks, so the preview and any live view are tested against a slow source (buffer underrun, seek during playback). **Test:** the helper's own test: total time of a 10 s clip is 10 s ± 5 %. **Effort:** S. **Priority:** P3.

### AA-2. Word timestamps are relative to the stream start; add the start offset
* **Where:** `src/views/videoplay.js:95` (timestamp of a result = first word time + the player's current time when streaming started), `:138-140` (pause stops the stream and stores the position; play restarts it from there).
* **What:** Each streamed recognition session restarts its clock at zero; the app adds the session's media offset to get absolute time.
* **Have it?** Yes, in effect: our ASR runs on the whole file, and `analyze._words_off_the_late_stem` (`analyze.py:160`) applies the stem alignment lag to the words.
* **Build:** none. Lesson for tests: a regression test that words from a segment starting at t = 30 s land in the record at absolute time. **Priority:** P3.

### AA-3. Concept relevance tiers: 0.9 and 0.7
* **Where:** `src/concepts.js:98-109`. Relevance above 0.9 shows a "high" icon, above 0.7 "middle", otherwise "low".
* **What:** Turns a continuous score into three visible tiers.
* **Have it?** Genre shows a family with `score_kind` (`ANALYSIS-SPEC.md` decision 6), no tiers.
* **Build:** if we show genre or section labels, show tiers (for example "strong / moderate / weak") from **calibrated bands** of our own heuristic score, never their 0.9/0.7. **Test:** the band edges come from a file in the repo and a test asserts the mapping is monotone. **Effort:** S. **Priority:** P3.

### AA-4. De-duplicate and queue items shown one at a time
* **Where:** `src/concepts.js:73-90` (a new concept is added only if its text was not shown before), `:93-139` (a queue shows one item, then waits 2,000 ms for the next; fade-in "slow").
* **What:** Keeps a live panel readable when many results arrive at once.
* **Have it?** n/a: our results are final, not streamed.
* **Build:** none. If the site ever reveals analysis results as they come in (a progress view during a long job), reveal one at a time at 1–2 s gaps and never repeat an item. **Priority:** P3.

### AA-5. Model choice by sample rate
* **Where:** `src/views/selectmodel.js:29-30` (models listed as 8 kHz or 16 kHz).
* **What:** Narrowband models are picked for telephone-quality audio.
* **Have it?** Whisper takes 16 kHz audio; we resample (`lyrics.py`).
* **Build:** none. **Priority:** P3.

### AA-6. Sending text to a cloud NLP service
* **Where:** `app.js:51-60` (the transcript goes to a hosted concept API).
* **What:** Per-session transcripts leave the server.
* **Have it?** n/a.
* **Build:** **do not adopt.** Customer audio and its derived text are deleted at ready (ledger DJAI-157); any third-party text call would break it. Recorded so nobody proposes it later. **Priority:** n/a.

### AA-7. Fetching media from a video site
* **Where:** `youtube.js:50` (parses the site's stream map to fetch media).
* **What:** Pulls audio from a video platform by scraping its player data.
* **Have it?** No, and we should not.
* **Build:** **do not adopt** (platform terms, copyright, and our product takes uploads only). **Priority:** n/a.

### AA-8. Playback-state-driven analysis on/off
* **Where:** `src/views/videoplay.js:138-147` (start the recogniser on play, stop on pause, remember the position).
* **What:** Analysis is tied to the player state so nothing runs while paused.
* **Have it?** n/a for server analysis; relevant to MA-12/MA-18 on the site.
* **Build:** the preview spectrum (MA-2) and any live strip must stop their loops on pause as well as on hidden tab (`parts.js` handles hidden). **Test:** with the audio element paused, the draw counter stays at 0. **Effort:** S. **Priority:** P3.

---

## 4. What is not in these repos (so nobody looks again)

* No beat tracker, tempo estimator or downbeat code in any of the three. BTrack is not in Sound-Analyser.
* No section, structure or genre code.
* No loudness (LUFS, true peak) or limiter code, so nothing for the −6 dBTP master.
* No waveform renderer beyond MusicAnalyser's min/max column (`UI/CustomWaveViewer.cs:341-390`: 128 samples per pixel by default, minimum and maximum of each column, scaled over the full 16-bit range and drawn at 90 % height). Ours (`waveform.py`: three bands, RMS and peak, 150 columns/s, gamma 0.6) is richer, so I made no finding of it.

## 5. Top 5 to build first

Ranked by customer impact, then by cost.

| # | Build | From | Goes in | Test (automated) | Effort | Priority |
|---|---|---|---|---|---|---|
| 1 | **Key strip in the analysis view** (one block per key segment, Camelot label, aligned to the waveform bars) | MA-16 | `site-v3` strip under the waveform; field pass-through of `decode_key.segments` in the analysis record (`ANALYSIS-SPEC.md` PR-4) | block count and widths from a 3-segment fixture; absent field hides the strip | M | P1 |
| 2 | **Tuning in cents in the record, and detune-aware key clash** | MA-14 | `key.tuning_cents` from the existing `librosa.estimate_tuning` in `music/chords.py`; penalty in `mix/keyclash.py:key_rule` | synthetic A=430/440/450 recovered within ±8 cents; clash ordering by cents | S | P1 |
| 3 | **Onset-agreement grid check** with flux, complex-domain and HFC functions | SA-1, SA-2, SA-3 | new `lean/onset.py`; result in `grid.qa.onset_agreement` | click track ≥ 0.95; half-beat shifted grid < 0.2; pad track: complex above flux | M | P1 |
| 4 | **Key front-end ablation** (band-limited chroma 130–1,000 Hz with a soft power-law skirt; half-power compression; peak-search chroma; fifth suppression) measured on `music/validate.py` before any change to `setplan.estimate_key` | SA-5, SA-6, SA-7, SA-8, MA-5 | `music/chords.py` options; `validate.py` table | triad plus noise stays on its root; keep a variant only if root accuracy does not drop more than 1 point | S–M | P2 |
| 5 | **Spectrogram strip and preview spectrum** (uint8 log-frequency spectrogram JSON, perceptual colour table, asymmetric smoothing, dirty-flag drawing) | MA-1, MA-2, MA-12, MA-13, MA-17 | `lean/spectrum.py` plus `spectrogram.json` beside `waveform_v2.json`; `site-v3` canvas | dB round trip within 0.5 dB; sine at −6.02 dBFS; JSON ≤ 600 kB per 4 minutes; smoothing step response | M | P2 |

Next in line: MA-4 (fundamental finder on the bass stem, P2), SA-12 (measure STFT duplication before any cache, P3), MA-10 (mode label, P3).

Not measured: none of the five has been run on audio. Accuracy claims for items 3 and 4 wait for the public sets the research session names (`ANALYSIS-SPEC.md` decision 7); item 2 and the strip items are checked by synthetic and fixture tests only.
