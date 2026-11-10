# How the top separators reach their scores, and our method on top

> **Update 9 November 2026 (DJAI-212).** MUSDB18 is research-only and is no longer used for any stems scoring, calibration or
> evaluation: the owner's rule is "safe 100% legally", and the question of whether MUSDB may still be used for evaluation is
> answered no. Where this page describes measuring or judging on MUSDB clips, those are historical numbers. Evaluation and
> truth mode now use the licence-safe set in [LICENCE-SAFE-SET.md](LICENCE-SAFE-SET.md) (30 CC0/CC BY tracks; no Arabic/world,
> no trap/808, thin on metal).

Written 8 November 2026 for Sonobolt (code name DJAI), ledger DJAI-195. The owner asked us to understand how the top separators reach their numbers, reverse the method, and build our own scoring on top, without a 120-hour training run. The target is no genre below 8 on our judge, with a mean of 8.5 to 9. Arabic is out for now.

This document reads the actual model code and configs, not only the papers. It explains mechanically why each model family scores what it does. It separates what is fixed in trained weights from what we control at inference, and specifies our method as stated rules: "when X, do Y, because Z, source S", each with a predicted effect and how the prediction will be checked. Nothing here processed audio, trained a model or spent money. The parallel measurement run (branch `claude/stem-models-research-20261105`, `tools/stemlab/`) had not published its numbers when this was written; its results block in `docs/STEM-MODELS-RESEARCH.md` was still the empty `<!-- STEMLAB-RESULTS -->` marker. Section 5 says exactly which of its tables checks each prediction. The owner's ear outranks every number here.

**Bottom line.**

- **Data, not design, sets the drum score.** Three things explain the top scores.
  1. The drum leader whose weights circulate, BS-Roformer SW, uses the **same 62-band layout, the same 2048-point STFT and the same loss** as our ep_17. Its backbone is even slightly smaller. So its +2.75 dB drums lead is training data and training length, not design.
  2. Every top model **multiplies a complex mask onto the mixture**, and that is a large part of why they are clean (high bleedless). Direct-output models (SCNet, MDX23C) are fuller but leakier.
  3. The leaderboard tops are **specialisation plus combination**: per-stem models or heads, then routed or averaged per stem. Averaging raises SDR by 0.0 to 0.5 dB over the best single model [C], and in every MVSEP pair we checked (three) it lowered bleedless.
- **Our five strongest no-training levers**, in order:
  1. SW drums.
  2. Vocals-first cascade for drums.
  3. A projection de-bleed filter that removes the part of a stem that is in phase with another stem's estimate.
  4. Per-band combination weights solved in closed form against truth, with a leak penalty.
  5. Guitar-first for metal, with a stereo (multichannel) Wiener filter.
- **What the levers are predicted to do** [I, unchecked]. Each prediction is pinned to a check in §5.4, and the arithmetic is shown there. Two columns, because the de-bleed gain on the judge is partly the judge reading its own projection and counts only once the truth check agrees:

| Genre | Today [U] | Predicted without de-bleed: mid (range) | Predicted with de-bleed, unchecked: mid (range) | Reaches 8? |
|---|---|---|---|---|
| EDM | 6.7 | 7.7 (7.2 to 8.1) | 8.5 (7.8 to 9.0) | Without de-bleed only at the top of the range |
| Metal | 7.0 | 7.5 (7.1 to 7.9) | 7.9 (7.4 to 8.3) | Only with de-bleed, at the top of the range |
| World | 7.0 | 7.4 (7.0 to 7.9) | 7.5 (7.2 to 8.0) | Only at the top; no leak table, lowest confidence |
| Mean of seven | 8.34 | 8.6 (8.4 to 8.8) | 8.8 (8.6 to 9.0) | |

  The honest reading: inference alone probably reaches the mean of 8.5. At the middle of the ranges no hard genre reaches the floor of 8 without de-bleed, and with it only EDM does.
- **Small fine-tuning is the option that targets the floor**, not a new model. Fine-tune SW on limiter-augmented, genre-matched material: about 2 to 8 GPU-hours, roughly US$5 to US$20 a run. The published gains are +0.2 to +1.0 dB, with no genre-specific evidence and no guarantee.
- **The judge must change before "our numbers" are honest.** It is mono, it reads leak only between 60 Hz and 8 kHz, so 808 sub-bass is invisible to it, and it uses the same projection that our best de-bleed lever removes.

**Marks**, as in `MODEL-LANDSCAPE.md`:

| Mark | Meaning |
|---|---|
| [M] | Measured by a party other than the maker |
| [C] | Claimed by the maker or uploader |
| [U] | Measured by us |
| [I] | Our inference |
| [R] | Read by us in code or config, with the file named |

**Test-set codes:**

| Code | Test set |
|---|---|
| MS | MVSEP Multisong |
| MUSDB | MUSDB18-HQ test |

Numbers from different test sets are never ranked together.

**How this was made.** I read the code in ZFTurbo's Music-Source-Separation-Training (MSST) at `main` and lucidrains' BS-RoFormer through `gh api`. I downloaded the release YAMLs for ep_17 and Mega53 from the v1.0.12 and v1.0.21 releases, and the SW YAML from its Hugging Face re-upload `enerjazzer/BS-ROFO-SW-Fixed`. Published gains were collected by a research agent and are marked by how they were measured. Skills used: agent-reach (GitHub reads), deep-research (method: sourced, separated measured from claimed), benchmark-methodology (like-for-like only), pytorch-patterns (reading the model classes), ponytail (keep the method to the fewest moving parts).

## 1. The three mechanisms that explain the top scores

### 1.1 The weights carry the score; the layout is shared

The configs settle a question the papers can't. The three BS-Roformer checkpoints we care about are built the same way [R]:

| | ep_17 (ours, drums) | Mega53 (ours, vocals and bass) | BS-Roformer SW (drums leader we can run) |
|---|---|---|---|
| Config | `config_bs_roformer_384_8_2_485100.yaml` (v1.0.12) | `mvsep_mega_model_bs_roformer_53_stems.yaml` (v1.0.21) | `BS-Rofo-SW-Fixed.yaml` (HF re-upload) |
| Band layout (`freqs_per_bands`) | 24x2, 12x4, 8x12, 8x24, 8x48, 128, 129 | identical | identical |
| STFT n_fft / hop | 2048 / 441 | 2048 / 512 | 2048 / 512 |
| dim x depth | 384 x 8 | 256 x 12 | 256 x 12 |
| Backbone parameters, my count from config [I] | about 31 M | about 25 M | about 25 M |
| mlp_expansion_factor (mask head) | 2 | 2 | 4 |
| Loss | waveform L1 + 5-resolution complex STFT L1 (4096 to 256, hop 147) | same | same |
| Training chunk | 485100 = 11.0 s | 441000 = 10.0 s | 588800 = 13.35 s |
| Stems | 4 | 53 | 6 (adds guitar, piano) |
| MS drums SDR / bleedless | 11.29 / 37.28 [M] | not on MS | 14.04 / 43.82 at overlap 2 [M] |

The backbone count uses 8 heads x 64 dims for attention and a 4x feed-forward, times two transformers per layer. The mask heads (62 per-band MLPs per stem) hold most of each file's size.

What the table leaves to explain SW's +2.75 dB drums lead is training data, training length, and a modestly longer chunk and wider mask head. It is not frequency layout, STFT or loss, which are identical, nor backbone size, since SW's is smaller. We have one more point of evidence, from our own bench: Mega53 and ep_17 share this exact layout, yet below 120 Hz Mega53's bass reads 24.5 and 24.4 dB against ep_17's 14.3 and 7.4 dB [U] (`STEM-MODELS-RESEARCH.md`). The same design differs by 10 to 17 dB in the band where kick and bass overlap. This fits what the papers say about data:

- BS-RoFormer went from 9.80 (MUSDB-only, 6 layers) to 11.99 (450 extra songs and 12 layers) [C].
- HTDemucs gained +1.28 dB from 800 extra songs [C].
- SCNet gained +0.23 to +0.25 dB from 235 extra songs [C] (sources in `MODEL-LANDSCAPE.md` §3).

It also fits our metal result: melody in drums sat at -24 to -25 dB for four architectures, all trained on MUSDB18 or undisclosed small sets [U].

**What this means for us.** The single largest lever is choosing weights trained on more and better data. Section 5 makes that lever 1, and makes metal its discriminating test. If SW, trained on different data, also leaves metal's melody-in-drums at -25 dB, the cause is not data alone and we stop expecting a model swap to fix metal.

### 1.2 A complex mask on the mixture is why the leaders are clean

Every BS- and Mel-Roformer computes per-band complex masks and multiplies them onto the mixture STFT. In MSST `models/bs_roformer/bs_roformer.py` this is roughly lines 638 to 641 [R]: `view_as_complex(mask)`, then `stft_repr * mask`. The mask head is an MLP ending in a GLU, with no bound on magnitude, and the DC bin is zeroed (`zero_dc=True`) [R].

Two consequences follow:

- **Clean but thin.** A mask can only reweight and rotate energy that is in the mix at that time-frequency cell. Where the target is quiet and another source is loud, the best a mask can do is a small value. So these models leak little (high bleedless) and lose some of the target under louder sources (lower fullness).
- **Full but leaky.** SCNet in `models/scnet/scnet.py` (decoder output straight to `torch.istft`; the repo also has a masked variant, `scnet_masked.py`) and MDX23C (`final_conv` to `stft.inverse`) output the spectrogram directly [R]. MDX23C does see the mix at its last layer: `mdx23c_tfc_tdf_v3.py` line 231 concatenates the mix into `final_conv` [R]. Nothing constrains either output to be a reweighting of the mix, so they can rebuild a kick under a bass, and they can also synthesise leaks.
- **Mask is not the whole story.** Masked SCNet XL IHF still reads drums bleedless 23.36 on MS [M], as leaky as the direct SCNet. SCNet's 16x-compressed top band and MUSDB-only data matter too [I].

The published pattern matches: on MS drums, BS-Roformer and BS Conformer read bleedless 37 to 38, SCNet variants 23 to 26 [M]. Our own pattern matches too. SCNet XL drums were +2.1 dB closer to truth on our bench and lost on the judge [U].

Phase is already handled. A complex mask rotates phase, so "mixture phase vs model phase" is not a lever for these models; it was a lever for magnitude-mask models (+0.45 to +0.93 dB vocals in arXiv 2109.05418 [C]).

### 1.3 Specialisation plus combination is how the leaderboard tops are built

- **Ensembles top every stem board.** The top of MS drums and bass are MVSEP ensembles of SW with SCNet XL and MelBand, at 14.35 drums and 14.87 bass [C], against SW alone at 14.11 and 14.62. MDX23's published recipe (arXiv 2305.07489) is vocals first, then four Demucs variants on mix minus vocals, with hand-set per-stem weights. Examples are bass 19/4/5/8 and drums 18/2/4/9 [C via summariser]. Cascade plus ensemble beat the best single Demucs by +0.29 drums, +0.26 bass and +0.79 other on MS [C] (as read in `MODEL-LANDSCAPE.md` §3; the two effects are not separated).
- **The cost is leak.** Bleedless was lower for the ensemble than for its best member in every MVSEP pair checked: drums 39.74 against SW's 43.71, bass 36.52 against 39.70 [C]. TTA, which is an average of three passes, lowered BS-Roformer keys bleedless from 33.81 to 29.86 for +0.03 dB SDR (MSST paper arXiv 2607.23395 Table 3 [C via summariser]).

The mechanism [I]:

- **Averaging can work against the leaky stem.** Averaging cancels errors only to the degree they are uncorrelated. For two estimates with error powers σ1² < σ2² and correlation ρ, the best fixed weight on the better one is w1 = (σ2² - ρσ1σ2) / (σ1² + σ2² - 2ρσ1σ2). With σ2² = 1.8σ1² (2.5 dB worse) and ρ = 0.5, an equal-weight average is 0.15 dB worse than the better model alone; with ρ = 0.3 it is 0.45 dB better.
- **Same layout means correlated errors.** Models sharing a layout and training set make correlated errors (high ρ), so averaging them helps little. Different architectures (BS plus SCNet) have lower ρ, which is why MVSEP's ensembles mix families.
- **Why bleedless falls.** Bleedless is computed on log spectra (MVSEP's formal definition was not found). Averaging spreads small leaks over more cells, which a log measure punishes even when total leak energy falls.

So the top numbers are specialised models combined with weights chosen for SDR. Section 5 keeps the combination but chooses the weights for our objective, in closed form, instead of by hand.

## 2. Model by model: why each scores what it does

### 2.1 Frequency resolution: where each layout spends its tokens

The resolution figures for BS-RoFormer, SCNet and MDX23C come from the code and configs [R]. The Mel figures are a recomputation of librosa's Slaney mel filters for 60 bands at n_fft 2048 [I].

| Model | STFT bin | Bands or tokens covering 0 to 150 Hz | 150 to 500 Hz | 1 to 4 kHz | What it starves |
|---|---|---|---|---|---|
| BS-Roformer (ep_17, Mega53, SW, viperx) | 21.5 Hz, 46 ms window | about 3.5 bands of 2 bins (43 Hz each) | 8 bands of 2 bins | 12 bands of 4 bins + 8 of 12 bins | Nothing below 1 kHz. Above 8 kHz: 48-bin and 128-bin bands, so cymbal detail is coarse |
| Mel-Band Roformer (Kim, unwa, Gabox, becruily) | 21.5 Hz | 1 to 2 overlapping bands about 6 bins (130 Hz) wide | 7 overlapping bands | about 20 overlapping bands, log-spaced | **The sub and kick region**: about half the band tokens BS gives it. Each bin sits in about 2 bands and the masks are averaged (`scatter_add_` / `denom`, `mel_band_roformer.py` roughly lines 670 to 679) [R] |
| SCNet / SCNet XL | 10.8 Hz (n_fft 4096) | 14 bins at full resolution, stride 1 | full resolution | low band full resolution up to about 5 kHz (XL `band_SR` 0.23) | High frequencies: mid band compressed 4x, top band 16x per layer [R] |
| MDX23C | 5.4 Hz (n_fft 8192, 186 ms window) | about 28 bins | full | full, in 4 sub-bands as channels | **Time**: the 186 ms window smears attacks (pre-echo on drums) |
| HTDemucs ft | 10.8 Hz spectral branch, plus a waveform branch | spectral + waveform | | | Neither, by design; the cost is 4 separate models and 800 extra songs |

What this explains:

- **Mel-Roformer wins vocals and loses bass.** In its paper at equal depth, vocals were +0.43 to +0.58 dB and bass -1.8 dB (9.64 against 11.43) [C]. Overlapping, smoothly averaged masks follow harmonics and formants that cross band edges, which suits vocals. Two wide tokens for the whole sub region cannot model a kick and an 808 separately, which hurts bass.
- **SCNet and MDX23C are relatively strong on bass for their data.** MVSEP singles show SCNet XL bass 13.81 against BS-Roformer 12.49 [C]. Finer bins at the bottom give them more evidence to separate a 50 Hz sub from a 55 Hz kick partial. That kick and sub fall in the same 21.5 Hz bin is a physical limit of the 2048-point STFT. A BS-Roformer can only split them by time (kick decays in 100 to 300 ms with a pitch sweep; an 808 sustains), not by frequency.
- **The layout is a lever only through routing.** We can't change a trained model's layout, but we can take each frequency band from the model whose layout and data resolve it best (lever L4).

### 2.2 Time context, output type, loss, data and inference settings

Data and augmentation entries come from the config blocks [R]. The SW YAML on the re-upload carries the same template augmentation block as ep_17, so it does not describe SW's real training, which is undisclosed.

| Model | Training chunk (s) | Output | Loss | Data and augmentation | Inference defaults |
|---|---|---|---|---|---|
| ep_17 | 11.0 | Complex mask | Waveform L1 + multi-resolution STFT L1; `q: 0.95` with `coarse_loss_clip: true`, which I read as dropping the worst 5 % of losses [I] | MUSDB18-HQ (100 songs). Augmentation:<br>• loudness 0.5-1.5 and mixup 0.2/0.02<br>• channel shuffle 0.5, polarity 0.5, inverse 0.1<br>• per stem: pitch, 7-band EQ, tanh distortion at 0.1 | overlap 2, batch 2, no normalisation |
| Mega53 | 10.0 (inference default 20) | Complex mask, 53 heads | Same | Undisclosed | overlap 2 |
| SW | 13.35 | Complex mask, 6 heads | Same | Undisclosed | overlap 2 |
| viperx ep_317 (vocals) | 8.0 | Complex mask | Same | Undisclosed; no augmentation block | overlap 2 |
| Kim Mel-Band | 8.0 | Averaged complex mask | Same | Undisclosed; augmentation flags off | overlap 2 |
| SCNet XL | 11.0 | Direct complex | Complex spectrogram | MUSDB18 only, "meant for fine-tuning"; augmentation disabled in XL config | overlap 4 |
| MDX23C | 5.92 | Direct, complex as channels | | MUSDB18. Augmentation:<br>• pedalboard reverb, chorus, phaser, distortion, pitch ±7, resample, bitcrush, MP3, at 1 % each<br>• MP3 on the mixture | overlap 4 |
| HTDemucs ft | 11.0 in MSST (7.8 in the paper) | Direct, waveform + spectrum | Waveform L1 | MUSDB18-HQ + 800 songs; remix (-0.7 dB if removed); per-stem fine-tune +0.20 to +0.25 dB [C] | overlap 0.25, shifts 1 |
| Apollo | 3.0 | Restoration, not separation | GAN | Lossy-codec pairs | Not a separator; no after-separation evidence |

What the table explains:

- **Time context is enough for one section, not for a song.** 8 to 13 s is 4 to 7 bars at 128 BPM. The time transformer sees a loop repeat a few times within one chunk and can exploit the repetition (the REPET principle, learnt). It cannot see the drop when the breakdown is in the chunk.
  - Inference must use the training chunk. RoPE positions and attention statistics are learnt at that length.
  - Our `stems_local.py` already does this for ep_17 (485100) and Mega53 (441000, its training chunk; its 882000 inference default was tested shorter "with no quality loss" in the lab [U]).
- **Loss.** Multi-resolution STFT L1 with a 4096-point term rewards low-frequency accuracy, and the 256-point term rewards attacks. This is close to what SDR rewards. Nothing in these losses rewards low leak specifically: leak and loss of target cost the same per unit of error. Dropping the worst losses (my reading of `q: 0.95`) makes training robust to noisy labels, which kuielab's SDX23 ablation measured at +1.21 dB on a label-noise set [C].
- **Data, and why EDM and metal fall out of it.**
  - No config applies a limiter or clipper to the mixture. Real EDM and metal masters are heavily limited, so they are not the sum of their stems the way training mixes are. One model dropped from 11.73 to 9.22 dB on heavily limited MUSDB (Jeon et al., LimitAug [C]).
  - Distortion appears only as `tanh_distortion` on single stems at probability 0.1, not as the fully distorted, double-tracked guitar bus of metal.
  - Nothing non-Western is in MUSDB.
  - These are training-time facts we cannot change at inference; they are why section 4 exists.
- **Inference settings are small levers.** They are measured at:
  - overlap +0.02 to +0.19 dB;
  - TTA +0.00 to +0.06 dB, and it lowered bleedless on keys;
  - shifts +0.00 to +0.01 at overlap 0.95.
  
  Sources: MVSEP algorithms page, arXiv 2305.07489, MSST paper [M/C] (§3).

## 3. What we can't control and what we can

**Fixed in the weights:** band layout, STFT size, chunk the model was trained at, mask vs direct output, loss, training data and augmentation. We can only choose among weights.

**Ours, without training:**

| Lever | Mechanism | Expected gain, with source | Genre it should help |
|---|---|---|---|
| Choice of weights per stem | Data sets the score (§1.1) | SW drums +2.75 dB SDR, +6.5 bleedless points over ep_17, MS like-for-like at overlap 2 [M] | All. EDM and metal drums most; metal is the test of the data hypothesis |
| Overlap 2 to 4 | Each output sample becomes an average over more chunk positions, so chunk-edge errors fall | +0.02 to +0.19 dB [M/C]; leak effect expected near zero [I] | All, small |
| TTA (polarity, channel swap) | Averages three passes | +0.00 to +0.06 dB, bleedless can fall [C] | None. Skip |
| Chunk and windowing | Use the training chunk; the linear fade over chunk/10 as MSST `demix` (ours matches) | No measured gain from changing it; a mismatch with training can only lose [I] | None. Keep as is |
| Per-stem routing | Best model per stem | Already done (ep_17 drums, Mega53 vocals and bass) | All |
| Per-band routing | Take each band from the model that resolves it (§2.1) | Not published [NOT FOUND]. Our bench: Mega53 bass beat ep_17 by 10 to 17 dB below 120 Hz [U] | EDM (kick and 808), rap, reggaeton |
| Cascade: vocals first | Drum mask applied to X - V̂ sees less vocal energy, so less can leak | MDX23 +0.29 drums, +0.26 bass, confounded with ensembling [C] | EDM (vocals in drums -24 dB) |
| Cascade: guitar or bass first | Same, for the source that leaks | No number published; MVSEP's own advice [C] | Metal (guitar), EDM (808) |
| Weighted ensemble, weights in closed form | Least squares per stem and band against truth, NNLS so weights stay non-negative; optional leak penalty (§5.2) | Averages +0.0 to +0.5 dB over the best single [C]; optimal weights are at least as good as best single in-sample by construction; out of sample unknown | Mostly SDR; with the leak penalty, leak too |
| Phase | Complex masks already rotate phase | Not a lever for Roformers [I]; +0.45 to +0.93 dB was for magnitude masks [C] | None |
| Residual consistency | Stems sum to the mix | Ours already exact: melody = mix - drums - vocals [U]. Wisdom et al. +0.7 dB combined with other constraints, speech, not separable [C] | For bass: spread the residual by power, not into melody alone |
| Multichannel Wiener post-filter | Re-estimates each source with its 2x2 stereo spatial covariance, so a hard-panned guitar and a centred kick separate by position even where the masks confuse them | Oracle MWF +0.11 dB over oracle soft mask on MoisesDB [M]; hurt Hybrid Demucs [C]; nothing on Roformers [NOT FOUND] | Metal (double-tracked guitars panned hard left and right, kick and snare centred) [I] |
| Projection de-bleed (our filter, §5.3) | A masked leak is in phase with its source, so subtracting the drum stem's least-squares projection onto the vocal estimate, per band and short block, removes it | Not published [NOT FOUND]. Bounded: the damage it can do to the true drums is at most the reference stem's own drum leak (§5.3) | EDM, metal, world: every "X in drums" leak |
| Community de-bleed post-models | Learnt suppressors (unwa Bleed Suppressor, Gabox) | No numbers [NOT FOUND] | Last resort, owner listening |

## 4. Small fine-tuning, as an option with numbers

The owner declined paid training without a guarantee (DJAI-182). This is an option, not a plan.

**What it is.** Continue training SW, or the best measured checkpoint per stem, for a few thousand steps on material shaped like our weak genres. This is not 120 h from scratch: MSST loads existing weights and supports LoRA (`docs/LoRA.md` in MSST; no published SDR delta for LoRA [NOT FOUND]).

**Published evidence for short fine-tunes:**

| Case | Gain | Set | Mark |
|---|---|---|---|
| MVSEP fine-tune of viperx BS-Roformer on its own data | vocals +0.37 MS, +0.76 synth; no song count or GPU hours given | MS, SY | [C] |
| HTDemucs per-stem fine-tune | +0.20 to +0.25 dB | MUSDB | [C] |
| Hybrid Demucs fine-tune on realistic remixes | +0.28 dB | MUSDB | [C] |
| BSRNN semi-supervised fine-tune with 1,750 unlabelled songs | +0.73 cSDR all stems; drums +1.14, bass +0.94 | MUSDB | [C] |
| Mel-RoFormer from a pretrained start "typically converges in fewer than 15K steps" | | | [C, snippet only] |
| Genre-specific fine-tune (EDM, metal, world) | NOT FOUND | | |

**Three kinds of data, cheapest first:**

1. **Limiter augmentation on stems we already may use.** Push training mixtures through a limiter and clipper, as LimitAug did, so the model learns loud masters. This needs no new multitracks; it attacks the EDM and metal mastering gap directly (§2.2). Caveat: MUSDB18-HQ is non-commercial, and fine-tuning on it ourselves is a new act; the owner accepted the risk of others' MUSDB-trained weights, not of our own training on it.
2. **Owner's own multitracks** (his productions, licensed remix packs). Per `OWN-STEMS-PLAN.md` §4.3, 100 or more real songs would be the strongest lawful set.
3. **Pseudo-labels.** Our best ensemble separates genre-matched songs we hold rights to. Only chunks where models agree are kept (loss truncation), then the student trains on them. This is the BSRNN route, +0.73 cSDR [C]. Customers' songs are never used (owner rule 10).

**Cost [I, throughput UNVERIFIED].**

- A SW-sized model (about 25 M backbone plus 6 mask heads) at batch 2, 13 s chunks and AMP on one A100 or A5000.
- 15K steps, assuming 1 to 2 steps per second: 2 to 8 GPU-hours per run.
- At US$0.3 to 1.9 per hour, that is about US$5 to US$20 per run; three runs (EDM, metal, world, or one joint) cost US$15 to US$60.
- First, measure steps per second on 50 steps, which costs pennies.
- The binding cost is preparing lawful data, not GPU.

**Honest uncertainty.**

- The expected gain on the targeted genre is +0.3 to +1.0 dB SDR [I from the table]. In judge terms, a 1 to 3 dB fall in each drum leak, which the score model in §5.1 puts at about +0.2 to +0.6 on a hard window.
- It can be zero.
- It can lower other genres by 0.1 to 0.5 dB unless the original data is mixed in.
- No published run shows a genre fine-tune lifting EDM or metal. Nobody can promise the floor.

## 5. Our method

### 5.1 The judge, written as a formula

stemcheck emits about 19 kinds of finding (`stemcheck.py` lines 478 to 566), all multiplied into the score (`report.py` lines 108 to 112) [R]. On the two hard windows that have leak tables, the six leak findings alone reproduce the measured score, so the other findings cost almost nothing there. I rebuilt stemcheck's score from its code [R]: `THRESHOLDS`, `_sev`, a confidence of 0.8 for the six leak findings, and `score_of` = 10 x Π(1 - 0.35 x (severity x confidence)²). From the leak tables alone it gives:

| Window | Score from the six leaks alone | Measured [U] |
|---|---|---|
| EDM | 6.69 | 6.7 |
| Metal | 6.99 | 7.0 |

So any leak prediction converts to a score prediction. The factor each leak multiplies the score by:

| Leak, dB re stem | -40 | -34 | -32 | -30 | -28 | -26 | -25 | -24 | -22 | -20 |
|---|---|---|---|---|---|---|---|---|---|---|
| Into drums (warn -38, fail -28) | 1.000 | 0.959 | 0.939 | 0.917 | 0.890 | 0.871 | 0.860 | 0.849 | 0.827 | 0.802 |
| Into vocals or melody (warn -30, fail -20) | 1.000 | 1.000 | 1.000 | 0.986 | 0.974 | 0.959 | 0.949 | 0.939 | 0.917 | 0.890 |

A leak into drums costs about 2.5 times what the same leak elsewhere costs.

- **EDM (6.7)** is two drum leaks at -24 and -25 dB, plus drums in vocals at -24 and drums in melody at -28 (`STEM-MODELS-RESEARCH.md` leak table). With those two unchanged, both drum leaks at -30 give 7.7 and at -32 give 8.1. So EDM needs about -32 on both. With perfectly clean drums EDM caps at 9.15, held there by drums in vocals.
- **Metal (7.0)** is vocals in drums at -33 and melody in drums at -25, plus three other leaks at -25 (vocals in melody, drums in melody, melody in vocals) and drums in vocals at -31. With perfectly clean drums metal caps at 8.56, because of those three. Melody in drums at -30 with the three others at -28 gives 8.0; melody in drums at -32 with the others unchanged gives only 7.6. So metal's floor needs the three non-drum leaks lowered as well, and none of our levers targets them directly.

Anyone can reproduce these figures from `THRESHOLDS`, `_sev` and `score_of`; they are the reconstruction's output, not a new judge. World's leak table was never recorded, so world has no formula yet (step 0 below).

### 5.2 The pipeline

Stages run in this order. Every stage is a rule; the predicted effect and the check are in §5.4.

0. **Diagnose** before changing anything. This is the landscape doc's step 0, and its output decides whether stages 4 and 5 apply:
   - per-band leak (below 150 Hz, 150 Hz to 2 kHz, above 2 kHz);
   - LUFS and peak-to-loudness of each window;
   - world's missing leak table;
   - two more windows per hard genre.
1. **Base estimates** at each model's own training chunk, overlap 4:
   - SW 6-stem: drums, bass, guitar, piano, vocals, other;
   - Mega53 vocals and bass;
   - ep_17 drums, kept as an ensemble member only.
2. **Vocals.** The vocal estimate V̂ is the best by truth on the MUSDB clips among Mega53, Kim Mel-Band and SW. Today that is Mega53 alone [U].
3. **Cascade.** Run SW again on X - V̂ to get drums and bass from an input with the voice removed.
4. **Guitar first, metal only.** Applies when step 0 shows the metal drum leak is broadband. Take SW's guitar estimate Ĝ (GTR 9.01 [M]) as the leak reference. On a stereo window, apply a 1-iteration multichannel Wiener filter (norbert-style, MIT) to {drums, guitar, rest}, with spatial covariances estimated from the stage-3 estimates.
5. **Per-band combiner.** For each stem k and each of 6 bands (edges 150, 500, 2000, 5000, 10000 Hz, chosen by what lives there: sub and kick; bass harmonics and snare body; voice and guitar fundamentals; presence and distortion fizz; cymbals and sibilance; air), solve weights w over the candidate estimates Ŝ_m:

   `w = argmin_{w ≥ 0} ‖S_k − Σ_m w_m Ŝ_m‖² + λ ‖Σ_m w_m I_m‖²`

   Here S_k is the true stem and I_m is candidate m's interference: the part of Ŝ_m that projects onto the other true stems, per band and 2 s block. With λ fixed it is non-negative least squares, closed form up to the active set (`scipy.optimize.nnls` on the stacked real system).
   - **Choosing λ.** It is not hand-tuned. It is the smallest value that keeps the combined interference no higher than the best single candidate's, found by bisection. The objective is to get as close to truth as possible without leaking more than the cleanest model. λ = 0 is the SDR-optimal combiner and is reported alongside.
   - **Fitting.** Fit on the measurement run's 20 MUSDB clips, leaving one song out: fit on 19, score the 20th, rotate. That is the same protocol as `analyze.py`'s routing. Weights are 6 bands x 2 to 3 models = 12 to 18 numbers per stem.
   - **Candidates.** Drums: SW, SW-cascade, ep_17. Bass: SW, SW-cascade, Mega53. Vocals: Mega53, Kim, SW.
6. **Projection de-bleed** on the drum stem, with the vocal estimate and the guitar or other estimate as references (§5.3).
7. **Residual.** Melody = X - drums - vocals, exact as now. Bass from stage 5.
8. **Existing clean-up** (`tonal_cut`, `deecho`) stays on. It is re-measured once stages 1 to 6 are in, because `tonal_cut` targets sustained melody partials in drums, which SW and de-bleed may already remove.

Nothing here retrains a model, and every weight in it is solved, not chosen.

### 5.3 The projection de-bleed filter

**What it does.** For a target stem A (drums) and a reference estimate B (vocals, or guitar):

- in each band b of an octave-spaced grid from 60 Hz, and each block t of about 2 s, take α = max(0, Re⟨A, B⟩ / ⟨B, B⟩), clipped to 1;
- replace A by A - αB in that band and block, with α interpolated smoothly across blocks;
- recompute the melody as the residual, so the removed energy goes back where the sum says it belongs.

**Why it is right.**

- A mask separator's leak is in phase with its source. This is the same premise stemcheck's `coherent_leak` rests on [R].
- Independent sources have near-zero complex correlation over a block of thousands of cells. So the projection estimates the leak coefficient without bias from the true drums.

**Its bound.** Write A = d + (leak) and B = v + ε, where ε is the part of the true drums d that leaked into the vocal estimate B (drums in vocals, -24 dB re the vocal on EDM [U]). The spurious part of α is Re⟨d, ε⟩ / ⟨B, B⟩, and the drum energy it wrongly removes is |⟨d, ε⟩|² / ⟨B, B⟩ ≤ ‖d‖² · ‖ε‖² / ‖B‖² (Cauchy-Schwarz). So the true-drum energy lost, **as a fraction of the true drums**, is at most ‖ε‖² / ‖B‖², the drum leak **in B measured re B**: about -24 dB on EDM. That is small, and smaller after stage 3 cleans B.

**Where it is wrong.** Below 150 Hz in EDM, the "kick" is often an 808 by design. Projecting the bass out of the drums there is a musical decision, not a correction. Rule: no de-bleed below 150 Hz; that band is settled by stage 5's routing.

**The honesty problem.** The judge measures leak with almost the same projection, so de-bleed will push the judge's leak numbers towards its null partly by construction. Its gain counts only when checked against truth (§6, change J1/J2).

### 5.4 Rules, predictions and checks

Each rule follows the owner's format, with a prediction fixed now. "Agent §n" means the table of that number printed by `tools/stemlab/analyze.py` once the measurement run lands:

| Agent § | Table |
|---|---|
| §2 | Best per MUSDB genre |
| §3 | Rules, leave one out |
| §4 | Judge matrix on our windows |
| §5 | Judge vs SDR, Spearman |
| §6 | Launch-set leak per window |

"Follow-up" means a CPU script over saved stems, not yet written.

| # | When | Do | Because | Source | Predicted effect | Check |
|---|---|---|---|---|---|---|
| L1 | A hard window fails on a leak into drums | Use SW drums in place of ep_17 | Same layout, STFT and loss, with better data and training, so the lead is in the weights (§1.1); highest MS drum bleedless among runnable weights | MS [M] E10847 vs E7762; configs [R] | MUSDB drums SDR +1.5 to +3.0 dB mean over the 20 clips (smaller than MS's +2.75, because ep_17 is in-domain on MUSDB). Each drum leak on our windows 2 to 6 dB lower (mid 4) on EDM, 0 to 4 (mid 2) on metal. EDM 6.7 to 7.4 (7.0 to 7.8). Metal 7.0 to 7.3 (7.0 to 7.6). World 7.0 to 7.3 (7.0 to 7.8) | Agent §1 row `jarredou-bsrofo-sw-6stem` vs `msst-bsroformer-4stem-ep17`; §2 Electronic and Heavy Metal rows; §4 SW drums with Mega53 vocals on EDM, metal and world |
| L1-test | L1 lands | Read metal's melody in drums first | If data sets the leak, a model trained on other data moves it; four MUSDB-scale models did not | [U] | Data hypothesis: -25 to -28 dB or lower. If it stays at -24 to -25, the cause is not data alone. Then a model swap cannot fix metal, and L4, L5 and section 4 carry it | Agent §6-style leak row for SW on metal |
| L2 | Vocals leak into drums (EDM -24 dB) | Drums from SW on X - V̂ (stage 3) | Less voice in the input means less to leak; this is MDX23's documented order | [C] arXiv 2305.07489 | Drums SDR +0.0 to +0.4 dB. Truth vocals-in-drums interference 2 to 6 dB lower on clips with singing. EDM vocals in drums a further 2 to 4 dB lower than after L1 | Agent §3 "best cascade" column (its family `casc`); follow-up truth interference |
| L3 | Any "X in drums" leak above the fail line remains after L1 and L2 | Projection de-bleed, above 150 Hz (§5.3) | Masked leak is coherent with its source; the damage is bounded by the reference's own leak | Code premise [R]; bound [I] | Truth interference of that source in drums 3 to 6 dB lower where it was above -30 dB. Drums SDR within ±0.2 dB. Judge leak reads near its null, partly by construction, so the judge gain is **not counted** until J1/J2 | Follow-up on MUSDB clips: truth interference before and after, SDR before and after |
| L4 | Combining candidates for a stem | Per-band NNLS weights with the leak-penalty λ (§5.2 stage 5), fitted leaving one song out | Hand weights and equal averages ignore error correlation and leak; the closed form uses both | §1.3 formula [I]; avg gains [C] | Drums and bass SDR at least best single -0.05, expected +0.1 to +0.4 dB. Interference no worse than the best single, by construction in-sample. Equal-weight avg of SW and ep_17 drums will score **below** SW alone (same layout, ρ high); an avg with SCNet XL can score above it | Agent §3 "avg of top 2/3" and "best band mix" vs best single; follow-up for NNLS |
| L4-low | EDM, rap or reggaeton, below 150 Hz | Take bass below 150 Hz from the best bass candidate by truth in that band, and drums below 150 Hz as the stage-5 combiner gives | The kick and 808 share bins at 21.5 Hz; models differ there by 10 to 17 dB on our bench | [U] bench; §2.1 [R] | Drums SDR +0 to +0.5 dB on Electronic clips, about 0 elsewhere. Invisible to the judge today: its leak matrix starts at 60 Hz (§6) | Agent §3 "best band mix" at 150 Hz; §2 Electronic row |
| L5 | Metal, after L1, melody in drums still above -28 dB | Guitar-first with SW guitar, then a 1-iteration multichannel Wiener filter on {drums, guitar, rest} | Metal guitars are double-tracked and panned wide while kick and snare are centred, so their spatial covariances differ even where the spectra overlap | [I]; MWF oracle +0.11 [M]; MVSEP advice [C] | Metal melody in drums a further 1 to 3 dB lower; drums SDR on Heavy Metal clips -0.2 to +0.4. Effect near zero on centred material (most EDM) | Follow-up on the 4 Heavy Metal clips plus the metal window |
| L6 | GPU or CPU budget allows | Overlap 2 to 4; no TTA | Measured +0.02 to +0.19 dB; TTA +0.00 to +0.06 and can cost bleedless | [M/C] §2.2 | +0.05 to +0.2 dB SDR, judge ±0.1 | Agent §1 rerun at overlap 4, if run; otherwise our CPU bench |
| L7 | Any change moves an easy genre (ballad, rap, R&B, reggaeton) down by more than 0.2 | Route that genre back to the old recipe for that stem | The floor rule must not be bought with the easy genres | Owner target | Easy four hold 9.1 to 9.6 | Agent §4 matrix, all seven windows |

**Predicted outcome (judge windows) [I, unchecked].** The EDM and metal rows are the §5.1 formula applied to these leak changes, as low / mid / high. Only the drum leaks move; the four others stay at today's values, because no lever targets them.

| Step | EDM leak change, dB (vocals in drums, melody in drums) | Metal leak change, dB (vocals in drums, melody in drums) |
|---|---|---|
| L1 (SW drums) | both -2 / -4 / -6 | both 0 / -2 / -4 |
| L2 (vocals first, EDM) or L5 (guitar first + Wiener, metal) | vocals in drums a further -2 / -3 / -4 | melody in drums a further -1 / -2 / -3 |
| L3 (de-bleed, unchecked) | both a further -3 / -4.5 / -6 | both a further -2 / -3 / -4 |

L4 is an SDR lever. It acts mostly below 150 Hz, where the judge's leak matrix does not look, so its predicted judge change is 0.

| Window | Today [U] | After L1: mid (range) | + L2 or L5, the "without de-bleed" figure | + L3, unchecked |
|---|---|---|---|---|
| EDM | 6.7 (leaks -24, -25) | 7.4 (7.0 to 7.8): leaks -28, -29 at mid | 7.7 (7.2 to 8.1): -31, -29 | 8.5 (7.8 to 9.0): -35.5, -33.5 |
| Metal | 7.0 (leaks -33, -25) | 7.3 (7.0 to 7.6): -35, -27 | 7.5 (7.1 to 7.9): -35, -29 | 7.9 (7.4 to 8.3): -38, -32 |
| Funk/world | 7.0, no leak table | 7.3 (7.0 to 7.8) | 7.4 (7.0 to 7.9) | 7.5 (7.2 to 8.0) |
| Ballad / rap / R&B / reggaeton | 9.1 / 9.6 / 9.6 / 9.4 | hold | hold | hold (L7) |
| Mean of 7 | 8.34 | 8.5 (8.4 to 8.7) | 8.6 (8.4 to 8.8) | 8.8 (8.6 to 9.0) |

How the arithmetic works:

- **The mean** is (EDM + metal + world + 37.7) / 7, where 37.7 is the sum of the four easy windows.
- **World's row** has no leak table, so it is a judgement [I], not the formula.
- **L3's column** is partly the judge reading its own projection. It stands only if L3's truth check agrees.

**The honest answer to the target.** The mean of 8.5 is predicted to be reachable by inference alone: 8.6 without de-bleed. The floor of 8 is not reached by any hard genre at the middle of its range without de-bleed. EDM gets there only at the top of its range (8.1). With de-bleed, still unchecked against truth, EDM reaches 8.5 at mid; metal and world reach 8 only at the top of their ranges.

Metal has a ceiling of 8.56 even with perfectly clean drums, because of its three non-drum leaks (§5.1). If L1-test shows metal's leak does not move with data, metal stays near 7.0 to 7.4, and section 4 becomes the only lever left for it.

### 5.5 Our genre gaps and the lever for each

| Genre (judge) | What fails | Most likely cause | Lever |
|---|---|---|---|
| EDM 6.7 | Vocals in drums -24, melody in drums -25 (both fail); drums in vocals -24 (warn) [U] | Small-data drum model; loud masters (no limiter in training); 808 and kick share bins | L1, then L2 for the voice, L4-low for the sub, L3 for what remains |
| Metal 7.0 | Melody in drums -25 (fail); three others at -25 (warn) [U] | Distorted guitar is broadband and shares the drum attack band; flat across four architectures, so data or physics, not design | L1 as the test; then L5 (guitar-first plus spatial Wiener), L3; then the section 4 option with limiter and distortion augmentation |
| World 7.0 | Unknown: leak table never recorded | Instruments absent from training (Western-only data) [C] | Step 0 first; L1 and L3 are generic; no inference lever is known for missing instruments, so section 4 with pseudo-labels on lawful world material |

## 6. Is the judge honest? Not yet; four changes

**What it rewards.** stemcheck reads, for each of six stem pairs, how much of one stem's energy is the in-phase projection of another stem's estimate (`coherent_leak`) [R]. With our three-stem construction (melody is the residual), that matrix is more than a leak meter:

- Drum energy the drum stem missed lands in melody and reads as drums-in-melody. So the judge does see drum fullness.
- Vocal energy missed reads as vocals-in-melody.

So it rewards roughly what bleedless rewards (low interference), plus some fullness. SDR rewards fidelity: interference and lost target together, weighted by energy. The two agree when a change lowers leak without thinning the target, and they disagree when a model trades fullness for leak. SCNet drums are +2.1 dB on truth and lower on the judge [U]; the averaged vocal blend was higher on SDR and lower on the judge [U]. The measurement run's §5 will give the Spearman correlation between judge and SDR across models; I predict it is weak (ρ below 0.4) for drums.

**Where it is blind or circular** [R, `ears/stemcheck.py`, `ears/common.py`]:

1. **Band limits.** Mono mid channel only, resampled to 22.05 kHz. The leak matrix covers 60 Hz to 8 kHz (`np.geomspace(60, 8000, 10)`).
   - The 808 and sub-kick region below 60 Hz, the most-cited EDM failure, is invisible.
   - Above 8 kHz the leak matrix is blind. Only two hit-timed checks look there: melody and vocal energy on drum hits, 6 to 10.5 kHz (`stemcheck.py` lines 418 and 429). Nothing reads above about 11 kHz.
   - So is side-only leak.
2. **No truth.** Leak is measured against our own estimates of the other stems. A leak counts only if the other estimate captured the same signal; a source lost by every stem shows only in the sum check.
3. **Circularity with our best lever.** Projection de-bleed (L3) removes the same quantity the judge measures. Optimising against it would be teaching to the test.
4. **The bass stem is not judged at all**, and each genre is one 60 s window (songs vary by 2 to 3 dB within a genre [C]).
5. **Thresholds** were calibrated on a synthetic bench (`tools/qa/stembench`), not on listening.

**What must change so "our numbers" are honest** (each a small, separate change; none alters today's score until measured):

| | Change | Why |
|---|---|---|
| J1 | A **truth mode**. When true stems exist (MUSDB clips, stembench), report per pair the interference of each true source in each estimate (projection onto the true source per band and block, BSS-Eval style), plus SDR and a fullness term (energy of the true stem missing from the estimate). Report it next to the heuristic score. | Gives every lever, L3 included, a check that cannot be gamed by the same projection. |
| J2 | Measure leak against an **independent reference**: a vocal or guitar estimate from a model that is not in the product path (for example Kim's when the product uses Mega53). | Breaks the circularity on real songs, where there is no truth. |
| J3 | Extend the leak bands to 30 Hz to 16 kHz, analysed at 44.1 kHz. Report leak per band (below 150 Hz, 150 Hz to 2 kHz, above 2 kHz). Add the bass stem to the matrix. | Makes the EDM sub problem and cymbal leak visible; supplies step 0's numbers. |
| J4 | **Three windows per genre**, and a validation table: Spearman of judge score against J1's truth interference across all models on the MUSDB clips. The judge is trusted for a stem pair only where ρ is at least 0.6. | Separates genre from song, and states where the judge may be believed. |

Until J1 to J4 exist, "our numbers" for a lever mean two things together:

- the judge on our windows;
- SDR and interference against MUSDB truth from the measurement run.

A lever counts only when both move the same way, and the owner's ear decides any tie.

## 7. Limits

- **Second-hand numbers.** Several published numbers were read through a summarising fetcher; the MSST paper tables (arXiv 2607.23395) and the MDX23 ensemble weights in particular are second-hand. The configs and code facts in §1.1, §1.2 and §2 were read directly.
- **SW's training is undisclosed.** It may have seen MS songs ([QC] in `MODEL-LANDSCAPE.md`). Its re-upload's YAML is a template and says nothing about its training.
- **Untested formula and filter.** The judge formula is reconstructed from code and reproduced the two windows that have leak tables; it is untested on world.
- **Inference, not measurement.** The leak-change ranges per lever are my inference from published SDR and bleedless differences. MVSEP's bleedless has no published formula, so it cannot be converted to dB.
- **Not yet built.** The de-bleed filter, the NNLS combiner and the multichannel Wiener stage are specified here, not written or run. Their predictions are the first thing the follow-up checks.
- **Compute.** The measurement run returns numbers, not audio, so L3 to L5 need the stems produced again for the 20 MUSDB clips. That is a CPU job of about an hour per model on this PC, or a short pod run with the owner's spending boundary.
- **Cost on CPU.** SW twice (base and cascade) roughly doubles CPU time over today's 20 minutes per audio minute. A product build needs the GPU path (`docs/GPU-TEST.md`).
- **What tests can't show.** Tests and the judge establish what they measure; they don't establish musical quality. Nobody has listened to any of this.

## Sources

- **Code, read directly [R]:**
  - ZFTurbo/Music-Source-Separation-Training, `main` branch: `models/bs_roformer/bs_roformer.py`, `models/bs_roformer/mel_band_roformer.py`, `models/scnet/scnet.py`, `models/scnet/separation.py`, `models/mdx23c_tfc_tdf_v3.py`, `utils/model_utils.py` (`demix`, `apply_tta`), `inference.py`, `ensemble.py`, and `configs/` (viperx, KimberleyJensen, sage, musdb18 SCNet, MDX23C, HTDemucs, Apollo).
  - Release configs `v1.0.12/config_bs_roformer_384_8_2_485100.yaml` and `v1.0.21/mvsep_mega_model_bs_roformer_53_stems.yaml`.
  - lucidrains/BS-RoFormer `bs_roformer/bs_roformer.py`.
  - `huggingface.co/enerjazzer/BS-ROFO-SW-Fixed/BS-Rofo-SW-Fixed.yaml`.
  - Ours: `src/djai/lean/stems_local.py`, `src/djai/lean/ears/stemcheck.py`, `src/djai/lean/ears/report.py`, `tools/stemlab/analyze.py` (branch `claude/stem-models-research-20261105`).
- **Our measurements [U]:** `docs/STEM-MODELS-RESEARCH.md` and `docs/stems-lab/` on branch `claude/stem-models-research-20261105`. The study and plan are `docs/STEM-SEPARATION-STUDY.md` and `docs/OWN-STEMS-PLAN.md` on branch `claude/own-stems-20261105` (PR #196).
- **Landscape and MVSEP entries:** `docs/stems/MODEL-LANDSCAPE.md`, with its source list (E7762, E10847, E8374, E8375, E8376, ALG, MS-D, MS-B).
- **Papers:**
  - BS-RoFormer, arXiv 2309.02612
  - Mel-RoFormer, arXiv 2310.01809
  - SCNet, arXiv 2401.13276
  - ZFTurbo SDX23 / MDX23, arXiv 2305.07489
  - MSST benchmarks, arXiv 2607.23395
  - BSRNN, arXiv 2209.15174
  - Hybrid Demucs, arXiv 2111.03600
  - MoisesDB, arXiv 2307.15913
  - Wisdom et al. mixture consistency, arXiv 1811.08521
  - Phase-aware separation, arXiv 2109.05418
  - Mel-RoFormer vocal melody, arXiv 2409.04702
- **MVSEP:**
  - algorithms page: https://mvsep.com/en/algorithms
  - news 43 (viperx fine-tune): https://mvsep.com/news/43
