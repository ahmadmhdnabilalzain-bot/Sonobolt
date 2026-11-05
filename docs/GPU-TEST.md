# GPU test on RunPod, 5 November 2026

The owner's "fine use runpod" (DJAI-169): about US$10 at most, test songs only, machine deleted afterwards. The question was what stems cost on a real GPU, so the server choice and the price rest on numbers. On 5 November the owner also decided to build our own separator, so the test measured training speed and memory too.

## Result

| | RTX A5000 (recommended) | RTX 2000 Ada |
|---|---|---|
| Secure Cloud on-demand price | US$0.27/h | US$0.24/h |
| Memory | 24 GB | 16 GB |
| Stems, full song, minutes per audio minute | **0.37** (song 06) | **0.75** (06, 19, 22: 0.757, 0.748, 0.756) |
| Stems per audio hour, including US$0.01/h disk | **US$0.10** | US$0.19 |
| Same judge scores as the CPU run | yes | yes |
| Billed time and cost, estimated | 679 s, US$0.05 | 1686 s, US$0.12 |

The CPU took 20 minutes per audio minute, so the A5000 is about 54 times faster. It costs about half as much per audio hour as the cheaper-looking card, so the hourly price is the wrong thing to compare.

**Stems stop being the bottleneck on a GPU.** Rendering takes over: see the job times below.

**The A5000 is too small to train at the recipe's own settings.** See Training.

## Exact spend

Balance before: US$15.00. After both attempts: US$14.8368, so **US$0.16 spent** (the balance can lag a little). Estimated from price x time: US$0.17. Two paid attempts of the three allowed, both of which finished. Three rehearsals on GitHub's own machine cost nothing on RunPod. **No pods remain**: the last check lists none.

## Method

`tools/qa/gpu_test/driver.py` ran on a GitHub runner, `pod.py` on the pod, in the image `runpod/pytorch:1.6.0-cu1281-torch2130-ubuntu2204` with torch 2.15.0+cu132 and the versions in `constraints-lean.txt`. Host driver 595.91.07, CUDA 13.2.

- **Stems** are the real `stems_local.separate` at the default settings (batch 4), each in its own process. The time includes model loading, cleanup and writing the files.
- **The match with the CPU**: the same three 60 s windows were separated on this PC's CPU and on the pods with the same script, then judged by `ears/stemcheck` with no word timings. The decoded audio of each window had the same SHA-256 on both, so the input was identical.
- **Memory**: VRAM by `nvidia-smi` every 2 s and by torch's peak counters; RAM by `ru_maxrss` per process.
- **Non-GPU work**: Beat This! and Whisper on the same song with the real `grid.estimate_beats` and `lyrics.transcribe`, changing only device and compute type.

## Stems

| Card | Item | Audio | Wall | min/audio min | Load | Inference | Cleanup, write | Peak VRAM | Peak RAM | GPU busy |
|---|---|---|---|---|---|---|---|---|---|---|
| A5000 | full 06 | 3:54 | 87 s | 0.373 | 6.3 s | 63 s | 17.7 s | 7.9 GB | 2.4 GB | 68% |
| A5000 | window 06 | 1:00 | 29 s | 0.476 | 6.2 s | 18 s | 4.1 s | 7.9 GB | 1.8 GB | 57% |
| Ada | full 06 | 3:54 | 177 s | 0.757 | 5.9 s | 154 s | 17.4 s | 7.8 GB | 2.4 GB | 85% |
| Ada | full 19 | 5:11 | 232 s | 0.748 | 5.9 s | 203 s | 23.7 s | 7.8 GB | 2.8 GB | 85% |
| Ada | full 22 | 4:26 | 201 s | 0.756 | 5.9 s | 175 s | 20.3 s | 7.7 GB | 2.5 GB | 85% |
| Ada | windows 06, 19, 22 | 1:00 | 54 s | 0.90 | 6.0 s | 44 s | 4.5 s | 7.7 GB | 1.9 GB | 77% |

Windows read slower than full songs here, the opposite of the CPU, because loading takes a fixed 6 s. Quote the full-song figures.

**Model load**: 2.7 s for BS-Roformer and 3.8 s for Mega53, with the SHA-256 check another 3 s. First download of the weights: 30 s.

**Batch size changes memory, not speed** (Ada, window 06):

| Batch | min/audio min | Peak VRAM |
|---|---|---|
| 1 | 0.894 | 2.4 GB |
| 2 | 0.901 | 4.2 GB |
| 4 (default) | 0.902 | 7.7 GB |
| 8 | 0.915 | 14.9 GB |

So `GPU_BATCH` could be 1: stems would then need about 2.4 GB. Measured on the Ada only.

## Does the GPU give the same result as the CPU?

Yes, as far as this judge can see. No word timings, so these scores are not comparable with the tables in `PROGRESS.md`.

| Item | CPU | RTX 2000 Ada | RTX A5000 |
|---|---|---|---|
| Window 06 | revise 7.7 | revise 7.7 | revise 7.7 |
| Window 19 | pass 9.2 | pass 9.2 | not run |
| Window 22 | revise 7.3 | revise 7.3 | not run |
| Full 06 | revise 8.6 | revise 8.6 | revise 8.6 |

Leak figures agree within 0.03 dB on the windows of the Ada. Full 19 and 22 read pass 8.8 and revise 7.9 on the Ada, with no fresh CPU run under the same conditions to compare. The CPU's full 06 is the lab's 4683 s run, not a new one.

The judge cannot measure overall fidelity. Nobody has listened, and the owner's ear outranks the score.

## Training a model this size

The BS-Roformer 4-stem architecture from its own yaml: 131.7 million parameters, dim 384, depth 8. Fresh weights, random audio, real forward, loss, backward and Adam step, mixed precision. This measures speed and memory only, with no learning, no data loading and no validation. 45 s per setting.

| Card | Chunk | Batch | Steps/s | Audio s trained per s | Peak VRAM |
|---|---|---|---|---|---|
| A5000 24 GB | 11 s (the yaml's) | 1 | out of memory | | over 24 GB |
| A5000 24 GB | 5.5 s | 1 | 1.71 | 9.4 | 17.5 GB |
| A5000 24 GB | 5.5 s | 2 | out of memory | | over 24 GB |
| A5000 24 GB | 3 s | 1 | 2.54 | 7.6 | 10.7 GB |
| A5000 24 GB | 3 s | 2 | 1.61 | 9.6 | 18.3 GB |
| A5000 24 GB | 3 s | 4 | out of memory | | over 24 GB |
| Ada 16 GB | 11 s | 1 | out of memory | | over 16 GB |

The three runs that fit give about **1.8 GB + 2.55 GB x batch x chunk seconds** of allocated memory, plus about 10% that torch reserves. This line is extrapolated, and it assumes nothing else changes the size of the model.

| Setting | Estimated need | Fits |
|---|---|---|
| 5.5 s, batch 1 (measured) | 17.5 GB | A5000 24 GB at US$0.27/h |
| 3 s, batch 2 (measured) | 18.3 GB | A5000 24 GB at US$0.27/h |
| 11 s, batch 1 | about 33 GB | A40 or RTX A6000 48 GB at US$0.59/h; RTX PRO 4500 32 GB at US$0.72/h is too tight |
| 8 s, batch 2 | about 47 GB | A 48 GB card only just; expect to shorten it |
| 11 s, batch 2 (the yaml's training setting) | about 64 GB | Nothing at or under US$1.00/h on the Secure list |

Prices and stock are the Secure Cloud list of 5 November and they move. **A training run at full settings needs a 48 GB card**, with the A40 the cheapest at US$0.59/h (stock High). Neither 48 GB card was run: that would have been a third card and over the US$0.50/h limit. Gradient checkpointing should lower these figures at a cost in speed; it was not tested. Float32 gradients have no attention kernel in this code, so mixed precision is the only setting here.

As a rough sense of scale only: 9.5 audio seconds per second is about 34 hours of audio per hour of training, which is about US$0.008 per audio hour trained at the A5000's price, before any data loading.

## Other job steps

Measured on the pods, song 06, 3:54.

| Step | RTX A5000 | RTX 2000 Ada | Pod CPU (6 vCPU, EPYC 7352) | Peak VRAM |
|---|---|---|---|---|
| Beat This! | 2.3 s | 2.4 s | 8.6 s | 0.6 GB |
| Whisper large-v3-turbo | 8.6 s | 11.1 s | 178 s (int8) | 2.4 GB |
| `stemcheck` full song | 22 s, CPU | 16 s, CPU | | none |

Both give the same beat count on GPU and CPU (394 beats, 101 downbeats). Whisper's word counts differ: 340 (A5000), 334 (Ada), 344 (CPU, int8). That was not looked at further. The words stayed on the pod.

**Not run on a pod**: render, critic and the rest of analysis. Those come from the shared PC's `PROGRESS.md` figures, so treat them as rough. Render 38 s per mix minute for DJ mixes and 110 s for Full songs with revise on; critic 11 s per 5 minutes of mix; analysis 243 s per song, of which about 187 s is Whisper and beats by the pod's CPU reading, leaving about 56 s, plus upgrade, structure and profile at 31 s.

## What it means for a job

Measured: the rate per audio minute. **Extrapolated**: everything here, and it assumes a 4-minute song, no failures and the A5000's one-song rate holding.

| Job | Stems, A5000 | Stems, Ada | Stems cost, A5000 |
|---|---|---|---|
| 10 songs, 40 audio minutes | 15 min | 30 min | US$0.07 |
| 8-hour Full songs, 8 audio hours | 3.0 h | 6.0 h | US$0.84 |
| 8-hour DJ mix, about 220 songs, 14.7 audio hours | 5.5 h | 11 h | US$1.53 |

**Stems' share of AED 100 per hour** (at AED 3.67 per US$):

| Per mix hour | Stems cost | Share |
|---|---|---|
| Full songs, 1 audio hour | AED 0.38 | 0.4% |
| DJ mix, 1.83 audio hours | AED 0.70 | 0.7% |

**The whole job on one A5000**, extrapolated from the figures above, one render round to three:

| Job | Stems | Per-song rest, about 98 s a song | Render and critic | Total | If the pod stays on throughout |
|---|---|---|---|---|---|
| 10 songs, 25-minute DJ mix | 15 min | 16 min | 16 to 48 min | 47 to 80 min | US$0.22 to 0.37 |
| 8-hour DJ mix | 5.5 h | 6 h | 5 to 15 h | 17 to 27 h | US$4.70 to 7.50, 2.2% to 3.4% of AED 800 |
| 8-hour Full songs | 3 h | 3.8 h | about 15 h | about 22 h | about US$6.10, 2.8% of AED 800 |

The 8-hour job still takes most of a day, and over half of it can be render, which doesn't use the GPU. Pod start adds about 5 minutes (210 s for an address, 25 to 52 s to install, 30 s for weights), or about US$0.02.

## Safety and clean-up, as run

- **Secure Cloud only**, hard-coded. An early version of `plan()` could have picked Community Cloud and handed the pod a GitHub token and the songs' asset ids. A security review caught it before any pod started. No pod ran with that code.
- **No GitHub token on the pod.** The runner pushed the code and three songs over SCP with a throwaway SSH key and copied the numbers back. The job's token stayed on the runner and ended with it.
- **Exposure**: each pod had an SSH port on a public IP for its life, key only. The host key could not be checked because the host is new each time; only code, three test songs and numbers crossed. Stems were deleted once judged, and termination removed the disks.
- **Caps in code**: US$0.50/h, 90 minutes per card, self-deletion at the same age, US$8 across attempts from the opening balance, no volumes. The pods deleted themselves 11 and 12 s after results came back, and the driver confirmed they had gone.
- **Workflow**: now `workflow_dispatch` only, and the paid step needs an explicit input, so it can't spend by accident.

## Limits

- Each card ran on one host, once. The A5000's stems figure rests on one song. The Ada's rests on three.
- Only two cards. Faster cards were over the US$0.50/h limit or out of stock.
- Stock is thin: most cheap Secure cards read "None" at some point and the choice moved between dry runs. A live service can't assume the same card is free.
- Billing is my estimate of price x time, cross-checked with the balance, which can lag. RunPod's own invoice wasn't read.
- No customer-style load: one song at a time, no concurrent jobs.
- Training ran on noise with no data loading, so its speed is a ceiling, and it says nothing about what a model would learn.

## Follow-ups this suggests, not done here

- `stems_local.GPU_BATCH` to 1; `seconds_needed` could return a figure on a GPU instead of None. The `load_model` docstring's "speed not measured" is out of date.
- `deploy/Dockerfile`'s comment names the `cu124` index, but torch 2.15.0 has wheels for `cu132` and `cu134` only. Whisper on a GPU also needs the CUDA 12 cuBLAS and cuDNN packages kept apart from torch's (`/wl` in `pod.py`), and `lyrics.py` and `grid.py` hard-code the CPU.

## Code state

Both paid runs used `stems_local.py` from `claude/stems-local-20261105` at commit 4882e65, which is not yet on main. `pod.py` relies on its `device` and `batch` settings, so a re-run needs that branch merged. The runs' commits stay on `claude/gpu-test-20261105`: a86fd4e and c7afd83.
