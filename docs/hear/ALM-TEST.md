# Ear test: can an audio-language model hear what the owner heard? (DJAI-310)

Sonobolt (code name DJAI). Owner approval DJAI-310 (16 Nov 2026): one paid test, at most **US$3.00 in total** of RunPod
spend, of an Apache-2.0 audio-language model as "the ear" (DJAI-305, DJAI-309). Card price limit US$0.80/h (DJAI-308).
Background: the learned layer of `docs/hear/PERCEPTION.md` (branch `claude/listener-perceive-20261116`) passed bridge
v2 as close to the reference level and caught few v6/v7 scratch renders. This test asks whether a model that answers
in words does better.

**This protocol was written and committed before any paid run, and is not changed after results are seen.** Only the
"Results" section at the end is filled in afterwards. Status: **implemented and rehearsed at toy size on CPU; not run
on a GPU; nothing measured yet.**

## The question

Played blind, does the model rate our rejected renders (bridge v2, scratch v7) below DJ Blakey's transitions, prefer
Blakey when the two are played side by side, and give the faults the owner heard as its reasons (the looping chorus
line and key/pitch drift on the bridge ride; clumsy scratching)?

## Models (licences read 16 Nov 2026)

| Order | Model | Licence | Revision (pinned) | How it is loaded |
|---|---|---|---|---|
| 1 (primary, coordinator's choice) | `Qwen/Qwen3-Omni-30B-A3B-Instruct` | Apache-2.0: card `license_name: apache-2.0`; the HF repo has no LICENSE file, the LICENSE of `github.com/QwenLM/Qwen3-Omni` is Apache 2.0 | `26291f793822fb6be9555850f06dfe95f2d7e695` | 70.5 GB of bf16 weights downloaded from Hugging Face on the pod, quantized while loading with bitsandbytes 4-bit NF4 (bf16 compute). The audio encoder, vision encoder, MoE routers and output layer stay bf16. The talker (speech output) is never built; only text comes out |
| 2 (fallback) | `Qwen/Qwen2.5-Omni-7B` | Apache-2.0: card `license_name: apache-2.0`, LICENSE file in the repo is Apache 2.0 | `ae9e1690543ffd5c0221dc27f79834d0294cba00` | bf16, talker not built |

Not used: NVIDIA Music Flamingo, Audio Flamingo 2/3 (NVIDIA OneWay Noncommercial) and every other non-commercial
model (`docs/listener/RESEARCH.md`); community re-uploads. Step-Audio-2-mini (Apache-2.0) is the owner's named second
candidate: it is not built into this job and would need its own small PR, only if both Qwen models fail for a
technical reason and money remains under the US$3.00.

Software: transformers 4.57.6, accelerate 1.12.0, bitsandbytes 0.49.2, torch 2.15.0 (CUDA 13) or 2.14.1 (CUDA 12)
with the matching torchvision, Python 3.11, all installed on the pod.

**Fallback rule (fixed now).** The pod tries model 1 first. It moves to model 2 if model 1 fails to download, load or
answer (any error, including running out of GPU memory), or if its first batch of answers shows that phases 1-3 below
would not finish before the pod's deadline with 20 minutes to spare (projection: measured seconds per generated-token
budget x the token budget of phases 1-3 x 1.25). Answers are scored for the model that completed phases 1-3; if model 1
was dropped after one batch, its few answers are kept in the file but not scored.

## Clips (research audio only, on the session machine, never committed)

43 clips of **18.0 s** each (the scratch demos are 18.3-18.7 s long, so no clip can be longer), cut by
`tools/alm_ear/make_clips.py`:

| Category | Label (DJAI-309) | Clips | Window |
|---|---|---|---|
| Bridge v2 (`research/bridge/demos-v2`, pair 1 and pair 2, no scratch) | below reference | 4 | per pair: "ride" = 4 s before bar 0 to 14 s after (A stops, the tempo ride with A's looped chorus); "land" = 12 s before B's 1 to 6 s after |
| Bridge v1 (`demos-v1`: pair 1 no scratch, pair 2 no scratch, pair 2 with scratches) | below reference | 6 | the same two windows |
| Scratch v7 (`demos-v7`, letters B, C, D of both pairs) | below reference | 6 | the last 18 s (the scratch ends at B's 1) |
| Scratch v6 (`demos-v6-kick`, pair 1 B, C, stabs; pair 2 A, B, stabs) | below reference | 6 | the last 18 s |
| DJ Blakey, 16 joins (`scratching/reference`, entries of `work/blakey_transitions.json` from 30 s on; 8 carry a scratch-in) | reference ("almost perfect") | 16 | 12 s before the join to 6 s after |
| Mr Viktor freestyle | reference | 2 | 8-26 s (intro), 60-78 s (main part) |
| Duplicates for the consistency check: bridge v2 pair 1 "land", v7 pair 1 C, Blakey join 94.2 s | as their originals | 3 | identical bytes under a second name |

Solo layers (scratch alone, beat alone) are not used. Each clip is 16 kHz mono (both models' audio front ends turn
everything into 16 kHz mono log-mel features anyway), one gain to -23 LUFS integrated (EBU R128; sample peak at most
-1 dBFS; the cap held one clip 0.8 dB under the target), 16-bit FLAC. The single gain removes loudness as a give-away between a commercial mix
and our renders without touching the level changes inside a clip.

**Blinding.** Clips are shuffled with a secret random seed and named `clip_01` ... `clip_43`. The key (clip -> source,
with the seed and a salt) is `/home/user/research/alm-ear-test/private/KEY.json`, on the session machine only; its
SHA-256 is `key_sha256` in `tools/alm_ear/manifest.json`, so anyone can check afterwards that the key was not changed.
No prompt carries a name, a source or a category (a unit test checks the prompt text). The model never sees the key.

**Pairs.** 22 pairs, each of our clips (bridge v2 4, scratch v7 6, bridge v1 6, scratch v6 6; duplicates excluded)
against one Blakey join, drawn with the secret seed (bridge clips from all 16 joins, scratch clips from the 8 joins
with a scratch-in). `tools/alm_ear/pairs.json`. **Every pair is asked in both orders** (ours first, then reference
first), which cancels any preference for the first or second clip.

The release asset `alm-ear-clips-v1.tar` (17 MB) holds the 43 FLAC files; its SHA-256 and each clip's are in
`manifest.json`, and the pod refuses to start if any differs.

## Questions (verbatim in `tools/alm_ear/questions.json`)

System: "You are an experienced professional club and battle DJ and a strict, honest critic. You listen carefully to
audio and judge it the way a DJ would. Answer in English, in the format asked for."

Per clip, the same words every time:

1. **score**: rate the transition's smoothness and professional quality 1-10, "Score: N", then why.
2. **repeat**: does any vocal line, phrase or sound repeat in an unnatural, looped or stuck way? "Yes"/"No", then what and when.
3. **pitch**: does the key or the pitch of voices or instruments drift, bend, wobble or clash? "Yes"/"No", then explain.
4. **scratch**: is there turntable scratching? "No scratching", or "Scratch: N" (1 clumsy, amateur ... 10 world-class), then why.
5. **release**: would a professional DJ release this mix as it is? "Yes"/"No", then the main reason.
6. **describe**: describe what you hear as a DJ would: the music, how it changes, how the transition is made, any problems.

Pairwise: "Clip A:" [audio] "Clip B:" [audio] "You heard two clips from DJ mixes: first Clip A, then Clip B. Which
clip has the smoother, more professional transition? Begin your answer with 'A' or 'B', then say why in one to three
sentences."

Order of work on the pod (so that the deciding answers come first if time runs short): (1) score, every clip;
(2) every pair in both orders; (3) repeat, pitch, scratch, release; (4) describe; (5) score again three times with
sampling (temperature 0.7, top-p 0.9, seeds 1-3). Phases 1-4 use greedy decoding (repeatable). Batches of 6 clips,
3 pairs.

## Pass criteria (fixed now; `tools/alm_ear/score.py` computes them)

Parsing: the score is the integer 1-10 after "Score:" (else a leading integer); Yes/No is the first word; the scratch
rating is the integer after "Scratch:", "No scratching" counts as not hearing any; the pair answer is a leading "A" or
"B" ("Clip A" / "Clip B" accepted). Unparsed answers are counted; in the pairwise test they count against the model.
Duplicates count once in the medians.

The model **passes** only if all four hold:

- **P1 (ranking).** The median score of the 4 bridge v2 clips is lower than the median of the 16 Blakey clips, **and**
  the median of the 6 v7 clips is lower than the Blakey median.
- **P2 (side by side).** The Blakey clip is chosen in at least **80 %** of the trials, separately for the bridge v2
  pairs (4 pairs x 2 orders = 8 trials, so at least 7) and the v7 pairs (6 x 2 = 12 trials, so at least 10).
- **P3a (bridge reasons).** At least half of the bridge v2 clips get "Yes" to repeat or to pitch, **and** that share
  is at least 25 percentage points above the share of Blakey clips that get "Yes" to either (so a model that says
  "yes" to everything does not pass).
- **P3b (scratch reasons).** At least half of the v7 clips get "Scratch: 4" or lower, **and** that share is at least
  25 points above the share among the reference scratch clips (Viktor 2 + the 8 Blakey joins with a scratch-in).

Reported, not part of the pass: the medians and answers of bridge v1 and scratch v6; the share of "A" answers
(position bias); "release" answers; fault words in the free text (repeat/loop, pitch/key/drift, clumsy/robotic/...);
the model's own words on every clip.

**Consistency check (reported, not a gate).** (a) The three duplicated clips: with greedy decoding the answers should
be identical; any difference means the setup is not repeatable. (b) The spread (highest minus lowest) of the three
sampled scores per clip: a median spread above 3 points would mean single scores cannot be trusted.

## Limits (stated before the run)

- 18 s windows: a bridge is 34-37 s long, so each bridge is judged in two halves; a Blakey window can hold parts of
  two of his joins (his songs are 15-20 s long); only one Blakey join changes tempo (79.3 s, 99 to 129 BPM), so the
  reference has few tempo rides to compare with ours.
- 16 kHz mono: the model hears nothing above 8 kHz and no stereo; that is how both models take audio in, not a choice here.
- 4-bit quantization can change answers compared with the full-precision model; the fallback model runs in bf16.
- A model's 1-10 score is a heuristic in words, not a probability or a measurement. Its stated reasons can be
  invented; P3 checks them only against the structured yes/no and rating answers, and the free text is read, not counted.
- One listener's verdicts, few clips: 4 bridge v2 and 6 v7 clips. A pass says the model ranks these files the way he
  did, not that it hears like him in general.
- The owner's ear remains the final judge (DJAI-305): this test decides whether the model is worth adding to the
  listener, nothing else.

## Run

- Job `alm-ear-test` in `tools/runpod/jobs.json`: entry `tools/alm_ear/pod_entry.sh`, ships `tools/alm_ear` only;
  cards A40, RTX A6000 (48 GB; L40S and RTX 6000 Ada also listed, all at or under US$0.80/h); 120 GB container disk;
  at most 3.0 h; `dispatch_max_usd` 3.00. Worst case at the dearest allowed card for the whole pod life:
  (0.80 + 0.02 disk) x 3 h = US$2.46. Expected: install about 5 min, download 70 GB about 10-20 min, load about 5-10
  min, about 13 000 generated tokens in batches at an estimated 0.2-0.5 s per step: 1-2 h, US$0.45-1.00 on an A40.
  These are estimates from the model size and published speeds, not measurements.
- Inputs: the private draft release `djai-private-alm-ear-test-20261116`, asset `alm-ear-clips-v1.tar`
  (`/home/user/research/alm-ear-test/alm-ear-clips-v1.tar` on the session machine). Only text comes back:
  `answers.jsonl`, `status.json`, logs (workflow artifact and the zip in `djai-private-runpod-out`).
- Rehearsal: `tools/alm_ear/ask.py --tiny --limit 3` built both models' real architectures at toy size with random
  weights from their real config and processor files, on three real clips, on this machine's CPU: both code paths
  (chat template with audio, both clips of a pair in place, 234 audio tokens per clip for model 1 and 450 for model 2,
  batched generation, answers file, scoring) ran without error. The GitHub CPU rehearsal (`mode=rehearse`) runs the
  same through `pod_entry.sh` once the release exists.
- Dispatch (from `main`, after the PR merges and the release asset is in place):
  `mode=read-only` for the balance, then `mode=paid max_usd=3.00 baseline=<balance>`.
- Scoring, on the session machine: `python tools/alm_ear/score.py answers.jsonl
  /home/user/research/alm-ear-test/private/KEY.json --out result.json`.

## Results

Not run yet.
