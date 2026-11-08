# Stem models: what exists, who made it, what it does on our songs

Written 5 November 2026. The owner decided not to pay for training with no guaranteed result, and on the same day settled the question of outside models: use the numbers of already-trained models and build on top. Nothing here trained anything or spent anything. Companion to `docs/STEM-SEPARATION-STUDY.md` on branch `claude/own-stems-20261105`, which explains the science.

**Marks.** [M] measured by a party other than the checkpoint's maker. [U] measured by us, here, on our songs. [C] claimed by the maker or uploader. NOT VERIFIED: we tried and could not confirm. "Multisong" is the MVSEP quality checker. It computes the score from uploaded output, and the label on an entry is the submitter's word. ZFTurbo publishes there, so it isn't arm's-length for his own models. Bleedless and fullness are its leak and fullness numbers. Higher bleedless means less of other stems inside this one. We didn't read its formal definition.

## 8 November 2026: every downloadable model against real stems (DJAI-195)

<!-- STEMLAB-RESULTS -->

### How it was measured

- **Truth.** [MUSDB18-HQ](https://zenodo.org/records/3338373), downloaded from Zenodo (MD5 `12d4f2ec…63103` matched). Its licence is `other-nc`: academic and research use only. It isn't committed, uploaded or kept on the pod. The local copy is in `DJAI-lean/datasets/musdb18hq/`. Only the 50-track **test split** was used, so the models trained on MUSDB18 never saw these tracks. Community models don't say what they trained on, and some may have seen them; a high score from an undisclosed-data model could be memory.
- **MoisesDB was not used.** Its download page asks for full name, e-mail, organisation and a justification. That is a personal-data form, and filling it is the owner's step. With it, the per-genre counts below would be much better.
- **Genres.** These are SigSep's own labels from [`tracklist.csv`](https://github.com/sigsep/website/blob/HEAD/content/datasets/assets/tracklist.csv). The test split has Electronic 4, Heavy Metal 4, Rap 3, Reggae 2, Rock 1 and Pop/Rock 36. **It has no R&B, no Latin or reggaeton, and nothing labelled World.** Reggae stands in for Latin: it is a different genre and is flagged as such. World/funk is our reading of three tracks labelled Pop/Rock: Tamil, Irish-language and funk. Pop/ballad is the three Pop/Rock tracks with the quietest drums in their window, a rule fixed before any model ran. Twenty tracks in all (`tools/stemlab/clips.py`).
- **Windows.** One 30 s window per track, picked on the truth stems before any separation: the window whose quietest stem is loudest, so no stem is silent and SDR stays defined. Our own seven 60 s song windows (Arabic out) come from the draft release, as in every earlier table. Those have no truth, so they get the judge only.
- **SDR.** Global SDR over the clip, both channels: 10·log10(Σs² / Σ(s−ŝ)²). This is the MDX/MVSEP "uSDR", not museval's frame-median SDR, so these numbers are a little different from SiSEC tables. SI-SDR is stored alongside. "Instrumental" is scored against drums + bass + other. Melody, our remainder stem, is scored against bass + other.
- **Judge.** `ears/stemcheck` was not changed and gets no word timings. It runs on stems_local's own cleanup (tonal cut and de-echo on drums), with melody as mix minus drums minus vocals, which is how the product builds them. A drums model is judged with Mega53's vocals, and a vocals model with ep_17's drums, so one stem changes at a time against today's launch set.
- **Models.** Every runnable checkpoint goes through ZFTurbo's MSST at commit `ab30c8d8`, each at **its own config's** chunk size, overlap, batch size and sample rate. Those settings are recorded per model in the results. The catalogue `tools/stemlab/models.json` lists 133 runnable entries and 86 that MSST cannot run (UVR MDX-Net ONNX, VR-arch, Demucs v1–v3, HiDolen safetensors), each with its licence exactly as written at the source. 48 separators and 3 post-models were scheduled in priority order.
- **Loading.** Every checkpoint was loaded with torch's `weights_only` loader. A class it refuses (Demucs's model class, OmegaConf objects in Apollo) is replaced by an inert stand-in that holds data and runs nothing. Each stand-in is listed per model. Checkpoint SHA-256s were checked where the source publishes one.
- **Combinations, picked by numbers only.** The top 3 per stem by mean SDR on the MUSDB clips were fed to the combinations. (a) Routing: per genre and stem, the model best on the *other* clips of that genre, scored on the held-out clip (leave one out). (b) Averaging ensembles of the top 2 and top 3. (c) Band mixes: below 150 Hz or 300 Hz from one top-3 model, above it from another. (d) Cascades, after the landscape research: the top drums and bass models run again on mix minus the best vocals, and the best drums model also on mix minus vocals minus bass. (e) Post-models (bleed suppressor, denoise-debleed, Apollo) on the best stem they're made for. The judge then ran a matrix of the best drums sources × the best vocals sources, plus each genre's routed pair.
- **Compute.** A RunPod Secure Cloud A5000, or its 20 GB sibling the A4500 when no A5000 is in stock. Started by `tools/stemlab/driver.py`, which is `tools/qa/gpu_test/driver.py` with its safety rules unchanged: no GitHub token on the pod, a throwaway SSH key, self-deletion, and cleanup by name. A hard US$3.00 cap from the balance read before the run (US$14.8368). Only the MUSDB clips and our test songs went to the pod. Numbers came back, no audio.

## 5 November 2026: the short answer

**The best set among models with a stated licence is what we already run, minus the vocal blend, with the data caveats in the risk table below. Nothing we were allowed to measure beat it clearly.** One setting changed in `stems_local.py`: `vocal_blend` from 0.25 to 0. No new model, no new licence, no added time.

| Stem | Launch set | Trained by |
|---|---|---|
| Drums | BS-Roformer 4-stem ep_17 | ZFTurbo |
| Vocals | Mega53 alone | ZFTurbo / MVSEP |
| Bass | Mega53 | ZFTurbo / MVSEP |
| Melody | Mix minus drums minus vocals | Ours |

| Window, judge score | Before | After |
|---|---|---|
| EDM | 6.1 | **6.7** |
| Metal | 7.0 | 7.0 |
| Funk/world | 6.7 | 7.0 |
| Pop ballad | 9.3 | 9.1 |
| Rap | 9.4 | 9.6 |
| R&B | 9.6 | 9.6 |
| Reggaeton | 9.4 | 9.4 |
| Mean of 7 | 8.21 | 8.34 |

- **What that costs:** known-stem vocals 19.9 to 19.5 dB, melody 17.8 to 17.5 dB, on a synthetic voice. The ballad drops 0.2. No verdict changes: EDM and metal still read REVISE. The judge reads leak and not overall fidelity, so this trade favours what the judge can see. **Nobody has listened to it, and the owner's ear outranks the judge.**
- **Drums:** three other families. None raised the EDM and metal scores together. EDM's melody-in-drums improved with SCNet (-34 against -25 dB) while vocals in drums and drums in melody got worse. On metal, melody in drums stays at -24 to -25 dB for every drum model that ran it cleanly. No swap we can use fixes that.
- **Vocals:** Mel-Band Roformer alone reads 8.40 against Mega53's 8.34. It adds a third model, an estimated 40-50% more CPU time and 913 MB for 0.06, so it stays an owner option.
- **Combining:** no blend beat a single model on the three hard windows. Taking the smaller value of two drum models per spectrogram cell added nothing either. We stopped there, as instructed: more candidates and more combinations weren't improving results.
- **The judge wasn't touched.**

## Does every company train its own, or do they license or use open models?

**No. All three routes exist, and the largest group says nothing.** 42 products counted, classified by us from what we could read. Web reading only, many pages through an extraction tool, and installed apps' acknowledgement screens couldn't be read, so "unknown" means not found here, not proof of anything.

| Route | Count | Who |
|---|---|---|
| Vendor silent or unknown | 16 | Logic Pro, rekordbox, FL Studio, CapCut, Fadr, RipX, Cubase, Bitwig, DaVinci Resolve, BandLab, Spotify, YouTube, Udio, Klangio, Songstems, Studio One's native engine |
| Open models | 11 | Audacity's Intel plugin (Demucs), StemRoller (Demucs), Ultimate Vocal Remover and its wrappers, StemSplit (HTDemucs), hosted Demucs on Replicate and fal, Vocali.se, Splitter.ai (Spleeter), Acapella-extractor (Spleeter), Stems (directory listing only, weak) |
| Clearly in-house | 5 | Moises, LALAL.AI, AudioShake, Deezer, Serato (weak: the press report and the vendor's page don't agree on the wording) |
| Mixed or conflicted | 5 | iZotope RX, SpectraLayers, VirtualDJ, Algoriddim djay, MVSEP |
| Licensed from another vendor | 4 | Ableton Live 12.3 from Music AI, Traktor from iZotope (same group), Acon Remix from HANCE, SoundCloud through Moises |
| Regenerates rather than separates | 1 | Suno |

The evidence worth reading first:

- **Licensed, stated by the buyer:** [Ableton](https://www.ableton.com/en/stem-separation-in-ableton-live/) says Live's stems run algorithms from Music AI, the makers of Moises. [Native Instruments](https://native-instruments.com/en/press-area/djing/traktor-pro-4) says Traktor uses iZotope's RX technology.
- **Open models, stated by the vendor:** [Intel's Audacity plugin](https://github.com/intel/openvino-plugins-ai-audacity) runs Demucs v4. [Splitter.ai](https://splitter.ai) says it is based on Spleeter.
- **Started open, then built their own:** [Moises](https://music.ai/case-studies/education/moises-uses-music-ai-to-empower-millions/) says it launched on Spleeter and now trains in-house. [Steinberg's developer](https://forums.steinberg.net/t/unmix-feature/154044) said on its forum that SpectraLayers 7-era unmixing was based on Deezer's Spleeter training and that other processes were trained in-house. Deezer's [README](https://github.com/deezer/spleeter) lists iZotope RX 8, SpectraLayers 7, Acoustica 7, VirtualDJ and Algoriddim as users; that list is undated.
- **Training data:** only [Moises](https://thenextweb.com/news/ai-app-moises-separates-instruments-from-songs-drumming) and [AudioShake](https://www.audioshake.ai/products/data-services) say their separation data is licensed. Both are vendor statements, neither names licensors, and we found no independent audit of any vendor. Universal, Warner and Disney are AudioShake's customers on what we read, not shown licensors of its training data.
- **Four things we expected and could not support:** FL Studio stating that it uses Demucs (staff [declined to answer](https://forum.image-line.com/viewtopic.php?p=1892056)); AudioShake and SoundCloud (SoundCloud's deal is with Moises); Algoriddim clearly on its own model ([CDM](https://cdm.link/?p=98852) reports early Spleeter use, our study found AudioShake's page naming itself as supplier, and nothing states the current engine); AudioShake's label deals being training licences.

**On the training-data question for open weights.** No commercial vendor we read addresses MUSDB directly. The clearest statement is the Demucs author's, in a [README change of 26 October 2026](https://github.com/adefossez/demucs/commit/829d2189): the licence of the weights is "not clear", and he says he can't grant one. Many wrappers run those weights anyway. We found no lawsuit or takedown aimed at a separation model or dataset (dockets not searched), and no court, regulator or law firm deciding whether non-commercial dataset terms carry into a model. The nearest cases concern copyright in generative models and point different ways: [Getty v Stability](https://www.williamfry.com/?p=158350) (UK, weights held not to be infringing copies; permission to appeal granted, outcome not found) and [GEMA v OpenAI](https://cm.twobirds.com/en/insights/2025/landmark-ruling-of-the-munich-regional-court-(gema-v-openai)-on-copyright-and-ai-training) (Munich, memorisation is reproduction, not final). Treat the question as open.

**Patent.** [US12542148B2](https://patents.google.com/patent/US12542148B2/en), band-split transformers, assignee Lemon Inc. after ByteDance, granted 3 February 2026, expiry shown as 2044 (Google's status is its assumption). Claim 1 as summarised by Google's text: band split, per-band MLPs, interleaved time and frequency transformers, complex mask, inverse STFT. We found no enforcement and no licensing programme. Whether it reaches any given model is a question for a patent attorney.

## How the best separators work, from reading their code

All of this was read at pinned commit `f0b52773` of [ZFTurbo's training repo](https://github.com/ZFTurbo/Music-Source-Separation-Training) (MIT) or in our vendored copy. All of them take a complex spectrogram and return one spectrogram per stem. What differs is where they spend parameters.

| | BS-Roformer | Mel-Band Roformer | SCNet | BS Conformer |
|---|---|---|---|---|
| Frequency split | Fixed hand-set bands, finer at the bottom | Overlapping mel bands; overlapping masks averaged | Three regions, each downsampled by its own stride | Same as BS-Roformer |
| Modelling | Alternating time and frequency attention | Same | BiLSTM along frequency then time, FFT along time on alternate layers | Same alternation, with a convolution inside each block |
| Output | Complex mask per band, multiplied on the mix | Same | **Direct complex output**: nothing forces it to be a function of the mix | Complex mask |
| STFT in the configs we ran | 2048 / 441 (ep_17, 10 ms hop), 2048 / 512 (Mega53) | 2048 / 441 | 4096 / 1024 (23 ms hop) | 2048 / 512 |

Published numbers show a pattern the owner's complaints fit: on Multisong drums, SCNet variants score fuller and leakier (bleedless 23-26), BS-Roformer and BS Conformer cleaner and thinner (bleedless 37-38) [M, C]. That's a general leak number and nothing in it tests melody in drums.

Two more findings from reading files, for anyone integrating these:

- Mega53's author says its stems [don't sum to the mix](https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/tag/v1.0.21). Ours always do, because melody is the remainder.
- `huge_scnet_4stems_bleedless.ckpt` is a training checkpoint holding `bitsandbytes` and scheduler objects, so `weights_only=True` refuses it. We read it with the stock safe loader and inert stand-ins for those objects, nothing from them was imported or run, and we used the model tensors only.

## The models

One row per checkpoint that matters. The full census (659 Hugging Face weight files, 41 ZFTurbo release assets, with bytes, hash and tag) is in the working notes and isn't committed. Licences are as written at the source. "Tag" means a Hugging Face metadata label by the uploader, which is the thinnest kind of statement: for identical Demucs weights we found `mit`, `cc-by-nc-4.0` and `creativeml-openrail-m` on different re-uploads, so a re-uploader's tag proves nothing. Code licences: lucidrains BS-RoFormer MIT, ZFTurbo repo MIT, SCNet official MIT, Demucs MIT.

### Drums-capable (4 or more stems)

| Checkpoint | Maker | Multisong drums SDR / bleedless | Vocals SDR | Bytes | Weights licence as written | Training data |
|---|---|---|---|---|---|---|
| [BS-Roformer ep_17](https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/tag/v1.0.12) (in use) | ZFTurbo | 11.29 / 37.28 [M] | 9.19 | 527,385,512 | MIT, [author's statement for this file](https://github.com/ZFTurbo/Music-Source-Separation-Training/issues/254), as-is | MUSDB18-HQ |
| [Mega53](https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/tag/v1.0.21) (in use) | ZFTurbo / MVSEP | NOT VERIFIED, no entry found | NOT VERIFIED | 1,368,919,887 | MIT, [author's statement](https://github.com/ZFTurbo/Music-Source-Separation-Training/issues/245). He doesn't hold copyright in all the audio; commercial use at your own risk | Undisclosed; question open in #255 |
| [Huge-SCNet bleedless](https://huggingface.co/Aname-Tommy/Huge-SCNet-4stems) | Aname-Tommy | 11.82 / 25.61 [M, label maps via a re-upload's filename] | 9.58 | 395,602,493 | `apache-2.0` tag by uploader; README is only that tag | Undisclosed, starting checkpoint undisclosed |
| [SCNet XL IHF](https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/tag/v1.0.15) | ZFTurbo | 11.58 / 24.45 [M] | 9.69 | 214,063,778 | Repo MIT; general "same answer" only, specific requests #262, #264 unanswered | MUSDB18 |
| [BS Conformer](https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/tag/v1.0.18) | ZFTurbo | 10.74 / 37.62 [C] | 8.76 [M] | 149,464,276 | Repo MIT; general statement only | MUSDB18-HQ |
| [Mini-BS-RoFormer V2.5](https://huggingface.co/HiDolen/Mini-BS-RoFormer-V2.5-46.2M) | HiDolen | 10.48 on MUSDB val [C] | 10.97 val [C] | 92,409,096 | `mit` tag by maker | MUSDB18-HQ |
| [SYH 4-stem FT](https://huggingface.co/SYH99999/bs_roformer_4stems_ft) | SYH99999 | 9.25 / 33.43 [M, uncertain label] | 8.11 | 527,245,586 | `apache-2.0` tag | Undisclosed |
| [htdemucs_ft](https://github.com/adefossez/demucs) | Meta, Défossez | 11.24-11.41 [M] | 8.33 | 84,141,271 per stem | Author: "The license of the weights is not clear" | MUSDB-HQ + 800 songs |
| [htdemucs](https://github.com/adefossez/demucs) | same | 10.89 [M] | 8.25 | 84,141,911 | same | same |
| [htdemucs_6s](https://github.com/adefossez/demucs) | same | 10.22 [C] | 8.05 | 54,996,327 | Author: likely CC non-commercial | Meta internal |
| [Open-Unmix umxhq](https://zenodo.org/records/3370489) | SigSep | 6.04 [C] | 6.25 | 35,637,796 x 4 | MIT on Zenodo | MUSDB18-HQ |
| [X-UMX-HQ](https://zenodo.org/records/4740378) | Sony / Asteroid | 6.47 [C] | 6.61 | 142,537,840 | CC BY 4.0 on Zenodo | MUSDB18-HQ |
| [Open-Unmix umxl](https://zenodo.org/records/5069601) | SigSep | 7.15 [C] | 7.21 | 113,101,348 x 4 | CC BY-NC-SA 4.0 | Private |
| [Spleeter 4 stems](https://github.com/deezer/spleeter) | Deezer | 6.89 [M] | 5.69 | 146,308,147 | [Paper](https://github.com/deezer/spleeter/blob/master/paper.md) says MIT for models, current README says code only; issues 898, 957 unanswered | Private |
| [Masked SCNet XL IHF](https://github.com/ZFTurbo/Music-Source-Separation-Training/releases) | ZFTurbo | 11.29 / 23.36 [M] | 9.33 | 214,143,287 | Repo MIT; general only | MUSDB18 |
| [Aname Mel-Band 4-stem](https://huggingface.co/Aname-Tommy/melbandroformer4stems) | Aname-Tommy | 9.72 / 30.77 [M] | | 3,764,030,874 (over the limit) | `apache-2.0` tag | Undisclosed |

### Vocals only

| Checkpoint | Maker | Multisong vocals SDR / bleedless | Bytes | Weights licence as written | Data |
|---|---|---|---|---|---|
| [MelBandRoformer](https://huggingface.co/KimberleyJSN/melbandroformer) | KimberleyJSN | 10.98 / 36.99 [M] | 913,106,900 | `mit` tag by maker; code repo has no licence file | Undisclosed |
| [Big SYH FT V1](https://huggingface.co/SYH99999/MelBandRoformerBigSYHFTV1Fast) | SYH99999 | 10.91 / 36.26 [M] | 1,479,738,496 | `mit` tag | Undisclosed |
| [Duality v1](https://huggingface.co/Aname-Tommy/Mel-Band-Roformer_Duality) | Aname-Tommy | 10.83 / 33.79 [M] | 913,043,907 | `apache-2.0` tag | Undisclosed |
| [BS PolarFormer](https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/tag/v1.0.20) | ZFTurbo | 10.93 / 36.29 [M] | 102,410,301 | Repo MIT; general only; DJ-app question #259 unanswered | Undisclosed |
| [ResUNet143 vocals](https://zenodo.org/records/5804160) | ByteDance | 8.7 MUSDB [C] | 414,046,363 | CC BY 4.0 on Zenodo | MUSDB18 |

### Refused here

| Model | Why |
|---|---|
| **BS-Roformer SW** | No licence at its host ([`unknown`](https://huggingface.co/enerjazzer/BS-ROFO-SW-Fixed)), `mit` on other re-uploads, and an unverified claim of Apple origin. Owner's rule. Not measured and not recommended. Drums 14.11 [M] on Multisong, for context only |
| gilliaan drums, xlance drums | A community guide says both derive from SW. gilliaan's own tag is CC BY-NC-SA |
| unwa Leap and HyperACE, becruily vocals, GaboxR67, viperx ep_317 | Vocals 10.8-11.8 [M], licence absent at source |
| becruily deux, delimit | CC BY-NC 4.0 |
| anvuew BS-RoFormer ft1 | 11.47 [M], GPL-3.0 tag. Not permissive, and how GPL applies to weights in a closed product isn't settled here |
| MDX23C InstVoc HQ, UVR Voc_FT, Kim Vocal 2 | 9.7-10.2 [M]. No licence file; UVR's README only asks for credit under MIT. Data undisclosed |
| LarsNet | CC BY-NC 4.0, and a kit-piece splitter, not a drums extractor. Same for DrumSep (v1 and v2 tagged MIT, v1 data undocumented) |
| Banquet, BandIt | CC BY-NC-SA, CC BY-NC weights |
| SAM Audio | Needs a gated account, so not tried (no sign-ups). Custom licence |
| Moises-Light | Paper only, [no released weights found](https://arxiv.org/abs/2510.06785) |

## What was measured, per genre

**Method.** One model at a time on this PC's CPU, 7 threads, using `stems_local`'s own `overlap_add`, tonal cut and de-echo. 60 s windows from `stemlab/s9/final/windows.json`, Arabic left out by owner decision. `ears.stemcheck` unchanged. Hard windows first (EDM, metal, funk/world); only the recipes that beat today's went on to the other four. The rebuild reproduces today's published scores exactly on all seven windows. Window scores read lower than full songs, so treat them as relative.

**Known-stem bench.** `tools/qa/stembench`, songs 0 and 1: CC0 drums, synthesised everything else, and a formant synth instead of a real voice. Separators find it easier than real songs. It reads fidelity, which the judge doesn't.

**Not used, on purpose.** BS-Roformer SW and MVSEP stems (SW per `docs/stems-lab/BUILD-REPORT.md`) were not measured or compared. The older `chimera` test wasn't used because its vocals and melody came from MVSEP. **One leftover:** word timings for windows 05, 14 and 18 came from speech recognition run on MVSEP vocals, as in the existing baseline. Timings only, no audio. Every recipe scored the same with word timings removed, so no ranking depends on them.

### Judge score per window [U]

Vocal recipes below all use ep_17 drums. Drum recipes all use Mel-Band vocals alone.

| Window | Before: 75% Mega53 + 25% ep_17 | **After: Mega53 alone** | Mel-Band alone | 75% Mel-Band + 25% ep_17 | 50% Mel-Band + 50% Mega53 | SCNet XL vocals | Huge-SCNet vocals |
|---|---|---|---|---|---|---|---|
| EDM (30) | 6.1 | **6.7** | 6.7 | 6.2 | 6.7 | 6.7 | 6.3 |
| Metal (26) | 7.0 | **7.0** | 7.1 | 7.0 | 7.0 | 6.6 | 6.7 |
| Funk/world (25) | 6.7 | **7.0** | 7.2 | 6.9 | 6.1 | 6.2 | 5.9 |
| Pop ballad (05) | 9.3 | **9.1** | 9.1 | | | | |
| Rap (14) | 9.4 | **9.6** | 9.6 | | | | |
| R&B (18) | 9.6 | **9.6** | 9.6 | | | | |
| Reggaeton (28) | 9.4 | **9.4** | 9.5 | | | | |
| Mean of 7 | 8.21 | **8.34** | 8.40 | | | | |

| Window | ep_17 drums | SCNet XL drums | Huge-SCNet drums | BS Conformer drums | Smaller of ep_17 and SCNet XL per cell |
|---|---|---|---|---|---|
| EDM (30) | 6.7 | 6.1 | 5.0 | 6.8 | 6.6 |
| Metal (26) | 7.1 | 6.6 | 6.6 | 4.0 | 6.7 |
| Funk/world (25) | 7.2 | 6.7 | 6.4 | not run | 6.6 |

The BS Conformer's metal result is an outlier we did not explain: melody in drums read -8 dB and the judge's `misaligned` finding fired. Its config names one option, `sage_attention: false`, that the code at our pinned commit doesn't have, and we dropped that key. So its 4.0 may not represent the model. It was already behind on the bench, so we did not chase it. On EDM it is the only drum model that lowered both drum leaks, for 0.1 on the score.

### Leak in dB re the stem, lower is better [U]

| Window, recipe | Vocals in drums | Melody in drums | Vocals in melody | Drums in melody | Drums in vocals | Melody in vocals |
|---|---|---|---|---|---|---|
| EDM, before | -25 | -25 | -27 | -28 | -22 | -26 |
| EDM, after (Mega53 alone) | -24 | -25 | -37 | -28 | -24 | -34 |
| EDM, Mel-Band vocals | -24 | -25 | -51 | -28 | -24 | -36 |
| EDM, SCNet XL drums + Mel-Band | -22 | -34 | -21 | -21 | -24 | -43 |
| EDM, BS Conformer drums + Mel-Band | -28 | -29 | -40 | -24 | -26 | -32 |
| Metal, before | -33 | -25 | -25 | -25 | -31 | -24 |
| Metal, after (Mega53 alone) | -33 | -25 | -25 | -25 | -31 | -25 |
| Metal, Mel-Band vocals | -33 | -25 | -26 | -25 | -31 | -25 |
| Metal, SCNet XL drums + Mel-Band | -30 | -24 | -27 | -24 | -29 | -25 |

The judge warns at -38 and fails at -28 for leaks into drums, and warns at -30 and fails at -20 for the others.

### Known-stem SDR in dB, mean of songs 0 and 1 [U]

| Recipe | Drums | Vocals | Melody |
|---|---|---|---|
| Before | 19.3 | 19.9 | 17.8 |
| **After: Mega53 alone** | 19.3 | 19.5 | 17.5 |
| Mel-Band vocals | 19.4 | 20.3 | 17.2 |
| 50% Mel-Band + 50% Mega53 vocals | 19.4 | 21.0 | 17.8 |
| SCNet XL vocals | 19.3 | 20.2 | 17.8 |
| Huge-SCNet vocals | 19.3 | 17.5 | 16.4 |
| SCNet XL drums + Mel-Band | **21.5** | 20.3 | 18.6 |
| Huge-SCNet drums + Mel-Band | 20.4 | 20.3 | 17.9 |
| Smaller of ep_17 and SCNet XL + Mel-Band | 19.9 | 20.3 | 17.5 |
| BS Conformer drums + Mel-Band, song 0 only | 18.6 (ep_17: 20.7) | 19.7 | 16.7 |

**Bass, against the bench's known melody below 120 Hz:** Mega53 24.5 and 24.4 dB, ep_17 14.3 and 7.4 dB. That's why Mega53 can't simply be dropped to save time.

### What the numbers say

- **SCNet's drums are closer to the truth and leak more.** +2.1 dB on known stems, and the judge marks them down. That fits the published pattern (bleedless 24 against 37), and it's the same disagreement the study warned about: the judge reads leak, SDR reads fidelity. Both are real, neither wins by itself. Mel-Band vocals with today's drums also lost 0.8 on the judge on bench song 1 (9.7 to 8.9), and its melody lost 0.6 dB against the old blend.
- **The old blend came from SDR and from different songs.** It was set on the tuning songs, where the judge showed no gain from it either (7.87 with, 7.90 without, song set 06, 19, 22) and known-stem vocals rose a little. On those three songs and these seven windows the judge gives no reason to keep it, and most of the gain here is EDM's. Only the known-stem bench does, and its voice is a formant synth.
- **Why blends lost, as far as we can reason:** the judge scores coherent leak, and each model leaks differently. A blend carries both models' leaks. EDM's vocals-in-melody reads -51 with Mel-Band alone and -28 with a quarter of ep_17 mixed in. Blending does raise SDR, which is why it looked good on the bench. [I]
- **Metal's melody-in-drums didn't move with architecture.** Attention, RNN and direct output all read -24 to -25. Our inference: distorted guitars share the drums' broadband attack, and these models' training sets are small and light on metal. A tonal cut can't catch it, because distorted guitar isn't a stable partial, and `sustained` read -90 dB there. [I, unproven]
- **Published genre evidence barely exists.** Nothing measured on melody leak for EDM, metal or world was found in any source. A community guide says drum models bleed bass and 808 into drums, and that metal-specific models have no stated licence. Claims, not measurements.

### Speed on this PC, wall seconds per 60 s window [U]

Core Ultra 7 155H, 7 threads, no GPU. Judge scoring sometimes ran alongside.

| Model | Params | Wall s | Note |
|---|---|---|---|
| Mel-Band Roformer (vocals) | 228 M | 230-393 | |
| SCNet XL IHF | 53 M | 301-381 | |
| Huge-SCNet | 65 M | 373-421 | |
| BS Conformer | 74 M | 357-502 | 20 s chunks |
| ep_17, all heads (earlier report) | | 338-409 | |
| Mega53, 9 heads (earlier report) | | 257-368 | |

No GPU was used, and nothing here is a GPU figure.

## Recommended set for launch

The table at the top. **Changed in `stems_local.py`:** `vocal_blend` 0.25 to 0, with a test. Real weights through the changed module on the EDM window: judge 6.8 REVISE (the lab read 6.7 from cached outputs), stems sum to the mix within 1.2e-7, 783 s wall on 7 threads for the 60 s window. The BS-Roformer `vocals` head still runs, a small cost we did not time, so the setting can be turned back.

A full song measured slower on CPU: 20 minutes per audio minute (song 06, 4683 s for 3:54, 7 shared threads). Use that figure for planning, and the 60 s window figure only to compare recipes.

**What it would take to adopt the one option, Mel-Band vocals, if the owner wants it after listening:**

1. Vendor `mel_band_roformer.py` from ZFTurbo's repo (MIT, derived from lucidrains, MIT) next to `bs_roformer/`, with the same two small changes, the notice kept and the changes listed. `librosa`, which it needs, is already a core dependency.
2. Teach `load_model` to pick the class per model and add a `"kj"` entry to `MODELS` pinned to the hash below. About 60 lines plus tests.
3. Keep Mega53 for bass. Raise `CPU_MINUTES_PER_AUDIO_MINUTE` from 20 to about 30, then measure it on a full song: that figure is an estimate from the window timings, and it directly limits how many songs a job takes on a CPU server.
4. Update `third_party/bs-roformer/NOTICE.md`.

It would not raise EDM or metal to a pass.

## Weights downloaded and verified

Checkpoints and two configs are stored under `DJAI-lean/stemlab/weights/`; the BS Conformer and Mel-Band configs under `stemlab/s10/tp/`. None is committed. All four checkpoints match the published hash. Only the stock `weights_only=True` loader was used, and each pickle's imports were listed first without running it.

| File | Source | Bytes | SHA-256 | Published hash from |
|---|---|---|---|---|
| fused_model_bs_conformer_sdr_9.18.ckpt | ZFTurbo v1.0.18 | 149464276 | d2daaccc2842c64e7e7538a88964148a51cd4f9694af1b57ed61805f7d02e62e | GitHub digest |
| config_musdb18_bs_conformer_infer.yaml | same | 4516 | 0097037c00f701f05017455eaeac78d718c50e62fb9def16e84826f8d0048bea | GitHub digest |
| model_scnet_ep_36_sdr_10.0891.ckpt | ZFTurbo v1.0.15 | 214063778 | ac25975f0f5704f3d1a3c3c251505b7a0f417a22eafe82773440ee4f7e14b74f | GitHub digest |
| config_musdb18_scnet_xl_more_wide_v5.yaml | same | 5906 | 54ddcb8aeeae85c8d0e148741e7d87b0fbd38bd21cffa5d59ba124fe1e672f40 | GitHub digest |
| huge_scnet_4stems_bleedless.ckpt | Aname-Tommy, HF rev 1d9ae509 | 395602493 | 9c4a00f4dd9517402d41bfc7e95f544c5f65c805e5106bbd21263a683d649d28 | HF LFS |
| config.yaml | same | 1084 | 5b27c0992b755dc37ff6afbffd510b12490957df60147fab496632dfdb453144 | Not published; ours |
| MelBandRoformer.ckpt | KimberleyJSN, HF rev ac9b0614 | 913106900 | 87201f4d31afb5bc79993230fc49446918425574db48c01c405e44f365c7559e | HF LFS |
| config_vocals_mel_band_roformer_kj.yaml | ZFTurbo repo at f0b52773 | 1721 | f63f38eb1e6e40a7db0dade714a5ae257555dd8748f4e774eae8679275a81926 | Not published; ours |

`weights/scnetxl`, `spleeter` and `sw` were deleted from that folder by something other than this work at 19:52 on 5 November, while the downloads above were finishing. We don't know what removed them. SCNet XL was fetched again from its release and matched its hash. The `sw` folder dated from 4 November, before this work. It was not fetched again and nothing from it was loaded here.

The working scripts are in `stemlab/s10/` (`infer2.py`, `evalw.py`, `export_huge.py`), outside the repository, as for earlier stem work.

## Licence risk per model, in plain words

This is our reading, not legal advice, and no lawyer has read it.

| Used | Code | Weights | Data behind it | Risk in plain words |
|---|---|---|---|---|
| **ep_17, in use** | MIT | MIT, in the author's own comment on this file, as-is | MUSDB18-HQ: [`other-nc`, educational use](https://zenodo.org/records/3338373) | Best paper trail and a known problem. The author told an asker with a paid closed app that the release is MIT, and also that the dataset question is yours to check. Owner accepted this risk on 5 November |
| **Mega53, in use** | MIT | MIT, in the author's own comment | Undisclosed | He says he doesn't hold copyright in all the audio, gives no guarantee, and leaves commercial use at your own risk. We can't tell what it was trained on. Owner accepted this risk on 5 November |
| Mel-Band Roformer, option | MIT, ZFTurbo's copy; maker's own repo has no licence file | `mit` tag by the maker; README is only the tag | Undisclosed | Permission is one metadata word from the person who made it. Nothing written about the data. A little better on the judge, thinner paper trail than ep_17 |
| Huge-SCNet, not used | MIT | `apache-2.0` tag; README is only the tag | Undisclosed, starting checkpoint undisclosed | If it started from someone else's weights, the tag may not be theirs to give. We can't tell |
| SCNet XL IHF, not used | MIT | General "same answer" only; three specific questions unanswered | MUSDB18 | Same dataset problem as ep_17, weaker statement. Others say in the issues that they ship it; that's their conduct, not a grant |
| BS Conformer, not used | MIT | General statement only | MUSDB18-HQ | As SCNet XL IHF |

**Patent:** both Roformers and the Mel-Band sit in or near the band-split transformer family of US12542148B2. Whether SCNet does isn't something we read; its title and design differ. No patent attorney has read any of this. **Replacing a licence risk with an undisclosed-data risk isn't an improvement:** a tag on a README that says nothing else tells you less than ZFTurbo's written statement that names its MUSDB data, even though that names the problem.

**The notices stay.** `third_party/bs-roformer/` keeps every licence text, and NOTICE.md names each model, its author statement and its data. Nothing was removed.

## What's ours and what isn't

| Part | Whose |
|---|---|
| The trained numbers in every model | **Not ours.** Their makers', on the terms above |
| Model code in `src/djai/lean/bs_roformer/` | **Not ours.** ZFTurbo and lucidrains under MIT, notices kept, changes listed |
| The pipeline: chunking, per-stem choice, blend, sum rule, melody as remainder, tonal cut, de-echo, limits, the judge, this bench | **Ours** |

No code was rewritten to hide where it came from.

## Options not run

**Head-only fine-tune on our own stems** keeps someone else's backbone and retrains the output head. BUILD-REPORT estimated 15-30 GPU hours from measured step times and an assumed 30-60x GPU ratio; at the A5000's US$0.27/h that's about US$4-8 of compute. It could target exactly what EDM and metal fail on, if we had real stems of those genres to train on, and we hold none we may use. It also keeps the original weights' data caveat. **Not run: no paid training, by owner decision.**

**Our own separator** (`stems_own`, branch `claude/own-stems-20261105`) stays what `docs/OWN-STEMS-PLAN.md` on that branch says it is: about US$120, with an estimated 3% chance of the owner's bar on public data alone. No documented method gets there with no training at all: the best non-learned entry at SiSEC 2018 reached 2.30 dB on vocals against 7.16 for trained networks and 9.43 for the oracle (section 3.2 of the study on branch `claude/own-stems-20261105`); [Deep Audio Prior](https://arxiv.org/abs/1912.10292), which fits a fresh network to one mixture, scored -1.58 dB SDR on two-sound mixes; [a later prior design](https://arxiv.org/abs/2104.07161) scored 0.61 dB on drums from drum-and-piano mixes.
