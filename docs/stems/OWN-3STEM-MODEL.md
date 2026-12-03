# Our own 3-stem model, inspired by Mega53: design and decision page (3 December 2026)

Sonobolt (code name DJAI). Design only: nothing trained, nothing downloaded over 100 MB, nothing spent.
**Owner's words (3 Dec 2026):** "find a way to come up with our model which is inspired by mega53. all we need is 3 stems
(drums which includes kicks, snares, bass, hi hat and precussion), vocals and melody". The ledger and CHECKLIST entry for
this instruction is the coordinator's (this page is the one file of this task).

**Marks:** [R] read by us in a file, [U] measured by us, [I] our inference or arithmetic, [C] claimed by someone else.
Every cost is GPU hours x the card's price; a range is a judgement, not a probability. "Judge" is `ears/stemcheck`, 0-10,
a heuristic. "Implemented", "measured on these songs" and "listening accepted" stay apart: nothing here is the third.

## 0. The two readings of "drums ... bass", and the stem layout

"Bass" can be the bass drum (kick) or the bass instrument. The three stems always sum to the mix: `melody = mix - rhythm - vocals`.

| Option | Stem 1 "drums" holds | Melody holds | Choose if |
|---|---|---|---|
| **A** rhythm | drums, percussion **and the bass instrument** | everything else | the owner wants the groove in one stem (kick + 808 + bass line together) |
| **B** drums | drums and percussion only (kick, snare, hats, toms, shakers) | everything else **including bass** | "bass" meant the bass drum |

Kick, snare and hats are inside "drums" in both options; they are not separate stems. The model has the same body for A
and B; only the target of head 1 differs (section 4), so the choice can be postponed until a listening test: train/evaluate
both heads' targets from the same trunk if the owner cannot decide (cost in section 3).

## 1. What "inspired by Mega53" means technically

**Facts, read from Mega53's own config** (`mvsep_mega_model_bs_roformer_53_stems.yaml`, release v1.0.21 of ZFTurbo's
Music-Source-Separation-Training [R]): BS-RoFormer; 44.1 kHz stereo; STFT n_fft 2048, hop 512; **62 frequency bands**
(24 of 2 bins, 12 of 4, 8 of 12, 8 of 24, 8 of 48, then 128 and 129; 1025 bins in all); `dim` 256, `depth` 12, each depth
= one time transformer + one frequency transformer (RoPE, 8 heads x 64, flash attention); `mask_estimator_depth` 2, MLP
expansion 2; **53 output heads** (kick, snare, hh, toms, percussion, drums, bass, lead-vocal, back-vocal, vocal, piano,
guitars, strings, winds and more); loss L1 plus multi-resolution STFT (windows 4096...256); Prodigy optimiser, lr 1.0,
fp16, batch 1 with 2 accumulation steps, chunk 441000 samples (10 s); loudness (0.4-1.6) and same-type mixup augmentation
listed but `enable: false`.

**Size [I, arithmetic checked against a known model].** The band-split input (about 1.1 M), the transformers (25.2 M) and
**each head's mask estimator (12.3 M)** give 679.5 M parameters for 53 heads. The same formula gives 131.5 M for ep_17's
config (384 / 8, 4 heads), against the 131.7 M we measured (docs/GPU-TEST.md). The Mega53 file is 1,368,919,887 bytes [R,
HTTP header] = 684 M parameters at fp16, which agrees. **Consequence: the shared trunk is only about 28 M parameters; 95%
of Mega53 is 53 separate heads.** A 3-head model with Mega53's trunk is about 63 M [I]. Our `stems_local.load_model` already
loads Mega53 with two heads (vocal, bass) and drops the rest [R].

**How it was probably trained (all [C] or [I]; the data is not disclosed).** MVSEP says the model was trained on its own
multitrack data and "MIT per author, commercial at own risk" (ZFTurbo's issue comment, `STEM-MODELS-RESEARCH.md` row 66).
The head list implies a dataset with per-instrument labels, kick/snare/hh sub-stems and a lead/back vocal split, which no
public set has; so the data is almost certainly proprietary or user-contributed multitracks plus ZFTurbo's mixing
augmentation (random stem combos across songs, loudness, the config's `mixup`). Training length: `num_steps` 6000 per
epoch x `num_epochs` 240 as a ceiling, with 100,000 pre-computed chunks [R]; the real count is not published [NP].
So "inspired by" means: **BS-RoFormer band-split trunk + per-stem mask heads + multi-resolution loss + stem-remix
augmentation, at a size one 24 GB card can train.** It cannot mean "same data".

## 2. R0 and the three routes

| | R0 re-map | R1 fine-tune | R2 distil, then fine-tune | R3 from scratch, clean data |
|---|---|---|---|---|
| What | existing cascade, 3 outputs | Mega53 trunk + 3 heads (or ep_17), fine-tuned | student 3-head BS-RoFormer copies the cascade, then real multitracks | same student, random start, licence-clean data only |
| GPU cost (A5000 US$0.27/h) | 0 | US$1-2 expected, cap US$4 pilot, <= US$11 full | US$9-15 (undertrained) | **US$50-150** (about 180-550 GPU h) |
| Calendar time | 1 day (CPU) | 3-5 days | 2-3 weeks | 4-8 weeks |
| Weights' licence | parents' (see 2.1) | **parent's**, unchanged | unresolved (2.3) | **ours**, if every file is clean |
| Chance it beats R0 | n/a (it is R0) | see below | see below | about 3% to clear judge 8 (#196) |

### 2.0 R0: no training (free, immediate, the bar every route must beat)

Option A: `rhythm = drums(bsr4 ep_17 on mix - SYH vocals) + bass(Mega53)`; `vocals = SYH`; `melody = mix - rhythm - vocals`.
Option B: `drums` as above, `melody = mix - drums - vocals` (bass stays in melody: this is already what the product's
melody is, minus the bass step) [R: `stems_local.py` docstring]. Both reuse `tonal_cut` and `deecho`. R0-B needs only a
settings switch; R0-A one more sum. **One more free variant, R0c:** Mega53 alone with its `drums`, `bass` and `vocal`
heads in a single pass (one model, one forward, no cascade) and `melody` as the remainder; not measured by us as a
3-stem recipe, so it is a CPU task (about 10-12 CPU min per audio min [U, `docs/GPU-TEST.md`]) before any spend.

**What R0 scores today [U], licence-safe clips (docs/stems/HELDOUT-LICENCE-SAFE.md, 3 complete clips, 20 s each):** the
cascade reads judge 8.67, drums 6.83 dB, vocals 9.47, melody 11.55 (bass 11.85). On the 13 EDM windows of Gate 0 the
median judge is **5.9** and 10 of 13 have melody or vocals in the drums at -28 dB or worse (FINETUNE-RUN.md, run
43863204064). The scoreboard (`eval-scoreboard`) has never completed; **no held-out SDR table exists yet** (SCOREBOARD.md).
So the real bar is unknown within about +-1 dB until R0 is run on all held-out windows; that run is stage 0 below.

### 2.1 Licence status of each parent [R]

ep_17: trained only on MUSDB18-HQ (educational/non-commercial); weights carry no licence; code MIT. Mega53: weights "MIT
per author", data undisclosed, "commercial at own risk". SYH Mel-Band Big v1: `mit` tag, data undisclosed. The owner
accepted these risks for use (DJAI-185, DJAI-189); he has **not** accepted training on non-commercial data himself
(FINETUNE-PLAN.md section 0 point 7). No court has ruled whether an NC dataset licence binds weights, and fine-tuning does
not clean a parent. Not legal advice.

### 2.2 R1: fine-tune (cheapest trained route)

**Design.** Cut Mega53 to 3 heads (`drums`, `bass`, `vocal`, already separate estimators; 63 M params) and add nothing;
fine-tune with the section 4 recipe. Option B target: drums head (+ `percussion` head as a second output summed into
rhythm); Option A: drums + `percussion` + bass. Alternative base: ep_17 (131 M, 4 heads, drums/bass/other/vocals; does
not fit a 24 GB card at its own 11 s chunk, only at 5.5 s x 1 or 3 s x 2 [U, GPU-TEST.md]). **Mega53's trunk is the better
base: 2x smaller, 10 s chunks, already multi-head.** SYH is vocals-only and Mel-Band (not BS), so it stays a teacher.
**Cost.** A5000, about 15 audio-s/s trained [I: ep_17 measured 9.4 audio-s/s at 131 M; ~2.1x fewer FLOPs]. 6,000 steps
x batch 4 x 8 s = 192,000 audio-s = about 3.5 GPU h = US$1 for the bare run, **US$1-2** with load and eval; the pilot gate below caps it at US$4.
**Quality range [I].** The only fine-tune evidence we have is the drums plan: predicted +0.2 judge (80% interval -0.3 to
+0.8) on EDM, expected to stop at its +0.5 bar (FINETUNE-PLAN.md summary 6). With 3 heads and *remix* data the gain is
mainly the change of target (bass or percussion consolidated), not separation quality: expect **R0 +0 to +0.5 judge,
SDR -0.3 to +0.7 dB** on the target stem, **no gain on vocals** (SYH is already the vocals source). Probability it
clears a 95% CI above zero over R0 on 15 held-out tracks: about 25% [I, from the plan's own interval]. **Licence:** the
parent's, unchanged. **Risks:** catastrophic forgetting on non-EDM; too little clean data (section 2.4); the CPU tests
cannot see the leak that the judge finds.

### 2.3 R2: distillation, then fine-tune

**Design.** Teacher = the R0 cascade (SYH vocals, ep_17 drums on mix-minus-vocals, Mega53 bass). Student = the section 4
model (about 55 M, random start). Run the teacher on N hours of **licence-safe unlabelled music**; train the student on
(mix -> teacher stems). Then fine-tune on the licence-safe multitracks with real stems. Why: a single 55 M student is 2-3x
faster to run than the three-model cascade (the cascade is 20 CPU min per audio min and 0.37 on an A5000 [U]); it is the
route to a **product-speed 3-stem model**, not to a better one.
**Quality [I].** A distilled student reaches the teacher, minus 0.3 to 1.0 dB, on the teacher's own distribution; it can
exceed it only through the real-multitrack fine-tune stage, which has 30 tracks at most. Expect **R0 -0.8 to +0.3 dB**
after both stages. Distillation buys speed and one model to ship, not accuracy. The teacher's errors (drum leak on EDM,
judge 5.9) are copied, which is the main risk; a mitigation is to filter windows by the existing judge before training
and to prefer clips where all three teachers agree.
**Cost.** Teacher labelling on an A5000: 0.37 min per audio min => 1,000 h of audio = 370 GPU h = **US$100**. Too much.
At 200 h of audio: 74 GPU h, US$20; at 100 h: US$10. Student training on 100 h of audio x 30 passes = 3,000 h seen =
10.8 M audio-s / 15 per s = 200 GPU h = US$54: also too much. **Budget-fitting variant (US$15):** 50 h of teacher labels
(18.5 GPU h, US$5), 10 passes (500 h seen = 33 GPU h = US$9), and expect an undertrained student.
**Licence, the open question.** Student weights are ours as a file, but the labels are outputs of models whose own training
data is NC (ep_17) or undisclosed (Mega53, SYH). Whether such a student is "ours" and clean is **not settled**: it is
arguably a derivative of the teachers' behaviour, the legal view varies, and distilling a model whose terms forbid it is
a term-of-use question where terms exist (Mega53: none stated; ep_17: none; SYH: MIT). Treat R2 weights as **inheriting
the teachers' risk**, not as clean. Only R3 can claim a clean line.
**Where the unlabelled music comes from.** Licence-safe sources only: the 30 tracks (about 2 h; they are the eval, so
not training), ccMixter CC BY mixes (76 candidates, host refuses scripted download, SET.md), Internet Archive CC0/CC BY
(no FMA, no Jamendo: terms bar mining, #196). I could not read the data session's findings; if they list a larger set
of CC0/CC BY mixes, they replace this paragraph.

### 2.4 R3: from scratch, licence-clean data only

**Design.** Student random start, trained only on (a) the 15 tune-half licence-safe tracks (about 1 h), (b) synthetic songs
rendered by `src/djai/lean/sounds` and `tools/stemtrain/synth.py` from CC0 one-shots and CC BY 4.0 Groove MIDI (stem truth
exact; bass/vocals from CC0 synth and CC BY a cappellas: VocalSet, ccMixter), (c) Slakh2100 (CC BY 4.0 audio, no vocals)
**only if the owner decides**, because LICENCE-SAFE-SET.md rejected it for the *test* set on the Lakh MIDI and Native
Instruments points and #196 holds it out until counsel answers.
**Quality [I].** The one published synthetic-only test is 1.5-1.9 dB below real data (old 16 kHz model); #196 put the
chance of judge 8 from scratch on public data at about 3% [I, its own estimate]. Expect **R0 -3 to -1 dB** on real
commercial songs; a possible win only on EDM stems where our synthetic renders match the target genre.
**Cost.** About 300,000 steps x batch 4 x 8 s = 9.6 M audio-s = 178 GPU h at 15 audio-s/s = US$48 for the bare run. Real
runs need restarts, evaluation and usually 2-3x the steps (#196's own estimate was about US$120): **US$50-150**, 4-12 times the US$12 left. **Licence:** the only
route whose weights are ours *and* clean, provided every file is clean. **Not recommended now.**

## 3. Recommendation and staged plan (go / no-go)

**Recommendation: ship R0 now (it is free and already close to the product), then run R1 as a staged pilot; do R2
only if the pilot proves the heads help, and R3 never unless the owner brings real multitracks.** Reason: R1 is the only
trained route that fits US$12 and a measured RTX A5000 budget, and it starts from the best-evidenced trunk. R2 buys speed,
not accuracy. R3 costs 4-12 times the balance for a ~3% chance.

| Stage | What | Where | Max spend | Go / no-go |
|---|---|---|---|---|
| S0 | Implement R0-A, R0-B, R0c as `stems_local` recipes and run on all 30 licence-safe + the 13-EDM windows | CPU/free; `eval-scoreboard` (about US$1.5) is the only paid piece | US$0 (CPU) or US$1.5 | Done when held-out SDR/judge for R0 exists with a 95% bootstrap CI (`stems_scoreboard.py --split held-out`) |
| S1 | Head surgery: cut Mega53 to 3 heads and prove it reproduces Mega53's `drums`/`bass`/`vocal` outputs bit-for-bit (like `preflight`) | CPU | US$0 | Max difference < 1e-5 (the drums preflight got 9.8e-7) |
| S2 | **Pilot:** 3 heads, section 4 recipe, 6,000 steps | RTX A5000 | **US$4** | **Go if** the paired mean of (rhythm SDR, melody SDR) over R0 on the 15 held-out tracks is >= +0.5 dB with the 95% track-bootstrap CI lower bound > 0, **and** vocals within -0.2 dB of SYH, **and** melody-in-rhythm leak (stemcheck_full) no worse by 2 dB. **No-go:** stop, record in RUNS.md, spend nothing more |
| S3 | Extend to 25,000 steps; optionally the other option (A or B head) from the same trunk | A5000 | US$7 (cumulative US$11, under the US$12 balance) | Same test at 25,000 steps; the gap must widen or hold, else stop |
| S4 | Owner listening test of R0-A, R0-B and R1 on 6 songs (DJAI-275 order: the listener first, then his ears) | free | 0 | His ear decides; no "Sonobolt Drums" name unless S2/S3's interval holds and he accepts it (DJAI-241 naming rule) |
| S5 | R2 student (US$15, **needs a new owner decision on budget and the licence view**) | A5000 | US$15 | only after S3 go |

Free (CPU): S0 R0 code, S1, analysis, S4. Paid: S0's scoreboard run, S2, S3, S5. Held-out and tune halves are the ones in
`docs/stems/TUNING.md`; **no training window may come from the held-out half or from any clip a choice saw.** Reuse:
`tools/stemtrain/train.py` (loop, EMA, resume, `--deadline-at`), `synth.py` and `sources.json` (renders), `gates.py` (pre-registered
gates; S2 is a new dated amendment in FINETUNE-RUN.md, written before the run), `evaluate.py` and `eval_parts.py`,
`tools/qa/stems_scoreboard.py`, `tools/stemlab/driver.py` and `pod.py` (jobs, `max_usd`, balance baseline).
Needed code (not written in this task): a 3-head target mapper, `train.py` multi-head loss (it is one-head today:
`base.head`), and `eval_parts` rows for `rhythm`/`melody`.

## 4. The proposed student: architecture and recipe

**Architecture (R2/R3 random start; R1 uses Mega53's trunk with 3 heads and trains the same way).**

| Item | Value | Why |
|---|---|---|
| Family | BS-RoFormer (vendored `djai.lean.bs_roformer`) | already in repo, MIT; loads Mega53's keys |
| Sample rate, STFT | 44.1 kHz stereo, n_fft 2048, hop 512 | = Mega53 and ep_17 (so weights can transfer) |
| Bands | Mega53's 62 bands (2 x24, 4 x12, 12 x8, 24 x8, 48 x8, 128, 129) | same; keeps R1 compatible |
| Trunk | dim 256, depth 8 (time + freq transformer each), 8 heads x 64, RoPE, flash attn | Mega53 at 8 not 12 deep |
| Heads | **3** mask estimators, expansion 2, depth 2: `rhythm` (or `drums`), `vocals`, `melody` | 12.3 M each |
| Parameters | **about 55 M** (1.1 + 16.8 + 3 x 12.3) [I, same formula that gave 131.5 M for ep_17] | R1 with the 12-deep Mega53 trunk: 63 M |
| Output | masks of the mix; 3 masks normalised so stems sum to the mix (softmax over heads, then the identity mix = sum) | sum exactness, as `stems_own` did |
| Chunk | 8 s (352,800 samples) train; 10 s inference at overlap 4 | memory below; Mega53's chunk is 10 s |
| Memory [I] | about 1.7 GB per batch-second at 55 M (ep_17: 2.55 at 131 M [U]) x 8 s x batch 4 = 54 GB without checkpointing; **`use_torch_checkpoint: true` gives about 3-4x less => 14-18 GB** | fits the 24 GB A5000; the first S2 step measures it, and the fallback is 6 s x 4 or 8 s x 2 |
| Speed [I] | about 15 audio-s/s with checkpointing, 1,700 steps/h at batch 4 x 8 s | basis of the costs above |

**Recipe.**
- **Targets.** `rhythm` = sum of stems labelled drums, percussion (A: plus bass); `vocals` = lead + back vocal; `melody` = the
  sum of everything else. With synthetic data the labels are exact; with licence-safe stems they come from the track's role
  rules (HELDOUT-LICENCE-SAFE.md notes where those rules are wrong, e.g. `jcmac`: exclude tracks whose roles are in doubt).
- **Loss.** L1 on the waveform + multi-resolution STFT (windows 4096, 2048, 1024, 512, 256; hop 147) as Mega53, plus a
  **sum-consistency term** (the three outputs vs the mix, weight 0.1) and, once, a **bleed penalty**
  (energy of `rhythm` projected on the melody target, 0.05) if the S2 leak criterion fails. Stems weighted equally.
- **Augmentation (the main lever, as for Mega53):**
  1. **Cross-song stem remixing:** each training example = rhythm from song X, vocals from song Y, melody from song Z, with
     random relative gain (-6 to +6 dB), pitch shift +-2 semitones on vocals/melody only, time shift on the bar, same tempo
     by stretching to a common BPM when `analyze` knows the beats. This turns 30 tracks into tens of thousands of mixes.
  2. Same-type mixup (two drum kits in one rhythm stem), as the config's `mixup_probs` (0.2, 0.02).
  3. Loudness scaling 0.5-1.5 per stem (as gilliaan's and Mega53's configs), limiter on the sum, sidechain-style ducking on
     melody from the kick (renders in `synth.py`).
  4. For distillation only: random EQ/codec/limiter on the mix before the teacher, so the student learns the teacher's behaviour
     on degraded inputs.
- **Optimiser.** R1: Adam lr 5e-6 (gilliaan's and our drums plan's value), EMA 0.999; R2/R3: AdamW lr 2e-4 warm-up 1,000
  steps, cosine to 1e-5, weight decay 0.01, grad clip 1.0, bf16/fp16 autocast. Prodigy as Mega53 is an option but is unmeasured here.
- **Steps.** S2: 6,000 (3.5 GPU h at 1,700 steps/h, about US$1; cap US$4 for eval, loading and one restart); S3: 25,000; R2 student: 60,000 (35 GPU h, US$9.5); R3: 300,000 or more.
- **Validation.** Held-out windows only, every 1,000 steps: SDR of each stem + the existing `bleed_full` leaks; stop if
  vocals fall > 0.2 dB below the start (the plan's `bleedless_max_drop` rule), patience 2 evaluations.

## 5. What the owner must decide

1. **A or B?** Does "bass" in "drums which includes ... bass" mean the bass instrument (A: groove in one stem, melody has no bass
   line) or the bass drum (B: bass guitar/808 stays in melody)? If unsure, R0 and S2 can output both; the cost is one more head (about 12 M params, US$0 for R0, about US$1 more in S3).
2. **Approve R0 as the product baseline now** (free, no new risk)? It changes the stem list from four to three; the web app and `DJAI-241`'s "vocals, drums, bass, melody" table need his explicit change.
3. **Approve the US$4 S2 pilot (cap US$11 for S3)** from the US$12 balance, on the stated go/no-go rule? He has said "no paid training without a guaranteed result" (DJAI-182): **this plan gives no guarantee**; the pilot's honest expected outcome is a stop at S2 (about 75% [I]).
4. **R2's licence view.** Accept that a student distilled from ep_17 / Mega53 / SYH carries their risk, or require R3's clean line (US$50-150, ~3% to clear judge 8)?
5. **Real multitracks:** the only thing that raises every route's odds (#196: 3% to 10-15% with 100+ songs). Will he provide any (20-30 for a real test set, 50-100 to fine-tune)? Without them R1-R3 train on 30 licence-safe tracks plus synthetic data.
6. **Slakh2100** as *training* data (CC BY 4.0 audio, Lakh MIDI and Native Instruments sample questions): allowed or not?

**Not covered:** I did not read the data session's findings; the cost of GPU time beyond the A5000's US$0.27/h; whether ccMixter's
host allows bulk reads (403 on 9 Nov); any measurement of R0c; the Mega53 trunk's behaviour once its 50 other heads are cut
(S1 checks the cut, not whether its trunk features stay as good).
