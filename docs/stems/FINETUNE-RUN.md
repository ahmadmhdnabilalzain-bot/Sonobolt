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

## Amendment of 10 November 2026 (training settings, not gates; before any training number on evaluation data)

- **Chunk and batch on the pod.** `run_a.yaml`'s 11 s x batch 2 needs about 64 GB (docs/GPU-TEST.md), more than any
  Secure card under US$1/h. On a 24 GB card `pod_entry.sh` trains at **3 s x batch 2** (18.3 GB measured on an A5000)
  and validates at the product's 11 s chunk (`val_chunk`). On a card of 40 GB or more it uses 5.5 s x 2.
- **Data order.** The loader drew the same chunks in every epoch; each epoch now has its own seed (seed + 1000 x epoch).
- **Runs span dispatches.** A pod lives at most about 5.4 h (`tools/runpod/runner.py`). Before the deadline the loop
  writes `resume-state.pt` (model, EMA, scaler, random state, position, spend) and `resume-adam.pt`, about 0.46 GB each
  for the one-head ep_17 model, so each is far under GitHub's 2 GiB asset limit; the next dispatch continues from them.
  The run's own money guard (US$6 less the US$0.60 margin) counts every dispatch's pod time, priced at the jobs'
  US$0.62/h upper bound (US$0.60 card + disk), not at the bill.
- **Heads.** The loop takes the head and architecture from the config: `run_a.yaml` (drums), `run_bass.yaml` (ep_17's
  bass head), `run_vocals.yaml` (SYH Mel-Band Big v1, not ready: below).

## Gate 0: where it stands (10 November 2026)

| Step | Status | Where it can run |
|---|---|---|
| 0. Anchor (gilliaan at least 6 dB better than ep_17 on both boundary leaks) | **Void**: gilliaan's weights are CC BY-NC-SA and were not run (decision above). | nowhere (licence) |
| 1. Held-out set | **Done**: `gates.EDM` (13), `METAL` (3), `WORLD_FUNK` (1), `LAUNCH` (8), pre-registered | - |
| Preflight: the one-head model is ep_17's drums head | **Done on this session's CPU**: max abs difference **2.4e-7** on a 4 s synthetic song (float noise) | CPU |
| 2. ep_17 (cascade and direct) on the EDM, metal and world/funk windows | **Not run.** The licence-safe audio cannot reach this session (archive.org, zenodo.org and freesound.org are refused; Freesound's CDN answers 403). The `stems-finetune-smoke` job fetches those 17 tracks onto the pod and runs `evaluate.py` there. | any machine with the audio and about 3 GB of RAM for Mega53's references; on the pod's GPU it is minutes |
| 3. Decide whether to train (median EDM score, windows below 7.5) | Waits for step 2 | - |
| 4. Leak breakdown (target leak at -28 dB or more on at least 4 windows) | Waits for step 2 | - |
| Launch windows (owner's songs, guardrails) | Scored on the owner's PC only: the songs do not leave it | owner's PC |

**As registered, a void anchor decides step 0: "do not train for EDM"** (`gates.gate0_should_train` returns
`train: false` whatever steps 2 to 4 show). The amendment below replaces step 0 before any training number exists.

### Gate 0 amendment of 10 November 2026 (DJAI-268; Claude's technical call, dated before any paid run)

The anchor (gilliaan, CC BY-NC-SA) is void, so "a void anchor means do not train" would stop a run the owner chose
(DJAI-241). Step 0 is replaced as follows; steps 1 to 4, the held-out set and Gate 2 are unchanged:

- **The first `train-drums` dispatch is a pilot.** At its end, the median melody-in-drums leak on the 13 EDM windows,
  scored on the pod by `evaluate.py --arms ft` against ep_17 on the same windows, must be at least **3 dB lower** than
  ep_17's on **both** readings (tonal-safe and loop-safe). If it is not, drums training stops: no `train-drums-cont`,
  and `train-bass` is not started on the strength of this run.
- If it passes, `train-drums-cont` and the rest follow in the order below; Gate 2 (the 6 dB bar, 10 of 13 windows and
  the rest) still decides promotion, and the owner's listening outranks the score.
- The pilot's number is a measurement on 13 windows from five producers, not a probability; its n and both readings
  are printed with it. The pilot is committed here as the rule, before the pilot has run.
- `gates.py` is not edited by this amendment (its `GATE0` stays as registered); the pilot threshold is applied by the
  lead reading `evaluate.py`'s output. Cost of the pilot: one `train-drums` dispatch, at most US$3.40 (`max_usd`).

**GPU-only:** speed and memory at the training settings, the training runs themselves, and the scoreboard sweep (45
models). Everything else could run on a CPU that has the audio.

## CPU smoke test in the cloud session (10 November 2026, 4 cores, 16 GB, no GPU)

Synthetic songs only (`train.py render --synthetic-only`: our renderer, no third-party file), 6 train songs and 1
validation song of 12 s. Base ep_17, hashes checked.

| Run | Setting | Result |
|---|---|---|
| Preflight | one-head model vs ep_17's 4-stem drums head, 4 s song | max abs difference 2.4e-7; peak RSS 1.6 GB |
| Dispatch 1 | 1 s chunk x batch 1, 8 loader workers, deadline 300 s after start | baseline validation (1 song) drums SDR 10.57 dB, bleedless 8.0; 5 steps, then stopped at the deadline and wrote the resume pair (0.46 GB each) |
| Dispatch 2 | same, `--resume` | continued at step 5, 3 more steps, epoch weights written, validation 10.60 dB / 8.5 (n = 1: noise, not a gain) |
| Resume check (`resume_check.py`) | 1 s x 1, 4 steps straight against 1 step + resume + 3 steps | **identical** losses (0.00026, 0.942, 0.775, 0.513 both ways; largest difference 0.0) and identical EMA weights; machine memory rose 6.9 GB at most; about 7 s a step on 4 cores |
| The setting that killed the laptop run | 2 s chunk x batch 2, 2 loader workers | **killed by the kernel (exit 137) before the first step, machine memory up 13.5 GB**: the same out-of-memory death |

So the laptop's death at step 4 was the model's activation memory at 4 audio-seconds per batch on a CPU (float32,
no fused attention), not only the loader processes: at 1 audio-second per batch it uses about 7 GB, at 4 it does not
fit in 16 GB. (The first resume check found that a resumed run drew different dropout masks, because making the data
iterator draws a seed; the random state is now restored after that draw, and the check above is the fixed code.)

What it shows: training runs on a small CPU without running out of memory at these settings, the loss and the
validation numbers are produced, and a run stopped at a deadline continues in a second process. It is not a measure
of learning (a few steps, one validation song) or of GPU speed.

## The DJAI-241 table: how it is made

`tools/qa/stems_scoreboard.py` (tests: `tests/test_lean_stems_scoreboard.py`, fixture data only; it has not yet
seen a real result) turns per-model, per-clip, per-stem scores into one table: rows are every public model of PR #204
(`tools/stemlab/pod.py`'s list), the product cascade and the fine-tuned parts; columns are genre x stem (vocals,
drums, bass, melody), each cell the mean with a 95 % interval and n. SDR against true stems wherever a genre has them,
the stemcheck judge only for a genre with none (marked in the header). The interval is a bootstrap over tracks, so
windows of one song do not count as independent. A part is printed as Sonobolt Vocals, Drums, Bass or Melody only if
its paired SDR difference to the cascade's part (same pipeline, only that model swapped) has an interval above zero;
otherwise it stays "ft-<head> (not named)".

The songs are the same for every row: `tools/stemtrain/eval_clips.py` cuts MUSDB18-HQ's 20 test clips (PR #204's
fixed windows; research-only, evaluation only, deleted on the pod) and one 30 s window of each of the 30 licence-safe
tracks (fetched on the pod, sha256-checked against the index). On RunPod, `eval-scoreboard` runs `pod.py` (all public
models and its combinations) and `eval_parts.py` (the cascade) on those clips and writes `scoreboard.md`/`.json` into
the artifact; `eval-parts` adds the fine-tuned parts on the same clips. Neither has run.

## Jobs for tools/runpod/jobs.json

These entries are now committed in PR #258's `tools/runpod/jobs.json` (with `run_order`, `est_usd_*` and `dispatch_max_usd`
added; the order and exact dispatch inputs are in `docs/stems/LAUNCH-ORDER.md` there), replacing its first
`stems-finetune-smoke` entry: that one ships neither `tools/qa/stembench` nor
`tools/qa/stems_heldout.py`, which Gate 0's `evaluate.py` and the licence-safe fetch need, and 1 h is tight for
Gate 0 plus the training check. Entry scripts are in `tools/stemtrain/jobs/` (each calls `pod_entry.sh`). All share
`weights_release: djai-private-stemtrain-weights-20261110` and `weights_globs: ["*.ckpt", "*.pt", "*.pth",
"*.safetensors"]`, image `runpod/pytorch:1.6.0-cu1281-torch2130-ubuntu2204`, `max_price_per_hr: 0.60`.

```json
{
 "stems-finetune-smoke": {
  "_note": "PR #255. Gate 0 steps 2-4 on the 13 EDM, 3 metal and 1 world/funk licence-safe windows (fetched on the pod, sha256-checked), preflight, 30 steps at 3 s x 2 and 5.5 s x 1 with memory, a resume round trip. No weights come back. Expected about 1 h, US$0.30-0.62.",
  "entry": "tools/stemtrain/pod_entry.sh",
  "ship": [
   "constraints-lean.txt",
   "src/djai/__init__.py",
   "src/djai/lean",
   "tools/stemtrain",
   "tools/qa/stembench",
   "tools/qa/stems_heldout.py",
   "tools/qa/stems_scoreboard.py"
  ],
  "image": "runpod/pytorch:1.6.0-cu1281-torch2130-ubuntu2204",
  "gpus": [
   "NVIDIA RTX A5000",
   "NVIDIA RTX A4500",
   "NVIDIA L4",
   "NVIDIA RTX PRO 4000 Blackwell"
  ],
  "min_vram_gb": 20,
  "max_price_per_hr": 0.6,
  "disk_gb": 80,
  "max_hours": 1.5,
  "inputs": null,
  "weights_release": "djai-private-stemtrain-weights-20261110",
  "weights_globs": [
   "*.ckpt",
   "*.pt",
   "*.pth",
   "*.safetensors"
  ]
 },
 "eval-scoreboard": {
  "_note": "PR #255. Every public model of PR #204 (tools/stemlab/pod.py) and the product cascade on 20 MUSDB18-HQ test clips (evaluation only, deleted on the pod) and one 30 s window of every licence-safe track; writes scoreboard.md/json. Expected 4-5.4 h, US$1.30-3.40.",
  "entry": "tools/stemtrain/jobs/eval-scoreboard.sh",
  "ship": [
   "constraints-lean.txt",
   "src/djai/__init__.py",
   "src/djai/lean",
   "tools/stemtrain",
   "tools/qa/stembench",
   "tools/qa/stems_heldout.py",
   "tools/qa/stems_scoreboard.py",
   "tools/stemlab",
   "docs/stems-lab/s9/final/windows.json"
  ],
  "image": "runpod/pytorch:1.6.0-cu1281-torch2130-ubuntu2204",
  "gpus": [
   "NVIDIA RTX A5000",
   "NVIDIA RTX A4500",
   "NVIDIA L4",
   "NVIDIA RTX PRO 4000 Blackwell"
  ],
  "min_vram_gb": 20,
  "max_price_per_hr": 0.6,
  "disk_gb": 120,
  "max_hours": 5.5,
  "inputs": null,
  "weights_release": "djai-private-stemtrain-weights-20261110",
  "weights_globs": [
   "*.ckpt",
   "*.pt",
   "*.pth",
   "*.safetensors"
  ]
 },
 "train-drums": {
  "_note": "PR #255, run A. First dispatch: render 640 songs, fine-tune ep_17's drums head, stop 25 min before the pod's end, resume files and epoch weights to the draft release. Expected 5.4 h, US$1.60-3.40.",
  "entry": "tools/stemtrain/jobs/train-drums.sh",
  "ship": [
   "constraints-lean.txt",
   "src/djai/__init__.py",
   "src/djai/lean",
   "tools/stemtrain",
   "tools/qa/stembench",
   "tools/qa/stems_heldout.py",
   "tools/qa/stems_scoreboard.py"
  ],
  "image": "runpod/pytorch:1.6.0-cu1281-torch2130-ubuntu2204",
  "gpus": [
   "NVIDIA RTX A5000",
   "NVIDIA RTX A4500",
   "NVIDIA L4",
   "NVIDIA RTX PRO 4000 Blackwell"
  ],
  "min_vram_gb": 20,
  "max_price_per_hr": 0.6,
  "disk_gb": 80,
  "max_hours": 5.5,
  "inputs": null,
  "weights_release": "djai-private-stemtrain-weights-20261110",
  "weights_globs": [
   "*.ckpt",
   "*.pt",
   "*.pth",
   "*.safetensors"
  ]
 },
 "train-drums-cont": {
  "_note": "PR #255, run A continued: the newest train-drums*-resume pair from the draft release. Delete superseded resume assets first (each pair is about 0.9 GB).",
  "entry": "tools/stemtrain/jobs/train-drums.sh",
  "ship": [
   "constraints-lean.txt",
   "src/djai/__init__.py",
   "src/djai/lean",
   "tools/stemtrain",
   "tools/qa/stembench",
   "tools/qa/stems_heldout.py",
   "tools/qa/stems_scoreboard.py"
  ],
  "image": "runpod/pytorch:1.6.0-cu1281-torch2130-ubuntu2204",
  "gpus": [
   "NVIDIA RTX A5000",
   "NVIDIA RTX A4500",
   "NVIDIA L4",
   "NVIDIA RTX PRO 4000 Blackwell"
  ],
  "min_vram_gb": 20,
  "max_price_per_hr": 0.6,
  "disk_gb": 80,
  "max_hours": 5.5,
  "inputs": {
   "release": "djai-private-stemtrain-weights-20261110",
   "patterns": [
    "train-drums*resume-*.pt"
   ]
  },
  "weights_release": "djai-private-stemtrain-weights-20261110",
  "weights_globs": [
   "*.ckpt",
   "*.pt",
   "*.pth",
   "*.safetensors"
  ]
 },
 "train-bass": {
  "_note": "PR #255, run Bass: ep_17's bass head on the same synthetic data. Expected 5.4 h, US$1.60-3.40.",
  "entry": "tools/stemtrain/jobs/train-bass.sh",
  "ship": [
   "constraints-lean.txt",
   "src/djai/__init__.py",
   "src/djai/lean",
   "tools/stemtrain",
   "tools/qa/stembench",
   "tools/qa/stems_heldout.py",
   "tools/qa/stems_scoreboard.py"
  ],
  "image": "runpod/pytorch:1.6.0-cu1281-torch2130-ubuntu2204",
  "gpus": [
   "NVIDIA RTX A5000",
   "NVIDIA RTX A4500",
   "NVIDIA L4",
   "NVIDIA RTX PRO 4000 Blackwell"
  ],
  "min_vram_gb": 20,
  "max_price_per_hr": 0.6,
  "disk_gb": 80,
  "max_hours": 5.5,
  "inputs": null,
  "weights_release": "djai-private-stemtrain-weights-20261110",
  "weights_globs": [
   "*.ckpt",
   "*.pt",
   "*.pth",
   "*.safetensors"
  ]
 },
 "train-bass-cont": {
  "_note": "PR #255, run Bass continued (as train-drums-cont).",
  "entry": "tools/stemtrain/jobs/train-bass.sh",
  "ship": [
   "constraints-lean.txt",
   "src/djai/__init__.py",
   "src/djai/lean",
   "tools/stemtrain",
   "tools/qa/stembench",
   "tools/qa/stems_heldout.py",
   "tools/qa/stems_scoreboard.py"
  ],
  "image": "runpod/pytorch:1.6.0-cu1281-torch2130-ubuntu2204",
  "gpus": [
   "NVIDIA RTX A5000",
   "NVIDIA RTX A4500",
   "NVIDIA L4",
   "NVIDIA RTX PRO 4000 Blackwell"
  ],
  "min_vram_gb": 20,
  "max_price_per_hr": 0.6,
  "disk_gb": 80,
  "max_hours": 5.5,
  "inputs": {
   "release": "djai-private-stemtrain-weights-20261110",
   "patterns": [
    "train-bass*resume-*.pt"
   ]
  },
  "weights_release": "djai-private-stemtrain-weights-20261110",
  "weights_globs": [
   "*.ckpt",
   "*.pt",
   "*.pth",
   "*.safetensors"
  ]
 },
 "train-vocals": {
  "_note": "PR #255, run V: SYH Mel-Band Big v1. NOT READY: pod_entry.sh refuses with under 2 h of licensed voice in sources.json (7.8 min today). 48 GB class card assumed for a model 2.8x ep_17 (not measured).",
  "entry": "tools/stemtrain/jobs/train-vocals.sh",
  "ship": [
   "constraints-lean.txt",
   "src/djai/__init__.py",
   "src/djai/lean",
   "tools/stemtrain",
   "tools/qa/stembench",
   "tools/qa/stems_heldout.py",
   "tools/qa/stems_scoreboard.py"
  ],
  "image": "runpod/pytorch:1.6.0-cu1281-torch2130-ubuntu2204",
  "gpus": [
   "NVIDIA A40",
   "NVIDIA RTX A6000"
  ],
  "min_vram_gb": 40,
  "max_price_per_hr": 0.6,
  "disk_gb": 80,
  "max_hours": 5.5,
  "inputs": null,
  "weights_release": "djai-private-stemtrain-weights-20261110",
  "weights_globs": [
   "*.ckpt",
   "*.pt",
   "*.pth",
   "*.safetensors"
  ]
 },
 "eval-parts": {
  "_note": "PR #255. The newest *_best.ckpt of each trained head against the cascade on the scoreboard's songs (paired), for the Sonobolt-name rule. Expected 1 h, US$0.30-0.62.",
  "entry": "tools/stemtrain/jobs/eval-parts.sh",
  "ship": [
   "constraints-lean.txt",
   "src/djai/__init__.py",
   "src/djai/lean",
   "tools/stemtrain",
   "tools/qa/stembench",
   "tools/qa/stems_heldout.py",
   "tools/qa/stems_scoreboard.py"
  ],
  "image": "runpod/pytorch:1.6.0-cu1281-torch2130-ubuntu2204",
  "gpus": [
   "NVIDIA RTX A5000",
   "NVIDIA RTX A4500",
   "NVIDIA L4",
   "NVIDIA RTX PRO 4000 Blackwell"
  ],
  "min_vram_gb": 20,
  "max_price_per_hr": 0.6,
  "disk_gb": 100,
  "max_hours": 1.5,
  "inputs": {
   "release": "djai-private-stemtrain-weights-20261110",
   "patterns": [
    "train-*_best.ckpt"
   ]
  },
  "weights_release": "djai-private-stemtrain-weights-20261110",
  "weights_globs": [
   "*.ckpt",
   "*.pt",
   "*.pth",
   "*.safetensors"
  ]
 }
}
```

`RTX PRO 4000 Blackwell` is listed because the 10 November reading had it at US$0.57/h; its exact RunPod id must be
checked against the read-only run's price list (a wrong id is simply never chosen).

## Can a pod fetch the licence-safe sources itself? (checked 10 November 2026)

`tools/qa/stembench/licence_safe_fetch.py` (PR #251) reads the index's 30 tracks from these hosts only: **17 tracks on
archive.org** (metadata API `archive.org/metadata/ITEM`, files from `archive.org/download/ITEM/...`, which redirect to
`iaNNNNNN.us.archive.org` / `dnNN.us.archive.org` storage hosts), **9 on zenodo.org** (REST `zenodo.org/api/records/N`,
files from `zenodo.org/records/N/files/...`), **4 on freesound.org** (sound page `freesound.org/people/USER/sounds/ID/`,
then the preview file on `cdn.freesound.org/previews/...`). `eval_clips.py` also needs zenodo.org for MUSDB18-HQ.
Plus the 22 training source files listed in `sources.json`, which are on freesound.org / cdn.freesound.org and
archive.org. Nothing else (no login, no key).

HEAD requests from this session (generic user agent):

| Host | Result here | Meaning |
|---|---|---|
| archive.org | CONNECT tunnel refused, 403 from the session proxy | proxy allow-list; says nothing about what a pod can reach |
| zenodo.org | same | same |
| freesound.org | same | same |
| cdn.freesound.org | tunnel opens, the server answers **403** | the CDN refuses this session's client; unknown for a pod |
| `iaNNNN.us.archive.org` storage hosts | not testable (the redirect is behind the refused archive.org) | - |

**Verdict: unverified from here, probably yes on RunPod.** The session proxy is the blocker, not the hosts: RunPod
Secure Cloud pods have unrestricted public internet, and `licence_safe_fetch.py` uses only these public, login-free
URLs. The one real risk is the Freesound CDN's 403 (it may refuse data-centre addresses, as it refuses this one). The
`stems-finetune-smoke` job is the test: its first step fetches the 17 evaluation tracks and prints per-host successes
and misses before anything is trained, at US$0.30 to 0.62. If Freesound refuses the pod, fall back as described under
"Blocked" below (the 22 source files, 115 MB, as `src-*` assets of the weights release, listed in the job's `inputs`);
if archive.org or zenodo.org refuse it, the tracks come from the owner's PC as a private upload.

Listening set (DJAI-275): job `listen-render` (`tools/stemtrain/listen_render.py`, `pod_entry.sh listen`, entry `jobs/listen-render.sh`; its `jobs.json` entry is on #258) renders 3 fixed songs, version baseline then best.

Last gate (DJAI-275): after the scoreboard, the best version renders the baseline listening set's 3 songs into the private draft release `djai-private-stems-listen-best-<date>` with a listening sheet; no stem-based feature uses the new stems until the owner accepts by ear (see `docs/stems/LAUNCH-ORDER.md` on #258).

## Order, expected cost and the money

Prices: the 10 November reading (no A5000 in stock; RTX PRO 4000 Blackwell US$0.57/h, L4 US$0.59/h; disk about
US$0.02/h). The low end is an A5000 at US$0.27/h if one is in stock. Hours are estimates (FINETUNE-PLAN 3.5's speed
guess, uncertain by a factor of 2; the sweep from PR #204's 11,600 s for 27 clips scaled to 50 clips); nothing was
measured on a GPU for this plan.

| Order | Job (mode paid) | Pod hours | Expected US$ (0.29 to 0.62/h) | `max_usd` | Running total, high |
|---|---|---|---|---|---|
| 1 | `stems-finetune-smoke` | about 1 | 0.30 to 0.62 | 1.00 | 0.62 |
| 2 | `eval-scoreboard` (the DJAI-241 table: public models and the cascade) | 4.5 to 5.4 (cut at the pod's life) | 1.30 to 3.40 | 3.50 | 4.02 |
| - | decision: the Gate 0 amendment (above), from the smoke job's numbers | | | | |
| 3 | `train-drums`, then `train-drums-cont` if it has not finished | 9.6 training + about 0.8 setup per dispatch (5.4 to 18) | 3.20 to 6.00 (the run's guard stops at 5.40 of pod time) | 3.40 each dispatch | 10.02 |
| 4 | `eval-parts` (drums) | about 1 | 0.30 to 0.62 | 1.00 | 10.64 |
| 5 | `train-bass`, then `train-bass-cont` | as run A | 3.20 to 6.00 | 3.40 each dispatch | 16.64 |
| 6 | `eval-parts` (drums and bass) | about 1 | 0.30 to 0.62 | 1.00 | 17.26 |
| - | `train-vocals` | **not ready** | - | - | - |

Total high estimate **US$17.26**, low about US$8.30, inside the owner's **US$24** (DJAI-239), every run under **US$6**.
The balance read on 10 November was US$13.59 and the floor is max(0, 13.59 - 24) = 0 until his refill (DJAI-246),
so steps 1 to 4 fit today and step 5 needs the refill he promised; the runner then raises the floor so that the total
stays within US$24. Each paid run's `run.json` records the expected and the estimated actual cost.

## Dispatch commands (for the lead, after #258 and this PR are on main)

Every paid run starts with a read-only run, whose printed balance is the `baseline` of the paid run:

```
gh workflow run runpod-run.yml -R ahmadmhdnabilalzain-bot/djai-engine --ref main -f job=stems-finetune-smoke -f mode=read-only
gh workflow run runpod-run.yml -R ahmadmhdnabilalzain-bot/djai-engine --ref main -f job=stems-finetune-smoke -f mode=paid -f max_usd=1.00 -f baseline=<balance>
gh workflow run runpod-run.yml -R ahmadmhdnabilalzain-bot/djai-engine --ref main -f job=eval-scoreboard -f mode=read-only
gh workflow run runpod-run.yml -R ahmadmhdnabilalzain-bot/djai-engine --ref main -f job=eval-scoreboard -f mode=paid -f max_usd=3.50 -f baseline=<balance>
gh workflow run runpod-run.yml -R ahmadmhdnabilalzain-bot/djai-engine --ref main -f job=train-drums -f mode=read-only
gh workflow run runpod-run.yml -R ahmadmhdnabilalzain-bot/djai-engine --ref main -f job=train-drums -f mode=paid -f max_usd=3.40 -f baseline=<balance>
gh workflow run runpod-run.yml -R ahmadmhdnabilalzain-bot/djai-engine --ref main -f job=train-drums-cont -f mode=paid -f max_usd=3.40 -f baseline=<balance>
gh workflow run runpod-run.yml -R ahmadmhdnabilalzain-bot/djai-engine --ref main -f job=eval-parts -f mode=paid -f max_usd=1.00 -f baseline=<balance>
gh workflow run runpod-run.yml -R ahmadmhdnabilalzain-bot/djai-engine --ref main -f job=train-bass -f mode=paid -f max_usd=3.40 -f baseline=<balance>
gh workflow run runpod-run.yml -R ahmadmhdnabilalzain-bot/djai-engine --ref main -f job=train-bass-cont -f mode=paid -f max_usd=3.40 -f baseline=<balance>
gh workflow run runpod-run.yml -R ahmadmhdnabilalzain-bot/djai-engine --ref main -f job=eval-parts -f mode=paid -f max_usd=1.00 -f baseline=<balance>
```

Free first: `-f mode=rehearse` runs any of these on the GitHub runner's CPU with no RunPod key (tiny settings,
`REHEARSE=1`, US$0). The runner reads `jobs.json` and the entry at the dispatched ref, so a rehearsal from this branch
(`--ref claude/stems-finetune-20261110`) works only once main (with #258) is merged into it and the entries above are
in its `tools/runpod/jobs.json`; none was rehearsed for this change. Before the first paid run,
`tools/runpod/budget.json` needs `balance_floor_usd` committed on main (0.0 while the balance is under US$24).
Before each `-cont` dispatch, delete the superseded resume pair so the runner does not move them:
`gh release delete-asset djai-private-stemtrain-weights-20261110 <asset> -R ahmadmhdnabilalzain-bot/djai-engine`.
The table: `gh run download <run id> -R ahmadmhdnabilalzain-bot/djai-engine` gives `scoreboard.md` and
`scoreboard.json`; adding the eval-parts rows is
`python tools/qa/stems_scoreboard.py stemlab_results.json parts_cascade.jsonl parts.jsonl --out scoreboard`.

## Blocked, and by what

- **Paid runs:** #258 (the runner) and this PR merged to main; `balance_floor_usd` committed. Not ours to merge here.
- **train-drums:** the Gate 0 amendment above (a void anchor means "do not train" as registered).
- **train-bass beyond US$13.59 in total:** the owner's refill (he said he will refill once these finish, DJAI-246).
- **train-vocals:** clean voice. 3 files, 7.8 min today; `pod_entry.sh` refuses under 2 h. A candidate to check:
  VocalSet (Zenodo 1442513, CC BY 4.0 by the authors, about 10 h of solo singing; LICENCE-SAFE-SET.md lists its
  licence as accepting); adding it to `sources.json` needs its licence re-read on the day and its hashes pinned.
- **Freesound from the pod:** the CDN refuses this session with 403. If it refuses RunPod too, training stops at
  the `sources` step (training data must match the manifest exactly); then the 22 source files (115 MB) go into the
  weights release as `src-<file name>` assets, which `pod_entry.sh` uses first, and the job's `inputs` lists
  `src-*`.
- **Owner's launch windows** for Gate 2's guardrails: scored on his PC (they never leave it).
- **Sonobolt names:** a part is named only if `stems_scoreboard.py` finds its paired SDR difference to the cascade's
  part above zero with 95 % confidence; the owner's listening (Gate 2) still decides promotion.
