# Training data and checkpoint licences for an own 3-stem separator

Researched 3 December 2026 for Sonobolt (code name DJAI). Question: which data may train a model that a paid commercial
service (UAE launch) then uses, and what is the licence status of the open checkpoints we might fine-tune from.
**This is not legal advice.** Research only: no audio was downloaded, nothing was trained, nothing was spent.

**How each claim was sourced (read this before trusting a row).**
`[R]` = quoted from a primary page already read and stored in this repo (LICENCE-SAFE-SET.md, third_party NOTICE files).
`[S]` = seen in a web-search result snippet this session; the primary page was not opened. `[M]` = from memory, not
re-checked. Why: Firecrawl was out of credits, Zenodo and the other GitHub repositories were blocked for this session
(proxy 403). Every `[S]`/`[M]` row needs a first-hand read of the host page before money is spent on it.

## 1. Datasets

Stems: V vocals, D drums, B bass, O other/melody. Hours are as published unless marked.

| Dataset | Stems | Size | Genres | Licence (quote) | Commercial model training? | Source |
|---|---|---|---|---|---|---|
| MUSDB18 / MUSDB18-HQ | V D B O | 150 tracks, about 10 h (DSD100 + MedleyDB tracks) [M] | pop/rock, some metal, hip-hop | Zenodo "tracks can only be used for academic purposes", access `other-nc` [R] | **NO** (educational/academic only) | https://zenodo.org/records/3338373 |
| MoisesDB | V D B + up to 10 stems | 240 tracks, 45-47 artists, 12 genres, about 14 h [S/M] | broad, incl. EDM, Latin | README and HF card: CC BY-NC-SA 4.0; GitHub metadata "other", text of a "Non-Commercial Research Community" licence: "cannot use the material for any commercial purposes or financial gain" [S]. Mirrored in [R] | **NO** | https://github.com/moises-ai/moises-db |
| MedleyDB 1.0 / 2.0 | V D B O, instrument labels | 122 + 74 multitracks (about 196) [M] | many, incl. world | "free of charge for non-commercial research use only ... Creative Commons Attribution Noncommercial" (by-nc-sa 4.0) [S] | **NO** | https://steinhardt.nyu.edu/marl/research/resources/medleydb |
| MDB Drums | drum stems + transcription | 23 MedleyDB tracks [M] | rock/pop | Derived from MedleyDB; derivative lists CC BY-NC-SA 4.0, one paper note says plain "Creative Commons Attribution" [S] | **NO** (assume NC-SA) | https://zenodo.org/records/1117372 |
| DSD100 | V D B O | 100 tracks, about 6 h [M] | pop/rock | No grant of its own; defers to Cambridge-MT [R] | **NO** (unverified) | https://sigsep.github.io/datasets/dsd100.html |
| Cambridge-MT "Mixing Secrets" | full multitracks | about 300 songs [S] | pop, rock, hip-hop, many | Terms page was behind a bot challenge in [R]. Secondary reports: "free of charge for academic purposes", "free to download and use for mixing-practice purposes" [S]. No machine-learning clause found | **NO as published; ASK** (write to Mike Senior for a written training licence) | https://cambridge-mt.com/ms/mtk-faq |
| Open Multitrack Testbed (QMUL) | multitracks | hundreds [M] | many | Each track carries its own licence, including NC [R]; site 403/502 | **ASK per track** | https://multitrack.eecs.qmul.ac.uk |
| ccMixter | mix + 2 or more stems | 76 CC BY 2.5/3.0 songs and 1 CC0 [R] | remix culture, electronic | CC BY 2.5/3.0 per upload | **YES by licence**, but file host returns 403 to scripts and `robots.txt` disallows `/api/` [R]; **ASK** the site for a bulk grant. Many items are SA/NC: filter per item | https://ccmixter.org |
| Slakh2100 / redux | 4 to 8+ synthetic stems, no vocals | 2100 tracks, about 145 h mix; redux 1710 tracks [S] | Lakh MIDI, all genres | Audio CC BY 4.0 [R]; Zenodo licence text not re-read. Rendered from Lakh MIDI, whose compositions are scraped, not licensed [R] | **ASK** (audio licence YES; composition rights of the MIDI unresolved; zero vocals) | https://zenodo.org/records/4599666 |
| E-GMD | drums only (mix) + MIDI | 444 h, 43 kits, 45,537 clips [S] | drum performances | "made available under a Creative Commons Attribution 4.0 International (CC BY 4.0) license" [S] | **YES** (drums). Drum-only: no non-drum material in the mix | https://magenta.tensorflow.org/datasets/e-gmd |
| StemGMD | 10 isolated drum-kit stems | 1,224 h [S] | drum performances | HF card says CC-BY-4.0 (third-party mirror, not the authors) [S] | **YES, verify on authors' release** | https://huggingface.co/datasets/schismaudio/stemgmd |
| Groove MIDI (GMD) | MIDI + e-kit audio | 13.6 h [M] | drum performances | CC BY 4.0 [M] | YES (drums, small) | https://magenta.tensorflow.org/datasets/groove |
| ENST-Drums | drum stems + video | about 3 drummers, about 1.5 h [M] | drum solos, accompaniment | "User licence", terms behind a login [S]; marked NC in [R] | **NO** | https://adasp.telecom-paris.fr/resources/2009-11-25-enst-drums |
| URMP | per-instrument stems | 44 pieces [M] | classical chamber | CC0 (Zenodo/Dryad mirror) [R] | YES by licence; **useless** (no drums, bass, vocals) | https://zenodo.org/records/5034983 |
| DnR (Divide and Remaster) v1/v2/v3 | speech, music, effects | v3: 6000 train clips per language [S] | film/podcast style; music from FMA | v3 paper: dataset "CC BY-SA 4.0", only PD, CC BY, CC BY-SA, Open Audio, Free Art sources [S]. Zenodo v1/v2 snippets showed no licence | **ASK**: share-alike, and music stem is a mix (no drum/bass split). Not a fit for 3 stems | https://arxiv.org/abs/2407.07275 |
| FMA / Jamendo (MTG) | full mixes only | 100k+ tracks | all | Mixed CC per track incl. NC, ND, SA [R] | Mixes only: useful for unsupervised/self-training, not for stems; per-track filter needed | https://freemusicarchive.org |
| The Spheres | multitrack orchestra, 23 mics | just over 1 h [S] | classical only | "CC BY 4.0" per search summary, not seen on the record [S] | Licence plausibly YES; **useless** (no drums, vocals) | https://zenodo.org/records/17347681 |
| SynthSOD, ChoralSynth, KRAISLER, ChoraleBricks, GuitarSet, VocalSet | orchestra / choir / single instruments | small | classical, solo | CC BY or CC BY-SA 4.0 [R/S] | Licence mostly YES; none has a drum/bass/pop vocal mix. Not useful | see LICENCE-SAFE-SET.md |
| **Our own licence-safe set** | D B V O real multitrack | 30 tracks: CC0 8, CC BY 4.0 18, CC BY 3.0 4 [R] | EDM/DnB/house 15, indie 9, other 6 | Per-track licence in `licence_safe_index.json`, attribution in `third_party/licence-safe-music/NOTICE.md` | **YES** (attribution needed for CC BY) | repo |

**2025-2026 search result: no new large permissive pop/rock/EDM multitrack dataset was found.** New releases are
orchestral (The Spheres, SynthSOD, QuartSet [S]) or non-commercial. Nothing replaces MUSDB/MoisesDB for the 3 stems.

**Hours in our own set** (computed from `licence_safe_index.json`, longest file per role per track, 30 tracks, one
pass, no window cutting): drums 1.8 h, bass 1.7 h, vocals 0.9 h (17 tracks), melody 1.8 h. Total about 1.8 h of music.
The set is also our only held-out evaluation material (HELDOUT-LICENCE-SAFE.md), so training on it removes the test set.

## 2. Synthetic route

- **Rendered MIDI.** Slakh (Manilow et al., WASPAA 2019, https://arxiv.org/abs/1909.08494): training on Slakh alone
  "does not lead to strong separation performance on the MUSDB18 test set"; it helps as extra data on top of real
  data [S]. A 2024 drum-transcription study found Slakh gave the largest synthetic-to-real gap, blamed on simplistic
  MIDI [S] (https://arxiv.org/abs/2407.19823). Stereo work on Slakh notes constant-power panning is not real mixing [S].
- **Remixing (random re-combination of real stems).** The Demucs line of work uses it, plus pitch/tempo shift and
  channel swaps, and reports gains on MUSDB [M, not re-verified]. It needs real stems, so it multiplies our 1.8 h
  rather than replacing it. It does not make illegal stems legal.
- **How much data helps.** MODEL-LANDSCAPE.md (line 341): about +1.28 dB from 0 to 800 extra songs (HTDemucs);
  +1.21 dB vocals for Mel-RoFormer with MoisesDB + 1,433 songs, but batch and steps also changed. Scale needed is
  hundreds of real songs, not 2 hours.
- **Licence-clean building blocks.** CC0 / CC BY loops and one-shots (Freesound, Wikimedia Commons; the repo already
  holds a "constructed kits" idea, LICENCE-SAFE-SET.md), E-GMD and StemGMD drums (CC BY 4.0) mixed over rendered
  bass/melody. Soundfonts and sample instruments: licence per library, **each needs a first-hand read** (not checked
  this session; FluidR3 and GeneralUser GS are widely described as permissive [M]). Rendering a MIDI file also
  needs the composition to be free: use our own or CC0 MIDI, not Lakh.
- **Honest limit.** Nobody has published evidence in this session that a purely synthetic corpus reaches real-music
  quality. Treat synthetic data as a drums/bass booster and as augmentation, then fine-tune and evaluate on real
  licence-safe music. Vocals are the gap: no synthetic source (singing synthesis) is cleared, and our real vocals are 0.9 h.

## 3. Checkpoints (weights, not code)

| Checkpoint | Exact statement and where | Training data | Verdict |
|---|---|---|---|
| ZFTurbo BS-RoFormer 4-stem `model_bs_roformer_ep_17_sdr_9.6568.ckpt`, release v1.0.12 | Author comment, issue 254 (paraphrased in [R] `third_party/bs-roformer/NOTICE.md`): released "under the MIT licence, as is and without warranty", trained on MUSDB18-HQ; he does not know whether that dataset's licence restricts commercial use of models trained on it. Release pages carry no licence file; `docs/pretrained_models.md` states none. Repo `LICENSE` (MIT) covers code. | MUSDB18-HQ | **ASK**: MIT claim sits in an issue comment, and its data is educational-only. Do not fine-tune on this and call the result clean |
| MVSEP Mega53 open `mvsep_mega_model_bs_roformer_53_stems_v1.ckpt`, v1.0.21 | Issue 245, paraphrased in [R]: weights "under the MIT licence"; he "does not hold copyright in all the training audio"; no legal guarantee or indemnity; commercial integration "at your own risk". | undisclosed | **ASK**: unknown data; author already says he cannot clear it |
| SYH99999 `MelBandRoformerBigSYHFTV1Fast` | HF repo README is only `license: mit` metadata (24 bytes); no LICENSE file, no holder, no data statement [R] `third_party/syh-melband-big-v1/NOTICE.md`. | undisclosed | **ASK**: MIT tag by an uploader, data unknown |
| Kimberley Jensen Mel-Band RoFormer vocals | HF `KimberleyJSN/melbandroformer` tagged `gpl-3.0` per search snippet; mirrors say MIT; a browser toolkit says its RoFormer weights are labelled CC-BY-NC-SA-4.0 [S]. GitHub LICENSE file not read. | not stated here | **NO until read first-hand**: three contradictory labels, one is GPL (copyleft) or NC |
| HTDemucs (Meta) | Repo README: trained on MUSDB HQ plus an internal 800-song set [S]. Author statement on HDemucs weights (issue 327, 23 May 2022, stored in [R] `third_party/hdemucs-musdb/`): "The model weights are not covered by the MIT license, and are provided only for scientific purposes." Whether this extends to HTDemucs was not read. | MUSDB + 800 private songs | **NO** for HDemucs (stated). HTDemucs: **ASK** Meta/author; do not assume MIT |
| Open-Unmix | `umxl`: README "weights are only licensed for non-commercial use (CC BY-NC-SA 4.0)" [S]. `umx`, `umxhq` (MUSDB18 / -HQ): no weight licence found [S]; code MIT [M] | umxl private; others MUSDB | umxl **NO**; umx/umxhq **ASK** (MUSDB-trained) |

**Do dataset licences carry to weights?** Unsettled law. Plausible reading: a model is not a copy of its data, so an NC
data licence limits only the acts it covers (copying, adapting) and contract terms accepted at download. Equally
plausible: an "academic purposes only" grant (MUSDB) is breached by training a commercial product, and a weights
licence cannot exceed the rights the licensor held. ZFTurbo, Defossez (Meta) and Moises each say or imply that the data
terms may bind. Treat weights trained on NC data as NC until a lawyer says otherwise. The owner accepted general
weight-licence risk for the *current* service (DJAI-182, DJAI-185). A product trained on a new corpus is a separate decision.

**Questions to ask the authors.** (1) Full list of training sets and whether each licence allowed commercial model
training. (2) Is the weights licence MIT for all audio-derived content, or only the code? (3) Written confirmation
that no MUSDB/MoisesDB/MedleyDB audio was used. (4) Does the grant allow fine-tuning and redistribution of derivatives?
(5) Will you put the statement in a LICENSE file next to the weights? (6) HTDemucs/Meta: do the "scientific purposes"
terms apply to `htdemucs` and `htdemucs_ft`? (7) Cambridge-MT: written terms for ML training? (8) Moises: a commercial
licence for MoisesDB?

## 4. Bottom line

| Source | Commercial training | D | B | V | O/melody |
|---|---|---|---|---|---|
| Own licence-safe set (30 tracks, CC0/CC BY) | **YES** | 1.8 h | 1.7 h | 0.9 h | 1.8 h |
| E-GMD, StemGMD, GMD (CC BY 4.0) | **YES** (verify StemGMD at source) | up to 444 h (E-GMD) | 0 | 0 | 0 |
| Own renders: CC0/CC BY samples + free MIDI | **YES** after per-library read | as needed (synthetic) | as needed | none cleared | as needed |
| Slakh2100 | **ASK** (audio CC BY, MIDI composition rights open) | about 145 h | about 145 h | 0 | about 145 h |
| ccMixter (CC BY items only) | **ASK** (file host blocks scripts) | unknown, few hours | | | |
| Cambridge-MT, Open Multitrack | **ASK** | 0 until grant | | | |
| DnR, FMA, Jamendo | ASK / mixes only | n/a | n/a | n/a | n/a |
| MUSDB18, MoisesDB, MedleyDB, MDB-Drums, DSD100, ENST-Drums | **NO** | 0 | 0 | 0 | 0 |
| ep_17, Mega53, SYH weights | **ASK** | | | | |
| Kim Mel-Band, HTDemucs, umxl | **NO** until resolved | | | | |

**Usable hours for the 3 stems today:** drums/percussion about 1.8 h real + up to about 444 h solo-drum audio (not
mixes with other stems); bass 1.7 h real (+ synthetic); vocals 0.9 h real, nothing synthetic; melody 1.8 h real
(+ synthetic). Real full-band material is about 1.8 h in all: far below what the +1.2 dB figures above needed
(hundreds of songs). **A from-scratch model on clean data alone is not viable;** a drums-only specialist
(E-GMD/StemGMD over licence-clean backing) is the one stem where clean data is plentiful.

**What a lawyer should confirm (UAE and the hosting countries).**
- Whether training on a dataset whose licence says "academic/non-commercial" is a licence breach, a copyright issue, or
  neither, under UAE law (Federal Decree-Law 38/2021 on copyright; any text-and-data-mining exception, which I am not
  aware of and have not checked) and under the law of each host: Zenodo/CERN (Switzerland and EU), GitHub and
  Hugging Face (US), Internet Archive (US).
- Whether non-commercial terms bind a person who clicked "download" (contract) versus one who got a mirror.
- Whether a trained model counts as a derivative of CC BY-SA (DnR) and CC BY-NC-SA material.
- Whether CC BY attribution can be met for a model (listing authors in docs and a NOTICE file).
- Whether Lakh-MIDI compositions rendered to audio need separate clearance.
- Whether "MIT" weights from an issue comment or a model-card tag give a usable grant, and what indemnity, if any, applies.
- Rights in the vocals of third-party singers in CC0/CC BY tracks that were uploaded by someone other than the artist.
