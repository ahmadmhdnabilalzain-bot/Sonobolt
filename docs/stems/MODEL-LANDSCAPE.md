# Drum bleed decides whether EDM and metal pass

Written 8 November 2026 for Sonobolt (code name DJAI). This is the full public map of music source separation models, put side by side with their published per-stem scores, how the leaders got there, which techniques raise scores and by how much, why EDM, metal and world music score low, and the order in which we should measure things next. It answers the owner's method in ledger DJAI-195: collect every model, compare them, understand each recipe, then learn how to raise the score. The target is no genre below 8 and a mean above 8.5 or 9. Arabic is out for now. Licence risk has been accepted by the owner (DJAI-182, 185, 189), so every model below is in scope and licences are recorded as written, never used to drop a model. Nothing here processed audio, trained anything or spent money. The owner's ear outranks every score in this document.

**Bottom line.** 117 rows of separators are catalogued below (some rows are families). The biggest gap between what we run and what exists is in drums. Our drum model, BS-Roformer ep_17, scores 11.29 dB SDR with bleedless 37.28 on MVSEP Multisong ([E7762]). The best single drum model whose weights circulate, BS-Roformer SW, scores 14.04 with bleedless 43.82 on the same set at the same overlap ([E10847]), and the best measured single entry, MLSLABS WCJ V2, scores 14.29 with bleedless 45.34 ([E10913]). Two cautions on those leaders. MVSEP itself warns that some Multisong songs may have been used to train some models, which makes the comparison less fair ([QC]). And neither SW's nor WCJ V2's training data is disclosed anywhere we looked, so we can't rule that out for either. Our EDM and metal windows fail mainly on leaks into the drum stem; the world window's leak breakdown was not recorded ([STUDY]). So the first model to measure is SW for drums. If EDM, metal and world reach 8.0 and the other four genres hold, the mean becomes (9.6 + 9.6 + 9.4 + 9.1 + 8.0 + 8.0 + 8.0) / 7 = 8.81, so the floor rule, not the average, is the hard part of the target [I]. No public source gives per-genre SDR for any modern model. Everything said about genres below is either our own measurement, a small-study interpretation, or a claim.

**Marks used everywhere.**

| Mark | Meaning |
|---|---|
| [M] | Measured by a party other than the model's maker. An MVSEP quality-checker entry counts, because MVSEP computes the score from uploaded output, but the entry's label is the submitter's word. |
| [C] | Claimed by the maker or uploader: model cards, file names, papers' own results, MVSEP's numbers for MVSEP's own hosted models (MVSEP runs both the model and the checker), ZFTurbo's own table for his own weights. "[C via DT]" means a number relayed by the community deton24 guide. |
| [U] | Measured by us on our songs, from the project's earlier study ([STUDY], 5 November 2026). |
| [I] | Our inference. Not a finding. |
| NOT FOUND | We looked and could not find it. |

**Never rank numbers from different test sets together.** Each number carries its set:

| Code | Test set | What it is |
|---|---|---|
| MS | MVSEP Multisong | 100 one-minute tracks "found on the Internet", genre tags include Dance, House, Drum n Bass, Electro, Funk, Afrobeats, Salsa, India, Hard Rock, Punk; no metal tag ([QC]). Leaderboard shows SDR; bleedless and fullness only on each entry page. |
| SY | MVSEP Synth | Synthetic vocal/instrumental set; instrumental is always vocals minus 0.2962 on rows read, so not independent. |
| SY26 | MVSEP Synth Vocals 2026 | A newer, different synthetic set ([SY26]). |
| MUSDB-p | MUSDB18-HQ test, 50 songs, chunk SDR (cSDR, median of 1 s medians) | Used in papers. |
| MUSDB-r | MUSDB18-HQ test in ZFTurbo's repo table | Aggregation not stated ([ZT]). |
| MUSDB-lb | MVSEP's MUSDB18 test leaderboard | Two entries only ([MUSDB-LB]). |
| uSDR | Song-level SDR | Mean of per-song SDR; differs from cSDR by about 0.85 dB on the same model ([TSBM]). |
| SDX23 | Sound Demixing Challenge 2023 hidden set, global (song-level) SDR | Not public ([SDX23]). |
| MDX21 | 2021 challenge hidden set, song-level SDR | 30 Sony songs incl. J-pop, metal, EDM, reggae ([MDX21F]). |
| MDB | MoisesDB | 240 unmastered songs, 12 genres, no metal genre ([MOISESDB]). |
| ASEP | python-audio-separator's own table | Undocumented set of 3 to 41 tracks that look like MUSDB18 songs, medians recomputed by our researcher ([ASEP]). |
| GTR, PNO | MVSEP guitar and piano leaderboards | ([GTR], [PNO]) |
| DS | Drum sub-stem test sets (MVSEP drumsep5, ZFTurbo DrumSep) | |
| FN | SDR written in a file name | Author's own validation, set not stated. |

**Limits of this research.** Pages were read through a summarising fetcher, so a small model re-extracted the tables; spot-check any number before relying on it. The four entry pages the recommendations rest on (ep_17 [E7762], BS-Roformer SW [E8374], unwa Leap Xe [E10846], MLSLABS WCJ V2 [E10913]) were re-read directly in a browser on 8 November 2026 and every SDR, bleedless and fullness figure quoted from them matched; so did SW at overlap 2 [E10847] and the "Logic" entries [E8355] and [E8362], read for the review fixes. MVSEP's quality-checker page says there is a small chance that some Multisong songs were used to train some models ([QC]). Models with undisclosed training data, which includes SW, WCJ V2 and most community fine-tunes, may therefore score higher on MS than on unseen songs, and we can't tell which. MVSEP leaderboards were read for the top 20 to 80 rows per stem and about 25 entry pages, not all 1,460 rows. The deton24 community guide (291,000 characters) was only partly read (first 200,000 to 300,000 characters through summarised windows). Parameter counts and speed are almost never published. Most community model cards are empty, so most recipes are unknown. Several figures in papers (per-genre bars) could not be extracted. Leaderboards change; this is an 8 November 2026 snapshot.

## 1. Every model side by side: 117 rows, and the leaders are hosted, not downloadable

Read the "Published SDR" column only within one test set. "B / F" is MVSEP bleedless / fullness (higher bleedless means less of the other stems inside this one; MVSEP's formal definition was NOT FOUND). "n/s" means not stated at the source. "Tested by us" gives our judge scores per genre window where we ran the model ([STUDY]).

**Why bleedless matters more to us than SDR [I].** Our judge `ears/stemcheck` reads leak between stems, not overall fidelity. MVSEP's bleedless is the closest public analogue. SDR rewards fidelity, which is why SCNet XL drums gained +2.1 dB on our known-stem bench yet lost on the judge ([STUDY]). This is our inference. Bleedless is an aggregate and does not predict each of our six leak pairs: SCNet's drum bleedless on MS is poor (24.45), yet on our EDM window it cut melody-in-drums from -25 to -34 dB while raising vocals-in-drums from -24 to -22 dB ([STUDY]).

### 1a. Vocal and instrumental (2-stem) models

| # | Model | Author | Architecture | Stems | Training data | Published SDR (set, mark) | B / F (MS) | Params / speed | Licence as written (weights; code) | Download | Tested by us |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | BS Roformer 124 bands (2026.07.10) | MVSEP | BS-RoFormer, 124 bands | voc, inst | n/s | MS voc 12.33, inst 18.64 [C] ([E10197]); 87% overlap 12.39 / 18.70 [C] ([ALG]); SY26 voc 17.40, inst 18.13 [C] ([SY26]) | voc 39.19 / 18.12; inst 49.85 / 29.13 | n/s | Hosted only; n/s | None (hosted, [ALG]) | No |
| 2 | BS RoFormer 124 bands High Fullness | becruily (fine-tune of row 1, per [DT]) | BS-RoFormer 124 bands | voc, inst | n/s | MS voc 12.31, inst 18.52 [M] ([E10255]) | voc 36.55 / 21.38; inst 44.11 / 35.18 | n/s | n/s | n/s | No |
| 3 | BS PolarFormer 124 bands (2026.06.13) | MVSEP / ZFTurbo | BS PolarFormer | voc, inst | n/s | MS voc 12.02, inst 18.33 [C] ([E10147]); 62-band version MS 11.75 / 18.06, SY 14.02 / 13.73 [C] ([ALG]) | voc 39.26 / 17.18; inst 49.07 / 28.13 | n/s | Hosted only | None | No |
| 4 | BS PolarFormer public weights `model_bs_polarformer_float16` | ZFTurbo | BS PolarFormer | voc, other | n/s | MS voc 11.00 [C] ([ZT]); 10.93 [M] per [STUDY] | 36.29 / n/s ([STUDY]) | 102 MB file ([STUDY]) | Weights n/s; repo MIT | [REL20] | No |
| 5 | BS Roformer (2025.07.20) | MVSEP | BS-RoFormer | voc, inst | n/s | MS voc 11.89, inst 18.20 [C] ([E8693]); SY 14.58 / 14.29, top single on SY [C] ([SY1]) | voc 38.25 / 17.23; inst 49.12 / 27.83 | n/s | Hosted only | None | No |
| 6 | MVSep Ensemble (vocals, instrum) 2025.06.28 | MVSEP | Ensemble: 2x BS-RoFormer, MelBand ft, SCNet XL IHF | voc, inst | n/s | MS 11.93 / 18.24 [C] ([MS-V]); SY 14.47 / 14.17 [C] ([SYE]) | see row 48 | Slow (4 models) | Hosted only | None | No |
| 7 | BS-Roformer-Leap Xe | unwa | BS-RoFormer, 90 bands per [DT] | voc, inst | "Under 30 GB" [C via DT] | MS voc 11.79, inst 18.10 [M] ([E10846]) | voc 38.07 / 18.14; inst 45.85 / 29.56 | n/s | No licence tag | [HF-LEAP] | No |
| 8 | BS-Roformer-Leap (earlier) | unwa | BS-RoFormer | voc, inst | n/s | MS voc 11.72, inst 17.78 [M] ([MS-V]) | 38.90 / 17.07 [C via DT] | n/s | No licence tag | [HF-LEAP] | No |
| 9 | BS-Roformer HyperACE v2 voc | unwa | BS-RoFormer + HyperACE parts | voc | n/s | MS voc 11.40 [M] (card quotes MVSEP entry, [HF-HYPER]); SY 12.86 [C] ([ALG]) | 34.08 / 19.10 | n/s | No licence tag | [HF-HYPER] | No |
| 10 | BS-Roformer HyperACE v2 inst | unwa | as row 9 | inst | n/s | MS inst 17.40 [M] ([HF-HYPER]) | inst 37.87 / 38.03 | n/s | No licence tag | [HF-HYPER] | No |
| 11 | BS-Roformer-Large-Inst v2 | unwa | BS-RoFormer, extra 4-layer block in mask head | inst | n/s | MS inst 17.61 [M] ([HF-LARGE]) | inst 43.95 / 32.06 | 238 MB file [C via DT] | No licence tag | [HF-LARGE] | No |
| 12 | BS-Roformer-Inst-FNO | unwa | BS-RoFormer + FNO | inst | n/s | inst 17.60, set n/s [C via DT] | 42.87 / 32.03 [C via DT] | n/s | No licence tag | [HF-pcunwa] | No |
| 13 | BS-Roformer-Resurrection | unwa | BS-RoFormer | voc | n/s | MS voc 11.34, inst 17.64 [M] ([MS-V]) | n/s | n/s | No licence tag | [HF-pcunwa] | No |
| 14 | BS-Roformer-Revive v1 / v2 / v3e | unwa | BS-RoFormer | voc | n/s | NOT FOUND | n/s | n/s | No licence tag | [HF-pcunwa] | No |
| 15 | BS-EXP-SiameseRoformer | unwa | Siamese BS-RoFormer | voc | n/s | MS voc 11.40, inst 17.71 [M] ([MS-V]) | n/s | n/s | No licence tag | [HF-pcunwa] | No |
| 16 | BS-RoFormer ft1 ("sdr 12.55") | anvuew | BS-RoFormer | voc | "Dataset by bascurtiz" ([HF-anvuew]) | MS voc 11.54, inst 17.85 [M] ([MS-V]) | 35.17 / 19.88 [C via DT] | n/s | gpl-3.0 tag | [HF-anvuew] | No |
| 17 | BS_RoFormer_mag v1 / v2 | anvuew | BS-RoFormer, magnitude spectrum | voc | n/s | v1 11.09, v2 10.74, set n/s [C via DT] | v1 32.17 / 22.15; v2 27.50 / 26.22 [C via DT] | n/s | gpl-3.0 tag | [HF-anvuew] | No |
| 18 | Mel-Band RoFormer Deux | becruily | Mel-Band RoFormer, dual | voc, inst | n/s | MS voc 11.37, inst 17.55 [M] ([MS-V]); SY 13.11 / 12.82 [C] ([ALG]) | voc 28.30 / 23.25 [C via DT] | n/s | cc-by-nc-4.0 | [HF-DEUX] | No |
| 19 | Mel-Band RoFormer vocals / instrumental | becruily | Mel-Band RoFormer | voc / inst | n/s | ASEP inst model: voc 10.75, inst 15.36 (n=10) [M] ([ASEP]); "max fullness" MS 10.55 / 16.86 [C] ([ALG49]) | n/s | n/s | No licence tag | [HF-becruily] | No |
| 20 | SCNet XL IHF high instrum fullness | becruily | SCNet XL IHF | voc, inst | n/s | MS 10.89 / 17.20 [C] ([ALG]) | inst 38.15 / 32.31 [C via DT] | n/s | n/s | Hosted | No |
| 21 | Mel-Band RoFormer vocals `MelBandRoformer.ckpt` | Kimberley Jensen | Mel-Band RoFormer | voc, other | n/s | MS voc 10.98 [C] ([ZT]); MS 11.01 / 17.32, SY 12.68 / 12.38 [C] ([ALG]); ASEP voc 12.60 (n=11) [M] ([ASEP]) | 36.75 / 16.26 [C via DT]; 36.99 [M] per [STUDY] | 228 M params, 913 MB; 230 to 393 s per 60 s window on our CPU [U] | mit tag; code MIT | [HF-Kim] | **Yes [U]**: vocals, judge EDM 6.7, metal 7.1, world 7.2, mean of 7 windows 8.40 (vs 8.34 Mega53); known-stem vocals 20.3 dB |
| 22 | MVSEP MelBand Roformer ver. 2024.10 | MVSEP (further trained from row 21) | Mel-Band RoFormer | voc, inst | n/s | MS 11.28 / 17.59 [C] ([ALG49]) | 2024.08 version: highest vocal bleedless 39.13 [C] ([ALG49]) | n/s | Hosted only | None | No |
| 23 | MelBand Roformer viperx `ep_3005_sdr_11.4360` | viperx | Mel-Band RoFormer | voc, other | n/s | MS voc 9.67 [C] ([ZT]); FN 11.44 [C]; ASEP voc 10.54 (n=40) [M] | n/s | n/s | n/s | [TRV] | No |
| 24 | BS-Roformer viperx 1297 `ep_317_sdr_12.9755` | viperx | BS-RoFormer | voc, inst | n/s | MS voc 10.87 [C] ([ZT]); MS 10.87 / 17.17, SY 12.71 / 12.41 [C] ([ALG]); FN 12.98; ASEP 11.77 / 16.45 (n=40) [M] | n/s | n/s | No licence shown | [TRV] | No |
| 25 | BS-Roformer viperx 1296 `ep_368_sdr_12.9628` | viperx | BS-RoFormer | voc, inst | n/s | FN 12.96 [C]; ASEP voc 12.10, inst 16.31 (n=40) [M] | n/s | n/s | n/s | [TRV] | No |
| 26 | MDX23C vocals `sdr_10.17` | ZFTurbo | MDX23C (TFC-TDF-UNet v3) | voc, other | n/s | MS voc 10.17 [C] ([ZT]) | n/s | n/s | Weights n/s; repo MIT | [ZT] v1.0.0 | No |
| 27 | MDX23C-8KFFT-InstVoc HQ v1 / v2 | UVR (Anjok07, aufr33) | MDX23C | voc, inst | n/s | MS v1 10.17 / 16.48, v2 10.36 / 16.66 [C] ([ALG]); ASEP v1 10.56 / 15.83 (n=40) [M] | n/s | n/s | UVR code MIT; weights no file | [UVR] | No |
| 28 | HTDemucs4 MVSep fine-tuned vocals | MVSEP | HTDemucs | voc | n/s | MS voc 8.78 [C] ([ZT]) | n/s | n/s | Demucs code MIT | [ZT] | No |
| 29 | Segm Models VitLarge23 | ZFTurbo | Segmentation model, ViT | voc | n/s | MS voc 9.77 [C] ([ZT]) | n/s | n/s | Repo MIT | [ZT] | No |
| 30 | Swin Upernet | ZFTurbo | Swin Upernet | voc | n/s | MS voc 7.57 [C] ([ZT]); FN 10.67 | n/s | n/s | Repo MIT | [ZT] | No |
| 31 | BS Mamba2 (MUSDB18 only) | ZFTurbo | BS-Mamba2 | voc | MUSDB18-HQ | MS voc 8.82 [C] ([ZT]) | n/s | n/s | Repo MIT | [ZT] | No |
| 32 | Gabox MelBandRoformers (Inst Fv7z, Fv9, fv7b, Flowers V10, voc_fv7 and about 60 more) | Gabox | Mel-Band RoFormer | inst or voc | n/s | Flowers V10 MS 10.67 / 16.97 [C] ([ALG49]); Instrumental v7 MS 10.32 / 16.63 [C] ([ALG]); voc_fv7 11.16, Fv7z inst 16.62, fv7b inst 16.71, set n/s [C via DT] | Flowers V10 inst 36.68 / 37.12; Fv7z 44.61 / 29.96; fv7b 47.49 / 27.07; voc_fv7 33.85 / 17.99 [C via DT] | 202 to 913 MB files ([HF-Gabox]) | No licence tag on any repo | [HF-Gabox] | No |
| 33 | Mel-Band-Roformer-big (Big Beta 4, 5e, 6, 6X, 7) | unwa | Mel-Band RoFormer, dim 512, depth 12 (config) | voc | n/s | Big Beta 5e MS 10.59 / 16.89 [C] ([ALG49]); SY 12.95 [M] ([SY1]); ASEP Beta 4 voc 12.52 (n=11) [M]; Big Beta 7 11.20 [C via DT] | Big Beta 7: 38.77 / 16.20 [C via DT] | n/s | No licence tag | [HF-BIG] | No |
| 34 | Kim-Mel-Band-Roformer-FT (FT, FT2, FT2 bleedless, FT3) | unwa | Mel-Band RoFormer | voc | n/s | ASEP FT voc 12.44 (n=12) [M]; SY 12.76 [M] ([SY1]) | n/s | n/s | No licence tag | [HF-pcunwa] | No |
| 35 | Mel-Band-Roformer InstVoc Duality v1 / v2 | unwa | Mel-Band RoFormer | voc, inst | n/s | ASEP v1 10.96 / 16.11, v2 11.01 / 16.08 (n=40) [M]; SY v2 12.67 [M] | n/s | n/s | No licence tag | [HF-pcunwa] | No |
| 36 | Mel-Band-Roformer-Inst (v1, v1e, v2, v1e plus) | unwa | Mel-Band RoFormer | inst | n/s | MS v1 10.24 / 16.54, v1e 10.05 / 16.36, v1e plus 10.33 / 16.64 [C] ([ALG49]); ASEP v2 inst 16.06 (n=40) [M] | v1e highest MS inst fullness 38.85 [C] ([ALG49]) | n/s | No licence tag | [HF-pcunwa] | No |
| 37 | MelBandRoformer SYHFT, V2, V2.5, V3 Epsilon, Big SYHFT V1 | SYH99999 | Mel-Band RoFormer (Kim fine-tunes, by name) | voc | n/s | ASEP voc 7.98 / 8.64 / 8.55 / 9.45 / 12.26 (n=12) [M]; Big V1 MS 10.91 [M] per [STUDY] | Big V1 36.26 [M] per [STUDY] | Big V1 1.48 GB | mit (most); V3 none | [HF-SYH] | No |
| 38 | Aname Mel-Band Duality, Full Scratch, small | Aname-Tommy | Mel-Band RoFormer | voc, inst | Full Scratch: custom vocal set, about US$100 of training [C via DT] | Duality inst 17.15; Full Scratch inst 14.32, voc 8.01 [C via DT]; Duality v1 MS 10.83 [M] per [STUDY] | Duality inst 46.52 / 24.36 [C via DT]; Duality v1 voc 33.79 [M] per [STUDY] | small: "super-light" | Duality apache-2.0; Full Scratch and small mit | [HF-Aname] | No |
| 39 | Kim Vocal 1, Kim Vocal 2, Kim Inst (MDX-Net) | Kim via UVR | MDX-Net | voc, inst | n/s | Kim Vocal 2 MS 9.60 / 15.91 [C] ([ALG]); ASEP Kim Vocal 2 10.18 / 15.36 (n=40) [M] | n/s | n/s | UVR MIT; weights no file | [UVR] | No |
| 40 | UVR-MDX-NET Voc_FT, Inst HQ 1 to 5, Main | UVR | MDX-Net (TFC-TDF-UNet) | voc, inst | n/s | MS Voc_FT 9.64 / 15.95, HQ_4 9.71 / 16.01 [C] ([ALG]); ASEP Voc_FT 10.15 / 15.43 [M] | n/s | n/s | UVR MIT | [UVR] | No |
| 41 | VR Arch v5 (1_HP-UVR to 16_SP-UVR), MGM v4 | UVR (tsurumeso arch) | CNN on spectrogram | voc, inst | n/s | ASEP voc 7.3 to 8.4, inst 13.1 to 14.1 (n=41) [M] | n/s | n/s | UVR MIT | [UVR] | No |
| 42 | sami-bytedance v1.1 | ByteDance (submitter label) | n/s | voc, inst | n/s | MS voc 11.82, inst 18.13 [M] ([E6877]) | n/s | n/s | n/s; no weights released [I] | None | No |
| 43 | GAudio (GSEP) | GAudio | n/s | voc, inst | n/s | inst 12.59, set n/s [C via DT] | 31.18 / 28.83 [C via DT] | n/s | n/s; hosted service, no weights released [I] | None | No |
| 44 | Mini-BS-RoFormer 18M / V2 46.8M / V2.5 46.2M | HiDolen | BS-RoFormer, small | voc (V2.5 also 4-stem per [STUDY]) | MUSDB18-HQ ([STUDY]) | V2.5 MUSDB validation drums 10.48, vocals 10.97 [C] ([STUDY]) | n/s | 18 M / 46.8 M / 46.2 M params | mit / cc-by-nc-4.0 / mit | [HF-MINI] | No |
| 45 | Rifforge Mel-Roformer (metal) | meskvlla33 ("mesk") | Mel-Band RoFormer, fine-tuned from a 13.7 checkpoint | voc, inst for metal | Metal focus, size n/s | 14.24, set n/s [C via DT]; listed as "Rifforge final 14.24" ([SESA]) | n/s | n/s | No model card found | [SESA] | No |
| 46 | ResUNet143 vocals | ByteDance (Kong) | Residual U-Net, complex mask | voc | MUSDB18 | MUSDB18 test voc 8.98 [C] ([RESUNET]); SY 7.98 voc [C] ([MDX23P]) | n/s | n/s | CC BY 4.0 on Zenodo ([STUDY]) | [ZEN-RESUNET] | No |
| 47 | Windowed Sink Attention Mel-RoFormer | Smule Labs | Mel-Band RoFormer with windowed attention | voc | Internal data, 200k steps | uSDR voc median 11.17 vs 12.12 original on MUSDB18-HQ test [C] ([WSA]) | bleedless 30.14 vs 41.00 original [C] ([WSA]) | 44.5x fewer attention FLOPs | Code MIT (GitHub licence); checkpoint `mit` tag on Hugging Face | [WSA-G], checkpoint [WSA-HF] | No |

### 1b. Multi-stem (4 to 53 stems) models

| # | Model | Author | Architecture | Stems | Training data | Published SDR (set, mark) | B / F (MS) | Params / speed | Licence as written (weights; code) | Download | Tested by us |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 48 | MVSep Ensemble (vocals, instrum, bass, drums, other) 2025.06.30 | MVSEP | Ensemble, components per stem, weights not stated | 5 | n/s | MS bass 14.85, drums 14.33, other 9.01, voc 11.93, inst 18.24; average 13.67 [C] ([E8504], [ALG]) | bass 35.90 / 20.97; drums 39.00 / 17.17; other 23.19 / 17.71; voc 36.39 / 17.72 | Slow | Hosted only | None | No |
| 49 | BS Roformer SW (6 stems) | Hosted by MVSEP; trainer and data not stated ([NEWS64]); unverified claim of Apple origin ([STUDY]) | BS-RoFormer | voc, inst, bass, drums, guitar, piano, other | n/s | MS bass 14.62, drums 14.11, other 8.72, voc 11.30, inst 17.51 [C] ([E8374]); GTR guitar 9.01 [M] ([E9245]); piano 7.83 [C] ([ALG]) | bass 39.70 / 19.95; drums **43.71** / 14.79; other 27.13 / 15.74; voc 37.27 / 16.51 | n/s | No licence at its host (`unknown`); re-uploads tagged `unknown` or `mit` ([STUDY], [HF-SWF]) | Re-uploads: [HF-SWF], [HF-SWE]; a GTR entry labelled "BS Roformer SW (UVR5.6)" suggests UVR 5.6 ships it [I] | No (excluded on licence on 5 Nov; now in scope) |
| 50 | MLSLABS WCJ V2 | "mlslabs wuchengjia" (submitter label) | n/s | 5 + guitar, piano | n/s | MS bass 14.82, drums 14.29, other 8.85, voc 11.40, inst 17.70 [M] ([E10913]); PNO 7.89 [M] ([E10972]) | bass 40.37 / 19.69; drums **45.34** / 14.52; other 23.54 / 17.68; voc 37.80 / 16.53 | n/s | n/s | NOT FOUND | No |
| 51 | MLSLABS WCJ (v1) and "BS²" | submitter labels | n/s | 4+ | n/s | MS WCJ drums 14.28, bass 14.78, other 8.83; BS² drums 14.28, bass 14.79, other 8.84 [M] ([MS-D], [MS-B], [MS-O]) | n/s | n/s | n/s | NOT FOUND | No |
| 52 | NUO-STEMS 4.0-alpha.34 | DJ NUO (submitter) | "Sum of stems = original" processing | 4 | n/s | MS bass 14.44, drums 13.96, other 8.34, voc 10.88, inst 17.19 [M] ([E9385]) | bass 41.32 / 18.85; drums 44.07 / 13.82; other 24.98 / 16.36; voc 36.52 / 16.26 | n/s | n/s | NOT FOUND | No |
| 53 | BS-Roformer-FNO-SC | "EXVERIA" (submitter) | BS-RoFormer + FNO mask heads + shared residuals | 4 | n/s | MS bass 13.41, drums 13.03, other 8.13, voc 10.59, inst 16.89 [M] ([E9933]) | bass 40.64 / 16.58; drums 42.74 / 12.71; other 24.40 / 15.83 | n/s | n/s | NOT FOUND | No |
| 54 | iZotope Photon 2027 (Music 4 Stems Ultra v1.1) | iZotope | n/s | 4 | n/s | MS bass 13.93, drums 13.50, other 8.39, voc 10.91, inst 17.21 [M] ([MS-D]) | voc 37.97 / 15.08 [C via DT] | n/s | n/s; part of a paid product, no weights released [I] | None | No |
| 55 | "Logic Pro BS-RoFormer" ([E8362], vocals and instrumental) and "Logic BS Roformer" ([E8355], 6 stems) | Apple per the submitters' labels only [I] (E8362 submitted by viperx) | BS-RoFormer variant per label | 4 to 6 | n/s | MS voc 11.36, inst 17.67 [M] ([E8362]); bass 14.57, drums 14.05, other 8.66 [M] ([E8355]); GTR 9.00, PNO 7.79 [M] | E8362 voc 36.06 / 16.95, inst 47.41 / 27.45; E8355 drums 43.82 / 14.26 | n/s | n/s; no weights released by Apple [I] | None | No |
| 56 | sami-bytedance v1.2 | ByteDance (submitter label) | n/s | 4 to 6 | n/s | MS bass 13.74, drums 13.52 [M]; GTR 8.28, PNO 7.31 [M] ([MS-D], [GTR], [PNO]) | n/s | n/s | n/s; no weights released [I] | None | No |
| 57 | SubRoformer base 4-stem | Wu, Ding, Smaragdis, Kong | Sub-band filter bank + RoFormer + gated residual fusion | 4 | MUSDB18-HQ; second version + 500 songs | MUSDB-p 10.63 avg target-specific (V 12.63, B 10.20, D 10.40, O 9.27), 11.59 with 500 extra songs [C] ([SUB]); MUSDB-lb voc 12.64, bass 9.19, drums 11.45, other 8.39 [M] ([E11142]); SY26 15.56 [M] ([SY26]) | MUSDB-lb voc 44.68 / 18.19; drums 41.19; bass 39.49; other 36.12 (not MS) | B: 97.2 M; S: 22.5 M | Preprint; weights licence n/s; trainer repo MIT | [ZT-REL] v1.0.23 | No |
| 58 | SCNet XL IHF `ep_36_sdr_10.0891` (MUSDB18 only) | ZFTurbo (SCNet arch: starrytong) | SCNet XL, wide high band | 4 | MUSDB18 train only | MS voc 9.69, bass 11.94, drums 11.58, other 6.49 [M] ([E8446]); MUSDB-r avg 10.08 (bass 9.23, drums 11.81, voc 11.42, other 7.88) [C] ([ZT]) | voc 22.74 / 15.93; bass 23.02 / 20.10; drums 24.45 / 16.01; other 19.00 / 16.31 | 53 M params; 301 to 381 s per window [U] | Repo MIT; weights general statement only ([STUDY]) | [REL15] | **Yes [U]**: drums judge EDM 6.1, metal 6.6, world 6.7 (ep_17: 6.7, 7.1, 7.2); known-stem drums 21.5 dB (best); as vocals EDM 6.7, metal 6.6, world 6.2 |
| 59 | BS-Roformer MUSDB18 4-stem `ep_17_sdr_9.6568` | ZFTurbo | BS-RoFormer, dim 384, depth 8 | 4 | MUSDB18-HQ | MS bass 11.08, drums 11.29, other 5.96, voc 9.19 [M] ([E7762]); MUSDB-r avg 9.65 (bass 8.48, drums 11.61, voc 11.08, other 7.44) [C] ([ZT]) | bass 34.69 / 16.09; drums 37.28 / 12.50; other 22.46 / 13.88; voc 33.17 / 13.43 | 527 MB file; 338 to 409 s per window [U] | MIT per author's comment on this file ([ISS254]); MUSDB18-HQ data non-commercial ([ZEN-MUSDB]); code MIT | [REL12] | **Yes [U], in use for drums**: EDM 6.7, metal 7.1, world 7.2 (with Mel-Band vocals); known-stem drums 19.3 dB |
| 60 | SCNet XL `ep_54_sdr_9.8051` | ZFTurbo | SCNet XL | 4 | MUSDB18 | MUSDB-r avg 9.80; MS avg 9.72 (bass 11.87, drums 11.49, voc 9.32, other 6.19) [C] ([ZT]) | n/s | n/s | Repo MIT | [ZT] v1.0.13 | No |
| 61 | SCNet Masked XL IHF | ZFTurbo | SCNet, masked output | 4 | MUSDB18 | MUSDB-r 9.82; MS drums 11.38, bass 11.57 [C] ([ZT]); MS drums 11.29 [M] per [STUDY] | drums 23.36 [M] per [STUDY] | 214 MB file | Repo MIT | [ZT] v1.0.17 | No |
| 62 | SCNet Large (starrytong) | starrytong | SCNet Large | 4 | MUSDB18-HQ | MUSDB-r 9.70; MS avg 9.28 (bass 11.27, drums 11.23, voc 9.05, other 5.57) [C] ([ZT]) | n/s | n/s | SCNet repo MIT | [ZT] v1.0.9, [SCNET-G] | No |
| 63 | SCNet Large, Small, Tran Small, Masked Small | ZFTurbo, starrytong | SCNet variants | 4 | MUSDB18 | MUSDB-r / MS avg: Large 9.32 / 9.19; Small 9.03 / 8.87; Tran Small 8.92 / 8.97; Masked Small 8.81 / 8.86 [C] ([ZT]) | n/s | n/s | MIT | [ZT] | No |
| 64 | Huge-SCNet 4-stem (bleedless) | Aname-Tommy | SCNet "Huge" | 4 | n/s; starting checkpoint n/s | MS drums 11.82, voc 9.58 [M] per [STUDY] (label mapped through a re-upload's file name); not re-verified on 8 Nov | drums 25.61 per [STUDY] | 65 M params, 396 MB; 373 to 421 s per window [U] | apache-2.0 tag | [HF-HUGE] | **Yes [U]**: drums EDM 5.0, metal 6.6, world 6.4; known-stem drums 20.4 dB; as vocals 6.3, 6.7, 5.9 |
| 65 | BS Conformer (Medium) `fused_..._sdr_9.18` | ZFTurbo | BS-RoFormer layout with convolution in each block | 4 | MUSDB18-HQ | MUSDB-r 9.18 (bass 8.11, drums 10.96, voc 10.63, other 7.03); MS drums 10.73, bass 10.36, voc 8.75, other 5.53 [C] ([ZT]) | drums 37.62 [C] per [STUDY] | 74 M params; 357 to 502 s per window [U] | Repo MIT | [REL18] | **Yes [U]**: drums EDM 6.8, metal 4.0 (outlier: a config key was dropped, may not represent the model), world not run |
| 66 | MVSep Mega 53 stems (open v1.0.21) | ZFTurbo / MVSEP | BS-RoFormer-based multi-model | up to 53 | Undisclosed ([STUDY]) | Drums: open version 9.25, newer hosted version 11.45; newer kick 11.55, guitar 2.62; set n/s [C] ([M53]); open guitar head GTR 8.25, piano PNO 6.85 [M]; MS bass and vocals NOT FOUND | n/s | 1.37 GB; 257 to 368 s per window (9 heads) [U] | MIT per author, commercial use at own risk ([ISS245]); code MIT | [REL21] | **Yes [U], in use for vocals and bass**: mean 8.34 (EDM 6.7, metal 7.0, world 7.0, ballad 9.1, rap 9.6, R&B 9.6, reggaeton 9.4); bass below 120 Hz on bench songs 0 / 1: 24.5 / 24.4 dB vs ep_17 14.3 / 7.4 |
| 67 | Aname Mel-Band 4-stem | Aname-Tommy | Mel-Band RoFormer | 4 | n/s | MS drums 9.72 [M] per [STUDY] | drums 30.77 per [STUDY] | 3.76 GB | apache-2.0 tag | [HF-ANAME4] | No |
| 68 | SYH bs_roformer_4stems_ft / MelBandRoformer4StemFTLarge | SYH99999 | BS-RoFormer / Mel-Band RoFormer fine-tunes | 4 | n/s; Large fine-tuned from ZFTurbo `ep_5_sdr_8.9443` | 4stems_ft MS drums 9.25 [M] per [STUDY]; FTLarge MUSDB test avg 8.99 (drums 10.43, bass 7.74, other 7.10, voc 10.70) [C] ([HF-SYH4]) | 4stems_ft drums 33.43 [M] per [STUDY]; FTLarge v2 averages 33.29 / 16.35 [C] | 527 MB | apache-2.0 | [HF-SYH] | No |
| 69 | DTTNet | ZFTurbo port (paper: Chen et al.) | Dual-path TFC-TDF-UNet | 4 | MUSDB18 | MUSDB-r 7.83, MS 7.48 [C] ([ZT]); paper voc 10.12 cSDR [C] ([DTT]) | n/s | 86.7% fewer params than BSRNN ([DTT]) | Repo MIT | [ZT] v1.0.22 | No |
| 70 | MDX23C (MUSDB18 only) | ZFTurbo | MDX23C | 4 | MUSDB18 | MUSDB-r 7.15, MS 7.02 [C] ([ZT]) | n/s | n/s | MIT | [ZT] v1.0.1 | No |
| 71 | TFC-TDF-UNet v3 (paper) | KUIELab | ResUNet + time-distributed FC | 4 | MUSDB18-HQ | MUSDB-p 8.34 with overlap-add (V 9.59, D 8.44, B 8.45, O 6.86) [C] ([TFC]) | n/s | 15x real time, 3.9x with overlap-add ([TFC]) | Repo MIT | [MDXNET] | No |
| 72 | HTDemucs (v4) | Meta (Rouard, Massa, Défossez) | Waveform + spectrogram U-Nets with cross-domain Transformer | 4 | MUSDB18-HQ + 800 internal songs ([HTD]) | MS avg 9.16 (bass 11.76, drums 10.88, voc 8.24, other 5.74) [C] ([ZT]); MDB voc 10.05, bass 11.64, drums 10.94, other 7.00 [C] ([MOISESDB]) | n/s | 84 MB | Code MIT; weights "not clear" per author ([DEMW]) | [DEMUCS] | No |
| 73 | htdemucs_ft (4 per-stem fine-tunes) | Meta | HTDemucs, fine-tuned per source | 4 | as row 72 | MUSDB-p 9.00 [C] ([HTD]); MS drums 11.13, bass 11.96, other 5.85, voc 8.38 [C] ([ZT]); at overlap 0.95 bass 12.24, drums 11.41, other 5.84 [C] ([MDX23P]); ASEP drums 10.02, bass 12.02 (n=13) [M] | n/s | About 4x slower than htdemucs; CPU about 1.5x track length ([DEMUCS]) | as row 72 | [DEMUCS] | No |
| 74 | htdemucs_6s | Meta | HTDemucs, 6 stems | + guitar, piano | Meta internal | MS bass 11.22, drums 10.22, voc 8.05 [C] ([ZT]); MVSEP other 2.63 [C] ([ALG]); piano "not working great" ([DEMUCS]) | n/s | 55 MB | Author: likely CC non-commercial ([STUDY]) | [DEMUCS] | No |
| 75 | Hybrid Demucs v3 (hdemucs_mmi) | Meta | Hybrid Demucs | 4 | MUSDB18-HQ + 800 songs | MS avg 8.88 [C] ([ZT]); MDX21 Leaderboard A 7.33, 1st [M] ([MDX21O]) | n/s | n/s | Code MIT | [DEMUCS] | No |
| 76 | Spleeter 2 / 4 / 5 stem | Deezer | 12-layer U-Net, spectrogram mask | 2 to 5 | 25,000 excerpts of 30 s ([HTD]) | MUSDB (non-HQ) cSDR voc 6.86, drums 6.71, bass 5.51, other 4.55 [C] ([HTD]); MS bass 7.32, drums 6.89, other 3.49 [C] ([MDX23P]) | n/s | "100x faster than real time" for 4 stems on GPU [C] ([SPL]) | Code MIT; weights unclear ([STUDY]) | [SPL] | No |
| 77 | Open-Unmix UMX / UMXHQ / UMXL | SigSep | BiLSTM per source on spectrogram | 4 | MUSDB18 / MUSDB18-HQ / private (size n/s) | MUSDB18 test median: voc 6.32 / 6.25 / 7.21, drums 5.73 / 6.04 / 7.15 [C] ([UMX]) | n/s | 36 MB x 4 (HQ) | umxhq MIT; umxl CC BY-NC-SA 4.0 ([STUDY]) | [UMX] | No |
| 78 | X-UMX-HQ | Sony / Asteroid | Cross-network Open-Unmix | 4 | MUSDB18-HQ | drums 6.47, voc 6.61 [C] ([STUDY]) | n/s | 143 MB | CC BY 4.0 ([STUDY]) | [ZEN-XUMX] | No |
| 79 | MVSep MDX23 ensemble (2023) | ZFTurbo et al. | Per-stem weighted ensemble of MDX-Net + Demucs variants | 4 | Pretrained parts | MS bass 12.68, drums 11.68, other 6.67, voc 9.62 [C] ([MDX23P]); SDX23 9.26, 2nd [M] ([SDX23]) | n/s | Many models | Code open | [MDX23P] | No |
| 80 | BS-RoFormer (SDX23 winner, paper) | ByteDance SAMI (Lu, Wang, Kong, Hung) | Band-split RoFormer, 62 bands | 4 (3 models + residual "other") | MUSDB18-HQ + 450 in-house songs | SDX23 avg 9.97 (V 11.36, B 11.15, D 10.27, O 7.08) [M] ([SDX23]); MUSDB-p L=12 11.99, L=6 9.80 [C] ([BSR]) | n/s | 93.4 M (L=12); 4 weeks on 16 A100 per model | Paper; weights not released by authors; patent US12542148B2 ([STUDY]) | None | No |
| 81 | Mel-Band RoFormer (paper) | ByteDance (Wang, Lu, Won) | Overlapping mel bands | 4; vocal-only follow-up | MUSDB18-HQ; follow-up + MoisesDB + 1,433 in-house | MUSDB-p L=6 avg 9.64; vocals-only 13.29 with extra data [C] ([MEL], [MELV]) | n/s | 105 M (vocal model) | Paper | None | No |
| 82 | SCNet (paper) | Tong et al. | 3-band sparse compression + dual-path BiLSTM | 4 | MUSDB18-HQ (+235 MoisesDB) | MUSDB-p 9.00 / large 9.69; 9.25 / 9.92 with extra data [C] ([SCN]); MDB 10.33 trained on MUSDB only [C] | n/s | 10.08 M / 41.2 M | SCNet repo MIT | [SCNET-G] | No |
| 83 | Moises-Light | Music AI | Band-split U-Net with RoPE | 4 (one model per stem) | MUSDB18-HQ (+235 MoisesDB) | MUSDB-p avg 9.96 (V 10.92, D 10.93, B 10.04, O 7.95) [C] ([MLIGHT]) | n/s | About 5 M per stem | No released weights found ([STUDY]) | None | No |
| 84 | TS-BSMamba2 | Bai et al. | Two-stage band-split Mamba-2 | 4 | MUSDB18-HQ | MUSDB-p cSDR 9.56, uSDR 8.71 [C] ([TSBM]) | n/s | 35.52 M | Paper | [ZT] (bs_mamba2) | No |
| 85 | BSRNN | Luo and Yu | Band-split RNN | 4 | MUSDB18-HQ (+1,750 unlabelled) | MUSDB-p 8.24; 8.97 with semi-supervised fine-tune [C] ([BSRNN]) | n/s | n/s | Paper | None | No |
| 86 | kuielab MDX-Net a / b (per stem) | KUIELab | TFC-TDF-UNet v2 | 4 | MUSDB18-HQ | MDX21 Leaderboard A 7.24 [M] ([MDX21O]); ASEP a: bass 10.45, drums 7.00, other 7.71, voc 9.57 (n=40) [M] ([ASEP]) | n/s | n/s | Repo MIT | [MDXNET] | No |
| 87 | Banquet (query-based) | Watcharasupat and Lerch | BandIt encoder + query decoder | any queried stem | MoisesDB | On par with HTDemucs 6s on MDB (SNR, not SDR) [C] ([BANQ]) | n/s | 24.9 M trainable | CC BY-NC-SA ([STUDY]) | [BANQ] | No |
| 88 | SAM Audio | Meta | Diffusion Transformer, text / visual / span prompts | any | 536 h real multitrack + 20k h clean music + about 1 M h audio-video | Subjective 4.45 vs AudioShake 4.28 on MUSDB instruments [C] ([SAM]); no SDR | n/s | 500 M / 1 B / 3 B | Custom licence, gated ([STUDY]) | Gated | No |

### 1c. Drum, bass, guitar, piano and other specialists

| # | Model | Author | Architecture | Stems | Training data | Published SDR (set, mark) | B / F | Params / speed | Licence | Download | Tested by us |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 89 | Drums Ensemble (MelBand + SCNet XL + BS Roformer SW) | MVSEP | Ensemble | drums | n/s | MS drums 14.35, top drums entry [C] ([E8376]) | MS 39.74 / 16.97 | Slow | Hosted only | None | No |
| 90 | Bass Ensemble (SCNet XL + BS Roformer SW) | MVSEP | Ensemble | bass | n/s | MS bass 14.87, top bass entry [C] ([E8375]) | MS 36.52 / 21.01 | Slow | Hosted only | None | No |
| 91 | MVSep Drums singles and pair | MVSEP | HTDemucs4 / MelBand / SCNet Large / SCNet XL / MelBand + SCNet XL | drums | n/s | MS drums 12.04 / 12.76 / 13.01 / 13.42 / 13.78 [C] ([ALG43]) | n/s | n/s | Hosted only | None | No |
| 92 | MVSep Bass singles and ensemble | MVSEP | BS-RoFormer / HTDemucs4 / SCNet XL / 3-model ensemble | bass | n/s | MS bass 12.49 / 12.52 / 13.81 / 14.07 [C] ([ALG]) | n/s | n/s | Hosted only | None | No |
| 93 | DrumSep SCNet XL (5 stems) | MVSEP | SCNet XL | kick, snare, toms, hi-hat, cymbals | n/s | DS kick 17.89, snare 12.56, toms 14.14, hi-hat 3.63, cymbals 6.15 [C] ([E8200]) | per stem on entry | n/s | Hosted only | None | No |
| 94 | DrumSep mdx23c | jarredou | MDX23C | 5 drum parts | n/s | DS kick 16.66, snare 11.53, toms 12.33, hh 4.04, cym 6.36 [C] ([ZT]) | n/s | n/s | MIT tag per [STUDY] | [ZT] | No |
| 95 | DrumSep mdx23c ep_141 | aufr33 + jarredou | MDX23C | 6 drum parts | n/s | DS kick 14.54, snare 9.79, toms 10.63, hh 3.19, cym 6.08 [C] ([ZT]) | n/s | n/s | n/s | [ZT], [ASEP] | No |
| 96 | DrumSep htdemucs | inagoy | HTDemucs | 4 drum parts | n/s | DS kick 10.52, snare 6.05, toms 4.68, hh-cym 5.03 [C] ([ZT]) | n/s | n/s | n/s | [ZT] | No |
| 97 | LarsNet | n/s | Kit-piece splitter | drum parts | n/s | NOT FOUND | n/s | n/s | CC BY-NC 4.0 ([STUDY]) | n/s | No |
| 98 | SW guitar head, "BS 6stems guitar" | SW class | BS-RoFormer | guitar | n/s | GTR 9.01, 9.00 [M] ([E9245], [GTR]) | 30.67 / 16.39 | n/s | see row 49 | see row 49 | No |
| 99 | xlancer guitar `bs_gtr_xlancer` | xlancer | BS-RoFormer | guitar | n/s; said to derive from SW [C via STUDY] | GTR 8.60 [M] ([GTR]) | n/s | n/s | n/s | n/s | No |
| 100 | Mega53 guitar / piano heads | MVSEP | as row 66 | guitar, piano | Undisclosed | GTR 8.25, PNO 6.85 [M] ([GTR], [PNO]) | n/s | in row 66 | as row 66 | [REL21] | Weights held, guitar head not measured |
| 101 | MVSep Guitar models (MelBand 2024.06, BSRoformer+MelBand ensemble) | MVSEP | Mel / BS RoFormer | guitar | n/s | GTR 7.02, 7.51 [M] ([GTR]) | n/s | n/s | Hosted only | None | No |
| 102 | MVSEP Lead / Rhythm guitar | MVSEP | n/s | lead, rhythm | n/s | Two-stage 9.21, one-stage 9.02 [C via DT] | n/s | n/s | Hosted only | None | No |
| 103 | becruily guitar | becruily | Mel-Band RoFormer | guitar | n/s | NOT FOUND | n/s | n/s | No licence tag | [HF-becruily] | No |
| 104 | Piano / keys models (WCJ V2, SW, xlancer keys, Mega53 piano, MVSEP piano ensemble) | various | BS / Mel RoFormer, SCNet | piano | n/s | PNO 7.89 / 7.80 / 7.78 / 6.85 / 6.21 [M] ([PNO]) | WCJ V2 31.92 / 14.30 | n/s | mixed | mixed | No |
| 105 | MVSEP Strings, Organ, Saxophone, Wind, Sitar, Bagpipes, Pedal Steel | MVSEP | BS-RoFormer and others | single instruments | n/s | Strings 5.41, organ 5.08, sax 9.77 [C via DT]; wind 7.27 [M] ([E9979]); sitar, bagpipes: no numbers | wind 28.91 / 14.54 | n/s | Hosted only | None | No |
| 106 | Karaoke models (MVSEP 124 bands karaoke, aufr33/viperx Mel, Gabox, becruily, anvuew) | various | Mel / BS RoFormer | lead, backing | n/s | MVSEP 124 bands lead voc 10.77 [C] ([ALG]); aufr33/viperx FN 10.20, ASEP 8.45 [M] | n/s | n/s | anvuew gpl-3.0; others none | [ASEP] | No |
| 107 | Phantom center / wide (gilliaan SCNet CenterWide v2) | gilliaan | SCNet, MDX23C, BS-RoFormer | center, wide | Commercial music per author [C via DT] | center 18.17, wide 18.05; with MDX23C ensemble 19.38 / 19.68 [C via DT] | n/s | n/s | gilliaan tag CC BY-NC-SA ([STUDY]) | n/s | No |

### 1d. Post-models: dereverb, denoise, de-bleed, restoration

| # | Model | Author | Architecture | Output | Published score (mark) | Licence | Download | Tested by us |
|---|---|---|---|---|---|---|---|---|
| 108 | De-Reverb Mel-Band RoFormer (3 checkpoints), dereverb BS-RoFormer, dereverb_room | anvuew | Mel / BS RoFormer, fine-tuned from Kim's weights | dry vocal | FN 19.17, 18.81, 20.40; BS 22.51 [C] ([HF-DEREV], [DT]) | gpl-3.0 | [HF-DEREV] | No |
| 109 | De-Reverb-Echo v1 / v2, Aspiration, Chorus male-female | Sucial | Mel / BS RoFormer | dry, breath, voice split | FN 10.02 / 13.48, 18.98, 24.13 [C] ([HF-Sucial]) | cc-by-nc-sa-4.0 | [HF-Sucial] | No |
| 110 | Denoise / Denoise aggressive | aufr33 | Mel-Band RoFormer | clean | FN 27.996 / 27.977 [C] ([ZT]) | n/s | [ASEP] | No |
| 111 | Crowd removal (aufr33 + viperx; MVSEP crowd) | aufr33, viperx; MVSEP | Mel / BS RoFormer | no crowd | ZT crowd 5.99 [C] ([ZT]); MVSEP crowd 7.21 [C via DT] | n/s | [ASEP] | No |
| 112 | Bleed Suppressor V1 | unwa, 97chris | Mel-Band RoFormer | de-bled stem | NOT FOUND | n/s | [UVR5UI] | No |
| 113 | Denoise-Debleed | Gabox | Mel-Band RoFormer | de-bled | ASEP n=20, scores near 0 (likely mis-scored) [M] ([ASEP]) | No licence tag | [HF-Gabox] | No |
| 114 | UVR De-Echo, DeEcho-DeReverb, DeNoise (VR), Reverb HQ (MDX) | FoxJoy; aufr33-jarredou | VR, MDX-Net, MDX23C | dry | NOT FOUND (ASEP n=0) | UVR MIT | [ASEP] | No |
| 115 | Apollo (lossy MP3 restoration) | Li and Luo (JusperLee) | GAN, band-sequence | restored | MP3 test SDR 16.64 vs SR-GAN 14.07 [C] ([APOLLO-P]); not tested after separation | CC BY-SA 4.0 | [APOLLO-G] | No |
| 116 | Diffusion / consistency refiner on BS-RoFormer | Karchkhadze et al. | Generative last stage | refined 4 stems | MUSDB-p 9.84 to 10.41 avg [C] ([DIFF]) | Paper | None | No |
| 117 | BandIt Plus (cinematic) | Watcharasupat et al. (ZFTurbo port) | BandIt / BSRNN | speech, music, effects | DnR test avg 11.50 [C] ([ZT]) | Apache-2.0 (repo) | [BANDIT-G] | No |

117 rows; some rows are families (Gabox about 60 checkpoints, VR Arch 16). Count of individually published checkpoints with a number is over 70 [I from the notes].

### 1e. Per-stem rankings, MVSEP Multisong (MS) only

Labels are the submitters'. Ensembles are marked. "Runnable" means weights we can download today.

**Vocals, MS SDR**

| Rank | Entry | MS vocals SDR | B / F | Runnable? |
|---|---|---|---|---|
| 1 | BS Roformer 124 bands (MVSEP) | 12.33 [C] | 39.19 / 18.12 | No |
| 2 | 124 bands High Fullness (becruily) | 12.31 [M] | 36.55 / 21.38 | No |
| 3 | Ensemble "BS RoFormer (11.89 + 12.33)" | 12.26 [M] | n/s | No |
| 4 | BS PolarFormer 124 bands (MVSEP) | 12.02 [C] | 39.26 / 17.18 | No |
| 5 | MVSep Ensemble (2025.06) | 11.93 [C] | 36.39 / 17.72 | No |
| 6 | BS Roformer 2025.07.20 (MVSEP) | 11.89 [C] | 38.25 / 17.23 | No |
| 7 | sami-bytedance v1.1 | 11.82 [M] | n/s | No |
| 8 | unwa BS-Roformer-Leap Xe | 11.79 [M] | 38.07 / 18.14 | **Yes** |
| 9 | unwa leap | 11.72 [M] | 38.90 / 17.07 [C via DT] | **Yes** |
| 10 | anvuew BS-RoFormer ft1 | 11.54 [M] | 35.17 / 19.88 [C via DT] | **Yes** |
| 11 | BS-EXP-SiameseRoformer | 11.40 [M] | n/s | Yes |
| 12 | MLSLABS WCJ V2 | 11.40 [M] | 37.80 / 16.53 | No |
| 13 | HyperACE v2 voc | 11.40 [M] | 34.08 / 19.10 | Yes |
| 14 | becruily Deux | 11.37 [M] | 28.30 / 23.25 [C via DT] | Yes |
| 15 | Logic Pro BS-RoFormer | 11.36 [M] | 36.06 / 16.95 | No |
| 16 | BS Roformer SW | 11.30 [C] | 37.27 / 16.51 | Yes (re-upload) |
| 17 | KimberleyJSN Mel-Band (ours, tested) | 10.98 to 11.07 [C] | 36.75 to 36.99 | Yes |
| ... | ep_17 vocals head | 9.19 [M] | 33.17 / 13.43 | Yes |
| ... | Mega53 vocals (ours, in use) | NOT FOUND | NOT FOUND | Yes |

Sources: [MS-V], [E10197], [E10255], [E10147], [E8504], [E8693], [E6877], [E10846], [E8374], [E8362], [E10913], [ZT], [DT].

**Drums, MS SDR**

| Rank | Entry | MS drums SDR | B / F | Runnable? |
|---|---|---|---|---|
| 1 | Drums Ensemble (MelBand + SCNet XL + SW) | 14.35 [C] | 39.74 / 16.97 | No |
| 2 | MVSep Ensemble (2025.06.30) | 14.33 [C] | 39.00 / 17.17 | No |
| 3 | MLSLABS WCJ V2 | 14.29 [M] | **45.34** / 14.52 | No |
| 4 | MLSLABS WCJ | 14.28 [M] | n/s | No |
| 5 | BS² | 14.28 [M] | n/s | No |
| 6 | BS Roformer SW | 14.11 [C] | **43.71** / 14.79 | **Yes (re-upload)** |
| 7 | Logic BS Roformer | 14.05 [M] | n/s | No |
| 8 | NUO-STEMS 4.0 | 13.96 [M] | 44.07 / 13.82 | No |
| 9 | MVSep Drums (MelBand + SCNet XL) | 13.79 [C] | n/s | No |
| 10 | sami-bytedance v1.2 | 13.52 [M] | n/s | No |
| 11 | iZotope Photon 2027 | 13.50 [M] | n/s | No |
| 12 | MVSep SCNet XL drums | 13.42 [C] | n/s | No |
| 13 | BS-Roformer-FNO-SC | 13.03 [M] | 42.74 / 12.71 | No |
| ... | Huge-SCNet (tested) | 11.82 [M, per STUDY] | 25.61 | Yes |
| ... | SCNet XL IHF (tested) | 11.58 [M] | 24.45 / 16.01 | Yes |
| ... | htdemucs_ft | 11.13 to 11.41 [C] | n/s | Yes |
| ... | ep_17 (ours, in use) | 11.29 [M] | 37.28 / 12.50 | Yes |
| ... | BS Conformer (tested) | 10.73 [C] | 37.62 [C] | Yes |

Sources: [MS-D], [E8376], [E8504], [E10913], [E8374], [E9385], [E9933], [E8446], [E7762], [ALG43], [ZT], [STUDY].

**Bass, MS SDR**

| Rank | Entry | MS bass SDR | B / F | Runnable? |
|---|---|---|---|---|
| 1 | Bass Ensemble (SCNet XL + SW) | 14.87 [C] | 36.52 / 21.01 | No |
| 2 | MVSep Ensemble (2025.06.30) | 14.85 [C] | 35.90 / 20.97 | No |
| 3 | MLSLABS WCJ V2 | 14.82 [M] | 40.37 / 19.69 | No |
| 4 | BS² | 14.79 [M] | n/s | No |
| 5 | MLSLABS WCJ | 14.78 [M] | n/s | No |
| 6 | BS Roformer SW | 14.62 [C] | 39.70 / 19.95 | **Yes (re-upload)** |
| 7 | Logic BS Roformer | 14.57 [M] | n/s | No |
| 8 | NUO-STEMS 4.0 | 14.44 [M] | **41.32** / 18.85 | No |
| 9 | MVSep Bass ensemble (BS + HTDemucs + SCNet XL) | 14.07 [C] | n/s | No |
| 10 | iZotope Photon 2027 | 13.93 [M] | n/s | No |
| 11 | MVSep SCNet XL bass | 13.81 [C] | n/s | No |
| 12 | sami-bytedance v1.2 | 13.74 [M] | n/s | No |
| 13 | BS-Roformer-FNO-SC | 13.41 [M] | 40.64 / 16.58 | No |
| ... | htdemucs_ft | 11.96 to 12.24 [C] | n/s | Yes |
| ... | SCNet XL IHF | 11.94 [M] | 23.02 / 20.10 | Yes |
| ... | ep_17 | 11.08 [M] | 34.69 / 16.09 | Yes |
| ... | Mega53 bass (ours, in use) | NOT FOUND | NOT FOUND | Yes |

Sources: [MS-B], [E8375], [E8504], [E10913], [E8374], [E9385], [E9933], [ALG], [E8446], [E7762], [ZT].

**Other / melody, MS SDR** (our melody is a residual, mix minus drums minus vocals, so these scores do not describe our melody stem directly)

| Rank | Entry | MS other SDR | B / F | Runnable? |
|---|---|---|---|---|
| 1 | MVSep Ensemble (2025.06.30) | 9.01 [C] | 23.19 / 17.71 | No |
| 2 | MLSLABS WCJ V2 | 8.85 [M] | 23.54 / 17.68 | No |
| 3 | BS² | 8.84 [M] | n/s | No |
| 4 | MLSLABS WCJ | 8.83 [M] | n/s | No |
| 5 | BS Roformer SW | 8.72 [C] | **27.13** / 15.74 | **Yes (re-upload)** |
| 6 | Logic BS Roformer | 8.66 [M] | n/s | No |
| 7 | iZotope Photon 2027 | 8.39 [M] | n/s | No |
| 8 | NUO-STEMS 4.0 | 8.34 [M] | 24.98 / 16.36 | No |
| 9 | BS-Roformer-FNO-SC | 8.13 [M] | 24.40 / 15.83 | No |
| ... | viperx BS-Roformer `ep_937` | 6.85 [C] | n/s | Yes |
| ... | SCNet XL IHF | 6.49 [M] | 19.00 / 16.31 | Yes |
| ... | ep_17 | 5.96 [M] | 22.46 / 13.88 | Yes |
| ... | htdemucs_ft | 5.85 [C] | n/s | Yes |

An unlabelled entry "test 2x" (8.75) is left out because its label cannot be traced. Sources: [MS-O], [E8504], [E10913], [E8374], [E9385], [E9933], [E8446], [E7762], [ZT].

**Four-stem average, MUSDB18-HQ test, paper cSDR (MUSDB-p) only.** Data regime matters more than architecture here, so it is a column.

| Model | Avg cSDR | Extra training data | Source |
|---|---|---|---|
| BS-RoFormer L=12 | 11.99 | 450 in-house songs | [BSR] [C] |
| SubRoformer, single 4-stem model | 11.59 | 500 songs | [SUB] [C] |
| SubRoformer-B, per-stem models | 10.63 | none | [SUB] [C] |
| Diffusion refiner on BS-RoFormer | 10.41 | none stated | [DIFF] [C] |
| Moises-Light | 9.96 | none | [MLIGHT] [C] |
| SCNet-large | 9.92 / 9.69 | 235 MoisesDB / none | [SCN] [C] |
| BS-RoFormer L=6 | 9.80 | none | [BSR] [C] |
| TS-BSMamba2 | 9.56 | none | [TSBM] [C] |
| Sparse HTDemucs, fine-tuned | 9.20 | 800 songs | [HTD] [C] |
| BSRNN | 8.97 / 8.24 | 1,750 unlabelled / none | [BSRNN] [C] |
| TFC-TDF-UNet v3 | 8.34 | none | [TFC] [C] |

**SDX23 hidden set (global SDR) [M]** ([SDX23]): SAMI-ByteDance BS-RoFormer 9.97; ZFTurbo ensemble 9.26; kimberley_jensen 9.18; kuielab 8.97. In the same challenge's listening test the top three were statistically tied and kimberley_jensen ranked first, with "no clear correlation between SDR and listener preference" ([SDX23]).

## 2. How the top 10 per stem reached their scores: data and training time, mostly undocumented

The top ten on every stem draw from the same few families, so each family's method is written once and the per-stem tables point to it.

### Method entries

**A. BS-RoFormer, the documented base recipe** ([BSR]). In plain words: the sound is turned into a spectrogram and cut into 62 frequency bands, narrow at the bottom (2 bins per band below 1 kHz) and wide at the top. Each band gets its own small network, then a Transformer looks along time inside each band and across bands in turn. Rotary position encoding (RoPE) is what made it train; without it the same network reached only 5.78 dB average. The output is a complex mask per band, so phase is predicted too. Data: MUSDB18-HQ (100 songs) plus 450 in-house four-stem songs. Augmentation: stems from different songs mixed at random so the model never relies on musical alignment, gain within plus or minus 3 dB, 10% chance a stem is silent. Loss: waveform error plus spectrogram error at five resolutions. Training: one model per stem (vocals, bass, drums), each 4 weeks on 16 A100 GPUs; "other" was the mix minus the three. No ensemble. Result: SDX23 winner at 9.97 [M]. The extra data plus depth moved MUSDB-p from 9.80 to 11.99 [C].

**B. Mel-Band RoFormer** ([MEL], [MELV]). Same as A, but the bands are 60 overlapping mel bands. It helps vocals (+0.43 to +0.58 dB at equal depth) and hurts bass, which also trained slowly. The vocal-only version reached 13.29 dB MUSDB-p after 1 million steps over about 93 days on 16 A100s with MoisesDB plus 1,433 in-house songs; the authors say it kept improving because random remixing prevented overfitting [C]. Kimberley Jensen's open weights (row 21) are the first public high-quality copy; her SDX23 entry was third on SDR and first on listening ([SDX23]). Her recipe is NOT FOUND.

**C. SCNet** ([SCN]). Only three frequency regions, each squeezed by a different amount (low band kept fine, high band compressed 16x). A BiLSTM separator in the middle; output is the complex spectrum directly, not a mask, so nothing forces it to stay a function of the mix ([STUDY]). Loss on the complex spectrogram. Remix and scale augmentation, 130 epochs on 8 V100. Fuller but leakier drums on MS (bleedless 23 to 26 vs 37 for BS-RoFormer). The XL and IHF variants in ZFTurbo's repo were trained on MUSDB18 only "and meant for fine-tuning" ([ZT]); "IHF" is NOT FOUND as a definition.

**D. MVSEP's own hosted BS-RoFormer and PolarFormer line** (vocals ranks 1, 4, 6; ensemble parts). What is stated: band count (62 to 124), overlap (50% vs 87%), and version history from 10.42 (2024.02) to 12.33 (2026.07) MS vocals [C] ([ALG]). The 62 to 124 band change alone in PolarFormer is +0.27 dB MS vocals (11.75 to 12.02) [C] ([ALG]). Training data, loss, augmentation: NOT FOUND.

**E. BS-RoFormer SW and its look-alikes** (WCJ V2, WCJ, BS², Logic, NUO-STEMS). MVSEP says only that SW is "based on the BS Roformer architecture" and separates six stems ([NEWS64]). Trainer, data, loss: NOT FOUND. These entries score within about 0.4 dB of each other on drums and on bass, and Logic's guitar (9.0020) matches SW's (9.0120) to 0.01 dB; that pattern fits a shared base model or fine-tunes of one, but labels cannot prove it [I]. Closer still: the "Logic BS Roformer" entry ([E8355]) and the public SW re-upload at overlap 2 ([E10847]) agree to within 0.01 dB SDR on every stem (drums 14.0492 vs 14.0422, drum bleedless 43.8195 vs 43.8194; bass bleedless differs, 38.07 vs 36.47 [M]; why is unknown), so they are very likely the same weights [I]. NUO-STEMS says only that its stems sum to the original ([E9385]).

**F. MVSEP ensembles** (vocals rank 5; drums 1, 2, 9; bass 1, 2, 9; other 1). Components are named: vocals and instrumental from 2x BS-RoFormer, MelBand ft, SCNet XL IHF; drums from MelBand + SCNet XL + SW; bass from SCNet XL + SW ([ALG], [E8376], [E8375]). Weights: "not specified" ([ALG]). Fusion: average by default per the community guide [C via DT]. The 5-stem average rose from 11.21 (2023.09) to 13.67 (2025.06) mostly because the component models improved, not the fusion ([ALG]).

**G. Community fine-tunes in the top 10** (becruily 124 High Fullness, unwa Leap and Leap Xe, anvuew ft1). Stated facts only: becruily's is a fine-tune of MVSEP's 124-band model [C via DT]; Leap was trained on "under 30 GB" [C via DT]; anvuew's uses a "dataset by bascurtiz" ([HF-anvuew]). unwa's Big Beta config shows a Mel-RoFormer with dim 512, depth 12, multi-resolution loss, learning rate 1e-5, batch 1, and loss clipping `q: 0.95` ([HF-BIG]). Data size, steps, base checkpoint and augmentation: NOT FOUND for all of them. The community toolchain fine-tunes by loading old weights and offers augmentations such as loudness 0.5 to 1.5, pitch shift, EQ, distortion, reverb and MP3 compression ([ZT-README], [ZT-AUG]).

**H. Entries with no released weights** (sami-bytedance, iZotope Photon, Logic). That they are closed commercial models is our reading of the labels [I]; the Logic and Apple link rests only on submitters' labels ([E8355], [E8362]). Nothing about method is published. ByteDance SAMI wrote BS-RoFormer, so its entries are probably BS-RoFormer descendants [I].

**I. BS-Roformer-FNO-SC.** The label says BS-RoFormer with Fourier Neural Operator mask heads and shared time-screening residuals ([E9933]). Nothing else.

**J. HTDemucs and the MDX23 ensemble** (best open drum and bass baselines). HTDemucs: waveform and spectrogram U-Nets joined by a cross-domain Transformer; MUSDB18-HQ plus 800 songs picked from 3,500 by a label-consistency check; remix augmentation (removing it cost 0.7 dB); then one copy fine-tuned per stem for 50 epochs (+0.20 to +0.25 dB) ([HTD]). The MDX23 ensemble routes stems: MDX-type models for vocals, then four Demucs variants run on mix minus vocals for bass, drums and other, with hand-set weights ([MDX23P]).

### Top 10 per stem, with method entry and whether the recipe is documented

| Stem | Rank: model (method entry) | Recipe documented? |
|---|---|---|
| Vocals | 1 124 bands (D); 2 124 High Fullness (G); 3 two-model ensemble (F-style, submitter); 4 PolarFormer 124 (D); 5 MVSep Ensemble (F); 6 BS 2025.07 (D); 7 sami v1.1 (H); 8 Leap Xe (G); 9 Leap (G); 10 anvuew ft1 (G) | No for all ten. Only band counts and ensemble members are stated. The base architecture (A, B) is documented. |
| Drums | 1 Drums Ensemble (F); 2 MVSep Ensemble (F); 3 WCJ V2 (E); 4 WCJ (E); 5 BS² (E); 6 SW (E); 7 Logic (H, E); 8 NUO (E); 9 MVSep MelBand + SCNet (F); 10 sami v1.2 (H) | No for all ten. |
| Bass | 1 Bass Ensemble (F); 2 MVSep Ensemble (F); 3 WCJ V2 (E); 4 BS² (E); 5 WCJ (E); 6 SW (E); 7 Logic (H, E); 8 NUO (E); 9 MVSep bass ensemble (F); 10 iZotope (H) | No for all ten. |
| Other | 1 MVSep Ensemble (F); 2 WCJ V2 (E); 3 BS² (E); 4 WCJ (E); 5 SW (E); 6 Logic (H, E); 7 iZotope (H); 8 NUO (E); 9 FNO-SC (I); then open viperx ep_937 | No for all. |

**What the documented recipes have in common** [I, from [BSR], [MEL], [MELV], [SCN], [HTD], [MLIGHT]]: band-aware frequency modelling; hundreds of extra multitrack songs; random cross-song remixing; a loss with a spectrogram term; very long training (weeks on 16 A100s); and one model or one fine-tune per stem. The gap between models trained on MUSDB18 only (MS drums 11.3 to 11.8) and SW-class models (14.0 to 14.3) is about 2.5 to 3 dB [I from row data]. The papers say that gap is mostly data and training length: HTDemucs went 7.52 to 8.80 dB with 0 to 800 extra songs ([HTD]); the SDX23 organisers saw "almost +1 dB" from extra data alone for one entrant ([SDX23]).

## 3. What raises scores: data first, then routing; ensembles raise SDR but cost bleed

| Technique | Typical gain | Test set | Source | Downside | Evidence |
|---|---|---|---|---|---|
| More training data | +1.28 dB (0 to 800 songs, HTDemucs); +1.21 dB vocals for Mel-RoFormer (12.08 to 13.29) with MoisesDB + 1,433 songs, **but** that run also doubled the batch and trained 1M steps instead of 400K, so data alone is not isolated; +0.23 to +0.25 dB (SCNet, +235 songs); +0.73 dB bass (Moises-Light, +235 songs) | MUSDB-p | [HTD], [MELV], [SCN], [MLIGHT] | Needs licensed multitracks and GPU time; owner spending decision | Measured by authors [C] |
| Per-stem fine-tuning | +0.20 to +0.25 dB (HTDemucs, [HTD]); +0.28 dB (time-only Demucs in the Hybrid Demucs paper, 6.83 to 7.11, [HYB]) | MUSDB-p | [HTD], [HYB] | Training cost; one model per stem | [C] |
| Label cleaning and loss truncation (drop the worst chunks, then filter training stems with the model) | +1.21 dB on label-noise set, +0.42 dB on bleeding set (single model); CCOM 4.96 to 7.46 over four steps | SDX23 corrupted sets | [SDX23] | Training only | [C]: kuielab's own ablation (its Table 11) and CCOM's own ladder, reported in the challenge paper; only the final leaderboard scores are [M] |
| Training augmentation | Remix: +0.7 dB; extra polarity, pitch, shift, channel flip: drums 8.12 to 9.17 (+1.05) | MUSDB-p | [HTD], [MLIGHT] | Training only | [C] |
| Loudness / limiter augmentation (LimitAug) | Reduced the drop on loud masters; size NOT FOUND in our notes. The drop itself: drums 11.73 (normal) to 9.22 (heavily limited) for one model | MUSDB-HQ, musdb-L, musdb-XL | [JEON] (table parsed, row mapping inferred) | Training only | [C] |
| More frequency bands | +0.27 dB MS vocals (PolarFormer 62 to 124 bands) | MS | [ALG] | New model | [C] |
| Per-stem routing and cascade (vocals first, then drums, bass, other from mix minus vocals) | +0.26 bass, +0.29 drums, +0.79 other over the best single Demucs | MS | [MDX23P] | Confounded with ensembling; vocal errors flow into the instrumental | [C] (author's paper); no clean ablation published |
| Ensemble, average | +0.1 to +0.5 dB over best single (MDX23: +0.43 / +0.46 on SY; +0.12 / +0.20 on MS); MVSEP 2025.06 +0.53 dB vocals over best single listed | SY, MS | [MDX23P], [MS-V] | N times the compute; **bleedless was lower in every MVSEP pair we checked**: drums ensemble 39.74 vs SW alone 43.71; bass ensemble 36.52 vs SW 39.70; vocal ensemble 36.39 vs 124 bands 39.19 ([E8376], [E8375], [E8374], [E10197]). That averaging itself causes the drop is our inference [I]: these ensembles include SCNet XL, whose own drum bleedless is 24.45 ([E8446]), so a leaky member may explain it. The newest single beat the ensemble on SY ([SY1]). Our blends lost on the judge on all three hard windows [U] | Measured |
| Ensemble of different architectures vs same architecture | +0.30 to +0.37 dB | MUSDB-p | [HYB] | Compute | [C] |
| Max-spec / min-spec fusion | No SDR table published. MVSEP offers "High Fullness" ensemble variants that trade bleedless for fullness at a small SDR cost; our researcher's per-pair deltas could not be reproduced from [ALG] or [ALG49], so no numbers are given here | MS | [ALG] | A fullness vs leak dial, not a gain. Our "smaller of ep_17 and SCNet per cell" added nothing (EDM 6.6, metal 6.7) [U] | Community claim plus MVSEP variants |
| Ensemble weights | Hand-set in MDX23 (e.g. vocals 12 / 8 / 3); no selection method published | n/a | [MDX23P] | Overfit risk on small sets | NOT FOUND (method) |
| Band mixing between models (low band from A, high from B) | No published measurement | n/a | [DT] (claims only) | Unknown | NOT FOUND |
| Test-time augmentation (shifts, polarity flip) | Shifts 1 to 10 at the same overlap: 0.00 to +0.06 dB; SW with TTA vs without: +0.06 vocals, confounded | MS | [MDX23P], [SDX23], [MS-V] | 2x compute per flip | Measured, tiny |
| Overlap (chunk overlap-add) | HTDemucs 25% to 95%: +0.19 bass, +0.17 drums, +0.10 other; TFC-TDF v3: +0.14 SDR / +0.23 cSDR at 3.8x slower; 124 bands 50% to 87%: +0.06 vocals | MS, MUSDB-p | [MDX23P], [TFC], [ALG] | Linear compute | Measured |
| Longer training context | HTDemucs 3.4 s to 7.8 s: +0.6 dB; Moises-Light 6 s to 9 s: +0.24 dB, mostly bass | MUSDB-p | [HTD], [MLIGHT] | Training choice | [C] |
| Phase handling (phase fixer, Wiener) | Phase fixer: no measurement. Wiener: hurts hybrid Demucs (no numbers); about +0.5 dB for Open-Unmix from a secondary, unverified source | n/a | [HYB], [DT] | Song-dependent | Community claim |
| Residual subtraction (instrumental = mix minus vocals) | No published comparison against a direct stem | n/a | [MDX23P] | Inherits every error of the subtracted stem | NOT FOUND (gain) |
| De-bleed, de-reverb, de-noise post-models | No numbers beyond file names | n/a | [ZT], [DT], [UVR5UI] | Can remove wanted sound | Claim only |
| Generative refinement after separation | +0.57 dB (9.84 to 10.41) | MUSDB-p | [DIFF] | Training and new code | [C] |

**Plain reading [I].** The large, proven gains (1 to 3 dB) come from training data and training length. Inference tricks are small (0.0 to 0.3 dB) except routing (+0.3 to +0.8 dB, confounded). Averaging ensembles add SDR, and on every MVSEP pair we could check they also had lower bleedless. Whether averaging causes that, or the leaky SCNet member inside them does, is not separated by any source, so it stays an inference. It fits our blends losing on a leak judge.

## 4. Why EDM, metal and world score low: one mechanism measured by us, the rest unproven

**What is known.** No public source gives per-genre SDR for any modern separator (BS-RoFormer, Mel-RoFormer, SCNet, SW, Mega53, MVSEP ensembles). MoisesDB reports per stem only and has no metal genre; its per-stem spread is 2 to 3 dB between songs, so genre and song effects are mixed up in every published average ([MOISESDB]). The only per-genre analysis found is a 71-song MoisesDB study whose numbers sit in an unreadable figure; its Electronic bucket is about 5 songs ([VARD]). MDX21 reports that its K-pop and Electro songs were "considerably worse", and the authors only "assume" it is because of electronic sounds ([MDX21F]). MS has EDM-family and world-family tags but no metal tag and no per-genre scores ([QC]).

**What we measured [U]** ([STUDY]):

| Window | Judge | Failing leaks (judge fails into drums at -28 dB, others at -20) | Effect of model swaps |
|---|---|---|---|
| EDM | 6.7 | Vocals in drums -24, melody in drums -25 (both fail); drums in vocals -24 (warn) | SCNet drums cut melody-in-drums to -34 but raised vocals-in-drums to -22; BS Conformer lowered both drum leaks for +0.1 |
| Metal | 7.0 | Melody in drums -25 (fails); drums in melody, vocals in melody, melody in vocals -25 (warn) | Melody in drums stayed -24 to -25 for every architecture: attention, RNN, direct output. Tonal cut cannot catch it; `sustained` read -90 dB |
| Funk/world | 7.0 | Leak table NOT FOUND in the earlier study | Mel-Band vocals 7.2 vs Mega53 7.0 |

The other four genres score 9.1 to 9.6. Each genre is one 60 s window, so each genre result is one song [I].

**Mechanisms, with marks**

| Mechanism | Genres | Evidence | Mark |
|---|---|---|---|
| Distorted guitar is broadband and noisy, so it shares the drums' attack band and gets assigned to drums | Metal, rock | Our flat -24 to -25 dB across four architectures; authors' interpretation that drums are harder in rock and electronic "due to distortion, reverb" ([VARD]); vendor page calls metal "the hardest" with no data ([DSPLIT]) | [U] for the leak, [I] for the cause, [C] for the literature |
| 808, sub and synth bass overlap the kick around 40 to 120 Hz | EDM, rap, reggae | Authors' interpretation of bass difficulty "due to the overlap with kick drums" ([VARD]); vendor blog claims ([BEATS]) | [C] |
| Sidechain pumping | EDM | No paper found; a vendor claims sidechained mixes are easier ([BEATS]) | NOT FOUND |
| Loud mastering and limiting | EDM, metal | Drums dropped from 11.73 to 9.22 dB median SDR on a heavily limited copy of MUSDB for one model ([JEON]); MoisesDB training songs are unmastered ([MOISESDB]) | [C]; EDM and metal being louder than our other windows is [I] until measured |
| Training data light on these genres | All three | An early Demucs training set was 4% heavy metal, 0% electronic or world ([DEM19]); MoisesDB skews to pop, rock and singer-songwriter ([BANQ]); MUSDB18 is Western-pop focused ([MDX21F]); extra, more varied data lifted MDX21 from 7.33 to 8.33 ([MDX21F]) | [C] |
| Non-Western instruments missing from training | World | Most systems "trained to process Western instruments only" ([NAMB]); Carnatic research uses Western-trained models; a U-Net on Carnatic scored 6.10 dB ([CARN]); Spleeter fine-tuned on Carnatic studio stems gained only 0.20 dB ([SANID]); no numbers exist for oud, darbuka, sitar, tabla, gamelan or kora | [C]; for our funk/world window it is [I] |
| EDM vocal chops, vocoders, layered synths | EDM | Community anecdotes only ([DT]) | [C] |

**Who is reported to do better**

| Claim | Mark |
|---|---|
| SW has the highest MS drum bleedless among models whose weights circulate (43.71) ([E8374]) | [C] |
| SW captures synth bass where MVSEP's Synth model does not | [C via DT] |
| Rifforge Mel-RoFormer is tuned for metal vocal/instrumental, SDR 14.24 on an unstated set ([SESA]) | [C via DT] |
| SCNet Large was best for bass and drums on a MoisesDB subset; Mel-RoFormer won vocals on 97% of songs ([VARD]) | [C] |
| MVSEP Lead/Rhythm guitar 9.21; Electric Guitar model picks synth leads but gets tripped by FX | [C via DT] |
| A purpose-trained model on about 100 synthetic Brazilian mixtures separated surdo at 17.57 dB ([NAMB]) | [C] |
| LimitAug reduced the loss on loud masters ([JEON]) | [C] |
| gilliaan's bowed-strings model says its training includes metal, Arabic and Asian music | [C via DT] |
| MVSEP has sitar and bagpipe models with no numbers | [C via DT] |

**Our reading [I].** Metal's drum leak did not move with architecture, which points at training data, not network design. EDM's failures split into two different leaks (vocals in drums and melody in drums) that respond differently to different models, so EDM may yield to routing and cascades before training. World is the least understood: we do not even have its leak breakdown.

## 5. Ranked measurement queue: diagnose, then SW drums, then cascades

Our current settings, for reference: `overlap: 2.0` (50% overlap) and a single test-time run (no TTA) in `src/djai/lean/stems_local.py`. The other agent measures audio; this is its queue. Each step is checked the same way: judge score and all six leak numbers on the seven windows (EDM, metal and funk/world first), plus the known-stem bench (songs 0 and 1), plus owner listening for any step that changes a verdict. A step is kept only if it raises a hard genre without dropping an easy genre, and the owner's ear decides ties. Expected gains are published numbers on public test sets; none is a promise for our windows.

| Order | Rule | Expected gain (published) | How to verify |
|---|---|---|---|
| 0 | **When a hard window fails, first split each failing leak into bands (below 120 Hz, 120 Hz to 2 kHz, above 2 kHz) and log loudness (LUFS and peak-to-loudness), and add two more windows each for EDM, metal and world, because** the published explanations point to different causes (kick vs bass overlap, broadband distortion, loud mastering) that call for different fixes ([VARD], [JEON]), and one window per genre cannot separate genre from song when songs vary by 2 to 3 dB ([MOISESDB]). Also produce the missing funk/world leak table. | None directly. It decides which of steps 3 and 4 apply. | Leak per band per window; loudness of the 3 hard windows vs the 4 easy ones. |
| 1 | **When the failing leak is into the drum stem (EDM, metal), use BS-Roformer SW drums in place of ep_17, because** it has the highest MS drum bleedless of any model whose weights circulate. At ep_17's overlap 2 (chunk size still differs: 588800 per [E10847] vs ep_17's 485100), the same public re-upload of SW, submitter not named, scores drums 14.04 dB, bleedless 43.82, fullness 14.26 [M] ([E10847]), against ep_17's 11.29, 37.28 and 12.50 [M] ([E7762]): +2.75 dB. MVSEP's own SW entry (14.11, 43.71, [E8374]) is [C] at a different chunk size, so it is not the comparison to use. Fullness matters too: our melody is a residual, so drums the model misses land in melody [I]. One SW run also gives bass, guitar and piano heads for steps 3 and 4. | MS, like for like at overlap 2: +2.75 dB drums SDR, +6.5 bleedless points ([E10847] vs [E7762]). MS songs may overlap SW's undisclosed training data ([QC]). Per-genre effect unknown; MS has no metal tag. | All 6 leaks, especially melody-in-drums and drums-in-melody; known-stem drums vs 19.3 dB; CPU time vs ep_17's 338 to 409 s per window. Weights from a re-upload, licence unknown, owner-accepted. |
| 2 | **When vocals leak into drums (EDM vocals in drums -24 dB), separate drums from the instrumental (mix minus our vocal stem) instead of the full mix, because** vocals-first cascading is the documented SDX23 recipe and led the best single Demucs by +0.29 dB drums, +0.26 bass, +0.79 other on MS ([MDX23P]). | +0.3 dB SDR range on MS, confounded with ensembling. | EDM vocals-in-drums; check no other leak worsens, since vocal misses now enter the drum input. |
| 3 | **When step 0 shows the metal drum leak is broadband (not below 120 Hz), subtract the guitar first (SW guitar head, GTR 9.01; open xlancer 8.60; Mega53 guitar 8.25) and separate drums from mix minus guitar, because** a model swap alone left metal's melody-in-drums flat across four architectures [U], and MVSEP says filtering other stems first improves drums, bass, guitar and piano in its All-In ensemble ([ALG]), while its Mega53 page advises re-extracting with narrower models ([M53]). | No published number. Community claim only. | Metal melody-in-drums and drums-in-melody both: guitar errors can take cymbal energy with them [I]. |
| 4 | **When step 0 shows the EDM drum leak sits below 120 Hz (808 or synth bass in the kick), take bass out first with the strongest bass model (SW bass, MS 14.62, bleedless 39.70; or Mega53, 24.5 dB on our bench below 120 Hz) and separate drums from mix minus bass, because** kick vs bass overlap is the stated electronic-music failure ([VARD]) and the community reports bass-first removal fixed synth-bass leakage ([DT]). Compare SW bass with Mega53 bass in the same run. | No published number. Claim only. | EDM melody-in-drums below 120 Hz; bench bass below 120 Hz vs 24.5 dB. |
| 5 | **When drums leak into vocals (EDM drums in vocals -24 dB), test the downloadable vocal-bleedless leaders, unwa Leap Xe (MS 11.79, bleedless 38.07, fullness 18.14) and unwa Big Beta 7 (38.77 bleedless), against Mega53 and Kim Mel-Band, because** they beat Kim's 36.75 to 36.99 bleedless on MS ([E10846], [DT]) and Kim already read 8.40 vs Mega53's 8.34 on our judge [U]. | +1 to +2 bleedless points on MS over Kim. | Drums-in-vocals and melody-in-vocals on all 7 windows; known-stem vocals vs 19.5 dB. |
| 6 | **When two recipes win different genres by more than the gap between repeat runs, route per genre, because** per-stem model selection beat every single model on a MoisesDB subset ([VARD]) and our own table already shows different winners (Mel-Band vocals 7.2 vs 7.0 on world; BS Conformer 6.8 on EDM but 4.0 on metal) [U]. | Our data: +0.1 to +0.2 per routed genre so far. | Needs a runtime genre decision; score each route on the added windows from step 0. |
| 7 | **When CPU budget allows, raise overlap from 2 (50%) to 4 (75%), because** overlap is the one inference setting with a measured gain: +0.10 to +0.19 dB per stem for HTDemucs 25% to 95% and +0.06 dB for MVSEP's 124-band model 50% to 87% ([MDX23P], [ALG]). Skip TTA: shift averaging adds 0.00 to 0.06 dB at double the cost ([SDX23]). | +0.05 to +0.2 dB SDR. Small effect on leak expected [I]. | Judge and bench; full-song CPU time (today 20 minutes per audio minute). |
| 8 | **When single models are settled per stem, try ensembles only as min-spec of two bleedless leaders, never average, for leak-limited stems, because** averaging lowered bleedless in every MVSEP pair checked (drums 39.74 vs 43.71; bass 36.52 vs 39.70) ([E8376], [E8375], [E8374]) and our averaged blends lost on all three hard windows [U]. | +0.1 to +0.5 dB SDR for averages ([MDX23P]); bleedless effect of min-spec unknown. | Same leak table; drop if no hard-genre gain, as min of ep_17 and SCNet already gave none [U]. |
| 9 | **When a specific leak survives steps 1 to 8, try the matching post-model (unwa Bleed Suppressor, anvuew de-reverb), because** they target leak and reverb directly ([UVR5UI], [HF-DEREV]); no published number exists. | Unknown. | That leak only; owner listening, since these can remove wanted sound. |
| 10 | **When no inference step lifts a hard genre to 8, fine-tune the best runnable checkpoint on genre-matched multitracks with limiter augmentation and loss truncation, because** data is the largest documented lever (+1.28 dB from 800 extra songs, [HTD]; +1.21 dB for Mel-RoFormer, though that run also trained longer with a bigger batch, [MELV]; fine-tuning alone gives +0.20 to +0.28 dB, [HTD], [HYB]; +1.21 dB from loss truncation on noisy labels, [SDX23]; a narrow purpose-trained model hit 17.57 dB on its own instrument, [NAMB]). This needs an owner spending decision and stems we are allowed to use; we hold none for these genres ([STUDY]). | +1 to +2 dB on public sets; genre effect unknown. | Same protocol, on windows not used in training. |

**What the target needs [I].** EDM must gain 1.3 points and metal and world 1.0 each, while the 9.1 to 9.6 genres hold. No inference technique in the public record is measured at that size; the closest single lever is a better drum model (step 1), and the only levers with published gains of 1 dB or more are training levers (step 10).

## Conclusion

Two things change how we should spend measurement time. First, the public leaderboards and our judge reward different things: SDR rewards fidelity and averaging, while our judge and MVSEP's bleedless reward clean stems, and the ensembles we checked had lower bleedless than their best member (cause not separated: they include leaky SCNet) [I]. So "top of the leaderboard" is the wrong shopping list; "top bleedless per stem that we can run" is the right one, and on drums that is SW by a wide margin over what we run. Second, metal's leak is flat across every architecture we tried, which makes it the clearest sign in our own data that some hard-genre failures are a training-data problem. If steps 1 to 5 move EDM but not metal, that is evidence for the owner's later spending decision, not a reason to keep swapping models.

## Sources

[STUDY]: https://github.com/ahmadmhdnabilalzain-bot/djai-engine/blob/claude/stem-models-research-20261105/docs/STEM-MODELS-RESEARCH.md
[ALG]: https://mvsep.com/en/algorithms
[ALG49]: https://mvsep.com/algorithms/49
[ALG43]: https://mvsep.com/algorithms/43
[M53]: https://de.mvsep.com/algorithms/135
[NEWS64]: https://mvsep.com/news/64?lang=en
[QC]: https://de.mvsep.com/en/quality_checker
[MS-V]: https://mvsep.com/quality_checker/multisong_leaderboard?sort=vocals
[MS-D]: https://mvsep.com/quality_checker/multisong_leaderboard?sort=drums
[MS-B]: https://mvsep.com/quality_checker/multisong_leaderboard?sort=bass
[MS-O]: https://mvsep.com/quality_checker/multisong_leaderboard?sort=other
[SY1]: https://mvsep.com/quality_checker/synth_leaderboard?ensemble=0
[SYE]: https://mvsep.com/quality_checker/synth_leaderboard?ensemble=1
[SY26]: https://mvsep.com/quality_checker/leaderboard/synth_vocals_2026/?sort=vocals
[GTR]: https://mvsep.com/quality_checker/leaderboard/guitar/?sort=guitar
[PNO]: https://mvsep.com/quality_checker/leaderboard/piano/?sort=piano
[MUSDB-LB]: https://mvsep.com/quality_checker/leaderboard/musdb18/?sort=vocals
[E10197]: https://mvsep.com/quality_checker/entry/10197
[E10255]: https://mvsep.com/quality_checker/entry/10255
[E10147]: https://mvsep.com/quality_checker/entry/10147
[E8693]: https://mvsep.com/quality_checker/entry/8693
[E10846]: https://mvsep.com/quality_checker/entry/10846
[E6877]: https://mvsep.com/quality_checker/entry/6877
[E8504]: https://mvsep.com/quality_checker/entry/8504
[E8374]: https://mvsep.com/quality_checker/entry/8374
[E10913]: https://mvsep.com/quality_checker/entry/10913
[E10972]: https://mvsep.com/quality_checker/entry/10972
[E9385]: https://mvsep.com/quality_checker/entry/9385
[E9933]: https://mvsep.com/quality_checker/entry/9933
[E8362]: https://mvsep.com/quality_checker/entry/8362
[E11142]: https://mvsep.com/quality_checker/entry/11142
[E8446]: https://mvsep.com/quality_checker/entry/8446
[E7762]: https://mvsep.com/quality_checker/entry/7762
[E8376]: https://mvsep.com/quality_checker/entry/8376
[E8375]: https://mvsep.com/quality_checker/entry/8375
[E8200]: https://mvsep.com/quality_checker/entry/8200
[E9245]: https://mvsep.com/quality_checker/entry/9245
[E9979]: https://mvsep.com/quality_checker/entry/9979
[ZT]: https://github.com/ZFTurbo/Music-Source-Separation-Training/blob/main/docs/pretrained_models.md
[ZT-REL]: https://github.com/ZFTurbo/Music-Source-Separation-Training/releases
[ZT-README]: https://github.com/ZFTurbo/Music-Source-Separation-Training
[ZT-AUG]: https://github.com/ZFTurbo/Music-Source-Separation-Training/blob/main/docs/augmentations.md
[REL12]: https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/tag/v1.0.12
[REL15]: https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/tag/v1.0.15
[REL18]: https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/tag/v1.0.18
[REL20]: https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/tag/v1.0.20
[REL21]: https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/tag/v1.0.21
[ISS254]: https://github.com/ZFTurbo/Music-Source-Separation-Training/issues/254
[ISS245]: https://github.com/ZFTurbo/Music-Source-Separation-Training/issues/245
[ZEN-MUSDB]: https://zenodo.org/records/3338373
[ASEP]: https://raw.githubusercontent.com/nomadkaraoke/python-audio-separator/main/audio_separator/models-scores.json
[DT]: https://docs.google.com/document/d/17fjNvJzj8ZGSer7c7OFe_CNfUKbAxEh_OBv94ZdRG5c/mobilebasic
[HF-pcunwa]: https://huggingface.co/api/models?author=pcunwa
[HF-LEAP]: https://huggingface.co/pcunwa/BS-Roformer-Leap
[HF-HYPER]: https://huggingface.co/pcunwa/BS-Roformer-HyperACE
[HF-LARGE]: https://huggingface.co/pcunwa/BS-Roformer-Large-Inst
[HF-BIG]: https://huggingface.co/pcunwa/Mel-Band-Roformer-big
[HF-anvuew]: https://huggingface.co/anvuew/BS-RoFormer
[HF-DEREV]: https://huggingface.co/anvuew/dereverb_mel_band_roformer
[HF-DEUX]: https://huggingface.co/becruily/mel-band-roformer-deux
[HF-becruily]: https://huggingface.co/api/models?author=becruily
[HF-Kim]: https://huggingface.co/KimberleyJSN/melbandroformer
[HF-Gabox]: https://huggingface.co/GaboxR67/MelBandRoformers
[HF-SYH]: https://huggingface.co/api/models?author=SYH99999
[HF-SYH4]: https://huggingface.co/SYH99999/MelBandRoformer4StemFTLarge
[HF-Aname]: https://huggingface.co/api/models?author=Aname-Tommy
[HF-ANAME4]: https://huggingface.co/Aname-Tommy/melbandroformer4stems
[HF-HUGE]: https://huggingface.co/Aname-Tommy/Huge-SCNet-4stems
[HF-Sucial]: https://huggingface.co/Sucial/Dereverb-Echo_Mel_Band_Roformer
[HF-MINI]: https://huggingface.co/HiDolen/Mini-BS-RoFormer-V2.5-46.2M
[HF-SWF]: https://huggingface.co/FractalSurfer/BS-RoFormer-SW-6stem
[HF-SWE]: https://huggingface.co/enerjazzer/BS-ROFO-SW-Fixed
[SESA]: https://huggingface.co/spaces/NeoPy/SESA_Fast_Separation/blob/main/models_config.py
[UVR5UI]: https://huggingface.co/spaces/fasooo/UVR5_UI/blob/main/assets/models.json
[UVR]: https://github.com/Anjok07/ultimatevocalremovergui
[TRV]: https://github.com/TRvlvr/model_repo
[DEMUCS]: https://github.com/facebookresearch/demucs
[DEMW]: https://github.com/adefossez/demucs/commit/829d2189
[SCNET-G]: https://github.com/starrytong/SCNet
[SPL]: https://github.com/deezer/spleeter
[MDXNET]: https://github.com/kuielab/mdx-net
[UMX]: https://github.com/sigsep/open-unmix-pytorch
[ZEN-XUMX]: https://zenodo.org/records/4740378
[ZEN-RESUNET]: https://zenodo.org/records/5804160
[APOLLO-G]: https://github.com/JusperLee/Apollo
[BANDIT-G]: https://github.com/kwatcharasupat/bandit
[BSR]: https://arxiv.org/abs/2309.02612
[MEL]: https://arxiv.org/abs/2310.01809
[MELV]: https://arxiv.org/abs/2409.04702
[SCN]: https://arxiv.org/abs/2401.13276
[HTD]: https://arxiv.org/abs/2211.08553
[HYB]: https://arxiv.org/abs/2111.03600
[MDX21O]: https://arxiv.org/abs/2108.13559
[MDX21F]: https://www.frontiersin.org/journals/signal-processing/articles/10.3389/frsip.2021.808395/full
[TFC]: https://arxiv.org/abs/2306.09382
[MDX23P]: https://arxiv.org/html/2305.07489v2
[SDX23]: https://arxiv.org/abs/2308.06979
[BANQ]: https://arxiv.org/abs/2406.18747
[APOLLO-P]: https://arxiv.org/abs/2409.08514
[RESUNET]: https://arxiv.org/abs/2109.05418
[BSRNN]: https://arxiv.org/abs/2209.15174
[DTT]: https://arxiv.org/abs/2309.08684
[MLIGHT]: https://arxiv.org/abs/2510.06785
[SUB]: https://arxiv.org/abs/2611.08130
[TSBM]: https://arxiv.org/abs/2409.06245
[WSA]: https://arxiv.org/abs/2510.25745
[WSA-G]: https://github.com/smulelabs/windowed-roformer
[WSA-HF]: https://huggingface.co/smulelabs/windowed-roformer
[E10847]: https://mvsep.com/quality_checker/entry/10847
[E8355]: https://mvsep.com/quality_checker/entry/8355
[DIFF]: https://arxiv.org/abs/2412.06965
[SAM]: https://arxiv.org/abs/2512.18099
[MOISESDB]: https://arxiv.org/abs/2307.15913
[VARD]: https://arxiv.org/pdf/2410.20773
[JEON]: https://arxiv.org/pdf/2208.14355
[DEM19]: https://arxiv.org/pdf/1909.01174
[NAMB]: https://arxiv.org/abs/2503.04995
[CARN]: https://archives.ismir.net/ismir2023/paper/000065.pdf
[SANID]: https://arxiv.org/html/2501.06959v1
[DSPLIT]: https://drumsplit.pages.dev/guides/best-drum-separator-for-metal-drummers
[BEATS]: https://beatstorapon.com/blog/how-to-remove-bass-from-a-song/

Source list in plain view (the bracketed keys above are clickable reference links):

| Key | Link |
|---|---|
| STUDY | Project study of 5 Nov 2026, branch `claude/stem-models-research-20261105`, `docs/STEM-MODELS-RESEARCH.md` |
| ALG, ALG49, ALG43, M53, NEWS64, QC | MVSEP algorithm, news and quality-checker pages |
| MS-*, SY*, GTR, PNO, MUSDB-LB, E#### | MVSEP leaderboards and entry pages, read 8 Nov 2026 |
| ZT, ZT-*, REL##, ISS### | ZFTurbo Music-Source-Separation-Training docs, releases and issues |
| ASEP | python-audio-separator `models-scores.json`, medians recomputed by our researcher |
| DT | deton24 community guide, edit dated 08.11.26, partly read |
| HF-* | Hugging Face model repos and author listings |
| Paper keys | arXiv, Frontiers and ISMIR papers listed above |
