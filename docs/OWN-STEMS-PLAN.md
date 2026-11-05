# Our own stem separator: plan, costs and gates

Written 5 November 2026. Nothing here has been spent or started. The owner approves the budget. The reasoning behind every design choice is in `docs/STEM-SEPARATION-STUDY.md`.

> **Superseded in direction (DJAI-182, DJAI-185, 5 Nov 2026).** The owner chose existing trained models with our upgrades on top, and no paid training. The US$120/260 budgets below are not approved and nothing is spent. This plan and `src/djai/lean/stems_own/` are kept as reference code, behind `DJAI_STEMS_BACKEND=own`, never a default. Its weights check (`trained_from_scratch` only) would reject pretrained weights; changing that is a future decision.

## 1. The honest summary

- **What's ours today:** the code in `src/djai/lean/stems_own/`, written from papers, and the study. **No trained weights exist yet.** Today's engine stems are all other people's trained weights (section 2).
- **A neural network has to learn from data.** Whether it reaches a target can't be known before training. The best anyone can do is reason out the design, set the pass marks in advance, and stop early when the numbers say so. That's what this plan does.
- **The owner's bar is 8 on `stemcheck` on the first run. I don't expect that first run to reach it.** My estimate is about a 3% chance with lawful public data alone, and about 10-15% with 100 or more real multitrack songs from the owner (section 7).
- **Why so low:** the only separator we measured with a mean of 8 or more on these songs is BS-Roformer SW, trained on a private set, mean 8.52. HTDemucs, trained on 800 real songs, averages 6.3 on five others. We have no real full-band multitracks we may use.
- **Money is not the limit. Data is.** The full run costs about US$120, with a hard ceiling of about US$260, in stages that stop on failure. The first paid stage costs under US$3.
- **It's a better engine even so:** 1.26 minutes per audio minute on this laptop's CPU (measured, untrained), against 10-12 for today's local pipeline.

## 2. Exactly what is and isn't ours

| Item | Ours? | Note |
|---|---|---|
| Model, data, training, inference, render and gate code in `stems_own/` | **Yes** | Written here from papers. No vendored or copied model code |
| Weights | **None yet.** Will be ours | Training starts from random numbers only. `train.py` can't load outside weights. `infer.py` refuses weights without our record |
| Architecture idea | Published | SCNet paper (arXiv 2401.13276), and others in the study. We wrote our own code and copied none |
| PyTorch, NumPy, SciPy, soundfile, soxr, Python | Tools, not ours | Open source, permissive. A test fails if `stems_own` imports anything else |
| FFmpeg | Tool, not ours | Decodes customer files, already in the engine |
| Training audio | **Not ours: the one outside input** | No network can learn without examples of what instruments sound like. Licence-checked per file. Our code-generated stems are ours |

**Flagged for the owner, outside this build:**

- `DJAI_STEMS_BACKEND` still defaults to HTDemucs (third-party weights) or MVSEP (outside service), and `claude/stems-local` uses BS-Roformer 4-stem and Mega53. `own` is opt-in until it passes the gates.
- The rest of the engine also runs other people's trained models: Beat This! for beats and faster-whisper for words. Replacing those isn't in this task. If "no third party" extends to them, that's a separate decision.
- [US12542148B2](https://patents.google.com/patent/US12542148B2/en) (Lemon Inc., ByteDance, granted 3 February 2026) reads on band split plus alternating time and frequency transformers plus complex mask. Our design has no transformers, which is one reason for it. No SCNet patent turned up, but that search was thin. Not legal advice. A patent attorney should look before commercial reliance.

## 3. The model and why this size

**Dual-path sparse-band network, 41.2 M parameters** (`stems_own/model.py`; 41.24 M counted). One model gives drums, bass, other and vocals in one pass, and melody is bass + other. 4096-point complex STFT in, unbounded complex masks out, summing to one so stems sum exactly to the song. Every value is traced to a finding in the study, section 11.

**Why not smaller or larger, from real figures:**

| | 10.3 M (ours, half width) | **41.2 M (chosen)** | 131.7 M (BS-Roformer, GPU test) |
|---|---|---|---|
| Published result, 100 real songs | 9.00 dB | 9.69 dB (+0.69) | 9.80 dB at 72 M |
| Fits 11 s on the A5000 (24 GB, US$0.27/h) | Yes | Yes, batch 2 (estimate below) | **No: out of memory at batch 1** (measured, `docs/GPU-TEST.md`) |
| Inference on this CPU, 8 threads, min per audio min at 50% overlap | 0.44 (measured) | **1.26 (measured)** | 20 (measured, full pipeline) |
| Training step, CPU, 2.75 s audio, batch 1 | 2.45 s | 6.72 s (measured) | |
| Peak RAM in that step | 1.87 GB | 3.13 GB (measured) | |

**Memory calculation.** 3.13 GB at 2.75 s, less about 0.9 GB for the process and model plus Adam, gives about 0.8 GB per audio second in the batch. This is RAM on a CPU, used as an estimate for GPU memory. It's in proportion to the GPU test's 2.55 GB per batch-second at 131.7 M (ratio 3.2 in both). So 0.6 GB + 0.8 GB x batch x seconds, plus 10% reserved:

| Setting | Estimated need | Fits |
|---|---|---|
| 11 s, batch 2 | 20 GB | **A5000 24 GB at US$0.27/h** |
| 11 s, batch 3 | 30 GB | No on 24 GB |
| 11 s, batch 4 (SCNet's own) | 39 GB | A 48 GB A40 at US$0.59/h, which is estimated and not run. Twice the price for the same audio-seconds per dollar at best |

We pick the 24 GB card, batch 2. The first paid gate measures this for real. The GPU test says 0.37 min per audio min for BS-Roformer on that card, which is a rough guide for inference and not a promise. Ours should be well under it, since it's 16 times cheaper on the CPU.

**Why not more parameters:** published gain per parameter falls off, nothing verified sits above SCNet-large in this family, and memory runs out. The gate is about data.

## 4. Data

### 4.1 What's lawful, read at each source (5 Nov 2026)

"Y" means no issue found in what was read. It isn't legal clearance. Some pages were read through a summarising tool, so each licence is re-read at acquisition and recorded per file.

**Use, in the first run**

| Source | Licence | Size | Gives |
|---|---|---|---|
| Our code-generated stems (`render.py`) | Ours | 466 MB per stem-hour | Saw bass, 808, FM bass, supersaw, pluck, pad, bell, beat-locked. Close to real EDM sounds |
| Our sound library (760 files) | CC0 per its manifest | On disk | Drum one-shots for the render |
| [Groove MIDI](https://magenta.tensorflow.org/datasets/groove) | CC BY 4.0, MIDI only | Small | 13.6 h of human drum performance |
| [Big Rusty Drums](https://github.com/sfzinstruments/karoryfer.big-rusty-drums), other Karoryfer kits | CC0 (other kits' own pages to confirm) | 0.9-2.3 GB each | Real drum samples |
| [DrumGizmo Muldjord, DRS, Crocell](https://www.drumgizmo.org/wiki/doku.php?id=kits:muldjordkit) | CC BY 4.0 | 0.35-5.5 GB | Real multi-mic drum samples |
| [ccMixter a cappellas](https://ccmixter.org/terms) | Per upload: about 1,500 CC BY, 24 CC0 by live API count | Unknown until audited | **Real produced vocals, the best lead found.** Exclude NC, covers, AI-tagged, sample-based |
| [ccMixter stems](https://ccmixter.org/terms) | 38 CC BY | Unknown | Real stems |
| [VocalSet](https://zenodo.org/records/1193957) | CC BY 4.0 | 2.1 GB, 10.1 h | Real singers, technique exercises |
| [vocadito](https://zenodo.org/records/5578807), [Dagstuhl ChoirSet](https://zenodo.org/records/3897182), [Choral Singing Dataset](https://zenodo.org/records/1286570) | CC BY 4.0 | 58 MB, 5.1 GB, 937 MB | Singers, harmonies |
| [GuitarSet](https://zenodo.org/records/3371780), [Guitar-TECHS](https://zenodo.org/records/14963133) | CC BY 4.0 | 8.2, 4.1 GB | Real guitar |
| [VSCO 2 CE](https://versilian-studios.com/vsco-community/), [VCSL](https://github.com/sgossner/VCSL), [TinySOL](https://zenodo.org/records/3685367) | CC0, CC0, CC BY 4.0 | 3, small, 1 GB | Real sampled instruments |
| [Freesound](https://freesound.org/help/faq/) CC0 | Per sound | Curated by hand | Loops, singing, percussion |

**Held pending a human check or an answer**

| Source | Why |
|---|---|
| [Open Multitrack Testbed](https://multitrack.eecs.qmul.ac.uk/), about 180 songs in 2014 | The one possible free real full-band set. Per-song Creative Commons. Its site refused automated reading. **Best free lead: someone must read each song's licence** |
| [AAM](https://zenodo.org/records/5794629), [Slakh2100](https://zenodo.org/records/4599666) audio | CC BY datasets rendered with Native Instruments libraries. NI's current EULA, clause 3.1, bars using its products and audio content for AI training. CC BY gives no warranty of title. Whether that reaches a third party's renders: for counsel. **Out until answered.** AAM's MIDI is CC BY and usable |
| [StemGMD](https://zenodo.org/records/7860223) | Rendered with Logic Pro kits. The Logic licences we read don't mention ML; Apple's 2024 GarageBand and Final Cut trial licences ban it; current Logic for Mac unread. **Out until answered** |
| [E-GMD](https://magenta.tensorflow.org/datasets/e-gmd) | Drum-module output, rights behind the sounds unaddressed |
| CC BY-SA sets (The Spheres, SynthSOD) | Share-alike on a model is an open question, and SynthSOD uses Spitfire libraries |

**Excluded**

MUSDB18-HQ (educational only), MoisesDB, MedleyDB, Cambridge-MT, Weathervane, Telefunken (commercial use barred), MTG-Jamendo, DSD100, IDMT-SMT-Drums, ENST-Drums, MDB Drums, CSD, OpenSinger, M4Singer, Opencpop, PopCS, KiSing, GTSinger, jaCappella (paid only), Looperman (its terms bar training), Free Music Archive (terms bar data mining), and any model's estimated stems. Speech sets are lawful but not used: adding 460 h gained 0.1 dB.

**Arabic is out of this build by owner decision.** The design stays open: adding Arabic means adding manifest entries and held-out songs. No code changes.

### 4.2 The gap

No permissive set of real full-band songs with stems was verified. So this first run trains on real vocals and real single instruments, mixed with code-rendered parts. The one published test of synthetic-only training on real music (Slakh, old 16 kHz BLSTM) came out 1.5-1.9 dB below real data. Nobody has published a modern separator trained this way and tested on commercial songs.

### 4.3 What the owner's own multitracks would add

**This is the largest single thing that can raise the chance.** Song count is what matters, and diversity beats hours: 90 h from 86 songs matched about 3,000 h from a reduced pool.

Most useful, in order, non-Arabic for this build (Arabic welcome later):

1. Modern pop, dance and EDM sessions with a separate lead vocal.
2. Hip-hop and R&B with 808s and bass as separate tracks.
3. Anything with sidechain, layered synths and vocal chops, printed wet.
4. Live-band sessions, labelled as having bleed.

**Per song:**

- WAV, 24-bit, session rate, all files the same start and length, stereo kept.
- Final master, pre-master mix, and stems that null against the pre-master mix.
- At least drums, bass, lead vocal, backing vocal, and everything else as music. Separately printed percussion is better.
- Wet stems as heard in the mix, plus dry where available.

**How many:** 20-30 songs by different artists would make a real known-stem test, which we otherwise lack. 50-100 starts to matter for fine-tuning. About 150 is MUSDB scale. 800 or more is where published models gained about 1 dB.

**Rights, a document per song:**

- Master ownership and any label contract (a producer often holds only a fee or points).
- Writer and publisher consent, and collecting-society assignments.
- Vocalist and session-player releases that cover machine-learning training.
- Every sample's licence. Beat leases and uncleared stems stay out.
- AI-generated or AI-separated parts declared and excluded.
- A warranty can't create rights he doesn't hold, so a music lawyer should finalise the form.

**Commissioning session singers** under a contract that names ML training is the cleanest route, if he wants to spend on data rather than GPU time.

## 5. The training mix recipe (`stems_own/data.py`)

Each example is one 11 s stereo mix built on the fly. It's a pure function of seed and index, so resuming repeats it exactly.

1. Pick one random file per stem, independently (random remix: +2 dB on modern models). A group lives in one split only.
2. 20% of stems: change speed by up to ±2 semitones. Stereo files: random channel swap. Mono: random pan.
3. Dry renders, 70%: our own synthetic room, RT 0.2-2 s. Bass and other, 20%: tanh saturation.
4. Normalise to -20 dB, then ±10 dB of gain, random polarity.
5. Absent stems: drums 10%, bass 17%, other 10%, vocals 10%. Measured share of 11 s windows with the stem under -35 dB on 13 songs: 6%, 17%, 3%, 3% (read from MVSEP stems, for this statistic only, not as training targets). 10% floor so each absent case gets about 270,000 examples.
6. Last 10% of the run: half of the examples beat-locked, three instruments on one bar grid, and 30% of those with sidechain pump on bass and other. That is the hard case real songs are.
7. Limiter drive 0-9 dB, one gain curve across all stems, so stems still sum to the mix (LimitAug's construction; commercial masters sit about 8 dB louder than research sets).

**Pool targets at the data gate:** drums at least 100 h from at least 7 kits; other at least 100 h with at least 8 h real guitar; bass at least 50 h; vocals at least 30 h real from at least 200 different uploaders and singers. 5% held out by group. These are round numbers, sized so that 30 M audio-seconds doesn't simply repeat files: 280 stem-hours is about 1 M seconds, seen about 30 times, like SCNet's 130 epochs over much less audio.

**Still to write before the data gate, at no cost:** the sampled-instrument renderer for VSCO, VCSL and TinySOL through AAM's MIDI, and the ccMixter fetch and licence filter. Everything else in this list is built.

## 6. Hours, cost, calendar

**Training length, from a calculation.** SCNet trained 130 epochs of 11 s segments at a 1 s hop over about 21,000 s of MUSDB (100 songs), so 2.73 M examples, or 30 M audio-seconds. Published comparisons: TFC-TDF v3 about 22 M, SFC-CA about 19 M. We take SCNet's: `TrainConfig.examples = 2,730,000`, 1,365,000 steps at batch 2.

**Speed. Estimated, not measured on a GPU:**

- Measured here: 0.409 audio-s per second, one training step at 8 threads on a Core Ultra 7 155H.
- Measured ratio: the A5000 ran BS-Roformer inference 54 times faster than this PC (`docs/GPU-TEST.md`). Published training ratios run 15-70x, and this is a different architecture.
- **So: about 22 audio-s/s (0.409 x 54), range 10 to 50.** Data loading isn't the limit: 0.32 s per example per CPU core, measured, against 2 examples per second needed.

| Speed on the A5000 | GPU hours | Days | Compute at US$0.27/h |
|---|---|---|---|
| 50 audio-s/s | 167 | 7 | US$45 |
| **22 audio-s/s (central)** | **379** | **16** | **US$102** |
| 10 audio-s/s (slow end) | 834 | 35 | US$225 |

**Other costs:**

| Item | Figure | Source |
|---|---|---|
| Storage: about 200 GB of stems (466 MB per stem-hour, measured) plus 1 GB of checkpoints | US$0.07/GB-month = US$14/month | RunPod network volume, [pricing](https://www.runpod.io/pricing), read 5 Nov |
| Data transfer | US$0: RunPod lists free egress; public downloads cost nothing | same page |
| Rendering: 146 s of CPU per audio-hour of a full stem set (measured) | About 5 h for 120 h, free on this PC | Measured |
| Spot option | Vast interruptible A5000 about US$0.20-0.23/h, few offers | Live list. Resume is proven and allowed, but Secure on-demand is what we've actually run |
| Local gate reads: 13 songs x 4 min x 1.26 | About 65 min of CPU, free | Measured speed |

**Total:** about **US$120** central (compute plus one month of storage). **Hard ceiling about US$260:** `--budget-hours 850` stops and saves on wall-clock time across every process, plus two months of storage.

**Calendar:** data gate about 3-5 days. Run about 16 days on one card (7-35). So **about 3 weeks to a first usable result**, if it passes. No parallel GPU training is built. It isn't worth the complexity at this price.

### Smallest first stage

The first paid step is **Gate 2: 1 hour on the A5000, US$0.27**, then **Stage 1: 2% of the run, about 8 hours, about US$2**. That shows whether the code works on the real card and whether the model learns on the real data, before any large spend.

## 7. What's realistic, compared honestly

**Measured with our own judge, today, full songs:**

| Separator | Data behind it | Songs | Scores | Mean |
|---|---|---|---|---|
| MVSEP, BS-Roformer SW (outside service, not cleared) | Private, undisclosed | 05 06 11 12 13 14 16 17 18 21 22 23 29 | 8.1 8.2 8.6 7.8 8.4 9.9 9.0 7.3 9.6 8.9 7.8 8.2 9.0 | **8.52** (10 of 13 at 8 or more) |
| HTDemucs (third-party weights, known 1105-sample lag removed) | MUSDB + 800 real songs | 25 26 27 28 30, **different songs** | 4.7 6.0 7.2 8.6 4.9 | **6.3** |
| BS-Roformer 4-stem + Mega53 (today's local) | MUSDB, undisclosed | 06 19 22, 60 s windows, 19 is Arabic | 7.4 8.9 7.4 | 7.9 |

So the bar of 8 sits only 0.5 under the best separator we have measured, whose training set is private, and well above HTDemucs, which had 800 real songs. Even MVSEP misses 8 on 3 of these 13. `pre_echo` fires on 10 of 13 and melody-in-drums on 8 of 13 of MVSEP's.

**Working back from 8:**

| To reach 8 | The evidence says it takes | We have |
|---|---|---|
| Model | About 10 dB or more on the published scale [I, from HTDemucs at 9.0-9.2 scoring 6.3 and BS-RoFormer-class models scoring near 8] | 41 M: published 9.69 **with real multitracks** |
| Data | Hundreds of real multitrack songs. BS-RoFormer's 12 dB took 450 extra. HTDemucs needed 800 to reach 9 | **None we may use.** Real vocals, real single instruments, rendered parts |
| Training length | About 30 M audio-seconds | Yes, full length. The first run is not a pilot |
| Loss | L1 waveform and multi-resolution complex | Yes |

So model, length and loss are sized for the best chance the evidence supports. Data can't be, without the owner.

**My estimate, reasoned and not computed:**

| Condition | Chance of judge mean 8 or more on the 13 songs, and 15 dB known-stem |
|---|---|
| Lawful public data alone | **About 3%** |
| Plus 100 or more real multitrack songs from the owner | About 10-15% |
| Plus an answer letting Slakh, AAM and StemGMD in | Adds little: they fill the wrong gap, with no real vocals in mixes |

**Reasons:** a model with 800 real songs averages 6.3. We'd have none, and the one published synthetic-only test lost 1.5-1.9 dB. In favour: perfectly clean stems, a design strong on small data, and attacks that may beat BS-Roformer, which is where MVSEP loses most points. **Most likely first-run result: judge mean 4.5-6.5, known-stem 12-16 dB.** That would still be our own model, and faster. It wouldn't clear the bar. In that case the numbers would point to data, not to more training.

**The judge stays as it is.** It wasn't touched to reach any of this. The owner's ear outranks it, and nobody has listened to any of these stems.

## 8. Gates, with expected values fixed before any run

A failed gate stops training (`GATE_FAILED.json`, which rerunning can't pass). **The next step is diagnosis from measurements, not another attempt with new numbers.** No sweeps. No runs in hope of improvement.

| Gate | When | Expect | Stop line | Spent by then (central / slow) |
|---|---|---|---|---|
| **G0 Code** | Now | All tests pass in CI. Independent review finds no blockers | Any blocker | US$0 |
| **G1 Data** | Before upload | `python -m djai.lean.stems_own.data MANIFEST` clean. Pool targets met. Held-out set frozen | Any audit problem, or a licence without a page | US$0 |
| **G2 Card** | 1 h on the A5000 | 11 s batch 2 fits under 22 GB; 10-50 audio-s/s; clip limit acts on under 1% of steps; kill and resume on the card repeats exactly; a single batch overfits | Doesn't fit, or outside the speed range by 2x | US$0.27 |
| **S1** | 2%, step 27,300 | Held-out known-stem about 6 dB | Any stem under **4 dB** | US$2 / US$5 |
| **S2** | 10%, step 136,500 | About 9 dB | Any stem under **7 dB** | US$10 / US$23 |
| **S3** | 30%, step 409,500. `--stop-at`, then judge on this PC | About 11 dB in-domain. Judge mean about 4.5 | Any stem under **9 dB**, or judge mean under **3.5** | US$31 / US$68 |
| **S4 Pass** | 100% | Judge mean 4.5-6.5, known-stem 12-16 dB. **Pass bar: judge mean at least 8.0 and each known-stem at least 15 dB** | Either missed: no release, no default | US$102 / US$225 |

- S1-S3 read `tools/qa/ownstems/gates.json`, on held-out stems, not real songs, so they test learning, not quality. **No paper publishes SDR against training steps, so those intermediate lines are my estimates.** They're set low so that only a broken run trips them.
- S4 is `stems_own/evaluate.py` on `tools/qa/ownstems/heldout.json`: 13 non-Arabic songs (pop, soul, hip-hop, R&B, garage, dance, EDM, Latin, reggaeton; genres read from titles) plus the four stembench songs. It refuses to run if held-out audio is in the training manifest.
- The steps in `gates.json` assume batch 2 and are read at the next validation (every 5,000 steps). Another batch size means rewriting them first. Each stage's `--stop-at` names a later step, and `--budget-hours` counts all time so far.
- The leak check on held-out audio compares exact files. A re-encoded copy of a training song wouldn't be caught, so song choice stays manual: no held-out song's stems may enter a manifest.
- Stembench's HTDemucs reads 15.3-17.7 dB, which is why 15. Its voice is a formant synth and its kit code-built, so it's easier than real songs, and in-domain for our rendered parts. It's a floor, not a proof. The owner's real stems would give the first honest known-stem test.

**Diagnosis, by what fails:**

| Reading | Means | Do |
|---|---|---|
| Loss flat, SDR flat | The pipeline, not the data | Compare gradient norm to G2's, mask statistics, a fixed-batch overfit on the card |
| In-domain SDR fine, judge low | **Domain gap: the data** | Read the judge's per-pair leaks against MVSEP's. More training won't fix it. Real multitracks would |
| One leak pair dominates, such as melody in drums | Look for that pair in the data | Check drum stems for tonal content, how much of the pool has plucks on the grid, and the locked-mix share |
| Pre-echo high | Window or loss | Read error before attacks at the 256 and 512 resolutions. Consider a design change only then, with its reason written first |
| Clean stems sound thin but score well | The judge can't see it | The owner listens. Known-stem SDR and his ear decide |

## 9. What the proof shows

`tools/qa/ownstems/proof.py`, this PC's CPU, code-generated audio, expected values written in the file before running. **Two of them were missed.**

| | Expected, written before running | Got | |
|---|---|---|---|
| **A.** One 3 s mix, tiny model (0.28 M), 1500 steps. Loss | Falls by at least 70% | 0.444 to 0.079, down **82%** | Met |
| A. Mean known-stem SDR | Rises by at least 15 dB | 1.19 to 14.82 dB, up **13.63 dB**. Drums 18.0, bass 13.0, other 13.5, vocals 14.8 | **Missed by 1.37 dB** |
| A. Stems sum to the mix | Under -60 dB | -136.5 dB | Met |
| **B.** Real training code, full mix recipe, 400 steps, killed and resumed at 200. Audits | Clean | **First run: failed**, 3 bass files with DC offset. After the fix, clean | Met after a fix |
| B. Mean held-out SDR | Rises by at least 2 dB | **First run: +0.06 dB. After the fix, +1.21 dB**: drums -0.25 to 2.70, other 2.08 to 3.35, vocals 1.35 to 3.23, **bass -0.26 to -1.53** | **Missed by 0.79 dB** |
| B. Loss | | 0.416 to 0.272. Median gradient norm 0.81, clip limit never reached | |

**Both misses were diagnosed from measurements, and neither number was moved.**

- **A:** still climbing at the end (13.71 dB at step 1000, 14.82 at 1500, about 0.2 dB per 100 steps). My 15 dB was too high for 1500 steps of a 0.28 M model. Not rerun.
- **B, first run, 0.06 dB:** a real defect, and the reason this proof was worth running. The averaged weights were still 67% the random start after 400 steps (0.999^400), so the reading barely moved, while the live weights had reached mean +1.48 dB on the same mixes. Fixed: a short averaging window early on, as a pure function of step. At the first paid gate (27,300 steps) it would have made no difference, but a broken reading is a broken reading.
- **B, DC offset:** also real. A decaying 808 is lopsided, and the data gate caught it. Fixed in the renderer, with a test.
- **B, rerun once with the same expected values, +1.21 dB:** still under 2, and not rerun again. Every stem but bass rose. On the training pool's own mixes, bass reads +2.8 dB with live weights. The four training songs drew bass types ['sawbass', 'sub', 'sawbass', 'sawbass'] and the two held-out songs ['808', 'sawbass'], so held-out bass is partly a sound this tiny run may barely have met. That is my reading, not a proof. It's what a 6-song pool can do, and it is why diversity is a data-gate target.

So what this establishes: loss falls, known-stem SDR rises, stems sum exactly, and kill-and-resume works, all on CPU. It says nothing about quality on music, and the model here is 145 times smaller than the real one. The GPU path has never run.

`tests/test_lean_stems_own.py` (CPU, `.github/workflows/own-stems-tests.yml`) covers: STFT reconstruction; masks summing to one; stems summing to the mix when untrained; scale invariance; silence; shapes; gradient reaching every parameter; the L1 argument; exact resume; damaged checkpoints; spot notices; gates; budget; licence gate; audits; split separation; beat-locking; inference seams, memory and repeat safety; engine file layout; the import list.

## 10. What the owner decides

1. **Budget:** approve US$120 central, US$260 ceiling, staged as above, or a lower ceiling. Nothing runs until then.
2. **The bar:** the chance of 8 on the first run is low. Keep the plan as the first step, and expect to need multitracks?
3. **Multitracks:** which sessions he holds and has the rights to, per section 4.3.
4. **Excluded renders:** keep Slakh, AAM and StemGMD out. Ask counsel only if wanted.
5. **Open Multitrack Testbed:** a person reads each song's licence.
6. **Third-party models elsewhere in the engine:** whether the rule extends to beats and words.
