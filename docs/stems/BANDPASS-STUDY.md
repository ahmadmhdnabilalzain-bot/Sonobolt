# Band-pass filters in stem separation: study and "band rules" proposal

Written 3 December 2026 for the owner's hard rule (3 Dec): *"study band pass filters and how they apply for such stems
breakdown."* Docs only. Nothing here is implemented, measured on our stems, or listened to; every number marked
**[estimate]** is a starting value to be tuned by the measurement plan in section 6, not a finding.

Status vocabulary (AGENTS.md): *implemented* / *measured on these songs* / *listening accepted* are kept apart. This page
is none of the three. What **was** checked is stated: the filter identities in section 1.6 were run on synthetic noise
with scipy 1.18.1 / numpy 2.5.3 (CPU, seconds, no cost), and a few citations were re-read by search on 3 Dec (marked
**[checked]** in the reference list). All other citations are standard references given from memory of the sources and
**not re-fetched this session**; verify before quoting them outside this repo.

Code read for this study: `src/djai/lean/stems_local.py` (main), `src/djai/lean/stems_sonobolt.py` and
`src/djai/lean/bs_roformer/bs_roformer.py` (PR #329, branch `claude/own3-model-20261203`),
`tools/stemtrain/own3/losses.py` (PR #327), `tools/stemlab/own3_eval.py` (PR #326).

Summary in six lines:

1. A band rule is only safe if what it removes from one stem is **added to a named stem**. With the complement form
   `removed = x − H(x)` the four-stem sum equals the mix to float rounding for any linear `H`, any phase, any order
   (section 4). Phase coherence matters for stem quality, not for the sum.
2. Use **zero-phase** (`sosfiltfilt`) Butterworth for offline stems. A zero-phase LP and HP pair of the same order and
   cutoff sums to exactly 1 (checked: 1e-14), crossing at −6 dB. The cost is symmetric ringing, which for the cutoffs
   proposed is below 5 ms and mostly at low frequencies where it is masked by the stem's own sustain.
3. Owner principles (3 Dec): gentle slopes (12-24 dB/oct, LR-type complementary splits) and **nothing above ~ 3 kHz in
   the bass stem**. Result: bass low-pass at 1200 Hz, 24 dB/oct zero-phase, −32 dB at 3 kHz (section 5.5); removed energy to
   melody. Every rule is tagged owner / source / estimate.
   Later owner rules (3 Dec): **melody high-pass at 100 Hz** (removed part to bass) and **vocals high-pass at 80 Hz, not moved to
   bass: discarded**, so the four stems sum to `mix − (vocal sub-80 Hz part)`; see sections 4 and 5.6.
4. Band limits are a **leak remover for the edges** (sub rumble in vocals, hi-hat in bass, 808 sub in drums). They cannot
   separate overlapping content (kick vs 808, bass harmonics vs voice, hi-hat vs sibilance): that needs the model or a
   time-aware rule.
5. The existing legacy layout (`stems_sonobolt.legacy_layout`, 150 Hz low-pass of rhythm → bass) is a crude special case of
   this design and is already exact in the sum; its weakness is the fixed cutoff, not the method.
6. Acceptance is zero-cost on CPU on stems already produced: per-stem SDR must not fall more than 0.2 dB, and the targeted
   leak must fall, before the owner is asked to listen.

---

## 1. Theory

### 1.1 Filter types, order, slope

An ideal band-pass passes `f1 ≤ f ≤ f2` and rejects the rest. Real filters have a transition region. A band-pass is the
cascade of a high-pass at `f1` and a low-pass at `f2`; a band-stop (notch) is the complement. For an `N`-th order
all-pole filter the stop-band slope is `6·N` dB per octave (`20·N` dB per decade). Order trades **selectivity** (steep
edge, less leak across the edge) against **time spread** (impulse response length grows with `N / fc`) and, for IIR, phase
distortion around `fc` (Oppenheim & Schafer [7]).

Butterworth (maximally flat magnitude) [6]: `|H_LP(jΩ)|² = 1 / (1 + Ω^{2N})`, `Ω = f / fc`, −3 dB at `fc`. Digitised
by the bilinear transform with pre-warping, `Ω = tan(πf/fs) / tan(πfc/fs)` ([7], and what `scipy.signal.butter` does).
No ripple in either band, which is why it is the default for stem clean-up: the pass band is not coloured. Chebyshev and
elliptic filters are steeper for the same order but ripple, which would colour a stem; not proposed.

Second-order sections (`output="sos"`) are mandatory for low cutoffs at 44.1 kHz: a 4th-order 25 Hz high-pass has poles
very close to z = 1, and the transfer-function (`b, a`) form loses precision (SciPy documentation [10]). The repo already
uses `sos` (`stems_local.deecho`, `stems_sonobolt.legacy_layout`).

### 1.2 Crossovers: Butterworth vs Linkwitz-Riley

A crossover splits a signal into a low band and a high band that must recombine to the original.

* **Butterworth crossover**, LP and HP of the same order `N`: the two outputs differ in phase by `N·90°` at every
  frequency and each is −3 dB at `fc`. The magnitude sum is flat only for odd orders (N = 1 and N = 3 are the
  cases usually listed); N = 2 has outputs 180° apart (a notch at `fc` unless the HP is inverted, then a +3 dB bump), and
  N = 4 has them in phase (a +3 dB bump at `fc`). So a plain even-order Butterworth pair is not a clean split.
* **Linkwitz-Riley (LR)** [4][5]: LP and HP are each two **cascaded** Butterworth filters of order `N/2` (so LR4 = 2 × B2,
  LR2 = 2 × B1). Each output is −6 dB at `fc`. For LR4 the LP and HP outputs are **in phase** at all frequencies, and
  `LP + HP` is an **all-pass**: magnitude exactly flat, phase that of a 2nd-order all-pass. LR2 outputs are 180° apart, so
  the HP must be polarity-inverted to sum flat.
  Derivation for LR4: with `B_L(s) = 1/(s²+√2 s+1)`, `B_H(s) = s²/(s²+√2 s+1)`, `LP = B_L²`, `HP = B_H²`,
  `LP + HP = (1 + s⁴)/(s²+√2 s+1)²`. The numerator `1 + s⁴ = (s²+√2 s+1)(s²−√2 s+1)`, so
  `LP + HP = (s²−√2 s+1)/(s²+√2 s+1)`, a 2nd-order all-pass: `|·| = 1`, phase `−2·atan(√2 Ω/(1−Ω²))`.
  Checked numerically (section 1.6): max deviation of `|LP+HP|` from 0 dB is 4e-12 dB; LP/HP phase difference 0°.
* Use: LR4 is the usual choice (24 dB/oct, flat sum, in-phase bands). Linkwitz's own paper was about loudspeaker lobing
  [4]; for our purpose only the algebra matters.

### 1.3 Zero-phase (`filtfilt`) vs causal

A causal IIR filter has frequency-dependent group delay, largest near `fc`. Forward-backward filtering (filter, reverse,
filter, reverse; `scipy.signal.sosfiltfilt`, edge handling per Gustafsson [8]) gives zero phase and **squares** the
magnitude: `|H|² `. Consequences, all following from `|H_zp| = |H|²`:

* Effective order doubles (slope `12·N` dB/oct) and the response at `fc` is **−6 dB** (since `|H(fc)|² = 1/2`).
* **A zero-phase Butterworth LP and HP of the same `N` and `fc` sum to exactly 1**:
  `1/(1+Ω^{2N}) + Ω^{2N}/(1+Ω^{2N}) = 1`. This is power-complementarity; with zero phase it is also amplitude
  complementarity. Checked: `filtfilt(LP) + filtfilt(HP) − x` is 4e-14 (relative) in the interior of a 5 s noise signal.
  (Edge samples differ: `filtfilt` pads the ends; we filter whole files, not chunks, and ignore ~3·fs/fc samples at
  each end only in this test.)
* It is **non-causal**: the output at time t depends on the future. Fine offline (our stems are made offline), not for
  live use. It must be applied to the **whole file after overlap-add**, never per inference chunk, or seams appear at
  chunk boundaries (compare `tonal_cut`'s window design in `stems_local`, which exists for exactly this reason).
* Stems stay time-aligned with each other and with the mix (no delay), so no latency compensation is needed.

### 1.4 FIR linear-phase vs IIR

A symmetric FIR of `M` taps has exactly linear phase: constant delay `(M−1)/2` samples, no phase distortion, and can be
made zero-delay offline by shifting. Design by windowed sinc or Parks-McClellan ([7], ch. 7). Costs: length. A
transition width Δf needs `M ≈ A·fs/(22·Δf)` taps for stop-band attenuation `A` dB (Kaiser estimate [7]); a 25 Hz high-pass
with 10 Hz transition at 44.1 kHz needs of the order of 10⁴ taps. For a 1025-tap filter the delay is 11.6 ms (computed).
IIR zero-phase via `filtfilt` gets a similar result with a few multiplies per sample, ringing symmetric, but no control
of the exact stop-band floor. **Choice here: zero-phase IIR Butterworth**; FIR only if a steeper transition than
`N = 4` per pass is shown to be needed (not expected).

### 1.5 Transient smearing and pre-ringing

Any filter with a sharp edge rings. A causal filter rings **after** a transient (post-ringing, energy follows the event);
a zero-phase or linear-phase filter rings symmetrically, so a **pre-ring** precedes the transient. Pre-ringing is the
audible concern for drums: a click gets a faint precursor. Facts relevant to the choice:

* Ring length scales with `1/bandwidth` of the edge. A **low-pass at 150 Hz** rings for milliseconds (measured here:
  1 % of the energy of the zero-phase 4th-order 150 Hz LP impulse response is 4.0 ms before the impulse); an 8 kHz LP is
  below 0.1 ms. High-pass edges at 25-60 Hz are slow too but the ring is a low-level sub-audio wobble.
* Low-frequency pre-ring is much less audible than high-frequency pre-ring: the ear's temporal resolution and masking
  favour it, and the audible effect of phase distortion in the midrange is small under normal conditions
  (Lipshitz, Pocock & Vanderkooy [11]). This is a **statement from the literature on loudspeaker/midrange phase, not a
  measurement on our material**; the owner's listening decides.
* Therefore **edges placed in the low-frequency region (≤ 150 Hz) and the very high region (≥ 4 kHz) are the safe places
  for zero-phase filters; edges in 300 Hz - 3 kHz on transients are not** (snare crack, kick click). No band rule below
  puts a sharp edge on the drums stem at 300 Hz - 4 kHz.
* A way to avoid pre-ring entirely: apply the filter to the **complement only** where the removed energy is tiny
  (section 4's form). If the removed part is 30 dB below the stem there is nothing audible to smear.

### 1.6 STFT-domain masks vs time-domain filters

BS-RoFormer and all mask-based separators do `s_k = iSTFT(M_k · X)`, `X` the mix STFT, `M_k(f,t)` a complex mask. A
band rule can be imposed in either domain:

| | Time-domain filter on the stem | STFT mask multiplied by `g(f)` |
|---|---|---|
| Linear time-invariant | yes: exact convolution, known impulse response | no: windowed overlap-add, approximately LTI only for smooth `g(f)` |
| Edge sharpness | set by order; arbitrary, down to a few Hz | limited by bin spacing: 21.5 Hz at n_fft 2048 (44.1 kHz) |
| Time smearing | symmetric ring of the filter | smearing of the analysis window (46 ms at 2048) plus aliasing |
| Phase | exactly controlled (zero-phase, LR) | whatever the mask has; real-valued `g` leaves phase alone |
| Can depend on time | no (unless made adaptive explicitly) | yes, `g(f,t)` is natural (HPSS, tonal masks) |
| Sum identity | exact by complement | exact if the removed part is `(1−g)·M_k·X` given to another mask |

Rule of thumb adopted: **fixed band edges in the time domain (zero-phase Butterworth); time-varying rules
(adaptive, tracking) in the STFT domain** like the existing `tonal_cut`. `tonal_cut` and `deecho` already follow this
split (`tonal_cut` is STFT masking; `deecho` a zero-phase Butterworth high-pass `butter(2, 3000, "hp")` used to build a
time-varying gain on the high part only, then recombined as `drums − high + high·gain`: exactly the complement form).

Numerical checks (CPU, `chk.py`, not committed; reproduces from the formulas above): subtractive split
`LP(x) + (x−LP(x)) = x` error 4e-16; zero-phase LP+HP error 4e-14; LR4 `|LP+HP|` flat within 4e-12 dB, LP/HP phase
difference 0°; LR2 `|LP²+HP²|` drops to −73 dB (outputs 180° apart) but with the HP inverted is flat within 1e-13 dB.

---

**Zero-phase gain formula, digital.** Section 1.3's `1/(1+Ω^{2N})` with `Ω = f/fc` is the analog form. `scipy.signal.butter`
(bilinear transform) uses `Ω = tan(πf/fs)/tan(πfc/fs)`; the tables in sections 5 and 5.5 were computed with the analog form and
differ from the digital by under 0.5 dB at the frequencies used (3 kHz for `fc` 1200 Hz: analog −32.05 dB, digital/measured
−32.5 dB). `stems_bands.gain_db` uses the digital form and the tests check it against filtered sines.

**Already in the repo:** the tuning harness (`TUNING.md`) searches ensemble **crossovers** between models (low from one
source, high from another, at 150 / 300 / 600 / 2000 Hz) and per-band ensemble weights. That is band splitting between
*models*, not a post filter on a stem; the two are independent and can be measured together.

## 2. What lives where in frequency

Frequencies below are **typical ranges from instrument acoustics and mixing references, not measured on our stems**.
Mixing references ([20], practitioners) are secondary sources and vary by style; instrument acoustics ([15][18][19]) are
primary. Entries computed from equal temperament (A4 = 440 Hz, `f = 440·2^((m−69)/12)`) need no citation. Step 0 of
the measurement plan replaces every "typical" number with a measured band-occupancy curve from the licence-safe stems.

| Element | Fundamental / body | Upper content | Notes and source |
|---|---|---|---|
| Kick drum | body / fundamental ~ 40-100 Hz | beater click ~ 2-5 kHz, some to 8 kHz | acoustic drum membrane modes [18][19]; practice [20] **[estimate]**; electronic kicks go lower |
| Snare | body ~ 150-300 Hz | snare wires / crack ~ 2-10 kHz, noise-like to 16 kHz | [18][19][20] |
| Hi-hat / cymbals | none (inharmonic) | ~ 3-4 kHz up to the Nyquist; closed hat mostly 6-16 kHz, cymbal wash 5-20 kHz | [18][19][20] |
| Percussion (shakers, tambourine, congas, toms) | congas/toms 80-400 Hz; shaker has none | shakers/tambourine 4-16 kHz; conga slaps 1-5 kHz | [19][20] **[estimate]** |
| 808 / sub-bass synth | fundamental 30-60 Hz typical, **pitch-dependent**: it is a tuned note (e.g. D1 = 36.7 Hz, Bb0 = 29.1 Hz in one cited track) | harmonics from distortion/saturation to ~ 1-2 kHz; initial pitch sweep of about a semitone, click at attack | Deruty 2025 [17] **[checked]**: the characteristic sound limits the usable pitch range; most energy near 40 Hz in his example |
| Bass guitar | lowest open string E1 = 41.2 Hz (4-string), B0 = 30.9 Hz (5-string); highest 24th fret on G string ≈ 392 Hz (computed) | strong harmonics to ~ 1-2 kHz; string noise, slap/pick to ~ 5 kHz | [18] **[estimate]** for the upper edge |
| Lead / backing vocals | F0 ~ 80-1100 Hz (bass E2 = 82 Hz to soprano C6 = 1047 Hz) [15] | formants F1 ~ 300-900 Hz, F2 ~ 900-2500 Hz [15]; singer's formant ~ 2.5-3.5 kHz [15]; sibilants /s/ 4-10 kHz; "air" to 16-20 kHz [16] **[checked]** | breath noise and /f/,/s/,/t/ overlap hi-hat range |
| Melodic instruments | piano 27.5 Hz - 4186 Hz fundamentals (computed, A0-C8); guitar E2 = 82 Hz up; strings, brass, synth leads: fundamentals 80 Hz - 4 kHz | harmonics to 10-16 kHz | [18] |

Overlaps that band filters cannot resolve (the interesting part):

* **Kick vs 808** (both 30-100 Hz): same band, different time structure. The kick is short and percussive; the 808 is a
  sustained tuned note (an 808 "kick" is a bass drum used as a bass line). The owner's definition puts the 808 in
  **bass** and the kick in **drums**; no frequency cutoff does that. Only time (note length) or pitch tracking does
  (section 5, rule D2).
* **Bass harmonics vs voice/melody** (200 Hz - 2 kHz): the 3rd-10th harmonics of a bass guitar sit on top of the
  male-voice F0 and F1 region and the left hand of a piano. A low-pass on the bass stem at 150 Hz loses these harmonics
  and puts them in the stem the caller treats as "drums" (see `legacy_layout`).
* **Hi-hat vs vocal sibilance** (4-10 kHz): both noise-like, both bright, both rhythmic; sibilance is aligned with
  syllables, hi-hat with the grid. Neither stem may be low-passed or high-passed to resolve it.
* **Vocal F0 floor vs kick/808** (60-100 Hz): male lead F0 reaches 80 Hz and below in bass singers; content below
  ~ 60 Hz in a vocal stem is almost never voice.
* **Snare body vs vocals/guitar** (150-300 Hz) and **kick click vs presence** (2-5 kHz): all inside the model's job.

---

## 3. How band filtering applies to stem separation

### 3.1 (a) Post-processing on stems

Examples: low-pass the bass stem, high-pass the vocals (owner: 80 Hz) to remove rumble, control drums leakage.

| Fixes | Breaks |
|---|---|
| Sub-bass rumble, plosive thump and kick bleed in vocals (high-pass at 80 Hz, discarded). | Real content outside the band: bass **harmonics** above a low bass cut (150 Hz low-pass deletes the bass guitar's character); a **kick click** if the drums stem is band-limited; the **808 pitch** if the bass is high-passed above its lowest note; air above a vocal low-pass (Monson [16]). |
| Hi-hat and cymbal leak in the bass stem (low-pass reaching its stop band by 3 kHz, owner anchor). | Slap and pick transients above ~ 1.2 kHz are attenuated (−18 dB at 2 kHz, −32 dB at 3 kHz). |
| DC and sub-audio drift. | Nothing audible. |

The model **is not told** about any such cutoff, so post-filtering is a pure change of output; it can only remove
energy the model put in the wrong band, and cannot add what the model missed.

### 3.2 (b) Frequency priors / constraints on masks

Impose a stem-specific window `g_k(f) ∈ [0,1]` on the mask: `M'_k = g_k · M_k`. Sum-preserving form: the removed mask
`(1−g_k) M_k` goes to the destination stem. For a **residual** stem (melody = mix − others) the sum is automatic. Gain: the
constraint holds at every frame and can be soft (`g` = sigmoid in log-frequency). Limits: BS-RoFormer's mask is a free
complex value per bin, so the net **can** violate any band the training data did not forbid, and a post-hoc `g_k`
removes content the model had in fact right (a bass harmonic). The prior should be **only where the data back it**
(e.g. bass above the owner's ~ 3 kHz anchor, vocals below ~ 80 Hz), not a prior on the whole octave.

### 3.3 (c) BS-RoFormer's band-split design

Read from `src/djai/lean/bs_roformer/bs_roformer.py`: `DEFAULT_FREQS_PER_BANDS` (62 bands, the library default; the
Mega53 release yaml may override, `stems_sonobolt.model_config_from_yaml`, so the real edges must be read from the yaml)
at `n_fft = 2048`, 1025 bins, bin width `fs/n_fft = 21.53 Hz`:

| Bands | Bins per band | Band width | Covers |
|---|---|---|---|
| 24 | 2 | 43.1 Hz | 0 - 1034 Hz |
| 12 | 4 | 86.1 Hz | 1034 - 2067 Hz |
| 8 | 12 | 258 Hz | 2067 - 4134 Hz |
| 8 | 24 | 517 Hz | 4134 - 8269 Hz |
| 8 | 48 | 1034 Hz | 8269 - 16538 Hz |
| 1 | 128 | 2756 Hz | 16538 - 19294 Hz |
| 1 | 129 | 2778 Hz | 19294 - 22072 Hz |

Per band the input is a slice of the complex (real/imag × channel) STFT, normalised and linearly projected to the model
width, then the time and frequency transformers run across bands, and each stem's mask estimator maps back per band to
the band's bins (Lu et al. [1]; the idea comes from BSRNN, Luo & Yu [2]; Mel-Band RoFormer overlaps mel-shaped bands, [3]).
What this does and does not give for our purpose:

* It gives **frequency-resolved processing**: the bass region is handled by bands with a 43 Hz pitch, not a single
  lump. The band partition is hard (non-overlapping) in BS-RoFormer; it is only a **tokenisation**, not a filter.
* It does **not** give a frequency constraint: the output masks of one band can put any energy in any bin of that band.
* Bass resolution is thin: the bin spacing 21.5 Hz means that E1 (41.2 Hz) and F1 (43.65 Hz) fall in the same bin; kick
  and 808 at 40-60 Hz are separable only by time behaviour. This is a reason **not** to expect band-split to solve
  kick-vs-808, and why a band prior cannot either.
* The design is what lets a post band filter sit **after** the network without conflict: the network already decided per
  band; our filter edits the edges.

### 3.4 (d) Training losses (multi-resolution, band-weighted)

`tools/stemtrain/own3/losses.py` (PR #327): L1 on the waveform + multi-resolution STFT L1 (windows 4096/2048/1024/512/256, hop
147) + a sum-consistency term, per stem and per sample. The multi-resolution STFT form comes from the vocoder
literature (Yamamoto et al. [14]). It weights every STFT bin equally in linear frequency, so on complex-STFT L1 the
loss is dominated by high-energy bins (low frequency), which is why sub-bass looks fine in the loss while a 5-10 kHz
hi-hat leak into the bass costs almost nothing (the leak is quiet in absolute terms).

| Option | Fixes | Breaks / cost |
|---|---|---|
| **Per-band weighted** STFT loss (e.g. weight each log-spaced band equally, or log-magnitude) | Makes the loss "see" the quiet HF leak and rumble that SDR and plain L1 ignore. | Changes what the model optimises; can lower SDR at constant leak (SDR is energy-weighted [13]); needs a new gate run. |
| **Out-of-band penalty**: `λ·‖B_k(ŝ_k)‖` where `B_k` is stem k's forbidden band | The model learns the band rule itself, can keep a harmonic where it is correct. | Needs reliable "forbidden" bands (we have only estimates); only trains where the ref shows silence. |
| None; post-filter only | Zero training cost, reversible, per-rule measurable. | Cannot recover content the model put wrong. |

Recommendation in section 7.

---

## 4. The sum identity

Let the model give estimates `d, b, v` (drums, bass, vocals) and `m = x − d − b − v` the melody residual, so
`d + b + v + m = x` exactly (the four-stem identity the evaluation expects; sonobolt's 3-stem view is
`rhythm = d + b`). Let each stem `i` have a **linear (or defined by complement) operator** `H_i` that keeps what the rule
keeps, and a **destination** `D(i)`. The removed part is the complement `r_i = s_i − H_i s_i`. The new stems are

```
s'_k = H_k s_k + Σ_{i : D(i)=k} r_i                 (for every stem k)
Σ_k s'_k = Σ_k H_k s_k + Σ_i r_i = Σ_k H_k s_k + Σ_i (s_i − H_i s_i) = Σ_i s_i = x.
```

* **Owner exception (3 Dec): the vocals' sub-80 Hz part is discarded**, not moved. With `Δ = r_vocals` thrown away the identity
  becomes `Σ_k s'_k + Δ = x`, i.e. **drums + bass + vocals + melody = mix − Δ**. `stems_bands.apply_rules` returns `Δ`
  (`report["discarded"]`, plus `discarded_fraction_of_mix`), `check_sum(stems, mix, tol, discarded)` asserts
  `|Σ + Δ − x| ≤ 1e-6`, and the evaluation measures `Δ` (section 6): acceptance < 0.5 % of the vocal energy on average, any
  track above 2 % flagged. Everything else in this section is unchanged.
* It holds for **any** `H_i`: zero-phase, causal, LR, FIR, **even time-varying or non-linear** (STFT mask, gain curves),
  as long as `r_i` is defined as `s_i − H_i(s_i)` and added somewhere. The sum is then exact to float rounding
  (checked 4e-16 for float64 / ~ 1e-7 relative in float32).
* The typical failure is to apply a filter to one stem and forget the complement, or to apply *different* filters to
  the "same" removed band in two stems (e.g. filter bass with LR4 and drums with a Butterworth, then add): the sum
  breaks by `LP_a − LP_b` in the overlap. With the complement form that cannot happen.
* **Where phase coherence does matter** (which is why LR and zero-phase are still preferred): when the transferred part
  is added to a stem that already contains correlated energy in the same band. Example: the vocal stem's sub-60 Hz
  rumble goes to bass (this was the first design; the owner has since made V1 a **discard**, and M1 now sends melody's sub to bass, where the same argument applies); the bass stem has its own 40-60 Hz. The two pieces are components of the same acoustic event
  split between two estimates, so adding them restores **in-phase** content only if the filter that cut the vocal had
  **zero phase** (otherwise the transferred part is delayed by the filter's group delay, up to several ms at 60 Hz, and
  partly cancels the bass). With zero-phase filtering the transferred part is exactly time-aligned. This is the
  concrete reason for `filtfilt` over a causal IIR here. For two-band recombination after independent processing (e.g.
  the mixing engine ducking a bass band) the pair must be **LR4** (`LP + HP` all-pass) or zero-phase power-complementary,
  never a plain Butterworth pair.
* Destination rule: removed **sub** energy (≲ 120 Hz) → `bass`, **except the vocals' sub-80 Hz, which is discarded** (owner, 3 Dec) (the owner's rhythm side of the 3-stem view); removed
  **high** energy (≳ 4 kHz) → `melody` by default (it is "other things in the mix") or `drums` when attack-aligned
  (adaptive variant). Never to a stem that has a rule that would remove it again.
* Order of operations: stem rules act on the **final** `d, b, v` (after `tonal_cut`, `deecho`, in `stems_local`); the
  melody is recomputed last as `x − d' − b' − v'`; it equals `m + Σ r_i with D(i) = melody`, and the identity is
  asserted in code (`max|Σ − x| ≤ 1e-6·max|x|`) as a unit test and at run time.

---

## 5. The proposal: "band rules"

All filters: `scipy.signal.butter(N, fc, ..., output="sos")` applied with `sosfiltfilt` (zero phase) to the **whole stem
at the model rate**, complement form. `N` is the per-pass order; the effective slope is `12·N` dB/oct and `fc` is the
**−6 dB** point (section 1.3). Status (provenance): **O** = from the owner, **S** = sourced to a reference, **E** = estimate to be tuned (tune half only,
section 6). No cutoff below is measured.

**Owner principles (3 Dec 2026, relayed by the coordinator, verbatim: "we dont do the band pass very sharply. for example
808 or bass guitar should not have frequencies above 3k hz").** They fix the design:

1. **Gentle slopes**, 12-24 dB/oct (`N` = 1 or 2 per zero-phase pass), complementary splits (Linkwitz-Riley magnitude),
   cutoffs set **generously** away from the musical content so harmonics and kick clicks survive. No `N ≥ 3` brick walls.
   Note: a zero-phase Butterworth pass of order `N = 2` has exactly the magnitude of an LR4 (it is `B2²`), so the rules
   below *are* LR4-magnitude filters, with zero phase instead of the LR4's all-pass phase.
2. **The bass stem (808 or bass guitar) carries nothing above about 3 kHz** (owner anchor, origin O). Everything removed
   goes to melody, as a complement, so the sum is unchanged. The corner and slope that meet this are derived in 5.5.

| ID | Stem | Filter | `fc` | `N` (dB/oct) | Phase | Removed energy goes to | Status | Why / what it protects |
|---|---|---|---|---|---|---|---|---|
| D1 | drums | high-pass | 20 Hz | 2 (24) | zero | bass | E (gentle, generous) | No acoustic drum fundamental is below ~ 40 Hz [18]; gain at 40 Hz −0.5 dB, 30 Hz −1.6 dB, 20 Hz −6 dB (computed); kick fundamentals untouched. |
| D2 | drums | adaptive: sustained tonal part 30-150 Hz | n/a | n/a | STFT mask | bass | E | Moves **808 tails** (stable partial for ≥ ~ 120 ms with a stable pitch, [17]) from drums to bass; kick (short, decaying, sweep) stays. Uses an HPSS-style median filter along time [21]; same machinery as `tonal_cut`. Detailed in 5.2. |
| D3 | drums | none above 150 Hz | | | | | S, O (not sharp) | Cymbals to 20 kHz and kick click (2-5 kHz) are drums content [18][19]; do not band-limit. |
| B1 | bass | low-pass | **1200 Hz** | 2 (24) | zero | melody (variant B1b: drums if attack-aligned) | **O** (nothing above ~ 3 kHz) + E (corner and order, 5.5) | Owner anchor: reaches −32 dB at 3 kHz and −42 dB at 4 kHz, keeps 500 Hz at −0.3 dB and 1 kHz at −3.4 dB (computed). Bass harmonics to ~ 1-2 kHz [18]; above that the stem is hi-hat/vocal bleed. 150 Hz would be wrong (it deletes the bass harmonics; see 5.3). |
| B2 | bass | adaptive harmonic ceiling, **may only lower B1's corner** (never raise it above the owner's 3 kHz anchor) | `min(1200, 40·f0_max(t))` Hz | 2 (24) | STFT mask / zero | melody | E | Where F0 tracking is reliable, tighten the corner to the 40th harmonic of the tracked note; elsewhere B1 stays. Key-aware lowest note, section 5.4. Optional, off by default. |
| B3 | bass | none below | | | | | S | 808 and bass fundamentals reach ~ 29-31 Hz [17] and below with pitch glides; any bass high-pass would delete the pitch. Sub-audio (< 20 Hz) is left to a mastering choice, not separation. |
| V1 | vocals | high-pass | **80 Hz** | 2 (24) | zero | **discarded** (not moved) | **O** (80 Hz; discard) | Owner, 3 Dec: "fine adjust vocals to 80. dont move it to bass"; coordinator: discarded, since below 80 Hz in a vocal stem is mostly rumble, plosives and bleed, and sending it to melody would push it into bass through M1. `fc` is the −6 dB point. Gain at 50 / 65 / 80 / 82 / 100 / 150 / 200 Hz: −17.6 / −10.4 / −6.0 / −5.6 / −3.0 / −0.7 / −0.2 dB (computed, digital). Consequence in 5.6. |
| V2 | vocals | none above | | | | | S | Sibilance and air to 16-20 kHz are voice [16]; no low-pass. |
| V3 | vocals | adaptive: HF transients ≥ 6 kHz coincident with a drums attack | 6000 Hz | 2 | STFT/time gate | drums | E | The hat/cymbal that leaks into the vocal stem: moved only when a drums attack (existing `stems_local.attacks`) sits within ± 15 ms **and** the vocal has no voicing at that time. Sibilants on beat survive when the voicing test passes. |
| M1 | melody | high-pass | **100 Hz** | 2 (24) | zero | bass | **O** | Owner, 3 Dec: "melody should cut at 100 Hz". `fc` = the −6 dB point ("cut at 100 Hz" read as half amplitude there). Gain at 50 / 80 / 100 / 150 / 200 Hz: −24.6 / −10.7 / −6.0 / −1.6 / −0.5 dB (computed, digital). The removed part goes to bass as a complement (sum exact). Consequences in 5.6. |
| M2 | melody | none other | | | | | S | Melody gets only what the others give; no rule may delete mix content. |

Notes:

* **LR4 alternative**: where two bands from the **same** stem are later treated separately (e.g. mixing engine acts on
  `bass < 120` and `bass > 120`), use `butter(2, fc)` twice in cascade for each of LP and HP (LR4, [4][5]); the pair
  `LP + HP` is an all-pass (flat), outputs in phase. Not needed for the rules above, which are all single-edge with
  complement.
* Rules **D1, M1** add sub energy to bass and **V1 discards** (owner);  rules **B1, B2** only add HF energy to melody; V3 and D2 are the
  only ones that move **audible** content, and are therefore adaptive and off by default until measured.
* **Naming of the legacy layout**: `stems_sonobolt.legacy_layout(bass_mode="lowpass", split_hz=150)` splits the rhythm
  stem with a zero-phase 4th-order Butterworth LP at 150 Hz and uses the complement for drums (exact sum, the same method as
  here). Its defect is that the 150 Hz cutoff is fixed and the low-pass keeps kick body and 808 in "bass" but sends bass
  guitar harmonics above 150 Hz to "drums" (the docstring states this). The rules above apply when the model gives a
  **separate** bass stem (Mega53's bass head in the cascade, or an `rhythm = drums + bass` model with its own bass
  output); for a pure 3-stem Sonobolt output the 150 Hz split stays the fallback (and its cutoff is the first thing
  the measurement plan tunes, since the owner's layout needs a bass stem).

### 5.1 Why zero-phase, `N = 2` (24 dB/oct, LR4 magnitude), and the −6 dB convention

`N = 2` per pass with `filtfilt` is 24 dB/oct effective and has exactly the magnitude of an LR4 (`B2²`). It is the
steepest slope the owner's "not very sharp" allows (12-24 dB/oct). The stop band is 36 dB down at one-and-a-half
octaves from `fc`, and the ringing is a few ms for the corners used (section 1.5). `N = 1` (12 dB/oct) is the gentler
alternative; for the bass anchor it cannot reach the stop band without eating the harmonics (5.5), so it is kept for the
sub edges only. `N ≥ 3` is not proposed (owner principle 1).

### 5.2 Adaptive 808 rule (D2)

Fixed bands cannot separate kick from 808. Pitch- and time-aware rule, STFT domain, only 30-150 Hz of the drums estimate
`D` with the mix as reference:

1. `H = median over time (≥ 11 frames, ~ 130 ms at hop 512, n_fft 2048)` of `|D|` and `P = median over frequency (≥ 9 bins)`
   of `|D|`, as in harmonic/percussive separation by median filtering [21] (the same pair as `tonal_cut`, which uses 31
   frames and 9 bins for 250-2000 Hz).
2. Tonal ratio `T = H² / (H² + (β·P)²)`, with β≈ 2; the band 30-150 Hz only.
3. Moved to bass: `T · D` (the removed energy) via the complement form; drums keep `(1−T)·D`.
4. A pitch-tracking refinement (the 808 is a **tuned** note): track the dominant F0 in 25-120 Hz of
   the bass+drums sum with a YIN/pYIN-style tracker; accept a tonal segment as 808 only when F0 is steady within
   ± 1 semitone for ≥ 120 ms and the note onset lines up with a drums attack. The kick's pitch sweep (about one
   semitone at the attack in a classic TR-808 kick [17]) distinguishes a kick tail from a held note by duration.
   **Limit:** an 808 with long glides and a kick that sustains share all features; the rule can mis-move a long kick tail.

### 5.3 Why the bass has no hard low-pass at 150 Hz

150 Hz would be sourced from "the kick and 808 live below it", which is true of the **fundamentals** and false of a
bass guitar's character (harmonics 2-10 sit at 80-1000 Hz). If bass is made by splitting `rhythm` at 150 Hz, then
(a) drum energy above 150 Hz (snare body 150-300 Hz, kick click) stays in drums as intended, (b) the bass stem has only
the fundamental region and sounds muffled, and (c) the bass harmonics > 150 Hz are in drums. Both are gone when the
bass stem comes from a real bass head (Mega53's, the cascade) and only the edge rules B1/B2 apply.

### 5.4 Key-aware bass cutoff (adaptive B2 detail)

If a key/scale estimate exists, the set of plausible bass fundamentals is the key's pitch classes between the lowest
string/808 note and ~ 392 Hz (computed). Use it to (1) bound the **lowest** meaningful bass F0 per song (sets D1's `fc`
as `0.8 × f_lowest` instead of the fixed 25 Hz: a song in G has no note below G0 = 24.5 Hz if an 808 goes to that, but a
rock bass in E1 has nothing below 41 Hz), and (2) bound the harmonic comb in B2. **Limit:** the repo has no key
estimator today (searched `src/djai/lean` for key detection on 3 Dec: none), so this needs either the tagger/analysis
module or a chroma-based key estimate (Krumhansl-Schmuckler) added first; do not claim it until built. Estimate only.

---

### 5.5 Bass low-pass: corner and slope for "nothing above ~ 3 kHz" (owner anchor)

Zero-phase Butterworth amplitude response `A(f) = 1 / (1 + (f/fc)^{2N})` (section 1.3), gain in dB, computed (CPU, no
audio); `fc` is the −6 dB point. Columns are the frequency at which the gain is read.

| Slope | `fc` | 500 Hz | 1 kHz | 1.5 kHz | 2 kHz | **3 kHz** | 4 kHz | Reading |
|---|---|---|---|---|---|---|---|---|
| 12 dB/oct (N=1) | 1000 | −1.9 | −6.0 | −10.2 | −14.0 | **−20.0** | −24.6 | cannot reach −24 dB at 3 kHz without cutting 1 kHz by 6 dB or more |
| 12 dB/oct (N=1) | 700 | −3.6 | −9.7 | −15.0 | −19.2 | **−25.7** | −30.5 | meets −24 dB only by cutting the harmonics from 500 Hz: rejected |
| 24 dB/oct (N=2) | 1500 | −0.1 | −1.6 | −6.0 | −12.4 | **−24.6** | −34.2 | harmonics kept; −24.6 dB at 3 kHz: minimum acceptable |
| **24 dB/oct (N=2)** | **1200** | −0.3 | −3.4 | −10.7 | −18.8 | **−32.1** | −41.9 | **proposed**: −32 dB at 3 kHz, −42 dB at 4 kHz |
| 24 dB/oct (N=2) | 1000 | −0.5 | −6.0 | −15.7 | −24.6 | **−38.3** | −48.2 | tighter: ~ −40 dB at 3 kHz, 1 kHz already −6 dB |
| 36 dB/oct (N=3) | 1500 | 0.0 | −0.7 | −6.0 | −16.4 | **−36.3** | −51.1 | steeper than the owner's 12-24 dB/oct: for comparison only |

Decision (origin: **owner** for the anchor, **estimate** for the corner): **`fc` = 1200 Hz, 24 dB/oct zero-phase
(LR4 magnitude)**: energy at 3 kHz is 32 dB down (a factor of 40 in amplitude), at 4 kHz 42 dB down, while 500 Hz is
−0.3 dB and 1 kHz −3.4 dB, so the audible harmonic range of a bass guitar or 808 (to ~ 1 kHz) is intact. The
"−24 to −40 dB at 3 kHz" request is met inside 1000-1500 Hz at N=2; the three corners 1000, 1200, 1500 are the arms of
the measurement (below). A 3 kHz corner is **not** what the owner means: a corner at 3 kHz would leave the stem
only 6 dB down there.

Test of the anchor (Step 0): on the **tune-half true bass stems**, measure the fraction of energy above 3 kHz
(expected: very small). If it is not negligible on some tracks (synth bass leads, slapped bass), report it to the
owner: the anchor is then removing real content on those tracks, and the acceptance rule's SDR guard shows the cost.

### 5.6 Owner rules M1 (melody at 100 Hz) and V1 (vocals at 80 Hz): consequences, stated plainly

Both use the same corner definition: zero-phase order 2 (24 dB/oct), `fc` = the **−6 dB** point. With `fc` = 80 Hz the
gain is −3 dB at 100 Hz; if the owner wants "−3 dB at 100 Hz" for the melody too, that is `fc` ≈ 80 Hz, and "cut at 100 Hz" as written
is −6 dB at 100 Hz. Computed gains (digital, `stems_bands.gain_db`):

| Hz | 50 | 65 | 80 | 82 | 100 | 150 | 200 |
|---|---|---|---|---|---|---|---|
| M1, `fc` 100 (melody → bass) | −24.6 | −16.4 | −10.7 | −10.1 | **−6.0** | −1.6 | −0.5 |
| V1, `fc` 80 (vocals → discard) | −17.6 | −10.4 | −6.0 | −5.6 | −3.0 | −0.7 | −0.2 |

What this costs (expected, not measured):

* **Melody:** low piano notes (A0-C2 is 27.5-65 Hz fundamentals), pads, synth bass-like notes and any kick-like content that the
  models left in the melody and that lies below ~ 100 Hz move into the **bass stem** (−6 dB at 100 Hz means half the amplitude
  moves; a 65 Hz piano fundamental is 16 dB down in melody and arrives in bass). The harmonics of those notes stay in melody.
* **Interplay with the bass low-pass:** B1 only removes bass content above ~ 1.2 kHz, so it does not touch the sub that M1 delivers;
  all removals are computed from the original stems, so M1's incoming part is not filtered again. The band 60-150 Hz is therefore
  **in both** the bass stem's own content and the part M1 adds, which can double-count bass-like energy there if the model had already
  put the same low note in both stems (they are separate estimates of the same source). It also means bass-vs-melody leak
  at 100 Hz is now decided by the rule, not the model; the bass leakage metrics (section 6) are read per arm, `M1` alone and `all`.
* **Vocals:** a deep male fundamental (≈ 80-100 Hz) is **attenuated** (−6 dB at 80 Hz, −3 dB at 100 Hz) and the removed part
  is **thrown away**, together with chest resonance below 100 Hz (which sits at the edge: −3 dB at 100 Hz, −0.7 at 150 Hz). At 65 Hz
  (bass singers) the loss is 10 dB. This is a real loss of low vocal body, the owner has chosen it; the measurement tells
  how much (discarded share of the vocal energy per track, acceptance < 0.5 % on average, flag > 2 %) and the SDR guard shows
  the cost against the true vocal stem. Nothing of this reaches bass or melody.
* **Sum:** drums + bass + vocals + melody = mix − (vocal sub-80 Hz part), exactly (section 4).

## 6. Measurement plan (CPU, zero cost, no paid runs)

Principle: the stems are **produced once** per system on the held-out tracks, saved as WAV (float32) to a local
directory, and the band rules are applied **offline in seconds**; nothing is re-run on a GPU. Stem sources: R0 (the
cascade, `stems_local`), R0c (Mega53 one-pass), and the Sonobolt checkpoint (`own3_eval.system_from_dir(DIR)` takes
pre-computed `DIR/<track>/{drums,bass,vocals,melody}.wav`, so no new loader is needed).

### Step 0: set the cutoffs from the tune half

On the **tune-half licence-safe tracks** (about 15; `docs/stems/TUNING.md` names: arteshtorm-out-of-control, opticalnoise-mirage,
wainwright-death-of-ase, -hardcore-1, -trance-17, -under-the-over, jcmac-let-me-get-a-drink, albumdb-01, -03, -04, -07, pick-a-side,
van-klimen-cabeza-de-platino, arteshtorm-dull-jungle, vasas-living-room-floor), compute for each **true stem**
(drums, bass, vocals) the long-term power spectrum and the cumulative energy curve. Set each **E** cutoff where the true
stem's cumulative energy is ≤ 0.1 % (below the high-pass edge) or ≥ 99.9 % (above the low-pass edge), then round to a
convenient value and halve the edge to keep the margin. This turns "typical" into "measured on these tracks"; it is
recorded as a table with its method and limits (15 tracks, 3 sources of true stems; the `jcmac` role files are not whole
drum/vocal stems, `HELDOUT-LICENCE-SAFE.md`). **Choices see the tune half only (`TUNING.md` rule); the acceptance below
is on the held-out half only.**

### Step 1: the arms

Per system, arms from the same saved stems: `base` (no rules); each rule alone (`D1`, `V1`, `M1`, `B1`, plus adaptive
`D2`, `V3`, `B2` as separate arms); a **slope comparison** for B1 and for each high-pass (12 vs 24 dB/oct at matched
corners, and B1 at `fc` = 1000 / 1200 / 1500 Hz); V1 at 60 / 80 / 100 Hz (what the discard costs at the owner's corner and its neighbours), M1 at 50 / 80 / 100 / 150 Hz (including the owner's 100 Hz), and `all` (every accepted rule). All arms from the same saved stems, so the only
variable is the rule.

### Step 2: metrics on the 15 held-out tracks

Held-out tracks: the 15 licence-safe held-out tracks of `tools/qa/stems_split.py` (`assign`, the authority; run on 3 Dec
2026): albumdb-02, -05, -06, -08, -09, arteshtorm-baussea, arteshtorm-mirage-or-quantum, arteshtorm-welcome-to-paradtise,
deadrobot-orion, deadrobot-web-crawler, pascoe-file-bomb, ten-letters-into-the-light, wainwright-fdt-y, wainwright-sizzle,
wainwright-zopiclone. (The `TUNING.md` table had put jcmac-let-me-get-a-drink on the held-out side; `assign` puts it on the
tune side, and the table was corrected in the implementation PR.) wainwright-fdt-y has not run on all arms yet
(`HELDOUT-LICENCE-SAFE.md`).

| Metric | How | Source |
|---|---|---|
| **Per-stem SDR** (drums, bass, vocals, melody, rhythm) | `own3_eval.score` (plain SDR, dB) | PR #326; SDR definition [13] |
| **Band-wise SDR** | SDR computed on the same stem filtered into 5 octave-ish bands (≤ 60, 60-250, 250-2 k, 2-8 k, > 8 k Hz) with a zero-phase band-pass bank | new, in the eval script, not in the rules; shows what plain SDR hides (HF leak is quiet) |
| **Melody-in-rhythm leak** | `ears.stemcheck_full.check_full` pair `melody_in_drums` with rhythm as "drums", readings `re_stem_db` and `loop_safe_db` (dB, lower is cleaner) | PR #326 (`LEAK_READINGS`) |
| **Bass leakage** | (i) energy of the bass stem above 1 kHz relative to the true bass stem's energy above 1 kHz (dB, ref-based); (ii) gain-only projection leak `10 log10(‖P_ref_j e_bass‖² / ‖P_bass e_bass‖²)` for `j` = drums, vocals, melody (zero-lag scalar projection; a simplified BSS-eval SIR [13], not the full filtered projection) | new, limits: zero-lag only, pure level |
| **Vocal leakage** | same projection leak of drums and bass references into the vocals estimate, plus energy of the vocal stem below 60 Hz relative to true vocals | new |
| **Drums leakage** | projection of bass and melody references into drums; energy of drums above 5 kHz that the vocal reference also has | new |
| **Sum identity** | `max|d'+b'+v'+m' − x| / max|x|` per track | must be ≤ 1e-6 (float32 write) |
| **Edge audits** | for each rule, the **removed** energy as a fraction of the stem's energy in dB, and the fraction of the true stem's energy it removed (ref-based). A rule that removes a true-stem fraction > 0.1 % has cut content. | the ground truth is the licence-safe true stem |

### Step 3: the acceptance rule

Candidate rule set `R` passes if, on the **held-out** half, comparing to `base` per track (paired, 2000-resample
percentile bootstrap, seed 20261203, as `own3_eval`):

1. **No stem loses more than 0.2 dB** of mean paired SDR (each of drums, bass, vocals, melody and rhythm; stricter
   than the training gates' −0.5 dB for rhythm/bass, G1), and no stem loses more than 1.0 dB on any single track.
2. The **targeted leak falls**: the rule's named leak (D1/V1/M1: sub energy in the wrong stem; B1: bass-stem energy above 3 kHz, which should fall by ≥ 24 dB relative to `base` (that is the anchor; the filter already guarantees it, so the real test is the SDR guard and the content audit) in
   bass; V3: hat energy in vocals; D2: tonal sub energy in drums) has a negative mean paired difference whose
   bootstrap upper bound is < 0, **or** the mean fall is ≥ 1 dB with the same sign on ≥ 10 of 15 tracks. With 15 tracks the
   interval is wide; a result inside the noise is reported as such and the rule is **not** adopted.
3. The **melody-in-rhythm leak is not worse** than `base` by more than the G2 limit (mean ≤ +2 dB; for these rules
   it should fall or stay).
4. **Sum identity** error ≤ 1e-6, and the edge audit shows < 0.1 % of true-stem energy removed on average (< 1 % on any
   track), or the rule is declared lossy and re-tuned on the tune half only.
4b. **Vocal discard** (V1): the mean over tracks of `‖Δ‖² / ‖vocals‖²` is < 0.5 %; tracks above 2 % are listed (flagged, not
   automatically failed); the share of total mix energy discarded is reported per track.
5. A rule that passes 1-4b but with no measured effect (|Δ| inside noise on every metric) is **dropped**, not kept
   "for safety".

Reporting: per rule a table of per-track paired differences, the mean and CI for each metric, and the removed-energy
audit; states that this is **measured on 15 held-out licence-safe tracks**, not listening. jcmac (tune half) has
role files that are not whole drum and vocal stems (`HELDOUT-LICENCE-SAFE.md`): exclude its drums and vocals SDR from the
step-0 occupancy curves.

### Step 4: owner listening (not part of this PR)

Only for rule sets that pass step 3. Pairs `base` vs `R` for the five tracks with the **largest** removed-energy
fraction and the five with the largest leak reduction, blind and order-randomised, solo stems plus the full
sum. Listening accepted only on the owner's word; until then every sentence says "implemented / measured", never
"better". The owner's ears also decide the one thing the plan cannot: whether the pre-ring of the zero-phase edges is
audible on drums (the drums stem has the lowest-frequency edge, D1, 20 Hz).

---

## 7. Where it plugs in

### 7.1 `src/djai/lean/stems_bands.py` (new, pure functions, numpy + scipy only)

Proposed API (not written in this PR, which is docs only):

```
@dataclass(frozen=True) class Rule: stem, kind ("hp"|"lp"), fc_hz, order, to ("bass"|"melody"|"drums")
RULES_DEFAULT: tuple[Rule, ...]            # D1, V1, M1, B1 (the static ones)
def edge(x, rate, kind, fc, order) -> (kept, removed)      # sosfiltfilt; removed = x - kept (complement)
def apply_rules(stems: dict, rate, rules=RULES_DEFAULT, report=True) -> (stems, report)
def check_sum(stems, mix, tol=1e-6) -> float                # raises on violation
def adaptive_808(drums, bass, mix, rate, ...) -> (drums, bass)     # D2, off by default
def adaptive_hat_leak(vocals, drums, mix, rate, attacks, ...) -> (vocals, drums)   # V3, off by default
```

No I/O, no model, no state; the report lists the removed-energy dB per rule (the edge audit above). Tests: sum
identity (random stems), zero-phase (no group delay: impulse at t stays at t), `D1` leaves a 60 Hz sine within 0.1 dB and
removes a 10 Hz sine, `B1` passes 500 Hz within 0.5 dB and is ≥ 30 dB down at 3 kHz, order-of-operations (melody last).

### 7.2 Call sites

* `stems_sonobolt.separate` (`claude/own3-model-20261203`): after the model chunks are joined and the legacy layout is
  built, `apply_rules` on the four stems before `write_wavs`; new `settings["band_rules"]` (`"off"` default, `"static"`,
  `"adaptive"`), default **off** until a rule set has passed section 6 and the owner has listened. The pure 3-stem output
  (`rhythm`, `vocals`, `melody`) can use only the rules that make sense without a bass stem: V1 (to rhythm), M1 (to rhythm).
* `stems_local._separate` (the cascade): after `tonal_cut` and `deecho`, before `stems["melody"] = mix − drums − vocals`.
  Today bass is `est[recipe["bass"]]` when `cfg["bass"]` is on, with melody still `mix − drums − vocals` (the bass
  is not subtracted, so melody contains it; `own3_eval.parts_to_stems` redefines it for scoring). That is a pre-existing
  point to settle before rules that move energy **to bass** are accepted: the four-stem identity needs
  `melody = mix − drums − bass − vocals` when the bass stem is written. Do not apply B1/B2/D1/V1/M1 to the cascade until
  that line is decided; flagged for the coordinator.
* Interplay with `tonal_cut` and `deecho` (existing, drums only): disjoint bands. `tonal_cut` acts on 250-2000 Hz of
  drums using the melody estimate and moves partials to the melody (via the residual); D1/D2 act on ≤ 150 Hz, B1 acts on
  the bass stem, V1/V3 on vocals. `deecho` works on drums above 3 kHz as a time-varying gain with the same
  zero-phase-high-pass-and-complement shape as `edge`. Order: `tonal_cut → deecho → band rules → melody residual`. D2 and
  `tonal_cut` use the same median-filter machinery and must not both touch 250 Hz: D2 stops at 150 Hz.
* `legacy_layout`'s 150 Hz split stays only as the fallback when no bass stem exists (3-stem model); once a
  4-stem Sonobolt (or the cascade's bass head) exists, it is not used.

### 7.3 Training: does a band-weighted loss belong in F1/F2?

Recommendation: **not in F1 or F2 as the first change.** Reasons: (1) F1 trains only the heads at lr 1e-5 for 6000 steps
(`configs/f1.yaml`); its gate G1 is parity with R0, and adding a new loss term changes two things at once (what the model
is optimised for, and the stems), which the gate cannot separate; (2) the post-filter rules are measured at zero
cost first, and each is reversible, a loss change is not; (3) if the zero-cost measurement shows that a leak is **content-
dependent** (a rule helps on EDM but hurts on indie/folk, G2 reports by genre), a loss term is the right tool, because the
model can learn when the band holds content and the filter cannot.

If section 6 shows a leak the rules cannot fix (HF in the bass stem when the rule `B1` costs SDR), add in **F2 only**,
as a single labelled change: (i) a **log-band weighted** MR-STFT term (octave-band weights on `losses.mr_stft`, so the quiet
HF leak counts), or (ii) the **out-of-band penalty** on the true-stem's silent band. Gate: same G2 plus a before/after
of the section-6 leak table. Risk: the model "hides" energy by moving it to the melody residual (melody is the free
stem), which `own3_eval` G2 catches through the melody SDR and the leak metric.

---

### 7.4 Implementation status (branch `claude/stems-bands-20261203`, separate draft PR)

`src/djai/lean/stems_bands.py` (rules D1, B1, V1 (80 Hz, discard), M1 (100 Hz, to bass); D2, B2, V3 behind `adaptive`), `tests/test_lean_stems_bands.py`,
`tools/stemlab/bands_eval.py` + `tools/stemlab/test_bands_eval.py`, the `band_rules` setting (`"off"` default, `"static"`,
`"adaptive"`, or a list of ids) in `stems_local.SETTINGS`, read by `stems_sonobolt.split_array` and by the cascade in
`stems_local._separate`. With the setting on, the cascade writes `other` = mix − drums − bass − vocals (after the rules) and the
legacy `melody` = other + bass; with it off nothing changes. Implemented and unit-tested on synthetic audio only; not run on real
stems, not heard.

## 8. Expected benefits and risks (all expectations, none measured)

| Benefit (expected) | Risk |
|---|---|
| Removes sub rumble and plosive thump from vocals; reduces vocal-stem leakage of kick/808. | If the vocal stem has real bass-singer content < 50 Hz (rare), it moves to bass; the edge audit measures it. |
| Removes sub-audio and DC energy from drums; no change to kick body or click. | None expected at 20 Hz (−0.5 dB at 40 Hz); low-frequency pre-ring on a zero-phase edge (ms, sub-audio). |
| Removes HF hi-hat/vocal bleed from the bass stem; cleaner bass for the mixing engine's bass-hold logic. | Slap/pick and synth-lead content above ~ 1.5 kHz moves to melody by owner decision (at 3 kHz −32 dB). Wrong if the bass stem is a synth bass with real HF content (some EDM leads). |
| Keeps the sum exact and the stems time-aligned. | None if the complement form is used and tested. |
| Adaptive D2 puts 808 tails in bass, the owner's definition. | Mis-moves a long kick tail; needs the measurement and probably per-genre tuning. |
| Zero cost, offline, reversible. | Plain SDR is energy-weighted and dominated by LF; HF improvements may not show in SDR, so the section-6 band-wise metrics must carry the claim. |

Things this study does **not** show: that any rule improves listening; that any cutoff is right (all **E** values are
untested); that band-pass filtering can separate kick from 808, bass harmonics from voice, or hi-hat from sibilance (it
cannot).

---

## References

Checked on 3 Dec 2026 by search (title/venue/authors confirmed): [4] Linkwitz 1976 (AES e-library id 2649; paper itself
not retrieved); [16] Monson et al. 2014 (open access, PMC4059169); [17] Deruty 2025 (arXiv 2502.07524).
Everything else: standard references cited from memory of the source, **not re-fetched this session**.

1. Lu, W.-T., Wang, J.-C., Kong, Q., Hung, Y.-N. "Music Source Separation with Band-Split RoPE Transformer."
   ICASSP 2024. arXiv:2309.02612.
2. Luo, Y., Yu, J. "Music Source Separation with Band-Split RNN." IEEE/ACM Trans. Audio, Speech, Lang. Process. 31,
   2023. arXiv:2209.15174.
3. Wang, J.-C., Lu, W.-T., Chen, M. "Mel-Band RoFormer for Music Source Separation." arXiv:2310.01809 (2023).
4. Linkwitz, S. H. "Active Crossover Networks for Noncoincident Drivers." J. Audio Eng. Soc. 24(1), 2-8, 1976. **[checked]**
5. Lipshitz, S. P., Vanderkooy, J. "In-Phase Crossover Network Design." J. Audio Eng. Soc. 34(11), 1986.
6. Butterworth, S. "On the Theory of Filter Amplifiers." Wireless Engineer 7, 536-541, 1930.
7. Oppenheim, A. V., Schafer, R. W. *Discrete-Time Signal Processing*, 3rd ed., Pearson, 2010 (bilinear design, IIR/FIR,
   Kaiser window estimate).
8. Gustafsson, F. "Determining the Initial States in Forward-Backward Filtering." IEEE Trans. Signal Process. 44(4),
   988-992, 1996 (the method behind `scipy.signal.filtfilt`/`sosfiltfilt` edge handling).
9. Smith, J. O. *Introduction to Digital Filters with Audio Applications*, CCRMA, Stanford (online book).
10. SciPy documentation: `scipy.signal.butter`, `sosfiltfilt` (second-order sections for numerical stability).
11. Lipshitz, S. P., Pocock, M., Vanderkooy, J. "On the Audibility of Midrange Phase Distortion in Audio Systems."
    J. Audio Eng. Soc. 30(9), 580-595, 1982.
12. Allen, J. B., Rabiner, L. R. "A Unified Approach to Short-Time Fourier Analysis and Synthesis." Proc. IEEE 65(11), 1977;
    Griffin, D. W., Lim, J. S. "Signal Estimation from Modified Short-Time Fourier Transform." IEEE Trans. ASSP 32(2), 1984
    (mask modification of an STFT is not an exact LTI filter).
13. Vincent, E., Gribonval, R., Févotte, C. "Performance Measurement in Blind Audio Source Separation." IEEE Trans.
    Audio, Speech, Lang. Process. 14(4), 2006 (SDR, SIR); Le Roux, J. et al. "SDR - Half-baked or Well Done?" ICASSP 2019.
14. Yamamoto, R., Song, E., Kim, J.-M. "Parallel WaveGAN." ICASSP 2020 (multi-resolution STFT loss); the loss in
    `tools/stemtrain/own3/losses.py`.
15. Sundberg, J. *The Science of the Singing Voice*, Northern Illinois Univ. Press, 1987 (singer's formant, vocal ranges);
    Peterson, G. E., Barney, H. L. "Control Methods Used in a Study of the Vowels." J. Acoust. Soc. Am. 24(2), 1952.
16. Monson, B. B., Hunter, E. J., Lotto, A. J., Story, B. H. "The perceptual significance of high-frequency energy in the
    human voice." Front. Psychol. 5:587, 2014. doi:10.3389/fpsyg.2014.00587. **[checked]**
17. Deruty, E. "Harmonic and Transposition Constraints Arising from the Use of the Roland TR-808 Bass Drum." arXiv:2502.07524
    (2025). **[checked]**
18. Fletcher, N. H., Rossing, T. D. *The Physics of Musical Instruments*, 2nd ed., Springer, 1998.
19. Rossing, T. D. (ed.) *Science of Percussion Instruments*, World Scientific, 2000.
20. Senior, M. *Mixing Secrets for the Small Studio*, Focal Press, 2011; Owsinski, B. *The Mixing Engineer's Handbook*,
    practitioner references for style-dependent frequency regions; secondary, to be replaced by Step 0 measurements.
21. Fitzgerald, D. "Harmonic/Percussive Separation using Median Filtering." DAFx-10, 2010; Rafii, Z. et al. "An Overview of
    Lead and Accompaniment Separation in Music." IEEE/ACM TASLP 26(8), 2018.
22. Rafii, Z., Liutkus, A., Stöter, F.-R., Mimilakis, S. I., Bittner, R. "The MUSDB18 corpus for music separation." 2017
    (the benchmark behind the repo's MUSDB18 clips).
