# How the EDM drum winner was made, and our fine-tune plan

> **Update 9 November 2026 (DJAI-212).** MUSDB18 is research-only and is no longer used for any stems scoring, calibration or
> evaluation: the owner's rule is "safe 100% legally", and the question of whether MUSDB may still be used for evaluation is
> answered no. Where this page describes measuring or judging on MUSDB clips, those are historical numbers. Evaluation and
> truth mode now use the licence-safe set in [LICENCE-SAFE-SET.md](LICENCE-SAFE-SET.md) (30 CC0/CC BY tracks; no Arabic/world,
> no trap/808, thin on metal).

Written 9 November 2026 for Sonobolt (code name DJAI), ledger DJAI-195. The owner asked us on 8 November to "understand how did they achieve that number" and to "reverse engineer the method", so that we have our own numbers rather than copying someone else's.

This document works through one decisive case: gilliaan's BS-RoFormer drums model. It also covers becruily's Deux model. The work was research and planning only:

- no training, no GPU spend and no audio committed;
- the only spend was reading public pages and our own s11 results.

**Read with:**

- `METHOD-REVERSE.md` §4, small fine-tuning as an option;
- `MODEL-LANDSCAPE.md`;
- `docs/STEM-MODELS-RESEARCH.md` and `docs/stems-lab/s11/` on branch `origin/claude/stem-models-research-20261105` (PR #204).

The owner declined paid training without a guarantee (DJAI-182). Nothing below can give that guarantee. The plan only runs if the owner approves it, with a confirmed spending ceiling, as `AGENTS.md` requires.

**Marks** follow `METHOD-REVERSE.md`:

| Mark | Meaning |
|---|---|
| [R] | Read by us in a config or code file |
| [C] | Claimed by the maker or a third party |
| [U] | Measured by us |
| [I] | Our inference |
| [NP] | Searched for and not public |

## Summary

1. **What gilliaan did, as far as anyone can see.**
   - He took **BS-RoFormer SW**, the 6-stem community model, and fine-tuned it into a two-stem **drums / other** model.
   - The settings were a very low learning rate (**5e-6**, Adam), batch size 2, 13.35 s chunks and EMA 0.999.
   - His config turns off the audiomentations/pedalboard switch (`augmentation: false`). It keeps MSST's two built-in generic augmentations on [R]:
     - `augmentation_mix: true`, which mixes several stems of the same type;
     - `augmentation_loudness: true`, which scales each stem by 0.5 to 1.5.
   - Nothing in the config is EDM-specific: no limiter, sidechain or 808 setting [R].
   - He did not publish his data, step count, GPU or training time [NP].
   - A community guide calls the model "a fine tune of the SW" [C], and its config matches SW's line for line apart from the stem count, learning rate and step count [R].
   - On his other models, he says he trained "almost exclusively on commercial music", built partly from his own DAW renders [C].
2. **Why it wins on our EDM window.**
   - **What the old judge read.** On the EDM window, melody in drums went from -25 dB to the judge's -90 dB floor, and drums in melody from -26 dB to -90 [U].
   - **That reading may be the judge being nulled, not a real fix.**
     - s11 used the old judge: mono, 60 Hz to 8 kHz.
     - gilliaan's two stems are complementary, and in the cascade our melody is exactly the input minus his drums. A leak read between two complementary estimates can cancel by subtraction.
     - That is the gaming pattern PR #220's `LIMITS` records: a leak whose truth is -31 dB read as -49 dB. `docs/stems/JUDGE-CALIBRATION.md` is on that branch.
     - Until s30 is re-scored with the PR #220 judge (Gate 0, §3.0), the win is unconfirmed.
   - It does **not** fix the vocal leaks, which stay at about -30 dB [U].
   - Its parent SW, with the same architecture, reads -22 to -23 dB on both boundary leaks on the same window [U]. If the readings hold up, the gain comes from the fine-tune's data and objective, not from the design [I].
3. **How much that win proves: very little, as yet.**
   - The 6.8 → 9.0 rests on **one** EDM song.
   - On the four MUSDB EDM clips, gilliaan's judge mean is 8.43 against 8.50 for ep_17 [U].
   - Its +2.2 dB SDR lead there comes from one clip, PR "Happy Daze", where it leads ep_17 by 10.2 dB and SW by 14.3 dB [U].
   - Across held-out MUSDB, the winning recipe gains +0.08 on the judge (independent review of PR #204).
   - Treat it as one data point, possibly a judge artefact, and not a proven genre-wide effect.
4. **Plan.** Fine-tune **ep_17's drums head** using only data we may lawfully train on:
   - synthetic EDM-style songs that we render ourselves (DSP-synthesised drums and synths, CC0/CC BY one-shots, CC BY 4.0 groove MIDI, CC BY a cappellas);
   - processed like real masters: sidechain pumping, kick plus 808 layering, and a limiter whose gain is applied identically to every stem.
5. **Cost.**
   - One run is **about 9.6 GPU-hours, about US$2.60**, on an RTX A5000 at US$0.27/h. The range is US$1.50 to US$4.90, because training speed is estimated, not measured.
   - Hard ceiling: **US$6 per run**.
   - A second run, for metal and world/funk, happens only if the first passes a pre-declared gate. **Both runs cost about US$5.20, at most US$12.**
6. **Predicted gain** on our judge, as an 80% interval and a judgement, not a measurement:
   - EDM on a new set of eight or more windows: **+0.2 (-0.3 to +0.8)**;
   - the single s30 window: +0.4 (-0.3 to +1.8);
   - metal: **0.0 (-0.3 to +0.3)**;
   - world/funk: **+0.1 (-0.3 to +0.4)**.
   - The EDM prediction sits **below** Gate 2's +0.5 bar. **The expected outcome of run A is a stop at Gate 2**, with about US$2.60 spent on a negative result (§3.6). Run it only if that result is worth knowing.
7. **Legal.**
   - No court has decided whether a non-commercial dataset licence binds weights trained on it. Fine-tuning does not clean a base that was trained on such data.
   - ep_17 was trained only on MUSDB18-HQ, which is non-commercial and educational only, and its weights carry no stated licence. The MIT licence covers the code.
   - The owner has accepted the risk of using others' MUSDB-trained weights. He has not accepted training on non-commercial data ourselves (`METHOD-REVERSE.md` §4).
   - So our own training uses **no** MUSDB, MoisesDB, MedleyDB, Jamendo or gilliaan outputs.

## 1. What was actually done to make each model

### 1.1 gilliaan BS-RoFormer drums v1

Sources:

- Config: [`gilliaan_bsroformer_drums_v1.yaml`](https://huggingface.co/gilliaan/Stem-Separation-Models/raw/main/Drums/BandSplitRoformer/gilliaan_bsroformer_drums_v1.yaml), which we fetched and read ourselves on 9 Nov 2026.
- Model card: [README](https://huggingface.co/gilliaan/Stem-Separation-Models/raw/main/README.md).
- Licence: [LICENSE](https://huggingface.co/gilliaan/Stem-Separation-Models/raw/main/LICENSE), CC BY-NC-SA 4.0.
- The deton24 community guide, [Google Doc export](https://docs.google.com/document/d/17fjNvJzj8ZGSer7c7OFe_CNfUKbAxEh_OBv94ZdRG5c/export?format=txt), revision "08.11.26".
- gilliaan's own statement on licensing, [HF discussion #1](https://huggingface.co/api/models/gilliaan/Stem-Separation-Models/discussions/1), 7 to 8 Nov 2026.

| Item | What is known | Mark |
|---|---|---|
| Architecture | BS-RoFormer: dim 256, depth 12, heads 8, dim_head 64, 62 bands summing to 1025 bins, STFT 2048 with hop 512, mask head depth 2, MLP ×4, dropout 0.1, flash attention | [R] |
| Stems | Two: `instruments: ['drums', 'other']`, where "other" is everything else in the mix | [R] |
| Base checkpoint | BS-RoFormer SW, the 6-stem "shared weights" model hosted by jarredou. The guide says "It is a fine tune of the SW." The config matches the public SW config ([mirror](https://huggingface.co/ChanTrail/BS-RoFormer/raw/main/BS-Rofo-SW-Fixed.yaml)) line for line, including chunk 588800 and the same `#882000` comment. It differs only in stem count (2 against 6), learning rate (5e-6 against 1e-5) and steps (3000 against 1000). We did not inspect the weights, so the lineage is supported but not proven | [C] + [R] |
| Chunk | 588800 samples = 13.35 s at 44.1 kHz, stereo | [R] |
| Optimiser | Adam, `lr: 5.0e-6`, `ema_momentum: 0.999`, `use_amp: true`, `grad_clip: 0` | [R] |
| Batch and steps | `batch_size: 2`, `num_steps: 3000` per epoch, `patience: 3`, `reduce_factor: 0.95`. In MSST an epoch is `num_steps` random batches, not a pass over the data | [R] |
| Loss | BS-RoFormer's internal loss: L1 on the waveform plus multi-resolution STFT L1 at windows 4096 to 256, hop 147. MSST uses this internal loss for RoFormers unless `--use_standard_loss` is passed ([train.py](https://github.com/ZFTurbo/Music-Source-Separation-Training/blob/main/train.py)) | [R] |
| Augmentation | `augmentation: false` turns off only the audiomentations/pedalboard set, and there is no `augmentations:` block, so no limiter, sidechain, pitch, MP3 or pedalboard setting. The built-in generic ones stay on: `augmentation_mix: true` (mix several stems of the same type) and `augmentation_loudness: true` (type 1, each stem 0.5 to 1.5×). This is the shipped config and may not match the real run | [R] |
| Training data: genres, size, sources | Not stated for drums [NP]. For his bowed-strings model the guide quotes him: "trained almost exclusively on commercial music". The genres listed are pop, rock, metal, folk, funk, disco, Arabic, Asian and country. "Like 45 songs" came from MoisesDB, and the rest he built himself from Kontakt libraries, friends' stems and about 400 songs randomised with a drum VST [C]. Whether drums used the same approach is unknown | [C] / [NP] |
| Steps run, GPU, time | Not stated | [NP] |
| Aim | The guide says it is "focused on fullness of both stems, not so much on accuracy". It lists 11.64 SDR for the drums stem on uvronline's testing version, against 14.05 for SW. We found no MVSEP leaderboard entry | [C] |
| Licence and stance | CC BY-NC-SA 4.0. On 7 Nov 2026 he refused a commercial licence: the models are "non-commercial on purpose". His terms include "no fine-tuning, retraining, distilling or quantising my checkpoints for commercial use". They also say "no training your own models on DeEffect outputs" | [R] |

**What we can and cannot borrow.**

- We can use the method as facts: a drums-versus-everything objective, a very low learning rate, a short fine-tune of a strong base, and EMA. Configuration values are facts and methods, not his expression [I, not legal advice].
- We use **none** of his weights or outputs: no fine-tuning from them, no distillation, no pseudo-labels made with them.
- We write our own config and do not copy his file.

### 1.2 becruily Mel-Band RoFormer Deux

Sources: [README](https://huggingface.co/becruily/mel-band-roformer-deux/raw/main/README.md) and [`config_deux_becruily.yaml`](https://huggingface.co/becruily/mel-band-roformer-deux/raw/main/config_deux_becruily.yaml), CC BY-NC 4.0.

- **Architecture.** One Mel-Band RoFormer with two outputs, vocals and instrumental: dim 256, depth 12, 60 mel bands, STFT 2048 with hop 441, chunk 573300 (13.0 s) [R]. "Dual" means one network with two heads [I].
- **Training settings.** AdamW, lr 1e-4, batch 1, 1000 steps per epoch, EMA 0.999, q 0.95, no augmentation block [R].
- **Scores.** The README reports vocals SDR 11.37 and instrumental 17.55 [C]. becruily chose the chunk as a "middle ground" after jarredou's chunk-size test [C].
- **Not public:** base checkpoint, data, augmentation, GPU and time [NP]. It is a different architecture from SW, so it cannot be SW-derived [I].
- **For us it is not a winner to reproduce.** As our vocals model it scored judge 8.1 on our windows, the recipe mean was 8.14 and EDM was 6.3 [U]. Its known community complaint is a "fuzzy" sound [C].

### 1.3 What this tells us about method

- gilliaan's drums model, his strings model and his karaoke model all follow one pattern: **a short, low-learning-rate fine-tune of the strongest public checkpoint, two stems, and a lot of self-built training material** [C]/[R].
- The xlance lab did the same from SW at research scale. They initialised from SW's Transformer weights, used L1 plus multi-resolution STFT loss, H200 GPUs, batch 4 and over 200k steps, on MoisesDB plus filtered RawStems ([arXiv 2602.09042](https://arxiv.org/html/2602.09042)) [C].
- So the leverage is **data plus objective**. The architecture and loss are the same ones we already run.

## 2. Why it wins on EDM, and not elsewhere: the leak numbers

All figures are leak levels in dB from our judge (`ears/stemcheck`) on the launch-set windows, from the s11 run [U]. The judge reads 60 Hz to 8 kHz in mono, so it cannot see 808 sub-bass. -90 is its floor, meaning "below detection". We have not checked a -90 by listening.

**Why the -90 readings are suspect.** The old judge reads a leak as one stem projected onto another stem *estimate*. Two things make that reading easy to null here:

- In the gilliaan cascade, our melody is (mix - V̂) - D̂: exactly the complement of gilliaan's drums on the same input. His model's own two outputs are complementary too.
- A leak read between two complementary estimates of one input can cancel by subtraction.

This is the gaming pattern recorded in PR #220 (open): `stemcheck_full.LIMITS` and `docs/stems/JUDGE-CALIBRATION.md` on branch `claude/stem-judge-truth-20261108`.

- There, a de-bleed fitted to the judge "still nulls it". A leak whose truth is -31 dB read -49 dB tonal-safe and -37 dB loop-safe.
- `METHOD-REVERSE.md` §5.4 L3 already warns that projection-style changes push the judge "towards its null partly by construction".

**So every -90 below, and the 9.0 built on them, stays unconfirmed until Gate 0 step 0.**

### 2.1 EDM window (s30)

| Recipe (drums \| vocals) | Score | Vocals in drums | Melody in drums | Drums in melody | Drums in vocals |
|---|---|---|---|---|---|
| ep_17 \| ep_17 (launch set) | 6.8 | -30 | **-25** | **-26** | -25 |
| SW \| unwa Revive | 6.9 | -31 | -22 | -23 | -26 |
| gilliaan on the mix \| Mega53 | 8.6 | -29 | -42 | **-90** | -25 |
| gilliaan on the mix minus vocals \| Mega53 | **9.0** | -31 | **-90** | **-90** | -27 |
| Best non-NC EDM: SubRoformer \| Mega53 | 7.8 | -31 | -27 | -31 | -26 |

**Mechanism.**

- **The boundary fixed, if the readings are real.** gilliaan removes the **melodic material inside the drums and the drums inside the melodic remainder**, which is synths, pads and bass against kicks and hats. The -90s may instead be subtraction nulling (above).
- **Where the cascade adds.** Removing vocals first takes away the last of the melody-in-drums leak, from -42 to -90.
- **The vocal leaks untouched.** Vocals in drums stays at -29 to -31 and drums in vocals at -25 to -27. Those belong to the vocals boundary, and the remaining EDM findings are exactly those two [U].
- **SW is not enough.** SW has the same architecture and is the claimed parent, yet it is *worse* than ep_17 on the drum boundary here (-22 / -23).
  - So neither SW's architecture nor SW's starting weights explain the fix. The fine-tune does: its data, and its drums-against-everything objective [I].
  - The config's only augmentations are generic: stem mixing and loudness 0.5 to 1.5×. Nothing in it targets EDM, so data is the likeliest carrier [I].

**Why EDM in particular [I].**

- EDM's non-drum parts are synthetic, sustained and tonal: supersaws, pads, reese and sub-bass.
- They are often sidechained, so their loudness pumps in time with the kick. They also share the kick's 40 to 120 Hz range, and the judge cannot see the sub.
- A model trained on 100 MUSDB songs, as ep_17 was, has seen little of this. So the pumping and the noisy risers and sweeps get assigned to drums.
- A model shown much electronic material learns that sidechained tonal energy is "other".

**How far that generalises (the honest part).**

- On the four MUSDB EDM clips, gilliaan's drums SDR mean is 13.41, against SW 10.3 and ep_17 10.4.
- That lead comes from one clip, PR "Happy Daze", at 22.38 against 8.05 and 12.18. SW beats gilliaan on two of the four clips, Girls Under Glass and Skelpolu [U].
- The judge on the same four clips: the gilliaan cascade recipe averages 8.43, ep_17 alone 8.50 [U].
- So gilliaan is decisive on *some* EDM songs, the ones whose failure is the synth-to-drum boundary, and neutral on others. With n = 1 window plus one MUSDB clip, the genre-wide effect is **unknown**.

### 2.2 Metal (s26): unmoved by any model

- Melody in drums reads -25 to -27 on every one of the 93 recipes. The best is -27 (ep_17 with aname Duality); the median is -26 [U].
- gilliaan leaves it at -26 to -27 (judge 6.8 to 7.0) [U]. The best metal score anywhere is 7.2.
- **Which leak.** Distorted guitar, with melody in vocals at -24 to -25 as the second leak.
- **Why [I].** High-gain guitar is broadband and noise-like, with palm-mute attacks. It occupies the same 2 to 8 kHz band and the same attack shapes as cymbals and snare. No change of weights in our bench separated it, so data of the EDM kind will not either.
- **What could help [I].** Training material with distorted guitar layered over real acoustic kits, so the model sees the exact confusion. This is a separate data problem from EDM, and the gain is uncertain.

### 2.3 World/funk (s25): a vocal boundary in both directions

- **The failing leaks** are vocals in drums (-27 to -30), vocals in melody (-21 to -23 on most recipes) and drums in vocals (-25 to -27) [U].
- **The best on each leak** comes from different recipes:
  - vocals in drums -32 (ep_17 with BS-Conformer);
  - vocals in melody -34 (aname Duality);
  - drums in vocals -35 (Mega53 alone).
- **The best score** is 7.7 (ep_17 with unwa Kim FT).
- **Ownership [I].** A drums fine-tune owns only vocals in drums. The other two belong to the vocals model.
- **Likely cause [I].** Percussive vocal delivery (scat, call-and-response, chants) and hand percussion that a Western drum-kit model never saw.

## 3. The fine-tune plan, on a commercially usable base

### 3.0 Gate 0: before any spend (free, local CPU)

0. **Re-score s30 with the PR #220 judge before drawing any conclusion.** Use `stemcheck_full.check_full`:
   - full range, 30 Hz to 16 kHz, on L, R and side;
   - read `loop_safe_db` next to the tonal-safe reading;
   - pass `refs=` from an independent model, not the stems being judged;
   - add truth mode wherever true stems exist, on the MUSDB EDM clips, if the owner keeps MUSDB for evaluation (§4, point 3).

   Score ep_17, SW and gilliaan (direct and cascade) on s30. If their stems were not kept, re-separate s30 locally on CPU.
   - That re-uses gilliaan's weights for an internal measurement only, as s11 did. The owner confirms this is acceptable under CC BY-NC-SA, or the gilliaan rows are dropped.
   - **If gilliaan's melody-in-drums and drums-in-melody are not at least 6 dB better than ep_17's** on both readings with independent refs, the anchor is void. Do not train for EDM.
1. **Build a held-out evaluation set.** It needs at least **8 EDM windows from 8 different tracks**, at least 5 metal and at least 5 world/funk. The owner picks them from material we already hold for evaluation.
   - None of them may be used for training or tuning.
   - Today's set has one window per genre, so no gain can be shown on it.
2. **Run today's commercially usable recipe on them.** That is ep_17 drums with SYH Big v1 vocals (judge 8.49 under the old judge). Score it with the PR #220 judge as in step 0.
3. **Decide whether to train at all.** If ep_17's **median EDM score is at least 8.0, with no more than one EDM window below 7.5**, do **not** train. s30 was then a one-off, so look at s30 itself instead.
4. **Record the leak breakdown per window.** Training goes ahead only if **melody in drums or drums in melody is at least -28 dB on at least 4 of the 8 EDM windows**, which is the leak the fine-tune targets.

### 3.1 Base: ep_17

| Candidate | Licence of weights | Training data | Fit | Choice |
|---|---|---|---|---|
| ep_17 BS-RoFormer 4-stem (`model_bs_roformer_ep_17_sdr_9.6568.ckpt`, MSST v1.0.12) | None stated. The MIT licence covers the repo code ([LICENSE](https://github.com/ZFTurbo/Music-Source-Separation-Training/blob/main/LICENSE)) | "trained only on MUSDB18HQ dataset (100 songs train data)" ([pretrained_models.md](https://github.com/ZFTurbo/Music-Source-Separation-Training/blob/main/docs/pretrained_models.md)) [R] | Our launch drums model. Public config: dim 384, depth 8, chunk 485100, 62 bands; drums SDR 11.22 on our 20 MUSDB clips [U] | **Base** |
| Mega53 (MSST v1.0.21) | None stated | Not stated ([release](https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/tag/v1.0.21)) | Drums judge 6.2; 53 heads; about 16 GB to run inference | No |
| SW 6-stem | Unclear: only third-party cards say MIT | Not stated | gilliaan's parent, but its licence is unclear | Only if a primary licence statement appears |
| From scratch on clean data | Ours | Ours | The BS-RoFormer paper used 16 A100s for 4 weeks per stem, about 10,750 A100-hours [C, from a summary] | Not affordable |

**What it means to fine-tune from ep_17** (see §4).

- The fine-tuned weights are derived from weights trained on non-commercial MUSDB.
- That is the same legal position as running ep_17 today, which the owner has accepted. It does not add a new non-commercial training act of our own, provided our own training data is clean.
- It does not remove the risk either.

### 3.2 Training data we can lawfully train on

All of it is rendered on the pod. Every source file goes into a manifest with its URL and licence, and is kept out of Git.

**The manifest is pending: no training until it is filled.**

- **Not chosen yet.** No Freesound sound or ccMixter a cappella has been picked. Each item will be listed by URL, author, title and exact licence version, plus the uploader's AI preference on Freesound.
- **Recheck.** Each licence is checked again on the day of download.
- **CC BY attribution.** Every CC BY item, including Groove MIDI ("Groove MIDI Dataset, Google LLC, CC BY 4.0") and E-GMD, gets a line in `third_party/` and on the model card. The credits page states that the drums model was trained with these works. That meets CC BY's credit condition.
- **What is ready to use.** The rows marked "ours" need no manifest entry beyond the generator code and seed.

| Source | Use | Licence | Mark |
|---|---|---|---|
| **Drums we synthesise ourselves** | Electronic kits: sine-sweep kicks with a click, noise and tone snares and claps, filtered-noise hats and rides. Each song gets a randomised kit. | Ours; no third-party rights | [I] |
| **Groove MIDI Dataset** | Human drum patterns, on top of our own four-on-the-floor, breakbeat, trap and half-time generators | CC BY 4.0, Google ([Magenta](https://magenta.tensorflow.org/datasets/groove)) | [C] |
| **Freesound** | Extra one-shots | CC0 and CC BY only. Honour each uploader's AI preference. Freesound says CC BY-NC sounds "should be excluded from commercial training" ([FAQ](https://freesound.org/help/faq/)) | [C] |
| **Non-drum parts we synthesise ourselves** | Supersaws, pads, plucks, leads, reese and sub-bass, **808s**, risers, noise sweeps, impacts, on random chord progressions we generate | Ours | [I] |
| **ccMixter a cappellas** | Vocals, so the model learns to reject voice | Per track. Only CC BY and CC0, with a manifest; no NC, no ND ([dig.ccmixter.org](http://dig.ccmixter.org/)). SA is a separate question: avoid it in run A | [C] |
| **E-GMD** | Real drummer on an electronic kit; acoustic-like drums for run B | CC BY 4.0, 444 h ([Magenta](https://magenta.tensorflow.org/datasets/e-gmd)). The download is large; check its size against the pod's 107 GB of free disk first | [C] |

**Excluded.** These are not commercial-training safe:

- **MUSDB18/-HQ:** "should not be used for any commercial purpose" ([Zenodo](https://zenodo.org/records/3338373)).
- **MoisesDB:** CC BY-NC-SA, "non-commercial research use only" ([GitHub](https://github.com/moises-ai/moises-db), [music.ai](https://music.ai/research/)).
- **MedleyDB**, which is NC-SA.
- **MTG-Jamendo:** NC research only. NVIDIA is being sued over exactly this (Jamendo v. NVIDIA, refiled 12 Oct 2026; allegations only).
- **DSD100 and Cambridge-MT:** educational terms; ML training is not addressed.
- **Splice:** bars use "as source or training material for ... artificial intelligence models" ([terms](https://www.splice.com/terms)).
- **Native Instruments:** EULA 3.1 bars AI training.
- **Loopmasters and Toontrack:** unread or reported to bar it.
- **99Sounds:** silent on AI and bars redistribution, so we skip it.
- **gilliaan's outputs:** forbidden by their author.

**Slakh2100** is CC BY 4.0, but it was rendered from Lakh MIDI, whose compositions are unlicensed. Its rendering libraries are also unnamed. It is left out of run A. Our own synths cover the same ground.

**Run A data size.**

- 600 rendered songs of 60 s each for training, plus 40 held out for validation, each with different random seeds, kits and patches.
- About 53 MB per song: 5 files (drums, synth, bass, vocals, mixture) of 10.6 MB each, at 60 s, stereo, 16-bit. That is **about 34 GB** in total, within the pod's 107 GB of free disk.
- Rendering takes about 0.5 h on the pod's 96 CPUs [I].

**Target definition, fixed before rendering.**

- "Drums" means kit hits, including the kick's attack and body up to about 150 ms.
- A pitched 808 or sub tail is **not** drums. It goes to the remainder, the way our product builds the melody stem (mix minus drums minus vocals).
- Without this rule, the loss would teach arbitrary splits [I].

### 3.3 Augmentations: the EDM shaping, rendered offline

MSST has no limiter, compressor or sidechain augmentation ([augmentations.md](https://github.com/ZFTurbo/Music-Source-Separation-Training/blob/main/docs/augmentations.md)) [R]. So we bake these into the rendered songs.

1. **Sidechain pumping.**
   - Every non-drum stem is ducked by an envelope keyed to the kick: depth 3 to 12 dB, release 80 to 250 ms, applied with probability 0.7.
   - The ducking is part of that stem, so the targets stay exact.
2. **Kick plus 808 layering.**
   - In 50% of songs an 808 or sub note sits on each kick, at -6 to +3 dB relative to the kick.
   - It is labelled as non-drum, per §3.2.
3. **Gain-linked mastering.**
   - Compute the gain envelope of a compressor and limiter on the *full mix*: 2 to 12 dB of gain reduction, the LimitAug idea.
   - Then multiply **every stem by that same envelope**. The stems still add up exactly to the loud mix, so the targets stay consistent.
   - Jeon et al. measured one model falling from 11.73 to 9.22 dB on heavily limited MUSDB [C via `METHOD-REVERSE.md` §2.2].
   - Clipping is non-linear and would break the sum, so run A leaves it out.
4. **Built-in MSST augmentation on drums.** Pitch ±5 semitones with p 0.33, 7-band EQ ±9 dB with p 0.25, as MSST's documented defaults [R].
   - Run A sets no random remixing across songs: dataset type 4, aligned. Mixing stems from different songs would break the sidechain timing, which is the very thing we teach.

### 3.4 Training configuration (MSST, our own YAML)

- **Model.** ep_17's model block unchanged (dim 384, depth 8, 62 bands, hop 441, chunk 485100), with `instruments: [drums, other]` and `target_instrument: drums`. That gives one output head, initialised from ep_17's head 0.
  - MSST's loader copies matching keys and skips the other three heads (`load_not_compatible_weights` in [model_utils.py](https://github.com/ZFTurbo/Music-Source-Separation-Training/blob/main/utils/model_utils.py)) [R].
  - Do **not** pass `--load_only_compatible_weights`, because it loads strictly and would fail [R].
  - gilliaan trained two heads. One head is the smaller change: the remainder is the "other" stem in our product anyway.
- **Optimiser.** Adam, lr **5e-6** (gilliaan's value, half of ep_17's 1e-5), EMA 0.999, AMP, `flash_attn: true`.
  - Batch 2 if it fits; otherwise batch 1 with `gradient_accumulation_steps: 2`, and `use_torch_checkpoint: true` if needed.
  - MSST's own table lists no batch size for 24 GB at this size, so measure it with `msst check --mode full` first [R].
- **Loss.** The internal L1 plus multi-resolution STFT loss, as both parents used. Penalty losses are left out of run A: MSST's default coefficient is 2e-5 and nobody has measured their effect [R].
- **Schedule.** 3000 steps per epoch, **at most 4 epochs (12,000 steps)**, patience 2.
  - Track `--metrics sdr bleedless fullness` and use `--metric_for_scheduler sdr` on the 40 held-out synthetic songs.
- **Checkpoint safety.** MSST loads the start checkpoint with `weights_only=False` ([train.py](https://github.com/ZFTurbo/Music-Source-Separation-Training/blob/main/train.py)). Load only the ep_17 file whose hash matches our current local copy.

### 3.5 GPU-hours and cost on an RTX A5000 at US$0.27/h (Secure)

**Throughput estimate** [I, from our own measurement; no published figure exists].

- In s11, ep_17 inference ran at 0.076 minutes per audio minute, about 4.56 s per minute [U].
  - At overlap 4, that is about 240 s of audio forward-passed in 4.56 s, or **about 53 s of audio per second**.
  - The s11 run's overlap setting is not recorded in the tables. If it was 2, the throughput is half, and steps take twice as long: that is the top of the range below.
- A training step costs about 3 forward passes (forward plus backward), and loss, optimiser and EMA overhead add about 1.5×. That gives about 12 s of audio per second, or about 9 s/s with gradient checkpointing.
- One step is batch 2 × 11.0 s = 22 s of audio, so **about 2.5 s per step**, uncertain by a factor of 2 (1.25 to 5 s).

| Item | Hours |
|---|---|
| Pod start, model and code setup, `msst check --mode full`, head-order check | 0.4 |
| Rendering 640 songs | 0.5 |
| Training: 12,000 steps × 2.5 s | **8.3** |
| Validation: 4 passes over 40 songs | 0.2 |
| Separate the held-out windows; save stems for the judge | 0.2 |
| **Run A total** | **9.6 h × US$0.27 = US$2.59** |
| Range if the speed is off by ×2 either way | 5.4 to 18 h, US$1.46 to US$4.86 |
| **Hard ceiling, enforced by pod self-termination** | **US$6** |

**Run B** (metal and world/funk, §3.7) is about the same size, **about US$2.60 (US$1.50 to US$4.90)**, with the same US$6 ceiling.

**Total if both run: about 19 GPU-hours, about US$5.20, at most US$12.** The judge and listening run locally at no cost.

### 3.6 Stop rule and promotion gate, declared before training

1. **Gate 0** (§3.0) must pass first. It costs nothing.
2. **Pre-flight**, at most US$0.30.
   - Load ep_17 into the one-head config and separate 3 validation songs. The drums SDR must match the 4-stem ep_17 within 0.05 dB, which proves head 0 is drums.
   - If a step takes more than 5 s, stop and re-quote the cost before going on.
3. **During the run.**
   - After 2 epochs without a rise in validation SDR, stop.
   - Also stop if validation bleedless falls by more than 2 points: the model is getting fuller at the price of leaking.
4. **Gate 2: promotion, and the condition for any second run.** The fine-tuned model is tested against ep_17 on the held-out windows from §3.0. The vocals model and the cascade are the same for both.
   - Scoring uses the PR #220 judge as in Gate 0 step 0: `score_full`, `loop_safe_db`, independent refs, and truth mode on the 40 synthetic held-out songs.
   - Every leak gain must show on the loop-safe reading with independent refs, not only the tonal-safe one.

   All of these must hold:
   - median EDM judge change at least **+0.5**;
   - at least **7 of 8** EDM windows better. A one-sided sign test gives p ≈ 0.035 at 7 of 8;
   - median melody in drums on EDM at least **6 dB lower**;
   - guardrail: no metal, world/funk or other launch window falls by more than **0.2**;
   - guardrail: drums SDR on the 40 held-out synthetic songs no lower than ep_17's;
   - the **owner listens to at least 3 EDM windows and approves**. His ear outranks the score.
5. **If Gate 2 fails:** stop. There is no second run. Write the result into `docs/PROGRESS.md` with the leak table.
6. **If Gate 2 passes:** run B goes ahead only after a new owner approval and a confirmed budget.

### 3.7 Run B: metal and world/funk

**Metal: guitar in drums.**

- **Data.** Acoustic-style drums: E-GMD (CC BY 4.0), or our own kit renders driven by Groove MIDI. Over them, high-gain rhythm guitar that we synthesise ourselves:
  - Karplus-Strong or wavetable DI tracks;
  - amp simulation, palm-mute envelopes, double-tracked and panned hard left and right;
  - dense double-kick and crash patterns.
- **Augmentation.** Gain-linked limiting at 6 to 12 dB, and pitch-shifted drop tunings on the guitar.
- **Prediction: 0.0 (-0.3 to +0.3).**
  - No recipe among 93 moved this leak below -27 dB, and nothing in gilliaan's method targets it [U].
  - Synthetic guitar may be too clean to teach the real confusion [I].
  - Run B for metal is the **least** promising part of this plan.

**World/funk: vocals in drums.** This is the only world/funk leak a drums model owns.

- **Data.** Rhythmic and percussive a cappellas (CC BY or CC0 from ccMixter and Freesound), layered with hand percussion: CC0 one-shots and our own synthesised congas, shakers and claps.
- **The other two world/funk leaks** (vocals in melody, drums in vocals) need a **vocals** fine-tune instead. Candidate bases are Kim Mel-RoFormer (`mit` tag on HF) or SYH Mel big v1 (`mit` tag) [U, licence tags from s11]; their training data is not stated.
- **Not costed here.** We know of no clean vocal data large enough to make it worth trying [I].
- **Prediction: +0.1 (-0.3 to +0.4)** on world/funk.

### 3.8 Predicted gain per genre

| Genre | Today, best usable recipe [U] | Predicted change after run A: mid (80% interval) [I] | After run B [I] |
|---|---|---|---|
| EDM, s30 alone | 6.7 to 6.9 | +0.4 (-0.3 to +1.8) | same |
| EDM, new set of 8 or more windows | unknown until Gate 0 | **+0.2 (-0.3 to +0.8)** | same |
| Metal | 7.0 | 0.0 (-0.2 to +0.2) | **0.0 (-0.3 to +0.3)** |
| World/funk | 7.7 | 0.0 (-0.2 to +0.3) | **+0.1 (-0.3 to +0.4)** |
| Pop, hip-hop, R&B, Latin | 9.2 to 9.6 | 0.0 (-0.2 to +0.1) | same |

**How these were sized.** These are judgement priors, not derived from any formula.

- **The anchor.** The only anchor is gilliaan's +2.2 on one window, read by the old judge. It depends on the -90 readings (§2), which may be subtraction nulling. So the true anchor may be **zero**.
- **The rest of the evidence.** On the four MUSDB EDM clips his judge gain is zero, and our data and base are both weaker than his presumed ones. So the central estimates sit close to zero, with intervals that allow a real but small effect.
- **The Gate 2 bar.**
  - **Where it sits.** At +0.5, the bar is above the +0.2 EDM prediction on purpose. That is the smallest change we would count as real: same-recipe EDM scores already vary 6.7 to 6.9 between vocals models, and the old judge's MUSDB gain for the winning recipe was +0.08.
  - **Expected result: stop.** We therefore expect run A to stop at Gate 2.
  - **What the money buys.** The US$2.60 tests whether licence-clean synthetic EDM data moves the drum boundary at all. It is not expected to deliver a shipped gain.

The judge itself scores 9.07 on true stems, so no recipe can show much above 9. **None of these predictions is a guarantee, and the owner's no-guarantee rule (DJAI-182) still applies.**

## 4. Legal: can a model fine-tuned on research-only data be used commercially?

This is research, not legal advice; a lawyer should confirm before launch. The full source notes are kept outside Git.

**The honest answer: nobody knows yet, and the risk is real.**

- **No court has decided** whether a non-commercial dataset licence binds weights trained on that data. Two routes to liability exist:
  - **contract/licence**: use outside the terms someone accepted;
  - **copyright**: the copies made during training.
- A fair-use or text-and-data-mining defence answers the copyright route only.
- Creative Commons says NC turns on whether a use is "primarily intended for or directed toward commercial advantage" ([CC FAQ](https://creativecommons.org/faq/)). A paid separation service is commercial.
- **Live test case.** Jamendo v. NVIDIA (N.D. Cal., refiled 12 Oct 2026) pleads that NVIDIA trained on the non-commercial MTG-Jamendo set. The claims are copyright, contract and unjust enrichment ([summary](https://www.aimusicpreneur.com/ai-music-news/jamendo-refiles-nvidia-ai-training-lawsuit-october-2026/)). Nothing has been ruled.
- **US.** Bartz v. Anthropic and Kadrey v. Meta (June 2025) found fair use for book training, narrowly. Bartz excluded pirated acquisition.
  - The Third Circuit affirmed *no* fair use in Thomson Reuters v. Ross (29 Sep 2026). That case concerned a commercial, non-generative product that competes with its source, which is closer to a separation service ([summary](https://www.plagiarismtoday.com/2026/10/01/understanding-the-reuters-ross-ai-ruling/)).
  - We read secondary summaries, not the opinions.
- **EU.** Article 3 of the DSM Directive (research text and data mining) covers research organisations only. Article 4 allows commercial text and data mining **unless rights are reserved**, and a non-commercial term counts as such a reservation ([EUR-Lex 2019/790](https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32019L0790)).
  - The AI Act's general-purpose-model duties are unlikely to reach a narrow separation model (our reading of the Commission guidelines; [Mayer Brown](https://www.mayerbrown.com/en/insights/publications/2025/08/eu-ai-act-news-rules-on-general-purpose-ai-start-applying-guidelines-and-template-for-summary-of-training-data-finalized)).
- **UK.** Section 29A CDPA allows text and data mining for non-commercial research only. In March 2026 the government declined to add an opt-out exception ([Mondaq](https://www.mondaq.com/uk/new-technology/1762774/uk-government-report-on-copyright-and-ai-concludes-more-evidence-is-needed-although-s93-cdpa-could-go)).

**What that means for ep_17, Mega53 and our fine-tune.**

1. **ep_17 was trained only on MUSDB18-HQ**, whose terms say "educational purposes only". Its weights carry **no stated licence**: MIT is the code licence, and whether it extends to release assets is not stated.
   - Mega53 states neither its data nor a licence.
   - So "MIT" does not clear either base's data lineage.
   - If non-commercial terms ever attach to derived weights, any fine-tune of ep_17 inherits that. Fine-tuning does not clean it.
2. The trainer of ep_17 accepted MUSDB's terms; we did not. **Our** exposure is as a downstream user of weights, the position the owner already accepted for the launch set (`METHOD-REVERSE.md` §4). Our fine-tune adds no new non-commercial act **as long as our own training data is clean**. That is why §3.2 excludes every non-commercial and educational dataset.
3. **Evaluation on MUSDB** for a commercial product is itself arguably a commercial use of an educational-only dataset. This plan does not need MUSDB: Gate 2 uses our synthetic held-out set (exact truth) and the judge on our own windows (no truth needed).
   - Decided on 9 November 2026 (DJAI-212): MUSDB is not used for evaluation either.
4. **The clean way out costs real money.** Training from scratch on cleared data, or licensing stems or weights whose author documents licensed data, is the only way to remove the inherited risk.
   - gilliaan says the same of his own field: "you'll have to train it yourself or license it" (his reply on HF discussion #1).

## 5. What is not known

- **gilliaan's drums run:** data (genres, hours, sources), steps actually run, GPU, time, and whether the shipped YAML matches the run. We also have not checked whether "fine tune of the SW" are his own words or the guide's paraphrase [NP].
- **becruily Deux:** base checkpoint, data, augmentation, GPU and time [NP].
- **SW:** its training data and a primary licence statement [NP].
- **Mega53:** its data and licence [NP].
- **The real training speed of ep_17 on an A5000.** No published figure exists; ours is derived from our inference speed, ×2 uncertain.
- **Whether synthetic EDM transfers to real masters.** Slakh-style synthetic data has lowered real-music scores in at least one study (figures unverified). No study tests limiter, sidechain or 808 augmentation for drums.
- **Whether the s30 -90 dB readings are real.** -90 is the old judge's floor. It may be subtraction nulling between complementary stems (§2). It has not been re-scored with the PR #220 judge, and nobody has listened.
- **The genre-wide EDM effect of gilliaan, or of anything like it.** It is unknown until Gate 0 provides 8 or more EDM windows.
- **Unread primary texts:** Cambridge-MT terms (HTTP 403), Loopmasters terms, the court opinions themselves (secondary summaries only), and whether MIT on the MSST repo covers released weights.

## 6. Decisions for the owner

1. Approve Gate 0. It is free:
   - first, the s30 re-score with the PR #220 judge, and whether gilliaan's weights may be re-run for that internal measurement;
   - then, pick at least 8 EDM, 5 metal and 5 world/funk evaluation windows.
2. If Gate 0 says train: approve run A with a **US$6 ceiling**.
3. ~~Decide whether MUSDB may still be used for evaluation~~ Decided (DJAI-212): no.
4. Accept or reject the inherited ep_17 lineage for a fine-tune (§4, point 1), or fund the clean route instead (§4, point 4).

## Sources read for this document

**Our measurements**

- s11 per-window judge leaks and per-clip SDR: `docs/stems-lab/s11/results.json` on PR #204.

**Model configs and cards**

- gilliaan drums YAML, README, LICENSE and HF discussion #1 (read with curl on 9 Nov 2026).
- becruily Deux README and YAML.
- SW YAML mirror.

**Community and research sources**

- deton24 guide (Google Doc export, rev. 08.11.26).
- X-LANCE paper (arXiv 2602.09042).

**MSST toolkit** (main branch, 9 Nov 2026)

- `train.py`, `utils/model_utils.py`, `utils/settings.py`, `utils/dataset.py`, `utils/losses.py`.
- `docs/augmentations.md`, `docs/dataset_types.md`, `docs/LoRA.md`, `docs/bs_roformer_info.md`, `docs/pretrained_models.md`.
- Releases v1.0.12 and v1.0.21.

**Dataset terms**

- Zenodo MUSDB18-HQ, MoisesDB on GitHub and music.ai, Slakh on Zenodo, Magenta E-GMD and Groove, the FMA GitHub, MTG-Jamendo on GitHub, the Freesound FAQ, Splice terms, the Native Instruments EULA, and the 99Sounds licence.

**Law** (all linked in §4)

- CC FAQ, EUR-Lex 2019/790, and secondary summaries of Bartz, Kadrey, Ross, Jamendo v. NVIDIA, Kneschke v. LAION, and the March 2026 UK report.
