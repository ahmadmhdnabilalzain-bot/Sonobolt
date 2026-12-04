# Deep study: three small BPM detectors (3 Dec 2026)

**Repos read (shallow clones, source read, nothing run):**
`scaperot/the-BPM-detector-python` ("repo A", 177 lines), `panagiop/the-BPM-detector` ("repo B", 76 lines of MATLAB, the original repo A is ported from), `shunfu/python-beat-detector` ("repo C", 128 + 93 lines, a live spectrum-threshold beat flasher).
**Status of everything below: proposed.** Nothing is built. Heuristic scores are not probabilities.

## How this was done, and its limits

- I read the files line by line. File:line references are to the clones as of 3 Dec 2026 (`bpm_detection/bpm_detection.py`, `bpm_detection/bpm_detection.m`, `beatDetector.py`, `recorder.py`).
- **I did not run any code from these repos.** Where a claim says "measured", I re-implemented the *structure* in my own scratch script (own code, PyWavelets 1.8 + SciPy 1.18, synthetic 44.1 kHz tracks: 50 Hz decaying-sine kick + optional off-beat noise hats, 30 s, 3 s windows). Those numbers show how the *described algorithm* behaves on **synthetic clicks only**. They are not measurements on real music or on our songs 01–40, and say nothing about listening quality. The scratch scripts are not committed (AGENTS.md: no frozen copies).
- The brief names three earlier studies (vynull #360, VirtualDJ/music-tempo #367, analysers #365). I read #360 and #367 for overlap. #360 already has windowed-phasor coherence (F1), prior-weighted tempo choice (F4), per-band adaptive flux normalisation (F10), attack placement (F12), encoder delay (F13). #367 has IOI clustering and multi-agent tracking. Repo A/B's idea of **DWT octave bands + ACF** is not in either; their ACF-of-an-envelope is the same family as the Go code #360 rejected as "mono-mix front end" (`bpm.go:430–530`).
- What we have today (grepped `src/djai/lean/` on main befbf7a): Beat This `final0` tracker (`grid.estimate_beats`), constant-fit `grid.comb_fit` (phase coherence ±4 %, least squares), `grid.dominant_period` (10 ms IBI histogram mode), `grid.refine_grid` (Kalman/RTS tempo curve), `grid.drum_onsets` (log-magnitude flux, 23 ms window, 5 ms hop, 1 s moving median + 0.3·std), `analyze.snap_grid_to_drums` (librosa onset strength at 22.05 kHz, hop 110). **We have no tempo estimator that works from the audio without the neural beat tracker**: `analysis/bpm_window.py` is a stub until PR-3 (#351) and has no independent evidence. We have no wavelet, no autocorrelation tempo, and no ACF anywhere except stem lag finding (`analyze._lag`, `mix/align.py`).
- Audit side: `hear/texture.py:136` `codec_traces` (lowpass cliff ≥ 25 dB within 600 Hz above 10 kHz, 16-bit-grid share), `hear/shape.py:90` (`dc_offset`, `digital_silence_share`), `levels.true_peak` (4× inter-sample peak), `audio_io.true_peak_dbtp / integrated_lufs` (ffmpeg ebur128). These serve the "does generated audio sound real" ear, not an upload-time audit record. None of the three repos has any audit technique beyond a silence guard (see "Not in these repos").

## Count and verdict

| Repo | Findings | Honest summary |
|---|---|---|
| A: the-BPM-detector-python | 12 | One genuinely new building block (DWT band envelopes → ACF). Several bugs, each a ready-made test case. |
| B: the-BPM-detector (MATLAB) | 6 | Small: 76 lines, same algorithm as A. Adds 50 %-overlap windows and one cascade bug that is a useful negative example. |
| C: python-beat-detector | 8 | Real-time, spectrum thresholds, PyQt4/Qwt5. Mostly lessons *not* to copy; two small usable ideas. Python-2-era code that does not run on modern NumPy as written. |

None of the repos estimates a **beat offset** (first-beat phase) or a sub-BPM-accurate tempo. None has a confidence value that means anything.

---

# Repo A — scaperot/the-BPM-detector-python

Algorithm in one paragraph (`bpm_detection.py:72–126`): take a 3 s window, run a 4-level `db4` discrete wavelet transform, rectify each detail band after a "one-pole filter", decimate all bands to one common rate, remove each band's mean, add the bands (plus the final approximation) into one envelope, autocorrelate it, and take the largest ACF value between the lags for 220 and 40 BPM. The file's tempo is the median of the per-window values. It follows Tzanetakis, Essl and Cook, "Audio Analysis using the Discrete Wavelet Transform".

### A1. DWT octave-band envelopes summed into one onset signal — **P2, M**

- **Where:** `bpm_detection.py:77–103` (levels = 4, `pywt.dwt(..., "db4")`, rectify, decimate by `2**(levels-loop-1)`, subtract mean, sum), `:108–112` (final approximation added).
- **What it does:** each `db4` level halves the rate, so at 44.1 kHz the bands are L1 11.0–22.1 kHz, L2 5.5–11.0, L3 2.8–5.5, L4 1.4–2.8 and A4 0–1.4 kHz (arithmetic from the halving). Each band is rectified, so a note or drum hit becomes a bump instead of a carrier wave; all bands are brought to one rate (fs/16 = 2756 Hz) and summed. There is **no FFT, no frame, no hop**: the onset signal has 0.36 ms steps.
- **Do we have it?** No. Our onset functions are spectral flux (`grid.drum_onsets`, `analyze.snap_grid_to_drums`). Neither is band-split by octave. `grep pywt|wavelet` in `src/` finds nothing.
- **Is theirs better?** For tempo evidence from the mix alone: different, and cheap (measured **0.81 s for a 240 s synthetic track**, single thread, including a 3 s ACF per window). Its errors are not correlated with Beat This's, which is what an independent estimator needs. For beat *placement* it is worse (see A12).
- **Build:** `analysis/tempo_acf.py::dwt_envelope(x, rate) -> (env, env_rate)` written from the description (own code; use `scipy.signal`/`pywt` filter banks, or our own `db4` taps from a public table). Use it **only as a second tempo estimator** feeding Package B item 14 (disagreement flag) and PR-3's candidate list. Not an onset detector for the grid.
- **Test (automated):** synthetic kick+hat tracks at 80, 90, 100, 110, 120, 124, 128, 135, 140, 150, 160, 174 BPM at 22.05, 44.1 and 48 kHz: estimated tempo within 0.5 % of the true value (my scratch re-implementation was within 0.05 % on all twelve at 44.1 kHz even unrefined, and within 0.01 BPM refined; see A4; I ran 44.1 kHz only, the other two rates are the test's job). Plus: all-zero input returns `status: not_run`, not a number.
- **Effort/priority:** M, P2 (P1 if PR-3 wants an independent check before shipping the window).

### A2. One-pole "envelope follower" and the filter that does nothing — **P3, S**

- **Where:** `bpm_detection.py:93` and `:109`: `signal.lfilter([0.01], [1 - 0.99], cD)`.
- **What it does:** the intended filter is `y[n] = 0.01·x[n] + 0.99·y[n-1]`, a leaky integrator with pole 0.99 (MATLAB original, `.m:28`, writes `[1 -0.99]`). In Python, `[1 - 0.99]` is the one-element list `[0.01]`, so the filter is `0.01/0.01 = 1`: **the identity**. No smoothing happens. Because it is applied *before* decimation, the intended time constant (100 samples) would differ per band: about 4.5 ms in L1 (22.05 kHz) up to 36 ms in L4 (2.76 kHz).
- **Effect:** none visible on my clean synthetic tracks (identical results with and without, both correct on all 12 tempos). Effect on real music: not measured.
- **Do we have it?** The same filter form exists in `generative/compose/polish.py:26` (`lfilter([1 - af], [1, -af], mono)`), written correctly.
- **Build:** nothing to build. When A1 is built, add a unit test on the smoother alone: impulse response decays by the pole per sample, DC gain 1. It is the cheapest guard against this exact bug.
- **Test:** `lfilter` impulse response `h[n] = 0.01·0.99^n`; step response → 1.0 within 1 %. **P3, S.**

### A3. Sample-rate bookkeeping bug: the reported BPM is 2× for tempos below ~110 — **P2, S (as a test)**

- **Where:** `bpm_detection.py:78` `max_decimation = 2 ** (levels - 1)` (= 8) used at `:79–80` for the lag window and at `:124` for the BPM; but `:98` decimates band `loop` by `2**(levels-loop-1)` from rate `fs/2**(loop+1)`, i.e. every band ends at `fs/2**levels = fs/16`.
- **Measured (my re-implementation of the structure, divisor 8 as in the file vs 16):**

| true BPM | 80 | 90 | 100 | 110 | 120 | 128 | 140 | 174 |
|---|---|---|---|---|---|---|---|---|
| divisor 8 (as written) | 160.0 | 180.0 | 200.0 | 220.1 | 120.0 | 128.0 | 140.0 | 174.0 |
| divisor 16 | 80.0 | 90.0 | 100.0 | 110.0 | 120.0 | 128.0 | 140.0 | 174.1 |

  With the wrong divisor the beat lag of slow tracks lands below the lag window and is reported as 2×; faster tracks are only right because the *two-beat* lag (twice as long, wrongly scaled by 2) lands in the window. So a 128 BPM result can be "right" by cancelling errors.
- **Do we have it?** Nothing similar. This is the classic multi-rate bug we would build into A1.
- **Build:** a property test, not a feature: `tempo_acf` must recover BPM across **all** of 70–180 on a synthetic grid at three sample rates. If the decimation constant is wrong anywhere, the test fails for a *range*, not at one tempo.
- **Test:** the 12-tempo × 3-rate table of A1. **P2, S.**

### A4. Search range 40–220 BPM, lag resolution, no sub-lag refinement — **P3, S**

- **Where:** `:79–80` `min_ndx = floor(60/220·fs/8)`, `max_ndx = floor(60/40·fs/8)`; `:119`, `:123–124`.
- **What it does:** the lag range is wide (40–220 BPM) and octave decisions are not made here. The answer is a whole-sample lag, no interpolation. At fs/16 one lag sample is **0.10 BPM at 128, 0.18 at 174** (arithmetic: 60·2756/(lag−1) − 60·2756/lag). Without refinement my re-implementation was off by up to 0.07 BPM (150 → 149.93, 160 → 159.94); with a 3-point parabola on the ACF peak, ≤ 0.01 on all twelve.
- **Ours:** `grid.dominant_period` bins inter-beat intervals at 10 ms (2.1 % of a 128 BPM beat, ≈ 2.7 BPM) and then takes a median of the beats within 10 % of the mode, followed by `comb_fit`'s least squares; fine for the grid. PR-3's default window is 70–180.
- **Is theirs better?** "Search wide, decide late" is the right idea (it matches Package B item 9). The refinement is not needed if we hand the coarse value to `comb_fit` as `period0`.
- **Build:** in A1's output, return `lag_s` refined by a parabola plus the unrefined candidates, ±3 % wider than the window, and let `fold_to_window` pick. **Test:** parabolic result within 0.05 BPM on the 12-tempo set; candidates include the true tempo's ×½ and ×2 when they lie in 40–220. **P3, S.**

### A5. Raw ACF argmax is octave-unstable: measured — **P1, M**

- **Where:** `:115–124` (`numpy.correlate(.., "full")`, un-normalised, argmax in the window).
- **What it does:** the "full" un-normalised ACF at lag L has (N − L) terms, so shorter lags are favoured. The highest peak is taken with no prior, no check at 2L or L/2.
- **Measured (my re-implementation, 10 windows of 3 s each; share of windows within 3 % of the true tempo; "median" = reported tempo):**

| pattern (tempo given) | median reported | windows right |
|---|---|---|
| kick on every beat, 128 | 128.0 | 10/10 |
| kick on every beat, 172 | 172.1 | 10/10 |
| accented: kick 1.0 / 0.6 alternating, 128 | 128.0 | 7/10 |
| accented, 172 | **86.0** | 4/10 |
| half-time: kick on 1, snare on 3 (4-beat cycle), 128 | **64.0** | 0/10 |
| same, 172 | **86.0** | 0/10 |
| 2-step breakbeat feel, 128 / 172 | **64.0 / 85.8** | 0/10 |

  Normalising the ACF by (N − L) makes it **worse** (accented 128 → 64, kick-every-beat 172 → 43). So the triangular bias is doing a useful job; removing it needs a prior.
- **Ours:** PR-3 `fold_to_window` plus Package B item 9 (prior-weighted choice) exactly address this. What this repo adds is a *measured set of failure patterns* and a way to produce the candidates.
- **Build:** `acf_candidates(env, env_rate, lo=40, hi=220, k=4) -> list[{bpm, score, support_2x, support_half}]`, where `support_2x` is the ACF at 2L divided by the peak (a strong value means L is one of two equal beats and the real beat may be L or 2L). Feed to `fold_to_window` as the "evidence" argument. **Test:** the table above as a parametrised test: the true tempo (or its ×½/×2) is in the top 3 candidates in 100 % of patterns; after `fold_to_window` with window 70–180 the reported value is the DJ-convention one (172 → 172, 86 allowed only as `alternate`). **P1, M.**

### A6. Band sum without per-band normalisation: measured, and normalising it was *worse* — **P3, S (negative result)**

- **Where:** `:99`, `:103` (each band loses its mean, nothing else, and the bands are added).
- **Measured:** 128 BPM kick plus 60 random broadband noise bursts per 30 s (no beat relation), windows right within 3 %:

| burst level | plain sum (as in repo) | each band divided by its std first |
|---|---|---|
| 0 | 10/10 | 6/10 |
| 0.5 | 10/10 | 0/10 |
| 2.0 | 4/10 | 0/10 |
| 5.0 | 1/10 | 1/10 |

  Reason: the sine kick lives only in the lowest band; dividing every band by its std amplifies the four noise-only bands up to the level of the one informative band.
- **Why it matters:** #360 F10 recommends per-band adaptive normalisation for *flux*. It is not a free win for a band-sum ACF on bass-heavy music. Any normalisation we add must be tested on a track where only one band carries the beat.
- **Build:** none. If A1 is built, include this synthetic as a regression test so nobody "improves" the sum with per-band whitening. **Test:** the table row `burst 0.5` must stay at ≥ 8/10 windows. **P3, S.**

### A7. Per-band ACF votes instead of one summed signal — **P2, M**

- **Where:** repo A never does this; it sums at `:103`/`:112`. The paper's own idea of "which band carries the beat" is thrown away at that point.
- **Idea (ours, from the structure):** compute the ACF candidate of each of the five bands separately (L2–L4 and A4 are most useful; L1 is mostly cymbal). Report `band_agreement` = number of bands whose top candidate (after octave folding) is within 1.5 % of the summed result. A beat carried by kick and hat in different bands agrees across bands; a tonal lead or vocal vibrato does not.
- **Do we have it?** No band-wise tempo vote anywhere (`downbeat.py` votes on beat *phase* from stems, not on tempo).
- **Caveat:** not measured beyond the synthetic above (kick-only → 1 informative band, so agreement is trivially 1/5; the idea needs real music to show value).
- **Build:** `tempo_acf.band_votes()`, stored in `bpm.evidence.band_agreement` with its method string. **Test:** synthetic with kick at 128 in the low band and hats at 128 in the top band → both bands agree; synthetic with a 128-BPM kick and a 3-against-4 hat pattern → the two bands disagree (flag raised). **P2, M.** Effect on real tracks: unmeasured; would need PR-11's annotated tempo sets.

### A8. Window scheme, median, and the silent-window bug — **P2, S**

- **Where:** `:136` default 3 s windows (CLI `--window`), `:149` `bpms = numpy.zeros(...)`, `:152–167` loop, `:161–162` `if bpm is None: continue`, `:167` `samps_ndx += window_samps`, `:172` `numpy.median(bpms)`.
- **What it does:** non-overlapping windows, one tempo per window, median. Three bugs: (1) a window the code rejects (all-zero band, `:105`) executes `continue` *before* `samps_ndx` advances, so **every later window re-reads the same silent samples and is also rejected**; one digital-silence window anywhere ruins the rest of the file. (2) Rejected windows stay 0 in `bpms`, so the median is pulled toward zero. (3) The window can never contain more than ~6 beats at 128 BPM (3 s), so ACF at 4 beats is already near the window end.
- **What is worth taking:** the windowed idea itself plus the **fraction of windows that agree** with the median as a stability number. On my synthetic set it separated stable patterns (10/10) from accent-ambiguous ones (4–7/10). **Limit:** a wrong octave that is wrong *consistently* also scores 10/10 (the half-time patterns above agree at 64 in every window). It measures stability, not correctness. Also, the peak-height ratio `ACF[lag]/ACF[0]` (B3) barely moves with noise (0.833 → 0.815 for noise ×3) so do not use it as a confidence.
- **Ours:** none at tempo level. Package B items 10 (windowed-phasor coherence) and 13 (tempo-change flag) cover the same need with a better method (phasor coherence, #360 F1); this just reuses the window plumbing.
- **Build:** in `tempo_acf.windowed(env, hop_s=1.5, win_s=6.0)` → per-window tempo, `agreement` (share within 1.5 % of the winning octave cluster), skipped windows excluded not zero-filled. **Test:** a file with a digital-silence window in the middle still returns the same tempo from the remaining windows (the repo's own bug as the test); `agreement == 1.0` on a steady synthetic; `< 1.0` on a track whose tempo steps 120 → 132. **P2, S.**

### A9. `peak_detect`: tie guard that cannot trigger, and `abs` — **P3, S**

- **Where:** `:64–69` and `:119–121`.
- **What it does:** `peak_detect` takes `max(abs(data))`, finds positions where `data == max_val`, falls back to `-max_val`. Then `if len(peak_ndx) > 1:` is meant to detect ties but `peak_ndx` is the 1-tuple from `numpy.where`, so it is always 1; the guard never fires. Using `abs` means an ACF trough (anti-correlation) deeper than any peak would be returned.
- **Measured:** on 100 synthetic windows (5 tempos × 2 seeds × 10 windows) the `abs` rule chose a different lag than a plain `argmax` in **0 of 100**. Not a problem on this data. Claim stays "code path exists", not "was triggered".
- **Build:** use `scipy.signal.find_peaks` with prominence on the ACF and return the top-K (A5). **Test:** a two-equal-peak ACF returns both. **P3, S.**

### A10. Speed and numerics — **P3, S**

- **Where:** `:86`, `:90`, `:115`.
- **What it does:** `pywt.dwt` per level on the raw 3 s window (the first level runs at the full 44.1 kHz), then `numpy.correlate(full)`, O(N²) direct form on 8268 samples (3 s at fs/16). Fine at 3 s, 16× slower per doubling of the window.
- **Measured:** 240 s synthetic, 80 windows, 0.81 s total (one core, this container).
- **Build:** ACF by FFT (`irfft(|rfft(x, 2N)|²)`) when windows grow beyond 3 s (A8 proposes 6 s), and feed the DWT a signal already low-passed and decimated to 22.05 kHz if L1 (11–22 kHz, mostly cymbal and noise) is unused. **Test:** FFT ACF equals `np.correlate` to 1e-9 on random input; runtime under 2 s for 240 s of audio on the CI runner (generous). **P3, S.**

### A11. Input handling and silence guard — **P3, S**

- **Where:** `:31–54` `read_wav`: `wave` + `array.array("i", ...)` assumes **32-bit PCM**; a 16-bit or 24-bit file is mis-parsed. Interleaved stereo is read as one channel of double length at the file's sample rate, so left and right samples alternate in one signal and every rate-dependent number is wrong. `:105` the only guard: if the final approximation is all zeros return "no audio data".
- **Ours:** `audio_io.load` decodes through ffmpeg to float32 stereo and `to_mono` takes the channel mean. Immune to these bugs.
- **Take:** the idea of a **per-window "has signal" check** that skips and reports instead of crashing. We should record, per analysed window, `valid` (energy above −70 dBFS RMS), and the analysis block's `confidence` must say how many windows were valid. See C4 for the threshold.
- **Test:** an all-zero 6 s, a 6 s of −90 dBFS dither, and a 6 s track with 30 % leading silence all return the same tempo as the track without the silence. **P3, S.**

### A12. First-beat offset: absent; envelope fold is biased late — **P3 (negative result)**

- **Where:** nothing. Repo A returns a tempo only; no phase, no offset.
- **Measured (own re-implementation, 18 synthetic cases: tempos 100/128/150, true offsets 0.123/0.37/0.211 s, jitter 0 or 5 ms):** folding the DWT envelope at the known period and taking the best phase gives a **median error of +10.5 ms (late), IQR 5.6 to 15.7 ms, max 16.3 ms**. Reason: the summed rectified low band peaks at the maximum of the kick, not at the attack, and the `db4` cascade adds its own delay.
- **Is it better than ours?** No. Our beat times come from Beat This and `snap_grid_to_drums` (shift by the median offset to drum hits within ±80 ms). Package A item 1 (attack-rise at the 10 % point, ±15 ms) is the right direction; this result is a concrete reason **not** to place beats from a rectified-envelope peak. (I also tried the same fold with `grid.drum_onsets`; the synthetic kick's long sine decay made that comparison unreliable and I do not report it.)
- **Build:** nothing. **Test worth keeping for item 1:** envelope-peak offset is later than the 10 % attack-rise offset on the same kick by ≥ 5 ms (documents why the rise is used). **P3.**

---

# Repo B — panagiop/the-BPM-detector (MATLAB)

76 lines; the author of the Python port (repo A) cites it as its source. Same algorithm, with two differences worth recording. Counted honestly: **6 findings**, two of which repeat A at a lower value.

### B1. 50 %-overlap windows — **P2, S**

- **Where:** `.m:16` `buffer(s, 3*fs, 3*0.5*fs)`; `.m:76` `median(estBPM)`.
- **What it does:** 3 s windows with 1.5 s hop (repo A has none). Twice the estimates per file; they are correlated, so the median is not twice as certain.
- **Ours:** none (see A8). **Measured:** with a step tempo (120 → 132 BPM at 15 s) and 3 s/1.5 s windows my re-implementation gave `120.0 ×10, 132.0 ×8`; the change appears exactly at the window that no longer overlaps the old half. A step is localised to within one hop (1.5 s) without any beat tracker.
- **Build:** the `hop_s` argument of A8's `windowed()`; use it for Package B item 13 (tempo-change flag): a change point exists if two consecutive agreeing runs of ≥ 3 windows differ by > 2 %. **Test:** the step track yields one change point within ±1.5 s of the true step; a steady track yields none. **P2, S.**

### B2. Cascade overwrites the approximation with the filtered detail — **P3, S (negative example)**

- **Where:** `.m:26` `[ca(loop), cd(loop)] = dwt(ca(loop-1))`, then `.m:28` `ca(loop).data = filter(0.01, [1 -0.99], cd(loop).data)`.
- **What it does:** the next level decomposes the (smoothed) **detail** of the previous level, not its approximation. After level 1 the signal is already the 11–22 kHz band; later levels split that band further. There is no low band at all: `ca(5)` (`.m:48`) is the filtered detail of level 4. The paper's design (and repo A) descends the *low* band.
- **Measured (own re-implementation of this variant), windows right within 3 % at 100/128/150 BPM:** kick + off-beat noise hats: **10/10** at all three; sine kick only (no hats): **1/10, 3/10, 0/10** (repo-A structure: 10/10 at all three). So the MATLAB variant works only when the track has broadband content in the upper bands; a pure low-frequency kick (808) is invisible to it. Real kicks have a click, so how often this bites on real music is **not measured**.
- **Also:** `.m:30` builds `final_signal` from `abs(cd)` of the *unfiltered* detail, so the one-pole smoothing never reaches the ACF except via the final band.
- **Build:** none. Test pitfall to keep: a **bass-only (808) pattern must be recovered** by any tempo estimator we build (kick-only synthetic, 100–150 BPM). **P3, S.**

### B3. `v(i)` (ACF peak height per window) is computed and never used — **P3, S**

- **Where:** `.m:72` `[v(i), p(i)] = max(cM2(:,i))`; `v` is not read again.
- **Measured:** peak height divided by the zero-lag value (a normalised "peak strength") on the synthetic 128 BPM track with white noise added at 0×, 1×, 3×: **0.833, 0.831, 0.815**. It hardly responds to noise, so it is a poor confidence number.
- **Take:** do not add `peak/zero-lag` as a confidence. Use A8's agreement share (and the PR-3 octave flag). **Test:** none; documented so nobody tries it. **P3.**

### B4. Median of per-window tempos is wrong when windows split between octaves — **P1, S**

- **Where:** `.m:76` (and repo A `:172`).
- **What it does:** `median(estBPM)`. If half the windows say 128 and half say 64, the median is **96**, a tempo that exists in no window and in no octave (computed: `numpy.median([128]*5 + [64]*5) = 96.0`).
- **Ours:** `grid.dominant_period` takes the *mode* of a histogram, so it chooses a bin. Any median over per-window values in our new estimator must not repeat this.
- **Build:** cluster the window tempos in log₂ space (bins of ±3 %), take the cluster with most windows (ties → the one nearer the PR-3 window centre), report the median *inside* the cluster, and record `octave_ambiguous: true` with both clusters when the runner-up has ≥ 30 % of the windows. **Test:** `[128]*5+[64]*5` → 128 or 64 (not 96) with the flag; `[128]*9+[64]` → 128, no flag. **P1, S** (lives in `analysis/bpm_window.py`, PR-3).

### B5. Lag → BPM mapping is off by one sample, with a whole-file time axis — **P3, S**

- **Where:** `.m:56–57` ACF keeps `correl(length/2+1:end)` (index 1 is lag **0**); `.m:62` `time = (1:length(s))./(fs/16)` (index 1 is "1 sample"); `.m:65–66` BPM = 60 ./ time masked to 40–220.
- **Effect:** every lag is one sample too long (about 0.1 BPM at 128). The axis is built from the length of the *whole file*, not the 3 s window, so it is only correct because the mask later cuts it down. Cosmetic here, but it is the sort of mapping error that costs 0.1 BPM and then 9 ms of drift over a 2-minute track (spec 3.3 arithmetic: 0.01 BPM → 9 ms; 0.1 BPM → 90 ms).
- **Build:** the 12-tempo test of A3/A1 catches it; add `max error < 0.05 BPM` after refinement. **P3, S.**

### B6. Commented-out anti-alias filter and mono mix — **P3, S**

- **Where:** `.m:7–11` `butter(4, 1/4)` low-pass (cutoff a quarter of Nyquist = 5.5 kHz at 44.1 kHz) and `s = mean(s')` are commented out.
- **What it shows:** the author tried a pre-low-pass and dropped it; the `db4` stages are their own anti-alias filter. Stereo is *not* summed, so the file is processed as whatever `wavread` returned.
- **Ours:** `audio_io.to_mono` (channel mean). **Build:** none; for A1, test that a left-only and a right-only copy of a track give the same tempo as the mono mix. **P3, S.**

---

# Repo C — shunfu/python-beat-detector

A live "flash an LED to the beat" tool: it reads the default audio input, takes a 4096-sample FFT, and fires when low-frequency energy exceeds a running mean. `beatDetector.py` (128 lines), `recorder.py` (93), a Qt4/Qwt5 GUI (`ui.py`, `ui_plot.py`, generated). **8 findings, five of them "do not build".** It is built for a stream, not a file; most things it does are done better by our offline code.

### C1. Energy-versus-running-mean beat criterion with a flat-spectrum fallback — **P3, S**

- **Where:** `beatDetector.py:39–47` (`low_freq` = FFT bins below 1 kHz; `bass` = first half of those, i.e. roughly < 500 Hz), `:52–53`:
  `y_avg > 10 and (bass_avg > cumulative_avg*1.5 or (low_freq_avg < y_avg*1.2 and bass_avg > cumulative_avg))`.
- **What it does:** a beat when the bass band is 1.5× its running average, **or** when the spectrum is nearly flat (low band < 1.2× the whole-band mean) and bass is merely above its running average. The second branch is the interesting one: it catches tracks where the bass is not dominant.
- **Ours:** `grid.drum_onsets` uses log-magnitude flux with an additive threshold (1 s moving median + 0.3·std). Ours is level-invariant and spectrally flexible; the ratio test here is level-dependent through `y_avg > 10` (see C6).
- **Take:** the idea "if no band stands out, fall back on the bass relative to its own history" as one extra branch for a tempo estimator that sees only a mix. Low value because Beat This does not need it. **Test:** only if A1 ships and a flat-spectrum synthetic (white-noise kick) fails it. **P3, S.**

### C2. Tempo from single wall-clock inter-beat intervals: jitter arithmetic — **P3 (lesson)**

- **Where:** `recorder.py:14–15, 21–24` (`BUFFERSIZE = 2**12`, `secToRecord = 0.1` → `buffers_to_record = int(44100·0.1/4096) = 1`, so each analysis chunk is 4096 samples = **92.9 ms**); `beatDetector.py:57, 66` `bpm = int(60 / (curr_time - prev_beat))` with `curr_time = perf_counter()` read when the *GUI* timer fires, not at capture.
- **Arithmetic (not measured):** a beat time is quantised to one chunk, so uniform error std = 92.9/√12 = 26.8 ms per beat time; an IOI has ≈ 38 ms std = 8 % of a 469 ms beat at 128 BPM, i.e. single-IOI readings between about 118 and 140 BPM (±1 std), and `int()` truncates downward. Averages over 4 to 24 IOIs (`:67–86`) shrink this, but the first readings are poor.
- **Ours:** `comb_fit` fits all beats at once by least squares; this is the correct way. **Build:** nothing. Keep as the argument against ever reporting tempo from consecutive IOIs in a live feature. **P3.**

### C3. Octave "stickiness" gate — **P3, S**

- **Where:** `beatDetector.py:67–74` (seed: first four values above 60 BPM; then accept a new value only if `abs(mean - bpm) < 35`), `:84–86` (keep the last 16 of at most 24 values).
- **What it does:** a 35 BPM absolute window around the running mean. A true tempo change of > 35 BPM (or an octave jump 70 ↔ 140) is *rejected*, so the reading locks to whichever octave the first four IOIs fell in. Resets only on silence (`:89–93`).
- **Ours:** the opposite problem: PR-3 wants octave decisions made with a window and a prior, not by the order of arrival. **Take:** nothing, except a **relative** (±8 %) hysteresis for any live display of a tempo-change flag. **P3.**

### C4. Silence gate as a "new song" reset, and what its threshold means in dBFS — **P2, S**

- **Where:** `beatDetector.py:52` (`y_avg > 10` required for a beat), `:89–93` (`y_avg < 10` clears `bpm_list`, `low_freq_avg_list` and the button text); `recorder.py:73–87` (`ys` = (|X[k]| + |X[N−1−k]|)/100, first 10 % of bins, i.e. below about 2.2 kHz).
- **Arithmetic (stated assumption: white-noise-like signal, int16 samples, 4096-point FFT, no window):** a bin magnitude is about 0.89·σ·√4096 = 57·σ; two folded bins ≈ 113·σ; /100 → 1.13·σ. So `y_avg = 10` ≈ σ of **about 9 LSB ≈ −71 dBFS RMS**. For bass-heavy music the threshold sits at a different level. The magnitude of a tonal signal scales differently, so treat −71 as order of magnitude only.
- **Ours:** no silence audit exists for uploads. Present: `energy.py:188` (ignore frames > 40 dB under max inside the energy calculation), `fullsongs.song_end_cut_bar` (bars 20 dB under the median), `hear/shape.py:90` (`digital_silence_share` for generated clips), `structure/checks.py:13` (`SILENT_DB`). Uploads (up to 8 h DJ mixes, `web/jobs.py:262`) get no leading/trailing/internal silence report.
- **Build:** `analysis/audit.py::silence_report(x, rate)` → `{lead_s, tail_s, longest_gap_s, gaps: [{start_s, end_s}], digital_zero_share, rms_floor_dbfs: -70}` using 100 ms RMS frames and a −70 dBFS RMS floor (state it as a convention, not a measurement). Use: (a) Package A item 3 (hot-start padding needs `lead_s`), (b) tempo windows skip silent windows (A8, A11), (c) a long gap in an uploaded mix is a track boundary hint. **Test:** synthetic 4 s zeros + music + 3 s zeros + music + 2 s zeros → the three spans found to ±100 ms; −90 dBFS dither counts as silence; −50 dBFS does not. **P2, S.**

### C5. FFT folding: two mirror halves summed, off by one bin, no window — **P3 (do not copy)**

- **Where:** `recorder.py:76` `left, right = numpy.split(numpy.abs(numpy.fft.fft(data)), 2); ys = left + right[::-1]`; `:74` `if not data:` raises for a NumPy array; `:50` `numpy.fromstring` (binary mode removed in current NumPy); `:69` `len(data) / mult` (float) into `reshape`.
- **What it shows:** `right[::-1][k]` is `X[N−1−k]`, but the conjugate partner of `X[k]` is `X[N−k]`, so the fold is one bin off; no window means rectangular-window leakage; magnitudes of both halves added double-count the energy. The module fails on a current NumPy and Python 3 as written.
- **Ours:** `grid.drum_onsets` uses a Hann window, 1024-sample frame (`n_fft = 2**round(log2(0.023·rate))`), `rfft`, log compression. Better. **Build:** nothing. **P3.**

### C6. Absolute thresholds: a scale-invariance test we do not yet have — **P2, S**

- **Where:** `beatDetector.py:52, 89` (`10` in raw FFT-magnitude units) and `:113` fixed plot axis 0–100000; `recorder.py:33` `paInt16`.
- **What it shows:** the detector silently depends on the input level; a −20 dB quieter recording stops triggering. Our detectors are mostly ratio-based (`drum_onsets` threshold adds a multiple of `flux.std()`).
- **Build:** a **gain-invariance property test** for analysis functions that should not care about level: `tempo_acf`, `drum_onsets`, `comb_fit` inputs, the new `silence_report` expressed in dBFS (this one *should* change; the test asserts it does by exactly the gain). Parametrise gains 0.01, 0.1, 1.0 and require identical tempo, and onset times within one hop. **Test:** exactly that, on a synthetic. Cheap and catches a whole class of bug. **P2, S.**

### C7. Same buffer processed many times: the `newAudio` typo — **P3 (lesson)**

- **Where:** `beatDetector.py:29–30` returns early `if not input_recorder.has_new_audio`; `:98` resets `input_recorder.newAudio = False`, a **different attribute** that nothing reads. `has_new_audio` is set to `True` by the recorder thread (`recorder.py:56`) and never cleared. The GUI timer fires every 1 ms (`:116`).
- **Effect (from reading, not run):** the same 93 ms buffer is analysed on every timer tick until the recorder thread overwrites it, so `low_freq_avg_list` fills with duplicates. A "cumulative" average of the last 25 to 50 entries covers a fraction of one buffer, not the intended seconds, so the 1.5× criterion mostly compares a frame to itself. `recorder.audio` is also written by the recorder thread while the GUI reads it, with no lock.
- **Ours:** none of our code streams. If `listener/` ever does, the invariant "each block processed exactly once" deserves a test. **Test:** feed N blocks, count `process()` calls == N. **P3.**

### C8. Hard refractory period of 333 ms — **P3 (do not copy)**

- **Where:** `beatDetector.py:57` `if curr_time - prev_beat > 60/180`.
- **What it does:** at most one beat per 333 ms (180 BPM) and so any track above 180 BPM reads at half tempo; below it, a double-time hit within 333 ms of a real beat is ignored, which accidentally works for kick patterns.
- **Ours:** `grid.count_beats` rejects a detection less than 0.75 beat after the last counted beat, a *relative* refractory period that follows tempo. Better. **Build:** nothing. **P3.**

---

# What is not in these repos (so nobody looks again)

- **No beat offset / first-beat phase** in any of the three (A12 shows what an envelope fold would give). No downbeats, no meter, no tempo map, no dynamic tempo (apart from B1's window change point).
- **No audit techniques** (transcode / fake-lossless, spectral cutoff, clipping, DC, bitrate, inter-sample peaks, loudness). The only audit-like pieces are silence guards (A11, C4). Our `hear/texture.codec_traces` (cutoff cliff ≥ 25 dB within 600 Hz, 16-bit grid share) and `hear/shape` (`dc_offset`, `digital_silence_share`) already go further, but they are wired to the generated-audio ear, not to uploads. **Gap seen while grepping, not from these repos:** there is no `clipping` share (samples at ±full scale for ≥ 3 consecutive frames) and no upload-time audit block in the analysis record. Worth its own task outside this study.
- **No confidence worth using.** `v(i)` (B3) and `abs(corr)` (A9) were measured/checked and do not discriminate.
- **No comb filter** (the brief asks): the "comb" here is the ACF. Our `grid.comb_fit` is stronger (phase coherence over ±4 % of the period, then least squares).
- **No spectral flux, BeatRoot or IOI clustering** (covered by #360/#367/#365).

# Experiment appendix (synthetic; own code; limits as above)

| What | Result |
|---|---|
| Tempo recovery, 12 tempos 80–174 BPM, structure of A with correct divisor 16, parabolic refinement | all within 0.01 BPM of truth (unrefined: up to 0.07 BPM off) |
| Same with divisor 8 as written in A | 80/90/100/110 → 160/180/200/220.1; ≥ 120 correct |
| Octave behaviour of un-normalised ACF argmax | 4 patterns × 2 tempos in A5 |
| Band sum, plain vs per-band std normalisation, noise bursts | A6 table |
| MATLAB cascade variant, sine kick only | 1/10, 3/10, 0/10 windows right at 100/128/150 BPM |
| Envelope-fold first-beat error | median +10.5 ms, IQR 5.6 to 15.7 ms, max 16.3 ms (18 cases) |
| Step tempo 120 → 132, 3 s windows, 1.5 s hop | change located at the first non-overlapping window |
| Peak/zero-lag ratio vs noise ×0, ×1, ×3 | 0.833, 0.831, 0.815 |
| `abs` rule vs `argmax` in 100 windows | differed in 0 |
| Run time, 240 s, 3 s windows | 0.81 s (one core of this container) |

Limits: synthetic kicks and noise hats; one kick shape; no real recordings; no swing or live drummer; the numbers say how these algorithms are built, not how well they would work on songs 01–40.

# Top 5

| # | Finding | Why | Goes where | Automated test | Effort | Pri |
|---|---|---|---|---|---|---|
| 1 | **A1 + A5**: DWT octave-band envelope + ACF returning top-K candidates with 2L/L/2 support | We have no tempo estimate that is independent of Beat This; this is a different family (envelope ACF), cheap (0.81 s per 240 s) and its failure patterns are measured | new `analysis/tempo_acf.py`; evidence input to `bpm_window.fold_to_window` (PR-3) and the disagreement flag, Package B item 14 | 12-tempo × 3-rate recovery; octave pattern table (true tempo in top 3, folded value DJ-convention) | M | P1 |
| 2 | **B4**: octave-aware aggregation of per-window tempos (median of a bimodal set is 96, not 128 or 64) | Any windowed estimator, ours included, would otherwise report a tempo no window supports | `analysis/bpm_window.py` (PR-3) | `[128]*5+[64]*5` → 128 or 64 with `octave_ambiguous`; `[128]*9+[64]` → 128 | S | P1 |
| 3 | **A8 + B1**: overlapping windows (6 s / 1.5 s), skipped silent windows, agreement share, change point | Gives Package B item 13 (tempo-change flag) and a label-free stability number without a beat tracker; the silent-window bug becomes a regression test | `tempo_acf.windowed()` | silent window mid-file leaves tempo unchanged; steady → agreement 1.0; 120 → 132 step → one change point ±1.5 s | S | P2 |
| 4 | **C4 (+A11)**: upload silence audit at −70 dBFS RMS (lead, tail, gaps, digital zero share) | Package A item 3 needs `lead_s`; tempo windows need valid-window flags; gaps in 8 h uploads hint track boundaries | new `analysis/audit.py::silence_report`, record block `audit.silence` | zero/music/zero synthetic, spans within ±100 ms; −90 dBFS dither = silence, −50 dBFS not | S | P2 |
| 5 | **A3 + C6**: property tests that catch rate/decimation and level bugs (tempo across 70–180 at three rates; gain invariance 0.01/0.1/1.0) | The 2× error of repo A hides behind "correct for ≥ 120 BPM"; absolute thresholds hide behind loud test files | `tests/test_analysis_tempo_acf.py` and a shared helper for `drum_onsets`/`comb_fit` | as stated | S | P2 |

Not recommended (measured negative): per-band std normalisation of the band sum (A6), peak/zero-lag as confidence (B3), envelope-peak beat placement (A12), anything from repo C's counting and thresholds (C2, C3, C5, C7, C8).
