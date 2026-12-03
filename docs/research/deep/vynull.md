# Deep study: `vynulldev/vynull` (DSP, beat grid, waveform, rekordbox formats)

Date: 3 Dec 2026. Helper session for the Sonobolt coordinator. Brief: `docs/research/deep/briefs/vynull.md` on branch `claude/deep-briefs-20261203`.

## 0. Scope, method, limits

- **What was read.** A shallow clone (commit at default branch, 448 files, Go). Every file under `analysis/` that does DSP (`bpm.go` 1,981 lines, `attack.go`, `downbeat.go`, `downbeat_structure.go`, `key.go`, `vocal.go`, `phrase.go`, `phraselabel.go`, `beatgrid.go`, `waveform.go`, `bandwaveform.go`, `pvb2.go`, `cuecolor.go`, `import_cues.go`, `analysis.go`), `dsp/` (filters, band split), `link/prolink/` (waveform, PQT2, PSSI encoders), `related/related.go`, `tools/attackeval`, `tools/gridcmp`, and the tests that show how they synthesise audio. Nothing was run. The repo is GPL-3.0; **no code is copied here**. Every item below describes a technique and its numbers in our own words, and the build proposal is our own implementation.
- **What their numbers mean.** Their accuracy figures are **agreement with rekordbox's own grids** on the author's private library (1,200–2,230 tracks, mostly MP3, one library). They are not human-labelled accuracy and not our music. Our `docs/analysis/ANALYSIS-SPEC.md` (PR #337) says the same about our own measures. Where I quote "fixed N, broke M" it is their count against that reference.
- **Our side** was checked in `src/djai/lean/` (`grid.py`, `downbeat.py`, `analyze.py`, `waveform.py`, `phrases.py`, `setplan.py`, `audio_io.py`) and against the spec's PR list (PR-2 grid, PR-3 BPM window, PR-4 key, PR-6 sections, PR-11 evaluation).
- **Our architecture differs in a way that matters.** We run a neural tracker (Beat This `final0`) plus a constant-fit/Kalman tempo curve plus a weighted downbeat vote, on separated stems. Vynull is classical DSP on one mono mix with no stems. So most of their *front-end* (onset envelope, autocorrelation) is weaker than ours. What is worth taking is their **verification layer**: label-free coherence measures, calibration methodology, edge-case rules, and the rekordbox export formats.
- **Effort:** S ≤ 1 day, M 2–4 days, L > 4 days. **Priority** by customer impact (P1 = customer-visible quality of Mix/Intros/analysis; P2 = measurable robustness; P3 = nice to have).
- Acceptance is automated only (owner rule of 3 Dec). Every test below is a unit or synthetic-signal test that CI can run; none needs listening or labelling.

**Result: 24 findings** (F1–F24), plus an appendix of things reviewed and rejected, and a top-5.

---

## 1. Tempo and beat-grid verification

### F1. Windowed-phasor tempo coherence as a label-free stability and BPM check — P1, M

- **Where:** `analysis/bpm.go:1462` (`snapCoherence`), `:1547` (`tempoCoherence`), constants `:1100–1260`.
- **What it does.** Take the onset envelope, cut it into windows of 4 s with 50 % overlap (never fewer than two beat periods). In each window compute the complex sum of `onset[n] · exp(i·2π·n/period)` at a candidate beat period. The window's *clarity* is `|z| / Σonset` (0..1: how much of that window's onset energy sits at the beat period). Normalise each window's phasor to unit length, weight it by clarity only, add the phasors across windows, and divide by the sum of weights. The result `R` in [0,1] is the mean resultant length: it is 1 when every window agrees on the beat phase for that period, and collapses when the period is wrong, because a period error accumulates as a phase rotation window after window. Their stated numbers: a true constant grid reads about 0.98; phase-jump (edited) tracks lobe up to 0.67–0.70; peak width ≈ 60 / duration-in-seconds BPM (≈ 0.16 BPM for a 6 min track); a 0.2 BPM error rotates the phasors through most of a turn over a typical track. They deliberately do **not** use amplitude-cubed weights here (that is what the phase estimator uses) because one loud window would hide the cross-window rotation.
- **Ours:** `grid.comb_fit` / `build_grid` accept a constant grid when residual std < 25 ms, ≤ 10 % off-grid detections, no off-grid run (`grid.py`, spec row 1b); `refine_grid` compares constant vs curve on held-out drum hits. Both measure agreement **of the detections with the fit**. Neither measures, from the audio, **how coherent the onset pulse train is at that period over the whole track**, and neither detects a slow-drift error of 0.01–0.05 BPM that stays inside a 25 ms residual until late in the track. Spec section 3.3 asks for exactly such a stability check and says its limits are provisional.
- **Build:** new pure function `lean/analysis/coherence.py: tempo_coherence(onset, frame_s, bpm) -> float` and `coherence_curve(onset, frame_s, bpm, span, step)`. Input onset = the existing `grid.drum_onsets` flux resampled to a regular envelope (5 ms hop). Use inside PR-2's `beat_grid.stability`: `coherence_at_fit`, `coherence_peak_offset_bpm` (scan ±0.5 BPM in 0.02 steps; a peak > 0.1 BPM from the fitted tempo with R(peak) ≥ 2·R(fit) means the fit period is wrong). Store both; they become `mode_evidence`.
- **Tests:** (1) synthetic click track at 128.00 BPM, 120 s, ±2 ms jitter: R at 128.00 ≥ 0.9, R at 128.30 ≤ 0.5; (2) same track with a 0.05 BPM error in the *fit*: the scan peak sits 0.05 away and the check flags it; (3) tempo ramp 120→126: R at any single BPM < 0.6 → `dynamic`; (4) step change at 60 s → R low, mirror test (F3) fires; (5) silence → `None`, not an exception. Effort M because the window length and thresholds must be tuned on songs 01–40 against drum-hit IQR (spec PR-2 measurement).

### F2. Integer / half-integer tempo evidence with explicit biases — P2, S

- **Where:** `analysis/bpm.go:1562` (`snapNear`), `:1540` (`snapVerifyBPM`), constants `SnapWindowBPM 0.55`, `SnapScanStep 0.03`, `SnapIntBias 1.5`, `SnapHalfBias 1.4`, `SnapFracCoherence 0.9`, `SnapNearInt 0.35`, `SnapWeakHalfMin 0.5`, `SnapStrongInt 0.5` (`:1150–1200`).
- **What it does.** Autocorrelation lag is coarse (~0.8 BPM per lag at 125 BPM) and parabolic interpolation lands up to 0.5 BPM off, so about a third of their library came out fractional (120.85 for a 121 track). Step 1 scans coherence (F1) over ±0.55 BPM in 0.03 steps and parabolically interpolates the apex. Step 2 decides integer vs fractional with two modes. If apex coherence ≥ 0.9 (one unbroken grid) every integer in range competes against the apex with a ×1.5 bias, every half-integer with ×1.4, and a fractional tempo survives only if it wins anyway. Below 0.9 the integer prior rules: within 0.35 of an integer it snaps with no vote (their reason: on lobe-noise tracks a coherence vote flips ±1 BPM on a coin toss); a flanking integer with coherence ≥ 0.5 **and** ≥ 3× its neighbour overrides proximity (a clean 132 track detected at 131.35 must not become 131); in the x.4–x.6 band the flanking integers vote and a half-integer needs ≥ 0.5 absolute and 2× the best integer. Their evidence: snap + wide check fixed 22 and broke 0 on 1,200 tracks (against rekordbox BPMs).
- **Ours:** none. Earlier study (idea 3) already says to use it as a flag only, never to overwrite the least-squares fit, because dance masters are not always whole BPM. I agree, and the finding here is the **decision structure**, which is worth taking: report `integer_evidence {nearest_int, R_int, R_fit, decided_by}` rather than a forced value.
- **Build:** `lean/analysis/bpm_evidence.py: integer_evidence(coh_fn, bpm) -> dict` returning the candidate, both coherences and which rule fired. Policy (ours): the stored BPM stays the least-squares value; `bpm.integer_candidate` and `bpm.integer_ok` (true only when R_int ≥ 0.9·R_fit and |bpm − int| < 0.35) are added to the record; Mix/Intros may use the integer only when `integer_ok`.
- **Tests:** synthetic 121.00 BPM detected as 120.85 → candidate 121, `integer_ok`; true 120.85 track (generated at 120.85) → `integer_ok` false and fitted value kept; 131.35 vs 132 case from their comment; phase-jump track (F3) → `integer_ok` false.

### F3. Side-lobe mirror test to recognise edits and phase jumps — P2, S

- **Where:** `analysis/bpm.go:1647` (`widenSnap`), constants `SnapWideFrac 0.02`, `SnapWideStep 0.02`, `SnapWideMinCoh 0.5`, `SnapWideRatio 2.0`, `SnapWideMinMove 0.3`, `SnapWideMirror 0.7`, `SnapWideIntKeep 0.7`.
- **What it does.** When the front end lands 1–3 BPM off, a second scan over ±2 % of the detection moves the tempo only on decisive evidence: peak ≥ 0.5, ≥ 2× the snapped tempo's coherence, ≥ 0.3 BPM away. The **mirror test** then reflects the peak across the snapped tempo; if the reflected point still has ≥ 70 % of the peak's coherence, the track has matching side lobes on both sides of a null at the true tempo, which is the signature of a **phase discontinuity** (a mid-track edit, a breakdown that re-enters off the grid), and the tempo is left alone. Skipped entirely when `2·R(snapped) > 1` because then no peak could be decisive.
- **Ours:** `grid.tempo_change_points` finds tempo steps from left/right median intervals, and `phase_segments` finds bar-phase shifts, but both work on detected beats. There is no audio-level test that says "this static fit is a null with symmetric lobes".
- **Build:** `mirror_lobe_test(coh_fn, bpm, step=0.02, span=0.02) -> {lobes: bool, peak, mirror_ratio}`; feed `mode_reason = "phase_jump"` when true. Used as one more reason a track becomes `dynamic` in PR-2 and as a warning for Mix cuts that span an edit.
- **Tests:** two synthetic click trains glued with a 40 ms phase offset at 60 s → lobes true; clean train → false; a 5 % tempo error train (outside the scan) → no decision, no exception.

### F4. Prior-weighted tempo choice and window re-centring — P1, S (inside PR-3)

- **Where:** `analysis/bpm.go:204` (`tempoPrior`), `:187` (`tempoPriorParams`), `:212` (`chooseTempo`).
- **What it does.** Candidate tempos are the raw autocorrelation peak times a fixed ratio set `{1, ½, 2, ⅓, 3, ¾, 4⁄3, 3⁄2, ⅔}`; only candidates inside the tempo window and whose lag is in range are kept; each is scored as *autocorrelation value at that lag* × *log-Gaussian prior*. Default prior is centred at 130 BPM with σ = 0.5 octave, window 80–170. When the caller sets a range the prior re-centres on the **geometric mean** of the range with σ = half the range's width in octaves (floored at 0.05), so it peaks in the middle of the customer's range. If no harmonic lands in the window (a narrow range between harmonics, e.g. 76–78 BPM with a raw 104) the function **searches the window's own lags** with the same prior and interpolates the best one. The reason for the prior: a 124 BPM track also peaks at ≈ 82.7 (the 2/3 sub-harmonic).
- **Ours:** spec PR-3 plans `fold_to_window(bpm, lo, hi)` choosing "exactly one of detected / ×2 / ÷2 in the window; else tie-break by rhythm template and family prior". That is a hard rule; it has no soft score.
- **Gap and proposal:** add a soft scoring step *behind* the hard rule, used only when more than one candidate is in the window: `score = support(candidate) · prior(candidate; window)`. Support for us is not autocorrelation of a mono mix but the **coherence R (F1) at that tempo**, which is stronger. Window-centred prior from the same formula, so DnB at 160–180 prefers 174 over 87 without a genre label. Also adopt the "narrow window between harmonics" fallback (search inside the window instead of returning the raw value).
- **Tests:** 87 vs 174 with window 160–185 → 174; with default window → 87 stays; 124 BPM kick train with a strong 2/3 sub-pulse → 124; window 76–78 with raw 104 → returns a value inside the window; window excluding all candidates → raw kept and `window_excluded` set (spec rule).

### F5. Triplet / dotted "family" check (factor-of-three errors) — P2, M

- **Where:** `analysis/bpm.go:1693` (`checkFamily`), `familyRatios` `:1272`, constants `FamilyScanFrac 0.015`, `FamilyMinCoh 0.6`, `FamilyRatio 2.0`, bounds 45–230 BPM (`:1747`).
- **What it does.** A dotted rhythm, shuffle or triplet riff produces strong autocorrelation at ¾ and ⅔ of the beat, so the chosen tempo can be off by ×4⁄3, ×3⁄2 etc. from the true one. Such wrong tempos keep **little coherence** while the true family keeps a lot. The check runs only when the chosen tempo's own family (the tempo, its half, its double) is weak. It scans ±1.5 % around each of `{⅓, ⅔, 4⁄3, ¾, 3⁄2, 3}×bpm`, and moves to that family only if the best peak reaches 0.6 **and** 2× the best peak of the own family; the octave inside the family is then picked by prior × autocorrelation in the window. Evidence: fixed 60, broke 1 on 2,230 tracks (the one it broke has a strong pulse every ⅔ beat).
- **Ours:** none; Beat This rarely makes this error on straight 4/4, but spec row 8 and genre families (reggaeton, afrobeats, amapiano, Khaleeji, shaabi) are exactly where 3-feel patterns live, and the neural model was trained mostly on Western pop.
- **Build:** `family_check(coh_fn, bpm, window) -> {bpm, factor, reason}` as a **warning-grade** flag in PR-3 (`bpm.family_suspect`) unless R(best family) ≥ 0.6 and ≥ 2× own family. Reuse F1's coherence function.
- **Tests:** synthetic 6/8 shuffle at 90 BPM whose first-pass tempo is 120 → corrected; straight 120 BPM with a ⅔ hat pattern → unchanged (their counter-example); silence → unchanged.

### F6. Dynamic-programming beat tracker as an independent third voter — P3, M

- **Where:** `analysis/bpm.go:627–700` (forward pass and back-trace).
- **What it does.** Ellis-2007 DP: cumulative score of a frame = 0.9 × (best previous cumulative score + log-Gaussian transition weight) + 0.1 × the onset value; the transition weight is `exp(−½·4²·ln²(interval / period))` (tightness 4); previous beats are searched between ½ and 2 periods back; back-trace starts from the best frame in the last period. Used there as one phase candidate, accepted over peak-phase only when its energy score is ≥ 1 % better. Its own result matched rekordbox's phase on only ≈ 30 % of tracks, which is why they moved to the tempogram.
- **Ours:** Beat This is far stronger; `refine_grid` already fuses a second tracker (`small0`) and drum onsets.
- **Build, only as a consistency check:** a 60-line numpy DP tracker on the drum-onset envelope as a third, independent opinion for PR-11's label-free agreement table ("three trackers agree on N of 40 songs"). Do not put it in the product path.
- **Tests:** click train with 8 % tempo jitter → beats within 20 ms of truth for ≥ 95 % of beats; agreement function on two identical beat lists = 1.0.

### F7. Hot-start silence padding for tracks cut mid-kick — P1, S

- **Where:** `analysis/bpm.go:83–150` (`StartSilenceMs 50`, `StartLevelGate 0.005`, `HotStartSkipsFlip`, `unpadBeats`), used `:309`.
- **What it does.** If the mean absolute amplitude of the first 10 ms exceeds 0.005 the track "starts hot": 50 ms of zeros are prepended before onset analysis, so a filter bank that starts from zero state produces an onset at t=0 instead of swallowing the first kick. The grid is mapped back afterwards: subtract the pad, drop beats inside the pad, clamp a beat that lands before 0 by up to one eighth of a beat to 0 (the track starts on it). Padding **only** hot starts fixed ~100 more tracks than it broke on 1,950 tracks; padding every track was net negative. Side rule: on a padded track the half-beat flip (F9) is skipped, because the pad inflates its own gating ratio; that changed 25 tracks, 21 fixed, 3 broken.
- **Ours:** none found by grep (`hot`, `silent`, `pickup` only appear in the cue-pickup code). **This matters more for us than for them:** Mix tracks are 2-min cuts and Intros start from a chosen point, so "audio starts at full level" is the normal case for our product. Beat This is frame-based (≈ 20 ms), so a kick on frame 0 is exactly where such models lose the first beat.
- **Build:** in `grid.estimate_beats` wrapper: `hot_start(x, rate)` (10 ms mean-|x| > 0.005) → pad 50 ms, run, subtract, then drop/clamp as described; record `grid.hot_start: bool`. Measure first-beat recall, not just overall F.
- **Tests:** synthetic kick train cut so a kick starts at sample 0 → first beat present within 15 ms with padding, assert it fails without (documents the need); a fade-in start → not padded; beats before 0 clamped only within 1/8 beat.

### F8. Phase estimator anchored near the start, and phasor weights `|z|³ · clarity` — P2, M

- **Where:** `analysis/bpm.go:1406` (`windowedTempogramPhase`), knobs `WindowSec 4`, `AmpWeight 3`, `ClarityWeight 1`, `PhaseEarlyTauSec` (`:1120–1140`), plus the comment on `BandNormWarmupSec` (`:1112`).
- **What it does.** Same window scheme as F1 but the combined phasor weights each unit phasor by `|z|^3 · (|z|/Σe)^1`, so the sharpest, cleanest windows dominate and loud-but-messy breakdowns stop dragging the phase. A discovered side effect: the running-mean warm-up (F10) gave window 0 a ×10⁵ weight by accident, and that **outscored** the honest windowed combine by 12 points (73.9 % vs 61.3 % within 50 ms of rekordbox), meaning **rekordbox anchors the grid phase near the start of the track**. They then added an explicit `exp(−start/τ)` decay (left off by default because the seeded warm-up variant was kept).
- **Ours:** one global constant fit, and `snap_grid_to_drums` shifts the whole grid by one median offset. For a 2-min Mix cut, the **local** phase at the cut points is what the listener hears. A grid that fits the whole song to 8 ms but sits 25 ms off in one section is invisible to the global fit.
- **Build:** `grid.local_phase_check(grid, onset_env, t, span_bars=8) -> {offset_ms, R}`: the clarity-weighted phasor over a window around a cut time only, compared with the global grid; called by the mix planner at each planned seam. If |offset| > 12 ms and R ≥ 0.5, apply a local phase correction to that seam's stretch plan (we already have per-bar stretch in `mix/`). Records `seam.local_phase_ms`.
- **Tests:** synthetic track with a 30 ms phase step at 60 s → check at 30 s returns ≈ 0, at 90 s returns ≈ 30 ms; steady track → both ≈ 0 within 3 ms; very quiet window → R below gate, no correction.

### F9. Half-beat disambiguation from sub-bass phase — P2, S

- **Where:** `analysis/bpm.go:991` (`subBassOffset`), `:1047` (`combEnergy`), gate `HalfBeatGate 1.0`, `SubBassFlipFrac 0.3`, and the application at `:905–915`.
- **What it does.** A grid can lock half a beat off the kick when hats, claps or an off-beat bassline outweigh it. Two-stage test. (1) *Kick ratio* = onset energy on the comb shifted by half a period ÷ energy on the chosen comb (peak-picked ±1 frame), threshold 1.0. (2) *Sub-bass phase*: take only FFT bin 1 (≈ 21.5 Hz at 44.1 kHz, 2048-sample Hann frames, hop 256) where a kick has its fundamental and a bassline or hat has almost nothing; log-compress its energy as `log(1 + 10⁴·E/peak)`; keep the positive rises; sum them as phasors at the beat period; the phasor's angle gives where the kick body sits, as a fraction of a beat in [−0.5, 0.5) relative to the grid. Flip the grid by half a beat only if the ratio test passes **and** |offset| > 0.3. Reason documented: ratio alone (at 2.0) broke as many grids as it fixed; adding the sub-bass check lined up 29 more (53 fixed, 24 broken on 1,727 tracks).
- **Ours:** `grid.resolve_half_bar_phase` resolves beat 1 vs beat 3 (half a **bar**) using stem kick strength 30–120 Hz. There is **no half-beat (off-beat) check**; `grid.snap_grid_to_drums` would happily shift the whole grid onto the off-beat if the strongest drum hit sits there.
- **Build:** `grid.kick_phase_offset(low_signal, rate, grid) -> {offset_beats, ok}` on the **drum stem** (cleaner than their mono mix), same method (low-frequency bin, log rise, phasor at the period). Surface as `grid.half_beat_suspect` with the evidence; apply only when Beat This's own beat/downbeat probabilities do not already agree (cheap tie-break).
- **Tests:** copy the four cases in their test design (kicks on grid; kicks on off-beats; kicks on off-beats under on-grid hats; kicks on grid under off-beat hats) with our own synthesiser: expected |offset| < 0.3 / > 0.3 / > 0.3 / < 0.3; silence → `ok=False`.

### F10. Per-band adaptive normalisation of spectral flux (and its warm-up trap) — P2, S

- **Where:** `analysis/bpm.go:1288` (`multiBandOnset`), band-edge table `:1277`, `BandNormAlpha 0.99`, `BandNormWarmupSec` (`:1112`).
- **What it does.** 1024-sample Hann frames, hop 512; band edges (Hz) 917, 1507, 2195, 3113, 4096, 5079 … 50790 (25 edges; at 44.1 kHz those above Nyquist collapse to empty bands); per frame each band's magnitude is the **sum of its bins' magnitudes**; flux = Σ over bands of `max(0, Δ band) / (running mean of that band + 1e-9)`, where the running mean is an EMA with factor 0.99 (≈ 100 frames ≈ 1.2 s). Equalising bands is what makes the full band set usable; a raw sum is dominated by bass. Their ladder of agreement-with-rekordbox (within 50 ms): broadband peak/DP 30 % → tempogram 34 % → multiband 42 % → + band normalisation 61 % → + windowed 66 %. The trap: the EMA starts at zero, so the first ≈ 1.2 s of flux frames are divided by a near-zero level and come out ≈ 100× too large; seeding the EMA with each band's average over the first N seconds removes it.
- **Ours:** `grid.drum_onsets` uses a log-compressed flux (`log1p(100·mag)`) on the drum stem and a 1 s moving median threshold; `downbeat.band_onset` is linear per band. No per-band adaptive gain.
- **Build:** add `adaptive_flux(x, rate, bands, alpha=0.99, seed_s=2.0)` to `lean/analysis/onset.py` as the onset function for F1's coherence (and for any stem-less fallback). Keep log compression for peak-picking; use this form for periodicity. Seed the running level from the first 2 s so window 0 is not inflated.
- **Tests:** same track at gain ×1 and ×0.1 yields identical periodicity (invariance); a loud-bass + quiet-hat track: coherence from adaptive flux ≥ coherence from raw sum; no frame in the first 2 s exceeds 5× the median flux (the warm-up trap regression).

### F11. Silent-lead and "first strong beat" rules for beat 1 — P3, S

- **Where:** `analysis/bpm.go:1822` (`SilentLeadIndex`), `:1850` (`FirstStrongIndex`), `DownbeatSilentFrac 0.10`, `DownbeatStrengthFrac 0.7`.
- **What it does.** If beat 0's onset strength is below 10 % of the strongest of the first eight beats, beat 1 moves to the first of beats 1–3 reaching 70 % of that maximum; a hot start always keeps 0. That raised "first beat is bar 1" from 86.7 % to 87.5 %; taking the first strong beat anywhere scored only 69 % (they keep it only for tools). 0.05–0.10 score the same; higher breaks more.
- **Ours:** `analyze.py` has the pickup rule for cues (onset in the second half of the cue bar moves the cue to the next bar), and the downbeat vote covers the grid. No "silent first beat" rule.
- **Build:** a small guard in `downbeat.decide_phase`: when the vote margin is below `LOW_MARGIN 0.12` **and** beat 0 is silent by this rule, prefer the first audible beat in the first bar as a tie-breaker. Only a tie-break, never an override.
- **Tests:** synthetic fade-in over beats 0–1 with the vote evenly split → picks the audible beat; hot start → keeps 0; confident vote → unchanged.

---

## 2. Phase placement, timeline and encoder delay

### F12. Sub-frame attack placement at the 10 % rise point — P1, S–M

- **Where:** `analysis/attack.go:39` (`attackShift`), `:54` (`beatEnergyAverage`), `:106` (`attackOffsetMs`), constants `AttackLeadMs 3.5`, `AttackGuardMs 30`, `AttackRiseFrac 0.1`, `attackWinMs 100`, `attackMarginMs 20`, `attackPeakMs 60`, `attackRiseMs 80`, `attackSmoothMs 2`.
- **What it does.** For every beat take the squared signal over ±100 ms (+20 ms margin each side so the smoothing settles), smooth it **zero-phase** with a 2 ms one-pole run forward then backward, normalise each beat window to unit mean (loud sections do not dominate), and average across all beats (needs ≥ 8 beats). In that beat-average envelope: find the main peak within ±60 ms of the beat; look back up to 80 ms for the trough; the attack is the last point before the peak still below `trough + 0.1·(peak − trough)`. The beat is placed 3.5 ms after that point (calibrated per format: +3.0 FLAC, +4.1 MP3, +4.4 MP3 without gapless tag, per-track spread ≈ 2 ms). A measured shift larger than 30 ms is treated as a misread and the grid is kept (30 ms moves ≈ 86 % of tracks; no guard gains a little fine alignment but adds ≈ 1 point of half-beat errors). Their prototype tool compared **18 variants** (bands low/mid/full × definitions peak, steepest slope, 10/20/30/50 % rise) with a constant calibration fitted leave-one-out so the score reflects spread, not bias; 10 % rise on full band won.
- **Ours:** `analyze.snap_grid_to_drums` resamples to 22.05 kHz, uses `librosa.onset_strength` at a 110-sample hop (5 ms), takes the **argmax** (a peak, which sits later than the attack) within ±80 ms of each beat, shifts by the median, and only applies if IQR < 20 ms and |offset| ≤ 50 ms. Two gaps: 5 ms quantisation and peak-vs-rise bias (the argmax of a spectral-flux envelope lags the physical attack by a few ms and depends on the sound). The earlier study (idea 5) flagged this as "unmeasured" and said to test against drum-hit IQR first. That is the right plan; this finding gives the precise method and the test.
- **Build:** `lean/analysis/attack.py: attack_offset(x, rate, beats, frac=0.1) -> {offset_ms, n_beats, spread_ms}` operating on the **drum stem** at full rate. Use it as a second estimate next to the existing snap, choose per track by the lower IQR of per-beat attack times around the grid, and store `grid.attack {offset_ms, iqr_ms, method}` so PR-2's measurement can compare both on songs 01–40. Do not fix a "3.5 ms lead": we are not matching rekordbox; the target is the physical attack of our own drum stem (offset 0 after the measurement).
- **Tests:** their test shape: kick train (55 Hz sine, 1 ms attack, 60 ms decay) at 120 BPM with attacks starting at 237 ms and a grid 20 ms late → returns within 2 ms; grid more than 30 ms off → refused; fewer than 8 beats → refused; same on a hat-only stem → refused or high spread. Acceptance on real songs: drum-hit IQR must not get worse on any of 01–40 (otherwise keep the old snap).

### F13. Encoder-delay and playback-lead handling (MP3 gapless vs. decoder) — P1, M

- **Where:** `analysis/bpm.go:1882` (`EncoderDelayMs`), `:1906` (`probeStart`), `:1931` (`FFmpegTrimsStart`), `:1944` (`DecodeLeadMs`); constants `TempogramLatencyMs 17`, `LossyEncoderDelayMs 42`, `GaplessMP3DelayMs 49`, `UntaggedMP3DelayMs 0`.
- **What it does.** Their reference player (rekordbox/CDJ) does **not** trim the MP3 encoder delay or the frame that carries the LAME/Xing header, ffmpeg does. So the analysis timeline and the player timeline differ. Rules: lossless → 0; MP3 with gapless metadata (ffprobe audio stream `start_time` > 0.001 s) → the grid is shifted 49 ms; MP3 without the tag decodes identically in both → 0; other lossy codecs → 42 ms. Waveforms are shifted by `start_time·1000 + frame/rate·1000` ms (frame = 1152 samples, 576 below 32 kHz) so they line up with the shifted grid. The probe is cached per path; if ffprobe fails they assume "trimmed". They found the 34 ms latency constant they first tuned had silently absorbed MP3 timing because the library was ~90 % MP3, and FLAC grids sat 17 ms late; fitting each format separately fixed it.
- **Ours:** `audio_io.decode_to_wav` decodes with ffmpeg (which trims), and `encode_mp3` keeps the LAME/Info header "so a decoder knows the delay" (DJAI-272 comment). `ears/stemcheck.py` already names MP3 encoder delay (25 ms) as the cause of stem/mix lag. What is missing is an explicit **timeline contract for the stream-only site**: the customer's browser decodes the MP3 we serve, and Chrome, Safari and Firefox do not all trim the same amount. Grid times in the analysis record are in the ffmpeg timeline; a 25–50 ms difference is audible as a beat marker that does not sit on the kick.
- **Build:** `lean/analysis/timeline.py: playback_lead_ms(path) -> {lead_ms, trimmed, codec, rate}` using `ffprobe -show_entries stream=start_time,sample_rate,codec_name`. Record `timeline.lead_ms` and `timeline.trimmed` in `analysis_record.json` (spec PR-1 metadata) and let `site-v3` add it when the player's decoder is known not to trim. Prefer serving **WAV/FLAC-in-fMP4 or Ogg/AAC with edit lists** for analysis-critical playback and keep MP3 delay figures only as a fallback.
- **Tests (automated):** encode a click train with `libmp3lame` through our own `audio_io.encode_mp3`; assert the probe reports a start_time within 1 ms of 1105 samples (≈ 25.06 ms at 44.1 kHz); assert `playback_lead_ms` of a WAV is 0; assert that the first click in the ffmpeg-decoded WAV sits at its true time (ffmpeg trims the delay) and that `playback_lead_ms` of the MP3 equals the probed start_time plus one frame when the file has a Xing/Info frame; feed a canned ffprobe output with start_time `N/A` → `trimmed` unknown, lead 0, warning set (their "assume trimmed" default goes in the record as an explicit assumption).

### F14. Calibration methodology: centre the peak of the error distribution, per format, held-out — P2, S

- **Where:** comments at `analysis/bpm.go:1126–1150` (latency recalibration history), `tools/attackeval/main.go:1–60`, `analysis/beatgrid_accuracy_test.go:1–80`.
- **What it does.** Error = first-beat difference folded into [−P/2, +P/2). They report the share within 10, 20 and 50 ms and the **half-beat tail** separately. For the latency constant they moved +4 ms to centre the **peak** of the error histogram, not its mean: the well-aligned population sat ≈ 9 ms early while a long late tail held the mean positive; centring the peak took < 10 ms agreement from 23.9 % to 34.3 % with the tails unchanged, validated on a held-out half. Phase was scored on beat 8, not beat 0, because beat 0 can be clamped on a hot start. Formats were fitted separately. Tuning knobs are overridable from the environment so A/B sweeps need no recompile.
- **Ours:** PR-11 will build scorers (F-measure, Acc1/Acc2, etc.). The spec reports drum-hit IQR, not bias vs spread.
- **Build:** in PR-11's scorer, report four numbers for every phase measure: `bias_mode_ms` (peak of the histogram), `spread_after_bias_ms` (IQR), `share_within {10,20,50}`, `half_beat_tail_pct`; evaluate on a **later** beat (index ≥ 8). Fit any constant on one half and report on the other.
- **Tests:** scorer on a hand-built error list (a population at −9 ms plus a late tail) returns the peak, not the mean; folding function maps +P/2 and −P/2 consistently; a constant shift of all errors moves `bias_mode` and leaves `spread_after_bias` unchanged.

---

## 3. Downbeat, sections, vocals

### F15. Section-entrance vote for beat 1 with an attack gate and an abstain rule — P2, S

- **Where:** `analysis/downbeat_structure.go:12–133` (`structuralDownbeat`, `beatEntranceEnergy`, `entranceVotes`).
- **What it does.** For every beat, measure two energies over the **first half of the beat only**: bass (a one-pole low-pass at 180 Hz, then squared) and full band. Floors are `max(0.001·max, 1e-12)` per band. For beat *i*, in each band: *rise* = mean of the next four beats ÷ max(floor, mean of the previous four beats); *attack* = this beat ÷ max(floor, previous beat). The beat's score is the **minimum over both bands and both measures**, so both bass and full band must come back, and it must be an attack, not a fade. A beat scores a vote if its score ≥ 4 and it is the maximum within ±8 beats (two bars; ties go to the earlier beat). Votes are counted by position mod 4. They replace the opening-beat guess only if there are ≥ 2 votes **and** the winner has ≥ 80 % of them; otherwise the fallback stays. Capped at the first 210 s. It raised beat-1 agreement from 87.8 % to 91.3 % (61 fixed, 9 broken of 1,496), about equally on both halves of the library.
- **Ours:** `downbeat.section_change` sums per-stem level changes between the previous and next bar (floored at −60 dB, capped at 12 dB), keeps local maxima above the 75th percentile within ± half a bar. The stems give us more than they have. We lack: (a) the **attack gate** (a one-beat step, not a gradual rise); (b) requiring the **bass stem and the rest** to both return; (c) the explicit **abstain** rule (≥ 2 events and ≥ 80 % agreement) rather than a weighted vote that always answers. `combine`/`vote_phase` reports a margin, but the section channel always votes.
- **Build:** add to `downbeat.section_change` an attack term (`level[j] − level[j−1] ≥ X dB` on the same stem) and a two-group requirement (bass+drums returning together vs. other+vocals), and let the channel return `None` (abstain) unless ≥ 2 distinct entrances agree on ≥ 80 %. Keep weights; measure the change on songs 01–40 by the vote margin and by agreement with the drum/kick channel.
- **Tests:** their two scenarios on our synthesiser: entrance repeats every 32 beats in each of the four phases with gains 1 and 0.01 (gain invariance) → recovered phase; flat energy, short track, equal kicks, backbeat accents, single entrance, conflicting entrances, bass-only entrance, full-band-only entrance, slow fade-in → all abstain.

### F16. Harmonic parity vote: constants, and an honest negative result — P3, M

- **Where:** `analysis/downbeat.go:69` (`harmonicParity`), `:189` (`pitchFrames`), `:245` (`butterworthLowpass8`); constants `dbDecimate 8`, `dbLPFraction 0.4`, `dbMaxSeconds 210`, `dbPitchBins 73`, `dbMinEvents 7`, `dbRatioHigh 0.886`, `dbRatioLow 0.15`, `dbSegmentBeats 8`, `dbActiveFrac 0.3`.
- **What it does.** Claims to port the shape of rekordbox's dedicated downbeat analyser: 8th-order Butterworth low-pass (four biquads with analog pole angles π/16 + kπ/8) at 0.4 of the decimated Nyquist, decimate by 8 (44.1 kHz → 5,512.5 Hz), 2048-sample Hann frames hop 256, a 73-bin semitone spectrum from 27.5 Hz with each bin spanning ± a quarter tone, `log(1+power)`. Harmonic change at a frame = 1 − cosine between the mean spectrum of the previous beat and the following beat. One event per two-bar segment (its strongest change), kept only if within a quarter beat of a beat and the music is "active" (energy > 0.3 × median) at that beat and four beats either side. Fold events onto a 2-beat cycle: fewer than 7 events keeps the tracker; > 88.6 % on one parity keeps it; ≤ 15 % flips; otherwise the parity with more change energy wins. A flip means "beat 1 is the next beat".
- **Result for them:** 78.4 % vs the first beat's 86.7 % on 1,572 grids, so it is **off by default**: "the change feature does not yet reproduce rekordbox's events closely".
- **Ours:** `downbeat.chroma_change` on the OTHER stem (cosine of mean chroma, 2 beats before vs after, weight 0.15 in `WEIGHTS`). Stems make our harmony feature cleaner than their mono mix.
- **Take-away, not a build:** (1) their negative result is evidence that harmony alone is a weak downbeat cue, which supports keeping its weight at 0.15 and measuring each channel's leave-one-out effect; (2) two details worth borrowing into `chroma_change`: **off-beat event rejection** (ignore a change event not within ¼ beat of a beat) and **the activity gate** (ignore changes in near-silent beats); and a 73-bin semitone spectrum instead of 12-bin chroma for bass-note changes below 100 Hz where chroma_stft at n_fft 2048/22 kHz cannot separate semitones (10.8 Hz bins).
- **Tests:** synthetic chord progression changing every 4 beats starting on beat 0, 1, 2, 3 (the harmony channel's argmax follows); silence → abstain; a change only on off-beats is ignored.

### F17. Three-proxy vocal-presence score as a cross-check for the vocal stem — P3, S

- **Where:** `analysis/vocal.go:33–121` (`detectVocals`), `VocalBandLoHz 300`, `VocalBandHiHz 3400`, `VocalThreshold 0.12`.
- **What it does.** Per frame (2048 Hann, hop 512) from the mono mix: (a) *vocal-band ratio* = magnitude in 300–3400 Hz ÷ total; (b) *voicing* = 1 − (geometric mean ÷ arithmetic mean of magnitudes) inside that band, i.e. 1 − spectral flatness (peaky/harmonic → 1, noise → 0); (c) *syllabic modulation* = coefficient of variation of (a) over ±1.2 s, capped at 1. Score = (a)·(b)·(0.5 + 0.5·(c)). A phrase "has vocal" if its mean score > 0.12. They say it will confuse expressive leads for vocals and miss vocoded voices (display hint, not a classifier).
- **Ours:** a vocal stem, ASR words and lyric lines drive vocal activity (`downbeat.vocal_phrase_starts`, `structure/asr_lines.py`), clearly stronger.
- **Build (small):** a label-free **consistency check** in PR-11: compare vocal-stem activity with this proxy computed on the **mix**; disagreement (stem says vocal, proxy says none, over ≥ 4 bars) flags separation leakage or a hallucinated ASR span. Also a cheap pre-screen to decide whether to run ASR on a section at all.
- **Tests:** a synthetic harmonic tone with 4 Hz amplitude modulation inside 300–3400 Hz scores above 0.12; steady pad scores below; white noise scores below; kick-only below.

### F18. Chunked energy phrase boundaries as a baseline and an oversize-splitter — P3, S

- **Where:** `analysis/phrase.go:69` (`DetectPhrases`), `:263` (`classifyPhrases`); constants chunk 16 beats, `minPhraseChunks 2`, `noveltyThresh 0.18`, `maxPhraseChunks 4`.
- **What it does.** Per-beat RMS (normalised to the track max) smoothed over a 5-beat window (their comment says 4); 16-beat chunks; novelty at chunk *c* = |mean of chunks c..c+1 − mean of chunks c−2..c−1| ÷ max(previous mean, 0.001); boundary if novelty ≥ 0.18, it is the local maximum within ±2 chunks, and ≥ 2 chunks from the previous boundary; any span over 4 chunks (64 beats) is cut into `ceil(span/4)` **equal** pieces rather than "n×4 + remainder". Classification: quartiles of phrase energy; first/last phrase are intro/outro if ≤ 32 beats **or** below median energy (a track that opens hot is not an intro); otherwise high-quartile → chorus, low-quartile → down, middle by direction (±10 % vs previous), sustain inherits.
- **Ours:** `phrases.label_phrases` and `phrase_lattice` (penalty-weighted bar lattice with vocal activity) and the `structure/` package are much richer. The earlier study listed this as idea 6 (cross-check, not replacement).
- **Build:** one pure function `phrase_baseline(bar_db, beats_per_bar) -> boundaries` using these numbers as a **stem-free fallback** and as a PR-6 sanity check: `section_boundary_F1(ours, baseline)` reported as agreement. Also copy the **equal-split of oversize spans** into `phrase_lattice` if it does not already cut long spans evenly (check `LATTICE_PENALTY` behaviour on a 128-bar flat span).
- **Tests:** synthetic 8-bar quiet / 8-bar loud / 8-bar quiet → two boundaries within one chunk; flat 128 beats → no boundary and split into equal pieces; track opening hot → first phrase not labelled intro.

---

## 4. Waveform

### F19. Band design lessons and loudness-independent colour — P3, S

- **Where:** `dsp/bands.go:16`, `dsp/biquad.go`, `link/prolink/waveform.go:144` (`generateColorPreviewV2`), `:277` (`GenerateDetail`), `:451` (`computeHeights`), `:527` (`pack3BandAbs`), `analysis/waveform.go:12–45`.
- **What it does.**
  - Bands: detail waveform crossovers 200 Hz and 750 Hz, 2nd-order Butterworth. The **mid band is a real band-pass** (high-pass at 200 then low-pass at 750) instead of "signal minus low minus high": complementary subtraction produced constructive interference near the bass cutoff and mid-range tones came out bass-tinted. The overview uses **8th-order** (four cascaded biquads) bass-low-pass 200 Hz and treble-high-pass 2 kHz because a 2nd-order left ≈ 50 % of a 1.8 kHz tone in the treble band; mid = 8th-order high-pass 200 + 2nd-order low-pass 800 (a humped response peaking 400–600 Hz); a separate 2nd-order low-pass at 400 Hz for a "narrow low" channel.
  - Values: per-segment **RMS** for band bytes (peak amplitude inflates on filter ringing during sweeps); overall luminance byte = `(rms/maxRMS)^0.3` × 240 (so quiet sections still show); detail height = `(peak/trackMax)² × 31` (quadratic: ratio 1.0 → 31, 0.7 → 15, 0.5 → 7, 0.25 → 1); preview height = `(rms/max)^2.3 × maxH` with a floor of 1 for non-silent segments (their PWAV heights cluster at 4–6 with only peaks reaching 16).
  - **Colour is a per-point proportion**: red = bass ÷ loudest band × 7, green = mid ÷ loudest band × 7, blue = treble ÷ loudest band × 7; height carries loudness separately, so colour does not wash out in quiet passages.
  - Absolute per-band scales (176/283/115 detail; 83/166/198 overview; 240/420/480 preview) were calibrated on **real music to match mean band levels and balance**, not on a sine sweep: "real-music band levels run higher than a linear extrapolation from isolated tones".
  - Never emit an all-zero entry mid-song (the deck treats it as end of data); mark pre/post-roll silence (< 1 % of max) with a reserved pattern.
- **Ours:** `waveform.py`: zero-phase 4th-order Butterworth (forward + backward `sosfiltfilt`) at 150 / 2500 Hz, RMS **and** peak per band, 1,200 overview columns and 150/s detail (the same numbers), one track-wide scale with gamma 0.6, optional RGB mode with absolute-amplitude colours. Ours is **better on phase** (zero-phase; their IIR is causal and smears transients) and keeps peaks and RMS for the transient tip. Both of our band filters are true band-pass, so the mid-band artefact does not apply.
- **Gap, small:** in the RGB mode colour is the absolute band amplitude, so a quiet breakdown looks dim and blue/red-biased. A per-column proportion colour (their rule) is independent of loudness.
- **Build:** `waveform.to_json(..., colour="proportion")`: add three bytes per column (`low/max, mid/max, high/max` of the three band peaks) next to the existing six; the site chooses. Optionally a quadratic height curve as an alternative to gamma 0.6.
- **Tests:** the same synthetic song at gain ×1 and ×0.25: proportion bytes identical (±1 LSB), RMS/peak bytes scale; a 1 kHz tone appears only in mid; a 60 Hz tone only in low; a 5 kHz tone only in high (checks the transition-zone leakage they fixed with 8th-order); no column is all-zero for non-silent audio.

---

## 5. Rekordbox formats and DJ-software export

The brief's focus list includes "rekordbox format writing". Their writer code is GPL and built from public reverse-engineering (Deep Symmetry's Kaitai specs, EPL/LGPL; rekordcrate, MPL). **We do not copy it.** The product value is DJ-software export of our grid/cue/phrase data for stem-pack and Mix customers who finish sets in rekordbox/Traktor/Serato; today no such export exists in the plan (earlier study idea 13 "Not in PR-1..11; a product decision").

### F20. Beat grid as a tempo map: what rekordbox actually stores — P2, M

- **Where:** `analysis/beatgrid.go:1–104`, `link/prolink/pqt2.go:1–97`.
- **What it does.** Wire beat grid: a 20-byte preamble (constants `0x00080000`, beat count, data size, 1, 1) then one 16-byte entry per beat: u16 beat-in-bar (1–4), u16 tempo × 100, u32 time in ms, 8 × 0xFF. PQT2: 56-byte header with first and last beat records and the entry count, then one u16 per beat holding `beat_time_ms mod 1000`. Beat-in-bar numbering is derived from the downbeat index, so **bar phase is part of the grid**, not a separate field. BPM is stored as an integer ×100 (two decimals); times are whole milliseconds.
- **What it tells us:** a per-beat grid with one tempo field per beat is how a dynamic grid is carried; rounding to ms and BPM×100 limits precision to ±0.5 ms and 0.005 BPM, which over a 4-minute track at a constant fit is enough to drift (their reason for storing the beats, not just a BPM + offset).
- **Ours:** `Grid.beats` (seconds, float), `bar_beat_index`, `tempo_bpm` per beat; spec PR-2 `tempo_map` segments. Rekordbox's public **XML** import format carries the same information more simply: `TEMPO` nodes `Inizio` (s), `Bpm`, `Metro` ("4/4"), `Battito` (1–4, beat-in-bar of that node). A dynamic grid exports as one `TEMPO` node per merged segment (spec: merge beats whose local tempo is within 0.5 BPM).
- **Build:** `lean/export/rekordbox_xml.py: write_collection(records, path)` producing a `DJ_PLAYLISTS` file from public format documentation: per track `AverageBpm`, `Tonality` (traditional key), one `TEMPO` per tempo-map segment with `Battito` set so beat 1 is our downbeat, `POSITION_MARK` for phrase starts and our cues (see F21). Customer-facing only on stem packs where DJ software use is the purpose.
- **Tests:** round-trip through our own parser and an XSD-style structural check (required attributes, ascending `Inizio`, `Battito` ∈ 1..4); the first node's `Inizio` equals the first downbeat within 1 ms; a synthetic dynamic grid with 3 segments yields 3 nodes; BPM printed with two decimals; no file paths from the work directory leak into `Location` (stream-only rule): use a relative placeholder.

### F21. Phrase kinds, moods and the cue palette (naming and colours) — P2, S

- **Where:** `analysis/phraselabel.go:1–79`, `link/prolink/phrase.go:1–81`, `analysis/phrase.go:333–438` (PSSI mask and parse), `analysis/cuecolor.go:1–51`, `analysis/import_cues.go:30–154`.
- **What it does.**
  - **Phrase vocabulary.** "High" mood kinds: 1 Intro, 2 Up, 3 Down, 5 Chorus, 6 Outro (4 absent), with variant numbers from flags (Intro/Chorus/Outro 1 vs 2; Up 1/2/3). "Mid" and "Low" moods use 1 Intro, 2–7 Verse 1–6 (Low folds them into Verse 1/2 in threes), 8 Bridge, 9 Chorus, 10 Outro. Section = the label lower-cased without its number, used to colour UIs.
  - **PSSI** (song structure): 24-byte entries (u16 index, u16 start beat, u16 kind, flag bytes, fill-beat), body XOR-masked with a 19-byte base constant plus the entry count (mod 256), auto-detected on read by checking that the decoded mood is 1–3. Written from our own phrases they use mood 1 and kinds 1/2/3/5/6 only.
  - **Cue palette.** 62 colours with fixed RGB for index 0x01–0x3e; index 0 means "unset" and shows as green on the player; the XML export instead takes RGB, and a nearest-colour (squared RGB distance, lower id on ties) maps arbitrary RGB onto the palette.
  - **Cue parsing.** Hot cues 1–8 and memory cues (0); loops carry an end time; comment text is UTF-16 BE.
- **Ours:** `phrases.phrase_cues(phrases, max_hot=8)` already builds hot-cue sets; `phrases.label_phrases` has richer labels (Intro, Verse, Chorus, Bridge, Drop…) and `structure/labels.py`. No mapping to DJ-software vocabulary.
- **Build:** `lean/export/phrase_names.py`: a table mapping our labels to (a) rekordbox High-mood kinds (Verse → Up/Down by energy direction; Drop/Chorus → 5; Break → 3; Intro/Outro → 1/6), (b) a colour per section from a **small fixed palette of 8 distinct hues** (Mix/Intros need only that), nearest-palette function from RGB. Used by F20's `POSITION_MARK` nodes (`Type` 0 cue / 4 loop, `Num` 0..7 for hot cues, `Red/Green/Blue`).
- **Tests:** every label produced by `structure/labels.py` and `phrases.label_phrases` maps to a kind; mapping is stable (golden dictionary); nearest-colour of each palette entry returns itself; ties resolve to the lower id; at most 8 hot cues are written and memory cues carry the rest.

---

## 6. Product behaviour worth copying

### F22. Grid-offset semantics: apply last, keep the downbeat on the same musical beat, clamp rather than drop — P3, S

- **Where:** `analysis/bpm.go:944–957`, `analysis/analysis.go:343–370` (`offsetBeats`), `analysis.go:281–335` (`alignGridOffset`, `shiftGrid`), `Result.GridDetected`, `Result.GridOffsetMs`.
- **What it does.** A user offset is added **after** every phase and downbeat decision, so it shifts the grid without changing what the detector chose; the downbeat index follows the same beat. A real beat at ≥ 0 that the shift pushes below zero is **clamped to 0** instead of dropped (dropping it would move beat 1 of a track cut on the downbeat a whole bar later); a positive shift that opens a gap at the start is refilled at one period. Detected grids record the offset they were built with, so cached results shift in place when the setting changes; imported and hand-edited grids keep absolute times. Hand-edited grids ride across a cache-version bump (`gridCarry`).
- **Ours:** `snap_grid_to_drums` does `clip(beats + off, 0, duration)`, which is correct for |off| ≤ 50 ms and beats ≥ 250 ms apart, but does not refill a gap or adjust `bar_beat_index` when the first beat crosses 0, and there is no test for it. We have no per-customer offset today, but F12 and F8 introduce measured shifts that can move the first beat across 0 on 2-min cuts.
- **Build:** one helper `grid.shift_grid(grid, delta_s)` used by every shifter (drum snap, attack, local phase): clamp first-beat-near-0, refill after positive shifts, keep the downbeat on the same beat, and set `grid.shift_ms` in the record.
- **Tests:** first beat at 0.01 s, shift −0.03 → beat at 0, bar index unchanged; first beat at 0.0, shift +0.03 → no beat is lost, bar phase unchanged; downbeat on beat 0 stays beat 0 after ±40 ms.

### F23. Related-track scoring: exact weights and same-song exclusion — P3, S

- **Where:** `related/related.go:54–183`.
- **What it does.** Score = 3.0 if paired in the user's rekordbox "related" data + 1.0 same Camelot key, 0.8 relative major/minor or ±1 on the wheel, + `1.0 × (1 − pct/6)` for BPM within 6 %, tested at 1×, 2× and ½× with −0.1 for a half/double match, + 0.5 same genre + 0.2 same artist. A candidate qualifies only if paired, or (BPM ok and (key ok or genre ok)). **Other versions of the seed song are excluded**: same artist and same title before any "(…)" mix name. Ties sort by title.
- **Ours:** `setplan.camelot_distance` (0–6 plus 1 for mode) and `setplan.bpm_gap` (half/double aware); `setplan` set-ordering is much more elaborate. I did not find a same-song exclusion in `setplan.py` or `chooser.py` (grep for "same song" found nothing).
- **Build:** `setplan.same_song(a, b)` (artist equal case-insensitively, title equal after stripping a trailing parenthetical and punctuation) used wherever Mix suggests or auto-orders tracks, so a track is never paired with its own remix/extended edit.
- **Tests:** "Title (Extended Mix)" vs "Title (Radio Edit)" same artist → same song; "Title" vs "Title II" → not; empty title → never matches.

### F24. Cache/staleness rules and analysis settings recorded in the result — P3, S

- **Where:** `analysis/analysis.go:27–68` (`cacheVersion`, 36 bumps each with a reason), `Result.TempoMinBPM/TempoMaxBPM`, `Result.GridDetected`, `Result.GridOffsetMs`, `Store.LoadStale`, `SetKeep` (locked tracks served stale).
- **What it does.** The analysis result records every setting that changes output (tempo range, grid offset); the cache treats a mismatch as stale. Each version bump documents what changed and what it means for stored results. Locked/hand-edited tracks are served as stored even if stale.
- **Ours:** spec's `analysis_record.json` has `schema_version`; `bpm.window` is recorded. Missing: a rule "record changes if the window table version or the evidence thresholds change".
- **Build:** add `analysis_record.settings {bpm_windows_version, coherence_params_hash, grid_shift_ms}` and a tiny `is_stale(record, current_settings)`; `upgrade.upgrade_analysis` re-runs only the affected parts (window, coherence), not stems.
- **Tests:** change the window table version → stale; same settings → fresh; old record with no `settings` → stale with reason "missing".

---

## 7. Reviewed and rejected (so nobody re-reads them)

| Item | Where | Verdict |
|---|---|---|
| Key detection | `analysis/key.go:14–132` | One chromagram from 4096-sample Hann frames, hop 2048; the FFT bin nearest each pitch-class frequency in octaves 4–7 (261–7,902 Hz); squared magnitudes summed; Pearson with Krumhansl–Kessler probe tones; octaves 2–3 excluded because kick energy biases the result to C/C♯. **No tuning estimate and no minor bias in code** despite the comment; one global key. Ours (`setplan.estimate_key`: CQT 36 bins/octave on OTHER + BASS stems, margin and runner-up) is better. Nothing to build. Their Camelot tables match ours. |
| Complex-spectral-difference onset | `bpm.go:364–420` | Computed for bins below 500 Hz with phase-prediction error, but `csdOnset` is **never read afterwards** (dead code; the tempogram replaced it). Not worth porting. |
| 0.5-s adaptive threshold peak-picking and autocorrelation of the energy-difference envelope | `bpm.go:430–530` | Mono-mix front end; Beat This + stems is stronger. |
| Waveform preview heights, 7-bit clamp (`d2–d5 ≤ 127`), the `0xff80` pad pattern, the 904-byte dbserver preview | `link/prolink/waveform.go` | Hardware-specific to CDJ/XDJ firmware (a >127 value restarts one model). We stream to browsers; irrelevant. Lesson kept in F19 (validate value ranges on real hardware). |
| PVB2 seek index | `analysis/pvb2.go` | A CDJ file seek table for FLAC (every 6 frames, block size 4096). Not needed for web streaming. |
| Chunked parallel FFT (`stft.go`) | `analysis/stft.go` | Memory engineering in Go; numpy chunks already bound memory in `grid.py`. |
| NFS/dbserver/PDB/link protocol, queue, LRU | many | Out of product scope. |

---

## 8. Findings table

| # | Finding | Area | Pri | Effort | Goes to |
|---|---|---|---|---|---|
| F1 | Windowed phasor tempo coherence (stability + BPM check) | tempo | **P1** | M | PR-2 `beat_grid.stability`, `lean/analysis/coherence.py` |
| F2 | Integer/half-integer evidence with biases (as flag) | tempo | P2 | S | PR-3 `bpm_evidence.py` |
| F3 | Side-lobe mirror test for edits/phase jumps | tempo | P2 | S | PR-2 `mode_reason` |
| F4 | Prior-weighted tempo choice, window-centred prior | tempo | **P1** | S | PR-3 `fold_to_window` |
| F5 | Triplet/dotted family check | tempo | P2 | M | PR-3 flag |
| F6 | DP beat tracker as third voter | tempo | P3 | M | PR-11 |
| F7 | Hot-start silence padding | grid | **P1** | S | `grid.estimate_beats` wrapper |
| F8 | Local phase at seams, start-anchored phase | grid | P2 | M | mix planner seam check |
| F9 | Half-beat check from sub-bass phase | grid | P2 | S | `grid.kick_phase_offset` |
| F10 | Per-band adaptive flux and its warm-up trap | onset | P2 | S | `lean/analysis/onset.py` |
| F11 | Silent-lead rule for beat 1 | downbeat | P3 | S | `downbeat.decide_phase` tie-break |
| F12 | 10 % attack-rise placement | phase | **P1** | S–M | `lean/analysis/attack.py` |
| F13 | Encoder-delay and playback-lead contract | timeline | **P1** | M | `lean/analysis/timeline.py`, record, `site-v3` |
| F14 | Calibration methodology (peak not mean, per format, held out) | eval | P2 | S | PR-11 scorers |
| F15 | Entrance vote with attack gate and abstain rule | downbeat | P2 | S | `downbeat.section_change` |
| F16 | Harmonic parity: constants and negative result | downbeat | P3 | M | `downbeat.chroma_change` details |
| F17 | Three-proxy vocal score as cross-check | vocals | P3 | S | PR-11 consistency |
| F18 | Chunk-novelty phrases as baseline, equal split | sections | P3 | S | PR-6 cross-check |
| F19 | Band design lessons, proportion colour | waveform | P3 | S | `waveform.to_json` option |
| F20 | Beat grid as tempo map; rekordbox XML export | export | P2 | M | `lean/export/rekordbox_xml.py` |
| F21 | Phrase vocabulary, palette, cue rules | export | P2 | S | `lean/export/phrase_names.py` |
| F22 | Grid-shift semantics (clamp, refill, downbeat follows) | grid | P3 | S | `grid.shift_grid` |
| F23 | Related-track weights, same-song exclusion | planning | P3 | S | `setplan.same_song` |
| F24 | Staleness rules, settings in record | ops | P3 | S | `analysis_record.settings` |

---

## 9. Top 5 to build first

1. **F13 Playback-lead / encoder-delay contract** (`lean/analysis/timeline.py` + `analysis_record.timeline` + a note for `site-v3`). It is the one place where a 25–50 ms error is **systematic, audible on the customer's player, and invisible to every other measure we have**, because all of our checks run on the ffmpeg-decoded file. S–M, fully testable with an ffmpeg-encoded click track.
2. **F7 Hot-start padding** (`grid.estimate_beats` wrapper). Mix and Intros tracks are cuts that start at full level, which is the exact condition under which a frame-based tracker drops beat 1. Their count: +100 tracks fixed on 1,950. S, synthetic test.
3. **F1 Tempo coherence + F3 mirror test** (PR-2 stability check). Gives spec §3.3 its audio-level, label-free stability measure and a `mode_reason` for edits. M.
4. **F12 Attack-rise placement** (second estimate next to `snap_grid_to_drums`, chosen by lower per-beat IQR, never worse than today). It directly tightens beat-matched seams. S–M.
5. **F4 Prior-weighted tempo choice with window-centred prior** (PR-3), built on F1's coherence as the support term. It closes spec row 8 (87 vs 174) with a soft score rather than only a hard rule. S.

Next in line: F9 (half-beat check), F8 (local phase at seams), F20 + F21 (DJ-software XML export, product decision for stem packs).

---

## 10. What this study did not do

- No code from the repo was run; no number above was reproduced. Their agreement figures are theirs, against one private library of mostly MP3, and rekordbox is the reference, not a human.
- No timing was measured on our songs. Every "gap" is a statement about our code as read (`src/djai/lean/`), checked by grep; where grep found nothing I say so, and a gap may still hide in an unread module.
- Effort and priority are estimates by reading, not by prototyping.
