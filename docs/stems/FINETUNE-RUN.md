# Drums fine-tune: pre-registration, Gate 0 and run record

Sonobolt (code name DJAI). Plan: [FINETUNE-PLAN.md](FINETUNE-PLAN.md). Owner's choice on 10 November 2026: fine-tune first,
to lift EDM, metal and world/funk (about 7 on the judge; his floor is 8). Code: `tools/stemtrain/`. Tests:
`tests/test_lean_stemtrain.py`.

## Pre-registration (10 November 2026, committed before any training number)

Machine-readable copy: `tools/stemtrain/gates.py` (`EDM`, `METAL`, `WORLD_FUNK`, `LAUNCH`, `GATE0`, `GATE2`). Nothing
there changes once a training number exists; a change is a dated amendment below.

**Metric.** `stemcheck_full.check_full(...)["score_full"]` from PR #251's judge (calibrated on CC0/CC BY music), on
the product's own separation (`stems_local.separate`, recipe `cascade`, clean-up on, bass off so the layout is
drums / vocals / melody). References are independent: Mega53's drums and vocal heads on the mix, melody = mix minus
both. Mega53 makes neither the drums nor the vocals in the product. True stems give truth mode where they exist. The
score is a heuristic 0 to 10 scale, not a probability; n is stated with every number.

**Held-out windows, never used for training.** One 30 s window per licence-safe track, chosen by
`licence_safe.windows(count=1)`:

- EDM, 13 tracks: the 13 whose source calls them EDM, dance, house, trance, drum and bass, jungle, hardcore,
  dubstep or electronic (`gates.EDM`). Producers: Wainwright 7, deadrobotmusic 2, Arteshtorm 2, Pascoe 1,
  opticalnoise 1, so the set describes these producers more than "EDM".
- Metal, 3 (`gates.METAL`) plus launch window s26; world/funk, 1 (`gates.WORLD_FUNK`) plus s25. The plan asked
  for 5 of each; the licence-safe set has no more (no live metal, no world music), so these are guardrails only.
- The owner's 8 launch windows (60 s) are guardrails; s30 is also reported alone.

**Gate 2, all must hold (scaled from the plan's 8 windows to 13):**

| Check | Bar |
|---|---|
| Median EDM change in `score_full`, fine-tuned minus ep_17 | at least **+0.5** |
| EDM windows strictly better | at least **10 of 13** (one-sided sign test p = 0.046) |
| Median melody-in-drums drop on EDM | at least **6 dB on both** the tonal-safe and loop-safe readings |
| Any metal, world/funk or launch window | falls by no more than **0.2** |
| Drums SDR, 40 held-out synthetic songs | no lower than ep_17's |
| Median true drums SDR on the 13 EDM windows | no lower than ep_17's |
| Owner listens to at least 3 EDM windows | approves (his ear outranks the score) |

Run B (metal, world/funk) happens only if run A passes all seven.

**Gate 0 rules** are the plan's (section 3.0), in `gates.GATE0`; step 1's set is the one above.

**Decision under DJAI-212 (legal is ours): gilliaan's rows are dropped.** His weights are CC BY-NC-SA 4.0. An
internal benchmark that steers a commercial product is not clearly "not directed towards commercial advantage", so
running them is not "safe 100% legally". The plan allows exactly this ("or the gilliaan rows are dropped"). Its own
rule then applies: the anchor must be shown to count, so an unmeasured anchor is void.

## Training data rules (run A)

- Allowed: songs we synthesise (`tools/stemtrain/synth.py`), CC0 and CC BY one-shots and loops, CC BY 4.0 Groove
  MIDI, CC0 and CC BY vocals. Each source file is listed with URL, licence and sha256 in
  `tools/stemtrain/sources.json`; audio and weights stay out of Git.
- Never: MUSDB, MoisesDB, MedleyDB, Jamendo, DSD100, gilliaan weights or outputs, any NC, ND or SA licence, any file
  from the evaluation windows' tracks.
- Target: "drums" is kit hits (kick attack and body up to about 150 ms included); 808 and sub notes are bass. The
  owner's four stems are vocals, drums, bass and melody (everything else).
- Training data never contains MUSDB or another research-only set: `train.Songs`, `train.render_set` and
  `sources.check` refuse such paths (`licence_safe.refuse_restricted`, tested). MUSDB18-HQ is approved (10 Nov
  2026) for evaluation only, downloaded onto the pod from Zenodo and deleted when the evaluation ends.

## Training data for run A (built; rendered on the pod, never uploaded as audio)

| Source | Files | Audio | Licence | Use |
|---|---|---|---|---|
| Our DSP renderer (`synth.py`): random kit per song, four-on-the-floor, trance, breakbeat and half-time patterns, supersaw chords, pluck arps, reese or sub bass, 808s (half the songs), risers | code + seed | 600 train songs x 60 s = **10.0 h**; 40 validation songs = 0.67 h | ours | everything |
| Groove MIDI Dataset v1.0.0, MIDI only | 368 train beats (its own train split) / 46 validation beats | 3.3 MB zip | CC BY 4.0, Google LLC | drum patterns in 40 % of songs |
| Doctor_Dreamchip, Novation acid pack (Freesound) | 12 | 4.5 min | CC BY 4.0 | synth loops at 128 BPM |
| 808 one-shots (Freesound: craigjwilliams, Johnnie_Holiday, mm11x9) | 6 | 0.4 min | CC0 | 808s (labelled bass) |
| Vocals: vocalwarehouse ad-libs, Shyinka gated vocal (Freesound) | 2 | 0.5 min | CC0 | vocals in 30 % of songs |
| Vocals: Donnie Ozone, "Powerful (Acapella Version)" (Internet Archive) | 1 | 6.9 min | CC BY 4.0 | vocals |

Each file's URL, author, licence and sha256 is in `tools/stemtrain/sources.json`. **Upload to the pod: about
120 MB** (the 22 files of 115 MB, the 3.3 MB Groove MIDI zip, and the code). The 27 GB of songs (four 16-bit stems each: drums, bass, melody, vocals) are rendered on
the pod (about 11 s of CPU per 60 s song, measured locally). Evaluation windows are scored on the laptop, so none of
the owner's songs and no evaluation audio leaves it, except the licence-safe windows if the scoreboard sweep runs on
the pod (about 0.5 GB as FLAC).

Limits: vocal material is thin (3 files, 7.8 min), so the model learns little about rejecting voice. In the product
cascade the drums model runs on the mix minus the vocals, which softens this. Freesound files are 128 kbps previews,
and the uploaders' AI-training preferences were not checked. Producers of the evaluation tracks are excluded
(deadrobotmusic, Wainwright, Arteshtorm, Pascoe, opticalnoise and others) and tested. Nobody has listened to the
rendered songs.

## Spending: what the GPU runs would cost, and what stops them today

**Read on 10 November 2026, 23:50 UTC** (the `gpu-test` workflow's read-only mode on `main`; nothing started):
RunPod balance **US$13.5936**. Secure Cloud had **no RTX A5000** (US$0.27/h) in stock; the cheapest 24 GB cards
were the RTX PRO 4000 Blackwell at US$0.57/h and the L4 at US$0.59/h. A pod also pays about US$0.02/h for its disk.

**Blockers before any paid run (none is ours to clear):**

1. **Balance floor.** `tools/stemlab/spend.json` and the brief keep the balance above US$11.8368, so only
   **US$1.76** can be spent today. The owner's US$24 cap needs a balance of at least US$35.84, so a top-up of
   about **US$22.25**, or a new floor from the owner.
2. **Paid runs start only from `main`.** `gpu-test.yml` refuses a paid mode on a branch, so changed code cannot reach
   the RunPod secret. The fine-tune and sweep modes must be merged first, and merging is not this agent's to do.
3. **Gate 0** (below).

**Expected cost per run, in order, with the running total** (A5000-class speed, which is not measured; the price is
today's US$0.59/h with disk; at US$0.27/h each line roughly halves):

| Run | Pod hours (range) | Expected | Running total | Ceiling |
|---|---|---|---|---|
| Scoreboard sweep: 15 public models and the cascade on the 30 licence-safe windows and 50 MUSDB test clips of 30 s, judge on the pod's CPUs, MUSDB deleted at the end | 2.5 (1.5 to 4) | US$1.50 | US$1.50 | US$6 |
| Run A, drums (this PR) | 9.6 (5.4 to 18) | US$5.70 | US$7.20 | US$6: the budget guard stops training at US$5.40 |
| Run V, vocals (SYH Mel-Band Big, about 2.8 times ep_17's size) | about 10 | about US$5.90 | about US$13.10 | US$6 |
| Run Bass | about 9.6 | about US$5.70 | about US$18.80 | US$6 |
| The Sonobolt parts on the same songs | 0.7 | US$0.40 | about US$19.20 | |

**Not ready for run V:** clean vocal material is 3 files, 7.8 minutes (ccMixter refuses scripted downloads), far too
little to fine-tune a vocals model. A vocals run needs CC BY a cappellas that the owner downloads by hand in a
browser, about 2 hours or more of them.

## Status, 10 November 2026: paused on the owner's word (laptop overloaded)

All local CPU work was stopped and nothing paid ran: **US$0 spent** (one read-only balance check, no pod).

- **Gate 0: not complete.** No window was scored. The s30 pass was still running when it was stopped, on a CPU
  shared with another agent's job, so `results.jsonl` is empty. Step 0's anchor is void by the plan's own rule,
  because gilliaan was not run (licence decision above). Steps 2 to 4 (ep_17 on the 13 EDM windows) are open.
  **Resume on RunPod only.**
- **Smoke test, measured on CPU.** Preflight: the one-head model equals ep_17's 4-stem drums head (max abs
  difference 0.0, one 4 s synthetic song). Training (2 s chunks, batch 2, one fixed batch, lr 1e-4): loss 8.37, 7.87,
  5.11, 2.23 over the first four steps. The process then died with no traceback, most likely out of memory on the
  shared laptop, so no checkpoint or end-of-run validation was written. A rerun at batch 1 and 1 s chunks was
  stopped by the pause. Baseline validation (n = 1 synthetic song): ep_17 drums SDR 6.36 dB, bleedless 7.2.
- **Next.** Merge the fine-tune and sweep modes to `main` (paid runs start only there). Then get a balance top-up
  or a new floor, and run Gate 0, the smoke test and run A on the pod.
