# How stem separation works: the study behind our own separator

Written 5 November 2026, before the design was fixed and before any model code was written, because the owner asked for the study first. Sources are papers and each vendor's own documents. No third-party code was read for copying and no third-party weights were used to produce this.

**How to read the evidence.** Every number carries one of these marks, and numbers under different metrics must not be compared.

| Mark | Meaning |
|---|---|
| [M] | Measured: read from the paper's own table, or computed by us from official score files |
| [C] | Claimed: the authors' explanation, or a vendor's statement. Nobody checked it for us |
| [I] | Our inference from the above |
| NOT VERIFIED | We tried and could not confirm it |

SDR / cSDR means the BSS Eval median of one-second chunks, then median over songs. uSDR is one SNR per song. Global SDR is the MDX/SDX challenge score on a hidden Sony set. SI-SDR ignores level. MUSDB18 is the standard 150-song test bed, with 50 songs in the test split. We don't train on it, because its licence is educational only, but nearly all published numbers are on it.

## 1. The short version

1. A song is a sum of signals. Once mixed there is no unique answer, so separation means guessing what each instrument would have sounded like. Every working method brings in outside knowledge of what instruments sound like. Neural networks get that knowledge from examples, which is why data decides so much.
2. Methods without learning topped out around 2 dB on vocals on full commercial songs in 2018 [M], barely above doing nothing. Trained networks have held the lead since about 2015.
3. Today's best published single models reach about 10 dB mean on MUSDB18 from 100 real multitrack songs, and about 12 dB with hundreds more [M]. Those figures rest on real multitrack songs with clean stems.
4. Four things gave most of the measured gain: more real stems; keeping phase and high frequencies; modelling across time and frequency; and giving low frequencies more resolution than high ones.
5. Leak is not one problem. Parts of it are physics, parts are how stems are labelled, parts are mastering, and parts are copied from dirty training stems. The literature measures most of it only in aggregate. We found no per-pair, per-genre, sidechain, 808 or layered-synth measurement, so our own bench has to produce those.
6. Listeners and SDR agree only weakly. Kendall tau between SDR and listener ratings was 0.32 on vocals, 0.17 on drums and 0.09 on bass [M]. A high score can sound bad, which matches the owner's experience with our critic.
7. No vendor we read publishes its training data, its architecture or a leak figure.

## 2. Signal theory

### 2.1 The STFT and what it costs

The short-time Fourier transform cuts audio into overlapping windows and takes a spectrum of each. Long windows resolve pitch and blur time. Short windows do the reverse. At 44.1 kHz [arithmetic]:

| Window | Duration | Bin spacing | Hann main lobe |
|---|---|---|---|
| 256 | 5.8 ms | 172 Hz | 689 Hz |
| 1024 | 23 ms | 43 Hz | 172 Hz |
| 2048 | 46 ms | 21.5 Hz | 86 Hz |
| 4096 | 93 ms | 10.8 Hz | 43 Hz |
| 8192 | 186 ms | 5.4 Hz | 22 Hz |

A semitone at low E (41.2 Hz) is 2.45 Hz wide, narrower than the bins of any of these. Bass notes can't be resolved by a plain mask at any practical window [arithmetic].

- A Hann window with 75% overlap reconstructs perfectly if nothing is changed. Masks change things, and a masked STFT is generally not the STFT of any real signal, which is called inconsistency ([Wisdom 2019](https://arxiv.org/abs/1811.08521)) [M].
- On DSD100 excerpts, Hann, Hamming and Blackman windows showed no significant difference, overlap above 75% gave nothing, and 4096 gave the best SDR for consistent Wiener filtering ([Magron 2016](https://arxiv.org/abs/1608.01953)) [M]. That is one study of 10 s excerpts.
- One window does not suit every source: drum/piano separation improved with longer windows, drum/voice peaked near 2,000-4,000 samples ([Simpson 2015](https://arxiv.org/abs/1504.07372)) [M, hand-picked excerpts, not broad music].
- We found no published oracle sweep of STFT size on MUSDB18. NOT VERIFIED.
- Attacks: inside a long window, any mask error spreads over the whole window, including before the hit. That is pre-echo. [I]

### 2.2 Phase: why magnitude masks hit a ceiling

A real-valued mask scales a bin and keeps the mix's phase. When two sources share a bin, the mix phase is wrong for both. The best real-valued filter is capped accordingly ([Erdogan 2015](https://www.merl.com/publications/docs/TR2015-031.pdf)).

Oracle ceilings on MUSDB18, computed by us from the [official SiSEC 2018 score files](https://github.com/sigsep/sigsep-mus-2018) (BSS Eval v4; these match Demucs Table 1) [M]:

| Oracle | Vocals | Drums | Bass | Other |
|---|---|---|---|---|
| Ideal ratio mask (IRM2, nfft 2048 assumed) SDR | 9.43 | 8.45 | 7.12 | 7.85 |
| Multichannel Wiener SDR | 9.13 | 8.09 | 6.75 | 7.56 |
| Ideal binary mask SDR | 7.74 | 7.26 | 5.40 | 6.01 |
| IRM2 SIR (leak) | 20.78 | 15.61 | 12.88 | 12.84 |
| IBM2 SIR (leak) | 26.53 | 20.62 | 18.47 | 18.42 |
| IRM2 SAR (artefacts) | 9.51 | 8.40 | 7.40 | 7.93 |
| IBM2 SAR (artefacts) | 7.17 | 6.47 | 4.37 | 5.44 |

So harder masks leak less and add more artefacts [M]. This trade appears in every later section.

With complex masks the oracle jumps ([Kong 2021](https://arxiv.org/abs/2109.05418)) [M, this table's own SDR scale, compare only inside it]:

| Source | IRM ≤1 | complex ≤1 | complex ≤2 | complex ≤5 | complex unbounded |
|---|---|---|---|---|---|
| Vocals | 10.04 | 19.84 | 31.02 | 41.04 | 54.50 |
| Drums | 8.03 | 19.10 | 30.38 | 39.91 | 56.08 |
| Bass | 6.05 | 17.99 | 27.88 | 37.86 | 54.12 |
| Other | 7.28 | 18.97 | 28.91 | 39.08 | 56.00 |

22% of MUSDB18 bins need a complex mask above 1, because the sources cancel each other there [M]. These are bounds and don't show that phase can be estimated from a mix. Current models do exceed the IRM on drums and bass: HT Demucs 10.94 drums and 11.64 bass against IRM 8.98 and 8.43 on MoisesDB ([MoisesDB](https://arxiv.org/abs/2307.15913)) [M].

### 2.3 Masking, direct estimation, waveform output

- **Mask:** the network outputs a multiplier for each bin. A silent bin in the mix stays silent. Errors scale with the mix.
- **Direct spectrogram:** the network outputs the source's bins. It has more freedom and can generate energy that isn't in the mix.
- **Waveform:** the network outputs samples. At SiSEC 2018 the best waveform model averaged 3.2 SDR and the best mask model 5.3. Later Demucs reached 6.3 ([Demucs v2](https://arxiv.org/abs/1911.13254)) [M]. Bass and drums were better in the time domain, vocals and other in the spectrogram domain [M].
- Listeners heard Conv-TasNet as having strong artefacts, hollow attacks and missing notes despite good SDR, and Demucs as natural but bleeding [M, 38 raters].
- Hybrid Demucs lets the model use both ([paper](https://arxiv.org/abs/2111.03600)). Its reasoning is that spectrogram errors hollow attacks and waveform errors make vocals noisy [C]. Newer complex-spectrogram models (BSRNN, BS-RoFormer, SCNet) closed the drum and bass gap without a waveform branch: SCNet drums 10.51, bass 8.82 [M].

### 2.4 Overlap-add and the sum

Inference cuts a song into overlapping chunks, processes each and crossfades. BSRNN vocals rose from 9.75 to 10.04 uSDR as hop fell from 3 s to 0.5 s [M]. BS-RoFormer trim-and-join against overlap-average was 10.68 vs 10.66, effectively equal [M]. Our own stemlab measured overlap 1.33 costing 0.4 dB on vocals against overlap 2 (BUILD-REPORT) [M, one song set].

**Sum constraint.** Estimates can be forced to sum to the mix by sharing the residual among sources; real masks that sum to one do this already, and complex masks don't ([Wisdom 2019](https://arxiv.org/abs/1811.08521)) [M, speech]. A sum-preserving separator cannot delete a leak: energy taken from one stem lands in another [I].

### 2.5 Metrics and what they miss

- bss_eval forgives anything a 512-tap filter can explain. SDR stayed at 10-15 dB while frequency bins were deleted ([Le Roux 2019](https://arxiv.org/abs/1811.02508)) [M]. Spleeter at 11 kHz and at 16 kHz bandwidth scored 5.72 and 5.77 ([MDX21](https://arxiv.org/abs/2108.13559)) [M], so SDR barely sees the top of the spectrum.
- SIR converts to leak power as 10^(-SIR/10). 20 dB is 1% power, 15 dB is 3.2%, 10 dB is 10% [arithmetic]. A median over seconds says nothing about the loudest moments.
- Listener agreement, 50 MUSDB tracks, 5,889 stem ratings ([Jaffe & Burgoyne 2025](https://arxiv.org/abs/2507.06917)) [M]:

| Kendall tau | SDR | SIR | SAR | SI-SAR |
|---|---|---|---|---|
| Vocals | 0.316 | 0.236 | 0.258 | 0.246 |
| Drums | 0.165 | 0.067 | 0.124 | 0.240 |
| Bass | 0.086 | 0.093 | 0.181 | 0.116 |
| Other | 0.273 | 0.213 | 0.199 | 0.271 |

- The SDX23 panel of 7 ranked the top three in reverse SDR order, with draw probabilities near 0.98, so that is within noise ([SDX23](https://arxiv.org/abs/2308.06979)) [M]. A 0.1 dB SDR difference reversed the listening order in [Gusó 2022](https://arxiv.org/abs/2202.07968) [C].
- Our `stemcheck` reads leak and listed artefacts and doesn't read overall fidelity: HTDemucs and BS-Roformer SW both pass the bench with 7 dB of SDR between them (`tools/qa/stembench/README.md`) [M]. So the judge and known-stem SDR measure different things, and both are needed.

## 3. History: what methods without learning achieved

### 3.1 The methods

| Method | Idea | What it reached | Where it broke |
|---|---|---|---|
| Centre cancel (L minus R) | Leads are usually centred | No SDR found. NOT VERIFIED | Removes everything centred, leaves stereo reverb [arithmetic] |
| HPSS ([FitzGerald 2010](https://www.audiolabs-erlangen.com/resources/aps-w23/papers/2010_FitzGerald_HarmonicPercussiveSep_DAFx.pdf); [Driedger 2014](https://archives.ismir.net/ismir2014/paper/000127.pdf)) | Harmonics are horizontal lines, hits are vertical lines; median-filter each way | Judged by informal listening in the original. One synthetic mix in Driedger: castanets 8-9 dB [M] | Noise-like sounds fit neither class. Plucks look percussive [I]. Not designed for vocals |
| NMF, NMFD ([Smaragdis 2003](http://paris.cs.illinois.edu/pubs/smaragdis-waspaa03.pdf)) | Spectrogram as templates times activations | On drums-only StemGMD, NMFD 10.97 nSDR against learned 17.7 ([LarsNet](https://arxiv.org/abs/2312.09663)) [M] | Needs templates or a score; merges simultaneous notes |
| REPET, REPET-SIM ([2013](https://users.cs.northwestern.edu/~zra446/doc/Rafii-Pardo%20-%20REpeating%20Pattern%20Extraction%20Technique%20%28REPET%29%20A%20Simple%20Method%20for%20Music-Voice%20Separation%20-%20TALSP%202013.pdf)) | Backing repeats, voice doesn't | MUSDB18 vocals 0.21 and 2.30 [M] | Music that doesn't repeat. Very fast (0.016 s per second) [M] |
| RPCA ([Huang 2012](http://paris.cs.illinois.edu/pubs/huang-icassp2012.pdf)) | Backing is low-rank, voice sparse | MIR-1K GNSDR 3.15, MUSDB18 vocals 0.05 [M] | Absorbs repeated vocals on full songs [C] |
| Source-filter (Durrieu) | Voice as pitch plus vocal tract | State of the art in early SiSEC [C]. Numbers NOT VERIFIED | Silences, breathy or saturated voices [C] |
| KAM | Generalised REPET with kernels | Temporal context added about 0.5 dB on DSD100 ([Yela 2017](https://arxiv.org/abs/1702.02130)) [M] | Needs hand-chosen kernels [I] |
| Multichannel Wiener ([norbert docs](https://sigsep.github.io/norbert/)) | Filter from estimated spectra | A post-filter, not a separator. Spleeter vocals 6.55 to 6.86 with it [M] | Needs magnitudes from elsewhere |

### 3.2 The same test, side by side

SiSEC 2018, MUSDB18, 50 test songs, computed by us from official scores [M]. Non-learned entries were reimplementations from the nussl library, not their authors' tuned systems, and only submitted vocals and accompaniment.

| Method | Type | Vocals SDR | Vocals SIR | Vocals SAR | Accompaniment SDR |
|---|---|---|---|---|---|
| IRM2 | Oracle | 9.43 | 20.78 | 9.51 | 15.64 |
| TAK2 | DNN + extra data | 7.16 | 16.48 | 7.48 | 13.74 |
| TAU1 | DNN + extra data | 7.15 | 16.91 | 7.45 | 13.47 |
| UHL2 | DNN | 5.93 | 11.69 | 6.28 | 12.23 |
| REPET-SIM | Non-learned | 2.30 | 1.15 | 4.86 | 7.37 |
| Melody-driven (MELO) | Non-learned | 1.97 | 2.96 | 2.91 | 7.20 |
| Mixture as the answer | Anchor | 1.12 | -5.21 | 29.97 | 6.32 |
| 2DFT | Non-learned | 0.56 | 2.18 | 2.64 | 5.84 |
| REPET | Non-learned | 0.21 | -0.74 | 6.66 | 5.57 |
| RPCA | Non-learned | 0.05 | 2.49 | 2.97 | 5.43 |
| HPSS | Non-learned | -0.34 | -4.19 | 2.32 | 4.37 |

On vocals the best non-learned entry beats doing nothing by 1.18 dB and loses to the best DNN by 4.86 dB and to the oracle by 7.13 dB. Its SIR of 1.15 dB means the "vocal" is almost as much backing as voice [arithmetic].

### 3.3 When networks took over

- SiSEC 2015: a feed-forward network had the best four-source SDR ([Mitsufuji 2021](https://arxiv.org/abs/2108.13559), secondary). Margin NOT VERIFIED.
- SiSEC 2016, DSD100 vocals: UHL3 5.3 against the NMF entry OZE 1.3 ([Wierstorf 2017](https://hagenw.github.io/pubs/wierstorf_et_al-2017-evaluation_of_source_separation_for_remixing.pdf)) [M]. OZE is itself trained, so this is not best non-learned.
- MIR-1K voice GNSDR: RPCA 3.15, RNMF 4.97, DRNN 7.45 ([Huang 2014](http://paris.cs.illinois.edu/pubs/huang-ismir2014.pdf)) [M, authors' own comparison, short clips].
- SiSEC 2018 organisers: data-driven methods beat model-based by a large margin on most targets; on accompaniment, DNNs with extra data were not significantly different from oracles ([Stöter 2018](https://arxiv.org/abs/1804.06267)) [M].

### 3.4 What this means for us

Methods without learning cannot reach our target by themselves. They stay useful as fast, explainable checks and as cleanup inside the sum constraint. On full tracks their ceiling is about 2 dB vocal SDR [I, from section 3.2, on untuned reimplementations]. We did not find any modern tuned non-learned system that beats that. Our own stemlab found an HPSS-style post-filter gave no gain on BS-Roformer drums [M, BUILD-REPORT].

## 4. How each generation of network works and why it improved

All MUSDB18 or MUSDB18-HQ test, 4 stems, mean cSDR, trained on MUSDB only unless marked. Vocals / drums / bass / other.

| Model | Input to output | Budget stated | Loss | Mean | V / D / B / O | Source |
|---|---|---|---|---|---|---|
| Wave-U-Net 2018 | 22 kHz wave to wave | Early stop | MSE | 3.23 | 3.25 / 4.22 / 3.21 / 2.25 | [paper](https://arxiv.org/abs/1806.03185) via Demucs table |
| Open-Unmix 2019 | Magnitude to mask, BiLSTM | RTX 2080, 80 s/epoch | NOT VERIFIED | 5.33 | 6.32 / 5.73 / 5.23 / 4.02 | [JOSS](https://joss.theoj.org/papers/10.21105/joss.01667) |
| Demucs v2 2019 | Wave to wave | 360 epochs, batch 64 | L1 | 6.28 | 6.84 / 6.86 / 7.01 / 4.42 | [paper](https://arxiv.org/abs/1911.13254) |
| Spleeter 2020 | Magnitude U-Net, soft mask | 1 week on 1 GPU, private 24k tracks | L1 | 5.91 (private data) | 6.86 / 6.71 / 5.51 / 4.55 | [JOSS](https://joss.theoj.org/papers/10.21105/joss.02154) |
| D3Net 2020 | Magnitude, multidilated conv | 50 epochs | MSE | 6.01 | 7.24 / 7.01 / 5.25 / 4.53 | [paper](https://arxiv.org/abs/2010.01733) |
| ResUNetDecouple 2021 | Mag mask + phase + residual | batch 16 | NOT VERIFIED | 6.73 | 8.98 / 6.62 / 6.04 / 5.29 | [paper](https://arxiv.org/abs/2109.05418) |
| KUIELab-MDX-Net 2021 | Per-stem U-Net + Demucs blend | NOT VERIFIED | L1 wave | 7.47 | 8.97 / 7.20 / 7.83 / 5.90 | [paper](https://arxiv.org/abs/2111.12203) |
| Hybrid Demucs 2021 | Wave + spectral branches | NOT VERIFIED | L1 | 7.68 (bag) | 8.13 / 8.24 / 8.76 / 5.59 | [paper](https://arxiv.org/abs/2111.03600) |
| HT Demucs 2022 | + cross-domain transformer | 960k batches, 8 V100 | L1 wave | 7.52 | 7.93 / 7.94 / 8.48 / 5.72 | [paper](https://arxiv.org/abs/2211.08553) |
| BSRNN 2022 | Band-split, band + time RNN | up to 1M its, 8 GPU | L1 re, im, wave | 8.24 | 10.01 / 9.01 / 7.22 / 6.70 | [paper](https://arxiv.org/abs/2209.15174) |
| TFC-TDF v3 2023 | Complex U-Net | 144 GPU-h | L2 wave | 8.34 | 9.59 / 8.44 / 8.45 / 6.86 | [paper](https://arxiv.org/abs/2306.09382) |
| SCNet 2024 (10M) | Complex, sparse bands, dual-path | 130 epochs, 8 V100 | RMSE complex | 9.00 | 9.89 / 10.51 / 8.82 / 6.76 | [paper](https://arxiv.org/abs/2401.13276) |
| SCNet-large (41M) | same | same | same | 9.69 | 10.86 / 10.98 / 9.49 / 7.44 | same |
| Mel-RoFormer 2023 (L=6) | Mel bands, transformer | 7,680 GPU-h | MAE wave + multi-res | 9.64 | 11.21 / 9.91 / 9.64 / 7.81 | [paper](https://arxiv.org/abs/2310.01809) |
| BS-RoFormer 2023 (72M, L=6) | Bands, RoPE transformer, complex mask | 2,688 GPU-h per stem | MAE wave + multi-res | 9.80 | 10.66 / 9.49 / 11.31 / 7.73 | [paper](https://arxiv.org/abs/2309.02612) |
| SFC-CA 2026 (16M) | Learned compression, transformers | about 63 GPU-h [derived] | NOT VERIFIED | 9.95 | 9.94 / 11.25 / 10.85 / 7.77 | [paper](https://arxiv.org/abs/2602.08671) |
| Moises-Light 2025 (5M x 4) | Light band-split + RoPE | at most 240 GPU-h | L1 + multi-res | 9.96 | 10.92 / 10.93 / 10.04 / 7.95 | [paper](https://arxiv.org/abs/2510.06785) |
| BS-RoFormer (93M, L=12, 450 extra songs) | as above | 10,752 GPU-h per stem | as above | 11.99 | 12.72 / 12.91 / 13.32 / 9.01 | [paper](https://arxiv.org/abs/2309.02612) |

Those gains are confounded with model size and training length, and nearly every row was competing on the same test songs.

### What each one taught

- **Spectrogram U-Net** ([Jansson 2017](https://archives.ismir.net/ismir2017/paper/000171.pdf)). Image-style skip connections keep fine detail [C]. Trained on about 20,000 song and official-instrumental pairs [M]. Authors report poor results on quiet, uncompressed or effect-heavy vocals [C].
- **Open-Unmix.** A simple BiLSTM on magnitudes. Its vocal quality rating (3.00) beat Demucs (2.55) although its vocal SDR was lower (6.32 vs 6.84) [M]. First hard evidence that vocals are heard differently from how they score.
- **Demucs.** Waveform output fixes hollow attacks on drums and bass; vocals suffer [M]. Ablation: without BiLSTM -0.88, without pitch/tempo -0.48, MSE instead of L1 -0.29 [M, row alignment inferred and checked against prose].
- **Hybrid Demucs.** Vocals rose 6.84 to 8.13, and bleed rating 2.37 to 3.04 [M]. LSTM -0.39, local attention -0.54, EMA -0.20 when removed [M].
- **HT Demucs.** A transformer on 100 songs scores worse than the previous hybrid (7.52 vs 7.64); with 800 extra curated songs it gains 1.28 [M]. Context: 3.4 s 8.17, 7.8 s 8.70, the only chunk-length measurement in the field [M].
- **Band-split RNN.** Instead of one kernel across all bins, each band gets its own mapping. Adding finer bands below 1 kHz gave vocals +1.45 dB uSDR [M], the largest single design gain in that paper. Mind the conflict: the SDX organisers' BSRNN baseline on MUSDB alone reached only 6.14 global on another test set [M].
- **BS-RoFormer.** Band-split plus transformers with rotary position encoding. Absolute positions gave 5.78 against 9.80 [M], a failure mode, not a typical gain. Very expensive. Also patented: [US12542148B2](https://patents.google.com/patent/US12542148B2/en), granted 3 February 2026, Lemon Inc. (ByteDance). Claim 1 as we read it: band split with per-band MLP, alternating time and frequency transformers, complex mask and inverse STFT. Not legal advice.
- **Mel-RoFormer.** Mel-scale overlapping bands gain on vocals and drums and lose 1.67 dB on bass against BS-RoFormer [M, derived]. Low-frequency resolution trades off [I].
- **SCNet.** The one most relevant to us:
  - *Sparse compression:* three bands (low, mid, high) downsampled by 1x, 4x, 16x in each of three layers. All stems at 75% compression: sparse 8.52, uniform 6.20, drums 10.11 vs 7.34, bass 8.57 vs 5.48 [M]. This is the largest non-failure design gain we found.
  - *Low-band share* at 70% compression: 10% 8.44, 12.5% 8.58, 15% 8.95, 17.5% 9.00 [M]. Sensitive below 15%.
  - *Compression level:* 80% 7.66 (RTF 0.255); 75% 8.52 (RTF 0.458); 70% 9.00 (RTF 0.669); HT Demucs RTF 1.38 [M]. RTF is on one thread of a Xeon.
  - *Dual-path:* BiLSTM layers alternating across frequency and time, with an FFT along time between them because stacking the same model gave diminishing returns [C]. No ablation for that part.
  - *Generalisation:* MUSDB-only model on MoisesDB: 10.33 mean, above HT Demucs with 800 songs at 9.91 [M, different test set from MUSDB].
  - *Data appetite:* 235 extra songs add only 0.25 dB [M]. It reaches 9 dB on 100 songs, which HT Demucs can't.
  - *Attacks:* SCNet-XL's attack-slope distortion was 0.64 against BS-Roformer's 1.33 at near-equal SDR ([Ding 2026](https://arxiv.org/html/2609.04224)) [M, single-author preprint, no listening test, community XL variant].
  - *Listeners:* top tier with HTDemucs-ft ([Jaffe 2025](https://arxiv.org/abs/2507.06917)) [M].

### Generative and diffusion approaches

| Work | Result | Baseline | Note |
|---|---|---|---|
| [Plaja-Roglans 2022](https://zenodo.org/record/7316754/files/000082.pdf) | Vocals 5.59-5.66 SDR, SIR 11.60 | Demucs v2 6.84 | 36 listeners: similar to Demucs [C, figure] |
| [MSDM 2023](https://arxiv.org/abs/2302.02257) | On Slakh 16.48 SI-SDRI vs Demucs 16.11. MUSDB vocals 3.64 [via later papers] | | 405M params |
| [MSG 2022](https://arxiv.org/abs/2208.12387) | GAN post-processor preferred in 11 of 15 combos. Bass strong, vocals slightly worse | | [Karchkhadze](https://arxiv.org/abs/2412.06965) found Demucs + MSG bass SDR 7.01 to 6.07 |
| [Plaja-Roglans 2023](https://archives.ismir.net/ismir2023/paper/000065.pdf) | Carnatic: SIR 15.84 vs 10.71 baseline, but SAR 4.68 vs 8.16. MOS isolation 3.72 vs 1.97, quality 2.80 vs 3.73 | Spleeter | Strongest human evidence of the leak-artefact trade |
| [Karchkhadze 2024-26](https://arxiv.org/abs/2412.06965) | Diffusion after BS-RoFormer: SIR +0.40, SAR +0.55, SDR +0.50 | BS-RoFormer | One preprint, no listening test |
| [Diff-VS 2026](https://arxiv.org/abs/2604.01120) | Vocals 10.12, 10.88 with 235 songs | SCNet-large 10.86 / 11.11 | 57M, many sampling steps |

**Reading [I].** Generative models trail on SDR, and SDR is known to punish them. The clearest leak gain on a strong baseline is 0.4 dB, far short of what our judge's -28 dB line asks for against typical leak, and sampling multiplies compute. A generative model can also invent content, which is wrong for stems that must sum back to the song. Not for the first build.

## 5. Why stems leak, and the leaks our judge sees

### 5.1 Causes with measurements

| Cause | Evidence | Strength |
|---|---|---|
| Sources share bins | 22% of bins out of phase [M, Kong]. Best SIRs at SiSEC 2018: vocals 16.48, other 8.94 [M] | Strong |
| Dirty training stems teach the leak | Same model: clean 4.43, 34% wrong stems 3.01, universal bleed 3.60 [M, SDX23]. Vocals trained on estimated stems: SIR 8.04 vs 14.82 on true stems, with SAR rising 1.86 [M, [Prétet 2019](https://arxiv.org/abs/1906.02618)] | Strong |
| Bleed is hard to cure | Loss truncation recovers +1.21 on label noise and only +0.42 on bleed ([Kim 2023](https://arxiv.org/abs/2306.09382)) [M] | Strong |
| Stems are labels, not physics | "Other" holds everything else; MDXDB files percussion under Other on two songs [M]. Ableton warns hi-hats may land in Others and chorused synths in Vocals [C] | Fair |
| Mix does not equal the sum | Limiting: SI-SDR of HQ against XL is lowest for drums (19.97 vs vocals 23.69, bass 25.12) [M, [LimitAug](https://arxiv.org/abs/2208.14355)]. Demucs v3-B drums lost 2.51 dB on limited music; input normalisation cut that to 0.41 [M]. Research sets often skip mastering: MoisesDB -16 LUFS against commercial -8 [M] | Strong for limiting |
| Tight beat and key | Models trained on random stem mixes beat original mixes by 2.1 dB ([Jeon 2024](https://arxiv.org/abs/2402.18407)) [M]. Off-beat and off-key test mixes score higher [M]. So real locked music is the hard case | Fair |
| Selectivity trade | iZotope and Acon document a sensitivity control trading spill for artefacts [C]; Plaja 2023 measures it (about 1 dB SIR per 1 dB SAR per step) [M] | Strong |
| Target loudness | Separation correlates with target level, Spearman 0.78-0.81 ([Banquet](https://arxiv.org/html/2406.18747v2)) [M] | Fair |

**Low leak is not automatically good.** BS-Roformer has the best drum SIR (18.9 dB) and about twice the attack distortion of SCNet-XL ([Ding 2026](https://arxiv.org/html/2609.04224)) [M, preprint]. Listeners track artefact measures better than interference on drums (SI-SAR 0.240 vs SIR 0.067) [M].

### 5.2 Our judge's findings, mapped to causes

Our "melody" is mix minus drums minus vocals, so it contains bass, and melody-in-drums includes the kick and bass path.

| `stemcheck` finding (warn, fail) | Literature's cause | Evidence |
|---|---|---|
| Melody in drums (-38, -28 dB) | Bass bleed in training drums; plucked attacks read as percussion; beat and key lock; tuned drums | Indirect. No paper measures melody-to-drums |
| Vocals in drums (-38, -28; ridge 5, 8) | Shared bins; bled targets. Consonants resembling hats: NOT VERIFIED | Indirect |
| Drums in melody (-30, -20; hit -15, -8) | "Other" is a residual; hats and cymbals are the hardest drum parts (LarsNet hi-hat 6.43, cymbals 4.09 nSDR vs kick 27.19) [M] | Fair |
| Pre-echo (6, 12 dB) | Spectrogram models damage attacks; long windows spread mask errors [I] | Good for attacks, not quantified as pre-echo |
| Chopped hits (5%, 20%) | Too-selective mask; hollow attacks | Weak. Nobody names it |
| Gating (5, 20 per min) | Winner-take-all decisions; near-silent outputs | Weak, mostly inference |
| Musical noise (8, 9.5 dB) | Single-bin estimation errors; selectivity exponent ([Dittmar 2016](https://www.audiolabs-erlangen.com/content/05_fau/professor/00_mueller/03_publications/2016_DittmarDMP_Wiener_EUSIPCO_ePrint.pdf)) | Established, older work |
| Vocal floor (-40, -30) | Bleed in vocal targets; processed synths in Vocals; reverb in shared bins | Fair. A reverb tail can be legitimate |
| Sustained partials in drums (-40, -30) | Harmonics in horizontal lines; tuned percussion is a real class | Fair. Same reading for leak or tuned drums |

The judge's -28 dB line and the literature's SIR are different measurements: SIR counts all interferers, while `coherent_leak` reads one pair, in-phase, in the mid channel. MVSEP reads -38 to -40 there, against a published best drum SIR of 18.9 dB. They can't be converted into each other [I].

### 5.3 Hard material

- **EDM and layered synths.** MDX21 reports its K-pop and Electro songs were considerably worse and assumes electronic sounds are why [C, two songs, values only in a figure]. A student-level preprint gives direction only: bass harder in electronic, rap and reggae because of kick overlap ([2410.20773](https://arxiv.org/abs/2410.20773)) [C]. Measurements of sidechain, 808 against bass, layered synths, vocoders and vocal chops: **none found**. What we have on this is inference: a side-chained synth is gated in time like a percussive event; an 808 is a pitched drum that overlaps bass; a synth with a noise transient resembles a drum [I].
- **Non-Western music.** Demucs v2 vocals fall from 6.84 on MUSDB to 6.12 on Carnatic, though those references contain bleed ([Plaja 2022](https://zenodo.org/record/7316754/files/000082.pdf)) [M]. Instruments tuned to one tonic make removing interference damage the voice [C]. **Arabic music is out of this build by owner decision.** No paper we found evaluates maqam, oud or darbuka separation, so its behaviour is unknown.
- **Rock with distortion.** Direction only, same preprint [C]. Our own bench can't speak to it.

## 6. Losses

There is one controlled loss comparison: [Gusó 2022](https://arxiv.org/abs/2202.07968), one magnitude BiLSTM on MUSDB18 [M].

| Loss | Domain | Mean SDR | Listening MOS (0-100) |
|---|---|---|---|
| SI-SDR on spectrogram | spec | 5.61 | 56.99 |
| L2 | spec | 5.53 | 59.09 |
| Log L1 | spec | 5.53 | 58.96 |
| SI-SDR | time | 5.35 | |
| Log L1 | time | 5.34 | 55.01 |
| L1 | spec | 4.92 | |
| L1 | time | 3.99 | |
| L2 | time | 3.70 | |
| L1, L2 on mask | mask | 3.66, 3.56 | |

- That model outputs magnitudes, so time-domain losses have a phase handicap. The rule may not transfer [I].
- On Demucs, waveform L1 beat MSE by 0.29 [M]. Wave-U-Net showed no difference between waveform MSE and spectral L1 [M].
- Current best models all use L1 or RMSE on complex bins, usually with a waveform term: BS-RoFormer and Moises-Light use L1 waveform plus multi-resolution complex L1 [M, stated]. SCNet uses RMSE on complex bins, with a one-line reason and no comparison [C].
- **No published experiment measures SIR and SAR by loss on a modern model.** This is a gap in the field.
- Calculation we rely on [I]: L1's gradient doesn't shrink as an error shrinks, while L2's does (2e). So a leak in the quiet gaps between drum hits keeps getting pushed down at full strength under L1, while L2 nearly stops pushing once the error is small. For a judge that fails leaks at -28 dB, that favours L1.

## 7. Data

### 7.1 How much, and of what kind

| Model | Extra songs | Gain | Note |
|---|---|---|---|
| MMDenseLSTM | +800 | +0.45 | |
| D3Net | +1,500 | +0.67 | |
| Demucs v2 | +150 | +0.51 | |
| HT Demucs | +800 curated | +1.28 | Transformer, data-hungry; curation by a pretrained model |
| BSRNN | +1,750 unlabelled | +0.73 | Pseudo-labels |
| SCNet / SCNet-large | +235 | +0.25 / +0.23 | Needs little extra |
| Moises-Light | +235 | +0.35 | |
| BS-RoFormer | +450 | +2.19 | Also L=6 to L=12 |
| BS-RoFormer vocals | + MoisesDB + in-house | +1.33 | Also steps x2.5, batch x2 |
| Spleeter-style U-Net (Prétet) | 100 to 24,000 | +1.39 | Vocals, 30 s per song |

No study measures a true learning curve by song count on a modern model [gap]. Song diversity beats hours: 90 h from 86 songs matched about 3,000 h from a reduced pool ([Jeon 2024](https://arxiv.org/abs/2402.18407)) [M]. Internal Sony work: a large unclean set did not converge until cleaned, then beat the small clean one ([SDX23](https://arxiv.org/abs/2308.06979)) [M, qualitative]. 28,810 tracks with estimated stems did no better than 100 true multitracks (Prétet) [M]. That is direct evidence against pseudo-labels on top of the owner's rule.

### 7.2 Synthetic data: the question that decides our result

- Slakh-only against MUSDB-only on real test songs, SI-SDR, old 16 kHz BLSTM: bass -2.4 vs -0.5, drums 0.7 vs 2.2. MUSDB plus Slakh: bass 1.3, drums 3.6 ([1909.08494](https://arxiv.org/abs/1909.08494)) [M]. The authors say Slakh alone generalises poorly [C]. This is the one published measurement of synthetic-only training tested on real music: 1.5-1.9 dB below real, on a small old model.
- LarsNet on StemGMD: 17.7 nSDR on synthetic kits, no real-recording test [M].
- Choirs: synthetic pretraining with real fine-tuning gained most when real data was scarce: Cantoría 1.42 to 3.73 at 10% real ([2209.02871](https://arxiv.org/abs/2209.02871)) [M].
- Speech as vocal data: adding 460 h gained 0.1 dB, on duet separation ([MedleyVox](https://arxiv.org/abs/2211.07302)) [M]. Not worth it.
- **Nobody has published a modern separator trained only on clean synthetic or dry solo data and tested on commercial songs.** So our training recipe has no precedent to read a result from.

### 7.3 Augmentation

| Augmentation | Effect | Note |
|---|---|---|
| Random remix | TFC-TDF v3 +2 dB [Jeon], HT Demucs +0.70, BLSTM +0.2, 2019 U-Net -0.57 [M] | Scales with capacity [I] |
| Pitch/tempo | Demucs v2 +0.48, HT Demucs +0.05 with 800 songs, Conv-TasNet not helpful [M] | Matters when data is small |
| Limiter | Median 5.27 to 5.74 on XL, 5.41 to 5.90 on L, 5.64 to 5.79 on HQ [M, [LimitAug](https://arxiv.org/abs/2208.14355)] | Commercial masters are XL-like (-8 LUFS) |
| Channel swap | +0.05 [M, Prétet] | Free |
| Gain | BSRNN uses ±10 dB; Prétet -0.27 on U-Net [M] | Needed so level doesn't identify a stem [I] |
| Frequency filter | -0.42, -0.33 on 2019 U-Net [M] | Older model; remix had the same sign there and flipped later [I] |
| Beat-and-key aligned remix | Hybrid Demucs used it for fine-tune; from scratch did worse [C] | Gain not isolated |

## 8. State of the art by genre, and what's unsolved

**No peer-reviewed per-genre table for modern models exists in anything we read.** Song-to-song spread (standard deviation 2.3-3.4 dB on HT Demucs over MoisesDB [M]) exceeds the gaps between top models. MoisesDB's per-track files could produce a genre table, but that dataset is non-commercial, so we can't use it.

Unsolved, as the sources state it:

- Perceived quality: human references rate 4.1-4.6 of 5, models 2.8-3.2 in the studies that report it [M]. Gusó calls separations upper fair [C].
- "Other" is the weakest stem everywhere: best 9.01 against 12.7-13.3 [M]. In 6-stem models guitar is 3.07 and piano 1.60 [M].
- Universal bleed in training data: organisers say robust training was only partly met [C].
- No agreed metric, across stems or for generative models [C].
- Cost of the paper-grade RoFormers: 2,688 to 35,700 GPU-hours [M, derived].
- Non-Western and heterophonic music.

## 9. What production software actually uses

From each vendor's own documents where we could open them. Pages refused to many automated readers, so some are marked as excerpts.

| Product | What the vendor states | Where it runs | Source |
|---|---|---|---|
| iZotope RX Music Rebalance | Own neural networks per source, outputting masks that adaptively filter the audio; trained on custom mixes with soloed stems. Sensitivity trades selectivity for artefacts. No dataset named. No statement of a pre-neural method found | Unstated | [iZotope 2018](https://www.izotope.com/en/learn/exploring-the-technology-that-makes-rx-7-music-rebalance-possible.html) |
| Serato Stems | Four stems in real time; pre-analysis file option. **Method disputed:** Engadget reports Serato saying it didn't use AI; a press summary says machine learning. Neither is a Serato document we could open. NOT VERIFIED | Implied local | [Serato](https://serato.com/dj/pro/stems), [Engadget](https://www.engadget.com/serato-dj-stems-audio-isolation-and-effects-200025497.html) |
| rekordbox | Track Separation, then STEMS with 3 or 4 modes. Needs 16 GB RAM. No model named | Implied local | [FAQ](https://rekordbox.com/en/support/faq/stems-7/) |
| VirtualDJ | "Stems 2.0 engine", AI; own benchmarks about 30x real time on an RTX laptop, 20x on M1. Falls back to its 2021 algorithm on weak machines. Provenance NOT VERIFIED | Local, GPU | [VirtualDJ](https://www.virtualdj.com/stems/), [manual](https://virtualdj.com/manuals/virtualdj/interface/stems2.html) |
| djay Neural Mix | Neural Engine with quality tiers; AudioShake states it is the supplier | Implied local | [Algoriddim](https://help.algoriddim.com/hc/en-us/articles/11640778952220), [AudioShake](https://audioshake.ai/post/algoriddim-djaypro-neural-mix) |
| Traktor Pro 4 | AI and iZotope RX technology. Demucs not mentioned by NI in what we read | Unstated | [press release](https://www.studio.se/nyheter/pressmeddelande/native-instruments-announces-traktor-pro-4-dj-software-r979/) |
| Logic Pro | AI on Apple silicon, on device. No model | Local | [Apple](https://www.apple.com/newsroom/2024/05/logic-pro-takes-music-making-to-the-next-level-with-new-ai-features/) |
| Ableton Live 12.3 | Algorithms from Music AI (Moises); local; High Quality does dedicated passes and derives Others from the remainder | Local | [manual](https://www.ableton.com/en/live-manual/12/stem-separation) |
| SpectraLayers | AI unmix. Its developer acknowledged community models are used, not as-is, in a dispute | Implied local | [forum](https://forums.steinberg.net/t/does-spectralayers-incorporate-ai-stem-separation-models-without-permission/1007654) |
| FL Studio | Staff declined to say whether it is Demucs | Unconfirmed | [forum](https://forum.image-line.com/viewtopic.php?p=1892056) |

Takeaways [I]:

- All DJ products we read run locally, which is the same situation we're in.
- Separation in these products is learned wherever a method is stated. Only Serato's claim is disputed.
- **No vendor states training data, per-stem leak or genre behaviour.** So we can't copy a known level of quality. Their stated route is either paying a supplier (AudioShake, Music AI, iZotope) or an unnamed in-house engine.
- "Demucs" appears in no vendor's own document that we read, only in forum remarks.

## 10. What we couldn't verify

- SiSEC 2011, 2013, 2015 per-method tables; HAL and core.ac.uk refused automated access and we did not work around that.
- Griffin-Lim 1984, Virtanen 2007, Duong 2010, Nugraha 2016, Vincent 2006: primaries unread; definitions come through citing papers.
- Music-domain W-disjoint-orthogonality numbers. Speech has them.
- The serato method, the iZotope manual and the current Logic licence text.
- Patents: only records surfaced by web search. No SCNet patent turned up, which is weak evidence of absence. Not legal advice. A patent attorney should look before this is relied on commercially.
- Several papers were read through extracted PDF text, where tables can scramble. Rows where alignment was inferred are marked in our notes; re-read the paper before quoting one of those numbers externally.

## 11. What this teaches for our design

Each choice below is fixed by a finding. None was picked by trying alternatives, and we won't run alternatives to choose. If the first training run fails a gate, the plan requires diagnosing from measurements.

| # | Choice | Value | Why, traced to a finding |
|---|---|---|---|
| 1 | Separate by learning | Trained network | Section 3: non-learned ceiling about 2 dB on vocals |
| 2 | Family | Dual-path sparse-band network, no transformers | Section 4: reaches 9-9.7 dB from just 100 real songs, where transformer models fall behind on small data (HT Demucs 7.52). Small data is exactly our position. Best attack figures in the one study that measures them. Transformers plus band split plus complex mask read on the granted patent |
| 3 | Own code | Written here from the papers. No lucidrains, ZFTurbo, SCNet or other model code, no third-party weights | Owner's rule |
| 4 | Size | About 40M parameters, the large variant | Section 4: 10M to 41M gave +0.69 dB on real data. Judge results (OWN-STEMS-PLAN) put the score near 8 only at BS-Roformer's quality level, so we take the larger variant. Compute cost is small against the data gap |
| 5 | Domain | Complex STFT in, complex masks out | Section 2.2: largest oracle gain in the field. Masks can't generate energy in silent bins, which protects the judge's vocal floor and gating |
| 6 | Mask range | Unbounded | Section 2.2: 22% of bins need more than 1, and truncating costs 1.59 dB in Erdogan's speech test |
| 7 | STFT | 4096 window, 1024 hop, Hann | Section 2.1: Magron's best for music; no gain above 75% overlap; SCNet's anchor result uses this size. 10.8 Hz bins for bass |
| 8 | Band split | 17.5% / 39.2% / 43.3% with strides 1, 4, 16, three layers | Section 4: 9.00 at 70% compression, best measured; low-band share matters below 15%. Calculation: about 55 final bins with original 10.8 Hz resolution kept under 345 Hz, agreeing with BSRNN's finer-low-bands gain |
| 9 | Time context | 11 s chunks | SCNet's anchor. Only measurement: longer context helped HT Demucs +0.53 |
| 10 | Stereo | Stereo in and out at 44.1 kHz | Stereo gained +3.16 on accompaniment in Wave-U-Net [M]. The engine needs 44.1 kHz |
| 11 | Sum | Residual shared equally across stems | Section 2.4; engine and judge need an exact sum. Stemlab showed that pushing all error into one stem harms that stem |
| 12 | Heads | One model, four stems (drums, bass, other, vocals); melody is bass + other | SCNet shares parameters across stems. One pass per song is cheapest. The engine reads these four files. Per-stem models can follow if a gate shows a need |
| 13 | Loss | L1 waveform plus L1 complex at 4096, 2048, 1024, 512, 256 | Section 6: the family used by the best models. L1 keeps pushing small leaks. Short windows put attacks into the loss, which is the judge's pre-echo and chopped-hit findings |
| 14 | Input level | Normalise each chunk's RMS | Section 5.1: cut limiter damage from 2.51 to 0.41 dB. Makes the model scale-invariant |
| 15 | Input feature | Power-law 0.5 on magnitude for features only | Music falls about 60 dB from bass to 16 kHz, so a linear input would make cymbals and consonants invisible. 0.5 maps 60 dB to 30 dB [calculation]. Masks still apply to linear bins. No direct evidence on this choice |
| 16 | Data rule | Clean by construction first, real stems whenever lawful | Section 5.1, 7.1: dirty stems cost SIR 6.8 dB. No pseudo-labels, by rule and by Prétet |
| 17 | Mix recipe | Random remix for 90% of steps | Section 7.3: up to +2 dB on modern models |
| 18 | Fine-tune | Beat-locked mixes in half of the examples for the last 10% | Section 5.1: locked music is the hard case. Hybrid Demucs uses aligned remix only as fine-tune |
| 19 | Limiter | Same gain on all stems, drive 0-9 dB | LimitAug; commercial -8 LUFS against -16 for the sets (8 dB difference) |
| 20 | Other augmentation | Speed ±2 semitones, channel swap, polarity, gain ±10 dB, drop a stem | Section 7.3, for scarce real data. Dropping stems gives the unsung and undrummed cases real songs have |
| 21 | Speech data | Not used | Section 7.2: +0.1 dB |
| 22 | Averaged weights | EMA kept for inference | Hybrid Demucs: +0.20 at no compute cost |
| 23 | Overlap at inference | 50% with triangular crossfade | Stemlab's 0.4 dB loss below this. Weights sum to one, so stems still sum |
| 24 | No Wiener post-filter, no HPSS, no generative stage in the first build | | Each trades SAR for SIR or adds cost, with small measured gains. Stemlab's HPSS gave none. They're the diagnosis options if a leak gate fails |
| 25 | Two judges | `stemcheck` and known-stem SDR | Section 2.5: judge can't read fidelity, SDR barely reads leak and attacks |

## Sources of the working notes

The dated research notes behind this document live outside the repository: they hold the full per-paper detail and are not needed to read this. Everything cited above links to its primary source.
