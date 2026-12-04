# Sonobolt audio splitter: our own 3-stem model, fine-tuned from Mega53 (design, 3 December 2026)

Sonobolt (code name DJAI). Design only: nothing trained, nothing spent, no weights downloaded. Budget is **not decided**:
every paid step below is a proposal with a cost, and every free step is marked. Ledger/CHECKLIST entries for the owner's
instructions are the coordinator's.

**Owner's words, 3 Dec 2026.** (1) "find a way to come up with our model which is inspired by mega53. all we need is 3 stems
(drums which includes kicks, snares, bass, hi hat and precussion), vocals and melody". (2) The bass in the drums stem is
"bass guitar or 808". (3) "we just need to tweak the numbers slightly and if there another model that has a published study,
then maybe we empower mega53 numbers so eventually we have our own model which will be labeled as Sonobolt audio splitter".
(4) "once we are done with our own numbers, we remove mega53 totally from our code".

**Marks:** [R] read by us in a file or header, [U] measured by us, [I] our inference or arithmetic, [C] claimed by others,
[NP] searched for, not public. A range is a judgement, not a probability. Judge = `ears/stemcheck`, a 0-10 heuristic.
"Implemented", "measured on these songs" and "listening accepted" stay separate; nothing here is the third.

## 1. The three stems (option A, decided)

| Stem | Contains | Target definition for training |
|---|---|---|
| **rhythm** ("drums") | kick, snare, hats, toms, cymbals, all percussion **and the bass: bass guitar, synth bass, 808** | sum of the true drum, percussion and bass stems |
| **vocals** | lead and backing vocals | sum of the true vocal stems |
| **melody** | everything else: guitars, keys, pads, strings, brass, FX | `mix - rhythm - vocals`; the three always sum to the mix |

The old "bass-drum or bass instrument?" question is closed, and option B (bass left in melody) is dropped except as one line:
R0 can still produce it for comparison. **What option A simplifies:** an 808 is both a kick and a pitched bass, and in a
four-stem model it is the stem boundary nobody labels the same way (kick in drums, tail in bass). With one rhythm stem the
808 simply belongs wholly to rhythm: **no kick/808 split is needed**, and the sub-bass/kick masking problem inside the
rhythm stem stops mattering for the score.
**Where the boundary moves instead (the hard part, to be tested on real songs):** (a) synth bass vs low pads, low keys and
organ pedal, which share 40-250 Hz and the same sustained, tonal texture; (b) bass guitar vs low guitar, cello and
baritone sax; (c) sustained 808 tails and sub-bass drops that fade into a pad; (d) distorted or layered 808s whose upper
harmonics look like a lead synth; (e) bass-heavy vocals (rap low register) and kick-bass sidechain "pumping" on the pad
(the pad's ducking looks like a rhythm event). Labels must follow one rule: a sound belongs to rhythm if it is the track's
bass line or a percussion hit, and the check set (section 5) must contain songs of types (a)-(e).

## 2. What "inspired by Mega53" is, and what we can reuse

**Read from its own config** (`mvsep_mega_model_bs_roformer_53_stems.yaml`, release v1.0.21 [R]): BS-RoFormer, 44.1 kHz stereo,
STFT n_fft 2048 / hop 512, 62 bands, dim 256, depth 12 (one time + one frequency transformer per depth, RoPE, 8 heads x 64,
flash attention), mask estimator depth 2 / expansion 2, **53 mask heads** (kick, snare, hh, toms, percussion, drums, bass,
lead-vocal, back-vocal, vocal, piano, guitars, strings, winds...), L1 + multi-resolution STFT loss, Prodigy lr 1.0, fp16,
batch 1 x 2 accumulation, chunk 441000 (10 s). Its data is undisclosed [NP].
**Size [I]:** 679.5 M parameters = trunk 28 M + 53 x 12.3 M heads. The same arithmetic gives 131.5 M for ep_17's config
(we measured 131.7 M), and the file is 1,368,919,887 bytes [R] = 684 M at fp16. **So 95% of Mega53 is heads, and a model
with its trunk and 2 heads is about 53 M, with 3 heads 63 M.** Our `load_model` already keeps only two of its heads [R].
**Why it is the right base:** it already has separate `drums`, `percussion`, `bass` and `vocal` heads, so the new rhythm
head starts near its answer; it trains at 10 s chunks; its trunk is small; and its `bass` head is our measured best bass
(10.99 dB MUSDB-historical, 11.85 dB on licence-safe clips [U]).

## 3. R0: the free baseline every trained step must beat

Rhythm = ep_17 drums (on mix minus SYH vocals) + Mega53 bass; vocals = SYH; melody = `mix - rhythm - vocals`;
`tonal_cut` and `deecho` stay on drums only. **R0c** (not measured): rhythm = Mega53's own `drums` + `percussion` + `bass`
heads summed, vocals = its `vocal` head, one pass, no cascade. **R0 numbers today [U]:** cascade judge 8.67, drums 6.83 dB,
vocals 9.47, melody 11.55, bass 11.85 on 3 licence-safe clips (HELDOUT-LICENCE-SAFE.md); median judge 5.9 on 13 EDM windows (run 43863204064).
**No held-out table exists** (`eval-scoreboard` never completed, SCOREBOARD.md), so R0 must be measured first (step S0).

## 4. The route: Sonobolt audio splitter, a light fine-tune of Mega53 with a distillation term (hybrid R1+R2)

**Framing (owner, 3 Dec):** Mega53's weights are a training starting point to save training time; the result is fine-tuned into a different 3-head Sonobolt model. We are not copying anyone's outputs as a product.

**Principle: change as few numbers as possible.** Keep the Mega53 trunk, change what the outputs mean, and teach the
rest with teachers that already measured best. Two learned heads plus a residual:

- `rhythm` head: initialised as a **copy of Mega53's `drums` head**; its first target is drums + percussion, then bass.
- `vocals` head: copy of Mega53's `vocal` head.
- `melody` = `mix - rhythm - vocals` (a residual, so the sum is exact; no third head). If the residual blurs (melody SDR
  falls), add a third head initialised as a copy of Mega53's `synth` head.
  Model: trunk 28 M + 2 x 12.3 M = **about 53 M** (63 M with the optional head), 106 MB at fp16.

**"Empowering" with other models, by what is physically possible.**
- **Hybrid R1+R2 in one run:** the loss of F1/F2 is `L_real` (true stems, where we have them) + `lambda x L_teacher` (SYH vocals,
  ep_17 drums on mix-minus-vocals + Mega53 bass as targets, on teacher-labelled mixes), lambda 0.5 on real-stem batches 0 and 1.0 on
  unlabelled batches. **What it adds over plain R1:** many more songs (tens of hours of mixes instead of 0.9 h of stems), so the heads
  see genres the real set lacks; **what it does not add:** accuracy above the teachers (a student rarely beats its teacher on the
  teacher's own errors, e.g. the EDM drum leak at judge 5.9), and the labelling costs US$2-5. Plain R1 = lambda 0. G2 compares both on held-out tracks.
- *Knowledge distillation (any architecture) is the only way to bring in SYH Mel-Band (vocals), ep_17 (drums) and any
  published model of a different shape.* The teacher outputs become targets: rhythm = ep_17 drums on mix-minus-vocals +
  Mega53 bass; vocals = SYH. Teachers are used only during training.
- *Weight-space tricks work only between checkpoints with the same architecture and the same start:* EMA of one run, averaging
  several fine-tuned Mega53 runs ("model soup"), adding a fine-tune's weight difference to the base ("task arithmetic")
  if two runs share the Mega53 start. **They do not work across architectures:** SYH is Mel-Band, ep_17 is dim 384 depth 8
  with different bands; their tensors have different shapes and meanings, so averaging, merging or "adding their numbers" to
  Mega53 is not possible, and we do not claim it.
- Another model with a published study (the scoreboard's top rows, `MODEL-LANDSCAPE.md`) enters the same way: as a teacher
  per stem if S0 measures it above our current teacher on held-out clips, never by copying its published score.

**Steps, with hours of data, GPU time and cost.** GPU = RTX A5000 24 GB, US$0.27/h [U, RUNS.md]. Speeds are estimates [I]:
frozen trunk about 30 audio-s/s (no backward through 12 depths, so memory falls and batch 4 x 10 s fits), partly unfrozen
about 15 audio-s/s; ep_17 trained at 9.4 audio-s/s, 131 M, measured (GPU-TEST.md). Costs include load, validation and a 100% margin.

| Step | What | Data (hours) | GPU h | Cost | Free? |
|---|---|---|---|---|---|
| S0 | R0-A, R0c as recipes + run on the 30 licence-safe clips, tune/held-out halves (TUNING.md) | 30 tracks x 30 s = 0.25 h | CPU (about 3-5 CPU h for 0.25 h of audio at 10-20 CPU min per audio min [U]) or `eval-scoreboard` 4-5 h | **0 on CPU**; US$1.5 on GPU | free option |
| S1 | Cut Mega53 to 2 heads + residual; check it reproduces Mega53's drums/bass/vocal outputs (max diff < 1e-5, like the drums preflight 9.8e-7) | 3 clips | CPU | 0 | free |
| S2 | Build data: real tune-half stems (15 tracks, about 0.9 h), teacher labels on licence-safe mixes, StemGMD/E-GMD drums for remix (section 6) | 0.9 h real + 20-50 h mixes + 20 h drums | teacher labelling 0.37 min/min: 20 h = 7.4 GPU h | US$2 (50 h: US$5) | labelling on CPU is 10x slower: paid |
| F1 | **Frozen trunk**, train the 2 heads, lr 1e-5 (Adam), EMA 0.999, 6,000 steps x 4 x 10 s | 67 audio-h seen (about 25% real, 75% remix/teacher) | 2.2 | **US$1-2** | no |
| F2 | **Partial unfreeze**: last 4 depths + heads, lr 5e-6 trunk / 2e-5 heads, 10,000 steps | 111 audio-h seen | 7.4 (with checkpointing) | **US$2-4** | no |
| F3 | Optional: second seed of F2 + average the two (same architecture, same start) | same | 7.4 | US$2-4 | no |
| D1 | Distillation from teachers where the real data is thin: add 30,000 steps on teacher-labelled mixes | 333 audio-h seen from 50 h mixes | 22 | US$6-9 | no |
| E | Evaluation of each checkpoint on the 15 held-out tracks | 0.25 h | CPU or GPU 0.5 | 0-0.3 | free option |

**Whole route F1 + F2 + E: US$3-6; with S2 labelling US$5-11; with F3 and D1: US$14-24.** Free: S0 on CPU, S1, E on CPU,
code. Maximum for the first decision (S0-F1 and its gate): about US$4.

### Gates (pre-register in FINETUNE-RUN.md as a dated amendment before F1)
Compared with R0 on the 15 held-out licence-safe tracks, paired, 95% track-bootstrap CI (`stems_scoreboard.py --split held-out`):
- **G1 after F1 (US$2):** go if melody and vocals SDR within -0.2 dB of R0 **and** rhythm SDR >= R0 - 0.5 dB (we expect
  parity: F1 only repoints heads). No-go: stop; the head surgery or the target labels are wrong.
- **G2 after F2 (US$4):** go to naming and listening only if the paired mean of (rhythm + melody) SDR over R0 is **>= +0.5 dB
  with the 95% CI lower bound > 0** and the melody-in-rhythm leak (`stemcheck_full`) is no worse by 2 dB, on EDM and indie/folk
  separately. Evidence for the size: our own drums plan predicted +0.2 judge (80% interval -0.3 to +0.8) and expected a stop
  at its +0.5 bar (FINETUNE-PLAN.md), so **plan for a stop at G2, with about 40-60% probability [I]**. A stop is still useful:
  Mega53 alone as a 3-stem model (R0c) may equal the cascade at 1/3 of the run time.
- **G3 owner listening (DJAI-275 order: the listener, then his ears):** nothing is called good until then.

### Quality range [I]
Rhythm stem: R0 -0.5 to +1.0 dB (the +1 needs EDM remix data to help). Vocals: R0 -0.3 to +0.2 dB (SYH is already the vocal source;
we are copying it). Melody: R0 -0.3 to +0.5 dB (it inherits the others' errors). Honest ceiling: 30 licence-safe tracks (1.8 h)
cannot teach genres they lack: no trap/808-heavy real song, no Arabic or world music, thin metal (LICENCE-SAFE-SET.md).

## 5. Licences, and naming it "Sonobolt audio splitter"

**Licence: the owner's decision (DJAI-332, 3 Dec 2026; to be recorded by the coordinator).** After checking with his lawyer, the owner
decided that training from Mega53's weights is acceptable and that no one has a say over a model with different numbers; his words:
"we are not copying anyone, we just wanna save time doing the model training ... as long as its different numbers no one can sue us".
That is his legal position, which we have not verified; this page records it and treats the licence question as his, not as an open
gate, so **there is no licence step before any spend** (the earlier plan to write to the authors is dropped). For the record only:
the facts are in TRAINING-DATA-LICENCES.md (#319); MIT's own text asks that the copyright notice stay with copies or substantial portions.
**What is true to say.** "Sonobolt audio splitter: a Sonobolt-trained 3-stem model, fine-tuned from the open MVSEP / ZFTurbo
Mega53 BS-RoFormer weights, with training targets from [named teachers] and licence-safe data." **Not:** "our own from scratch",
"trained only on our data", or any score copied from someone else.
**What MIT says (fact, for the lawyer's call):** the notice is kept with the software and with copies or substantial portions; no
warranty. Serving results from our server is not distributing the weights. Whether our fine-tuned weights count as a "substantial
portion" is the owner's and the lawyer's call, and so is any `third_party/` notice. **Facts on file, not gates:** the author calls
Mega53's weights MIT, says he "does not hold copyright in all the training audio" and that commercial use is "at your own risk";
ep_17 was trained on MUSDB18-HQ (academic only); SYH has only a `license: mit` tag (#319).
**Condition for the name on a stem** (SCOREBOARD.md, DJAI-241): the row of ours must beat the best public row on the same
held-out clips with a paired 95% CI above zero. Otherwise the stem keeps its working name and is "not named". "Audio splitter"
as a product name needs no measurement but may not claim a stem as better.

## 6. Data: what is cleared (from PR #319) and how each step uses it

| Source | Real stems? | Hours | Cleared? | Used in |
|---|---|---|---|---|
| Our 30 licence-safe tracks | rhythm, vocals, melody | 1.8 h (drums 1.8, bass 1.7, vocals 0.9 on 17 tracks, melody 1.8) | yes (CC0 / CC BY, attribution) | F1-F3 **tune half only** (15 tracks, about 0.9 h); the held-out half (15) is the test set |
| StemGMD / E-GMD (drums) | drums only | 1,224 h / 444 h | CC BY 4.0 (StemGMD licence read from a mirror: verify) | rhythm side of synthetic remixes; 20 h sampled |
| Teacher labels on unlabelled licence-safe mixes | by teacher | 20-50 h | mixes need a per-track CC BY/CC0 audit (FMA/Jamendo and ccMixter hosts block scripts or bar mining: **ask first**) | S2, D1 |
| MUSDB18, MoisesDB, MedleyDB, Cambridge-MT | yes | - | **no** (non-commercial); they stay out of all training | none |
| Slakh2100 | no vocals | 145 h | ask (Lakh MIDI composition rights) | optional: owner decision |
**Real data is the limit.** Remix augmentation multiplies 0.9 h of real stems but does not add new songs. The literature
puts the gain from 0 to 800 extra songs at about +1.3 dB (MODEL-LANDSCAPE.md [C]); synthetic-only training came out
1.5-1.9 dB below real data (#196 [C]). So **the realistic result of this route is "Mega53 retargeted to 3 stems, as good as R0
and 2-3x cheaper to run", not a leap.** More real songs (the owner's multitracks, or a signed grant) is the only lever on the ceiling.

## 7. The student recipe (F1-F3, D1)

Architecture is Mega53's own (section 2). Targets as in section 1. **Loss:** L1 on the waveform + multi-resolution STFT (windows
4096, 2048, 1024, 512, 256, hop 147) on rhythm and vocals; melody gets the same loss as the residual; plus a sum-consistency
term. **Augmentation (as ZFTurbo's configs, plus ours):** cross-song stem remixing (rhythm from song X + vocals from Y + melody
from Z, gain -6..+6 dB, +-2 semitone pitch on vocals and melody, bar-aligned when beats are known); same-type mixup (0.2, 0.02);
loudness 0.5-1.5 per stem; limiter on the sum; sidechain ducking from the kick; 808-heavy renders (`tools/stemtrain/synth.py`).
**Optimiser:** Adam lr 1e-5 (F1), then 5e-6 trunk / 2e-5 heads (F2), EMA 0.999, grad clip 1.0, bf16, `use_torch_checkpoint` on in F2.
**Memory [I]:** F1 holds no trunk activations: about 6-8 GB at 4 x 10 s. F2 needs checkpointing: about 14-18 GB at 4 x 8 s.
The first step measures it; fallback 3 s x 2 (the ep_17 run's measured 18.3 GB setting). **Stops:** 2 validation points without
a rise in held-out rhythm SDR; stop if vocals fall > 0.2 dB. Reuse `tools/stemtrain/train.py` (resume, EMA, `--deadline-at`),
`synth.py`, `gates.py`, `evaluate.py`, `eval_parts.py`, `tools/stemlab/driver.py` and `pod.py`. **New code needed (not written here):**
a 2-head model cut, multi-head target mapper in `train.py` (it is one-head today), rhythm/melody rows in `eval_parts`.

## 8. End state: Mega53 removed from our code

Rule (the owner's): when the Sonobolt splitter passes G2 and G3, the product loads **only our checkpoint**. Procedure under
DJAI-193: tag the old stack `archive/<name>-<date>`, remove it from main through a PR, delete the branch.

**What goes (every place found by grep, 3 Dec 2026):**
- `src/djai/lean/stems_local.py`: `MODELS` entries `bsr4`, `mega`, `syh` and their `RELEASE`/`SYH` URLs and hashes; `RECIPES`
  (`cascade`, `launch`); the multi-pass cascade logic in `_separate`; the vocals-weights code. Keep: `load_model`, `overlap_add`,
  device/OOM code, and `tonal_cut`/`deecho` only if the splitter still needs them (S0/E decide).
- `src/djai/lean/analyze.py` line 170 (method label string); `src/djai/lean/hear/calibration.json` (one reference to a model name).
- Tests: `tests/test_lean_stems_local.py` (12 references), `tests/test_lean_stems_scoreboard.py` (3).
- Tools: `tools/stemlab/models.json`, `pod.py`, `analyze.py`; `tools/stemtrain/` `train.py`, `gates.py`, `evaluate.py`,
  `eval_parts.py`, `run_a.yaml`, `run_bass.yaml`, `run_vocals.yaml`, `pod_entry.sh`; `tools/qa/stems_heldout.py`,
  `stems_scoreboard.py`, `gpu_test/pod.py`, `stembench/README.md`; `tools/runpod/jobs.json`. (The training and scoring tools stay
  but lose the model names.)
- Deploy: `deploy/Dockerfile` comment "local stem weights (1.9 GB, `DJAI_STEM_WEIGHTS`)": becomes about 0.1-0.25 GB; `docs/SETUP.md`
  lines 96 and 139 (the `stemlab/weights` 3.9 GB set incl. `mega53` 1.6 GB, `bsr4` 503 MB).
- Docs to update or mark historical: `docs/STEM-MODELS-RESEARCH.md`, `docs/stems/*` (MODEL-LANDSCAPE, METHOD-REVERSE, FINETUNE-PLAN,
  FINETUNE-RUN, SCOREBOARD, HELDOUT-LICENCE-SAFE), `docs/GPU-TEST.md`, `docs/PROGRESS.md`, `HANDOVER.md`, `docs/stems-lab/` (history),
  `docs/research/scratching/reference/ref_bsr4*.json` (history; the scratching references depend on bsr4's output, regenerate or keep as data).
- `third_party/syh-melband-big-v1/` (SYH is a training teacher only; remove it from the product tree, keep in the archive tag).

**What cannot be removed, and why:**
- **The Mega53 / ZFTurbo notice in `third_party/`** (`third_party/bs-roformer/NOTICE.md`): whether it stays is the owner's and lawyer's call
  (see section 5). Fact: removing Mega53's *file* from the code does not remove its starting numbers from our fine-tuned weights, and
  the fine-tune record should say which checkpoint it started from.
- **`src/djai/lean/bs_roformer/` (MIT) stays:** the splitter is a BS-RoFormer; the architecture code is what loads it.
- ep_17, SYH and any other teacher are not in the product afterwards; the training record says which teachers were used.

## 9. What the owner must decide

1. **Budget.** Proposals: S0 on CPU free (or US$1.5), first gate (F1) about US$4 in all, F2 to G2 about US$8 in all, optional F3 + D1
   up to US$24. He has said "no paid training without a guaranteed result" (DJAI-182): **none is guaranteed**, and a stop at G2 is likely (40-60% [I]).
2. **The weights' licence: decided** (DJAI-332, section 5): no step waits on it. Open only if he wants the notice kept in `third_party/` (his and the lawyer's call).
3. **Data.** Allow the tune half (15 tracks) of the licence-safe set as training data (the held-out half stays the test set); decide on
   Slakh2100 (ask) and on any bulk grant (ccMixter, Cambridge-MT) or the owner's own multitracks, the only lever on the quality ceiling.
4. **Adopt 3 stems** in the product (web, `stems_local`, DJAI-241's "vocals, drums, bass, melody" table), now with R0, before any training.
5. **Naming** "Sonobolt audio splitter" with the true wording above, and no stem named until its paired 95% CI is above zero.
6. **Removal timing.** Remove Mega53 only after G2 and G3 pass; until then R0 keeps the product running.

**Not covered:** R2 student from random start (cost US$9-15, undertrained) and R3 from scratch on clean data (US$50-150, about 3% chance of
judge 8, #196) are kept as a fallback only; I did not measure R0c or the student's memory and speed; I did not read the hosts' primary
pages for the data table (see #319's marks); a lawyer has not read any of this.
